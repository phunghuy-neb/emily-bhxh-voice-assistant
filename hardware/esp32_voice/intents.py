"""Tầng 1: câu xã giao/ngoài phạm vi trả lời ngay, không tìm luật, không gọi Gemini."""
import re

from money import vnd
from itertools import count
from guidance import BENEFIT_WORDS
from persona import GREETING, introduction, normalized

DOMAIN = ('bao hiem', 'bhxh', 'bhyt', 'bhtn', 'luong', 'huu tri', 'nghi huu', 'thai san',
          'om dau', 'tu tuat', 'that nghiep', 'tro cap', 'vssid', 'nghi viec', 'sinh con',
          'tai nan', 'nghe nghiep', 'muc dong', 'muc huong', 'lao dong', 'so bao', 'mat viec',
          'sa thai', 'thoi viec', 'the thuong binh', 'the huu', 'thai chet luu', 'thai luu')
THANKS = ('cam on', 'thank')
BYE = ('tam biet', 'bye', 'hen gap lai')
# Câu chỉ gồm lời cảm ơn/tạm biệt và các từ đệm này mới là xã giao; còn chữ khác là đang hỏi tiếp.
FILLERS = {'a', 'nhe', 'nha', 'ok', 'vang', 'da', 'roi', 'ban', 'em', 'emily', 'nhieu', 'you', 'thanks',
           'xin', 'rat', 'lam', 'qua', 'chi', 'anh', 'co', 'toi', 'minh', 'chao', 'ha', 'nhieu'}
CAPABILITY = ('lam duoc gi', 'giup duoc gi', 'ho tro gi', 'biet gi', 'biet lam gi', 'lam nhung gi',
              'giup gi', 'lam gi duoc')
HOTLINE = ('tong dai', 'hotline', 'so dien thoai bao hiem', 'so dien thoai bhxh', 'goi so nao', 'goi so may', 'goi vao so nao')
# Câu xưng hô với Emily mới là hỏi Emily làm được gì ("Nhà nước hỗ trợ gì" là câu chính sách).
ADDRESS = {'ban', 'em', 'emily'}
HOTLINE_MAX_WORDS = 12
# Câu xin số tổng đài kèm lời chào, lời nhờ ("em đang thắc mắc, em cần số điện thoại BHXH, nhờ hướng dẫn giúp"):
# nhận tới 25 từ khi câu hỏi đúng con số (tầng A 29/11).
HOTLINE_ASK = re.compile(r'\bso (?:tong dai|hotline|dien thoai)\b|\b(?:tong dai|hotline)\b.{0,30}\b(?:so may|so nao|'
                         r'la gi|la so|bao nhieu)\b')
HOTLINE_ASK_MAX_WORDS = 25
# Hỏi số của một cơ quan, địa phương cụ thể thì đi tra cứu, không trả số tổng đài chung (M6 lỗi 15).
# Không dùng danh sách từ cho phép: lời đệm "vậy", "chút", "chưa rõ" làm 1.812 câu tổng đài chung bị sót (A13).
LOCAL_AGENCY = re.compile(r'\b(?:huyen|quan|tinh|thanh pho|tp|thi xa|thi tran|phuong|khu vuc|chi nhanh|co so|'
                          r'dia phuong|ha noi|hcm|ho chi minh|sai gon|da nang|hai phong|can tho)\b')
AGENCY_NAME = re.compile(r'(?:BHXH|bảo hiểm xã hội)\s+(?:của\s+|tại\s+|ở\s+)?(\w+)', re.I)


def _local_agency(text, words):
    """Câu nêu địa phương ("huyện Hoài Đức", "BHXH Hà Nam") hay cơ quan cụ thể sau chữ BHXH."""
    if LOCAL_AGENCY.search(words):
        return True
    return any(match.group(1)[0].isupper() and normalized(match.group(1)) not in ('viet', 'vn')
               for match in AGENCY_NAME.finditer(text))
HOTLINE_REPLY = 'Tổng đài chăm sóc khách hàng của BHXH Việt Nam là 1900 9068.'
# Trợ cấp thôi việc, mất việc làm do công ty trả theo BLLĐ, ngoài phạm vi bảo hiểm. Thử 15/12 (SM01): Gemini có
# khoản 2 Điều 46 trong ngữ cảnh nhưng vẫn tính 6 năm × nửa tháng, bỏ quy định trừ thời gian đã đóng BHTN.
# Câu có nhắc bảo hiểm ("đã nhận trợ cấp thôi việc có được hưởng thất nghiệp không") vẫn đi tìm luật.
# Chỉ thuật ngữ luật "trợ cấp mất việc làm": nói tắt "trợ cấp mất việc" thường là trợ cấp thất nghiệp (19/12).
LABOR_ALLOWANCE = re.compile(r'\btro cap (?:thoi viec|mat viec lam)\b')
INSURANCE_WORDS = ('bao hiem', 'bhxh', 'bhyt', 'bhtn', 'that nghiep', 'luong huu', 'nghi huu', 'huu tri',
                   'thai san', 'om dau', 'tu tuat', 'vssid', 'so bao', 'mot lan')
