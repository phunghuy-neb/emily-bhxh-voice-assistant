"""Câu Emily không tự trả lời được (app, tài khoản, hồ sơ riêng): chỉ đúng nơi hỗ trợ."""
import re

from persona import normalized

# Không có "tài khoản": "nhận tiền qua tài khoản ngân hàng" là câu chính sách.
# Gồm các cách gõ sai tên VssID gặp trên cổng hỏi đáp BHXH.
APP_WORDS = ('vssid', 'vsside', 'vissd', 'vss', 'vss id', 'app', 'aap', 'ung dung', 'phan mem', 'mat khau',
             'dang nhap', 'otp', 'email')
# Câu có nêu chế độ thì vẫn là câu hỏi chính sách ("VssID có hiện thời gian hưởng thai sản không").
BENEFIT_WORDS = ('thai san', 'om dau', 'huu', 'that nghiep', 'tu tuat', 'mai tang', 'tro cap',
                 'muc dong', 'muc huong', 'dieu kien', 'tai nan', 'mot lan', '1 lan', 'sinh con')
PROGRESS_WORDS = ('chua nhan', 'chua ve', 'chua co tien', 'chua thay', 'tien chua', 'chua lay',
                  'chua duoc giai quyet', 'so so', 'qua trinh dong', 'qua trinh tham gia',
                  'lich su dong', 'chot day du', 'da duoc chot')
# "mất 2 năm bảo hiểm", "mất hết quá trình": dữ liệu đóng của riêng người hỏi.
LOST_RECORD = re.compile(r'\bmat (?:(?:het |\d+ )(?:nam|thang)|(?:het )?qua trinh)\b(?! (?:truoc|nay|roi))')
# Hồi quy moi8 (GQ083, GQ087): hồ sơ của riêng người hỏi bị trả lại, thẻ chưa cập nhật sau khi đóng.
# Nhắc "hồ sơ của em" để nhờ tính thì không phải hỏi tình trạng hồ sơ.
_MY_FILE = r'\bho so (?:\w+ ){0,3}cua (?:toi|tui|em|minh|anh|chi)\b'
OWN_FILE = re.compile(rf'{_MY_FILE}.{{0,40}}\b(?:(?:den|toi) dau|sao roi|the nao roi|xong|duyet|tinh trang|chua (?:giai quyet|co|thay))\b'
                      rf'|\b(?:xem|kiem tra|tra cuu|tinh trang)\b.{{0,25}}{_MY_FILE}|\b(?:bi tra (?:lai|ve)|chua cap nhat)\b')
APP_REPLY = ('Emily không xem được tài khoản và dữ liệu cá nhân của bạn. Bạn kiểm tra trên ứng dụng '
             'VssID hoặc gọi tổng đài BHXH 1900 9068 để được hỗ trợ.')
# "kiểm tra công ty có đóng bảo hiểm cho tôi không" (NT021, 28/11): người hỏi tự tra được trên VssID.
CHECK_EMPLOYER = re.compile(r'\b(?:kiem tra|tra cuu|biet|xem)\b.{0,30}\b(?:cong ty|cty|don vi)\b.{0,15}'
                            r'\b(?:co dong|da dong|dong du|dong cho)\b')
CHECK_NOTE = ('Để biết công ty có đóng đủ cho bạn không, bạn tra cứu quá trình đóng trên ứng dụng VssID '
              'hoặc gọi tổng đài BHXH 1900 9068.')
# C15 M6-15: hỏi số điện thoại, địa chỉ cơ quan BHXH địa phương — Emily không có danh bạ từng nơi.
CONTACT = re.compile(r'\b(?:so dien thoai|sdt|hotline|duong day nong|dia chi)\b.{0,30}\b(?:bhxh|bao hiem xa hoi)\b')
CONTACT_NOTE = ('Emily chưa có số điện thoại của từng cơ quan bảo hiểm xã hội địa phương. Bạn gọi tổng đài 1900 9068 '
                'để được hỗ trợ và hỏi nơi liên hệ gần bạn.')
PERSONAL_NOTE = ('Để biết tình trạng hồ sơ của riêng bạn, bạn liên hệ cơ quan BHXH nơi nộp hồ sơ '
                 'hoặc gọi 1900 9068.')

# "mã hồ sơ" khác "mà hồ sơ nộp ở đâu": bỏ dấu thì giống nhau nên xét trên chữ có dấu.
FILE_CODE = re.compile(r'\bm[ãa] hồ sơ|\bma ho so\b', re.I)


def _has(words, keys):
    padded = f' {words} '
    return any(f' {key} ' in padded for key in keys)


# "bị trừ tiền mà tra app không thấy đóng" (P20 23/12) là hỏi quyền lợi khi công ty không nộp, không phải hỏi cách dùng ứng dụng.
UNPAID_TALK = re.compile(r'\b(?:tru (?:tien|luong)|no bao hiem|no bhxh|khong (?:thay )?dong)\b')


def app_reply(text: str) -> str | None:
    words = normalized(text)
    if UNPAID_TALK.search(words):
        return None
    if _has(words, APP_WORDS) and not _has(words, BENEFIT_WORDS):
        return APP_REPLY
    return None


# "Chưa nhận BHXH một lần" là hoàn cảnh để tính, không phải hồ sơ bị chậm.
_NEVER_TAKEN = re.compile(r'\bchua (?:nhan|rut|huong)(?: \w+){0,5} (?:mot|1) lan\b|\bchua (?:nhan|huong)(?: \w+){0,4} lan nao\b')


def personal_note(text: str) -> str | None:
    words = _NEVER_TAKEN.sub(' ', normalized(text))
    if FILE_CODE.search(text) or _has(words, PROGRESS_WORDS) or LOST_RECORD.search(words) or OWN_FILE.search(words):
        return PERSONAL_NOTE
    if CONTACT.search(words):
        return CONTACT_NOTE
    return CHECK_NOTE if CHECK_EMPLOYER.search(words) else None


def has_app_words(text: str) -> bool:
    return _has(normalized(text), APP_WORDS)
