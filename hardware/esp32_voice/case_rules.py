"""Tính và kết luận cho một người cụ thể từ các số liệu đã đọc được trong cuộc trò chuyện (``understanding``).

Mỗi chủ đề xét theo cùng một thứ tự: chuyện xảy ra khi nào, có đủ điều kiện không, rồi mới tới số tiền. Kết quả viết sẵn thành
ba, bốn câu: được gì, vì sao, phải làm gì. Trả ``None`` khi câu hỏi nằm ngoài các chủ đề này để đường tra luật lo.
"""
import re
from calendar import monthrange
from dataclasses import dataclass, replace
from datetime import date, timedelta

from number_check import figures, strange_numbers
from money import OLD_REFERENCE_LEVEL, REFERENCE_LEVEL, vnd
from retirement_age import _reach, retirement_age
from unemployment_fact import benefit_months

BHXH = 'Luật Bảo hiểm xã hội số 41/2024/QH15'
LABOUR = 'Bộ luật Lao động số 45/2019/QH14'
JOBS = 'Luật Việc làm số 74/2025/QH15'
SAFETY = 'Luật An toàn, vệ sinh lao động số 84/2015/QH13'
POPULATION = 'Luật Dân số số 113/2025/QH15'
HEALTH = 'Luật Bảo hiểm y tế, Văn bản hợp nhất số 40/VBHN-VPQH'
HEALTH_DECREE = 'Nghị định số 188/2025/NĐ-CP'
VOLUNTARY_RULES = 'Nghị định số 159/2025/NĐ-CP'
BIRTH_RULES = 'Thông tư số 12/2025/TT-BNV'

# Mốc hiệu lực (năm, tháng) của luật đang có trong kho cho từng loại sự việc. 
# Lương hưu và rút một lần xét theo lúc hưởng, nên chỉ dùng mốc này khi hỏi khoản đã giải quyết hồi đó (``theo_luc_do``).
_IN_FORCE = {'huu_tri': (2025, 7), 'mot_lan': (2025, 7), 'thai_san': (2025, 7), 'om_dau': (2025, 7), 'tu_tuat': (2025, 7), 'y_te': (2025, 7), 'that_nghiep': (2026, 1),
             'tai_nan_lao_dong': (2016, 7)}
_EVENT = {'thai_san': 'sinh_con', 'that_nghiep': 'nghi_viec'}
_PAPERS = {'huu_tri': 'sổ bảo hiểm và quyết định nghỉ hưu', 'mot_lan': 'sổ bảo hiểm', 'thai_san': 'sổ bảo hiểm và giấy khai sinh của con', 'om_dau': 'sổ bảo hiểm và giấy ra viện',
           'tu_tuat': 'sổ bảo hiểm và giấy chứng tử', 'y_te': 'thẻ bảo hiểm y tế và hóa đơn viện phí',
           'that_nghiep': 'sổ bảo hiểm và quyết định thôi việc', 'tai_nan_lao_dong': 'sổ bảo hiểm và hồ sơ tai nạn'}
# Trần trợ cấp thất nghiệp: 5 lần lương tối thiểu vùng I và vùng IV (Nghị định 293/2025/NĐ-CP).
_CAP_HIGH, _CAP_LOW = 5 * 5_310_000, 5 * 3_700_000
# Khoản 1 Điều 72: làm nhà nước, bắt đầu đóng chậm nhất năm nào thì lấy bình quân mấy năm cuối; sau 2024 lấy toàn bộ.
_LAST_YEARS = ((1994, 5), (2000, 6), (2006, 8), (2015, 10), (2019, 15), (2024, 20))


@dataclass(frozen=True)
class CaseAnswer:
    text: str
    # Tính từ số liệu người hỏi đã kể. False: chỉ là quy định chung của bài đó, dùng làm tài liệu.
    own: bool = True
    # Nói nguyên văn: chuyện trước ngày luật có hiệu lực, số liệu mâu thuẫn. Không để Gemini kết luận thêm.
    fixed: bool = False


def _num(value):
    return f'{round(value, 2):g}'.replace('.', ',')


def _first(text):
    return text[:1].upper() + text[1:]


def _span(months):
    years, rest = divmod(months, 12)
    return ' '.join(([f'{years} năm'] if years else []) + ([f'{rest} tháng'] if rest or not years else []))


def _so_far(months):
    """"mới đóng 0 tháng" nghe như trách người vừa đi làm."""
    return f'mới đóng {_span(months)}' if months else 'mới bắt đầu đóng'


def _age(need):
    return f'{need[0]} tuổi' + (f' {need[1]} tháng' if need[1] else '')


def _bare(need):
    return f'khi đủ {need}' if 'tháng' in need else f'ở tuổi {need.replace(" tuổi", "")}'


def _point(value):
    """'2027-03' thành số tháng đếm liên tục; chỉ có năm thì ``None``."""
    return int(value[:4]) * 12 + int(value[5:7]) - 1 if value and len(value) >= 7 else None


def _month(point):
    return f'{point % 12 + 1:02d}/{point // 12}'


def _spell_months(spells, first, last):
    """Các tháng có đóng nằm trong khoảng từ ``first`` tới ``last``; đợt thiếu một đầu thì tính suốt tới đầu khoảng."""
    paid = set()
    for spell in spells:
        start, end = _point(spell.get('tu')), _point(spell.get('den'))
        paid |= set(range(max(first if start is None else start, first), min(last if end is None else end, last) + 1))
    return paid


def _years_counted(months):
    """Khoản 6 Điều 5: lẻ 1 đến 6 tháng là nửa năm, 7 đến 11 tháng là một năm."""
    years, rest = divmod(months, 12)
    return years + (0 if not rest else 0.5 if rest <= 6 else 1)


def _reference(month):
    """Mức tham chiếu tại tháng xảy ra sự việc; chưa rõ tháng thì lấy mức hiện nay."""
    return OLD_REFERENCE_LEVEL if month and len(month) >= 7 and month < '2026-07' else REFERENCE_LEVEL


def _fund_level(month):
    """Mức quỹ tai nạn lao động dùng lúc bị nạn; None với chuyện trước 07/2024, khi mức còn khác."""
    if not month:
        return REFERENCE_LEVEL
    if month < ('2024-07' if len(month) >= 7 else '2025'):
        return None
    return OLD_REFERENCE_LEVEL if month < '2026' else _reference(month)


def _once_months(facts, months, today):
    """Số tháng lương của khoản nhận một lần theo số năm đóng, và số năm trước 2014 (khoản 3 Điều 70, khoản 1 Điều 89)."""
    start, end = facts.get('dong_tu'), _point(facts.get('dong_den') or facts.get('nghi_viec'))
    if facts.get('truoc_2014') is not None:
        first = 2014 * 12 - facts['truoc_2014']
    elif start:
        first = _point(start) if len(start) >= 7 else int(start[:4]) * 12
    else:
        # Chỉ biết tổng thời gian thì coi như đóng liền tới lúc nghỉ.
        last = today.year * 12 + today.month - 1 - facts.get('nghi_viec_thang', 0) if end is None else end
        first = last - months
    before = min(max(2014 * 12 - first, 0), months)
    if before == months:
        return _years_counted(before) * 1.5, before // 12
    # Tháng lẻ trước 2014 chuyển sang giai đoạn sau khi có đóng cả trước và sau 2014.
    odd = before % 12
    return before // 12 * 1.5 + _years_counted(months - before + odd) * 2, before // 12


def _paid(facts, today):
    """Số tháng đã đóng, tính tới nay nếu chỉ biết lúc bắt đầu."""
    if facts.get('truoc_2014') is not None and facts.get('tu_2014'):
        return facts['truoc_2014'] + facts['tu_2014']
    if facts.get('dong_thang'):
        return facts['dong_thang']
    if facts.get('ky_dong'):
        return sum(item['thang'] for item in facts['ky_dong'])
    if facts.get('cac_dot') and all(spell.get('tu') for spell in facts['cac_dot']):
        return len(_spell_months(facts['cac_dot'], 0, today.year * 12 + today.month - 1))
    start = facts.get('dong_tu')
    if not start:
        return None
    end = facts.get('dong_den') or facts.get('nghi_viec')
    first, last = _point(start), _point(end) if end else today.year * 12 + today.month - 1
    if first is not None and last is not None:
        return max(last - first + 1, 0)
    return max((int(end[:4]) if end else today.year) - int(start[:4]), 0) * 12


# ---------------------------------------------------------------- lương hưu

@dataclass(frozen=True)
class _Age:
    ready: bool | None  # None: tùy tháng sinh
    when: str
    year: int
    need: str


def _old_enough(sex, facts, today):
    early = {'nang_nhoc': 5, 'ham_lo': 10}.get(facts.get('nghe'), 0)
    if facts.get('nghe_thang', 180) < 180:
        early = 0
    if facts.get('sinh'):
        born = int(facts['sinh'][:4])
        months = [int(facts['sinh'][5:7])] if len(facts['sinh']) >= 7 else range(1, 13)
    elif facts.get('tuoi'):
        born, months = today.year - facts['tuoi'], range(1, 13)
    elif facts.get('du_tuoi'):
        return _Age(True, f'năm {today.year}', today.year, _age(retirement_age('nam' if sex == 'nam' else 'nu', today.year)))
    else:
        return None
    reached = [_reach('nam' if sex == 'nam' else 'nu', month, born, early) for month in months]
    if not all(reached):
        return None
    waiting = [item for item in reached if item[:2] > (today.year, today.month)]
    needs = sorted({item[2] for item in waiting} or {(lambda n: (n[0] - early, n[1]))(retirement_age('nam' if sex == 'nam' else 'nu', today.year))})
    years = sorted({item[0] for item in waiting or reached})
    ready = True if not waiting else False if len(waiting) == len(reached) else None
    when = f'tháng {reached[0][1]} năm {years[0]}' if len(reached) == 1 else f'khoảng năm {years[0]}' if len(years) == 1 else f'năm {years[0]} hoặc {years[-1]}, tùy tháng sinh'
    return _Age(ready, when, years[-1], ' hoặc '.join(_age(need) for need in needs))


def _rate(sex, months):
    years = _years_counted(months)
    if sex == 'nữ':
        return min(45 + (years - 15) * 2, 75)
    return min(45 + (years - 20) * 2, 75) if years >= 20 else 40 + (years - 15)


def _why_rate(sex, months):
    years, base, step = _years_counted(months), 15 if sex == 'nữ' else 20, 2
    if sex == 'nam' and years < 20:
        return f'15 năm đầu được 40%' + (f', {_num(years - 15)} năm sau thêm {_num(years - 15)}%' if years > 15 else '')
    if _rate(sex, months) >= 75:
        return f'{sex} đóng từ đủ {30 if sex == "nữ" else 35} năm được mức tối đa 75%'
    return f'{base} năm đầu được 45%' + (f', {_num(years - base)} năm sau thêm {_num((years - base) * step)}%' if years > base else '')


def _last_years(facts, today):
    """Số năm cuối được lấy bình quân, 0 là toàn bộ thời gian; None khi chưa biết làm ở đâu hoặc đóng từ bao giờ."""
    if facts.get('khu_vuc') == 'tu_nhan':
        return 0
    start = int(facts['dong_tu'][:4]) if facts.get('dong_tu') else None
    if start is None and facts.get('dong_thang') and not facts.keys() & {'dong_den', 'nghi_viec', 'nghi_viec_thang'}:
        start = today.year - facts['dong_thang'] // 12
    if facts.get('khu_vuc') != 'nha_nuoc' or start is None:
        return None
    return next((years for latest, years in _LAST_YEARS if start <= latest), 0)


def _average(facts, today):
    """(lương bình quân, căn cứ) theo Điều 72."""
    told = {item['nam_cuoi']: item['luong'] for item in facts.get('binh_quan') or ()}
    if told and facts.get('luong'):
        # Kể riêng mức của mấy năm cuối thì mức còn lại là của cả quá trình.
        told.setdefault(0, facts['luong'])
    if told:
        years = _last_years(facts, today)
        if years is None and len(told) == 1:
            return next(iter(told.values())), ''
        return told.get(years), ('' if years is None else f'của {years} năm cuối theo khoản 1' if years else
                                 f"của toàn bộ thời gian đóng theo {'khoản 1' if facts['khu_vuc'] == 'nha_nuoc' else 'khoản 2'}")
    periods = facts.get('ky_dong') or ()
    if not periods:
        return facts.get('luong'), ''
    clause = 'khoản 3' if len({item.get('khu_vuc', 'tu_nhan') for item in periods}) > 1 else (
        'khoản 1' if periods[0].get('khu_vuc') == 'nha_nuoc' else 'khoản 2')
    clause = f'của {_span(sum(item["thang"] for item in periods))} theo {clause}'
    if not all(item.get('luong') for item in periods):
        return facts.get('luong'), clause
    return sum(item['luong'] * item['thang'] for item in periods) / sum(item['thang'] for item in periods), clause


_MISMATCH = 'Số liệu này chưa khớp'


def _odd_start(facts, today, who):
    """Bắt đầu đóng khi chưa đủ 15 tuổi thì một trong hai số đã nói nhầm."""
    born = int(facts['sinh'][:4]) if facts.get('sinh') else today.year - facts['tuoi'] if facts.get('tuoi') else None
    if born is None:
        return None
    if facts.get('dong_tu'):
        start = int(facts['dong_tu'][:4])
        if start - born < 15:
            return (f'{_MISMATCH}, vì sinh năm {born} mà đóng từ năm {start} thì lúc đó {who} mới {max(start - born, 0)} tuổi. '
                    f'Người lao động thường phải từ đủ 15 tuổi. {_first(who)} sinh năm nào và bắt đầu đóng từ năm nào?')
    months = _paid(facts, today)
    if months and today.year - born - months / 12 < 14:
        return (f'{_MISMATCH}, vì {who} {today.year - born} tuổi mà đã đóng {_span(months)} thì phải đi làm từ trước 15 tuổi. '
                f'{_first(who)} sinh năm nào và đã đóng được bao nhiêu năm?')
    return None


_VOLUNTARY_LAW = (('điểm a khoản 1 Điều 70', 'điểm a khoản 1 Điều 102'), ('điểm a khoản 1 Điều 64', 'Điều 98'), ('khoản 1 Điều 64', 'Điều 98'), ('Điều 64', 'Điều 98'),
                  ('khoản 1 Điều 66', 'khoản 1 Điều 99'), ('khoản 2 Điều 72', 'khoản 1 Điều 104'), ('khoản 1 Điều 68', 'khoản 1 Điều 100'), ('khoản 2 Điều 68', 'khoản 2 Điều 100'), ('công ty hoặc cơ quan', 'cơ quan'))


def _pension(case, today):
    months = _paid(case.facts, today)
    if case.facts.get('dong_cho_du') and case.facts.get('gioi') and months and months < 180:
        return _pay_the_rest(case, today, months)
    if case.facts.get('loai_dong') != 'tu_nguyen':
        return _pension_by_law(case, today)
    if case.facts.get('som_thang'):
        return (f'Không, vì {case.person} đóng tự nguyện. Theo Điều 98 {BHXH}, người đóng tự nguyện phải đủ tuổi nghỉ hưu và đóng đủ 15 năm mới có lương hưu, '
                'không có diện nghỉ hưu sớm như người đóng bắt buộc.')
    # Cùng tuổi, cùng tỷ lệ với người đóng bắt buộc nhưng nằm ở điều luật riêng, và không có công ty để nộp hồ sơ.
    text = _pension_by_law(replace(case, facts={name: value for name, value in case.facts.items() if name not in ('nghe', 'binh_quan')}), today)
    for compulsory, voluntary in _VOLUNTARY_LAW if text else ():
        text = re.sub(rf'{compulsory}(?!\d)', voluntary, text)
    return text


def _pay_the_rest(case, today, months):
    """Đủ tuổi mà thiếu không quá 5 năm: đóng một lần theo diện tự nguyện cho đủ 15 năm (điểm e khoản 2 Điều 36)."""
    facts, who, sex, short = case.facts, case.person, case.facts['gioi'], 180 - months
    age, missing = _old_enough(sex, facts, today), f'{short} tháng'
    rule = f'Theo khoản 1 Điều 7 {VOLUNTARY_RULES}, người đủ tuổi nghỉ hưu mà thiếu không quá 60 tháng thì được đóng một lần cho đủ 15 năm'
    if short > 60:
        return f'Chưa, {who} còn thiếu {missing} nên chưa được đóng một lần. {rule}. {_first(who)} đóng tiếp hằng tháng cho tới khi chỉ còn thiếu 60 tháng nhé.'
    if age and age.ready is False:
        return f'Chưa, vì {who} chưa đủ tuổi nghỉ hưu, {age.when} mới đủ. {rule}. Trong lúc chờ, {who} đóng tiếp hằng tháng cũng được tính.'
    sure = 'Có' if age and age.ready else 'Có, nếu đã đủ tuổi nghỉ hưu'
    pay, chosen, rate = _average(facts, today)[0], facts.get('luong_dong_them'), _rate(sex, 180)
    since = f'Lương hưu bắt đầu từ tháng liền sau tháng đóng đủ tiền, theo khoản 3 Điều 101 {BHXH}.'
    if pay and chosen:
        mean = (pay * months + chosen * short) / 180
        lead = f'{sure}, đóng đủ thì ' if case.asks[0] == 'dieu_kien' else 'Đóng đủ thì '
        mixed = ('khoản 1 Điều 104 ' + BHXH if facts.get('loai_dong') == 'tu_nguyen' else f'khoản 4 Điều 11 {VOLUNTARY_RULES}')
        return (f'{lead}{who} được {vnd(mean * rate / 100)} mỗi tháng, bằng {_num(rate)}% của mức bình quân {vnd(mean)}. Theo {mixed}, bình quân tính chung '
                f'{months} tháng mức {vnd(pay)} và {short} tháng mức {vnd(chosen)}. '
                f'Phần đóng một lần cho {missing} là {vnd(chosen * short * 0.22)}, chưa kể lãi. {since}')
    ask = f' {_first(who)} định chọn mức thu nhập bao nhiêu để đóng?' if 'tien' in case.asks else ''
    return f'{sure}, {who} còn thiếu {missing} và được đóng một lần cho đủ. {rule}. {since}{ask}'


