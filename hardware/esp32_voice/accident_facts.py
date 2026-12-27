"""Tai nạn lao động, bệnh nghề nghiệp: quỹ bảo hiểm trả gì, công ty trả gì.

Căn cứ: Điều 38, 39, 40, 45, 48, 49, 53, 54, 70 Luật An toàn, vệ sinh lao động số 84/2015/QH13; Điều 3, Điều 4 Thông tư 28/2021/TT-BLĐTBXH.
"""
import re

from money import REFERENCE_LEVEL, salary_vnd, vnd
from paid_time import paid_months
from spoken_quantities import normalize

LAW = 'Luật An toàn, vệ sinh lao động số 84/2015/QH13'
_DISEASE = re.compile(r'(?:bệnh|điếc|bụi phổi)[^.,?!;]{0,20}nghề nghiệp', re.I)
_NAMED = re.compile(r'tai nạn lao động|' + _DISEASE.pattern, re.I)
_CRASH = re.compile(r'tai nạn|ngã xe|té xe|đâm xe|tông xe|va xe|\bngã\b', re.I)
_COMMUTE = re.compile(r'đường (?:đi|về)|đi làm(?: về)?|tan (?:làm|ca)', re.I)
_ON_THE_WAY = re.compile(r'đường (?:đi |tới |đến |từ )*(?:làm|về|chỗ làm|nơi làm|công ty|xưởng|nhà)|(?:đi làm|tan (?:làm|ca|sở)) về|đang đi làm', re.I)
_WORKPLACE = re.compile(r'\b(?:xưởng|công trường|nhà máy|công ty|chỗ làm|nơi làm việc|giờ làm|ca làm|đang làm|làm việc|thử việc|quỹ bảo hiểm(?! y tế))\b', re.I)
_PERCENT = re.compile(r'(?:suy giảm|mất sức|thương tật|giám định|mất|tai nạn(?: lao động)?(?: mất| bị)?(?= \d))[^.?!;\d]{0,40}(\d{1,3})\s*%', re.I)
_PENSION = re.compile(r'lương hưu|nghỉ hưu|về hưu', re.I)
_ASKS = re.compile(r'bao nhiêu|mấy|trợ cấp|bồi thường|chế độ|được (?:hưởng |nhận )?(?:những )?gì', re.I)
_DRUNK = re.compile(r'\bsay\b|rượu|\bbia\b|\bnhậu\b', re.I)
_DEATH = re.compile(r'\b(?:chết|tử vong|qua đời)\b|\bmất\b(?!\s*(?:sức|khả năng|ngón|bàn|tay|chân|mắt|\d|việc|sổ|quyền|tiền|bao))', re.I)
_WHO_PAYS = re.compile(r'viện phí|chi phí (?:điều trị|chữa|y tế|khám)|tiền (?:viện|thuốc|chữa|điều trị)|\bai\b[^.?!]{0,20}(?:trả|chịu|lo\b|bồi thường)', re.I)
_UNINSURED = re.compile(r'(?:không|chưa|trốn) (?:hề |có )?(?:đóng|tham gia|mua|làm)[^.?!,;]{0,25}bảo hiểm|không có bảo hiểm|trốn đóng', re.I)
_PROBATION = re.compile(r'thử việc|học nghề|tập nghề', re.I)
_RECOVERY = re.compile(r'dưỡng sức|phục hồi sức khỏe', re.I)


def _num(value: float) -> str:
    return f'{round(value, 2):g}'.replace('.', ',')


def _at_work(text: str) -> bool:
    return bool(_NAMED.search(text) or (_CRASH.search(text) and (_WORKPLACE.search(text) or _ON_THE_WAY.search(text))))


def _level(text: str) -> int | None:
    found = _PERCENT.search(text)
    return int(found[1]) if found and 1 <= int(found[1]) <= 100 else None


def _company_months(level: int) -> tuple[float, float]:
    """(bồi thường, trợ cấp) tính bằng tháng tiền lương: Điều 3, Điều 4 Thông tư 28/2021."""
    if level > 80:
        return 30, 12
    full = 1.5 + max(level - 10, 0) * 0.4
    return full, full * 0.4


