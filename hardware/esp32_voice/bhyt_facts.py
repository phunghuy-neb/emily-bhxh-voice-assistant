"""Dữ kiện nêu sẵn về bảo hiểm y tế: mức hưởng khi khám đúng quy định và nhóm do cơ quan BHXH đóng.

Điều 22 Luật BHYT ghi mức hưởng theo mã nhóm của Điều 12 ("điểm a khoản 2 Điều 12"...). Gemini không nối được mã
với người hỏi nên trả lời người hưởng lương hưu 80%, trẻ dưới 6 tuổi 80% (chẩn đoán 28/11/2026).
"""
import re

from money import REFERENCE_LEVEL, vnd
from spoken_quantities import money_mentions, normalize

LAW = 'Luật Bảo hiểm y tế, Văn bản hợp nhất số 40/VBHN-VPQH'

_BHYT = re.compile(r'bhyt|bảo hiểm y tế|thẻ (?:bảo hiểm|bh|hưu trí|hưu|thương binh|người có công|cựu chiến binh|hộ nghèo|cận nghèo)\b', re.I)
_TREAT = re.compile(r'khám|chữa bệnh|điều trị|nằm viện|nhập viện|viện phí|mức hưởng|thanh toán|chi trả|được trả', re.I)
_HOW_MUCH = re.compile(r'phần trăm|%|bao nhiêu|mấy|mức hưởng|hưởng thế nào|được trả|chi trả', re.I)
# Mức đóng, giá thẻ: chủ đề khác. Khám không đúng nơi đăng ký, cấp cứu: khoản 4, khoản 5 Điều 22 có tỷ lệ riêng.
_NOT_RATE = re.compile(r'\bđóng\b|\bmua\b|trái tuyến|sai tuyến|không đúng nơi|khác tỉnh|tỉnh khác|cấp cứu|vượt tuyến|'
                       r'tự (?:đi )?khám|tuyến tỉnh|tuyến huyện|tuyến trung ương|chuyên sâu|chuyển viện|chuyển tuyến|'
                       r'giấy chuyển', re.I)
# "nội trú đúng tuyến chuyên sâu" (tầng A 29/11) là khám đúng quy định, vẫn áp khoản 1 Điều 22.
_CORRECT_ROUTE = re.compile(r'(?<!không )(?<!chưa )(?:đúng tuyến|đúng nơi đăng ký|có giấy chuyển)', re.I)
_NEGATED_ROUTE = re.compile(r'(?:không|chưa)\s+(?:đi\s+)?(?:đúng tuyến|đúng nơi đăng ký|có giấy chuyển)', re.I)
_RATE_WORDS = re.compile(r'tỷ lệ|tỉ lệ|phần trăm|%|chi trả theo mức|mức hưởng', re.I)
_CHILD_AGE = re.compile(r'(?:con|bé|cháu|trẻ|em bé)\D{0,20}?(\d+)\s*tuổi', re.I)
_MONTH_AGE = re.compile(r'(\d+)\s*tháng tuổi', re.I)
_INFANT = re.compile(r'trẻ (?:em )?dưới 6 tuổi|sơ sinh', re.I)
_RELATIVE_MARTYR = re.compile(r'thân nhân (?:của )?liệt sĩ', re.I)
_RELATIVE_MERIT = re.compile(r'thân nhân (?:của )?người có công', re.I)
_MERIT = re.compile(r'người có công|cựu chiến binh|thương binh|bệnh binh', re.I)
_NEAR_POOR = re.compile(r'cận nghèo', re.I)
_POOR = re.compile(r'hộ (?:gia đình )?nghèo', re.I)
_PENSION = re.compile(r'lương hưu|hưu trí(?! xã hội)|nghỉ hưu|mất sức lao động', re.I)
_STUDENT = re.compile(r'học sinh|sinh viên', re.I)
_EVERYONE = re.compile(r'ai cũng|mọi người|tất cả', re.I)
_FIVE_YEARS = re.compile(r'(?<!chưa đủ )(?<!chưa )(?<!dưới )(?<!không đủ )(?<!chưa tới )\b(?:5 năm|năm năm)', re.I)

_GENERAL = (f'Theo khoản 1 Điều 22 {LAW}, mức hưởng khi khám bệnh, chữa bệnh đúng quy định phụ thuộc nhóm đối tượng. '
            'Quỹ thanh toán 100% chi phí trong phạm vi được hưởng cho các nhóm tại điểm a. '
            'Đó là trẻ em dưới 6 tuổi, người có công với cách mạng, cựu chiến binh, người thuộc hộ nghèo, người hưởng trợ cấp xã hội hằng tháng. '
            'Mức 95% dành cho các nhóm tại điểm đ. '
            'Đó là người hưởng lương hưu, trợ cấp mất sức lao động hằng tháng, thân nhân người có công và người thuộc hộ cận nghèo. '
            'Mức 80% dành cho các đối tượng khác tại điểm e. '
            'Đó là người lao động, học sinh, sinh viên, người tham gia theo hộ gia đình.')
_EXTRA_100 = ('Ngoài ra, theo các điểm b, c và d khoản 1 Điều 22 Luật này, có các trường hợp mọi người tham gia đều được thanh toán 100%. '
              'Trường hợp thứ nhất là chi phí một lần khám thấp hơn mức Chính phủ quy định. '
              'Trường hợp thứ hai là khám tại cơ sở thuộc cấp khám bệnh, chữa bệnh ban đầu như trạm y tế. '
              'Trường hợp thứ ba là đã tham gia bảo hiểm y tế 5 năm liên tục trở lên và đủ điều kiện cùng chi trả. '
              'Số tiền cùng chi trả trong năm phải lớn hơn 6 lần mức tham chiếu. '
              'Theo khoản 2 Điều 22 Luật này, người thuộc nhiều nhóm thì hưởng theo nhóm có quyền lợi cao nhất.')

