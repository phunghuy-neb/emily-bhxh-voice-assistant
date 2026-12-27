"""Đo tỷ lệ lỗi từ (WER) và số liệu nghe sai trên bản ghi giọng nói đã lưu, không gọi dịch vụ ngoài.

Văn bản nghe được trong bản ghi đã qua `fix_terms` và `spoken_numbers` ở cổng (pc_ai.transcribe).
WER thô chỉ bỏ dấu câu và chữ hoa. WER chuẩn hóa đưa cả câu gốc lẫn câu nghe được qua đúng hai
hàm đó, nên "BHXH" khớp "bảo hiểm xã hội", "15" khớp "mười lăm". Số liệu là các số viết bằng chữ số
sau chuẩn hóa; một số của câu gốc được tính là nghe đúng khi câu nghe được có đúng giá trị đó.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import unicodedata

from asr_fix import fix_terms, spoken_numbers

HERE = Path(__file__).resolve().parent
VOICE = HERE / '.runtime' / 'eval' / 'giong-that-2026-12-16'
MIN_MATCH = 0.6
# Số nhỏ người nói đọc thành chữ ("khoản hai", "cho hai nơi") mà `spoken_numbers` cố ý giữ dạng chữ.
SMALL = {'0': 'không', '1': 'một', '2': 'hai', '3': 'ba', '4': 'bốn', '5': 'năm', '6': 'sáu', '7': 'bảy',
         '8': 'tám', '9': 'chín', '10': 'mười'}


def _canonical(text):
    return spoken_numbers(fix_terms(unicodedata.normalize('NFC', text)))


def normalize(text, expand=True):
    text = _canonical(text) if expand else unicodedata.normalize('NFC', text)
    return re.sub(r'[^\w\s%]', ' ', text.lower()).split()


def word_errors(reference, heard):
    row = list(range(len(heard) + 1))
    for i, word in enumerate(reference, 1):
        previous, row = row, [i] + [0] * len(heard)
        for j, other in enumerate(heard, 1):
            row[j] = min(previous[j] + 1, row[j - 1] + 1, previous[j - 1] + (word != other))
    return row[-1]


def figures(text):
    values = []
    for raw in re.findall(r'\d+(?:[.,]\d+)*', _canonical(text)):
        if re.fullmatch(r'\d{1,3}(?:\.\d{3})+', raw):
            raw = raw.replace('.', '')
        values.append(raw.replace(',', '.'))
    return values


def number_check(reference, heard):
    expected, got = figures(reference), figures(heard)
    lacking = Counter(expected) - Counter(got)
    # Chữ số nhỏ nghe đúng dạng chữ: chỉ tính khi câu nghe được có thêm chữ đó so với câu gốc.
    spare = Counter(normalize(heard)) - Counter(normalize(reference))
    for value in list(lacking):
        word = SMALL.get(value)
        while word and lacking[value] and spare[word]:
            lacking[value] -= 1
            spare[word] -= 1
    missed = []
    for value in expected:
        if lacking[value] > 0:
            missed.append(value)
            lacking[value] -= 1
    return {'reference': expected, 'heard': got, 'missed': missed}


def match_reference(text, questions):
    """Câu của bộ đề có nhiều từ chung nhất (F1 theo túi từ, không phụ thuộc thứ tự) với câu nghe được.

    Người nói đọc câu có sẵn nhưng có thể đảo vế, nên không so theo thứ tự chữ."""
    target = Counter(normalize(text))

    def overlap(question):
        words = Counter(normalize(question['question']))
        common = sum((words & target).values())
        return 2 * common / (sum(words.values()) + sum(target.values())) if common else 0
    best = max(((overlap(q), q) for q in questions), key=lambda pair: pair[0], default=(0, None))
    return (best[1], best[0]) if best[0] >= MIN_MATCH else (None, None)


def _row(group, rid, reference, heard, **extra):
    return {'group': group, 'id': rid, 'reference': reference, 'heard': heard,
            'raw': {'errors': word_errors(normalize(reference, False), normalize(heard, False)),
                    'words': len(normalize(reference, False))},
            'normalized': {'errors': word_errors(normalize(reference), normalize(heard)),
                           'words': len(normalize(reference))},
            'numbers': number_check(reference, heard), **extra}


def _summary(rows):
    def rate(key):
        errors, words = sum(r[key]['errors'] for r in rows), sum(r[key]['words'] for r in rows)
        return {'errors': errors, 'words': words, 'wer': errors / words if words else None}
    total = sum(len(r['numbers']['reference']) for r in rows)
    missed = [{'id': r['id'], 'value': v} for r in rows for v in r['numbers']['missed']]
    return {'records': len(rows), 'raw': rate('raw'), 'normalized': rate('normalized'),
            'numbers': {'total': total, 'heard': total - len(missed), 'missed': missed},
            'records_with_missed_number': sum(bool(r['numbers']['missed']) for r in rows)}


def _jsonl(path):
    with Path(path).open(encoding='utf-8-sig') as stream:
        return [json.loads(line) for line in stream if line.strip()]


def evaluate(machine_path, real_path, questions_path):
    rows = [_row('giong_may', r.get('id'), r['hoi'], r['nghe_duoc']) for r in _jsonl(machine_path)]
    questions = json.loads(Path(questions_path).read_text(encoding='utf-8-sig'))
    unmatched = []
    for record in _jsonl(real_path):
        item, score = match_reference(record['question'], questions)
        if item is None:
            unmatched.append(record['question'])
            continue
        rows.append(_row('giong_that', item['id'], item['question'], record['question'], match_score=round(score, 3)))
    groups = ('giong_may', 'giong_that')
    return {'summary': {g: _summary([r for r in rows if r['group'] == g]) for g in groups},
            'unmatched': unmatched, 'rows': rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--giong-may', type=Path, default=VOICE / 'ket_qua_20_lan2.jsonl')
    parser.add_argument('--giong-that', type=Path, default=VOICE / 'hoi_dap_giong_that.jsonl')
    parser.add_argument('--bo-de', type=Path, default=HERE / 'eval' / 'bo_de.json')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    result = evaluate(args.giong_may, args.giong_that, args.bo_de)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding='utf-8')
    for group, item in result['summary'].items():
        print(group, item['records'], 'bản ghi', 'WER thô %.1f%%' % (100 * item['raw']['wer']),
              'chuẩn hóa %.1f%%' % (100 * item['normalized']['wer']),
              'số liệu nghe đúng %d/%d' % (item['numbers']['heard'], item['numbers']['total']))


if __name__ == '__main__':
    main()