def _from_company(text: str, level: int) -> str:
    full, part = _company_months(level)
    if _ON_THE_WAY.search(text):
        return (f'Theo khoản 2 Điều 39 {LAW}, tai nạn trên đường đi làm hoặc về nhà do người khác gây ra thì công ty cũng trợ cấp. '
                f'Mức này áp dụng cả khi không xác định được người gây ra. Khi đó, công ty trợ cấp ít nhất {_num(part)} tháng tiền lương.')
    if _DISEASE.search(text) and not re.search('tai nạn', text, re.I):
        # Bệnh nghề nghiệp luôn là bồi thường, không xét lỗi (khoản 4 Điều 38; R26 23/12).
        return (f'Theo khoản 4 Điều 38 {LAW}, công ty còn phải bồi thường riêng cho người bị bệnh nghề nghiệp. '
                f'Công ty bồi thường ít nhất {_num(full)} tháng tiền lương.')
    return (f'Theo khoản 4 và khoản 5 Điều 38 {LAW}, công ty còn trả riêng một khoản tính theo tháng lương. '
            f'Công ty bồi thường ít nhất {_num(full)} tháng tiền lương nếu tai nạn không hoàn toàn do lỗi của người bị nạn, '
            f'hoặc trợ cấp ít nhất {_num(part)} tháng nếu do lỗi của chính người đó.')


def work_accident_fact(text: str) -> str | None:
    """Trợ cấp theo mức suy giảm: một lần 5-30% (Điều 48), hằng tháng từ 31% (Điều 49), và phần công ty trả thêm."""
    text = normalize(text)
    level = _level(text)
    if level is None or not (_at_work(text) and _ASKS.search(text)) or _PENSION.search(text) or _RECOVERY.search(text):
        return None
    if level < 5:
        return (f'Theo khoản 1 Điều 48 {LAW}, suy giảm khả năng lao động từ 5% đến 30% thì được trợ cấp một lần. '
                f'Như vậy, suy giảm {level}% là chưa đủ mức để hưởng trợ cấp.')
    base = f'với mức lương cơ sở {vnd(REFERENCE_LEVEL)} từ ngày 01/7/2026'
    months, salary = paid_months(text), salary_vnd(text)
    years = months // 12 if months else 0
    by_years = 0.5 + 0.3 * max(years - 1, 0)
    more = 'Ngoài ra còn một khoản tính theo số năm đóng vào quỹ bảo hiểm tai nạn lao động, bệnh nghề nghiệp.'
    if level <= 30:
        times = 5 + (level - 5) * 0.5
        rule = (f'Theo khoản 2 Điều 48 {LAW}, suy giảm 5% khả năng lao động được trợ cấp một lần bằng 5 lần mức lương cơ sở. '
                f'Sau đó cứ thêm 1% được thêm 0,5 lần. Như vậy, suy giảm {level}% thì trợ cấp một lần bằng {_num(times)} lần mức lương cơ sở.')
        fund, extra, each = times * REFERENCE_LEVEL, by_years * (salary or 0), ''
    else:
        percent = 30 + (level - 31) * 2
        rule = (f'Theo khoản 2 Điều 49 {LAW}, suy giảm 31% khả năng lao động được trợ cấp hằng tháng bằng 30% mức lương cơ sở. '
                f'Sau đó cứ thêm 1% được thêm 2%. Như vậy, suy giảm {level}% thì trợ cấp hằng tháng bằng {percent}% mức lương cơ sở.')
        fund, extra, each = percent / 100 * REFERENCE_LEVEL, by_years / 100 * (salary or 0), ' mỗi tháng'
    if months and salary:
        more = (f'Khoản tính theo {years or 1} năm đóng và tiền lương {vnd(salary)} là {vnd(extra)}{each}. '
                f'Tổng cộng là {vnd(fund + extra)}{each}.')
    return f'{rule} Cụ thể, {base}, số tiền là {vnd(fund)}{each}. {more} {_from_company(text, level)}'


def accident_payer_fact(text: str) -> str | None:
    """Ai trả viện phí, tiền lương lúc nghỉ; công ty không đóng bảo hiểm; người thử việc (khoản 2, 3 Điều 38, khoản 4 Điều 39, khoản 2 Điều 70)."""
    if not (_at_work(text) and (_WHO_PAYS.search(text) or _UNINSURED.search(text))) or _DEATH.search(text):
        return None
    if _UNINSURED.search(text):
        return (f'Theo khoản 4 Điều 39 {LAW}, công ty không đóng bảo hiểm cho người thuộc diện bắt buộc thì phải trả thay cả phần của quỹ bảo hiểm. '
                'Phần này cộng thêm vào trách nhiệm của công ty tại Điều 38. Như vậy, công ty phải trả toàn bộ. '
                'Các khoản gồm viện phí, tiền lương những ngày nghỉ điều trị, tiền bồi thường hoặc trợ cấp, '
                'và khoản tiền bằng mức quỹ bảo hiểm tai nạn lao động đáng lẽ chi trả.')
    trial = _PROBATION.search(text)
    lead = (f'Theo khoản 2 Điều 70 {LAW}, công ty chịu trách nhiệm về an toàn lao động với người {trial[0].lower()} như với người lao động. '
            if trial else '')
    who = f'người {trial[0].lower()} bị tai nạn thì công ty chịu trách nhiệm như với người lao động chính thức. Tức là ' if trial else ''
    law = 'Luật này' if trial else LAW
    return (f'{lead}Theo khoản 2 Điều 38 {law}, công ty thanh toán chi phí y tế cho người bị tai nạn lao động. Theo khoản 3 Điều này, '
            f'công ty trả đủ tiền lương khi phải nghỉ để điều trị. Như vậy, {who}công ty trả viện phí từ lúc sơ cứu đến khi điều trị ổn định, '
            'và trả đủ lương những ngày nghỉ điều trị. Có thẻ bảo hiểm y tế thì công ty trả phần đồng chi trả và khoản ngoài danh mục. '
            'Không có thẻ thì công ty trả toàn bộ.')


