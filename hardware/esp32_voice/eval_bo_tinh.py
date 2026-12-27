"""Đo nhánh bộ tính (LEGAL_CALC_MODE=on) trên 75 câu công khai, không cần truy xuất.

Lời đáp legacy được thay bằng một câu cố định không có con số. Lý do chọn bộ tính được quyết định
trước bước sinh, nên phép phát lại này đếm đúng số lượt dùng kết quả tính. Lời đáp của lượt dùng
bộ tính được chấm theo bộ đề; lượt giữ legacy không chấm ở đây (lời đáp legacy cần truy xuất thật).

Mọi phản hồi trích của Gemini, kể cả lỗi dịch vụ và thời gian chờ, được ghi vào tệp đệm JSONL.
Chạy lại với --ngoai-tuyen để phát lại hoàn toàn từ tệp đệm, không gọi Gemini.
"""
import argparse
from collections import Counter
from functools import partial
import hashlib
import json
from pathlib import Path
import time
from types import SimpleNamespace

from adaptive_rag import AdaptiveRAG
from conversation_memory import ConversationMemory
from eval_rag import score_item

BASE_DIR = Path(__file__).resolve().parent
# 75 câu công khai dùng để so ba chế độ tính (báo cáo, Phụ lục D): 44 câu bộ chính, 13 câu rà soát
# 29/11 và 18 câu người thường; tổng 98 lượt khi tính cả lịch sử.
PUBLIC_SET = {
    'bo_de.json': {f'S{i:03d}' for i in (10, 11, 14, *range(19, 41))} | {f'H{i:03d}' for i in (*range(1, 19), 20)},
    'bo_de_m6_2026_11_29.json': {f'M6-{s}' for s in ('01', '02', '03', '05', '06', '07a', '07b', '10', '11a',
                                                     '11b', '12', '13', '14')},
    'bo_de_nguoi_thuong_2026_11_28.json': {f'NT{i:03d}' for i in (*range(1, 16), 18, 19, 20)},
}
# Không có con số và không phải câu từ chối: lượt giữ legacy không bao giờ được chấm đúng nhờ câu này.
STUB = 'Theo quy định hiện hành, mức này được tính theo công thức tại văn bản đã dẫn.'


def public_rows():
    rows = [row for name, ids in PUBLIC_SET.items()
            for row in json.loads((BASE_DIR / 'eval' / name).read_text(encoding='utf-8')) if row['id'] in ids]
    if len(rows) != 75:
        raise ValueError(f'Bộ công khai phải có 75 câu, đang có {len(rows)}')
    return rows


class CachingClient:
    """Bọc client có generate_structured: ghi mọi phản hồi, phát lại khi gặp lại đúng yêu cầu."""

    def __init__(self, path, real=None):
        self.path = Path(path)
        self.real = real
        self.records = {}
        self.calls = self.hits = self.misses = 0
        if self.path.exists():
            for line in self.path.read_text(encoding='utf-8').splitlines():
                if line.strip():
                    record = json.loads(line)
                    self.records[record['key']] = record

    @staticmethod
    def key(contents, system_instruction, schema):
        blob = json.dumps([contents, system_instruction, schema], ensure_ascii=False, sort_keys=True)
        return hashlib.sha256(blob.encode('utf-8')).hexdigest()

    def generate_structured(self, *, contents, system_instruction, schema):
        key = self.key(contents, system_instruction, schema)
        record = self.records.get(key)
        if record is not None:
            self.hits += 1
        elif self.real is None:
            self.misses += 1
            raise RuntimeError('Yêu cầu chưa có trong tệp đệm')
        else:
            self.calls += 1
            started = time.monotonic()
            try:
                response = self.real.generate_structured(contents=contents, system_instruction=system_instruction,
                                                         schema=schema)
                candidates = list(response.candidates or ())
                reason = candidates[0].finish_reason if candidates else None
                record = {'key': key, 'contents': contents, 'text': response.text,
                          'finish': str(getattr(reason, 'value', reason)), 'n_candidates': len(candidates)}
            except Exception as exc:
                record = {'key': key, 'contents': contents, 'error': f'{type(exc).__name__}: {str(exc)[:200]}'}
            record['seconds'] = round(time.monotonic() - started, 3)
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open('a', encoding='utf-8') as stream:
                stream.write(json.dumps(record, ensure_ascii=False) + '\n')
            self.records[key] = record
        if 'error' in record:
            raise RuntimeError(record['error'])
        candidate = SimpleNamespace(finish_reason=SimpleNamespace(value=record['finish']))
        return SimpleNamespace(candidates=[candidate] * record['n_candidates'], text=record['text'])


def drop_errors(path):
    """Bỏ các bản ghi lỗi dịch vụ để lần chạy sau gọi lại; trả số bản ghi đã bỏ."""
    path = Path(path)
    lines = [line for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]
    kept = [line for line in lines if 'error' not in json.loads(line)]
    path.write_text(''.join(line + '\n' for line in kept), encoding='utf-8')
    return len(lines) - len(kept)