# (điểm của khoản 1 Điều 22, tỷ lệ, nhóm, mã nhóm tại Điều 12)
_CHILD = ('a', '100%', 'trẻ em dưới 6 tuổi', 'điểm h khoản 3 Điều 12')
_GROUPS = (
    (_RELATIVE_MARTYR, ('a', '100%', 'thân nhân của liệt sĩ', 'điểm i khoản 3 Điều 12')),
    (_RELATIVE_MERIT, ('đ', '95%', 'thân nhân của người có công với cách mạng', 'điểm k khoản 3 Điều 12')),
    (_MERIT, ('a', '100%', 'người có công với cách mạng, cựu chiến binh', 'điểm e khoản 3 Điều 12')),
    (_NEAR_POOR, ('đ', '95%', 'người thuộc hộ gia đình cận nghèo', 'điểm a khoản 4 Điều 12')),
    (_POOR, ('a', '100%', 'người thuộc hộ gia đình nghèo', 'điểm o khoản 3 Điều 12')),
    (_PENSION, ('đ', '95%', 'người đang hưởng lương hưu, trợ cấp mất sức lao động hằng tháng', 'điểm a khoản 2 Điều 12')),
    (_STUDENT, ('e', '80%', 'học sinh, sinh viên', 'điểm b khoản 4 Điều 12')),
)


def _group(text: str):
    months = _MONTH_AGE.search(text)
    if _INFANT.search(text) or (months and int(months.group(1)) < 72):
        return _CHILD
    age = _CHILD_AGE.search(text)
    if age and int(age.group(1)) < 6:
        return _CHILD
    for pattern, group in _GROUPS:
        if pattern.search(text):
            return group
    if months or age:
        return ('e', '80%', 'người tham gia thuộc nhóm thông thường', 'đối tượng khác tại Điều 12')
    return None


_BILL = re.compile(r'\bhết\b|viện phí|hóa đơn|chi phí|tổng (?:cộng|tiền)|tốn', re.I)


def _own_part(text: str, rate: str) -> str:
    """Đã nêu tiền viện thì nói luôn phần người bệnh tự trả (R15 23/12)."""
    amounts = {round(m.value) for m in money_mentions(normalize(text))}
    if len(amounts) != 1 or not _BILL.search(text):
        return ''
    bill, percent = amounts.pop(), int(rate[:-1])
    if bill < 0.15 * REFERENCE_LEVEL:
        return (f' Theo khoản 1 Điều 17 Nghị định số 188/2025/NĐ-CP, một lần khám dưới 15% mức lương cơ sở, tức dưới {vnd(0.15 * REFERENCE_LEVEL)}, thì quỹ trả 100%. '
                f'Lần khám hết {vnd(bill)} nên người bệnh tự trả 0 đồng.')
    return f' Với {vnd(bill)} đều trong phạm vi bảo hiểm thì người bệnh tự trả {vnd(bill * (100 - percent) / 100)}.'


def bhyt_rate_fact(text: str) -> str | None:
    """Tỷ lệ quỹ BHYT thanh toán khi khám đúng quy định (khoản 1 Điều 22) theo nhóm người hỏi."""
    if not (_BHYT.search(text) and _TREAT.search(text) and _HOW_MUCH.search(text)):
        return None
    if _NEGATED_ROUTE.search(text):
        return None
    if _NOT_RATE.search(text) and not _CORRECT_ROUTE.search(text):
        return None
    group = _group(text)
    if group is None:
        if _FIVE_YEARS.search(text):
            verdict = ('đủ 5 năm tham gia liên tục chưa đủ để được thanh toán 100%. '
                       'Còn cần số tiền cùng chi trả trong năm lớn hơn 6 lần mức tham chiếu. '
                       'Khoản tiền này tính trên các lần khám đúng quy định, theo điểm d khoản 1 Điều 22.')
        elif _EVERYONE.search(text):
            verdict = ('không phải ai cũng được thanh toán 100%: mức hưởng là 100%, 95% hoặc 80% tùy nhóm đối tượng, '
                       'trừ các trường hợp 100% chung nêu dưới đây.')
        else:
            verdict = ('người lao động và đa số người tham gia khác khám đúng quy định được thanh toán 80% chi phí trong '
                       f'phạm vi được hưởng.{_own_part(text, "80%")} Nếu thuộc nhóm được 100% hoặc 95% thì hưởng theo nhóm đó.')
        return f'{_GENERAL} Như vậy, {verdict} {_EXTRA_100}'
    point, rate, name, code = group
    return (f'Theo điểm {point} khoản 1 Điều 22 {LAW}, quỹ bảo hiểm y tế thanh toán {rate} chi phí trong phạm vi được hưởng. '
            f'Mức này dành cho {name}, thuộc {code}. '
            f'Như vậy, {name} khám bệnh, chữa bệnh đúng quy định được thanh toán {rate} chi phí trong phạm vi được hưởng.{_own_part(text, rate)} {_EXTRA_100}')


_PAYER_ASK = re.compile(r'nhóm nào|ai đóng|ai trả|ai chi|chuyển sang|báo giảm|cắt thẻ|khóa thẻ|còn (?:được )?(?:dùng|hưởng|'
                        r'quyền lợi|thẻ|bhyt|bảo hiểm y tế)|có (?:còn )?(?:thẻ|bhyt|bảo hiểm y tế)|mất thẻ|hết thẻ', re.I)
