"""Những hoàn cảnh làm đổi hẳn kết luận: ra nước ngoài định cư, nhập ngũ, hưu rồi đi làm lại, thân nhân chưa đủ tuổi, mất sổ.

Bộ câu xoáy 23/12: tìm luật ra đúng điều nhưng Gemini áp nhầm khoản dành cho người khác, nên nói sẵn kết luận.
"""
import re
from datetime import date

from money import REFERENCE_LEVEL, salary_vnd, vnd
from paid_time import paid_months
from retirement_age import _birth_when, _say, retirement_age

LAW = 'Luật Bảo hiểm xã hội số 41/2024/QH15'
JOBS_LAW = 'Luật Việc làm số 74/2025/QH15'
LABOUR_CODE = 'Bộ luật Lao động số 45/2019/QH14'

ON_PENSION = re.compile(r'(?:đang|vẫn|đã) (?:hưởng|nhận|lãnh|lĩnh|ăn) lương hưu|(?:đã|vừa|mới) (?:nghỉ|về) hưu|\bhưu rồi', re.I)
_WORKS_AGAIN = re.compile(r'đi làm|\b(?:thuê|mướn|tuyển|mời)\b|làm (?:lại|thêm|tiếp)|ký hợp đồng|có hợp đồng|được (?:thuê|mời|nhận)', re.I)
_MUST_PAY = re.compile(r'\bđóng\b|tham gia', re.I)
_DEATH = re.compile(r'\b(?:mất|qua đời|chết|từ trần)\b(?!\s*(?:sổ|sức|thẻ|việc|bao|\d))', re.I)


def working_pensioner_fact(text: str) -> str | None:
    """Đang hưởng lương hưu mà đi làm lại: không đóng BHXH, BHTN; công ty trả thêm vào lương (V13 23/12)."""
    if not (ON_PENSION.search(text) and _WORKS_AGAIN.search(text) and _MUST_PAY.search(text) and re.search(r'bảo hiểm|bhxh', text, re.I)):
        return None
    if _DEATH.search(text) or re.search(r'tự nguyện|(?:chưa|không) (?:được )?(?:hưởng|nhận|có) lương hưu', text, re.I):
        return None
    return (f'Theo điểm a khoản 7 Điều 2 {LAW}, người đang hưởng lương hưu không thuộc đối tượng tham gia bảo hiểm xã hội bắt buộc. '
            f'Theo khoản 2 Điều 31 {JOBS_LAW}, người này cũng không thuộc đối tượng tham gia bảo hiểm thất nghiệp. '
            f'Theo khoản 3 Điều 168 {LABOUR_CODE}, công ty phải trả thêm cùng kỳ lương một khoản tương đương mức công ty đóng bảo hiểm cho người lao động. '
            'Như vậy, người đang hưởng lương hưu mà đi làm lại thì không phải đóng bảo hiểm xã hội bắt buộc và bảo hiểm thất nghiệp. '
            'Bảo hiểm y tế đã do cơ quan bảo hiểm xã hội đóng. Công ty trả thêm vào lương khoản tiền tương đương mức công ty đáng lẽ phải đóng.')


_JOBLESS = re.compile(r'thất nghiệp|\bbhtn\b', re.I)
_ENLIST = re.compile(r'nghĩa vụ quân sự|nhập ngũ|đi bộ đội|đi lính|nghĩa vụ (?:tham gia )?công an|dân quân thường trực', re.I)
_SETTLE = re.compile(r'định cư', re.I)


def jobless_but_leaving_fact(text: str) -> str | None:
    """Nghỉ việc rồi nhập ngũ hoặc ra nước ngoài định cư thì không có trợ cấp thất nghiệp (V21 23/12)."""
    who = 'thực hiện nghĩa vụ quân sự' if _ENLIST.search(text) else 'ra nước ngoài định cư' if _SETTLE.search(text) else None
    if not who or not _JOBLESS.search(text):
        return None
    point = 'b' if _ENLIST.search(text) else 'e'
    if re.search(r'(?:đang|được|mới) (?:hưởng|nhận|lãnh|lĩnh)[^.?!;]{0,30}thất nghiệp|còn (?:lại )?\d+ tháng|\d+ tháng còn lại', text, re.I):
        # Khoản 5 Điều 41: nhập ngũ thì được bảo lưu, định cư (điểm e) thì không (U04 23/12).
        rest = ('phần chưa hưởng được bảo lưu cho lần sau, với điều kiện bạn báo việc nhập ngũ cho tổ chức dịch vụ việc làm công' if point == 'b' else
                'phần chưa hưởng không được bảo lưu')
        return (f'Theo điểm {point} khoản 4 và khoản 5 Điều 41 {JOBS_LAW}, đang hưởng trợ cấp thất nghiệp mà {who} thì bị chấm dứt hưởng. '
                f'Như vậy, trợ cấp bị chấm dứt, các tháng còn lại không được nhận nữa, nhưng {rest}.' if point == 'b' else
                f'Theo điểm {point} khoản 4 và khoản 5 Điều 41 {JOBS_LAW}, đang hưởng trợ cấp thất nghiệp mà {who} thì bị chấm dứt hưởng. '
                f'Như vậy, các tháng còn lại không được nhận nữa và {rest}.')
    kept = (' Phải báo việc nhập ngũ cho tổ chức dịch vụ việc làm công thì phần chưa hưởng mới được bảo lưu, theo khoản 5 Điều 41.' if point == 'b' else '')
    later = ' Tuy vậy, thời gian đã đóng mà chưa hưởng vẫn được cộng vào lần xét hưởng sau.' if point == 'b' else ''
    return (f'Theo điểm d khoản 1 Điều 38 {JOBS_LAW}, trong 10 ngày làm việc từ ngày nộp đủ hồ sơ mà {who} thì không đủ điều kiện hưởng trợ cấp thất nghiệp. '
            f'Theo điểm {point} khoản 4 Điều 41 Luật này, đang hưởng trợ cấp mà {who} thì bị chấm dứt hưởng.{kept} '
            f'Như vậy, nghỉ việc để {who} thì không được hưởng trợ cấp thất nghiệp.{later}')


