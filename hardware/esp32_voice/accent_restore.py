"""Phục hồi dấu cho câu gõ không dấu ("nghi om 3 ngay duoc bao nhieu tien") bằng bảng đếm cặp chữ học từ kho luật
và các câu hỏi mẫu; chạy tại máy, không gọi Gemini. Dựng lại bảng: python accent_restore.py <kho.json> <câu hỏi.txt>."""
import gzip
import json
import math
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

MODEL = Path(__file__).with_name('accent_words.json.gz')
_TOKEN = re.compile(r'[^\W\d_]+|\d+(?:[.,/]\d+)*%?|[.,;:?!\n]')
_STOP = '<s>'
_NUMBER = '<so>'
_ASKS = '<hoi>'  # đầu câu hỏi: người dân mở đầu bằng "đóng", "nghỉ", văn bản luật thì không


def unaccent(word):
    word = word.replace('đ', 'd').replace('Đ', 'D')
    return ''.join(c for c in unicodedata.normalize('NFD', word) if not unicodedata.combining(c))


def _tokens(text):
    text = unicodedata.normalize('NFC', text.lower())
    return [_STOP if t in '.,;:?!\n' else _NUMBER if t[0].isdigit() else t for t in _TOKEN.findall(text)]


def build(laws, questions, question_weight=40):
    words, pairs, triples = Counter(), Counter(), Counter()
    for texts, weight, start in ((laws, 1, _STOP), (questions, question_weight, _ASKS)):
        for text in texts:
            row = [start, start, *_tokens(text), _STOP]
            words[start] += weight
            for at in range(1, len(row)):
                words[row[at]] += weight
                pairs[row[at - 1], row[at]] += weight
                if at > 1:
                    triples[row[at - 2], row[at - 1], row[at]] += weight
    words = {w: n for w, n in words.items() if n > 1 and len(w) < 12}
    # Chỉ giữ bộ chữ có chỗ còn phân vân: bỏ dấu ra một chữ viết được nhiều cách.
    ways = Counter(unaccent(w) for w in words)
    keep = lambda row: all(w in words for w in row) and any(ways[unaccent(w)] > 1 for w in row)  # noqa: E731
    return dict(words=words, pairs={' '.join(row): n for row, n in pairs.items() if n > 2 and keep(row)},
                triples={' '.join(row): n for row, n in triples.items() if n > 5 and keep(row)})


@lru_cache(maxsize=1)
def _model():
    data = json.loads(gzip.decompress(MODEL.read_bytes()))
    forms = defaultdict(list)
    for word in data['words']:
        forms[unaccent(word)].append(word)
    return data['words'], data['pairs'], data['triples'], forms, sum(data['words'].values())


def _score(before, left, word):
    words, pairs, triples, _, total = _model()
    pair = pairs.get(f'{left} {word}', 0)
    return math.log(0.5 * triples.get(f'{before} {left} {word}', 0) / (pairs.get(f'{before} {left}', 0) + 2)
                    + 0.42 * pair / (words.get(left, 0) + 5) + 0.08 * (words.get(word, 0) + 0.1) / total)


def restore(text):
    """Thêm dấu cho các chữ không dấu; chữ đã có dấu, chữ lạ và con số giữ nguyên."""
    forms = _model()[3]
    spans = list(_TOKEN.finditer(text))
    best, history = {(_ASKS, _ASKS): 0.0}, []
    for match in [*spans, None]:
        token = _tokens(match.group())[0] if match else _STOP
        fixed = token in (_STOP, _NUMBER) or not token.isascii()
        step, back = {}, {}
        for word in [token] if fixed else forms.get(token) or [token]:
            for (before, left), score in best.items():
                score += _score(before, left, word)
                if score > step.get((left, word), -math.inf):
                    step[left, word], back[left, word] = score, before
        history.append(back)
        best = dict(sorted(step.items(), key=lambda item: -item[1])[:24])
    state, chosen = max(best, key=best.get), []
    for back in reversed(history):
        chosen.append(state[1])
        state = back[state], state[0]
    out, last = [], 0
    for match, word in zip(spans, reversed(chosen[1:])):
        raw = match.group()
        if raw.isascii() and raw.isalpha() and word not in (_STOP, _NUMBER):
            word = word.upper() if raw.isupper() and len(raw) > 1 else word.capitalize() if raw[0].isupper() else word
        else:
            word = raw
        out += [text[last:match.start()], word]
        last = match.end()
    return ''.join(out) + text[last:]


if __name__ == '__main__':
    laws = [row['raw_text'] for row in json.load(open(sys.argv[1], encoding='utf-8'))]
    questions = Path(sys.argv[2]).read_text(encoding='utf-8').splitlines()
    MODEL.write_bytes(gzip.compress(json.dumps(build(laws, questions), ensure_ascii=False).encode(), mtime=0))
    print(MODEL, MODEL.stat().st_size)