def _pension_by_law(case, today):
    facts, who = case.facts, case.person
    if facts.get('som_thang'):
        return _pension_early(case, today)
    if facts.get('suy_giam'):
        return None
    if len(facts.get('binh_quan') or ()) > 1 and _last_years(facts, today) is None:
        return (f'Bình quân nào được dùng thì tùy {who} làm nhà nước hay làm công ty. Theo Điều 72 {BHXH}, làm công ty thì lấy bình quân toàn bộ thời gian đóng, '
                f'làm nhà nước thì lấy mấy năm cuối tùy năm bắt đầu đóng. {_first(who)} làm nhà nước hay công ty, và đóng từ năm nào?')
    if not facts.get('gioi') and not _paid(facts, today) and not (facts.get('sinh') or facts.get('tuoi')):
        return None
    odd = _odd_start(facts, today, who)
    if odd:
        return odd
    if _ONCE_ON_RETIRING.search(case.question) and facts.get('gioi') and _paid(facts, today):
        return _beyond_the_top(case, today)
    if facts.get('nghe') and not facts.keys() & {'sinh', 'tuoi'} and facts.get('nghe_thang', 0) >= 180 and re.search(r'sớm[^.?]*\b(?:mấy|bao nhiêu)', case.question):
        years, point, job = (10, 'c', 'khai thác than trong hầm lò') if facts['nghe'] == 'ham_lo' else (5, 'b', 'nghề nặng nhọc, độc hại')
        return (f'{_first(who)} được nghỉ hưu sớm tối đa {years} tuổi so với tuổi nghỉ hưu bình thường. Theo điểm {point} khoản 1 Điều 64 {BHXH}, '
                f'điều kiện là làm {job} và đóng bắt buộc đủ 15 năm. {_first(who)} là nam hay nữ, sinh năm nào?')
    if facts.get('so_voi_thang'):
        return _pension_compared(case, today)
    if case.other:
        return _pension_of_two(case, today)
    if not facts.get('gioi'):
        return _pension_of_either(case, today)
    return _pension_of_one(case, today)


_ONCE_ON_RETIRING = re.compile(r'trợ cấp một lần|tiền một lần|một lần (?:bao nhiêu|mấy)', re.I)


def _beyond_the_top(case, today):
    """Trợ cấp một lần cho những năm đóng cao hơn mức hưởng tối đa (Điều 68)."""
    facts, who = case.facts, case.person
    months, pay, top = _paid(facts, today), _average(facts, today)[0], 35 if facts['gioi'] == 'nam' else 30
    if months <= top * 12:
        return (f'Không, vì {who} đóng {_span(months)}, chưa quá {top} năm. Theo khoản 1 Điều 68 {BHXH}, {facts["gioi"]} đóng cao hơn {top} năm '
                'thì khi nghỉ hưu mới có thêm trợ cấp một lần.')
    if months % 12:
        return None
    years = months // 12 - top
    much = vnd(pay * years / 2) if pay else f'{_num(years / 2)} tháng lương bình quân'
    return (f'{_first(who)} được thêm {much} một lần khi nghỉ hưu, ngoài lương hưu. Theo khoản 2 Điều 68 {BHXH}, {facts["gioi"]} đóng quá {top} năm '
            f'thì mỗi năm dư được nửa tháng lương bình quân, mà {who} dư {years} năm. Năm nào đóng sau khi đã đủ điều kiện nghỉ hưu thì được 2 tháng.')


def _pension_compared(case, today):
    """Đóng chừng này năm thì hơn kém bao nhiêu so với đóng chừng kia."""
    facts, sex, other = case.facts, case.facts.get('gioi'), case.facts['so_voi_thang']
    months, pay = _paid(facts, today), _average(facts, today)[0]
    if not sex or not months or min(months, other) < 180:
        return None
    rate, beside = _rate(sex, months), _rate(sex, other)
    gap = abs(rate - beside)
    much = vnd(pay * gap / 100) if pay else f'{_num(gap)}% lương bình quân'
    word = f'{"hơn" if rate > beside else "kém"} {much} so với' if gap else 'bằng'
    amount = f'{vnd(pay * rate / 100)} mỗi tháng' if pay else f'{_num(rate)}% lương bình quân mỗi tháng'
    return (f'Đóng {_span(months)} thì {case.person} được {amount}, {word} khi đóng {_span(other)}. '
            f'Theo khoản 1 Điều 66 {BHXH}, đóng {_span(months)} được {_num(rate)}% lương bình quân, còn {_span(other)} được {_num(beside)}%.')


def _pension_early(case, today):
    """Nghỉ trước tuổi do suy giảm khả năng lao động (Điều 65, khoản 3 Điều 66)."""
    facts, who = case.facts, case.person
    weak = facts.get('suy_giam') or 'suy giảm' in (facts.get('dac_biet') or '')
    early, months, sex = facts['som_thang'], _paid(facts, today), facts.get('gioi')
    # Nghỉ sớm vì nghề nặng nhọc thì theo Điều 64, không bị trừ như ở đây.
    if facts.get('nghe') and not weak or early > 120 or months and not sex:
        return None
    cut = early // 12 * 2 + (early % 12 >= 6)
    if months and months < 240:
        return (f'Chưa, {who} mới đóng {_span(months)}. Theo khoản 1 Điều 65 {BHXH}, nghỉ hưu trước tuổi do suy giảm khả năng lao động '
                f'thì phải đóng bắt buộc đủ 20 năm.')
    if facts.get('suy_giam', 61) < 61:
        return (f'Chưa, vì suy giảm {facts["suy_giam"]}% là chưa đủ mức. Theo khoản 1 Điều 65 {BHXH}, phải suy giảm từ 61% khả năng lao động '
                'thì mới được nghỉ hưu trước tuổi.')
    if early > 60 and facts.get('suy_giam', 81) < 81:
        return (f'Chưa, vì suy giảm {facts["suy_giam"]}% thì chỉ được nghỉ sớm tối đa 5 tuổi. Theo khoản 1 Điều 65 {BHXH}, '
                'suy giảm từ 81% khả năng lao động trở lên mới được nghỉ sớm tối đa 10 tuổi.')
    odd = early % 12
    why = 'cứ mỗi năm nghỉ sớm giảm 2%' + (', lẻ từ 6 tháng giảm 1%' if odd >= 6 else ', lẻ dưới 6 tháng không giảm' if odd else '')
    # Đã nói đủ số năm và mức suy giảm thì không nhắc lại điều kiện.
    need = '' if months and facts.get('suy_giam') else (
        ' Muốn nghỉ sớm thì phải đóng đủ 20 năm và suy giảm từ 61% khả năng lao động, theo khoản 1 Điều 65 Luật này.')
    lost = f'giảm {cut}%' if cut else 'không bị giảm'
    if not months:
        return f'Nghỉ sớm {_span(early)} thì lương hưu {lost}. Theo khoản 3 Điều 66 {BHXH}, {why}.{need}'
    pay, rate = _average(facts, today)[0], _rate(sex, months) - cut
    amount = f'{vnd(pay * rate / 100)} mỗi tháng, bằng {_num(rate)}% lương bình quân' if pay else f'{_num(rate)}% lương bình quân mỗi tháng'
    return (f'{_first(who)} được {amount}, vì nghỉ sớm {_span(early)} nên {lost}. Theo khoản 1 và khoản 3 Điều 66 {BHXH}, '
            f'{_why_rate(sex, months)}, rồi {why}.{need}')


def _mixed_average(case, today):
    facts, who = case.facts, case.person
    if facts.get('khu_vuc') and not facts.get('ky_dong'):
        years = _last_years(facts, today)
        if years is None:
            return (f'Làm nhà nước thì lương hưu tính trên bình quân mấy năm cuối, tùy năm bắt đầu đóng. Theo khoản 1 Điều 72 {BHXH}, đóng trước năm 1995 '
                    f'thì lấy 5 năm cuối, đóng từ năm 2025 thì lấy toàn bộ. {_first(who)} bắt đầu đóng từ năm nào?')
        clause = 'khoản 1' if facts['khu_vuc'] == 'nha_nuoc' else 'khoản 2'
        whom = (f'người làm nhà nước bắt đầu đóng từ năm {facts["dong_tu"][:4]}' if clause == 'khoản 1' and facts.get('dong_tu') else
                'người làm nhà nước' if clause == 'khoản 1' else 'người làm công ty suốt thời gian đóng')
        return (f'Lương hưu của {who} tính trên lương bình quân của {f"{years} năm cuối trước khi nghỉ" if years else "toàn bộ thời gian đóng"}. '
                f'Theo {clause} Điều 72 {BHXH}, mức này áp dụng cho {whom}.')
    sectors = {item.get('khu_vuc') for item in facts.get('ky_dong') or ()}
    if sectors != {'nha_nuoc', 'tu_nhan'}:
        return None
    public = sum(item['thang'] for item in facts['ky_dong'] if item['khu_vuc'] == 'nha_nuoc')
    private = sum(item['thang'] for item in facts['ky_dong'] if item['khu_vuc'] == 'tu_nhan')
    return (f'Lương hưu của {who} tính trên bình quân chung của cả hai giai đoạn, tổng {_span(public + private)}. '
            f'Theo khoản 3 Điều 72 {BHXH}, {_span(public)} làm nhà nước lấy lương bình quân theo cách của khu vực nhà nước, '
            f'còn {_span(private)} làm tư nhân lấy lương của toàn bộ thời gian đó. '
            f'Lương đóng bảo hiểm của {who} ở mỗi giai đoạn khoảng bao nhiêu?')


def _pension_of_one(case, today):
    facts, who, sex = case.facts, case.person, case.facts['gioi']
    months, age = _paid(facts, today), _old_enough(sex, facts, today)
    pay, clause = _average(facts, today)
    average = f', lương bình quân {vnd(pay)} {clause} Điều 72' if clause and pay else ''
    law_age = f'Theo khoản 2 Điều 169 {LABOUR}'
    if facts.get('nghe'):
        job = 'khai thác than hầm lò' if facts['nghe'] == 'ham_lo' else 'nghề nặng nhọc, độc hại'
        law_age = f'Theo khoản 1 Điều 64 {BHXH}'
        need_job = (f'{who} mới làm {job} {_span(facts["nghe_thang"])}, chưa đủ 15 năm nên vẫn nghỉ hưu như người khác,'
                    if facts.get('nghe_thang', 180) < 180 else f'làm {job} đủ 15 năm thì được nghỉ hưu sớm,')
    else:
        need_job = f'khi đó {sex} nghỉ hưu'
    grows = not facts.get('dong_den') and not facts.get('nghi_viec') and not facts.get('nghi_viec_thang')

    def amount(at):
        rate = _rate(sex, at)
        return f'{vnd(pay * rate / 100)} mỗi tháng, bằng {_num(rate)}% lương bình quân' if pay else f'{_num(rate)}% lương bình quân'

    law_rate = f'Theo khoản 1 Điều 66 {BHXH}'
    if months is None:
        if not age:
            return None
        if age.ready:
            return (f'{_first(who)} đã đủ tuổi nghỉ hưu. Theo điểm a khoản 1 Điều 64 {BHXH}, muốn có lương hưu thì còn cần đóng đủ 15 năm. '
                    f'{_first(who)} đã đóng được bao nhiêu năm?')
        return (f'{_first(who)} đủ tuổi nghỉ hưu vào {age.when}. {law_age}, {need_job} {_bare(age.need)}. '
                f'Muốn có lương hưu thì còn cần đóng đủ 15 năm, vậy {who} đã đóng được bao nhiêu năm?')

    short = max(180 - months, 0)
    later = months + max(age.year - today.year, 0) * 12 if age else months
    from_start = facts.get('dong_tu') and not facts.get('dong_thang')
    if short and later >= 180 and pay and grows and (from_start or facts.get('dong_toi_huu')) and case.asks[0] in ('tien', 'ty_le'):
        return (f'Nếu đóng đều tới lúc nghỉ hưu, {age.when}, {who} được {amount(later)}. {law_rate}, lúc đó {who} đóng khoảng {later // 12} năm, '
                f'mà {_why_rate(sex, later)}. Hiện {who} mới đóng {_span(months)}, còn thiếu {_span(short)} mới đủ mức tối thiểu 15 năm.')
    if short:
        lead = f'Chưa, {who} {_so_far(months)}, còn thiếu {_span(short)}.' if case.asks[0] != 'khi_nao' or not age else ''
        rule = f'Theo điểm a khoản 1 Điều 64 {BHXH}, phải đóng đủ 15 năm thì mới có lương hưu.'
        if not age:
            return f'{lead} {rule} {_first(who)} đóng tiếp cho đủ nhé.'
        full = (today.year * 12 + today.month - 1 + short) // 12
        if age.ready or full >= age.year:
            when = f'Nếu đóng đều thì đến khoảng năm {full} {who} đủ 15 năm'
            tail = '.' if not age.ready else f', hoặc {who} có thể nhận bảo hiểm xã hội một lần theo điểm a khoản 1 Điều 70.'
            return ' '.join(filter(None, [lead, when + (' và được hưởng lương hưu' if not lead else '') + tail, rule]))
        return ' '.join(filter(None, [lead, f'{_first(who)} đủ tuổi nghỉ hưu vào {age.when}, khi đủ {age.need}, theo khoản 2 Điều 169 {LABOUR}.',
                                      rule, '' if lead else f'{_first(who)} {_so_far(months)}, còn thiếu {_span(short)}.']))

    if not age:
        return (f'{_first(who)} được {amount(months)}, khi đủ tuổi nghỉ hưu. '
                f'{law_rate}, {_why_rate(sex, months)}{average}. {_first(who)} sinh năm nào?')
    if age.ready and facts.get('nghe') and not _old_enough(sex, {**facts, 'nghe': None}, today).ready:
        sure = f', nếu nghề này nằm trong danh mục {job}' + ('' if facts.get('nghe_thang') else ' và đã làm đủ 15 năm')
        return (f'Có{sure} thì {who} được nghỉ hưu từ bây giờ. {law_age}, người làm {job} đủ 15 năm được nghỉ hưu sớm tối đa '
                f'{10 if facts["nghe"] == "ham_lo" else 5} tuổi. Với {_span(months)} đóng, {who} được {amount(months)}, theo khoản 1 Điều 66 Luật này.')
    if age.ready:
        lead = 'Có, ' if case.asks[0] == 'dieu_kien' else ''
        say = f'{who} đủ điều kiện hưởng lương hưu rồi, được {amount(months)}.'
        return (f'{lead or ""}{say if lead else _first(say)} {law_rate}, {_why_rate(sex, months)}{average}. '
                f'{_first(who)} nộp hồ sơ hưởng lương hưu cho {"công ty hoặc " if grows else ""}cơ quan bảo hiểm xã hội nhé.')

    if facts.get('dong_toi_huu') and pay is not None or facts.get('dong_toi_huu') and case.asks[0] == 'ty_le':
        return (f'Nếu đóng tới lúc nghỉ hưu, {age.when}, {who} được {amount(later)}. '
                f'{law_rate}, lúc đó {who} đóng khoảng {later // 12} năm, mà {_why_rate(sex, later)}. '
                + (f'Số tiền này tính theo lương bình quân {vnd(pay)}, lương đóng tăng thì lương hưu cũng tăng.' if pay else
                   f'Lương đóng bảo hiểm của {who} khoảng bao nhiêu?'))
    rule = f'{law_age}, {need_job} {_bare(age.need)}.'
    if case.asks[0] == 'khi_nao':
        lead = f'{_first(who)} được hưởng lương hưu vào {age.when}.'
        if from_start:
            enough = f'{_first(who)} đóng từ năm {facts["dong_tu"][:4]} nên đã đủ 15 năm tối thiểu từ năm {int(facts["dong_tu"][:4]) + 15}, theo Điều 64 {BHXH}. Đóng tiếp thì lương hưu cao hơn.'
        else:
            enough = f'{_first(who)} đã đóng {_span(months)}, đủ mức tối thiểu 15 năm theo Điều 64 {BHXH}.'
        if pay or 'ty_le' in case.asks or 'tien' in case.asks:
            at = later if grows else months
            enough = (f'{"Nếu đóng đều tới lúc đó" if grows else "Với " + _span(months) + " đã đóng"} thì {who} được {amount(at)}, '
                      f'theo khoản 1 Điều 66 {BHXH}.')
        return f'{lead} {rule} {enough}'
    if age.ready is None:
        return (f'Còn tùy tháng sinh, chậm nhất là năm {age.year} {who} đủ tuổi. {rule} Lúc đó {who} được {amount(months)}, '
                f'theo khoản 1 Điều 66 {BHXH}. {_first(who)} sinh tháng mấy?')
    if case.asks[0] == 'ty_le' and from_start and grows and _rate(sex, later) > _rate(sex, months):
        return (f'Nếu đóng tới lúc nghỉ hưu, {age.when}, {who} được {amount(later)}. {law_rate}, lúc đó {who} đóng khoảng {later // 12} năm, '
                f'mà {_why_rate(sex, later)}. Dừng đóng từ bây giờ thì được {amount(months)}.')
    if case.asks[0] == 'ty_le':
        return (f'Đóng {_span(months)} thì {who} được {amount(months)}. {law_rate}, {_why_rate(sex, months)}{average}. '
                f'Mức này bắt đầu nhận khi đủ tuổi nghỉ hưu, {age.when}.')
    lead = f'Chưa, {who} chưa đủ tuổi, phải đến {age.when}.'
    if from_start and grows and _rate(sex, later) > _rate(sex, months) and pay:
        return (f'{lead} {rule} Nếu dừng đóng bây giờ thì {_span(months)} được {amount(months)}. '
                f'Nếu đóng tới lúc đó thì được {amount(later)}, theo khoản 1 Điều 66 {BHXH}.')
    return f'{lead} {rule} Lúc đó với {_span(months)} đóng, {who} được {amount(months)}, theo khoản 1 Điều 66 {BHXH}{average}.'