# (dấu hiệu, mô tả người hỏi, mã nhóm)
_PAYER_CASES = (
    (re.compile(r'thất nghiệp', re.I), 'người đang hưởng trợ cấp thất nghiệp', 'điểm d khoản 2 Điều 12'),
    (re.compile(r'ốm đau|nghỉ ốm|bệnh dài ngày|chữa trị dài ngày', re.I),
     'người nghỉ việc hưởng chế độ ốm đau từ 14 ngày làm việc trở lên trong tháng hoặc do bệnh cần chữa trị dài ngày',
     'điểm b khoản 2 Điều 12'),
    (re.compile(r'thai sản|nghỉ sinh|sinh con', re.I),
     'người nghỉ việc hưởng chế độ thai sản từ 14 ngày làm việc trở lên trong tháng', 'điểm b khoản 2 Điều 12'),
    (_PENSION, 'người đang hưởng lương hưu, trợ cấp mất sức lao động hằng tháng', 'điểm a khoản 2 Điều 12'),
)


def bhyt_payer_fact(text: str) -> str | None:
    """Người đang hưởng thất nghiệp, ốm đau, thai sản, lương hưu: BHYT do cơ quan BHXH đóng (khoản 2 Điều 12)."""
    if not (_BHYT.search(text) and _PAYER_ASK.search(text)) or _RATE_WORDS.search(text):
        return None
    case = next(((who, code) for pattern, who, code in _PAYER_CASES if pattern.search(text)), None)
    if case is None:
        return None
    who, code = case
    return (f'Theo khoản 2 Điều 12 {LAW}, cơ quan bảo hiểm xã hội đóng bảo hiểm y tế cho các nhóm được liệt kê. '
            'Gồm người đang hưởng lương hưu, trợ cấp mất sức lao động hằng tháng. '
            'Gồm cả người nghỉ việc hưởng trợ cấp tai nạn lao động, bệnh nghề nghiệp hằng tháng. '
            'Người nghỉ việc hưởng chế độ ốm đau do bệnh cần chữa trị dài ngày cũng thuộc nhóm này. '
            'Tương tự với người nghỉ hưởng chế độ ốm đau từ 14 ngày làm việc trở lên trong tháng. '
            'Còn có người nghỉ hưởng chế độ thai sản từ 14 ngày làm việc trở lên trong tháng và người đang hưởng trợ cấp thất nghiệp. '
            'Như vậy, cơ quan bảo hiểm xã hội đóng bảo hiểm y tế cho trường hợp này. '
            f'Người được đóng là {who}. '
            f'Nhóm này tại {code}. Người thuộc nhóm này vẫn có thẻ và được hưởng quyền lợi bảo hiểm y tế trong thời gian đó. '
            'Theo khoản 2 Điều 22 Luật này, người thuộc nhiều nhóm thì hưởng quyền lợi theo nhóm cao nhất.')


_JOB = re.compile(r'hợp đồng|đi làm|làm thêm|công ty|\bcty\b|doanh nghiệp', re.I)
_FOREIGN = re.compile(r'người nước ngoài|công dân nước ngoài', re.I)
_CONTRACT_TERM = re.compile(r'hợp đồng(?: lao động)?(?: xác định thời hạn)?'
                            r'(?: có thời hạn| thời hạn| từ đủ| từ| trong| là)?\s*(\d+)\s*(tháng|năm)', re.I)


_WORK_CARD = re.compile(r'(?:thẻ|bảo hiểm)[^,.?!]{0,20}công ty|công ty[^,.?!]{0,30}(?:thẻ|bảo hiểm)|đi làm', re.I)
_WHICH_CARD = re.compile(r'thẻ nào|dùng (?:thẻ|cái) (?:nào|gì)|theo (?:thẻ|diện|nhóm) nào|(?:hai|2) thẻ|vừa có[^.?!]{0,40}vừa (?:có|là)', re.I)


def bhyt_two_cards_fact(text: str) -> str | None:
    """Vừa đi làm vừa thuộc nhóm nhà nước đóng: đóng theo công ty, hưởng theo mức cao nhất (R18 23/12: máy bảo ngoài phạm vi)."""
    if not (_BHYT.search(text) and _WORK_CARD.search(text) and _WHICH_CARD.search(text)) or _STUDENT.search(text):
        return None
    group = _group(text)
    if group is None or group[3].startswith('điểm a khoản 2'):
        return None
    _, rate, name, code = group
    return (f'Theo điểm a khoản 5 Điều 13 {LAW}, người thuộc nhiều đối tượng thì đóng theo đối tượng đầu tiên tại Điều 12. Người lao động ở khoản 1 đứng trước. '
            f'Theo khoản 2 Điều 22 Luật này, người thuộc nhiều đối tượng được hưởng theo đối tượng có quyền lợi cao nhất. {name[0].upper()}{name[1:]} thuộc {code}, mức {rate}. '
            f'Như vậy, bảo hiểm y tế đóng theo công ty nhưng vẫn được hưởng mức cao nhất là {rate}. '
            'Mỗi người chỉ có một mã số bảo hiểm y tế, nên cần báo cơ quan bảo hiểm xã hội ghi đúng mức hưởng trên thẻ.')


_AT_SCHOOL = re.compile(r'bắt buộc|phải|không mua|khỏi|chọn|đã (?:mua|có|đóng)|\bcần\b', re.I)