_BOOK_LOST = re.compile(r'(?:\bmất|thất lạc|rách|hỏng|cấp lại)\b[^.?!,]{0,15}\bsổ\b|\bsổ\b[^.?!,]{0,30}(?:\bmất\b|thất lạc|rách|hỏng|cấp lại)', re.I)


def lost_book_fact(text: str) -> str | None:
    """Mất sổ BHXH thì nộp gì, ở đâu; kho không có thời hạn riêng cho việc cấp lại (V25 23/12)."""
    if not (_BOOK_LOST.search(text) and re.search(r'cấp lại|làm lại|xin lại|phải làm|làm sao|thế nào|ở đâu|bao lâu', text, re.I)):
        return None
    return ('Theo điểm c khoản 1 Điều 4 Quyết định số 366/QĐ-BHXH, người xin cấp lại sổ bảo hiểm xã hội kê khai hồ sơ kèm bản sao giấy tờ liên quan nếu có. '
            'Hồ sơ nộp cho đơn vị sử dụng lao động hoặc cơ quan bảo hiểm xã hội. '
            'Như vậy, còn đi làm thì nộp hồ sơ xin cấp lại sổ qua công ty, đã nghỉ việc thì nộp cho cơ quan bảo hiểm xã hội. '
            'Tài liệu không nêu thời hạn riêng cho việc cấp lại sổ, nên bạn hỏi ngày trả khi nộp hồ sơ.')


_RELATIVE = r'(vợ|chồng|mẹ|má|bà|bố|ba|cha|ông)'
_RELATIVE_AGE = re.compile(r'\b' + _RELATIVE + r'(?:\s+(?:tôi|mình|em|cháu|của|nay|năm nay|hiện|đang|đã|mới|chỉ|được|khoảng|vợ|chồng)){0,5}\s+(\d{2})\s*tuổi', re.I)
_OWN_AGE = re.compile(r'(?<!con )(?<!cháu )(?<!bé )\b(?:tôi|mình|em)(?:\s+(?:nay|năm nay|hiện|đang|đã|mới|chỉ|được|khoảng|là|vợ|chồng)){0,4}\s+(\d{2})\s*tuổi', re.I)
_WOMAN = {'vợ', 'mẹ', 'má', 'bà'}
_SURVIVOR_ASK = re.compile(r'\btuất\b|chế độ|được (?:hưởng |nhận )?(?:những )?gì', re.I)
_WEAK = re.compile(r'suy giảm|khuyết tật|mất sức', re.I)
_PAID_JOB = re.compile(r'(?:đang|vẫn|còn) (?:đi làm|làm việc|làm công ty)', re.I)
_OWN_MONTHLY = re.compile(r'(?<!không )(?<!chưa )(?:có|hưởng|nhận|lãnh|lĩnh) lương hưu', re.I)


def _survivor_with_age(text: str):
    """(cách gọi, là nữ, tuổi) của người còn sống mà câu hỏi nêu tuổi."""
    died = next((m for m in re.finditer(r'\b' + _RELATIVE + r'\b[^.?!,]{0,60}?' + _DEATH.pattern, text, re.I)), None)
    if not died:
        return None
    gone = died[1].lower()
    for match in _RELATIVE_AGE.finditer(text):
        name = match[1].lower()
        if name != gone:
            return f'{name} bạn', name in _WOMAN, int(match[2])
    own = _OWN_AGE.search(text)
    if own and gone in ('vợ', 'chồng'):
        return 'bạn', gone == 'chồng', int(own[1])
    return None


