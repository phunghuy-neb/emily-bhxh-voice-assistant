"""Số Điều của những đoạn mà kho không ghi được.

Tệp Luật-84-2015-QH13.doc đánh số Điều tự động nên cả 374 đoạn trong kho đều có dieu = "Chưa xác định"; Gemini đọc thành
"Điều khoản chưa xác định" (Y25 23/12). Lấy số Điều bằng cách tìm đoạn đó trong nguyên văn, không sửa kho.
"""
import copy
import re
from functools import lru_cache
from pathlib import Path

SOURCE = Path(__file__).with_name('kho') / 'nguyen_van'
UNKNOWN = 'Chưa xác định'
_HEADING = re.compile(r'Điều \d+[a-z]?\.')


def _plain(text: str) -> str:
    return re.sub(r'\W+', '', text).lower()


@lru_cache(maxsize=None)
def _articles(file: str) -> tuple[tuple[str, str], ...]:
    source = (SOURCE / file).with_suffix('.txt')
    if not source.exists():
        return ()
    found = []
    for line in source.read_text(encoding='utf-8').splitlines():
        if _HEADING.match(line):
            found.append([line.strip(), []])
        elif found:
            found[-1][1].append(_plain(line))
    return tuple((title, '\n'.join(body)) for title, body in found)


@lru_cache(maxsize=4096)
def article_of(file: str, raw_text: str) -> str:
    """Tên đầy đủ của Điều chứa mọi dòng trong đoạn; '' nếu không có hoặc nhiều Điều cùng có."""
    articles = _articles(file)
    # Cuối đoạn hay dính tên của Điều, Chương kế tiếp (không có số): không phải nội dung để so.
    names = {_plain(_HEADING.sub('', title)) for title, _ in articles}
    lines = [plain for line in raw_text.splitlines() if (plain := _plain(line)) and plain not in names and not line.strip().isupper()]
    titles = [title for title, body in articles if lines and all(line in body for line in lines)]
    return titles[0] if len(titles) == 1 else ''


@lru_cache(maxsize=4096)
def with_headings(file: str, raw_text: str) -> str:
    """Đoạn vắt qua nhiều Điều: ghi số vào trước tên Điều có nội dung ngay trong đoạn (W05 23/12: Điều 53 chỉ còn cái tên)."""
    names = {}
    for title, body in _articles(file):
        names.setdefault(_plain(_HEADING.sub('', title)), []).append((_HEADING.match(title)[0], body))
    lines = raw_text.splitlines()
    for index, line in enumerate(lines[:-1]):
        found = [number for number, body in names.get(_plain(line), ()) if _plain(lines[index + 1]) in body]
        if len(found) == 1:
            lines[index] = f'{found[0]} {line.strip()}'
    return '\n'.join(lines)


def numbered(chunk):
    """Bản sao của đoạn có số Điều đã tìm được; đoạn đã có số thì giữ nguyên."""
    original = getattr(chunk, 'original', chunk)
    if (getattr(original, 'dieu', '') or UNKNOWN) != UNKNOWN:
        return chunk
    file, raw_text = getattr(original, 'source_file', '') or '', getattr(original, 'raw_text', '') or ''
    title, text = article_of(file, raw_text), with_headings(file, raw_text)
    if not title and text == raw_text:
        return chunk
    found = copy.copy(original)
    found.dieu, found.raw_text = title or UNKNOWN, text
    if original is chunk:
        return found
    whole = copy.copy(chunk)
    whole.original = found
    return whole
