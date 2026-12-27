"""Những câu đời thường có đáp án chắc chắn trong luật: ngày nghỉ ốm theo giấy, thẻ của trẻ nhỏ, đóng tiếp sau khi nghỉ việc.

Bộ 93 câu hỏi thật 23/12: Gemini lúc đúng lúc sai, hoặc hết lượt gọi thì người hỏi chỉ nhận được câu xin lỗi.
"""
import re
from datetime import date

from money import REFERENCE_LEVEL, money_mentions, normalize, salary_vnd, vnd
from paid_time import paid_months

LAW = 'Luật Bảo hiểm xã hội số 41/2024/QH15'
HEALTH_LAW = 'Luật Bảo hiểm y tế, Văn bản hợp nhất số 40/VBHN-VPQH'
JOBS_LAW = 'Luật Việc làm số 74/2025/QH15'

_DAY = {'hai': 0, '2': 0, 'ba': 1, '3': 1, 'tư': 2, 'bốn': 2, '4': 2, 'năm': 3, '5': 3, 'sáu': 4, '6': 4, 'bảy': 5, 'bẩy': 5, '7': 5}
_WEEKDAY = r'(?:thứ (hai|ba|tư|bốn|năm|sáu|bảy|bẩy|[2-7])|(chủ nhật))'
_FROM_TO = re.compile(r'từ (?:sáng |chiều |ngày )?' + _WEEKDAY + r'(?: tuần (?:này|trước|rồi))?[^.?!,;]{0,12}?(?:đến|tới)(?: hết)? (?:ngày )?'
                      + _WEEKDAY + r'( tuần (?:sau|tới|kế))?', re.I)
_SICK = re.compile(r'\bốm\b|bị bệnh|giấy (?:nghỉ|bác sĩ|ra viện)|nằm viện', re.I)
_ONLY_SUNDAY = re.compile(r'(?:chỉ|mỗi) (?:được )?nghỉ (?:mỗi |có )?(?:ngày )?chủ nhật|(?:làm|đi làm) (?:cả|luôn) (?:ngày )?thứ (?:bảy|bẩy|7)', re.I)
_WEEKEND = re.compile(r'nghỉ (?:cả )?(?:ngày )?thứ (?:bảy|bẩy|7)|làm từ thứ (?:hai|2) (?:đến|tới) thứ (?:sáu|6)|nghỉ hai ngày cuối tuần', re.I)


def _working_days(first: int, count: int, rest: set[int]) -> int:
    return sum((first + step) % 7 not in rest for step in range(count))


def sick_note_days_fact(text: str) -> str | None:
    """Giấy nghỉ ốm ghi từ thứ mấy đến thứ mấy: chỉ tính ngày làm việc (khoản 1 Điều 43; TH06 bị từ chối)."""
    span = _FROM_TO.search(text)
    if not span or not _SICK.search(text) or not re.search(r'mấy|bao nhiêu|tính', text, re.I):
        return None
    first = 6 if span[2] else _DAY[span[1].lower()]
    last = 6 if span[4] else _DAY[span[3].lower()]
    count = last - first + 1
    if span[5] or count <= 0:
        count += 7
    rule = f'Theo khoản 1 Điều 43 {LAW}, ngày nghỉ ốm tính theo ngày làm việc, không kể ngày lễ, tết và ngày nghỉ hằng tuần. '
    sunday, weekend = _working_days(first, count, {6}), _working_days(first, count, {5, 6})
    if sunday == weekend or _ONLY_SUNDAY.search(text) or _WEEKEND.search(text):
        days = weekend if _WEEKEND.search(text) and not _ONLY_SUNDAY.search(text) else sunday
        result = f'Như vậy, giấy nghỉ này được tính {days} ngày ốm đau. '
        salary = salary_vnd(text)
        if salary:
            result += (f'Theo khoản 2 và khoản 5 Điều 45 Luật này, mỗi ngày được 75% tiền lương tháng đóng bảo hiểm chia 24. '
                       f'Cụ thể, {days} ngày nghỉ được {vnd(salary * .75 / 24 * days)}, theo lương {vnd(salary)}. ')
    else:
        result = (f'Như vậy, giấy nghỉ này được tính {sunday} ngày ốm đau nếu công ty chỉ nghỉ chủ nhật. '
                  f'Công ty nghỉ cả thứ bảy và chủ nhật thì được tính {weekend} ngày. ')
    return rule + result + 'Giấy nghỉ ốm nộp cho công ty để làm hồ sơ.'


