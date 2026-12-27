"""Quy định cơ bản hay được hỏi nhất, dùng khi câu hỏi không có hoàn cảnh riêng để tính.

Bộ 93 câu 23/12: các câu này Gemini trả lời đúng, nhưng hết lượt gọi thì người hỏi chỉ nhận được câu xin lỗi.
"""
import re
from datetime import date

from retirement_age import _say, retirement_age

LAW = 'Luật Bảo hiểm xã hội số 41/2024/QH15'
JOBS_LAW = 'Luật Việc làm số 74/2025/QH15'
LABOUR_CODE = 'Bộ luật Lao động số 45/2019/QH14'
SAFETY_LAW = 'Luật An toàn, vệ sinh lao động số 84/2015/QH13'

_HOW_MANY = r'(?:mấy|bao nhiêu|bao lâu)'
_CHILD_AGE = re.compile(r'\bcon\b[^.?!\d]{0,15}(\d{1,2}) tuổi', re.I)


def _pension_years(text, today):
    man, woman = (_say(retirement_age(sex, today.year)) for sex in ('nam', 'nu'))
    return (f'Theo điểm a khoản 1 Điều 64 {LAW}, người đóng bảo hiểm xã hội bắt buộc từ đủ 15 năm và đủ tuổi nghỉ hưu thì được hưởng lương hưu. '
            f'Như vậy, đóng từ đủ 15 năm và đủ tuổi nghỉ hưu thì có lương hưu. Năm {today.year}, tuổi này là {man} với nam và {woman} với nữ.')


def _birth_leave(text, today):
    return (f'Theo khoản 1 Điều 139 {LABOUR_CODE}, lao động nữ được nghỉ thai sản trước và sau khi sinh con là 6 tháng. '
            'Như vậy, sinh con đầu lòng được nghỉ 6 tháng. Trong đó nghỉ trước khi sinh không quá 2 tháng.')


def _jobless_rate(text, today):
    return (f'Theo khoản 1 Điều 39 {JOBS_LAW}, trợ cấp thất nghiệp hằng tháng bằng 60% bình quân tiền lương đóng bảo hiểm thất nghiệp của 6 tháng gần nhất. '
            'Như vậy, mỗi tháng được 60% bình quân tiền lương đóng của 6 tháng gần nhất trước khi nghỉ. Mức tối đa là 5 lần lương tối thiểu tháng theo vùng.')


def _jobless_months(text, today):
    return (f'Theo điểm b khoản 1 Điều 38 {JOBS_LAW}, phải đóng bảo hiểm thất nghiệp từ đủ 12 tháng trong 24 tháng trước khi nghỉ việc. '
            'Như vậy, cần đóng từ đủ 12 tháng trong 24 tháng trước khi nghỉ việc. Hợp đồng từ đủ 01 tháng đến dưới 12 tháng thì xét trong 36 tháng.')


def _antenatal(text, today):
    return (f'Theo khoản 1 Điều 51 {LAW}, lao động nữ mang thai được nghỉ đi khám thai tối đa 5 lần. '
            'Như vậy, bạn được nghỉ khám thai tối đa 5 lần, mỗi lần không quá 2 ngày. Số ngày này tính theo ngày làm việc.')


def _sick_child(text, today):
    age = _CHILD_AGE.search(text)
    if age and int(age[1]) >= 7:
        return None
    rule = f'Theo khoản 1 Điều 44 {LAW}, nghỉ chăm con ốm một năm tối đa 20 ngày cho con dưới 3 tuổi, 15 ngày cho con từ đủ 3 đến dưới 7 tuổi. '
    if age:
        days = 20 if int(age[1]) < 3 else 15
        return f'{rule}Như vậy, con {age[1]} tuổi ốm thì được nghỉ tối đa {days} ngày một năm. Mức này tính riêng cho mỗi con, theo ngày làm việc.'
    return f'{rule}Như vậy, con dưới 3 tuổi được nghỉ tối đa 20 ngày một năm, con từ đủ 3 đến dưới 7 tuổi được 15 ngày. Mức này tính riêng cho mỗi con.'


def _probation(text, today):
    return (f'Theo khoản 2 Điều 31 {JOBS_LAW}, người làm theo hợp đồng thử việc không thuộc đối tượng tham gia bảo hiểm thất nghiệp. '
            'Theo khoản 5 Điều 3 Nghị định số 158/2025/NĐ-CP, người này cũng không thuộc đối tượng tham gia bảo hiểm xã hội bắt buộc. '
            'Như vậy, đang làm theo hợp đồng thử việc thì không phải đóng bảo hiểm xã hội bắt buộc và bảo hiểm thất nghiệp. '
            'Hết thử việc, ký hợp đồng lao động từ đủ 01 tháng thì bắt đầu đóng.')


def _jobless_office(text, today):
    return ('Theo điểm a khoản 2 Điều 14 Nghị định số 374/2025/NĐ-CP, người lao động nộp hồ sơ hưởng trợ cấp thất nghiệp trong 3 tháng từ ngày chấm dứt hợp đồng. '
            'Như vậy, bạn nộp hồ sơ tại tổ chức dịch vụ việc làm công ở địa phương hoặc qua Cổng Dịch vụ công Quốc gia. '
            'Hạn nộp là 3 tháng kể từ ngày nghỉ việc, nộp trễ thì không được hưởng lần này.')