def accident_death_fact(text: str) -> str | None:
    """Chết do tai nạn lao động, bệnh nghề nghiệp: 36 lần mức lương cơ sở (Điều 53) và phần công ty trả thân nhân."""
    if not (_at_work(text) and _DEATH.search(text)):
        return None
    company = ('Công ty trợ cấp ít nhất 12 tháng tiền lương nếu do người khác gây ra hoặc không xác định được người gây ra.' if _ON_THE_WAY.search(text) else
               'Công ty bồi thường ít nhất 30 tháng tiền lương nếu tai nạn không hoàn toàn do lỗi của người mất, hoặc trợ cấp ít nhất 12 tháng nếu do lỗi của chính người đó.')
    basis = 'khoản 2 Điều 39' if _ON_THE_WAY.search(text) else 'khoản 4 và khoản 5 Điều 38'
    return (f'Theo Điều 53 {LAW}, người đang làm việc chết do tai nạn lao động thì thân nhân được trợ cấp một lần bằng 36 lần mức lương cơ sở. '
            f'Như vậy, thân nhân nhận trợ cấp một lần {vnd(36 * REFERENCE_LEVEL)} từ quỹ bảo hiểm tai nạn lao động. '
            f'Theo {basis} Luật này, công ty còn trả thân nhân một khoản riêng. {company} '
            'Ngoài ra còn tiền mai táng và trợ cấp tuất theo Luật Bảo hiểm xã hội.')


def accident_recovery_fact(text: str) -> str | None:
    """Dưỡng sức sau khi điều trị tai nạn lao động: 5, 7 hoặc 10 ngày, mỗi ngày 30% mức lương cơ sở (Điều 54)."""
    text = normalize(text)
    if not (_at_work(text) and _RECOVERY.search(text)):
        return None
    rule = (f'Theo khoản 1 Điều 54 {LAW}, trong 30 ngày đầu trở lại làm việc mà sức khỏe chưa phục hồi thì được nghỉ dưỡng sức. '
            f'Theo khoản 3 Điều này, mỗi ngày được 30% mức lương cơ sở. ')
    pay = f'Mỗi ngày được {vnd(0.3 * REFERENCE_LEVEL)}.'
    level = _level(text)
    if level is None or level < 15:
        return (f'{rule}Như vậy, số ngày tối đa tùy mức suy giảm khả năng lao động. Từ 15% đến 30% là 05 ngày, từ 31% đến 50% là 07 ngày, '
                f'từ 51% trở lên là 10 ngày. {pay}')
    days = '05' if level <= 30 else '07' if level <= 50 else '10'
    return f'{rule}Như vậy, suy giảm {level}% thì được nghỉ dưỡng sức tối đa {days} ngày. {pay}'


def drunk_accident_fact(text: str) -> str | None:
    """Say rượu mà bị tai nạn khi đi làm: luật chỉ loại trừ ba nguyên nhân, không nêu rượu bia (y1 Y12)."""
    if not (_CRASH.search(text) and _DRUNK.search(text) and (_COMMUTE.search(text) or _at_work(text))):
        return None
    way = 'trên tuyến đường đi làm hoặc về nhà, trong thời gian và tuyến đường hợp lý, ' if _COMMUTE.search(text) else ''
    return (f'Theo khoản 1 Điều 40 {LAW}, ba nguyên nhân sau thì không được hưởng. Đó là mâu thuẫn cá nhân, cố ý tự hủy hoại sức khỏe, dùng ma túy hoặc chất gây nghiện trái phép. '
            'Theo khoản 6 Điều 8 Thông tư số 28/2021/TT-BLĐTBXH, chất gây nghiện là loại thuộc danh mục do Chính phủ ban hành. '
            'Như vậy, luật không nêu rượu, bia trong các nguyên nhân bị loại trừ. '
            f'Tai nạn {way}vẫn được xét hưởng nếu suy giảm khả năng lao động từ 5% trở lên. '
            'Cơ quan bảo hiểm xã hội quyết định theo hồ sơ tai nạn.')