_UNPAID = re.compile(r'nghỉ (?:việc )?không (?:hưởng )?(?:tiền )?lương|nghỉ (?:phép|việc riêng)', re.I)
_ILL = re.compile(r'\bốm\b|bị bệnh|nằm viện|bị tai nạn', re.I)


def ill_on_unpaid_leave_fact(text: str) -> str | None:
    """Ốm trong lúc đang nghỉ phép, nghỉ không lương thì những ngày trùng không được tính (TH05)."""
    if not (_UNPAID.search(text) and _ILL.search(text) and re.search(r'\bmà\b|trong (?:lúc|thời gian|khi)|đang', text, re.I)):
        return None
    if re.search(r'thai sản|\bsinh\b|hết (?:ngày |hạn )?ốm', text, re.I):
        return None
    return (f'Theo điểm d khoản 2 Điều 42 {LAW}, ngày ốm trùng với ngày nghỉ theo pháp luật lao động thì không được hưởng chế độ ốm đau. '
            'Theo khoản 4 Điều 4 Thông tư số 12/2025/TT-BNV, thời gian nghỉ không trùng thì vẫn được tính. '
            'Như vậy, những ngày ốm trong lúc nghỉ phép hoặc nghỉ không lương không được tính hưởng chế độ ốm đau. '
            'Hết đợt nghỉ đó mà vẫn phải điều trị thì những ngày sau được tính, bạn giữ giấy ra viện hoặc giấy nghỉ ốm để nộp công ty.')


_CARD_NOW = re.compile(r'thẻ[^.?!]{0,25}hộ gia đình|hộ gia đình[^.?!]{0,25}thẻ|thẻ (?:tự mua|tự nguyện)|mua (?:thẻ|bảo hiểm y tế)[^.?!]{0,20}hộ gia đình', re.I)
_CARD_AFTER = re.compile(r'thẻ cũ|trả lại|hoàn (?:lại|trả|tiền)|lấy lại|có dùng nữa|còn dùng|bỏ thẻ', re.I)
_GETS_JOBLESS = re.compile(r'(?:được|đang|sẽ|vừa) (?:hưởng|nhận|lãnh|lĩnh)[^.?!,]{0,15}thất nghiệp|hưởng thất nghiệp', re.I)
_NEW_JOB = re.compile(r'(?:đi làm|vào|xin được việc|nhận việc)[^.?!]{0,20}(?:công ty|việc)|công ty (?:đóng|mua|cấp|làm)', re.I)


def replaced_card_fact(text: str) -> str | None:
    """Đang có thẻ hộ gia đình mà chuyển sang nhóm được đóng: dùng thẻ mới, tiền đã đóng được hoàn (TH19)."""
    if not (_CARD_NOW.search(text) and _CARD_AFTER.search(text)):
        return None
    if _GETS_JOBLESS.search(text):
        who, group, payer = 'hưởng trợ cấp thất nghiệp', 'điểm d khoản 2 Điều 12', 'do cơ quan bảo hiểm xã hội đóng bảo hiểm y tế'
    elif _NEW_JOB.search(text):
        who, group, payer = 'đi làm có đóng bảo hiểm', 'khoản 1 Điều 12', 'thuộc nhóm người lao động và công ty cùng đóng'
    else:
        return None
    return (f'Theo {group} {HEALTH_LAW}, người {who} {payer}. '
            'Theo điểm a khoản 5 Điều 13 Luật này, người thuộc nhiều nhóm thì đóng theo nhóm xếp trước, tức là không đóng theo hộ gia đình nữa. '
            'Theo khoản 1 Điều 5 Quyết định số 366/QĐ-BHXH năm 2026, người chuyển nhóm khai số tài khoản để nhận lại tiền đã đóng. '
            f'Như vậy, từ ngày {who}, bạn dùng thẻ mới thay cho thẻ hộ gia đình. '
            'Tiền đã đóng cho những tháng còn lại được hoàn trả. '
            'Bạn khai số tài khoản với nơi thu hoặc cơ quan bảo hiểm xã hội để nhận tiền.')