def replay(rows, llm, candidates=None):
    """candidates: lời đáp legacy đã ghi theo (id, lượt); thiếu thì dùng STUB và không chấm lượt legacy."""
    candidates = candidates or {}
    engine = AdaptiveRAG(None, None, None, None, None, None, memory=ConversationMemory(), llm=llm, calc_mode='on')
    current = {}
    engine._legacy_answer = lambda question, session, history: (candidates.get(current['key'], STUB), question)
    turns = []
    for row in rows:
        session = f'bo-tinh-{row["id"]}'
        questions = [*row.get('history', []), row['question']]
        for index, question in enumerate(questions):
            current['key'] = (row['id'], index)
            started = time.monotonic()
            answer = engine.answer(question, session)
            status, op, fields = engine._local.extract_info
            route, reason = engine.calc_choice
            final = index == len(questions) - 1
            scored = route == 'calculator' or current['key'] in candidates
            correct = score_item(row, answer)['correct'] if final and scored else None
            turns.append({'id': row['id'], 'turn': index, 'final': final, 'question': question,
                          'extract_status': status, 'bai_toan': op, 'rejected_fields': list(fields),
                          'route': route, 'reason': reason, 'answer': None if answer == STUB else answer,
                          'correct': correct, 'seconds': round(time.monotonic() - started, 3)})
    finals = [t for t in turns if t['final']]
    summary = {'turns': len(turns), 'final': len(finals),
               'route': dict(Counter(t['route'] for t in turns)),
               'reason': dict(Counter(t['reason'] for t in turns)),
               'final_route': dict(Counter(t['route'] for t in finals)),
               'final_reason': dict(Counter(t['reason'] for t in finals)),
               'calculator_correct': sum(bool(t['correct']) for t in finals if t['route'] == 'calculator'),
               'scored': sum(t['correct'] is not None for t in finals),
               'correct': sum(bool(t['correct']) for t in finals)}
    return {'summary': summary, 'turns': turns}


def load_candidates(path):
    """Tệp JSON {"<mã câu>|<lượt>": lời đáp legacy} ghi từ lần chạy thật."""
    raw = json.loads(Path(path).read_text(encoding='utf-8'))
    return {(key.rsplit('|', 1)[0], int(key.rsplit('|', 1)[1])): text for key, text in raw.items()}


def real_client(timeout_ms):
    """Chuỗi khóa như máy chủ RAG, chỉ khác thời gian chờ HTTP của lượt trích."""
    import sys
    sys.path.insert(0, str(BASE_DIR.parents[1] / 'rag_system'))
    import config
    from google import genai
    from google.genai import types
    from complete_stream import CompleteClient
    from gemini_client import GeminiClient
    from key_fallback import KeyFallbackClient, MinuteRetryClient, backup_clients_from_env, fallback_chain

    class Client(GeminiClient):
        def generate_structured(self, *, contents, system_instruction, schema):
            config_ = types.GenerateContentConfig(
                system_instruction=system_instruction, response_mime_type='application/json',
                response_json_schema=schema, temperature=0, max_output_tokens=1600,
                automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
                http_options=types.HttpOptions(timeout=timeout_ms, headers={'X-Server-Timeout': '10'},
                                               retry_options=types.HttpRetryOptions(attempts=1)))
            return self._client.models.generate_content(model=self.model_name, contents=contents, config=config_)

    client = Client(config.GEMINI_API_KEY, config.GEMINI_MODEL)
    primary = CompleteClient(client._client)
    backups = backup_clients_from_env(lambda key: CompleteClient(genai.Client(api_key=key)))
    client._client = MinuteRetryClient(KeyFallbackClient(primary, fallback_chain(backups, None)))
    return client


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dem', type=Path, required=True, help='Tệp đệm JSONL phản hồi trích')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--ngoai-tuyen', action='store_true', help='Chỉ phát lại từ tệp đệm')
    parser.add_argument('--goi-lai-loi', action='store_true', help='Bỏ bản ghi lỗi dịch vụ trước khi chạy')
    parser.add_argument('--ung-vien', type=Path, help='Lời đáp legacy đã ghi; chỉ phát lại các câu có trong tệp')
    parser.add_argument('--cho-trich', type=float, default=None,
                        help='Giây chờ một lượt trích khi ghi đệm (mặc định giữ 6 s của máy chủ)')
    args = parser.parse_args()
    if args.goi_lai_loi and args.dem.exists():
        print('Bỏ bản ghi lỗi:', drop_errors(args.dem))
    real = None
    if not args.ngoai_tuyen:
        real = real_client(int((args.cho_trich or 6) * 1000))
        if args.cho_trich:
            from legal_calc import extract
            extract.extract_turn = partial(extract.extract_turn, timeout=args.cho_trich)
    llm = CachingClient(args.dem, real)
    rows, candidates = public_rows(), None
    if args.ung_vien:
        candidates = load_candidates(args.ung_vien)
        rows = [row for row in rows if (row['id'], 0) in candidates]
    report = replay(rows, llm, candidates)
    report['gemini'] = {'calls': llm.calls, 'hits': llm.hits, 'misses': llm.misses}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps({**report['summary'], 'gemini': report['gemini']}, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
