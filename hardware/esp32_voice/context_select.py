"""Select diverse source chunks while retaining their ranked order."""
import os
import re
import unicodedata
from collections import Counter
from dataclasses import replace

# Đo 10/12/2026 trên 206 câu có Điều gốc: giới hạn 2 đoạn/văn bản làm mất Điều thứ ba của Luật 41
# (81,6% câu có Điều đúng trong ngữ cảnh); 2 đoạn/Điều và 3 đoạn/văn bản: 84,0%.
MAX_PER_SOURCE = 3
MAX_PER_ARTICLE = 2
# Đo 18/12/2026 trên kho 8.988 đoạn: 391/1.056 Điều có từ 3 đoạn trở lên dài không quá 1.500 ký tự
# (Điều 25 BLLĐ: 5 đoạn, 830 ký tự). Phần thêm cho mỗi câu hỏi tối đa 1.500 ký tự, khoảng 400 token.
SHORT_ARTICLE_CHARS = 1500
COMPLETION_BUDGET_CHARS = 1500
MAX_ARTICLE_CHUNKS = 12


def named_sources(question: str, sources: list[str]) -> set[str]:
    numbers = set(re.findall(r'(?<!\d)\d+/\d{4}(?!\d)',
                             unicodedata.normalize('NFC', question)))
    return {
        source for source in sources
        if numbers.intersection(
            number.replace('-', '/')
            for number in re.findall(r'(?<!\d)\d+-\d{4}(?!\d)',
                                     unicodedata.normalize('NFC', source))
        )
    }


def _article(chunk) -> tuple:
    match = re.search(r'Điều\s+(\d+)', unicodedata.normalize('NFC', getattr(chunk, 'dieu', '') or ''))
    return (chunk.source_file, match.group(1) if match else ('đoạn', getattr(chunk, 'chunk_id', id(chunk))))


_VOLUNTARY = re.compile(r'tự nguyện|tự do|tự đóng|nội trợ|nông dân|buôn bán|ở nhà', re.I)


def drop_voluntary_twins(chunks: list, texts) -> list:
    """Bỏ Điều về bảo hiểm tự nguyện (Chương VI Luật 41/2024) khi Điều cùng tên của bảo hiểm bắt buộc đã có mặt.

    Mười cặp Điều trùng tên (66/99 mức lương hưu, 64/98 điều kiện...) làm câu hỏi chung bị dẫn sang Điều dành cho
    người tham gia tự nguyện. Câu có nhắc bảo hiểm tự nguyện hoặc người tự đóng thì giữ cả hai.
    """
    if any(_VOLUNTARY.search(unicodedata.normalize('NFC', text or '')) for text in texts):
        return chunks

    def place(chunk):
        original = getattr(chunk, 'original', chunk)
        source = unicodedata.normalize('NFC', getattr(original, 'source_file', '') or '')
        if '41-2024-QH15' not in source:
            return None, ''
        title = unicodedata.normalize('NFC', getattr(original, 'dieu', '') or '').partition('.')[2].strip().lower()
        # "Mức trợ cấp tuất một lần" (Điều 89) và "Trợ cấp tuất một lần" (Điều 110) là một cặp.
        return (getattr(original, 'chuong', '') or '').strip(), title.removeprefix('mức ')

    places = [place(chunk) for chunk in chunks]
    compulsory = {title for chapter, title in places if chapter == 'Chương V' and title}
    return [chunk for chunk, (chapter, title) in zip(chunks, places)
            if not (chapter == 'Chương VI' and title in compulsory)]


def diversify(chunks: list, k: int, question: str,
              max_per_source: int = MAX_PER_SOURCE, max_per_article: int = MAX_PER_ARTICLE) -> list:
    if k <= 0:
        return []
    originals = [getattr(chunk, 'original', chunk) for chunk in chunks]
    sources = [original.source_file for original in originals]
    uncapped = named_sources(question, sources)
    counts = Counter()
    per_article = Counter()
    selected = []
    skipped = []
    for index, (source, original) in enumerate(zip(sources, originals)):
        article = _article(original)
        if per_article[article] < max_per_article and (source in uncapped or counts[source] < max_per_source):
            selected.append(index)
            counts[source] += 1
            per_article[article] += 1
            if len(selected) == k:
                break
        else:
            skipped.append(index)

    # Fill from skipped candidates, then restore the input ranking.
    selected.extend(skipped[:k - len(selected)])
    return [chunks[index] for index in sorted(selected)]