def _pension_of_either(case, today):
    """Chưa biết nam hay nữ: nói cả hai rồi hỏi."""
    facts, who = case.facts, case.person
    months, pay = _paid(facts, today), _average(facts, today)[0]
    clause = _average(facts, today)[1]
    ages = [_old_enough(sex, facts, today) for sex in ('nam', 'nữ')]
    ask = f'{_first(who)} là nam hay nữ?'
    if months is not None and months < 180:
        full = (today.year * 12 + today.month - 1 + 180 - months) // 12
        if case.asks[0] == 'khi_nao' and all(ages) and not any(age.ready or full >= age.year for age in ages):
            man, woman = ages
            return (f'Nếu là nam thì {who} đủ tuổi nghỉ hưu vào {man.when}, khi đủ {man.need}; nếu là nữ thì vào {woman.when}, khi đủ {woman.need}, theo khoản 2 Điều 169 {LABOUR}. '
                    f'Theo điểm a khoản 1 Điều 64 {BHXH}, còn phải đóng đủ 15 năm, đóng đều từ bây giờ thì đủ vào khoảng năm {full}. {ask}')
        return (f'Chưa, {who} {_so_far(months)}, còn thiếu {_span(180 - months)}. '
                f'Theo điểm a khoản 1 Điều 64 {BHXH}, phải đóng đủ 15 năm thì mới có lương hưu.')
    if case.asks[0] in ('khi_nao', 'dieu_kien') or months is None:
        if not all(ages):
            return None if months is None else (f'{_first(who)} đã đóng {_span(months)}, đủ mức tối thiểu 15 năm theo Điều 64 {BHXH}. '
                                                f'Còn phải đủ tuổi nghỉ hưu nữa. {_first(who)} là nam hay nữ, sinh năm nào?')
        man, woman = ages
        now = man.ready and woman.ready
        lead = (f'{_first(who)} đủ tuổi nghỉ hưu rồi.' if now else
                f'Nếu là nam thì {man.when}, còn nữ thì {woman.when} {who} mới đủ tuổi nghỉ hưu.' if not (man.ready or woman.ready) else
                f'Nếu là nữ thì {who} đủ tuổi nghỉ hưu rồi, còn nam thì phải đến {man.when}.')
        return (f'{lead} Theo khoản 2 Điều 169 {LABOUR}, nam cần đủ {man.need}, nữ cần đủ {woman.need}. {ask}')
    rates = {sex: _rate(sex, months) for sex in ('nam', 'nữ')}
    why = f'theo khoản 1 Điều 66 {BHXH}'
    if not pay:
        return f'Với {_span(months)} đóng, {who} được {_num(rates["nam"])}% nếu là nam, {_num(rates["nữ"])}% nếu là nữ, {why}. {ask}'
    base = (f'Lương bình quân của {who} là {vnd(pay)}, tính trên lương {clause} Điều 72 {BHXH}. ' if clause else '')
    why = 'theo khoản 1 Điều 66 Luật này' if clause else why
    return (f'{base}Mỗi tháng {who} được {vnd(pay * rates["nam"] / 100)} nếu là nam, tức {_num(rates["nam"])}%, '
            f'hoặc {vnd(pay * rates["nữ"] / 100)} nếu là nữ, tức {_num(rates["nữ"])}%, {why}. Đó là khi đã đủ tuổi nghỉ hưu. {ask}')


def _pension_of_two(case, today):
    people = [case, case.other]
    if any(not person.facts.get('gioi') for person in people):
        return None
    ages = [_old_enough(person.facts['gioi'], person.facts, today) for person in people]
    paid = [_paid(person.facts, today) for person in people]
    if not all(ages):
        return None

    def state(person, age, months):
        if months is not None and months < 180:
            return False, f'{person.person} mới đóng {_span(months)}, còn thiếu {_span(180 - months)}'
        if age.ready:
            return True, f'{person.person} được rồi'
        return False, f'{person.person} chưa đủ tuổi, phải chờ đến {age.when}'

    states = [state(*item) for item in zip(people, ages, paid)]
    joined = f'{states[0][1]}, còn {states[1][1]}' if states[0][0] != states[1][0] else f'{states[0][1]}; {states[1][1]}'
    needs = ', '.join(f'{person.facts["gioi"]} cần đủ {age.need}' for person, age in zip(people, ages))
    parts = [f'{_first(joined)}.', f'Theo khoản 2 Điều 169 {LABOUR}, {needs}.']
    known = [(person, months) for person, months in zip(people, paid) if months and months >= 180]
    if known and any(item in case.asks for item in ('tien', 'ty_le')):
        shares, pays = [], []
        for person, months in known:
            rate, pay = _rate(person.facts['gioi'], months), _average(person.facts, today)[0]
            pays.append(pay and pay * rate / 100)
            shares.append(f'{person.person} được {_num(rate)}%' + (f', tức {vnd(pay * rate / 100)} mỗi tháng' if pay else ''))
        parts.append(f'Theo khoản 1 Điều 66 {BHXH}, {" còn ".join(shares)}'
                     + (f', cộng lại là {vnd(sum(pays))}.' if len(pays) == 2 and all(pays) else '.'))
    elif None in paid:
        parts.append('Ngoài tuổi thì cần đóng đủ 15 năm.')
    return ' '.join(parts)


# ---------------------------------------------------------------- thất nghiệp

def _three_months_after(day):
    """Ngày cuối của hạn 3 tháng: đúng ngày đó ba tháng sau, tháng không có ngày ấy thì là ngày cuối tháng."""
    month = day.year * 12 + day.month - 1 + 3
    year, month = month // 12, month % 12 + 1
    return date(year, month, min(day.day, monthrange(year, month)[1]))


def _filing_deadline(case, today):
    """Nộp hồ sơ thất nghiệp có còn kịp hạn 3 tháng không."""
    facts, who = case.facts, case.person
    left, filed = (date.fromisoformat(facts[name]) if len(facts.get(name, '')) == 10 else None for name in ('ngay_nghi_viec', 'nop_ho_so'))
    rule = f'Theo khoản 1 Điều 38 {JOBS}, hồ sơ phải nộp trong 3 tháng kể từ ngày chấm dứt hợp đồng'
    if left:
        last = _three_months_after(left)
        until = f'{rule}, {who} nghỉ ngày {left:%d/%m/%Y} thì hạn cuối là ngày {last:%d/%m/%Y}.'
        kept = 'Thời gian đã đóng không mất, được cộng vào lần hưởng sau.'
        if filed and filed < left:
            return (f'{_MISMATCH}, vì ngày nộp hồ sơ {filed:%d/%m/%Y} lại trước ngày nghỉ việc {left:%d/%m/%Y}. {_first(who)} xem lại hai ngày này giúp mình nhé.')
        if filed and filed > last:
            return f'Không kịp, {who} nộp trễ {(filed - last).days} ngày. {until} {kept}'
        if filed:
            return f'Kịp, {who} nộp ngày {filed:%d/%m/%Y} là còn trong hạn. {until}'
        if today > last:
            return f'Không kịp nữa, hạn nộp đã hết từ ngày {last:%d/%m/%Y}. {until} {kept}'
        return f'Kịp, nếu {who} nộp chậm nhất là ngày {last:%d/%m/%Y}. {until} {_first(who)} nộp ở trung tâm dịch vụ việc làm nhé.'
    if filed:
        month = facts.get('nghi_viec')
        if month:
            first, end = date(int(month[:4]), int(month[5:7]), 1) if len(month) >= 7 else None, None
            if first:
                end = date(first.year, first.month, monthrange(first.year, first.month)[1])
                if filed <= _three_months_after(first):
                    return f'Kịp, {who} nộp ngày {filed:%d/%m/%Y} là còn trong hạn. {rule}, mà {who} nghỉ việc trong tháng {month[5:7]}/{month[:4]}.'
                if filed > _three_months_after(end):
                    return f'Không kịp, vì đã quá 3 tháng. {rule}, mà {who} nghỉ việc trong tháng {month[5:7]}/{month[:4]}. Thời gian đã đóng không mất, được cộng vào lần hưởng sau.'
        # Dò từng ngày cho đúng cả khi tháng thiếu ngày.
        first = next(day for back in range(100, 0, -1) if _three_months_after(day := filed - timedelta(days=back)) >= filed)
        return (f'Chưa kết luận được, vì còn tùy ngày {who} chấm dứt hợp đồng. {rule}. Nộp ngày {filed:%d/%m/%Y} thì chỉ kịp khi nghỉ việc '
                f'từ ngày {first:%d/%m/%Y} trở đi. {_first(who)} chấm dứt hợp đồng ngày nào?')
    return _jobless(case, today) if facts.keys() & {'nghi_viec', 'nghi_viec_thang'} else None


def _jobless(case, today):
    facts, who = case.facts, case.person
    if len(facts.get('ngay_nghi_viec', '')) == 10 and (len(facts.get('nop_ho_so', '')) == 10 or date.fromisoformat(facts['ngay_nghi_viec']) <= today):
        # Biết ngày nghỉ thì xét hạn theo ngày, không đếm theo tháng.
        late = _filing_deadline(case, today)
        if late.startswith(('Không kịp', _MISMATCH)):
            return late
    if facts.get('loai_dong') == 'tu_nguyen':
        return None
    if 0 < facts.get('viec_moi_sau', 0) <= 10:
        return (f'Không, vì {who} có việc mới chỉ {facts["viec_moi_sau"]} ngày sau khi nộp hồ sơ. Theo điểm d khoản 1 Điều 38 {JOBS}, có việc phải đóng bảo hiểm '
                f'bắt buộc trong 10 ngày làm việc kể từ ngày nộp đủ hồ sơ thì không đủ điều kiện hưởng. Số tháng đã đóng được giữ lại cho lần sau.')
    six = (facts.get('luong_cac_thang') or [])[-6:]
    months, pay = _paid(facts, today), sum(six) / len(six) if six else facts.get('luong')
    left = _point(facts.get('nghi_viec'))
    since = facts.get('nghi_viec_thang') or (today.year * 12 + today.month - 1 - left if left is not None else 0)
    if since > 3 and not facts.get('nop_ho_so'):
        return (f'Không, vì {who} đã nghỉ {since} tháng nên quá hạn nộp hồ sơ. Theo khoản 1 Điều 38 {JOBS}, hồ sơ phải nộp trong 3 tháng '
                f'kể từ ngày chấm dứt hợp đồng. Thời gian đã đóng không mất, được cộng vào lần hưởng sau.')
    if months is not None and months < 12:
        return (f'Chưa, {who} mới đóng bảo hiểm thất nghiệp {months} tháng. Theo khoản 1 Điều 38 {JOBS}, phải đóng đủ 12 tháng '
                f'trong 24 tháng trước khi nghỉ việc. Số tháng này được giữ lại để cộng cho lần sau.')
    file_ = f'{_first(who)} nộp hồ sơ ở trung tâm dịch vụ việc làm trong 3 tháng kể từ ngày nghỉ việc nhé.'
    if since == 3:
        file_ = 'Hạn nộp hồ sơ là 3 tháng kể từ ngày nghỉ việc, sắp hết hạn nên cần nộp ngay ở trung tâm dịch vụ việc làm.'
    if months is None and not pay:
        lead = 'Có, nếu đã đóng đủ 12 tháng. Mỗi tháng' if case.asks[0] == 'dieu_kien' else 'Mỗi tháng'
        need = '' if lead.startswith('Có') else ', nếu đã đóng đủ 12 tháng'
        return (f'{lead} {who} được 60% lương bình quân của 6 tháng đóng gần nhất{need}. Theo Điều 38 và Điều 39 {JOBS}, '
                f'hồ sơ phải nộp trong 3 tháng kể từ ngày nghỉ việc. Lương đóng bảo hiểm của {who} khoảng bao nhiêu?')
    length = f'{benefit_months(months)} tháng' if months else None
    why_length = 'đóng 12 đến 36 tháng thì hưởng 3 tháng' + (', cứ thêm 12 tháng được thêm 1 tháng' if months and months >= 48 else '')
    lead = 'Có, ' if case.asks[0] == 'dieu_kien' else ''
    if not pay:
        text = (f'{who} được hưởng {length} trợ cấp thất nghiệp, mỗi tháng bằng 60% lương bình quân 6 tháng đóng gần nhất. '
                f'Theo khoản 2 Điều 39 {JOBS}, {why_length}. Lương đóng bảo hiểm của {who} khoảng bao nhiêu?')
        return lead + (text if lead else _first(text))
    if length and set(case.asks) == {'thoi_gian'}:
        return f'{_first(who)} được hưởng {length} trợ cấp thất nghiệp. Theo khoản 2 Điều 39 {JOBS}, {why_length}.'
    monthly = pay * 0.6
    if monthly > _CAP_HIGH:
        amount, cap = vnd(_CAP_HIGH), ' nếu làm ở vùng I, vì mức tối đa là 5 lần lương tối thiểu vùng'
    elif monthly > _CAP_LOW:
        amount, cap = vnd(monthly), f', riêng vùng IV tối đa {vnd(_CAP_LOW)}'
    else:
        amount, cap = vnd(monthly), ''
    if not length:
        return (f'Mỗi tháng {who} được {amount}{cap}, nếu đã đóng đủ 12 tháng. Theo khoản 1 Điều 39 {JOBS}, mức này bằng 60% lương bình quân '
                f'6 tháng đóng gần nhất. {_first(who)} đã đóng bảo hiểm thất nghiệp bao nhiêu tháng?')
    if 'tong' in case.asks and monthly <= _CAP_LOW:
        return (f'Cả đợt {who} được {vnd(monthly * benefit_months(months))}, tức {amount} mỗi tháng trong {length}. Theo Điều 39 {JOBS}, '
                f'mỗi tháng bằng 60% lương bình quân 6 tháng đóng gần nhất, còn {why_length}. {file_}')
    text = (f'{who} được {amount} mỗi tháng{cap}, trong {length}. Theo Điều 39 {JOBS}, mỗi tháng bằng 60% lương bình quân 6 tháng đóng gần nhất, '
            f'còn {why_length}. {file_}')
    return lead + (text if lead else _first(text))


# ---------------------------------------------------------------- ốm đau

def _days_off(facts):
    """(số ngày được tính, câu nói cách làm tròn): khoản 5 Điều 45, làm tròn riêng từng ngày."""
    days, notes = facts.get('ngay_nghi') or 0, []
    parts = [hours / facts.get('gio_ngay', 8) for hours in facts.get('gio_nghi') or ()] + ([facts['le_ngay']] if facts.get('le_ngay') else [])
    for part in parts:
        days += 1 if part >= 0.5 else 0.5
        notes.append('từ nửa ngày tính là một ngày' if part >= 0.5 else 'dưới nửa ngày tính là nửa ngày')
    return days, f' Nghỉ {", ".join(dict.fromkeys(sorted(notes)))}.' if notes else ''


def _no_sick_leave(who):
    return (f'Không, vì bảo hiểm xã hội tự nguyện không có chế độ ốm đau. Theo Điều 4 {BHXH}, chế độ này chỉ có ở loại bắt buộc. '
            f'Nếu {who} có thẻ bảo hiểm y tế thì tiền khám chữa bệnh vẫn được chi trả.')