def survivor_age_fact(text: str, today: date) -> str | None:
    """Vợ, chồng, cha, mẹ có đủ tuổi nhận tuất hằng tháng không: xét tuổi ở tháng người kia chết (V07 23/12)."""
    if not (_DEATH.search(text) and _SURVIVOR_ASK.search(text)) or _WEAK.search(text) or re.search(r'\btuất (?:một|1) lần|tự nguyện', text, re.I):
        return None
    person, paid = _survivor_with_age(text), paid_months(text)
    if not person or not (ON_PENSION.search(text) or (paid or 0) >= 15 * 12):
        return None
    name, woman, age = person
    need = retirement_age('nu' if woman else 'nam', today.year)
    sex = 'nữ' if woman else 'nam'
    rule = (f'Theo điểm c và điểm d khoản 2 Điều 86 {LAW}, vợ, chồng, cha, mẹ phải đủ tuổi nghỉ hưu mới được tuất hằng tháng. '
            'Người chưa đủ tuổi thì phải suy giảm khả năng lao động từ 81% trở lên. '
            'Theo khoản 1 Điều 87 Luật này, mỗi thân nhân đủ điều kiện được tuất hằng tháng bằng 50% mức tham chiếu. '
            'Theo khoản 3 Điều 86, người đang hưởng tiền lương và đóng bảo hiểm xã hội bắt buộc hoặc đang có lương hưu từ mức tham chiếu trở lên thì không được. ')
    if (age, 0) < need:
        return (f'{rule}Như vậy, {name} chưa được hưởng tuất hằng tháng vì mới {age} tuổi, chưa đủ tuổi nghỉ hưu của lao động {sex} năm {today.year} là {_say(need)}. '
                'Nếu gia đình không còn ai đủ điều kiện hưởng hằng tháng thì nhận trợ cấp tuất một lần. ')
    if _PAID_JOB.search(text):
        return (f'{rule}Như vậy, {name} đã đủ tuổi nhưng chưa được hưởng tuất hằng tháng nếu còn đi làm có lương và đóng bảo hiểm xã hội bắt buộc. ')
    if _OWN_MONTHLY.search(ON_PENSION.sub(' ', text, count=1)):
        return None
    return (f'{rule}Như vậy, {name} đủ tuổi hưởng tuất hằng tháng nếu không còn đi làm đóng bảo hiểm bắt buộc và không có lương hưu. '
            f'Mỗi thân nhân đủ điều kiện được {vnd(REFERENCE_LEVEL * .5)} một tháng. ')


_ALL_DUE = re.compile(r'được (?:hưởng |nhận )?(?:những )?(?:trợ cấp |tiền |khoản )?(?:gì|nào)|(?:chế độ|trợ cấp|khoản) (?:gì|nào)|quyền lợi|những khoản', re.I)


def worker_left_fact(text: str) -> str | None:
    """Người đang đóng mất, hỏi gia đình được những gì: mai táng, rồi tuất hằng tháng hay một lần theo mốc 15 năm (V08 23/12)."""
    paid = paid_months(text)
    if paid is None or paid < 12 or not (_DEATH.search(text) and _ALL_DUE.search(text)):
        return None
    if ON_PENSION.search(text) or re.search(r'tự nguyện|tai nạn|nghề nghiệp', text, re.I):
        return None
    years, rest = divmod(paid, 12)
    time = f'{years} năm' + (f' {rest} tháng' if rest else '')
    lead = (f'Theo điểm a khoản 1 và khoản 2 Điều 85 {LAW}, người đóng bảo hiểm xã hội bắt buộc từ đủ 12 tháng chết thì có trợ cấp mai táng bằng 10 lần mức tham chiếu. ')
    funeral = f'Như vậy, người lo mai táng nhận {vnd(10 * REFERENCE_LEVEL)}. '
    if paid < 15 * 12:
        half = 0 if not rest else .5 if rest <= 6 else 1
        months = f'{max((years + half) * 2, 3):g}'.replace('.', ',')
        return (f'{lead}Theo điểm a khoản 2 Điều 88 và khoản 1 Điều 89 Luật này, đóng chưa đủ 15 năm thì thân nhân nhận tuất một lần. '
                'Mỗi năm đóng từ năm 2014 bằng 02 tháng bình quân tiền lương đóng, mỗi năm trước đó bằng 1,5 tháng. '
                f'{funeral}Đóng {time}, chưa đủ 15 năm, nên thân nhân nhận tuất một lần, không có tuất hằng tháng. '
                f'Nếu đều đóng từ năm 2014 trở đi thì tuất một lần bằng {months} tháng bình quân tiền lương đóng bảo hiểm.')
    return (f'{lead}Theo điểm a khoản 1 Điều 86 và khoản 1 Điều 87 Luật này, đóng từ đủ 15 năm thì mỗi thân nhân đủ điều kiện được tuất hằng tháng bằng 50% mức tham chiếu. '
            f'{funeral}Mỗi thân nhân đủ điều kiện được {vnd(REFERENCE_LEVEL * .5)} một tháng, tối đa 04 người. '
            'Con được hưởng đến khi đủ 18 tuổi. Vợ, chồng, cha, mẹ phải đủ tuổi nghỉ hưu hoặc suy giảm khả năng lao động từ 81%.')


_IN_PRISON = re.compile(r'(?:ở|đi|ngồi|vào|bị|trong) tù|phạt tù|tù (?:giam|treo)|án treo|chấp hành án|bị (?:tạm )?giam|trại giam', re.I)
_PENSION_PAY = re.compile(r'lương hưu|(?:tiền|hưởng) hưu', re.I)


