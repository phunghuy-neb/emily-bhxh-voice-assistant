"""Thử tải máy chủ RAG với 1, 2, 4 người hỏi cùng lúc; Gemini thay bằng bản giả có độ trễ cố định.

Chạy đúng pipeline của rag_hybrid.py trong một tiến trình (embedding, BM25, reranker, Qdrant thật,
khóa LOCAL_LOCK thật) nhưng không mở cổng dịch vụ. Mọi google.genai.Client tạo trong tiến trình đều là
bản giả nên không có lượt gọi Gemini nào. Độ trễ Gemini giả không tăng theo số người hỏi, nên phần thời gian
tăng thêm khi hỏi đồng thời là phần chờ ở các bước chạy cục bộ.

python eval_tai.py --out kq.json [--tre 2.0] [--so-cau 8] [--nguoi 1,2,4]
"""
import argparse
import json
import os
from pathlib import Path
import runpy
import sys
import threading
import time
from types import SimpleNamespace

ANSWER = ('Theo khoản 1 Điều 64 Luật Bảo hiểm xã hội số 41/2024/QH15, người lao động đủ tuổi nghỉ hưu và '
          'đã đóng đủ 15 năm thì được hưởng lương hưu. Bạn có muốn biết thêm gì không?')
VOICE = Path(__file__).resolve().parent


class FakeGeminiModels:
    """Thay `client.models` của google-genai: chờ `delay` giây rồi trả lời đúng dạng bên gọi cần."""

    def __init__(self, delay, sleep=time.sleep):
        self.delay = delay
        self.sleep = sleep
        self.calls = {}
        self._lock = threading.Lock()

    def _count(self, kind):
        with self._lock:
            self.calls[kind] = self.calls.get(kind, 0) + 1

    def generate_content(self, *, model, contents, config, **_):
        self.sleep(self.delay)
        text = contents if isinstance(contents, str) else json.dumps(contents, default=str, ensure_ascii=False)
        if '"cau_hoi_doc_lap"' in text and '[User]\n' in text:
            self._count('viet_lai')
            question = json.loads(text.rsplit('[User]\n', 1)[1])['cau_hoi']
            reply = json.dumps({'cau_hoi_doc_lap': question, 'truy_van': [question]}, ensure_ascii=False)
        else:
            self._count('khac')
            reply = '{}'
        return SimpleNamespace(text=reply, candidates=[SimpleNamespace(finish_reason='STOP')])

    def generate_content_stream(self, *, model, contents, config, **_):
        self.sleep(self.delay)
        self._count('sinh_loi_dap')
        middle = len(ANSWER) // 2
        yield SimpleNamespace(text=ANSWER[:middle], candidates=[SimpleNamespace(finish_reason=None)])
        yield SimpleNamespace(text=ANSWER[middle:], candidates=[SimpleNamespace(finish_reason='STOP')])


def run_load(answer, questions, users):
    """Mỗi người hỏi lần lượt mọi câu, mỗi câu một phiên mới; các người hỏi bắt đầu cùng lúc."""
    records, lock = [], threading.Lock()
    start = threading.Barrier(users)
    origin = time.perf_counter()

    def user(index):
        start.wait()
        for number, question in enumerate(questions):
            began = time.perf_counter()
            error = ''
            try:
                answer(question, f'tai-{users}-{index}-{number}-{int(time.time())}')
            except Exception as exc:
                error = type(exc).__name__
            ended = time.perf_counter()
            with lock:
                records.append({'users': users, 'user': index, 'index': number, 'question': question,
                                'seconds': round(ended - began, 3), 'error': error,
                                'started': round(began - origin, 3), 'finished': round(ended - origin, 3)})

    threads = [threading.Thread(target=user, args=(i,), name=f'nguoi-hoi-{i}') for i in range(users)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return sorted(records, key=lambda r: (r['user'], r['index']))


def percentile(values, q):
    values = sorted(values)
    if not values:
        return None
    position = (len(values) - 1) * q / 100
    low = int(position)
    high = min(low + 1, len(values) - 1)
    return round(values[low] + (values[high] - values[low]) * (position - low), 3)


def summarize(records):
    result = {}
    for users in sorted({r['users'] for r in records}):
        group = [r for r in records if r['users'] == users]
        ok = [r['seconds'] for r in group if not r['error']]
        wall = max(r['finished'] for r in group) - min(r['started'] for r in group)
        result[str(users)] = {'requests': len(group), 'errors': sum(bool(r['error']) for r in group),
                              'p50': percentile(ok, 50), 'p90': percentile(ok, 90),
                              'max': max(ok) if ok else None,
                              'mean': round(sum(ok) / len(ok), 3) if ok else None,
                              'wall_seconds': round(wall, 3),
                              'per_minute': round(len(ok) / wall * 60, 2) if wall else None}
    return result


def _questions(count):
    rows = json.loads((VOICE / 'eval' / 'bo_de.json').read_text(encoding='utf-8'))
    return [r['question'] for r in rows if r['id'].startswith('T') and not r.get('history')][:count]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--tre', type=float, default=2.0, help='giây chờ của mỗi lượt gọi Gemini giả')
    parser.add_argument('--so-cau', type=int, default=8)
    parser.add_argument('--nguoi', default='1,2,4')
    args = parser.parse_args()
    out = args.out.resolve()
    fake = FakeGeminiModels(args.tre)

    from google import genai

    class FakeClient:
        def __init__(self, *_, **__):
            self.models = fake

    genai.Client = FakeClient
    sys.path[:0] = [str(VOICE), str(VOICE.parents[1] / 'rag_system')]
    # Cấu hình như dịch vụ emily-rag; LEGAL_CALC_MODE giữ mặc định của bản demo.
    os.environ.update(COLLECTION_NAME='BHXH', DENSE_EMBED_MODEL='truro7/vn-law-embedding',
                      ASTROBOT_VALIDITY_FILTER='0', FINAL_TOP_K='5')
    os.chdir(VOICE.parents[1] / 'rag_system')
    import rag
    import answer_flow
    answer_flow.QuestionLog.append = lambda self, entry: None  # không ghi câu thử vào nhật ký người dùng

    class Runner:
        def __init__(self, *_):
            pass

        def server_close(self):
            pass

        def serve_forever(self):
            questions = _questions(args.so_cau)
            ask = lambda question, session: rag.process_web_query(question, session, use_bank=False)
            ask(questions[0], f'tai-khoi-dong-{int(time.time())}')
            records, calls = [], {}
            for users in [int(n) for n in args.nguoi.split(',')]:
                before = dict(fake.calls)
                records += run_load(ask, questions, users)
                calls[str(users)] = {k: v - before.get(k, 0) for k, v in fake.calls.items()}
                print(users, 'người hỏi:', summarize(records)[str(users)], calls[str(users)], flush=True)
            out.write_text(json.dumps({'gemini_delay_s': args.tre, 'questions': questions,
                                       'summary': summarize(records), 'gemini_calls': calls,
                                       'records': records}, ensure_ascii=False, indent=1), encoding='utf-8')

    rag.ThreadingHTTPServer = Runner
    runpy.run_path(str(VOICE / 'rag_hybrid.py'), run_name='__main__')


if __name__ == '__main__':
    main()