_OFF = ('0', 'false', 'off', 'no')


def article_fetcher(client, retrieval, environ=os.environ):
    """Hàm lấy mọi đoạn cùng văn bản và Điều cho `complete_short_articles`, dùng chung cho dịch vụ và công cụ đo.

    Trả None (tắt bước bổ sung) khi ARTICLE_COMPLETION là 0/false/off/no; mặc định bật.
    Bộ lọc lấy lúc gọi vì bộ lọc hiệu lực có thể được gắn sau khi dựng engine.
    """
    if environ.get('ARTICLE_COMPLETION', '1').strip().lower() in _OFF:
        return None

    def fetch(original):
        return retrieval.expand_same_article(client, [original], max_seed_articles=1,
                                             max_siblings_per_article=retrieval.MAX_SIBLINGS_PER_ARTICLE,
                                             base_filter=retrieval.build_filter())
    return fetch


def _clause_number(original) -> int:
    match = re.match(r'\s*(\d+)\s*\.', getattr(original, 'khoan', '') or '')
    return int(match.group(1)) if match else 0


def _as_sent(template, original):
    """Đoạn thêm vào dùng nguyên văn, cùng kiểu với các đoạn đã qua hậu xử lý."""
    changes = {'original': original, 'final_text': original.raw_text}
    if hasattr(template, 'is_compressed'):
        changes['is_compressed'] = False
    return replace(template, **changes)


def complete_short_articles(chunks: list, fetch_article, max_article_chars: int = SHORT_ARTICLE_CHARS,
                            budget: int = COMPLETION_BUDGET_CHARS,
                            max_article_chunks: int = MAX_ARTICLE_CHUNKS,
                            min_present: int = MAX_PER_ARTICLE) -> list:
    """Đưa đủ các khoản của Điều ngắn đã chạm giới hạn đoạn trong ngữ cảnh, xếp theo thứ tự khoản.

    Kho cắt mỗi khoản một đoạn và `diversify` giữ tối đa 2 đoạn mỗi Điều, nên Điều liệt kê nhiều trường hợp
    chỉ còn một phần (SM07, 18/12: Điều 25 BLLĐ thiếu mức 30 ngày và 6 ngày làm việc). Điều mới có 1 đoạn
    không bị giới hạn đó cắt, nên không được bổ sung.
    `fetch_article(original)` trả mọi đoạn cùng văn bản và cùng Điều với `original`.
    """
    if not fetch_article:
        return chunks
    originals = [getattr(chunk, 'original', chunk) for chunk in chunks]
    present = {getattr(original, 'chunk_id', None): chunk for chunk, original in zip(chunks, originals)}
    in_context = Counter(_article(original) for original in originals)
    completed, checked = {}, set()
    for chunk, original in zip(chunks, originals):
        article = _article(original)
        if isinstance(article[1], tuple) or article in checked or in_context[article] < min_present:
            continue
        checked.add(article)
        whole = [part for part in (fetch_article(original) or []) if _article(part) == article]
        missing = [part for part in whole if part.chunk_id not in present]
        cost = sum(len(part.raw_text or '') for part in missing)
        if (not missing or len(whole) > max_article_chunks or cost > budget
                or sum(len(part.raw_text or '') for part in whole) > max_article_chars):
            continue
        budget -= cost
        completed[article] = (chunk, sorted(whole, key=_clause_number))
    if not completed:
        return chunks
    result, placed = [], set()
    for chunk, original in zip(chunks, originals):
        article = _article(original)
        if article not in completed:
            result.append(chunk)
            continue
        template, whole = completed[article]
        if article not in placed:
            placed.add(article)
            result.extend(present.get(part.chunk_id) or _as_sent(template, part) for part in whole)
        # Cùng số Điều nhưng khác chuỗi tiêu đề thì không nằm trong `whole`: giữ nguyên chỗ cũ.
        if all(part.chunk_id != getattr(original, 'chunk_id', None) for part in whole):
            result.append(chunk)
    return result