def student_household_fact(text: str) -> str | None:
    """Học sinh, sinh viên không nằm trong các nhóm được chọn đóng theo hộ gia đình (điểm e khoản 5 Điều 13; R17 23/12)."""
    if not (_BHYT.search(text) and _STUDENT.search(text) and _HOUSEHOLD.search(text) and _AT_SCHOOL.search(text)) or _JOB.search(text):
        return None
    return (f'Theo điểm a khoản 5 Điều 13 {LAW}, người thuộc nhiều đối tượng thì đóng theo đối tượng đầu tiên tại Điều 12. '
            'Học sinh, sinh viên ở điểm b khoản 4, đứng trước hộ gia đình ở khoản 5. '
            'Theo điểm e khoản 5 Điều 13 Luật này, một số nhóm được chọn đóng theo hộ gia đình, nhưng không có học sinh, sinh viên. '
            'Như vậy, học sinh, sinh viên phải đóng bảo hiểm y tế theo diện ở trường, không được chọn theo hộ gia đình. '
            'Bù lại, diện này được ngân sách nhà nước hỗ trợ một phần tiền đóng.')


_PRIVATE = re.compile(r'(?:phòng khám|bệnh viện|viện|cơ sở|chỗ|khám)(?: \w+){0,2} (?:tư|tư nhân|tư thục)\b', re.I)


def private_clinic_fact(text: str) -> str | None:
    """Khám nơi tư nhân: tùy nơi đó có hợp đồng bảo hiểm y tế (Điều 31 Luật BHYT, Điều 57 NĐ 188; R13 23/12)."""
    if not (_BHYT.search(text) and _PRIVATE.search(text)) or _EMERGENCY.search(text):
        return None
    return (f'Theo khoản 1 Điều 31 {LAW}, quỹ thanh toán với cơ sở khám bệnh có hợp đồng khám bệnh, chữa bệnh bảo hiểm y tế. Luật không phân biệt công hay tư. '
            'Theo điểm a khoản 2 Điều 31 Luật này, khám ở nơi không có hợp đồng thì cơ quan bảo hiểm xã hội thanh toán trực tiếp với người bệnh. '
            f'Theo khoản 1 Điều 57 Nghị định số 188/2025/NĐ-CP, ở cơ sở cấp cơ bản, khám ngoại trú được trả tối đa 0,15 lần mức lương cơ sở là {vnd(0.15 * REFERENCE_LEVEL)}, '
            f'nằm viện tối đa 0,5 lần là {vnd(0.5 * REFERENCE_LEVEL)}. '
            'Như vậy, phòng khám tư có ký hợp đồng bảo hiểm y tế thì được trả như bệnh viện công. '
            'Nơi không ký hợp đồng thì bạn trả tiền trước, giữ hóa đơn rồi đề nghị cơ quan bảo hiểm xã hội thanh toán lại, nhưng có mức tối đa.')


def bhyt_multi_group_fact(text: str) -> str | None:
    """Học sinh, sinh viên có hợp đồng lao động: đóng BHYT theo đối tượng đầu tiên (khoản 5 Điều 13)."""
    if not (_BHYT.search(text) and _STUDENT.search(text) and _JOB.search(text)):
        return None
    if _FOREIGN.search(text):
        rule = (f'Theo điểm c khoản 1 Điều 12 {LAW}, người lao động là công dân nước ngoài có thể thuộc nhóm lao động. '
                'Điều kiện là làm việc tại Việt Nam theo hợp đồng lao động xác định thời hạn từ đủ 12 tháng trở lên. '
                'Hợp đồng này ký với người sử dụng lao động tại Việt Nam. '
                'Loại trừ trường hợp di chuyển trong nội bộ doanh nghiệp, đã đủ tuổi nghỉ hưu khi giao kết hợp đồng hoặc điều ước quốc tế có quy định khác. '
                'Theo điểm a khoản 5 Điều 13 Luật này, khi đồng thời thuộc nhiều đối tượng thì đóng theo đối tượng đầu tiên tại Điều 12.')
        term = _CONTRACT_TERM.search(text)
        months = int(term.group(1)) * (12 if term.group(2).lower() == 'năm' else 1) if term else None
        if months is not None and months < 12:
            return (f'{rule} Như vậy, hợp đồng {months} tháng của sinh viên người nước ngoài chưa đủ ngưỡng 12 tháng '
                    'để đóng theo nhóm lao động tại điểm c khoản 1 Điều 12. Cần xác định nhóm tham gia còn lại, '
                    'không thể chỉ dựa vào hợp đồng này để kết luận đóng theo công ty.')
        return (f'{rule} Như vậy, sinh viên người nước ngoài chỉ đóng theo nhóm lao động tại công ty nếu đáp ứng '
                'điều kiện hợp đồng từ đủ 12 tháng. Đồng thời không thuộc các trường hợp loại trừ nêu trên. Cần xác định '
                'đủ các điều kiện này trước khi chọn nhóm đóng.')
    return (f'Theo điểm a khoản 5 Điều 13 {LAW}, người đồng thời thuộc nhiều đối tượng thì đóng theo đối tượng đầu tiên tại Điều 12. '
            'Người lao động có hợp đồng lao động từ đủ 01 tháng trở lên thuộc khoản 1 Điều 12, do người sử dụng lao động và người lao động đóng. '
            'Nhóm này đứng trước học sinh, sinh viên tại điểm b khoản 4 Điều 12. '
            'Như vậy, sinh viên đi làm có hợp đồng lao động từ đủ 01 tháng trở lên thì đóng theo đối tượng đầu tiên là người lao động. '
            'Bảo hiểm y tế đóng tại nơi làm việc, theo công ty. Không phải đóng thêm theo diện học sinh, sinh viên ở trường.')