LABOR_ALLOWANCE_REPLY = (
    'Trợ cấp thôi việc và trợ cấp mất việc làm do công ty trả theo Bộ luật Lao động. '
    'Theo khoản 1 Điều 46 và khoản 1 Điều 47 Bộ luật Lao động số 45/2019/QH14, thôi việc thì mỗi năm làm việc được nửa tháng tiền lương. '
    'Mất việc làm thì mỗi năm được 01 tháng tiền lương, ít nhất bằng 02 tháng. '
    'Theo khoản 2 Điều 46 và khoản 2 Điều 47 Bộ luật này, thời gian đã đóng bảo hiểm thất nghiệp không được tính vào hai khoản trợ cấp này. '
    'Mình chỉ hỗ trợ các câu hỏi về bảo hiểm, nên số tiền cụ thể bạn hỏi bộ phận nhân sự của công ty.')
CAPABILITY_REPLY = ('Emily trả lời các câu hỏi về chính sách bảo hiểm xã hội, bảo hiểm y tế và bảo hiểm '
                    'thất nghiệp theo văn bản pháp luật hiện hành: điều kiện, mức đóng, mức hưởng, thủ tục. '
                    'Emily không xem được hồ sơ hay quá trình đóng của riêng bạn; việc đó bạn tra trên '
                    'ứng dụng VssID hoặc gọi tổng đài 1900 9068.')
OFF_TOPIC = ('thoi tiet', 'bong da', 'bai hat', 'hat cho', 'nau an', 'mon an', 'ke chuyen',
             'chuyen cuoi', 'gia vang', 'chung khoan', 'xo so', 'phim', 'tro choi', 'mua sam',
             # Tầng A 29/11: "kể truyện cổ tích về gia đình" không phải câu hỏi bảo hiểm hộ gia đình.
             'ke truyen', 'co tich', 'truyen cuoi', 'lam tho', 'tho tinh', 'nghe tho', 'viet tho', 'doc tho')
REPLIES = {
    'thanks': ['Không có gì ạ. Bạn cần hỏi thêm cứ gọi mình nhé!',
               'Không có gì đâu. Mình luôn sẵn sàng hỗ trợ bạn.',
               'Không có gì ạ. Chúc bạn một ngày tốt lành!'],
    'bye': ['Tạm biệt bạn. Khi cần hỏi về bảo hiểm xã hội, cứ gọi Emily nhé!',
            'Tạm biệt và hẹn gặp lại bạn nhé!'],
    'off_topic': ['Mình chỉ hỗ trợ các câu hỏi về bảo hiểm xã hội thôi. Bạn cần hỏi gì về bảo hiểm cứ nói nhé.',
                  'Câu này nằm ngoài phạm vi của mình. Mình có thể giúp bạn về bảo hiểm xã hội, bảo hiểm y tế và thất nghiệp.'],
}
_turns = {name: count() for name in REPLIES}


def _reply(name):
    options = REPLIES[name]
    return options[next(_turns[name]) % len(options)]


def _only_courtesy(words, phrases):
    if not any(key in words for key in phrases):
        return False
    rest = re.sub('|'.join(r'\b' + key + r'\w*' for key in phrases), ' ', words)
    return all(word in FILLERS for word in rest.split())


def match_intent(text):
    """Trả câu trả lời có sẵn, hoặc None nếu cần tìm luật."""
    greeting = introduction(text)
    if greeting:
        return greeting
    words = normalized(text)
    # Hỏi số tổng đài; câu dài có nêu chế độ ("gọi tổng đài không được, nộp hồ sơ thai sản ở đâu") là câu chính sách.
    count = len(words.split())
    if (any(key in words for key in HOTLINE) and not any(key in words for key in BENEFIT_WORDS)
            and not _local_agency(text, words)
            and (count <= HOTLINE_MAX_WORDS or (count <= HOTLINE_ASK_MAX_WORDS and HOTLINE_ASK.search(words)))):
        return HOTLINE_REPLY
    if LABOR_ALLOWANCE.search(words) and not any(key in words for key in INSURANCE_WORDS):
        return LABOR_ALLOWANCE_REPLY
    if any(key in words for key in DOMAIN):
        return None
    # So cả cụm từ: "chưa biết? giúp em" không phải "biết gì" (tầng A 29/11).
    if any(f' {key} ' in f' {words} ' for key in CAPABILITY) and ADDRESS & set(words.split()):
        return CAPABILITY_REPLY
    if _only_courtesy(words, THANKS):
        return _reply('thanks')
    if _only_courtesy(words, BYE):
        return _reply('bye')
    if any(key in words for key in OFF_TOPIC):
        return _reply('off_topic')
    return None