def prisoner_pension_fact(text: str) -> str | None:
    """Phạt tù không nằm trong các trường hợp tạm dừng, chấm dứt lương hưu ở Điều 75 (R19 23/12: máy từ chối)."""
    if not (_IN_PRISON.search(text) and _PENSION_PAY.search(text)) or _DEATH.search(text):
        return None
    return (f'Theo khoản 1 Điều 75 {LAW}, lương hưu chỉ tạm dừng khi xuất cảnh trái phép, bị Tòa án tuyên bố mất tích hoặc không xác minh được thông tin người hưởng. '
            'Khoản 2 Điều này nêu các trường hợp chấm dứt, cũng không có việc bị phạt tù. '
            'Theo điểm d khoản 2 Điều 10 Luật này, người hưởng được ủy quyền bằng văn bản có chứng thực cho người khác nhận thay, hiệu lực tối đa 12 tháng. '
            'Như vậy, người đang chấp hành án tù vẫn được hưởng lương hưu. '
            'Người đó có thể ủy quyền cho người nhà nhận thay, văn bản ủy quyền phải chứng thực và có hiệu lực tối đa 12 tháng.')


_UNPAID_LEAVE = re.compile(r'(?:nghỉ|xin nghỉ)[^.?!]{0,40}không (?:hưởng )?lương|nghỉ không (?:ăn |hưởng )?lương', re.I)


def unpaid_leave_fact(text: str) -> str | None:
    """Nghỉ không lương từ 14 ngày làm việc trong tháng: tháng đó không đóng, không tính năm (khoản 5 Điều 33; R01 23/12)."""
    if not (_UNPAID_LEAVE.search(text) and re.search(r'bảo hiểm|bhxh|đóng', text, re.I)) or re.search(r'thất nghiệp|ốm|tai nạn', text, re.I):
        return None
    after_birth = ('Theo khoản 3 Điều 139 Bộ luật Lao động số 45/2019/QH14, hết thời gian thai sản có thể nghỉ thêm không lương nếu công ty đồng ý. '
                   if re.search(r'thai sản|\bsinh\b|đẻ', text, re.I) else '')
    return (f'Theo khoản 5 Điều 33 {LAW}, tháng nào không hưởng lương từ 14 ngày làm việc trở lên thì không phải đóng bảo hiểm xã hội tháng đó. '
            f'Trường hợp hai bên thỏa thuận vẫn đóng thì đóng theo mức của tháng gần nhất. {after_birth}'
            'Theo điểm c khoản 5 Điều 12 Luật Bảo hiểm y tế, Văn bản hợp nhất số 40/VBHN-VPQH, người nghỉ không hưởng lương thuộc nhóm tự đóng bảo hiểm y tế. '
            'Như vậy, nghỉ không lương từ 14 ngày làm việc trở lên trong tháng thì không phải đóng bảo hiểm xã hội tháng đó, và tháng đó không được cộng vào thời gian đóng. '
            'Muốn không bị hụt thì thỏa thuận với công ty đóng tiếp theo mức lương tháng gần nhất. Bảo hiểm y tế trong lúc nghỉ thì tự đóng.')


_LEFT_ON = re.compile(r'(?:nghỉ (?:việc|làm)|thôi việc)[^.?!\d]{0,25}(?:từ\s+)?ngày\s+(\d{1,2})(?!\s*tháng|/|\d)', re.I)
_THAT_MONTH = re.compile(r'tháng (?:đó|này|ấy|nghỉ|cuối)', re.I)


def leaving_month_fact(text: str) -> str | None:
    """Nghỉ việc giữa tháng: tháng đó đóng hay không tùy có mất từ 14 ngày làm việc hay không (Q15 23/12)."""
    left = _LEFT_ON.search(text)
    if not (left and _THAT_MONTH.search(text) and re.search(r'đóng|bảo hiểm|bhxh', text, re.I)) or not 1 <= int(left[1]) <= 31:
        return None
    day = int(left[1])
    rule = f'Theo khoản 5 Điều 33 {LAW}, tháng nào không hưởng lương từ 14 ngày làm việc trở lên thì không phải đóng bảo hiểm xã hội tháng đó. '
    if day <= 10:
        return (f'{rule}Như vậy, nghỉ việc từ ngày {day} thì phần còn lại của tháng thường từ 14 ngày làm việc trở lên, nên tháng đó không phải đóng bảo hiểm xã hội. '
                'Tháng đó cũng không được cộng vào thời gian đóng.')
    if day >= 16:
        return (f'{rule}Như vậy, nghỉ việc từ ngày {day} thì số ngày không lương chưa tới 14 ngày làm việc, nên tháng đó vẫn đóng bảo hiểm xã hội và vẫn được tính. ')
    return (f'{rule}Như vậy, nghỉ việc từ ngày {day} thì phải đếm số ngày làm việc còn lại của tháng. '
            'Còn từ 14 ngày làm việc trở lên thì tháng đó không đóng, ít hơn thì tháng đó vẫn đóng.')