def _child_days(facts):
    """Số ngày nghỉ chăm con tối đa mỗi năm (khoản 1 Điều 44); None khi chưa biết tuổi con."""
    age = facts.get('tuoi_con')
    return None if age is None else 20 if age < 3 else 15 if age < 7 else 0


def _child_care(case, today):
    facts, who, pay = case.facts, case.person, case.facts.get('luong')
    if case.other:
        return _child_care_of_two(case)
    if facts.get('loai_dong') == 'tu_nguyen':
        return _no_sick_leave(who)
    limit, (days, note) = _child_days(facts), _days_off(facts)
    rule = f'Theo khoản 1 Điều 44 {BHXH}'
    if limit == 0:
        return f'Không, vì con đã đủ 7 tuổi. {rule}, chỉ nghỉ chăm con ốm dưới 7 tuổi mới được trả tiền. {_first(who)} xin công ty cho nghỉ phép năm nhé.'
    yearly = re.search(r'(?:tối đa|(?:mỗi|một) năm)[^.?!]*\b(?:mấy|bao nhiêu) ngày|\b(?:mấy|bao nhiêu) ngày[^.?!]*(?:tối đa|(?:mỗi|một) năm)', case.question, re.I)
    # "Con 2 tuổi và con 5 tuổi": hai mức khác nhau thì nói cả hai.
    ages = {_child_days({'tuoi_con': int(age)}) for age in re.findall(r'(\d+) tuổi', case.question)}
    if yearly or not days and ('thoi_gian' in case.asks or limit is None):
        if limit is None or len(ages - {0}) > 1:
            return (f'Mỗi năm {who} được nghỉ tối đa 20 ngày làm việc nếu con dưới 3 tuổi, 15 ngày nếu con từ 3 đến dưới 7 tuổi. '
                    f'{rule}, số ngày này tính riêng cho mỗi con.{"" if ages else " Con bao nhiêu tuổi?"}')
        return (f'Mỗi năm được nghỉ tối đa {limit} ngày làm việc để chăm mỗi con ốm. {rule.replace("khoản 1", "khoản 1 và khoản 2")}, '
                f'mức này dành cho con {"dưới 3 tuổi" if limit == 20 else "từ đủ 3 đến dưới 7 tuổi"}, cha và mẹ cùng đóng bắt buộc thì mỗi người đều được chừng đó.')
    money = f'Theo khoản 2 và khoản 5 Điều 45 {BHXH}, mỗi ngày bằng 75% lương tháng đóng bảo hiểm chia cho 24.{note}'
    lead = 'Có, ' if case.asks[0] == 'dieu_kien' and not re.search('phải không|đúng không', case.question) else ''
    whom = f'{lead}{who}' if lead else _first(who)
    if not pay:
        return f'{whom} được trả 75% lương{f" cho {_num(days)} ngày nghỉ chăm con ốm" if days else " cho những ngày nghỉ chăm con ốm"}. {money} Lương đóng bảo hiểm của {who} khoảng bao nhiêu?'
    daily = pay * 0.75 / 24
    if not days:
        return f'{whom} được {vnd(daily)} cho mỗi ngày làm việc nghỉ chăm con ốm. {money} {_first(who)} nghỉ mấy ngày?'
    if limit and days > limit:
        return (f'{whom} được trả {limit} ngày, tổng là {vnd(daily * limit)}. {rule}, con {"dưới 3 tuổi" if limit == 20 else "từ đủ 3 đến dưới 7 tuổi"} '
                f'thì mỗi năm được nghỉ chăm tối đa {limit} ngày làm việc. Theo Điều 45 Luật này, mỗi ngày bằng 75% lương tháng đóng bảo hiểm chia cho 24.')
    return f'{whom} được tính {_num(days)} ngày, thành tiền là {vnd(daily * days)}. {money} {_first(who)} nộp giấy ra viện hoặc giấy khám của con cho công ty nhé.'


def _child_care_of_two(case):
    people = (case, case.other)
    paid = [item for item in people if item.facts.get('loai_dong') != 'tu_nguyen']
    if len(paid) < 2:
        left = next(item for item in people if item not in paid)
        text = paid and _child_care(replace(case, person=paid[0].person, facts=paid[0].facts, other=None), None)
        return f'{text} Còn {left.person} đóng tự nguyện nên không có khoản này.' if text else _no_sick_leave('hai người') if not paid else None
    counted = [(item.person, _days_off(item.facts)[0], item.facts.get('luong')) for item in people]
    ages = {_child_days(item.facts) for item in people} - {None}
    if len(ages) != 1 or 0 in ages or not all(days and pay for _, days, pay in counted):
        return None
    limit = ages.pop()
    sums = [(name, min(days, limit), pay * 0.75 / 24 * min(days, limit)) for name, days, pay in counted]
    each = ', '.join(f'{name} {_num(days)} ngày được {vnd(money)}' for name, days, money in sums)
    return (f'Cả hai người được {vnd(sum(money for *_, money in sums))} tiền nghỉ chăm con ốm. Trong đó {each}. '
            f'Theo khoản 2 và khoản 5 Điều 45 {BHXH}, mỗi ngày bằng 75% lương tháng đóng bảo hiểm của từng người chia cho 24.')


def _sick(case, today):
    facts, who = case.facts, case.person
    if facts.get('dai_ngay') or who.startswith('con '):
        return None
    if facts.get('loai_dong') == 'tu_nguyen':
        return _no_sick_leave(who)
    (days, note), months, pay = _days_off(facts), _paid(facts, today), facts.get('luong')
    limits = (40, 50, 70) if facts.get('nghe') else (30, 40, 60)
    limit = None if months is None else limits[0] if months < 180 else limits[1] if months < 360 else limits[2]
    if case.asks[0] == 'thoi_gian' and not days:
        rule = f'Theo khoản 1 Điều 43 {BHXH}, '
        if limit:
            return (f'{_first(who)} được nghỉ ốm tối đa {limit} ngày làm việc mỗi năm. {rule}mức này dành cho người đóng '
                    f'{"dưới 15 năm" if months < 180 else "từ đủ 15 đến dưới 30 năm" if months < 360 else "từ đủ 30 năm"}. '
                    f'{_first(who)} nộp giấy nghỉ ốm cho công ty nhé.')
        return (f'Mỗi năm {who} được nghỉ ốm tối đa {limits[0]} ngày làm việc nếu đóng dưới 15 năm. {rule}đóng từ 15 đến dưới 30 năm là '
                f'{limits[1]} ngày, từ 30 năm là {limits[2]} ngày. {_first(who)} đã đóng được bao nhiêu năm?')
    share = 100 if facts.get('muc_100') else 75
    rule = f'Theo khoản {4 if share == 100 else 2} và khoản 5 Điều 45 {BHXH}, mỗi ngày bằng {share}% lương tháng đóng bảo hiểm chia cho 24.'
    rule += note
    paper = f'{_first(who)} nộp giấy nghỉ ốm cho công ty nhé.'
    lead = 'Có, ' if case.asks[0] == 'dieu_kien' else ''

    def start(text):
        return lead + text if lead else _first(text)

    if not pay:
        spent = f' cho {_num(days)} ngày nghỉ ốm' if days else ' cho những ngày nghỉ ốm'
        return f'{start(who)} được trả {share}% lương{spent}. {rule} Lương đóng bảo hiểm của {who} khoảng bao nhiêu?'
    daily = pay * share / 100 / 24
    if not days:
        return f'{start(who)} được {vnd(daily)} cho mỗi ngày làm việc nghỉ ốm. {rule} {_first(who)} nghỉ mấy ngày?'
    if limit and days > limit and share == 75:
        return (f'{start(who)} được trả {limit} ngày, tổng là {vnd(daily * limit)}. Theo khoản 1 Điều 43 {BHXH}, đóng '
                f'{"dưới 15 năm" if months < 180 else "dưới 30 năm" if months < 360 else "từ đủ 30 năm"} thì mỗi năm nghỉ ốm tối đa {limit} ngày làm việc. '
                f'Theo Điều 45 Luật này, mỗi ngày bằng {share}% lương tháng đóng bảo hiểm chia cho 24.')
    if days > limits[0] and limit is None and share == 75:
        return (f'{start(who)} được {vnd(daily)} mỗi ngày, nhưng số ngày được trả có giới hạn trong năm. Theo khoản 1 Điều 43 {BHXH}, đóng dưới 15 năm '
                f'được tối đa {limits[0]} ngày, từ 15 năm là {limits[1]} ngày, từ 30 năm là {limits[2]} ngày. {_first(who)} đã đóng được bao nhiêu năm?')
    return f'{start(who)} được {vnd(daily * days)} cho {_num(days)} ngày làm việc nghỉ ốm. {rule} {paper}'


# ---------------------------------------------------------------- thai sản

def _spells_paid(facts):
    """Các đợt đóng đã biết đủ mốc; rỗng khi đã nghỉ việc mà chưa rõ đóng tới tháng nào."""
    if facts.get('cac_dot'):
        return facts['cac_dot']
    start, end = facts.get('dong_tu'), facts.get('dong_den') or facts.get('nghi_viec')
    if _point(start) is None and _point(end) is None or end is None and facts.get('da_nghi_viec'):
        return []
    return [{'tu': start, 'den': end}]


def _window(facts):
    """(tháng đầu, tháng cuối) của 12 tháng trước khi sinh theo khoản 2 Điều 8 Thông tư 12/2025; None khi chưa biết tháng sinh."""
    born = facts.get('sinh_con')
    birth = _point(born)
    if birth is None:
        return None
    spells = _spells_paid(facts)
    paid = facts.get('dong_thang_sinh') == 'co' or not facts.get('dong_thang_sinh') and birth in _spell_months(spells, birth, birth)
    # Sinh từ ngày 15 mà tháng đó có đóng thì tháng sinh được tính.
    last = birth if len(born) >= 10 and int(born[8:10]) >= 15 and paid else birth - 1
    return last - 11, last


def _before_birth(facts):
    """Số tháng đóng trong 12 tháng trước khi sinh. Biết các mốc thì đếm theo mốc, không tin con số tổng kể trước đó."""
    window, spells, told = _window(facts), _spells_paid(facts), facts.get('dong_truoc_sinh')
    if window and spells:
        months, birth = _spell_months(spells, *window), _point(facts['sinh_con'])
        if facts.get('dong_thang_sinh') == 'co' and window[1] == birth:
            months.add(birth)
        counted = len(months)
        # Kể ít hơn khoảng đã đóng là có tháng bị ngắt quãng.
        return min(counted, told) if told else counted
    since = facts.get('nghi_truoc_sinh') or facts.get('nghi_viec_thang')
    if since and (facts.get('nghi_truoc_sinh') or since > 6):
        # Ngừng đóng 8 tháng rồi sinh thì trong 12 tháng ấy còn nhiều nhất 4 tháng có đóng.
        most, total = max(12 - since, 0), facts.get('dong_thang') or told
        return min(most, total) if total else most if most < 6 else None
    return told


def _in_the_window(facts):
    window = _window(facts)
    return 'trong 12 tháng trước khi sinh' + (f', từ {_month(window[0])} đến {_month(window[1])},' if window else '')


def _over_a_year(facts, today):
    """Tổng thời gian đóng đã đủ 12 tháng chưa; None khi chưa biết (chỉ kể các tháng gần lúc sinh thì chưa phải tổng)."""
    if facts.get('du_12_thang'):
        return True
    total = _paid(facts, today)
    if total is None:
        return None
    return True if total >= 12 else False if facts.get('dong_thang') else None


def _which_months(case):
    """Phải xét những tháng nào để biết đủ điều kiện hay chưa."""
    facts, who, window = case.facts, case.person, _window(case.facts)
    if not window:
        return (f'Cần xem 12 tháng liền trước khi sinh, trong đó phải đóng đủ 6 tháng, theo khoản 2 Điều 50 {BHXH}. '
                f'{_first(who)} dự sinh ngày nào?')
    counted, day = _before_birth(facts), int(facts['sinh_con'][8:10] or 0)
    birth = _point(facts['sinh_con'])
    why = ('sinh trước ngày 15 thì không tính tháng sinh' if 0 < day < 15 else 'sinh từ ngày 15 mà tháng sinh có đóng thì tính cả tháng sinh' if window[1] == birth else
           'tháng sinh không đóng thì không tính' if day and (facts.get('da_nghi_viec') or _spells_paid(facts)) else 'tháng sinh chỉ được tính khi sinh từ ngày 15 và tháng đó có đóng')
    result = (f'{_first(who)} đóng bảo hiểm những tháng nào?' if counted is None else
              f'{_first(who)} có {counted} tháng đóng trong khoảng này nên {"đủ" if counted >= 6 else "chưa đủ"} điều kiện.')
    return (f'Cần xem 12 tháng, từ tháng {_month(window[0])} đến tháng {_month(window[1])}, trong đó phải đóng đủ 6 tháng. '
            f'Theo khoản 2 Điều 8 {BIRTH_RULES}, {why}. {result}')