_SELF_REFERRAL = re.compile(r'tự (?:đi )?khám|tự (?:ý )?(?:lên|đi|đến|vào)\b|không có giấy chuyển|không giấy chuyển|trái tuyến|sai tuyến|vượt tuyến|'
                            r'không đúng nơi đăng ký', re.I)
_PROVINCE = re.compile(r'(?:bệnh viện|bv|tuyến)(?: đa khoa)? tỉnh|viện tỉnh', re.I)
_INPATIENT = re.compile(r'nội trú|nằm viện|nhập viện', re.I)
# Nói chuyện tuyến, giấy chuyển, nơi đăng ký khám là nói bảo hiểm y tế dù không có chữ này (V05, V06 23/12).
_CARD_TALK = re.compile(r'giấy chuyển|(?:trái|sai|đúng|vượt) tuyến|đăng ký khám|nơi đăng ký', re.I)
DECREE_188 = 'Nghị định số 188/2025/NĐ-CP'


def _percent(value: float) -> str:
    return (f'{value:.1f}'.rstrip('0').rstrip('.')).replace('.', ',') + '%'


_CENTRAL = re.compile(r'(?:bệnh viện|bv|tuyến|viện)\s+(?:(?!tỉnh|huyện|không|có)\w+\s+){0,3}trung ương|cấp chuyên sâu', re.I)
_OUTPATIENT = re.compile(r'ngoại trú|không (?:phải )?nằm viện|về trong ngày|khám rồi về|khám xong (?:là )?về', re.I)
_OWN_RATE = re.compile(r'(?:mức hưởng|hưởng|thẻ)\s*(?:là\s*|được\s*)?(100|95|80)\s*%', re.I)


def _central_hospital(text: str) -> str | None:
    """Tự đi bệnh viện trung ương: nằm viện 40% mức hưởng, ngoại trú không được trả (khoản 4 Điều 22) (y1 Y01, Y02)."""
    if _PROVINCE.search(text) or (re.search(r'cấp cứu', text, re.I) and not _NOT_EMERGENCY.search(text)):
        return None
    own, group = _OWN_RATE.search(text), _group(text)
    rate = int(own[1]) if own else int(group[1].rstrip('%')) if group else None
    stay, visit = _INPATIENT.search(text), _OUTPATIENT.search(text)
    paid = 'quỹ bảo hiểm y tế trả 40% mức hưởng'
    if rate:
        paid = f'quỹ bảo hiểm y tế thực trả {_percent(rate * .4)} chi phí trong phạm vi được hưởng, tính bằng 40% của mức hưởng {rate}%'
    in_rule = f'Theo điểm g khoản 4 Điều 22 {LAW}, tự đi nằm viện ở cơ sở cấp chuyên sâu được thanh toán 40% mức hưởng. '
    out_rule = (f'Theo điểm h khoản 4 Điều 22 {LAW} và khoản 4 Điều 19 {DECREE_188}, tự đi khám ngoại trú ở cơ sở cấp chuyên sâu chỉ được trả 50% mức hưởng '
                'nếu nơi đó trước ngày 01/01/2025 là tuyến tỉnh. ')
    other = ' Bệnh hiếm, bệnh hiểm nghèo trong danh mục của Bộ Y tế thì được đủ mức hưởng, theo điểm a khoản này.'
    no_visit = 'tự đi khám ngoại trú ở bệnh viện trung ương không có giấy chuyển thì quỹ bảo hiểm y tế không thanh toán'
    if stay and not visit:
        return f'{in_rule}Như vậy, tự đi nằm viện ở bệnh viện trung ương thì {paid}.{other}'
    if visit and not stay:
        return f'{out_rule}Như vậy, {no_visit}.{other}'
    return f'{in_rule}{out_rule}Như vậy, {no_visit}. Còn nằm viện thì {paid}.{other}'


def _provincial_stay(text: str) -> str:
    """Tự đi nằm viện ở bệnh viện trước đây là tuyến tỉnh: đủ mức hưởng, không phải 40% (điểm d, điểm h khoản 4 Điều 22) (V05 23/12)."""
    own, group = _OWN_RATE.search(text), _group(text)
    rate = f'{own[1]}%' if own else group[1] if group else None
    level = (f'Mức hưởng này là {rate} chi phí trong phạm vi được hưởng.' if rate else
             'Mức hưởng là 100%, 95% hoặc 80% chi phí trong phạm vi được hưởng, tùy nhóm. Ví dụ người đi làm công ty thuộc nhóm 80%.')
    return (f'Theo điểm h khoản 4 Điều 22 {LAW}, tự đi khám nội trú ở cơ sở cấp chuyên sâu mà trước ngày 01/01/2025 là tuyến tỉnh thì được 100% mức hưởng. '
            'Theo điểm d khoản này, nằm viện ở cơ sở cấp cơ bản cũng được 100% mức hưởng. '
            f'Như vậy, tự lên bệnh viện tỉnh nằm viện vẫn được hưởng đủ 100% mức hưởng, như khi đi đúng tuyến. {level} '
            f'Nếu chỉ khám ngoại trú thì từ ngày 01/7/2026 được một nửa mức hưởng, theo khoản 4 Điều 19 {DECREE_188}.')