_WAIT_OR_TAKE = re.compile(r'\b(?:rút|lấy)\b[^.?!]{0,40}\b(?:hay|hoặc)\b[^.?!]{0,25}(?:chờ|đợi|để|đóng tiếp|đóng thêm|lương hưu)|'
                           r'(?:chờ|đợi|để dành|đóng tiếp|đóng thêm|lương hưu)[^.?!]{0,30}\b(?:hay|hoặc)\b[^.?!]{0,20}\b(?:rút|lấy)\b', re.I)
_IS_WOMAN = re.compile(r'\bnữ\b|\b(?:mẹ|vợ|chị|bà|cô|dì)\b', re.I)
_IS_MAN = re.compile(r'\bnam\b|\b(?:bố|cha|ba|chồng|ông|chú|bác trai)\b', re.I)
_ANY_AGE = re.compile(r'(\d{2})\s*tuổi', re.I)


def wait_or_withdraw_fact(text: str, today: date) -> str | None:
    """Nên rút một lần hay chờ lương hưu: nói mỗi bên được gì, mất gì (Q06 23/12: chỉ nói nên chờ, không có năm và mức)."""
    paid = paid_months(text)
    if not (_WAIT_OR_TAKE.search(text) and paid) or re.search(r'thất nghiệp|tự nguyện|nước ngoài|định cư|ung thư', text, re.I):
        return None
    years, woman, man = paid // 12, _IS_WOMAN.search(text), _IS_MAN.search(text)
    rule = (f'Theo điểm a khoản 1 Điều 64 {LAW}, đủ tuổi nghỉ hưu và đóng từ đủ 15 năm thì được lương hưu hằng tháng. '
            'Theo điểm đ khoản 1 Điều 70 Luật này, người đóng trước ngày 01/7/2025, chưa đủ 20 năm, sau 12 tháng không đóng nữa thì được rút một lần. ')
    can_take = ('Rút một lần thì nhận tiền ngay nhưng số năm đã đóng bị xóa, sau này không có lương hưu từ số năm đó. ' if years < 20 else
                'Đã đóng từ đủ 20 năm thì không được rút theo cách chờ 12 tháng. ')
    if years < 15:
        return (f'{rule}Như vậy, mới đóng {years} năm thì còn thiếu {15 - years} năm mới đủ mức tối thiểu 15 năm. '
                f'Đóng tiếp cho đủ thì được lương hưu hằng tháng và thẻ bảo hiểm y tế đến cuối đời. {can_take}'.rstrip())
    when = percent = ''
    if bool(woman) != bool(man):
        rate = min(45 + 2 * (years - 15), 75) if woman else (40 + years - 15 if years < 20 else min(45 + 2 * (years - 20), 75))
        percent = f' bằng {rate}% bình quân lương đóng'
        age = _ANY_AGE.search(text)
        reach = _birth_when('nu' if woman else 'nam', today.year - int(age[1]), None) if age else None
        if reach:
            when = f', khi {reach[2]}, khoảng năm {reach[0]},'
    return (f'{rule}Như vậy, đã đóng {years} năm nên chờ có lợi hơn{when} được lương hưu hằng tháng{percent}, kèm thẻ bảo hiểm y tế. {can_take}').rstrip()


_PENSION_WORD = re.compile(r'lương hưu', re.I)
_DIED = re.compile(r'\b(?:mất|qua đời|chết|từ trần)\b', re.I)
_GROWN_CHILD = re.compile(r'(?:\b(?:con|chúng tôi|anh em|chị em|mấy đứa)\b|(?:^|[,.;]\s*|còn |thì )tôi\b)[^.?!]{0,30}?(\d{2})\s*tuổi', re.I)


def grown_children_fact(text: str) -> str | None:
    """Người có lương hưu mất, chỉ còn con đã lớn: mai táng và tuất một lần, không có tuất hằng tháng (P06 23/12)."""
    age = _GROWN_CHILD.search(text)
    if not (_PENSION_WORD.search(text) and _DIED.search(text) and age and int(age[1]) >= 18) or \
            re.search(r'\b(?:vợ|chồng)\b|suy giảm|khuyết tật|chưa có lương hưu|không có lương hưu', text, re.I):
        return None
    pension = salary_vnd(text)
    money = (f' Với lương hưu {vnd(pension)}, khoản này từ {vnd(3 * pension)} đến {vnd(48 * pension)}.' if pension else '')
    return (f'Theo khoản 2 Điều 85 {LAW}, người lo mai táng được nhận 10 lần mức tham chiếu. '
            'Theo khoản 2 Điều 86 Luật này, con từ đủ 18 tuổi chỉ được tuất hằng tháng khi suy giảm khả năng lao động từ 81% trở lên. '
            'Theo điểm b khoản 2 Điều 88 Luật này, không có thân nhân hưởng hằng tháng thì được tuất một lần. '
            'Theo khoản 2 Điều 89 Luật này, chết trong 02 tháng đầu hưởng lương hưu thì bằng 48 tháng lương hưu. '
            'Sau đó mỗi tháng đã hưởng giảm 0,5 tháng, thấp nhất còn 03 tháng lương hưu. '
            f'Như vậy, người lo mai táng được nhận {vnd(10 * REFERENCE_LEVEL)}. '
            f'Con đã lớn không có tuất hằng tháng nhưng gia đình được nhận tuất một lần, từ 3 đến 48 tháng lương hưu tùy thời gian đã hưởng.{money} '
            'Người vợ hoặc chồng còn sống mà đủ tuổi nghỉ hưu thì có thể được tuất hằng tháng.')