def _maternity(case, today):
    facts, who = case.facts, case.person
    if facts.get('gioi') == 'nam':
        # Chồng hỏi cho mình mà câu nhắc vợ: người được nghỉ vẫn là người hỏi.
        return _father(replace(case, person='bạn') if case.person.startswith('vợ') else case)
    if case.asks[0] == 'thang_nao' or 'thang_nao' in case.asks and _before_birth(facts) is None:
        return _which_months(case)
    if case.asks[0] == 'tinh_dong':
        if facts.get('da_nghi_viec') or facts.get('nghi_viec') or facts.get('dong_den'):
            return (f'Không, vì {who} đã nghỉ việc trước khi sinh. Theo khoản 4 Điều 50 {BHXH}, nghỉ việc trước khi sinh thì vẫn được hưởng thai sản, '
                    'nhưng thời gian hưởng không được tính là thời gian đóng bảo hiểm.')
        return (f'Có, nếu {who} vẫn còn hợp đồng khi sinh. Theo khoản 8 Điều 53 {BHXH}, thời gian nghỉ sinh được tính là thời gian đóng bắt buộc '
                f'mà {who} và công ty không phải đóng. Đã nghỉ việc trước khi sinh thì không được tính, theo khoản 4 Điều 50 Luật này.')
    children = facts.get('so_con', 1)
    counted, total, over = _before_birth(facts), _paid(facts, today), _over_a_year(facts, today)
    longer = facts.get('dong_24_thang')
    if facts.get('vo_sinh') and longer and not (counted and counted >= 6):
        treated = f'Theo khoản 5 Điều 50 {BHXH}, người phải nghỉ việc để điều trị vô sinh cần đóng bắt buộc đủ 6 tháng trong 24 tháng trước khi sinh.'
        if longer < 6:
            return f'Chưa, trong 24 tháng trước khi sinh {who} mới đóng {longer} tháng. {treated}'
        return (f'Có, {who} đủ điều kiện hưởng thai sản, vì đã đóng {longer} tháng trong 24 tháng trước khi sinh. {treated} '
                f'{_first(who)} giữ giấy tờ điều trị để nộp kèm hồ sơ nhé.')
    if counted is None and total is not None and total < 6 and not over:
        counted = total
    if facts.get('loai_dong') == 'tu_nguyen':
        if counted is not None and counted < 6:
            return (f'Chưa, {who} mới đóng {counted} tháng. Theo Điều 94 {BHXH}, người đóng tự nguyện cần đủ 6 tháng trong 12 tháng trước khi sinh. '
                    f'Đủ rồi thì mỗi con được 2.000.000 đồng.')
        return (f'{_first(who)} được {vnd(2_000_000 * children)}{f" cho {children} con" if children > 1 else ""}'
                f'{"" if counted else ", nếu đã đóng đủ 6 tháng trong 12 tháng trước khi sinh"}. '
                f'Theo Điều 95 {BHXH}, người đóng tự nguyện được trợ cấp 2.000.000 đồng cho mỗi con. '
                f'{_first(who)} nộp giấy khai sinh của con cho cơ quan bảo hiểm xã hội nhé.')
    if facts.get('khong_dong'):
        return _paid_to_the_husband(case)
    prescribed = facts.get('duong_thai')
    three = (f'Theo khoản 3 Điều 50 {BHXH}, người đã đóng từ đủ 12 tháng mà phải nghỉ dưỡng thai theo chỉ định thì chỉ cần đóng '
             'đủ 3 tháng trong 12 tháng trước khi sinh')
    if prescribed and over and counted is None and facts.get('sinh_con') and not facts.get('du_dieu_kien') and 'dieu_kien' in case.asks:
        window = _window(facts)
        when = f' từ {_month(window[0])} đến {_month(window[1])}' if window else ''
        return f'Có, nếu {who} đã đóng ít nhất 3 tháng trong khoảng{when or " 12 tháng trước khi sinh"}. {three}. {_first(who)} đóng những tháng nào trong khoảng đó?'
    if counted is not None and counted < 6:
        if prescribed and over and counted < 3:
            return f'Chưa, {_in_the_window(facts)} {who} chỉ có {counted} tháng đóng, còn thiếu {3 - counted} tháng. {three}.'
        if prescribed and counted >= 3 and over is not False:
            sure = 'Có' if over else 'Có, nếu tổng thời gian đóng từ đủ 12 tháng'
            return (f'{sure}, {who} đủ điều kiện hưởng thai sản. Theo khoản 3 Điều 50 {BHXH}, người đã đóng đủ 12 tháng mà phải nghỉ dưỡng thai '
                    f'thì chỉ cần đóng đủ 3 tháng trong 12 tháng trước khi sinh, còn {who} có {counted} tháng. '
                    f'{_first(who)} giữ giấy của bác sĩ cho nghỉ dưỡng thai để nộp hồ sơ nhé.')
        with_birth = facts.get('sinh_con') and len(facts['sinh_con']) < 10 and _before_birth({**facts, 'sinh_con': f"{facts['sinh_con'][:7]}-15"})
        if counted == 5 and with_birth and with_birth >= 6:
            return (f'Còn tùy ngày sinh. Theo khoản 2 Điều 8 {BIRTH_RULES}, sinh từ ngày 15 mà tháng đó có đóng thì tính cả tháng sinh, {who} đủ 6 tháng. '
                    f'Sinh trước ngày 15 thì chỉ có 5 tháng, chưa đủ. {_first(who)} dự sinh ngày nào?')
        more = '' if prescribed else ' Nếu bác sĩ yêu cầu nghỉ dưỡng thai thì chỉ cần 3 tháng, nhưng tổng thời gian đóng phải đủ 12 tháng.'
        return (f'Chưa, {_in_the_window(facts)} {who} chỉ có {counted} tháng đóng. '
                f'Theo khoản 2 Điều 50 {BHXH}, cần đóng đủ 6 tháng.{more}')
    birth = _point(facts.get('sinh_con'))
    second = facts.get('con_thu') == 2 and (birth is None or birth >= 2026 * 12 + 6)
    leave = (7 if second else 6) + max(children - 1, 0)
    basis = f'Theo khoản 1 Điều 29 {POPULATION}' if second else f'Theo khoản 1 Điều 53 {BHXH}'
    condition = '' if counted or facts.get('du_dieu_kien') else ', nếu đã đóng đủ 6 tháng trong 12 tháng trước khi sinh'
    pay, grant = facts.get('luong'), 2 * _reference(facts.get('sinh_con')) * children
    if 'dieu_kien' in case.asks and counted and not (pay and 'tien' in case.asks):
        left = ' Đã nghỉ việc trước khi sinh thì vẫn được hưởng, theo khoản 4 Điều này.' if facts.keys() & {'da_nghi_viec', 'nghi_viec', 'dong_den'} else ''
        time = f' {_first(who)} được nghỉ {leave} tháng, theo {basis[5:]}.' if 'thoi_gian' in case.asks else ''
        return (f'Có, {who} đủ điều kiện hưởng thai sản, vì {_in_the_window(facts)} đã đóng {counted} tháng. '
                f'Theo khoản 2 Điều 50 {BHXH}, chỉ cần đóng đủ 6 tháng.{left}{time}')
    if case.asks[0] == 'thoi_gian' and not (pay and 'tien' in case.asks):
        why = ('sinh con thứ hai từ ngày 01/7/2026 được nghỉ 7 tháng, thay vì 6 tháng' if second else
               'sinh một con nghỉ 6 tháng, từ con thứ hai trở đi mỗi con thêm 1 tháng' if children > 1 else
               'thời gian nghỉ trước và sau khi sinh là 6 tháng')
        rest = ('Trước khi sinh được nghỉ tối đa 2 tháng.' if second or children > 1 or facts.get('con_thu') else
                f'Nếu là con thứ hai thì được 7 tháng, theo khoản 1 Điều 29 {POPULATION}.')
        return f'{_first(who)} được nghỉ {leave} tháng{condition}. {basis}, {why}. {rest}'
    if case.asks[0] == 'dieu_kien' and not (pay and 'tien' in case.asks):
        return (f'Có, nếu {who} đã đóng đủ 6 tháng trong 12 tháng trước khi sinh, theo khoản 2 Điều 50 {BHXH}. '
                f'Đã nghỉ việc trước khi sinh thì vẫn được hưởng. {_first(who)} đóng từ tháng nào{"" if birth else " và dự sinh tháng nào"}?')
    if not pay:
        return (f'{_first(who)} được nghỉ {leave} tháng, mỗi tháng nhận đủ 100% lương bình quân 6 tháng đóng gần nhất{condition}. '
                f'Theo Điều 58 và Điều 59 {BHXH}, còn thêm trợ cấp một lần {vnd(grant)}. Lương đóng bảo hiểm của {who} khoảng bao nhiêu?')
    left = facts.keys() & {'da_nghi_viec', 'nghi_viec', 'dong_den'}
    where = 'cơ quan bảo hiểm xã hội, theo khoản 2 Điều 62 Luật này' if left else 'công ty nhé'
    longer = f' vì sinh con thứ hai, theo khoản 1 Điều 29 {POPULATION},' if second else ''
    rest = f'nghỉ {leave} tháng và được' if 'thoi_gian' in case.asks else 'được'
    lead = f'Có, {who}' if case.asks[0] == 'dieu_kien' else _first(who)
    return (f'{lead} {rest} tổng cộng {vnd(pay * leave + grant)}{condition}. Trong đó {vnd(pay * leave)} là tiền {leave} tháng nghỉ{longer} '
            f'và {vnd(grant)} là trợ cấp một lần khi sinh. Theo Điều 58 và Điều 59 {BHXH}, mỗi tháng nghỉ được 100% lương bình quân 6 tháng đóng gần nhất. '
            f'{_first(who)} nộp giấy khai sinh của con cho {where}.')


def _paid_to_the_husband(case):
    """Vợ không đóng bảo hiểm mà chồng đủ điều kiện thì chồng nhận trợ cấp một lần (khoản 1 Điều 58)."""
    facts, wife = case.facts, case.person
    children = facts.get('so_con', 1)
    husband = 'bạn' if wife == 'vợ bạn' else f'chồng {wife}' if wife == 'bạn' else f'chồng của {wife}'
    days = 7 if facts.get('mo') and children == 1 else 5 if children == 1 else (14 if facts.get('mo') else 10) + 3 * (children - 2)
    return (f'{_first(wife)} không đóng bảo hiểm thì không có chế độ thai sản, nhưng {husband} được nhận {vnd(2 * _reference(facts.get("sinh_con")) * children)} '
            f'nếu đang đóng bắt buộc đủ 6 tháng trong 12 tháng trước khi sinh. Theo khoản 1 và khoản 4 Điều 58 {BHXH}, chồng được trợ cấp một lần '
            f'bằng 2 lần mức tham chiếu cho mỗi con. {_first(husband)} còn được nghỉ {days} ngày làm việc có lương, theo khoản 2 Điều 53 Luật này.')


def _father(case):
    facts, who = case.facts, case.person
    children = facts.get('so_con', 1)
    if facts.get('loai_dong') == 'tu_nguyen':
        return (f'{_first(who)} được trợ cấp 2.000.000 đồng cho mỗi con nếu đã đóng đủ 6 tháng trong 12 tháng trước khi vợ sinh, nhưng không có ngày nghỉ hưởng lương. '
                f'Theo khoản 1 Điều 94 và khoản 1 Điều 95 {BHXH}, đây là khoản dành cho người đóng tự nguyện. '
                'Vợ hưởng thai sản ở loại bắt buộc thì chồng vẫn được, còn vợ cũng đóng tự nguyện thì chỉ một người được nhận.')
    birth = _point(facts.get('sinh_con'))
    second = facts.get('con_thu') == 2 and (birth is None or birth >= 2026 * 12 + 6)
    surgery = facts.get('mo')
    if children >= 2:
        days = (14 if surgery else 10) + 3 * (children - 2)
        why = f'vợ sinh {"đôi" if children == 2 else f"{children} con"}{" phải phẫu thuật" if surgery else ""}'
    elif second:
        days, why = 10, 'vợ sinh con thứ hai'
    elif surgery:
        days, why = 7, 'vợ sinh mổ'
    elif facts.get('non'):
        days, why = 7, 'con sinh dưới 32 tuần'
    else:
        days, why = None, ''
    pay = facts.get('luong')
    grant = _fathers_grant(case, children) if 'tro_cap_sinh' in case.asks else ''
    if grant and case.asks[0] == 'tro_cap_sinh' and len(case.asks) == 1:
        return grant
    rule, paid = f'Theo khoản 2 Điều 53 {BHXH}', f'Theo Điều 53 và Điều 59 {BHXH}'
    if second:
        rule = f'Theo khoản 2 Điều 29 {POPULATION}'
        paid = f'{rule} và Điều 59 {BHXH}'
    if days is None:
        money = f' Mỗi ngày nghỉ được {vnd(pay / 24)}, bằng lương tháng chia cho 24.' if pay and case.asks[0] == 'tien' else ''
        return (f'{_first(who)} được nghỉ 5 ngày làm việc nếu vợ sinh thường, sinh mổ thì 7 ngày. {rule}, sinh đôi hoặc sinh con thứ hai '
                f'thì được 10 ngày.{money} {_first(who)} bắt đầu nghỉ trong 60 ngày kể từ ngày vợ sinh nhé.')
    taken = facts.get('ngay_da_nghi') or facts.get('ngay_nghi')
    if taken:
        left = days - taken
        if left > 0 and pay and case.asks[0] == 'tien':
            return (f'{_first(who)} được {vnd(pay / 24 * left)} cho {left} ngày làm việc còn lại. {paid}, chồng được nghỉ {days} ngày '
                    f'vì {why}, mỗi ngày bằng lương bình quân 6 tháng đóng gần nhất chia cho 24. {_first(who)} nghỉ phần còn lại trong 60 ngày kể từ ngày vợ sinh nhé.')
        return ((f'Có, {who} còn {left} ngày làm việc và chia ra nghỉ tiếp được.' if left > 0 else f'Không, {who} đã nghỉ đủ {days} ngày làm việc được hưởng.')
                + f' {rule}, chồng được nghỉ {days} ngày vì {why}. Lần nghỉ nào cũng phải bắt đầu trong 60 ngày kể từ ngày vợ sinh.')
    if case.asks[0] == 'tien' or pay and 'tien' in case.asks:
        if pay:
            return (f'{_first(who)} được {vnd(pay / 24 * days)} cho {days} ngày làm việc nghỉ khi {why}. '
                    f'{paid}, mỗi ngày bằng lương bình quân 6 tháng đóng gần nhất chia cho 24. '
                    + (grant or f'{_first(who)} nộp giấy khai sinh của con cho công ty nhé.'))
        return (f'{_first(who)} được nghỉ {days} ngày làm việc hưởng 100% lương. {paid}, mỗi ngày bằng lương bình quân '
                f'6 tháng đóng gần nhất chia cho 24. {f"{grant} " if grant else ""}Lương đóng bảo hiểm của {who} khoảng bao nhiêu?')
    other = (' Nếu là con thứ hai thì được 10 ngày.' if children == 1 and not second and not facts.get('con_thu') else '')
    return (f'{_first(who)} được nghỉ {days} ngày làm việc vì {why}.{other} {rule}, mức này dành cho người chồng đang đóng bắt buộc. '
            f'{_first(who)} bắt đầu nghỉ trong 60 ngày kể từ ngày vợ sinh nhé.')


def _fathers_grant(case, children):
    """Khoản trợ cấp một lần khi sinh chỉ trả cho một người (khoản 1 Điều 58)."""
    amount, law = vnd(2 * _reference(case.facts.get('sinh_con')) * children), f'theo khoản 1 Điều 58 {BHXH}'
    entitled = case.facts.get('vo_huong')
    if entitled == 'co':
        return f'Không có thêm trợ cấp một lần cho {case.person}, vì vợ đã được nhận khoản này, {law}.'
    if entitled == 'khong':
        return f'{_first(case.person)} được thêm trợ cấp một lần {amount} nếu đã đóng đủ 6 tháng trong 12 tháng trước khi vợ sinh, vì vợ không đủ điều kiện, {law}.'
    return f'Trợ cấp một lần {amount} chỉ trả cho chồng khi vợ không đủ điều kiện hưởng, {law}.'


# ---------------------------------------------------------------- tai nạn lao động

def _drunk(facts):
    special = (facts.get('dac_biet') or '').lower()
    return any(word in special for word in ('rượu', 'bia', 'nhậu', 'say'))