def bhyt_self_referral_fact(text: str) -> str | None:
    """Câu mốc M07: tự đi khám ngoại trú ở bệnh viện trước đây là tuyến tỉnh, từ 01/7/2026 được 50% mức hưởng
    (khoản 3, 4 Điều 19 NĐ 188/2025); biết nhóm thì nhân với mức hưởng của nhóm (khoản 1 Điều 22)."""
    if not ((_BHYT.search(text) or _CARD_TALK.search(text)) and (_SELF_REFERRAL.search(text) or _NEGATED_ROUTE.search(text))):
        return None
    if _CENTRAL.search(text) and _BENEFIT_ASK.search(text):
        return _central_hospital(text)
    if not _PROVINCE.search(text):
        return None
    if _INPATIENT.search(text):
        emergency = _EMERGENCY.search(text) and not _NOT_EMERGENCY.search(text)
        return _provincial_stay(text) if _BENEFIT_ASK.search(text) and not emergency and not _OUTPATIENT.search(text) else None
    group = _group(text)
    rule = (f'Theo khoản 3 và khoản 4 Điều 19 {DECREE_188}, tự đi khám ngoại trú tại một số cơ sở được thanh toán 50% mức hưởng. '
            'Quy định áp dụng từ ngày 01/7/2026 tại cơ sở cấp cơ bản hoặc cấp chuyên sâu. '
            'Cơ sở đó trước ngày 01/01/2025 đã được xác định là tuyến tỉnh. '
            'Người tham gia tự đi khám không đúng nơi đăng ký ban đầu, không có giấy chuyển thì áp dụng mức trên. '
            f'Theo khoản 5 Điều 22 {LAW}, trường hợp cấp cứu được hưởng 100% mức hưởng tại bất kỳ cơ sở nào. '
            'Theo điểm a khoản 4 Điều 22 Luật này, một số bệnh hiếm, bệnh hiểm nghèo được 100% mức hưởng. '
            'Bệnh cần phẫu thuật hoặc kỹ thuật cao do Bộ trưởng Bộ Y tế quy định cũng được mức này.')
    if group is None:
        return (f'{rule} Như vậy, tự đi khám ngoại trú ở bệnh viện tuyến tỉnh cũ không có giấy chuyển thì quỹ thanh toán 50% mức hưởng của nhóm. '
                'Mức hưởng theo nhóm đối tượng là 100%, 95% hoặc 80% tùy nhóm. '
                'Nếu đó là nơi đăng ký khám ban đầu hoặc là cấp cứu thì hưởng đủ mức của nhóm.')
    point, rate, who, code = group
    paid = int(rate.rstrip('%')) * 0.5
    return (f'{rule} Theo điểm {point} khoản 1 Điều 22 Luật này, {who} có mức hưởng {rate}. '
            f'Nhóm này thuộc {code}. '
            f'Như vậy, {who} tự đi khám ngoại trú ở bệnh viện tuyến tỉnh cũ không có giấy chuyển thì quỹ trả {_percent(paid)}. '
            f'Đây là tỷ lệ chi phí trong phạm vi được hưởng, tính bằng {rate} × 50%. '
            f'Ví dụ chi phí 1.000.000 đồng thì quỹ trả {vnd(10_000 * paid)}. '
            f'Nếu đó là nơi đăng ký khám ban đầu hoặc là cấp cứu thì hưởng đủ {rate}.')


_EMERGENCY = re.compile(r'cấp cứu', re.I)
_NOT_EMERGENCY = re.compile(r'(?:không|chưa|chẳng) (?:(?:phải|thuộc|là|bị|trong|trường hợp|diện|tình trạng) )*cấp cứu', re.I)
_BENEFIT_ASK = re.compile(r'hưởng|thanh toán|chi trả|được trả|\btrả\b|phần trăm|%|bao nhiêu|thế nào|thì sao|\bđược\b[^.?!]*\bkhông\b', re.I)


def bhyt_emergency_fact(text: str) -> str | None:
    """d4 H013: cấp cứu ở nơi khác, Gemini chỉ nói "theo tỷ lệ mức hưởng"; khoản 5 Điều 22 cho 100% mức hưởng."""
    if not (_BHYT.search(text) and _EMERGENCY.search(text) and _BENEFIT_ASK.search(text)) or _NOT_EMERGENCY.search(text):
        return None
    group = _group(text)
    rule = (f'Theo khoản 5 Điều 22 {LAW}, trường hợp cấp cứu được hưởng 100% mức hưởng khi khám bệnh, chữa bệnh tại bất kỳ cơ sở nào. ')
    if group is None:
        return (f'{rule}Như vậy, cấp cứu ở nơi khác vẫn được hưởng đủ 100% mức hưởng, như khi khám đúng nơi đăng ký. '
                'Mức hưởng là 100%, 95% hoặc 80% chi phí trong phạm vi được hưởng, tùy nhóm đối tượng.')
    point, rate, who, _ = group
    return (f'{rule}Theo điểm {point} khoản 1 Điều 22 Luật này, {who} có mức hưởng {rate}. '
            f'Như vậy, {who} cấp cứu ở nơi khác thì quỹ trả {rate} chi phí trong phạm vi được hưởng, như khi khám đúng nơi đăng ký.')