_ON_JOBLESS_MONEY = re.compile(r'(?:hưởng|nhận|lĩnh|lãnh)\s+(?:tiền\s+|trợ cấp\s+)*thất nghiệp|thất nghiệp (?:được |sang )?tháng thứ', re.I)
_FOUND_JOB = re.compile(r'(?:xin|tìm|kiếm|có)\s+(?:được\s+)?(?:việc|chỗ làm|công việc)|đi làm (?:lại|chỗ|công ty|ở)|công ty (?:mới|khác) nhận', re.I)
_REST = re.compile(r'còn lại|chưa (?:hưởng|nhận|lĩnh|lãnh)|bảo lưu|để dành|cộng|tiếp|có mất', re.I)


def job_found_fact(text: str) -> str | None:
    """Đang hưởng thất nghiệp mà có việc: dừng hưởng, tháng chưa hưởng được bảo lưu nếu báo đúng (P08 23/12)."""
    if not (_ON_JOBLESS_MONEY.search(text) and _FOUND_JOB.search(text) and _REST.search(text)) or re.search(r'thông báo (?:về )?(?:việc )?tìm', text, re.I):
        return None
    law = 'Luật Việc làm số 74/2025/QH15'
    return (f'Theo điểm a khoản 4 Điều 41 {law}, có việc làm thuộc diện đóng bảo hiểm xã hội bắt buộc thì chấm dứt hưởng trợ cấp thất nghiệp. '
            'Theo khoản 5 Điều 41 Luật này, trường hợp đó được bảo lưu thời gian đóng để tính cho lần sau, trừ khi không thông báo đã có việc làm. '
            'Như vậy, có việc làm mới thì không nhận tiếp các tháng còn lại. '
            'Phần chưa hưởng không mất mà được bảo lưu cho lần sau, với điều kiện phải báo cho trung tâm dịch vụ việc làm là đã có việc.')


_JOB_REPORT = re.compile(r'(?:khai báo|thông báo|trình diện|điểm danh)[^.?!]{0,25}(?:tìm )?(?:kiếm )?(?:việc|thất nghiệp|hằng tháng|hàng tháng)|'
                         r'thất nghiệp[^.?!]{0,40}(?:khai báo|thông báo|trình diện)', re.I)
_FORGOT = re.compile(r'quên|không (?:đi|kịp|đến|lên)|chưa (?:đi|kịp)|trễ|muộn|bỏ lỡ|lỡ', re.I)


def missed_job_report_fact(text: str) -> str | None:
    """Quên thông báo tìm việc một tháng: tạm dừng, mất tháng đó, khai lại thì hưởng tiếp (P09 23/12)."""
    if not (_JOB_REPORT.search(text) and _FORGOT.search(text)):
        return None
    law = 'Luật Việc làm số 74/2025/QH15'
    return (f'Theo khoản 2 Điều 41 {law}, tháng nào không thông báo tìm kiếm việc làm thì bị tạm dừng trợ cấp thất nghiệp. '
            'Thời gian tạm dừng không được trả tiền và không được bảo lưu. '
            'Theo khoản 3 Điều này, còn thời gian hưởng thì được hưởng tiếp khi thông báo trở lại. '
            'Theo điểm đ khoản 4 Điều này, không thông báo 03 tháng liên tục thì bị chấm dứt hưởng. '
            'Như vậy, quên một tháng thì bị tạm dừng và mất tiền trợ cấp của thời gian đó. '
            'Tháng sau đi thông báo lại thì được hưởng tiếp những tháng còn lại. Bỏ 3 tháng liên tục thì bị cắt hẳn.')


_SURROGATE = re.compile(r'mang thai hộ|đẻ (?:thuê|hộ)', re.I)


def surrogate_fact(text: str) -> str | None:
    """Người mang thai hộ: nghỉ tới khi giao con, ít nhất đủ 60 ngày (khoản 3 Điều 54; P14 23/12: Gemini đọc nguyên văn luật)."""
    if not _SURROGATE.search(text) or re.search(r'\bnhờ\b|nhận con', text, re.I) or not re.search(r'nghỉ|mấy|bao lâu|bao nhiêu|được gì|chế độ', text, re.I):
        return None
    return (f'Theo điểm a khoản 3 Điều 54 {LAW}, người mang thai hộ được nghỉ thai sản đến khi giao con cho bên nhờ. '
            'Thời gian nghỉ không quá mức của lao động nữ sinh con là 06 tháng. '
            'Người này cần đóng đủ điều kiện tại khoản 2 hoặc khoản 3 Điều 50 Luật này. '
            'Như vậy, người mang thai hộ được nghỉ đến ngày giao con, tối đa 6 tháng. '
            'Giao con sớm thì vẫn được nghỉ cho đủ 60 ngày tính từ ngày sinh.')


