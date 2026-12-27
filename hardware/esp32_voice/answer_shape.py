"""Hình của lời đáp đã chốt 23/12: kết quả trước, rồi vì sao kèm căn cứ, rồi điều cần làm.

Gemini được dặn viết thẳng như vậy (adaptive_prompt.SYSTEM_PROMPT); lớp này sửa câu vẫn mở bằng "Theo ..." và câu do mã ghép.
"""
import re

SENTENCE_BREAK = re.compile(r'(?<=[.?!])\s+(?=[^\W\d_]|\d)')
_DOCUMENT = r'(?:Bộ luật|Luật|Nghị định|Thông tư(?: liên tịch)?|Quyết định|Công văn|Nghị quyết|Văn bản hợp nhất)'
_OPENING = re.compile(rf'^(Cũng theo|Theo) ((?:(?!\. )[^?!])*?{_DOCUMENT}(?:(?!\. )[^?!])*?\bsố \d+(?:/[\w-]+)+), (?=\S)', re.I)
LONG = 22  # Câu kết quả dài hơn thế thì căn cứ đứng thành câu riêng cho dễ nghe.
_OFFER = re.compile(r'\b(?:có )?(?:muốn|cần)\b[^?]*\b(?:biết|tìm hiểu|hỏi|nghe|mình|emily|hướng dẫn|tư vấn|giải thích|yêu cầu)\b[^?]*\bkhông\b[^?]*\?$'
                    r'|\bđã (?:chuẩn bị|xác định|nắm|rõ|hiểu)\b[^?]*\bchưa\b[^?]*\?$', re.I)


def result_first(answer: str) -> str:
    """"Theo L, kết quả. ..." -> "Kết quả, theo L. ...". Căn cứ ở lại đúng câu của nó: câu sau có khi thuộc điều luật khác."""
    opening = _OPENING.match(answer)
    if not opening:
        return answer
    first, *rest = SENTENCE_BREAK.split(answer[opening.end():].strip())
    result = first[:1].upper() + first[1:].rstrip('.!')
    if first.endswith('?'):
        return answer
    basis = f'. Căn cứ là {opening[2]}.' if len(result.split()) > LONG else f', {opening[1].lower()} {opening[2]}.'
    return ' '.join([result + basis, *rest])


_YES = re.compile(r'^(?:Có|Vâng), (?!nếu\b)(\w)')
_YES_OR_NO = re.compile(r'\b(?:không|chưa|đúng|phải|à|ạ|hả|hở|chứ|nhỉ)\b', re.I)
_ASKED_BACK = re.compile(r'(?:\b(?:có|đã)\b[^.?!]*\b(?:không|chưa)'
                         r'|^(?:Vậy )?(?:Bạn|Anh|Chị|Vợ|Chồng|Bố|Mẹ|Lương)\b(?! (?:nên|cần|hãy|phải|nộp))[^.?!]*'
                         r'(?:\b(?:nào|gì|bao nhiêu|mấy)(?: \w+)?(?: vậy| rồi| ạ| thế)?|\bhay (?!đều)[^.?!]*(?<!được)))\.$')


def right_marks(answer: str, question: str) -> str:
    """Hỏi "bao nhiêu" thì không mở bằng "Có,"; câu cuối hỏi lại người nghe thì phải có dấu hỏi để loa đọc đúng giọng."""
    if question and not _YES_OR_NO.search(question):
        answer = _YES.sub(lambda found: found[1].upper(), answer)
    *rest, last = SENTENCE_BREAK.split(answer.strip())
    return ' '.join([*rest, last[:-1] + '?' if rest and _ASKED_BACK.search(last) else last])


def drop_offer(answer: str) -> str:
    """Bỏ câu mời "bạn có muốn biết thêm ... không?"; câu hỏi dữ kiện còn thiếu thì giữ."""
    sentences = SENTENCE_BREAK.split(answer.strip())
    kept = [sentence for sentence in sentences if not _OFFER.search(sentence)]
    return ' '.join(kept) if kept else answer


_FEAR = re.compile(r'\b(?:bị (?:loại|cắt|trừ|mất|từ chối)|không (?:được|đủ|còn)|mất (?:quyền|hết|trắng)|trễ|muộn|quá hạn|hết hạn)\b[^?]*\b(?:đúng|phải) không\b[^?]*\?*$', re.I)
_DENIES = re.compile(r'\b(?:không|chưa|trễ|muộn|mất|quá|hết|bị|thiếu)\b', re.I)


_YES_NO = re.compile(r'\b(?:không|chưa|đúng|phải|chứ|hả|à|sao|nhỉ|ư)(?: (?:ạ|em|chị|anh|bạn|vậy))?\s*\?|\bcó phải\b', re.I)


def clear_lead(answer: str, question: str) -> str:
    """Hỏi "tôi bị loại đúng không" mà kết quả là được thì "Có, bạn được" nghe thành đúng là bị loại."""
    first = SENTENCE_BREAK.split(answer)[0]
    asked = SENTENCE_BREAK.split(question.strip())[-1]
    if first.startswith('Không, ') and '?' in question and not any(_YES_NO.search(part) for part in re.findall(r'[^.?!]*\?', question)):
        rest = answer[7:]
        if rest.startswith('vì ') and ' nên ' not in first and len(rest) > len(first) - 6:
            rest = answer[len(first):].strip()
        return rest[:1].upper() + rest[1:]
    if first.startswith('Có, ') and _FEAR.search(asked) and not _DENIES.search(first):
        return f'Không, {answer[4:]}'
    return answer