_HOUSEHOLD = re.compile(r'hộ gia đình|theo hộ|cả nhà|cả gia đình', re.I)
_HOUSEHOLD_PAY = re.compile(r'người thứ|mức đóng|giảm|\bđóng\b[^.?!]*(?:bao nhiêu|mấy|thế nào)|\bmua\b[^.?!]*(?:bao nhiêu|mấy|thế nào)', re.I)
_HOUSEHOLD_NOT = re.compile(r'nghèo|hỗ trợ|khám|chữa bệnh|điều trị|thủ tục|hồ sơ|giấy tờ|học sinh|sinh viên|công ty|nông|lâm|thất nghiệp', re.I)
_MEMBERS = re.compile(r'(?<!thứ )(?<!\d)(\d{1,2})\s+(?:người|thành viên|nhân khẩu)\b(?!\s+thứ)', re.I)
_COUPLE = re.compile(r'vợ chồng', re.I)
_JUST_COUPLE = re.compile(r'(?:hai|2|cả hai) vợ chồng|cả vợ (?:và|lẫn) chồng', re.I)
_CHILDREN = re.compile(r'(?<!\d)(\d{1,2})\s+(?:đứa\s+|bé\s+|cháu\s+)?(?:con|cháu|bé|đứa)\b', re.I)
_GRANDPARENTS = re.compile(r'\b(?:ông|bà|bố|mẹ|cha|má)\b', re.I)
_ALONE = re.compile(r'một mình|1 mình|(?:chỉ|có)\s+(?:một|1)\s+người', re.I)
_WHICH_MEMBER = re.compile(r'người thứ\s+(hai|ba|tư|bốn|năm|sáu|bảy|tám|[2-8])\b', re.I)
_MEMBER = {'hai': 2, '2': 2, 'ba': 3, '3': 3, 'tư': 4, 'bốn': 4, '4': 4, 'năm': 5, '5': 5,
           'sáu': 5, '6': 5, 'bảy': 5, '7': 5, 'tám': 5, '8': 5}
_MEMBER_WORD = {2: 'hai', 3: 'ba', 4: 'tư', 5: 'năm trở đi'}
_SHARES = (100, 70, 60, 50, 40)


def _family_size(text: str) -> int | None:
    """Số người trong hộ: "5 người", hoặc "2 vợ chồng với 3 đứa con" (m1 M04: Gemini tự cộng sai)."""
    text = normalize(text)
    members = _MEMBERS.search(text)
    if members:
        return int(members[1])
    children = _CHILDREN.search(text)
    if _COUPLE.search(text) and children and not _GRANDPARENTS.search(text):
        return 2 + int(children[1])
    if _JUST_COUPLE.search(text) and not children and not _GRANDPARENTS.search(text):
        return 2
    return 1 if _ALONE.search(text) else None


# "công ty đóng cho tôi rồi, vợ ở nhà mua thẻ bao nhiêu" (P04 23/12): một người tự mua là mua theo hộ gia đình.
_BUY_CARD = re.compile(r'\b(?:mua|đóng)\b[^.?!]{0,25}(?:thẻ|bảo hiểm y tế|bhyt)[^.?!]*(?:bao nhiêu|mấy|thế nào)', re.I)
_AT_HOME = re.compile(r'(?:vợ|chồng|mẹ|bố|cha|má|người|bà|ông|chị|em|anh)\b[^.?!,]{0,20}(?:ở nhà|nội trợ|không đi làm|tự do)', re.I)
_BY_COMPANY = re.compile(r'công ty[^.?!,]*(?:đóng|mua)[^.?!,]*,', re.I)


def buys_own_card(text: str) -> bool:
    return bool(_BUY_CARD.search(_BY_COMPANY.sub(' ', text)) and _AT_HOME.search(text))