_SHORT_THEN = re.compile(r'(\d{1,2}) tháng[^.?!,;]{0,15}?(?:năm|hồi) (20\d\d)|năm (20\d\d)[^.?!,;]{0,30}?(\d{1,2}) tháng', re.I)
_THIS_YEAR = re.compile(r'năm nay[^.?!,;]{0,25}?(\d{1,2}) tháng', re.I)


def two_short_jobs_fact(text: str, today: date) -> str | None:
    """Hai lần đóng ngắn ở hai năm: hợp đồng dưới 12 tháng xét trong 36 tháng, còn lại chỉ xét 24 tháng (TH33)."""
    then, now = _SHORT_THEN.search(text), _THIS_YEAR.search(text)
    if not then or not now or 'thất nghiệp' not in text.lower():
        return None
    year, before, this = int(then[2] or then[3]), int(then[1] or then[4]), int(now[1])
    total = before + this
    if this >= 11 or total < 12 or today.year - year not in (1, 2):
        return None
    rule = (f'Theo điểm b khoản 1 Điều 38 {JOBS_LAW}, phải đóng đủ 12 tháng trong 24 tháng trước khi nghỉ. '
            'Riêng hợp đồng từ đủ 01 tháng đến dưới 12 tháng thì xét trong 36 tháng. ')
    if today.year - year == 1:
        return (f'{rule}Như vậy, cộng hai đợt được {total} tháng đóng trong 24 tháng nên đủ thời gian đóng để hưởng trợ cấp thất nghiệp. '
                'Điều kiện là đợt trước chưa hưởng trợ cấp, và nộp hồ sơ trong 03 tháng từ ngày nghỉ.')
    return (f'{rule}Như vậy, cộng hai đợt được {total} tháng, và đủ thời gian đóng nếu hợp đồng năm nay dưới 12 tháng, vì được xét trong 36 tháng. '
            f'Hợp đồng năm nay từ 12 tháng trở lên thì chỉ xét 24 tháng, còn {this} tháng nên chưa đủ. '
            'Đợt trước đã hưởng trợ cấp rồi thì không được cộng.')


_CHILD_AGE = re.compile(r'\b(?:con|cháu|bé|trẻ)\b[^.?!]{0,25}?(?<!\d)(\d{1,2}) (tuổi|tháng)', re.I)
_MUST_BUY = re.compile(r'(?:phải|cần|có) (?:mua|đóng)|\bmua\b[^.?!]*(?:không|bao nhiêu)|mất tiền|miễn phí', re.I)


def young_child_card_fact(text: str) -> str | None:
    """Trẻ dưới 6 tuổi có thẻ do Nhà nước đóng (CB14: trước dẫn một thông tư về lập danh sách thay vì luật)."""
    child = _CHILD_AGE.search(text)
    if not child or not re.search(r'bảo hiểm y tế|bhyt|\bthẻ\b', text, re.I) or not _MUST_BUY.search(text):
        return None
    if int(child[1]) >= (6 if child[2].lower() == 'tuổi' else 72):
        return None
    return (f'Theo điểm h khoản 3 Điều 12 {HEALTH_LAW}, trẻ em dưới 6 tuổi thuộc nhóm do ngân sách nhà nước đóng. '
            'Theo điểm d khoản 3 Điều 16 Luật này, thẻ dùng được đến ngày trẻ đủ 72 tháng tuổi. '
            'Như vậy, trẻ dưới 6 tuổi không phải mua thẻ, vì đã được Nhà nước đóng. '
            'Chưa có thẻ thì gia đình làm ở Ủy ban nhân dân cấp xã, cùng lúc với đăng ký khai sinh và cư trú.')