_GIVE_BOOK = re.compile(r'(?:trả|chốt|lấy|nhận)(?:\s+(?:lại|được))?\s+sổ', re.I)


def return_book_fact(text: str) -> str | None:
    """Nghỉ việc thì bao lâu có sổ: công ty làm thủ tục, cơ quan bảo hiểm xã hội xác nhận trong 05 ngày (CB24 23/12)."""
    if not (_GIVE_BOOK.search(text) and re.search(r'bao lâu|mấy ngày|bao nhiêu ngày|khi nào|thời hạn|chưa trả|không trả', text, re.I)
            and re.search(r'nghỉ|thôi việc|công ty|hợp đồng', text, re.I)) or re.search(r'\bnợ\b|\bmất sổ\b', text, re.I):
        return None
    return (f'Theo điểm a khoản 3 Điều 48 {LABOUR_CODE}, công ty phải hoàn thành thủ tục xác nhận thời gian đóng và trả lại sổ. '
            'Theo điểm c khoản 1 Điều 14 Nghị định số 374/2025/NĐ-CP, cơ quan bảo hiểm xã hội xác nhận và trả sổ trong 05 ngày làm việc. '
            'Thời hạn này tính từ ngày nhận được đề nghị của công ty. '
            'Như vậy, sau khi công ty gửi đề nghị, cơ quan bảo hiểm xã hội xác nhận và trả sổ trong 5 ngày làm việc. '
            'Luật bắt buộc công ty làm thủ tục này nhưng không ghi riêng số ngày công ty phải gửi. '
            'Công ty chậm gửi thì bạn yêu cầu bằng văn bản, vì hồ sơ thất nghiệp phải nộp trong 3 tháng.')


_STATE_CARD = re.compile(r'(?:nhà nước|ngân sách|xã)\s+(?:cấp|cho|đóng|mua|tặng)|thẻ[^.?!,]{0,20}(?:miễn phí|nhà nước|hộ nghèo|dân tộc)|được cấp thẻ', re.I)
_PUPIL = re.compile(r'học sinh|sinh viên|\btrường\b|đi học', re.I)
_CHARGED = re.compile(r'\bthu\b|\bđóng\b|\bmua\b|\bnộp\b', re.I)


def state_card_pupil_fact(text: str) -> str | None:
    """Học sinh đã có thẻ do Nhà nước đóng thì không đóng thêm ở trường (TH10 23/12: bị từ chối)."""
    if not (_STATE_CARD.search(text) and _PUPIL.search(text) and _CHARGED.search(text) and re.search(r'bảo hiểm y tế|bhyt|\bthẻ\b', text, re.I)):
        return None
    if re.search(r'hỗ trợ|cận nghèo', text, re.I):
        return None
    return ('Theo điểm a khoản 5 Điều 13 Luật Bảo hiểm y tế, Văn bản hợp nhất số 40/VBHN-VPQH, người thuộc nhiều nhóm thì đóng theo nhóm xếp trước tại Điều 12. '
            'Nhóm do ngân sách nhà nước đóng ở khoản 3 Điều 12, xếp trước nhóm học sinh, sinh viên ở khoản 4. '
            'Như vậy, học sinh đã có thẻ do Nhà nước đóng thì không phải đóng thêm bảo hiểm y tế ở trường. '
            'Gia đình nên đưa thẻ hoặc giấy chứng minh thuộc diện được cấp cho nhà trường. '
            'Trường đã thu tiền thì đề nghị trả lại, còn vướng thì hỏi cơ quan bảo hiểm xã hội nơi cấp thẻ.')


_PAID_UNTIL = re.compile(r'thất nghiệp[^.?!,]{0,20}?(?:đến|tới)(?: hết)?\s+(?:tháng (\d{1,2})\s*(?:năm|/)\s*)?(?:năm\s+)?(20\d\d)', re.I)
_LEAVES_AT = re.compile(r'tháng (\d{1,2})\s*(?:năm|/)\s*(20\d\d)[^.?!]{0,15}\bnghỉ\b|\bnghỉ\b[^.?!]{0,20}tháng (\d{1,2})\s*(?:năm|/)\s*(20\d\d)', re.I)


def lapsed_jobless_fact(text: str) -> str | None:
    """Ngừng đóng thất nghiệp từ mấy năm trước: không đủ 12 tháng trong 24 tháng, nhưng thời gian cũ được cộng (TH16 23/12)."""
    until, leaves = _PAID_UNTIL.search(text), _LEAVES_AT.search(text)
    if not (until and leaves):
        return None
    month, year = (leaves[1], leaves[2]) if leaves[1] else (leaves[3], leaves[4])
    gap = int(year) * 12 + int(month) - int(until[2]) * 12 - int(until[1] or 12)
    if gap <= 24:
        return None
    return (f'Theo điểm b khoản 1 Điều 38 {JOBS_LAW}, phải đóng từ đủ 12 tháng trong 24 tháng trước khi nghỉ. '
            'Hợp đồng dưới 12 tháng thì tính trong 36 tháng. '
            'Theo khoản 1 Điều 35 Luật này, thời gian đóng mà chưa hưởng trợ cấp thì được cộng lại. '
            f'Như vậy, đã ngừng đóng thất nghiệp từ {gap // 12} năm trước khi nghỉ nên lần này chưa được hưởng trợ cấp thất nghiệp. '
            f'Thời gian đóng đến năm {until[2]} không mất mà được cộng vào lần sau, khi đi làm lại và đóng đủ điều kiện.')