def _accident(case, today):
    facts, who = case.facts, case.person
    level, road = facts.get('suy_giam'), facts.get('tren_duong')
    lead = ''
    if _drunk(facts):
        lead = (f'Có thể được, vì Điều 40 {SAFETY} không nêu rượu bia trong các lý do bị loại, '
                'nhưng cơ quan bảo hiểm sẽ xét theo hồ sơ tai nạn. ')
    if facts.get('viec_rieng'):
        return (f'Không, vì {who} bị nạn khi làm việc riêng, không phải lúc làm việc. Theo khoản 1 Điều 45 {SAFETY}, quỹ chỉ trả cho tai nạn ở nơi làm việc '
                'trong giờ làm, khi làm việc công ty giao, hoặc trên đường đi làm và về nhà. Tiền khám chữa thì dùng thẻ bảo hiểm y tế.')
    if level is None:
        if not road:
            return None
        lead = lead or 'Có, nếu đi theo tuyến đường và thời gian hợp lý. '
        return (f'{lead}Theo khoản 1 Điều 45 {SAFETY}, tai nạn trên đường đi làm hoặc về nhà cũng được tính, khi suy giảm từ 5% khả năng lao động. '
                f'{_first(who)} báo ngay cho công ty và giữ giấy tờ về vụ tai nạn nhé.')
    if level < 5:
        return (f'Không, vì suy giảm {level}% là chưa đủ mức. Theo Điều 45 {SAFETY}, phải suy giảm từ 5% khả năng lao động trở lên thì mới có trợ cấp. '
                'Công ty vẫn phải trả tiền chữa trị và đủ lương những ngày nghỉ điều trị.')
    full = 30 if level > 80 else 1.5 + max(level - 10, 0) * 0.4
    if facts.get('ben_tra') == 'cong_ty' and road:
        return (f'Công ty phải trợ cấp cho {who} ít nhất {_wages(facts, full * 0.4)}, nếu tai nạn do người khác gây ra hoặc không xác định được người gây ra. '
                f'Theo khoản 2 Điều 39 {SAFETY}, tai nạn trên đường đi làm như vậy thì công ty trả bằng mức trợ cấp tại khoản 5 Điều 38, tức ít nhất 40% của {_num(full)} tháng lương.')
    if facts.get('ben_tra') == 'cong_ty':
        return _company_pays(facts, who, level, full)
    months, pay = _paid(facts, today), facts.get('luong')
    base = _fund_level(case.happened)
    if base is None:
        # Mức lương cơ sở trước tháng 7/2024 không có trong kho.
        return None
    by_years = 0.5 + 0.3 * max((months or 0) // 12 - 1, 0)
    if level <= 30:
        fund, extra, each, article = (5 + (level - 5) * 0.5) * base, by_years * (pay or 0), ' một lần', 'Điều 48'
    else:
        fund, extra, each, article = (30 + (level - 31) * 2) / 100 * base, by_years / 100 * (pay or 0), ' mỗi tháng', 'Điều 49'
    part = full * 0.4
    law, only_fund = SAFETY if not lead else 'Luật này', facts.get('ben_tra') == 'quy'
    if not (months and pay):
        missing = ' và '.join(filter(None, ['' if months else 'đã đóng bảo hiểm được bao nhiêu năm', '' if pay else 'lương đóng bảo hiểm khoảng bao nhiêu']))
        rule = 'từ 5% đến 30% được trợ cấp một lần' if level <= 30 else 'từ 31% trở lên được trợ cấp hằng tháng'
        company = '' if road or only_fund else f' {_company_part(facts, who, full)}, theo Điều 38 Luật này.'
        return (f'{lead}Quỹ bảo hiểm trả {who}{each}, ít nhất {vnd(fund)}, chưa kể phần tính theo số năm đóng. '
                f'Theo {article} {law}, suy giảm {rule}.{company} Để tính đủ, {who} {missing}?')
    if only_fund:
        return (f'{lead}Quỹ bảo hiểm trả {who} {vnd(fund + extra)}{each}. Theo {article} {law}, trong đó {vnd(fund)} tính theo mức suy giảm {level}% '
                f'và {vnd(extra)} tính theo {_span(months)} đóng bảo hiểm.')
    if 'tong' in case.asks and level <= 30 and not road and not lead:
        own = facts.get('luong_boi_thuong') or pay
        share = part if facts.get('loi_minh') else full
        clause = 'khoản 5' if facts.get('loi_minh') else 'khoản 4'
        fault = 'lỗi hoàn toàn' if facts.get('loi_minh') else 'lỗi không hoàn toàn'
        sure = '' if facts.keys() & {'loi_minh', 'loi_mot_phan'} else f', nếu {fault} do {who}'
        same = '' if facts.get('luong_boi_thuong') else f', coi như lương 6 tháng trước tai nạn cũng là {vnd(pay)}'
        return (f'Cộng lại {who} được ít nhất {vnd(fund + extra + share * own)}{sure}, gồm quỹ bảo hiểm trả {vnd(fund + extra)} và công ty trả ít nhất {vnd(share * own)}. '
                f'Theo {article} {law}, quỹ tính theo mức suy giảm {level}% và {_span(months)} đóng bảo hiểm. '
                f'Theo {clause} Điều 38 Luật này, {fault} do người lao động thì công ty trả ít nhất {_num(share)} tháng lương{same}.')
    money = f'{"Quỹ" if lead else f"{_first(who)} được hai khoản. Quỹ"} bảo hiểm trả {vnd(fund + extra)}{each}.'
    if road:
        money = money if lead else f'Quỹ bảo hiểm trả {who} {vnd(fund + extra)}{each}.'
        company, rules = f'Công ty trả thêm ít nhất {_wages(facts, part)} nếu tai nạn do người khác gây ra hoặc không xác định được người gây ra', f'{article} và khoản 2 Điều 39'
    else:
        company = _company_part(facts, who, full)
        rules = f'{article} và ' + ('khoản 5 ' if facts.get('loi_minh') else 'khoản 4 ' if facts.get('loi_mot_phan') else '') + 'Điều 38'
    return (f'{lead}{money} {company}. Theo {rules} {law}, quỹ tính theo mức suy giảm và số năm đóng, '
            'công ty tính theo lương bình quân 6 tháng trước tai nạn.')


def _wages(facts, count):
    """Tiền công ty trả tính trên lương bình quân 6 tháng trước tai nạn (Điều 5 Thông tư 28/2021), không phải lương đóng quỹ."""
    own, paid = facts.get('luong_boi_thuong'), facts.get('luong')
    if own:
        return vnd(count * own)
    return f'{_num(count)} tháng lương' + (f', tức {vnd(count * paid)} nếu lương bình quân 6 tháng trước tai nạn cũng là {vnd(paid)}' if paid else '')


def _company_part(facts, who, full):
    if facts.get('loi_minh'):
        return f'Công ty trả ít nhất {_wages(facts, full * 0.4)}, vì lỗi hoàn toàn do {who}'
    if facts.get('loi_mot_phan'):
        return f'Công ty trả ít nhất {_wages(facts, full)}, vì lỗi không hoàn toàn do {who}'
    own = facts.get('luong_boi_thuong') or facts.get('luong')
    less = vnd(full * 0.4 * own) if own else f'{_num(full * 0.4)} tháng lương'
    return f'Công ty trả ít nhất {_wages(facts, full)}; lỗi hoàn toàn do {who} thì còn ít nhất {less}'


def _company_pays(facts, who, level, full):
    """Phần công ty phải trả (khoản 4 và khoản 5 Điều 38), không gồm tiền quỹ."""
    mine = facts.get('loi_minh')
    ask = '' if facts.get('luong_boi_thuong') or facts.get('luong') else f' Lương bình quân 6 tháng trước tai nạn của {who} khoảng bao nhiêu?'
    if mine:
        return (f'Công ty phải trợ cấp cho {who} ít nhất {_wages(facts, full * 0.4)}. Theo khoản 5 Điều 38 {SAFETY}, lỗi hoàn toàn do người lao động '
                f'thì công ty trả ít nhất 40% của mức bồi thường, mà suy giảm {level}% thì mức bồi thường là {_num(full)} tháng lương.{ask}')
    own = facts.get('luong_boi_thuong') or facts.get('luong')
    other = '' if facts.get('loi_mot_phan') else f' Nếu lỗi hoàn toàn do {who} thì ít nhất {vnd(full * own * 0.4) if own else f"{_num(full * 0.4)} tháng lương"}.'
    return (f'Công ty phải bồi thường cho {who} ít nhất {_wages(facts, full)}. Theo khoản 4 Điều 38 {SAFETY}, suy giảm {level}% mà lỗi không hoàn toàn '
            f'do người lao động thì được ít nhất {_num(full)} tháng lương.{other}{ask}')


# ---------------------------------------------------------------- rút một lần

_KEEP_PAYING = re.compile(r'\b(?:giữ lại|để lại|đóng (?:tiếp|thêm|nốt)|còn thiếu|không rút|chưa rút)\b', re.I)


def _lump_sum(case, today):
    facts, who = case.facts, case.person
    months, pay = _paid(facts, today), facts.get('luong')
    article = 'Điều 102' if facts.get('loai_dong') == 'tu_nguyen' else 'Điều 70'
    rule = f'Theo khoản 1 {article} {BHXH}'
    ages = [_old_enough(sex, facts, today) for sex in ([facts['gioi']] if facts.get('gioi') else ['nam', 'nữ'])]
    old = all(age and age.ready for age in ages)
    if months is None and not facts.get('dong_tu'):
        return None
    start = facts.get('dong_tu')
    if start and (int(start[:4]), int(start[5:7] or 12) if len(start) >= 7 else 12) >= (2025, 7) and not old:
        return (f'Không, vì {who} bắt đầu đóng sau khi luật mới có hiệu lực. {rule}, nghỉ đủ 12 tháng mà rút thì chỉ dành cho người đã đóng trước ngày 01/7/2025. '
                f'Thời gian đã đóng vẫn được giữ lại để {who} đóng tiếp sau này.')
    if months >= 240:
        return (f'Không, vì {who} đã đóng {_span(months)}. {rule}, nghỉ đủ 12 tháng mà rút thì phải đóng dưới 20 năm, trừ khi ra nước ngoài định cư '
                f'hoặc mắc bệnh nặng. {_first(who)} chờ đủ tuổi thì có lương hưu hằng tháng.')
    if old and months >= 180:
        return (f'{_first(who)} đủ tuổi và đã đóng {_span(months)} nên được hưởng lương hưu hằng tháng. {rule}, đủ tuổi thì chỉ người đóng dưới 15 năm mới rút một lần.')
    left = facts.get('nghi_viec_thang')
    quit_ = _point(facts.get('nghi_viec') or facts.get('dong_den'))
    if left is None and quit_ is not None:
        left = today.year * 12 + today.month - 1 - quit_
    count, before_years = _once_months(facts, months, today) if months >= 12 else (None, 0)
    if old:
        rule = f'Theo điểm a khoản 1 {article} {BHXH}'
    condition = ('đủ tuổi nghỉ hưu mà đóng chưa đủ 15 năm thì được rút' if old else
                 'người đóng trước ngày 01/7/2025, chưa đủ 20 năm, nghỉ đủ 12 tháng không đóng thì được rút')
    ready = old or left is not None and left >= 12
    each = '2 tháng lương bình quân cho mỗi năm đóng' + (' từ 2014, 1,5 tháng cho mỗi năm trước đó' if before_years else '')
    if pay and count:
        amount = f'khoảng {vnd(pay * count)}'
    elif count:
        amount = f'{_num(count)} tháng lương bình quân'
    else:
        amount = 'tối đa 2 tháng lương bình quân'
    if left is not None and not ready:
        return (f'Chưa, {who} mới nghỉ {left} tháng. {rule}, {condition}. Khi đó {who} được {amount}, tức {each}.')
    if case.asks[0] == 'nen' and not old and months < 240:
        short = 180 - months
        why = (f'chỉ cần đóng thêm {_span(short)} là đủ 15 năm' if 0 < short <= 60 else f'đóng thêm {_span(short)} thì đủ 15 năm' if short > 0 else
               'đã đủ 15 năm')
        return (f'Nên giữ lại nếu {who} chưa quá cần tiền, vì {why} để có lương hưu khi đủ tuổi. Theo khoản 1 Điều 64 {BHXH}, đóng đủ 15 năm là mức tối thiểu. '
                f'Rút bây giờ thì được {amount}{"" if ready else ", nếu đã nghỉ đủ 12 tháng"}, theo Điều 70 Luật này, nhưng {_span(months)} đã đóng không còn được tính nữa.')
    lead = 'Có, ' if case.asks[0] == 'dieu_kien' else ''
    say = f'{who} được {amount}' + ('' if ready else ', nếu đã nghỉ đủ 12 tháng không đóng')
    if old and _KEEP_PAYING.search(case.question):
        short = 180 - months
        keep = (f'Giữ lại thì {who} còn thiếu {_span(short) if short < 12 else f"{short} tháng"} mới đủ 15 năm để có lương hưu'
                + (f', được đóng một lần cho đủ theo khoản 1 Điều 7 {VOLUNTARY_RULES}' if short <= 60 else ''))
        clause = 'khoản 2' if article == 'Điều 102' else 'khoản 3'
        return f'{lead + say if lead else _first(say)}. {rule} và {clause} Điều này, {condition}, mức rút là {each}. {keep}.'
    tail = (f'Lương đóng bảo hiểm của {who} khoảng bao nhiêu?' if not pay else
            f'Rút rồi thì {_span(months)} này không còn được tính lương hưu, {who} cân nhắc nhé.')
    return f'{lead + say if lead else _first(say)}. {rule} và khoản {2 if article == "Điều 102" else 3} Điều này, {condition}, mức rút là {each}. {tail}'


# ---------------------------------------------------------------- tử tuất

def _names(people):
    return ' và '.join(filter(None, [', '.join(people[:-1]), people[-1]]))


def _couple(one, other):
    """Bố và mẹ, ông và bà của cùng một người là vợ chồng của nhau."""
    kinds = ({'bố', 'ba', 'cha', 'mẹ', 'má'}, {'ông', 'bà'})
    (first, *rest), (second, *same) = one.split(), other.split()
    return first != second and rest == same and any(first in kind and second in kind for kind in kinds)


def _who_gets_monthly(case, today):
    """Chia thân nhân đã kể thành người được tuất hằng tháng, lý do của người không được, và người còn phải hỏi tuổi."""
    yes, no, unsure = [], [], []
    for person in case.facts.get('than_nhan') or ():
        name, age = person['nguoi'], person.get('tuoi')
        spouse = person.get('quan_he') == 'vo_chong' or _couple(name, case.person)
        if person.get('quan_he') == 'con':
            if age is None:
                unsure.append(name)
                continue
            if sum(other['nguoi'] == name for other in case.facts['than_nhan']) > 1:
                name = f'{name} {age} tuổi'
            if age < 18:
                yes.append((name, 'con chưa đủ 18 tuổi', bool(person.get('khong_ai_nuoi'))))
            else:
                no.append(f'{name} đã đủ 18 tuổi nên không được, trừ khi suy giảm khả năng lao động từ 81%')
            continue
        income, enough = person.get('thu_nhap'), _reference(case.happened)
        if person.get('bang_tham_chieu'):
            no.append(f'{name} có lương hưu bằng mức tham chiếu {vnd(enough)} nên không được, vì phải thấp hơn mức đó, theo khoản 3 Điều 86 Luật này')
            continue
        if person.get('di_lam') or income and income >= enough:
            no.append(f'{name} đang {"đi làm có lương" if person.get("di_lam") else f"có lương hưu hoặc trợ cấp từ {vnd(enough)} trở lên"} nên không được, theo khoản 3 Điều 86 Luật này')
            continue
        if person.get('co_thu_nhap') and not income:
            unsure.append(name)
            continue
        reached = _old_enough(person['gioi'], person, today) if person.get('gioi') else None
        if not reached or reached.ready is None:
            unsure.append(name)
            continue
        if reached.ready:
            small = f', lương hưu {vnd(income)} thấp hơn mức tham chiếu {vnd(enough)},' if income else ''
            yes.append((name, f'vợ, chồng đủ tuổi nghỉ hưu{small}' + ('' if small else ' mà không có lương') if spouse else
                        f'cha mẹ đủ tuổi nghỉ hưu{small} mà người mất phải nuôi dưỡng', bool(person.get('khong_ai_nuoi'))))
        else:
            no.append(f'{name} chưa đủ tuổi nghỉ hưu nên chưa được, trừ khi suy giảm khả năng lao động từ 81%')
    return yes, no, unsure


_OPEN_QUESTION = re.compile(r'\b(?:ai|những ai|mấy|bao nhiêu|nào|tính lại)\b', re.I)


def _nobody_monthly(no):
    reasons = '; '.join(no).replace(', theo khoản 3 Điều 86 Luật này', '')
    return (f'Không, {reasons}. Theo khoản 2 và khoản 3 Điều 86 {BHXH}, chỉ vợ, chồng, cha mẹ đủ tuổi nghỉ hưu mà không có lương '
            f'và con dưới 18 tuổi mới có tuất hằng tháng. Gia đình vẫn được trợ cấp tuất một lần.')


def _death(case, today):
    """``case.person`` là người đã mất."""
    facts = case.facts
    if facts.get('hoi_ai') and facts.get('than_nhan'):
        # Hỏi riêng một hai người thì chỉ nói về họ; người khác vẫn còn trong hồ sơ.
        picked = [item for item in facts['than_nhan'] if any(item['nguoi'].lower() == name.lower() for name in facts['hoi_ai'])]
        case = replace(case, facts={**facts, 'than_nhan': picked}) if picked else case
        facts = case.facts
    # Người hỏi không thể là người đã mất.
    who = 'người mất' if case.person == 'bạn' else case.person
    # Câu viết lại kể cả hoàn cảnh; điều đang hỏi nằm ở câu cuối.
    asked = _SENTENCE.split(case.question.strip())[-1]
    retired, voluntary = facts.get('da_huu'), facts.get('loai_dong') == 'tu_nguyen'
    months = None if retired else _paid(facts, today)
    # Đóng tự nguyện chưa đủ một năm thì tuất một lần tính theo số tiền đã đóng: để đường tra luật nói.
    if voluntary and months is not None and months < 12:
        return None
    level = _reference(case.happened)
    funeral, each = vnd(10 * level), vnd(REFERENCE_LEVEL * 0.5)
    if not retired and months is None:
        if facts.keys() - {'gioi', 'loai_dong', 'than_nhan', 'luong'} or 'tuat_mot_lan' in case.asks:
            return None
        yes, no, unsure = _who_gets_monthly(case, today)
        if no and not yes and not unsure:
            return _nobody_monthly(no)
        return (f'Còn tùy {who} đã đóng bao lâu. Theo Điều 85 và Điều 86 {BHXH}, đóng bắt buộc đủ 12 tháng thì người lo mai táng được nhận {funeral}, '
                f'đủ 15 năm hoặc đang nhận lương hưu thì thân nhân đủ điều kiện còn được {each} mỗi tháng. {_first(who)} đã đóng bảo hiểm được bao nhiêu năm?')
    least, article = (60, 'Điều 109') if voluntary else (12, 'Điều 85')
    buried = retired or months >= least
    monthly = not voluntary and (retired or months >= 180)
    main = next((item for item in case.asks if item in ('mai_tang', 'tuat_thang', 'tuat_mot_lan')), case.asks[0])
    if main == 'mai_tang' and {'tuat_thang', 'tuat_mot_lan'} & set(case.asks):
        main = 'ca_hai'
    if main in ('tien', 'dieu_kien') and re.search('mai táng', asked, re.I) and not re.search(r'tuất|thân nhân', asked, re.I):
        main = 'mai_tang'
    if main in ('tien', 'dieu_kien', 'khi_nao') and re.search('tuất hằng tháng', asked, re.I) and not re.search('mai táng|khoản nào', asked, re.I):
        main = 'tuat_thang'
    if main in ('tien', 'dieu_kien') and re.search('tuất một lần', asked, re.I):
        main = 'tuat_mot_lan'
    # Kể ra từng người rồi hỏi "ai được, có được không" là hỏi tuất hằng tháng.
    if main == 'dieu_kien' and facts.get('than_nhan') and monthly and not re.search('mai táng|khoản nào', asked, re.I):
        main = 'tuat_thang'
    file_ = 'Gia đình nộp hồ sơ trong 90 ngày kể từ ngày mất nhé.'
    burier = next((item['nguoi'] for item in facts.get('than_nhan') or () if item.get('lo_mai_tang')), 'người lo mai táng')
    if main == 'mai_tang':
        if not buried:
            return (f'Chưa, {who} mới đóng {_span(months)}. Theo khoản 1 {article} {BHXH}, người {"đóng tự nguyện" if voluntary else "đóng bắt buộc"} '
                    f'phải đóng đủ {least} tháng thì mới có trợ cấp mai táng, trừ khi mất do tai nạn lao động. Gia đình vẫn được tuất một lần.')
        yes_no = 'dieu_kien' in case.asks or re.search(r'\bkhông\s*\?*$', asked)
        return (f'{f"Có, {burier}" if yes_no else _first(burier)} được nhận một lần {funeral}. '
                f'Theo khoản 2 {article} {BHXH}, mức này bằng 10 lần mức tham chiếu {vnd(level)}. {file_}')
    if main == 'tuat_mot_lan' or not monthly:
        return _death_once(case, today, main, months, buried, funeral, article)
    yes, no, unsure = _who_gets_monthly(case, today)
    if not facts.get('than_nhan') and main == 'tuat_thang':
        return (f'Mỗi thân nhân đủ điều kiện được {each} mỗi tháng. Theo Điều 86 và khoản 1 Điều 87 {BHXH}, đó là con dưới 18 tuổi, '
                'hoặc vợ, chồng, cha mẹ đủ tuổi nghỉ hưu mà không có lương. Nhà mình có ai như vậy không?')
    if not facts.get('than_nhan'):
        return (f'Gia đình được hai khoản. Người lo mai táng nhận {funeral} một lần, mỗi thân nhân đủ điều kiện nhận {each} mỗi tháng. '
                f'Theo Điều 85, Điều 86 và Điều 87 {BHXH}, thân nhân là con dưới 18 tuổi, hoặc vợ, chồng, cha mẹ đủ tuổi nghỉ hưu mà không có lương. '
                'Nhà mình có ai như vậy không?')
    people = facts['than_nhan']
    if unsure and not yes:
        person = next(item for item in people if item['nguoi'] == unsure[0])
        if person.get('co_thu_nhap'):
            return (f'Còn tùy mức lương hưu của {unsure[0]}. Theo khoản 3 Điều 86 {BHXH}, lương hưu hoặc trợ cấp hằng tháng từ {vnd(level)} trở lên thì không được tuất hằng tháng, '
                    f'dưới mức đó thì vẫn được {each} mỗi tháng nếu đủ tuổi nghỉ hưu. {_first(unsure[0])} nhận mỗi tháng bao nhiêu?')
        return None
    if not yes:
        return _nobody_monthly(no)
    raised = [alone for *_, alone in yes]
    names, why = _names([name for name, *_ in yes]), _names(list(dict.fromkeys(why for _, why, _ in yes)))
    if 'nen' in case.asks and facts.get('luong') and months and not unsure:
        once = facts['luong'] * max(_once_months(facts, months, today)[0], 3)
        a_month = REFERENCE_LEVEL * 0.5 * min(len(yes), 4)
        return (f'Nhận từ {_span(round(once / a_month))} trở lên thì tuất hằng tháng lợi hơn. {_first(names)} {"cả thảy " if len(yes) > 1 else ""}được {vnd(a_month)} mỗi tháng, '
                f'còn lấy một lần thì cả nhà được {vnd(once)}. Theo điểm c khoản 2 Điều 88 {BHXH}, đủ điều kiện hằng tháng vẫn được chọn lấy một lần. '
                'Hằng tháng còn được tăng khi Nhà nước nâng mức tham chiếu, gia đình cân nhắc nhé.')
    dead = _point(case.happened)
    since = f', từ tháng {_month(dead + 1)}' if dead else ', từ tháng liền sau tháng mất' if 'khi_nao' in case.asks else ''
    share, amount = ('70%', vnd(REFERENCE_LEVEL * 0.7)) if all(raised) else ('50%', each)
    if any(raised) and not all(raised):
        say = _names([f'{name} được {vnd(REFERENCE_LEVEL * (0.7 if alone else 0.5))}' for name, _, alone in yes]) + f' mỗi tháng{since}'
    elif len(yes) > 4:
        say = (f'tối đa 4 người được nhận, mỗi người {amount} mỗi tháng{since}, cả thảy {vnd(REFERENCE_LEVEL * (0.7 if all(raised) else 0.5) * 4)}, '
               f'dù nhà có {len(yes)} người đủ điều kiện')
    else:
        say = f'{names} {"mỗi người " if len(yes) > 1 else ""}được {amount} mỗi tháng{since}'
        if len(yes) > 1 and case.asks[0] != 'khi_nao':
            say += f', cả thảy {vnd(REFERENCE_LEVEL * (0.7 if all(raised) else 0.5) * len(yes))}'
    clause = 'khoản 1, khoản 2' if len(yes) > 4 else 'khoản 1'
    # Chỉ kể một người thân thì chưa biết người đó còn ai nuôi hay không.
    more = f', không có ai nuôi dưỡng thì được {vnd(REFERENCE_LEVEL * 0.7)}' if len(people) == 1 and not any(raised) and not people[0].get('co_nguoi_nuoi') else ''
    last = f'{_first(unsure[0])} bao nhiêu tuổi và có lương không?' if unsure else file_
    if buried and main != 'tuat_thang':
        law = (f'Theo Điều 85 và {clause} Điều 87 {BHXH}, tiền mai táng bằng 10 lần mức tham chiếu, còn {why} được tuất hằng tháng bằng {share}{more}.')
        lead = f'{_first(burier)} nhận {funeral} một lần{"" if burier.startswith("người lo") else " để lo mai táng"}, còn {say}.'
    else:
        law = f'Theo Điều 86 và {clause} Điều 87 {BHXH}, {why} được tuất hằng tháng bằng {share} mức tham chiếu{more}.'
        alone = people[0] if len(people) == 1 and people[0].get('quan_he') != 'con' and not people[0].keys() & {'thu_nhap', 'khong_thu_nhap', 'co_thu_nhap'} else None
        lead = f'{_first(say)}.' if 'dieu_kien' not in case.asks or _OPEN_QUESTION.search(asked) else (
            f'Có, nếu {names} không có lương hưu hay thu nhập từ {vnd(level)} trở lên thì {say}.' if alone else f'Có, {say}.')
    left = f' {_first("; ".join(no))}.' if no else ''
    return f'{lead} {law}{left} {last}'


def _death_once(case, today, main, months, buried, funeral, article):
    facts, who, pay = case.facts, case.person, case.facts.get('luong')
    if article == 'Điều 109' and months is not None and months < 60:
        return (f'Gia đình được nhận tuất một lần bằng số tiền đã đóng. Theo điểm c khoản 2 Điều 110 {BHXH}, người đóng tự nguyện chưa đủ 60 tháng thì tính như vậy, '
                'và chưa có trợ cấp mai táng. Gia đình nộp hồ sơ trong 90 ngày kể từ ngày mất nhé.')
    if months is None:
        drawn = facts.get('huong_thang')
        if not drawn:
            return (f'Tuất một lần cao nhất bằng 48 tháng lương hưu, dành cho người mất trong 2 tháng đầu nhận lương hưu. Theo khoản 2 Điều 89 {BHXH}, '
                    f'từ tháng thứ ba cứ mỗi tháng đã nhận thì giảm nửa tháng, thấp nhất là 3 tháng lương hưu. {_first(who)} đã nhận lương hưu được bao lâu?')
        count, unit = max(48 - 0.5 * max(drawn - 2, 0), 3), 'tháng lương hưu'
        why = f'khoản 2 Điều 89 {BHXH}, đã nhận lương hưu {_span(drawn)} thì được {_num(count)} tháng lương hưu'
    else:
        (count, early), unit = _once_months(facts, months, today), 'tháng lương bình quân'
        count = max(count, 3)
        law = f'khoản 2 Điều 110 {BHXH}' if article == 'Điều 109' else f'khoản 1 Điều 89 {BHXH}'
        why = f'{law}, mỗi năm đóng được 2 tháng lương bình quân' + (', riêng năm trước 2014 được 1,5 tháng' if early else '')
    amount = vnd(pay * count) if pay else f'{_num(count)} {unit}'
    if article == 'Điều 85' and months is not None and months < 180 and (main == 'tuat_thang' or facts.get('than_nhan')):
        return (f'Không, vì {who} mới đóng {_span(months)}. Theo điểm a khoản 1 Điều 86 {BHXH}, phải đóng bắt buộc đủ 15 năm thì thân nhân mới có tuất hằng tháng. '
                f'Gia đình được nhận tuất một lần {amount}, theo khoản 1 Điều 89 Luật này.')
    if main == 'tuat_thang' and article == 'Điều 109':
        return (f'Không, người đóng tự nguyện không có tuất hằng tháng. Gia đình được nhận tuất một lần {amount}'
                f'{f", người lo mai táng nhận {funeral}" if buried else ""}. Theo {article} và {why}.')
    if main == 'tuat_mot_lan':
        return f'Gia đình được nhận một lần {amount}. Theo {why}. Gia đình nộp hồ sơ trong 90 ngày kể từ ngày mất nhé.'
    none = ('Người đóng tự nguyện không có tuất hằng tháng.' if article == 'Điều 109' else
            f'{_first(who)} đóng chưa đủ 15 năm nên gia đình không có tuất hằng tháng.')
    if not buried:
        return f'Gia đình được nhận tuất một lần {amount}. Theo {why}. {none}'
    return (f'Gia đình được hai khoản. Người lo mai táng nhận {funeral}, thân nhân nhận tuất một lần {amount}. '
            f'Theo {article} và {why}. {none}')


# ---------------------------------------------------------------- chung

def _before_the_law(case):
    """Chuyện xảy ra trước ngày luật trong kho có hiệu lực: không áp luật mới, chỉ nêu phần đếm được."""
    since = _IN_FORCE.get(case.topic)
    settled = case.facts.get('theo_luc_do') or 'đã rút' in (case.facts.get('dac_biet') or '')
    if not since or case.topic in ('huu_tri', 'mot_lan') and not settled:
        return None
    moment = case.happened or case.facts.get(_EVENT.get(case.topic, ''), '')
    if not moment:
        return None
    year, month = int(moment[:4]), int(moment[5:7]) if len(moment) >= 7 else 12
    if (year, month) >= since:
        return None
    counted = ''
    if case.topic == 'thai_san' and case.facts.get('gioi') != 'nam':
        months = _before_birth(case.facts)
        counted = f'Trong 12 tháng trước khi sinh, {case.person} đóng được {months} tháng. ' if months else ''
    return (f'Mình chưa kết luận được, vì chuyện năm {year} phải theo luật lúc đó, mà tài liệu của mình chưa có. {counted}'
            f'{"Gia đình" if case.topic == "tu_tuat" else _first(case.person)} mang {_PAPERS[case.topic]} đến cơ quan bảo hiểm xã hội để được trả lời chính thức nhé.')


_SHOP_OWNER = re.compile(r'chủ hộ|hộ kinh doanh', re.I)
_SHOP_STAFF = re.compile(r'làm thuê|làm công|nhân viên|người làm|làm (?:cho|ở|tại)', re.I)


def _contribution(case, today):
    facts, who = case.facts, case.person
    pay = facts.get('luong')
    # Trên 20 lần mức tham chiếu thì mỗi loại có trần riêng: để đường tra luật nói.
    voluntary = facts.get('loai_dong') == 'tu_nguyen'
    if not facts.get('ben_dong') and not pay or pay and pay > 20 * REFERENCE_LEVEL:
        return None
    if voluntary:
        return pay and (f'Mỗi tháng {who} đóng {vnd(pay * 0.22)}, chưa trừ phần nhà nước hỗ trợ. Theo khoản 1 Điều 36 {BHXH}, '
                        f'người đóng tự nguyện đóng 22% mức thu nhập mình chọn, ở đây là {vnd(pay)}.')
    company = facts.get('ben_dong') == 'cong_ty'
    if not company and _SHOP_OWNER.search(case.question) and not _SHOP_STAFF.search(case.question):
        return pay and pay >= REFERENCE_LEVEL and (f'Mỗi tháng {who} đóng {vnd(pay * 0.25)} tiền bảo hiểm xã hội bắt buộc. Theo điểm a khoản 4 Điều 33 {BHXH}, '
                                                   f'chủ hộ kinh doanh tự đóng 25% mức mình chọn, ở đây là {vnd(pay)}.') or None
    total, parts = (21.5, (17.5, 3, 1)) if company else (10.5, (8, 1.5, 1))
    each = [f'{vnd(pay * part / 100)}' if pay else f'{_num(part)}%' for part in parts]
    amount = f'{vnd(pay * total / 100)}, bằng {_num(total)}% lương đóng bảo hiểm' if pay else f'{_num(total)}% lương đóng bảo hiểm'
    lead = f'Mỗi tháng công ty đóng cho {who} {amount}.' if company else f'Mỗi tháng {who} bị trừ {amount}.'
    article = 'Điều 34' if company else 'Điều 33'
    return (f'{lead} Trong đó bảo hiểm xã hội {each[0]}, bảo hiểm y tế {each[1]}, bảo hiểm thất nghiệp {each[2]}. '
            f'Theo {article} {BHXH}, phần này {"công ty tự trả, không trừ vào lương" if company else "tính trên lương ghi để đóng bảo hiểm"}.')


@dataclass(frozen=True)
class _Cover:
    part: float  # Phần của mức hưởng mà quỹ trả, 0 là không trả.
    law: str
    kind: str    # Lượt khám thuộc trường hợp nào.


def _cover(facts, happened):
    """Quỹ trả bao nhiêu phần của mức hưởng (khoản 1, 4, 5 Điều 22 Luật; Điều 19 Nghị định 188), hoặc câu phải hỏi lại, hoặc None."""
    how, level, stay, before = (facts.get(name) for name in ('vien', 'cap_vien', 'dieu_tri', 'tuyen_cu'))
    if how == 'cap_cuu':
        return _Cover(1, f'khoản 5 Điều 22 {HEALTH}', 'cấp cứu')
    if how != 'tu_di':
        return _Cover(1, f'khoản 1 Điều 22 {HEALTH}', 'khám đúng nơi đăng ký hoặc có giấy chuyển')
    if facts.get('len_thang') == 'co':
        return _Cover(1, f'điểm a khoản 4 Điều 22 {HEALTH}', 'bệnh thuộc danh mục được lên thẳng')
    if level == 'ban_dau':
        return _Cover(1, f'điểm c khoản 4 Điều 22 {HEALTH}', 'tự đi khám ở cơ sở cấp ban đầu')
    if before == 'huyen' and level:
        return _Cover(1, f'điểm đ khoản 4 Điều 22 {HEALTH}', 'tự đi khám ở viện trước năm 2025 là tuyến huyện')
    if not level:
        return None
    name = 'cấp cơ bản' if level == 'co_ban' else 'cấp chuyên sâu'
    if not stay:
        return 'khám rồi về hay phải nằm viện'
    if stay == 'noi_tru':
        if level == 'co_ban':
            return _Cover(1, f'điểm d khoản 4 Điều 22 {HEALTH}', f'tự đi nằm viện {name}')
        return (_Cover(1, f'điểm h khoản 4 Điều 22 {HEALTH}', f'tự đi nằm viện {name} mà trước năm 2025 là tuyến tỉnh') if before == 'tinh' else
                _Cover(0.4, f'điểm g khoản 4 Điều 22 {HEALTH}', f'tự đi nằm viện {name}'))
    if not before:
        return 'khám ở viện trước năm 2025 là tuyến huyện, tuyến tỉnh hay tuyến trung ương'
    kind = f'tự đi khám ngoại trú ở viện {name} mà trước năm 2025 là tuyến {"tỉnh" if before == "tinh" else "trung ương"}'
    if level == 'chuyen_sau' and before == 'trung_uong':
        return _Cover(0, f'khoản 4 Điều 22 {HEALTH}', kind)
    # Lộ trình bắt đầu từ ngày 01/7/2026.
    part = 0 if happened and happened < ('2026-07' if len(happened) >= 7 else '2026') else 0.5
    return _Cover(part, f'khoản {4 if level == "chuyen_sau" else 3} Điều 19 {HEALTH_DECREE}', kind)


def _hospital_bill(case, today):
    """Phần quỹ bảo hiểm y tế trả và phần người bệnh tự trả."""
    facts, who = case.facts, case.person
    if case.other:
        return _two_bills(case)
    level, total, inside, outside = (facts.get(name) for name in ('muc_huong', 'tong_hoa_don', 'trong_pham_vi', 'ngoai_pham_vi'))
    cover = _cover(facts, case.happened)
    if cover is None or not level and isinstance(cover, _Cover) and cover.part:
        return None
    if isinstance(cover, str):
        return (f'Còn tùy lượt khám đó. Theo khoản 4 Điều 22 {HEALTH}, tự đi viện {"cấp cơ bản" if facts["cap_vien"] == "co_ban" else "cấp chuyên sâu"} không có giấy chuyển thì '
                f'nằm viện và khám rồi về được trả khác nhau, viện cũ tuyến nào cũng khác nhau. {_first(who)} {cover}?')
    whole = inside is None and outside is None and total is not None
    if inside is None and total is not None:
        inside = total - (outside or 0)
    if total is None and inside is not None and outside is not None:
        total = inside + outside
    if inside is not None and (inside < 0 or total is not None and inside + (outside or 0) > total):
        return f'{_MISMATCH}, vì hai phần trong và ngoài phạm vi bảo hiểm cộng lại lớn hơn cả hóa đơn. {_first(who)} xem lại các số này rồi nói lại giúp mình nhé.'
    if not cover.part:
        later = ', từ ngày 01/7/2026 mới bắt đầu trả 50% mức hưởng' if 'Nghị định' in cover.law else ', trường hợp này không nằm trong các mức được trả'
        own = f'{_first(who)} tự trả cả {vnd(total)}.' if total else f'{_first(who)} tự trả toàn bộ.'
        return f'Không, quỹ bảo hiểm y tế không trả cho lượt khám này. {own} Theo {cover.law}, {cover.kind} thì{later[1:]}.'
    share = level * cover.part
    law, why = cover.law, (f'{cover.kind} thì quỹ trả {_num(cover.part * 100)}% của mức hưởng {level}%, tức {_num(share)}% chi phí trong phạm vi' if cover.part < 1 else
                           f'{cover.kind} thì quỹ trả đủ mức thẻ {level}% chi phí trong phạm vi' if facts.get('vien') else f'thẻ mức {level}% thì quỹ trả {level}% chi phí trong phạm vi')
    small = 0.15 * _reference(case.happened)
    if cover.part == 1 and level < 100 and total is not None and total < small:
        share, law = 100, f'điểm b khoản 1 Điều 22 {HEALTH} và khoản 1 Điều 17 {HEALTH_DECREE}'
        why = f'chi phí một lần khám thấp hơn 15% mức lương cơ sở, tức {vnd(small)}, thì quỹ trả đủ'
    right = '' if facts.get('vien') else ', nếu đi khám đúng nơi đăng ký hoặc có giấy chuyển'
    if whole and share < 100:
        right = f'{right or ","}{" và" if right else " nếu"} cả hóa đơn nằm trong phạm vi bảo hiểm'
    if inside is None:
        return (f'{_first(who)} tự trả {_num(100 - share)}% chi phí trong phạm vi bảo hiểm, cộng toàn bộ phần ngoài phạm vi{right}. Theo {law}, {why}. '
                f'Chi phí trong phạm vi của {who} là bao nhiêu?')
    paid = inside * share / 100
    own = (total if total is not None else inside) - paid
    beyond = own - (inside - paid)
    fund, mine = f'quỹ bảo hiểm y tế trả {vnd(paid)}', f'{who} tự trả {vnd(own)}'
    pair = (mine, fund) if facts.get('ben_tra') == 'nguoi_benh' else (fund, mine)
    split = (f' Phần tự trả gồm {vnd(inside - paid)} trong phạm vi bảo hiểm và {vnd(beyond)} ngoài phạm vi.' if beyond and inside > paid else
             f' Phần tự trả là {vnd(beyond)} ngoài phạm vi bảo hiểm.' if beyond else '')
    return f'{_first(pair[0])}, {pair[1]}{right}. Theo {law}, {why}.{split}'


def _two_bills(case):
    """Vì sao hai người được trả khác nhau, và mỗi người được bao nhiêu."""
    told, paid = [], []
    for item in (case, case.other):
        cover, level = _cover(item.facts, item.happened), item.facts.get('muc_huong')
        if not isinstance(cover, _Cover) or not level or not item.facts.get('vien'):
            return None
        inside, total = item.facts.get('trong_pham_vi'), item.facts.get('tong_hoa_don')
        inside = total - item.facts.get('ngoai_pham_vi', 0) if inside is None and total else inside
        cost = total or inside
        small = 0.15 * _reference(item.happened)
        if cover.part == 1 and level < 100 and cost and cost < small:
            cover, level = _Cover(1, f'điểm b khoản 1 Điều 22 {HEALTH}', f'có chi phí một lần khám dưới {vnd(small)}'), 100
        told.append((item.person, cover, level * cover.part, level))
        paid.append(inside and inside * level * cover.part / 100)
    (one, first, share, level), (two, second, other, level_two) = told
    laws = ' '.join(f'Theo {cover.law}, {who} được trả {f"{_num(cover.part * 100)}% của mức thẻ {card}%, tức {_num(rate)}%" if cover.part < 1 else "đủ 100%" if card == 100 else f"đủ mức thẻ {card}%"} chi phí trong phạm vi.'
                    for who, cover, rate, card in told)
    if None not in paid and 'vi_sao' not in case.asks:
        (more, most), (less, least) = sorted(zip((one, two), paid), key=lambda item: -item[1])
        each = f'quỹ trả {more} {vnd(most)}, trả {less} {vnd(least)}'
        lead = (f'{_first(more)} được quỹ trả nhiều hơn {vnd(most - least)}, vì {each}.' if most > least else f'Hai người được quỹ trả bằng nhau, mỗi người {vnd(most)}.')
        return f'{lead} {laws}'
    if first.kind == second.kind:
        return f'Hai người được tính cùng một cách, chỉ khác mức hưởng trên thẻ. {laws}'
    return f'Vì {one} {first.kind}, còn {two} {second.kind}. {laws}'


def _impossible(case):
    """Số âm hoặc tỷ lệ quá 100% là nói nhầm: hỏi lại, không tính."""
    facts, who = case.facts, case.person
    wrong = facts.get('sai_so') or ''
    over = next((f'{facts[name]}%' for name in ('suy_giam', 'muc_huong') if facts.get(name, 0) > 100), None)
    if over:
        why = f'{over} là quá 100%'
    elif re.search(r'\bâm\b', wrong):
        why = f'{wrong} thì không thể có'
    else:
        return None
    return f'{_MISMATCH}, vì {why}. {_first(who)} xem lại con số này rồi nói lại giúp mình nhé.'


def _dismissed(case, today):
    """Bị cho nghỉ trái luật (khoản 1 và khoản 2 Điều 41 Bộ luật Lao động)."""
    who, pay = case.person, case.facts.get('luong')
    least = f'{vnd(2 * pay)}, tức 2 tháng lương' if pay else '2 tháng lương'
    if case.facts.get('khong_lam_lai'):
        return (f'Không quay lại làm thì {who} vẫn được trả thêm ít nhất {least}, cùng lương và bảo hiểm của những ngày không được làm. '
                f'Theo khoản 2 Điều 41 {LABOUR}, {who} còn được trợ cấp thôi việc. Khoản này là nửa tháng lương cho mỗi năm làm việc, '
                'trừ thời gian đã đóng bảo hiểm thất nghiệp, theo Điều 46 Bộ luật này.')
    return (f'Công ty cho nghỉ không có lý do đúng luật hoặc không báo trước thì phải nhận {who} trở lại và trả thêm ít nhất {least}. '
            f'Theo khoản 1 Điều 41 {LABOUR}, công ty còn phải trả lương, đóng bảo hiểm cho những ngày {who} không được làm, và trả thêm lương của những ngày '
            f'không báo trước. {_first(who)} yêu cầu công ty bằng văn bản, không được thì nhờ công đoàn hoặc khởi kiện ra Tòa án nhé.')


_SUMS = {'bi_duoi': _dismissed, 'vien_phi': _hospital_bill, 'luong_huu': _pension, 'binh_quan': _mixed_average, 'that_nghiep': _jobless, 'han_nop': _filing_deadline, 'nghi_om': _sick, 'cham_con': _child_care, 'thai_san': _maternity,
         'tai_nan': _accident, 'rut_mot_lan': _lump_sum, 'tu_tuat': _death, 'muc_dong': _contribution}


# Các bài tính được cho hai người cùng lúc.
_FOR_TWO = {'luong_huu', 'cham_con', 'vien_phi'}


_WHO_IN_GENERAL = re.compile(r'^(?:những )?(?:ai|người nào|đối tượng nào|thân nhân nào)\b', re.I)
_OWN_FAMILY = re.compile(r'\b(?:tôi|em|mình|tui|nhà|bố|ba|cha|mẹ|má|vợ|chồng|anh|chị|ông|bà)\b', re.I)


def case_answer(case, today: date) -> CaseAnswer | None:
    """Câu trả lời đã tính sẵn cho ``Understood``, hoặc ``None`` khi phải tra luật."""
    if case is None or case.kind != 'hoi':
        return None
    text = _impossible(case) or _before_the_law(case)
    before = text is not None
    if not before:
        rule = _SUMS.get(case.sum)
        # Tình tiết không có ô riêng có thể đổi kết quả (nhận con nuôi, tự ý bỏ việc...): để đường tra luật xét.
        special = case.facts.get('dac_biet') and not (case.sum == 'tai_nan' and _drunk(case.facts) or case.facts.get('viec_moi_sau')
                                                      or case.sum == 'bi_duoi' and not re.search('thai|thử việc|bầu|cắt giảm', case.facts['dac_biet'])
                                                      or case.facts.get('som_thang') and 'suy giảm' in case.facts['dac_biet'])
        two = case.other and case.sum not in _FOR_TWO or not case.other and ' và ' in case.person
        if rule is None or special or two:
            return None
        text = rule(case, today)
    if not before and case.sum == 'tu_tuat' and not case.facts and _WHO_IN_GENERAL.search(case.question) and not _OWN_FAMILY.search(case.question):
        return None  # Hỏi chung ai được hưởng thì điều luật có danh sách, không phải hỏi ngược.
    # Chưa biết gì về người mất thì phải hỏi lại, không để máy tự nghĩ ra ai được hưởng.
    own = before or case.sum == 'tu_tuat' or any(name not in ('gioi', 'dac_biet') for name in case.facts)
    return CaseAnswer(text, own, before or text.startswith(_MISMATCH)) if text else None


_BASIS = re.compile(r'\bTheo ((?:điểm \w+ )?(?:khoản \d+(?: và khoản \d+)? )?(Điều \d+))((?: và (?:khoản \d+ )?Điều \d+)?) (?=((?:Bộ luật|Luật) [^,.]*?số \d[\w/-]+))')
_SENTENCE = re.compile(r'(?<=[.?!])\s+(?=\S)')
_VERDICT = re.compile(r'(Có thể|Có, nếu|Có|Không|Chưa|Còn tùy)\b')


_REMINDER = re.compile(r'\bnhé\.$')


def follow_on(text, heard):
    """Nối vào cuộc trò chuyện: điều luật vừa nêu thì mở bằng "Cũng theo", câu đã hỏi lại rồi thì thôi."""
    if not heard:
        return text
    last = heard[-1]
    text = _BASIS.sub(lambda found: ('Cũng theo ' if found[4] in last and re.search(rf'{found[2]}\b', last) else 'Theo ')
                      + found[0][len('Theo '):], text, count=1)
    sentences = _SENTENCE.split(text)
    if len(sentences) > 2 and sentences[-1].endswith('?') and any(sentences[-1] in answer for answer in heard):
        sentences.pop()
    elif len(sentences) > 2 and _REMINDER.search(sentences[-1]) and sentences[-1] in ' '.join(heard):
        # Việc cần làm đã dặn rồi thì không dặn lại mỗi lượt.
        sentences.pop()
    return ' '.join(sentences)


def _against(answer, text):
    """Kết luận mở đầu trái với kết quả đã tính. Bản tính còn để ngỏ ("Có, nếu") thì lời đáp được nói Không, không được nói chắc là Có."""
    said, given = (found and found[1] for found in (_VERDICT.match(answer), _VERDICT.match(text)))
    no = ('Không', 'Chưa')
    if given in no:
        return said not in no
    if not said or not given or said == given:
        return False
    return not (said in no and given in ('Có, nếu', 'Có thể', 'Còn tùy'))


def _result(text, question):
    """Các con số kết quả: câu đầu tiên có số, bỏ số người hỏi đã nói."""
    known = {value for value, _ in figures(question)}
    for sentence in _SENTENCE.split(text):
        found = {(value, unit) for value, unit in figures(sentence) if value not in known}
        if found:
            return found
    return set()


_LAW_NAMED = re.compile(r'\bĐiều \d|\bsố \d+/')
_RESULT_LAW = re.compile(r'[Tt]heo ((?:điểm|khoản|Điều)[^.]*?số \d[\w/-]+)')
_VAGUE = re.compile(r'^Theo (?:quy định|luật|dữ kiện)[^,.]{0,40}, ')


def cited(answer, text):
    """Lời Gemini hỏi thêm điều bản tính không hỏi thì bỏ; quên căn cứ thì mang theo căn cứ của câu đã tính có chung con số kết quả."""
    sentences = _SENTENCE.split(answer.strip())
    if len(sentences) > 1 and sentences[-1].endswith('?') and not text.endswith('?'):
        answer = ' '.join(sentences[:-1])
    laws = [(figures(sentence), found[1]) for sentence in _SENTENCE.split(text) if (found := _RESULT_LAW.search(sentence))]
    first, *rest = _SENTENCE.split(answer.strip())
    if _LAW_NAMED.search(answer) or not laws or first.endswith('?'):
        return answer
    said = figures(first) or figures(answer)
    law = max(laws, key=lambda item: len(item[0] & said))[1]
    if not rest or rest[0].endswith('?'):
        return ' '.join([f"{first.rstrip('.')}, theo {law}.", *rest])
    reason = _VAGUE.sub('', rest[0])
    return ' '.join([first, f'Theo {law}, {reason[0].lower()}{reason[1:]}', *rest[1:]])


_DENIED = re.compile(r'không (?:được|đủ điều kiện) (?:hưởng|nhận)', re.I)


_KIND = re.compile(r'sinh đôi|sinh ba|sinh mổ|phẫu thuật|con thứ hai|hầm lò|nặng nhọc|tự nguyện|ung thư|dài ngày|hoàn toàn do', re.I)


_PAYERS = {'quy': re.compile(r'\bquỹ\b', re.I), 'cong_ty': re.compile(r'\bcông ty\b', re.I), 'minh': re.compile(r'\btự trả\b|\bphải trả thêm\b', re.I)}
_MONTH_NAMED = re.compile(r'\b\d{2}/\d{4}\b')


def _payers(text):
    """Khoản tiền nào do bên nào trả, đọc theo từng vế câu."""
    found = {}
    for sentence in _SENTENCE.split(text):
        who = set()
        for clause in re.split(r'[;,]\s|\bcòn\b|\bvà\b', sentence):
            # Vế sau không nhắc ai thì vẫn là người ở vế trước ("quỹ trả ... và thanh toán luôn ...").
            who = {name for name, word in _PAYERS.items() if word.search(clause)} or who
            for pair in figures(clause):
                if pair[1] == 'đồng' and len(who) == 1:
                    found.setdefault(pair, set()).update(who)
    return found


_OPEN = re.compile(r'(?:Còn tùy|Chưa kết luận được|Mình chưa kết luận được)\b')


def fits(answer, text, question, context):
    """Lời Gemini có dùng được không khi đã có kết quả tính sẵn ``text``.

    Nói lại kết quả thì mọi số phải nằm trong kết quả. Không nhắc kết quả thì đó là câu trả lời cho chuyện khác cùng chủ đề:
    số phải có trong luật và không được đưa ra một con số khác cho cùng loại kết quả.
    """
    if _against(answer, text) or not _LAW_NAMED.search(answer) or len(answer.split()) > max(len(text.split()) * 1.2 + 3, 75):
        return False
    # Bản tính còn để ngỏ thì lời đáp phải hỏi lại, không được tự chốt một số tiền.
    if _OPEN.match(text) and ({item for item in figures(answer) if item[1] == 'đồng'} - figures(text) - figures(question) or text.endswith('?') and not answer.endswith('?')):
        return False
    # Nói sang trường hợp khác ("vợ sinh đôi" thay cho "con thứ hai") thì số đúng mà lý do sai.
    if {item.lower() for item in _KIND.findall(answer)} - {item.lower() for item in _KIND.findall(f'{text} {question}')}:
        return False
    # Đúng số tiền mà nhầm bên trả, hoặc bỏ mất tháng bắt đầu, đều là trả lời sai.
    ours, theirs = _payers(text), _payers(answer)
    if any(not ours[pair] & theirs[pair] for pair in ours.keys() & theirs.keys()):
        return False
    if not set(_MONTH_NAMED.findall(_SENTENCE.split(text)[0])) <= set(_MONTH_NAMED.findall(answer)):
        return False
    result, said = _result(text, question), figures(answer)
    told = figures(question)
    # Khoản tiền ở câu kết quả phải có mặt, kể cả khi người hỏi vừa nhắc lại chính số đó.
    if not {item for item in figures(_SENTENCE.split(text)[0]) if item[1] == 'đồng'} <= said:
        return False
    # Số nào đi với điều luật nào thì phải giữ đúng cặp đó.
    for sentence in _SENTENCE.split(text):
        articles = re.findall(r'\bĐiều \d+', sentence)
        if articles and (figures(sentence) - told) & said and not any(re.search(rf'{article}\b', answer) for article in articles):
            return False
    if result <= said:
        # Giữ cách tính: bản tính nêu căn cứ có số thì câu nêu căn cứ của lời đáp cũng phải có số, không nói chung chung.
        why = next((figures(item) - told - result for item in _SENTENCE.split(text)[1:] if _RESULT_LAW.search(item)), set())
        reasons = set().union(*(figures(item) for item in _SENTENCE.split(answer) if _LAW_NAMED.search(item)))
        if why and not any(unit != 'đồng' for _, unit in reasons - told):
            return False
        # Nói lại thì đủ mọi khoản tiền: quỹ trả bao nhiêu, công ty trả bao nhiêu; và không tự thêm điều bị từ chối.
        return not (_DENIED.search(answer) and not _DENIED.search(text)) and {item for item in figures(text) if item[1] == 'đồng'} <= said and not strange_numbers(answer, [text, question])
    # Nói chưa hoặc không thì phải nói thiếu bao nhiêu, quá hạn bao nhiêu.
    if text.startswith(('Không', 'Chưa')) and result:
        return False
    # Nhắc một phần của bản tính mà bỏ kết quả là nói thiếu, không phải chuyện khác.
    if (figures(text) - told) & said or any(unit == 'đồng' for _, unit in result) or strange_numbers(answer, [context, question]):
        return False
    units, known = {unit for _, unit in result}, figures(text) | figures(question)
    return not any(unit in units and (value, unit) not in known for value, unit in figures(_SENTENCE.split(answer)[0]))