_TENANTS = re.compile(r'tạm trú|ở trọ|thuê (?:nhà|trọ|phòng)|cùng (?:một )?nhà|chung (?:một )?nhà', re.I)
_DISCOUNT = re.compile(r'\bgiảm\b|người thứ (?:hai|2|ba|3)|rẻ hơn', re.I)


def tenants_household_fact(text: str) -> str | None:
    """Cùng tạm trú một chỗ cũng là một hộ gia đình nên được giảm mức đóng (TH11)."""
    if not (_TENANTS.search(text) and _DISCOUNT.search(text) and re.search(r'bảo hiểm y tế|bhyt', text, re.I)):
        return None
    return (f'Theo khoản 7 Điều 2 {HEALTH_LAW}, hộ gia đình là những người cùng đăng ký thường trú hoặc cùng đăng ký tạm trú tại một chỗ ở. '
            'Theo điểm b khoản 5 Điều 6 Nghị định số 188/2025/NĐ-CP, thành viên cùng tham gia trong năm tài chính thì được giảm mức đóng. '
            'Như vậy, cùng đăng ký tạm trú một chỗ thì được giảm, người thứ hai chỉ đóng 70% mức của người thứ nhất. '
            'Người thứ ba đóng 60%, người thứ tư đóng 50%, từ người thứ năm đóng 40%.')


_LEFT_WORK = re.compile(r'nghỉ (?:làm|việc)|thôi việc|không (?:còn )?đi làm nữa', re.I)
_PAY_ON = re.compile(r'(?:tự|đóng) (?:đóng )?[^.?!]{0,25}(?:tiếp|nối)|đóng tiếp|tự đóng', re.I)


def keep_paying_fact(text: str) -> str | None:
    """Nghỉ việc rồi tự đóng tiếp là đóng tự nguyện, thời gian được cộng (CB30: trước dẫn quy định cho người thiếu 6 tháng)."""
    if not (_LEFT_WORK.search(text) and _PAY_ON.search(text)) or re.search(r'\d|thất nghiệp|y tế|thai sản|\bsinh\b|thử việc', text, re.I):
        return None
    return (f'Theo khoản 3 Điều 5 {LAW}, người có cả thời gian đóng bắt buộc và tự nguyện được tính hưu trí trên cả hai thời gian đó. '
            'Theo khoản 1 Điều 36 Luật này, người đóng tự nguyện đóng hằng tháng bằng 22% mức thu nhập do mình chọn. '
            'Như vậy, nghỉ việc rồi vẫn được đóng tiếp theo diện bảo hiểm xã hội tự nguyện, và số năm đã đóng ở công ty được cộng vào. '
            'Mỗi tháng đóng 22% mức thu nhập tự chọn. '
            'Bạn đăng ký với cơ quan bảo hiểm xã hội nơi cư trú hoặc trên ứng dụng VssID.')


_CARD_RATE = re.compile(r'(?:thẻ|mức hưởng|được hưởng)[^.?!\d]{0,20}(80|95|100)\s?(?:%|phần trăm)', re.I)
_BILL = re.compile(r'\bhết\b|viện phí|tiền viện|chi phí|hóa đơn|tổng cộng', re.I)
_RIGHT_PLACE = re.compile(r'đúng (?:tuyến|nơi|chỗ|quy định)|có giấy chuyển|cấp cứu', re.I)
_CENTRAL_STAY = re.compile(r'(?=.*(?:trung ương|chuyên sâu))(?=.*(?:nằm viện|nội trú|nhập viện))', re.I | re.S)
_WENT_ALONE = re.compile(r'\btự (?:ý )?(?:đi|lên|đến|ra|vào|xin|chuyển)|trái tuyến|không (?:có )?giấy (?:chuyển|giới thiệu)|vượt tuyến', re.I)