_TELL = {'huu_tri': 'lương hưu', 'that_nghiep': 'trợ cấp thất nghiệp', 'om_dau': 'chế độ ốm đau', 'thai_san': 'chế độ thai sản',
         'tai_nan_lao_dong': 'chế độ tai nạn lao động', 'mot_lan': 'bảo hiểm xã hội một lần', 'tu_nguyen': 'bảo hiểm xã hội tự nguyện', 'tu_tuat': 'chế độ tử tuất'}
_BASIS = re.compile(r'(?:(?:khoản \d+ )?Điều \d+\w? )(?:Bộ luật|Luật|Nghị định|Thông tư)[^.,;?]*?số \d[\w/-]+')


def _told_back(case):
    """Người hỏi muốn nghe lại điều chính mình đã kể."""
    def month(value):
        return f'tháng {int(value[5:7])} năm {value[:4]}' if len(value) >= 7 else f'năm {value}'
    facts, said = case.facts, []
    for key, say in (('gioi', str), ('sinh', lambda value: f'sinh {month(value)}'), ('tuoi', lambda value: f'{value} tuổi'),
                     ('dong_tu', lambda value: f'đóng từ {month(value)}'),
                     ('dong_thang', lambda value: 'đóng ' + ' '.join(part for part in (f'{value // 12} năm' if value >= 12 else '', f'{value % 12} tháng' if value % 12 else '') if part)),
                     ('luong', lambda value: f'lương {vnd(value)}'), ('nghi_viec', lambda value: f'nghỉ việc {month(value)}'),
                     ('sinh_con', lambda value: f'sinh con {month(value)}'), ('suy_giam', lambda value: f'suy giảm {value}%')):
        if facts.get(key):
            said.append(say(facts[key]))
    if not said:
        return 'Mình chưa nghe bạn nói số liệu nào. Bạn nói lại giúp mình nhé.'
    whom = '' if case.person == 'bạn' else f' về {case.person}'
    return f"Bạn đã nói{whom}: {', '.join(said)}. Số nào chưa đúng thì bạn nói lại nhé."


def talk_reply(case, last_answer=''):
    """Lời đáp cho câu không hỏi về bảo hiểm (chào, cảm ơn, chê, chỉ kể về mình); None nếu là câu hỏi thật."""
    if case.kind == 'chao':
        return 'Mình đang nghe đây, bạn hỏi đi nhé.' if last_answer.startswith(GREETING[:9]) else GREETING
    if case.kind in ('cam_on', 'tam_biet', 'ngoai'):
        return _reply({'cam_on': 'thanks', 'tam_biet': 'bye', 'ngoai': 'off_topic'}[case.kind])
    if case.kind == 'khen':
        return 'Cảm ơn bạn. Bạn cần hỏi thêm về bảo hiểm cứ nói nhé.'
    if case.kind == 'che':
        basis = _BASIS.search(last_answer or '')
        if basis:
            return f'Câu vừa rồi mình dựa theo {basis[0]}. Nếu có số liệu nào chưa đúng với bạn, bạn nói lại để mình tính lại nhé.'
        return 'Xin lỗi vì mình trả lời chưa đúng ý bạn. Bạn nói lại giúp mình điều bạn cần biết nhé.'
    if case.kind == 'hoi_emily':
        return ('Mình là Emily, trợ lý tư vấn bảo hiểm xã hội, bảo hiểm y tế và thất nghiệp. Mình trả lời theo văn bản luật và nói rõ căn cứ. '
                'Mình không xem được hồ sơ riêng của bạn.')
    if case.kind == 'nhac':
        return _told_back(case)
    if case.kind == 'ke':
        topic = _TELL.get(case.topic)
        return (f'Vâng, mình nhớ rồi. Về {topic}, bạn muốn biết có đủ điều kiện không, được bao nhiêu tiền hay thủ tục thế nào?' if topic else
                'Vâng, mình nhớ rồi. Bạn muốn hỏi về lương hưu, bảo hiểm xã hội một lần hay chế độ nào?')
    return None
