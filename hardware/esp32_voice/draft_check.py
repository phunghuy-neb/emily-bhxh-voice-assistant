"""Nhận ra lời đáp còn dính bản nháp của mô hình (tự nhắc lời dặn, chen tiếng Anh, liệt kê) và lấy lại phần trả lời thật."""
import re

MOST_WORDS = 120
_ENGLISH = (r"\blet's\b|\b(?:check|follow(?:ing)?|per) (?:the )?instructions?\b|\bconstraints?\b|\b\d+ sentences?\b|\bbullets?\b|\bfinal answer\b|\bdraft\b"
            r"|\bthe (?:user|question|context|answer|prompt)\b|\bwait,|\bmatches\b|\b(?:should|must|need to) (?:be|say|answer|mention|cite)\b")
_NOTES = (r'\b(?:câu hỏi|câu \d+|kết quả|căn cứ|trả lời|phân tích)\s*:\s|\bcâu hỏi của (?:bạn|người (?:dùng|hỏi)) (?:đã|là|có|chỉ)\b|\bngười dùng\b|\bchờ chút\b'
          r'|\btheo ngữ cảnh\b|\btrong ngữ cảnh\b|\blời dặn\b|\bdữ kiện tính sẵn\b|^biết vậy\b|(?:^|\s)[-*•] (?=\w)|\*\*')
_MARK = re.compile(f'{_ENGLISH}|{_NOTES}', re.I)
_GLUED = re.compile(r'[.?!)](?=(?:Có|Không|Chưa|Kịp|Bạn|Mỗi|Theo|Quỹ|Còn)\b)')


def marked(answer):
    """Có dấu vết bản nháp."""
    return bool(_MARK.search(answer))


def drafty(answer):
    """Có dấu vết bản nháp, hoặc dài hơn mức nghe được trong một lượt."""
    return marked(answer) or len(answer.split()) > MOST_WORDS


def final_part(answer):
    """Phần trả lời thật đứng sau bản nháp; rỗng khi không tách ra được."""
    for start in [found.end() for found in _GLUED.finditer(answer)][::-1]:
        rest = answer[start:].strip()
        if len(rest.split()) >= 8:
            return '' if drafty(rest) else rest
    return ''