def hospital_bill_fact(text: str) -> str | None:
    """Biết tiền viện và mức hưởng của thẻ thì nhân sẵn phần quỹ trả, phần tự trả (TT19, TT20)."""
    card = _CARD_RATE.search(text)
    amounts = {round(m.value) for m in money_mentions(normalize(text))}
    if not card or len(amounts) != 1 or not _BILL.search(text):
        return None
    bill, rate = amounts.pop(), int(card[1])
    if _RIGHT_PLACE.search(text) and not _WENT_ALONE.search(text):
        if bill < 0.15 * REFERENCE_LEVEL:
            return (f'Theo khoản 1 Điều 17 Nghị định số 188/2025/NĐ-CP, một lần khám dưới 15% mức lương cơ sở thì quỹ bảo hiểm y tế trả 100%. '
                    f'Như vậy, lần khám hết {vnd(bill)}, dưới mức {vnd(0.15 * REFERENCE_LEVEL)}, nên người bệnh tự trả 0 đồng.')
        paid, rule, how = rate / 100, f'khám đúng quy định thì quỹ trả theo mức hưởng của thẻ', f'{rate}%'
        law = f'khoản 1 Điều 22 {HEALTH_LAW}'
    elif _CENTRAL_STAY.search(text) and _WENT_ALONE.search(text):
        paid, rule, how = rate * 40 / 10_000, 'tự đi nằm viện ở cơ sở cấp chuyên sâu được thanh toán 40% mức hưởng', f'40% của mức {rate}%'
        law = f'điểm g khoản 4 Điều 22 {HEALTH_LAW}'
    else:
        return None
    return (f'Theo {law}, {rule}. Như vậy, viện phí {vnd(bill)} thì quỹ trả {vnd(bill * paid)}, tính bằng {how}. '
            f'Phần còn lại người bệnh tự trả {vnd(bill * (1 - paid))}. Cách tính này áp dụng cho chi phí trong phạm vi bảo hiểm.')


_ONCE_MORE = re.compile(r'thêm (?:một|1) lần|(?:thêm|khoản|trợ cấp|nhận) (?:một|1) lần|(?:một|1) lần[^.?!]{0,20}(?:thêm|bao nhiêu)', re.I)


def extra_years_fact(text: str) -> str | None:
    """Đóng quá 30 năm (nữ), 35 năm (nam): trợ cấp một lần khi nghỉ hưu, mỗi năm 0,5 tháng bình quân (TT24)."""
    man, woman = bool(re.search(r'\bnam\b|\bbố\b|\bông\b|\bchồng\b', text, re.I)), bool(re.search(r'\bnữ\b|\bmẹ\b|\bbà\b|\bvợ\b', text, re.I))
    paid, salary = paid_months(text), salary_vnd(text)
    if not (_ONCE_MORE.search(text) and re.search(r'\bhưu\b|bình quân', text, re.I)) or man == woman or not paid or re.search(r'\brút\b|\bmất\b', text, re.I):
        return None
    limit, who = (35, 'nam') if man else (30, 'nữ')
    years = paid // 12 + (0 if not paid % 12 else 0.5 if paid % 12 <= 6 else 1)
    if years <= limit:
        return None
    extra = years - limit
    say = f'{extra:g}'.replace('.', ',')
    months = f'{extra / 2:g}'.replace('.', ',')
    money = f' Với bình quân {vnd(salary)}, số tiền là {vnd(extra / 2 * salary)}.' if salary else ''
    return (f'Theo khoản 1 và khoản 2 Điều 68 {LAW}, lao động {who} đóng trên {limit} năm được trợ cấp một lần khi nghỉ hưu, mỗi năm cao hơn bằng 0,5 tháng bình quân. '
            f'Như vậy, phần cao hơn là {say} năm nên được thêm {months} tháng bình quân tiền lương đóng.{money} Khoản này nhận cùng lúc nghỉ hưu, ngoài lương hưu hằng tháng. '
            'Năm nào đóng sau khi đã đủ tuổi nghỉ hưu thì năm đó được 2 tháng bình quân.')