def bhyt_household_fact(text: str) -> str | None:
    """Mức đóng BHYT theo hộ gia đình: 4,5% lương cơ sở, giảm dần từ người thứ hai (điểm a, b khoản 5 Điều 6 NĐ 188/2025).

    d4 T016: hỏi "giảm thế nào từ người thứ hai", Gemini chỉ nêu 70%. Số tiền một năm khớp Công văn 302 mục 2.4.
    """
    if _BHYT.search(text) and buys_own_card(text) and not _HOUSEHOLD.search(text):
        text = _BY_COMPANY.sub(' ', text) + ' bảo hiểm y tế theo hộ gia đình, một mình'
    if not (_BHYT.search(text) and _HOUSEHOLD.search(text) and (
            _HOUSEHOLD_PAY.search(text) or (_family_size(text) and re.search(r'bao nhiêu|mấy|hết', text, re.I)))) or _HOUSEHOLD_NOT.search(text):
        return None
    year = REFERENCE_LEVEL * 12 * 45 // 1000
    rule = (f'Theo điểm a và điểm b khoản 5 Điều 6 {DECREE_188}, người thứ nhất trong hộ gia đình đóng bảo hiểm y tế bằng 4,5% mức lương cơ sở. '
            'Mức giảm áp dụng khi các thành viên cùng tham gia trong năm tài chính. ')
    shares = ('người thứ hai đóng 70%, người thứ ba đóng 60%, người thứ tư đóng 50%, từ người thứ năm trở đi đóng 40% '
              'mức đóng của người thứ nhất. ')
    first = f'Lương cơ sở là {vnd(REFERENCE_LEVEL)} nên người thứ nhất đóng cả năm là {vnd(year)}.'
    asked = {_MEMBER[m.lower()] for m in _WHICH_MEMBER.findall(text)}
    if len(asked) == 1 and not re.search(r'\btừ người|giảm', text, re.I):
        member = asked.pop()
        share = _SHARES[member - 1]
        return (f'{rule}Như vậy, người thứ {_MEMBER_WORD[member]} đóng bằng {share}% mức đóng của người thứ nhất. '
                f'Tính theo lương cơ sở {vnd(REFERENCE_LEVEL)}, mức này cả năm là {vnd(year * share // 100)}.')
    count = _family_size(text)
    if count == 1:
        return (f'{rule}Như vậy, một người tham gia thì đóng cả năm là {vnd(year)}, tức {vnd(year // 12)} một tháng. '
                f'Tính theo lương cơ sở {vnd(REFERENCE_LEVEL)}.')
    if count:
        paid = sum(year * _SHARES[min(i, 4)] // 100 for i in range(count))
        each = ', '.join(f'người thứ {_MEMBER_WORD[i]} đóng {_SHARES[i - 1]}%' for i in range(2, min(count, 5) + 1))
        return (f'{rule}Như vậy, hộ {count} người cùng tham gia đóng cả năm là {vnd(paid)}. Trong đó {each} mức đóng của người thứ nhất. '
                f'Tính theo lương cơ sở {vnd(REFERENCE_LEVEL)}.')
    return f'{rule}Như vậy, {shares}{first}'


# C14 NT016 (29/11): "quên mang thẻ" thì Gemini dẫn khoản 2 Điều 38 (ứng dụng lỗi) và bỏ ý chính là dùng căn cước, VNeID.
_FORGOT_CARD = re.compile(r'(?:quên|để quên|mất|thất lạc|không|chưa)\s+(?:có\s+|mang\s+)?(?:theo\s+)?thẻ', re.I)
_VISIT = re.compile(r'khám|chữa bệnh|bệnh viện|trạm y tế|điều trị', re.I)


_CHILD_CARD = re.compile(r'(?:thẻ|bảo hiểm y tế|bhyt)[^.?!]*(?:khi nào|bao giờ|bao lâu|đến đâu|hết hạn|giá trị|tháng mấy|ngày nào)|(?:khi nào|bao giờ|bao lâu)[^.?!]*thẻ', re.I)
_CHILD_SIX = re.compile(r'\b(?:con|cháu|bé|trẻ)\b', re.I)
_SIX = re.compile(r'\b(?:6|sáu) tuổi|72 tháng', re.I)
_IN_MONTH = re.compile(r'tháng (\d{1,2})(?!\d| tuổi)', re.I)


def child_card_fact(text: str) -> str | None:
    """Thẻ của trẻ dùng tới ngày đủ 72 tháng tuổi; đủ tuổi mà chưa tới kỳ nhập học thì tới 30/9 (điểm d khoản 3 Điều 16, Y03 23/12)."""
    if not (_CHILD_CARD.search(text) and _CHILD_SIX.search(text) and _SIX.search(text)):
        return None
    rule = (f'Theo điểm d khoản 3 Điều 16 {LAW}, thẻ của trẻ dưới 6 tuổi dùng được đến ngày trẻ đủ 72 tháng tuổi. '
            'Nếu lúc đó chưa đến kỳ nhập học thì dùng được đến ngày 30 tháng 9 của năm đó.')
    month = _IN_MONTH.search(text)
    if not month or not 1 <= int(month[1]) <= 12:
        return rule
    if int(month[1]) <= 9:
        return (f'{rule} Như vậy, cháu tròn 6 tuổi vào tháng {int(month[1])}, chưa đến kỳ nhập học, nên thẻ của cháu dùng được đến hết ngày 30 tháng 9 năm đó. '
                'Sau đó cháu đi học thì tham gia bảo hiểm y tế theo nhóm học sinh.')
    return f'{rule} Như vậy, cháu tròn 6 tuổi vào tháng {int(month[1])}, sau kỳ nhập học, nên thẻ của cháu dùng được đến ngày cháu đủ 72 tháng tuổi.'


def bhyt_forgot_card_fact(text: str) -> str | None:
    """Quên thẻ BHYT vẫn khám được bằng căn cước, VNeID mức 2 hoặc thẻ điện tử (khoản 1 Điều 37 NĐ 188/2025)."""
    if not (_FORGOT_CARD.search(text) and _VISIT.search(text)) or _HOW_MUCH_PRICE.search(text):
        return None
    return ('Theo khoản 1 Điều 37 Nghị định số 188/2025/NĐ-CP, khi khám bảo hiểm y tế, người bệnh xuất trình thông tin thẻ và giấy tờ chứng minh nhân thân. '
            'Có thể dùng căn cước, căn cước công dân hoặc tài khoản định danh điện tử VNeID mức độ 2 đã tích hợp thông tin thẻ. '
            'Hoặc dùng thẻ bảo hiểm y tế bản điện tử hoặc bản giấy. '
            'Như vậy, quên mang thẻ giấy thì bạn vẫn được khám bảo hiểm y tế bằng căn cước hoặc căn cước công dân. '
            'Bạn cũng có thể dùng VNeID mức độ 2 đã tích hợp thông tin thẻ, hoặc thẻ bảo hiểm y tế bản điện tử.')


_HOW_MUCH_PRICE = re.compile(r'\bmua\b|giá|bao nhiêu tiền|mức đóng', re.I)


_ROAD_CRASH = re.compile(r'tai nạn (?:giao thông|xe)|ngã xe|té xe|đâm xe|tông xe|va quẹt', re.I)
_WHO_PAYS_BILL = re.compile(r'(?:bảo hiểm|bhyt|thẻ)[^.?!]{0,30}(?:trả|chi|thanh toán|hưởng)', re.I)


def own_fault_crash_fact(text: str) -> str | None:
    """Tai nạn giao thông, kể cả do lỗi mình, không nằm trong các trường hợp bị loại ở Điều 23 (S12 23/12: máy từ chối)."""
    if not (_ROAD_CRASH.search(text) and _BHYT.search(text) and _WHO_PAYS_BILL.search(text)) or re.search(r'đi làm|tan (?:làm|ca)|công ty|lao động', text, re.I):
        return None
    return (f'Theo Điều 23 {LAW}, luật liệt kê các trường hợp không được hưởng bảo hiểm y tế. Trong đó không có tai nạn giao thông, cũng không xét lỗi của người bệnh. '
            'Như vậy, bị tai nạn giao thông do lỗi của mình vẫn được quỹ bảo hiểm y tế trả viện phí theo mức hưởng của thẻ. '
            'Theo khoản 5 Điều 22 Luật này, vào cấp cứu ở bệnh viện nào cũng được 100% mức hưởng.')