def low_pension_fact(text: str) -> str | None:
    """Lương hưu thấp hơn lương tối thiểu có được nâng không (TH30 23/12)."""
    if not (_PENSION_WORD.search(text) and re.search(r'lương tối thiểu|lương cơ sở|thấp quá|quá thấp|thấp hơn', text, re.I)
            and re.search(r'\bnâng\b|\bbù\b|tăng (?:lên|cho)|bằng (?:mức )?lương tối thiểu|thấp nhất', text, re.I)):
        return None
    return (f'Theo khoản 1 Điều 67 {LAW}, lương hưu được điều chỉnh theo mức tăng giá tiêu dùng, không theo lương tối thiểu. '
            'Theo khoản 11 Điều 141 Luật này, người tham gia trước ngày 01/7/2025 và đóng bắt buộc từ đủ 20 năm có mức sàn riêng. '
            'Mức sàn này bằng mức tham chiếu. '
            'Theo Điều 2 Nghị định số 162/2026/NĐ-CP, lương hưu tăng thêm 8% từ ngày 01/7/2026. '
            'Như vậy, lương hưu không được nâng lên bằng lương tối thiểu. '
            f'Người đã đóng bắt buộc từ đủ 20 năm thì lương hưu thấp nhất bằng mức tham chiếu, hiện là {vnd(REFERENCE_LEVEL)}. '
            'Lương hưu đang hưởng được tăng theo từng đợt Chính phủ điều chỉnh, gần nhất là 8% từ tháng 7/2026.')


_SUDDEN_ILLNESS = re.compile(r'đột quỵ|tai biến|nhồi máu|đau tim|ngất', re.I)
_OUTSIDE_WORK = re.compile(r'ở nhà|tại nhà|sau khi (?:đi )?làm|hết giờ|ngoài giờ|ngày nghỉ|buổi tối', re.I)


def illness_not_accident_fact(text: str) -> str | None:
    """Bệnh phát ở nhà không phải tai nạn lao động nhưng có chế độ ốm đau (TH32 23/12)."""
    if not (_SUDDEN_ILLNESS.search(text) and _OUTSIDE_WORK.search(text) and re.search(r'tai nạn lao động', text, re.I)):
        return None
    return ('Theo khoản 8 Điều 3 Luật An toàn, vệ sinh lao động số 84/2015/QH13, tai nạn lao động xảy ra trong lúc làm việc, gắn với công việc được giao. '
            f'Theo điểm a khoản 1 Điều 42 {LAW}, người lao động điều trị bệnh không phải bệnh nghề nghiệp thì được hưởng ốm đau. '
            'Như vậy, phát bệnh ở nhà ngoài giờ làm không phải tai nạn lao động. '
            'Người bệnh được hưởng chế độ ốm đau, mỗi ngày nghỉ được 75% lương đóng bảo hiểm xã hội chia 24, và được bảo hiểm y tế trả viện phí theo thẻ.')


_COUPLE_YEARS = re.compile(r'\b(chồng|vợ|bố|ba|cha|mẹ|má|ông|bà)\b(?:\s+(?:tôi|mình|em|đã|thì|được|có))*\s+(?:đóng\s+)?(?:được\s+)?(\d{1,2})\s*năm(?!\s*tuổi)', re.I)


def couple_rate_fact(text: str) -> str | None:
    """Chồng đóng 30 năm, vợ đóng 25 năm: tỷ lệ của từng người (TT29 23/12: lời đáp chỉ tính 30 năm cho cả hai)."""
    people = {}
    for who, years in _COUPLE_YEARS.findall(text):
        people.setdefault(who.lower(), int(years))
    if len(people) != 2 or not re.search(r'hưu', text, re.I) or not re.search(r'%|phần trăm|bao nhiêu|mỗi người', text, re.I):
        return None
    if salary_vnd(text) or min(people.values()) < 15 or re.search(r'trước tuổi|suy giảm|nghỉ sớm|\btuất\b', text, re.I):
        return None
    said = []
    for who, years in people.items():
        woman = who in _WOMAN
        rate = 45 + 2 * (years - 15) if woman else 40 + (years - 15) if years < 20 else 45 + 2 * (years - 20)
        said.append(f'{who} đóng {years} năm được {min(rate, 75)}%')
    return (f'Theo khoản 1 Điều 66 {LAW}, lao động nữ đóng 15 năm được 45%, lao động nam đóng 20 năm được 45%. '
            'Sau đó mỗi năm thêm 2%, tối đa 75%. Lao động nam đóng từ 15 đến dưới 20 năm thì bắt đầu từ 40%, mỗi năm thêm 1%. '
            f'Như vậy, {", ".join(said)}. Tỷ lệ này tính trên bình quân tiền lương đóng bảo hiểm xã hội, khi nghỉ hưu đúng tuổi.')