def _commute(text, today):
    return (f'Theo khoản 1 và khoản 2 Điều 45 {SAFETY_LAW}, tai nạn trên đường đi làm hoặc từ nơi làm việc về nhà được hưởng chế độ tai nạn lao động. '
            'Như vậy, bị tai nạn khi đi làm về thì được hưởng, nếu đúng tuyến đường, thời gian hợp lý và suy giảm khả năng lao động từ 5%. '
            'Bạn báo công ty để lập hồ sơ, giữ giấy ra viện và giấy tờ của công an về vụ tai nạn.')


def _hospital_papers(text, today):
    return (f'Theo khoản 1 Điều 47 {LAW}, hồ sơ hưởng trợ cấp ốm đau khi nằm viện là một trong các giấy tờ chứng minh điều trị nội trú. '
            'Như vậy, nằm viện thì cần giấy ra viện, hoặc bản tóm tắt hồ sơ bệnh án, hoặc giấy tờ khác chứng minh đã điều trị nội trú. '
            'Bạn nộp bản chính hoặc bản sao cho công ty để làm hồ sơ.')


# (câu hỏi phải có, câu hỏi không được có, dữ kiện)
_RULES = (
    (re.compile(rf'đóng[^.?!]*{_HOW_MANY}[^.?!]*lương hưu|lương hưu[^.?!]*đóng[^.?!]*{_HOW_MANY} năm|lương hưu[^.?!]*{_HOW_MANY} năm đóng', re.I),
     re.compile(r'\d|tự nguyện|sớm|suy giảm|độc hại|nặng nhọc|phần trăm|%|tiền|triệu|bình quân|còn thiếu|mẹ|bố|vợ|chồng', re.I), _pension_years),
    (re.compile(rf'(?:sinh|đẻ)\b[^.?!]*(?:con đầu|đầu lòng|con so)[^.?!]*nghỉ[^.?!]*{_HOW_MANY}', re.I),
     re.compile(r'\d|chồng|đôi|\bba\b|tiền|thất nghiệp|đi làm', re.I), _birth_leave),
    (re.compile(rf'thất nghiệp[^.?!]*{_HOW_MANY}[^.?!]*(?:phần|%)', re.I), re.compile(r'\d|\bđóng\b|công ty', re.I), _jobless_rate),
    (re.compile(rf'đóng {_HOW_MANY} tháng[^.?!]*thất nghiệp|đóng[^.?!]{{0,20}}thất nghiệp[^.?!]{{0,12}}{_HOW_MANY} tháng[^.?!]*(?:mới|để|được hưởng)', re.I),
     re.compile(r'\d', re.I), _jobless_months),
    (re.compile(rf'(?:bầu|thai)\b[^.?!]*\bkhám\b[^.?!]*nghỉ[^.?!]*{_HOW_MANY}|nghỉ[^.?!]*khám thai[^.?!]*{_HOW_MANY}|khám thai[^.?!]*nghỉ[^.?!]*{_HOW_MANY}', re.I),
     re.compile(r'\d|tiền|lương', re.I), _antenatal),
    (re.compile(rf'\bcon\b[^.?!]*(?:ốm|bệnh|sốt)[^.?!]*nghỉ[^.?!]*{_HOW_MANY} ngày|nghỉ[^.?!]*{_HOW_MANY} ngày[^.?!]*con\b[^.?!]*(?:ốm|bệnh|sốt)', re.I),
     re.compile(r'tiền|triệu|sơ sinh|tháng tuổi', re.I), _sick_child),
    (re.compile(r'thử việc[^.?!]*\bđóng\b[^.?!]*(?:bảo hiểm|bhxh)|\bđóng\b[^.?!]*(?:bảo hiểm|bhxh)[^.?!]*thử việc', re.I),
     re.compile(r'sau thử việc|hết thử việc|y tế|bhyt|tai nạn', re.I), _probation),
    (re.compile(r'thất nghiệp[^.?!]*(?:ở đâu|chỗ nào|nơi nào|cơ quan nào)', re.I), re.compile(r'chuyển|tỉnh khác|nơi khác', re.I), _jobless_office),
    (re.compile(r'(?:đi làm (?:về|mà|thì)|đường (?:đi làm|về|đi)|tan (?:làm|ca))[^.?!]*(?:xe (?:đụng|tông|đâm|quẹt)|tai nạn|\bngã\b|\bté\b)', re.I),
     re.compile(r'\d|say|rượu|bia|vượt đèn|chết|qua đời|\bmất\b|tạt|đón con|đi chợ|lỗi của (?:tôi|mình)|tự (?:ngã|té)', re.I), _commute),
    (re.compile(r'nằm viện[^.?!]*(?:giấy|hồ sơ)[^.?!]*\bốm\b|(?:giấy|hồ sơ)[^.?!]*\bốm\b[^.?!]*nằm viện', re.I),
     re.compile(r'\d|\bsinh\b|\bđẻ\b|tai nạn|\bthẻ\b', re.I), _hospital_papers),
)


def basic_rule_fact(text: str, today: date) -> str | None:
    return next((rule(text, today) for asked, other, rule in _RULES if asked.search(text) and not other.search(text)), None)
