"""Các phép tính theo luật, viết sẵn trần, sàn và cách làm tròn. ``evaluate`` tính một biểu thức chỉ gồm số, bốn phép tính và các hàm này.

Tiền tính bằng đồng, thời gian đóng tính bằng tháng. Đầu vào sai điều kiện thì báo ``ValueError`` để bên gọi xét lại.
"""
import ast
import inspect
import operator
import re
import unicodedata
from datetime import date, timedelta

from money import OLD_REFERENCE_LEVEL, REFERENCE_LEVEL
from wage_regions import wage_region

# Khoản 1 Điều 3 Nghị định 293/2025/NĐ-CP: lương tối thiểu tháng theo vùng.
REGION_PAY = {1: 5_310_000, 2: 4_730_000, 3: 4_140_000, 4: 3_700_000}


def _sex(value):
    value = str(value).lower()
    if value not in ('nam', 'nu', 'nữ'):
        raise ValueError(f'giới tính phải là "nam" hoặc "nu", không phải {value}')
    return 'nam' if value == 'nam' else 'nu'


def _yes(value):
    return value in (1, True) or str(value).lower() in ('co', 'có')


def years_counted(months):
    """Lẻ 1 đến 6 tháng là nửa năm, 7 đến 11 tháng là một năm."""
    years, rest = divmod(round(months), 12)
    return years + (0 if not rest else 0.5 if rest <= 6 else 1)


def pension_rate(sex, months, early=0):
    years, sex = years_counted(months), _sex(sex)
    if months < 180:
        raise ValueError('đóng chưa đủ 15 năm thì không có lương hưu')
    rate = min(45 + (years - 15) * 2, 75) if sex == 'nu' else min(45 + (years - 20) * 2, 75) if years >= 20 else 40 + (years - 15)
    whole, rest = divmod(early, 12)
    return rate - whole * 2 - (1 if rest >= 6 else 0)


def pension(sex, months, average, early=0):
    return average * pension_rate(sex, months, early) / 100


def beyond_the_top(sex, until_age, after_age, average):
    """Điều 68: năm vượt tính đến tuổi nghỉ hưu được nửa tháng, năm đóng thêm sau tuổi đó được 2 tháng."""
    top = 420 if _sex(sex) == 'nam' else 360
    before = max(until_age - top, 0)
    after = max(until_age + after_age - top, 0) - before
    return (years_counted(before) * 0.5 + years_counted(after) * 2) * average


def _months_of_pay(before_2014, since_2014):
    if not since_2014:
        return years_counted(before_2014) * 1.5
    return before_2014 // 12 * 1.5 + years_counted(since_2014 + before_2014 % 12) * 2


def withdraw(before_2014, since_2014, average):
    if before_2014 + since_2014 < 12:
        return min(0.22 * (before_2014 + since_2014), 2) * average
    return _months_of_pay(before_2014, since_2014) * average


def moving_abroad(before_2014, since_2014, received, pension_now):
    return max(_months_of_pay(before_2014, since_2014) - 0.5 * received, 3) * pension_now


def survivors_once(before_2014, since_2014, average):
    return max(_months_of_pay(before_2014, since_2014), 3) * average


def survivors_of_pensioner(month, pay):
    return max(48 - 0.5 * max(month - 2, 0), 3) * pay


def severance(pay, worked, insured, settled=0):
    if worked < 12:
        raise ValueError('làm chưa đủ 12 tháng thì không có trợ cấp')
    return years_counted(max(worked - insured - settled, 0)) * 0.5 * pay


def job_loss(pay, worked, insured, settled=0):
    if worked < 12:
        raise ValueError('làm chưa đủ 12 tháng thì không có trợ cấp')
    return max(years_counted(max(worked - insured - settled, 0)), 2) * pay


def severance_left(pay, months):
    """Đã trừ sẵn thời gian đóng thất nghiệp, còn ``months`` tháng để tính."""
    return years_counted(months) * 0.5 * pay


def job_loss_left(pay, months):
    return max(years_counted(months), 2) * pay


def months_kept(paid, taken):
    """Khoản 6 Điều 8 Nghị định 374/2025/NĐ-CP: mỗi tháng đã nhận trợ cấp trừ 12 tháng đóng."""
    if taken > 12 or 12 * taken > paid:
        raise ValueError('cách gọi: thang_bao_luu(tháng đóng đã xét, số tháng trợ cấp ĐÃ NHẬN)')
    return paid - 12 * taken


def jobless_monthly(average, region):
    return min(average * 0.6, 5 * REGION_PAY[region])


def jobless_months(months):
    return 0 if months < 12 else min(3 + max(int(months) - 36, 0) // 12, 12)


def employee_social(pay, level):
    return 0.08 * min(pay, 20 * level)


def employee_all(pay, level, region):
    return 0.095 * min(pay, 20 * level) + 0.01 * min(pay, 20 * REGION_PAY[region])


def employee_health(pay, level):
    return 0.015 * min(pay, 20 * level)


def employee_jobless(pay, region):
    return 0.01 * min(pay, 20 * REGION_PAY[region])


def late_days(period, until):
    """Kỳ tháng: tính từ sau ngày cuối tháng kế tiếp, kể cả ngày nộp."""
    month = _month(period) + 2
    due = date(month // 12, month % 12 + 1, 1) - timedelta(days=1)
    return max(0, (date.fromisoformat(until) - due).days)


def late_payment(owed, late):
    """Khoản 1 Điều 40 Luật Bảo hiểm xã hội: 0,03% mỗi ngày trên số tiền chậm đóng."""
    return owed * 3 * late / 10_000


def employer_all(pay, level, region):
    return 0.205 * min(pay, 20 * level) + 0.01 * min(pay, 20 * REGION_PAY[region])


def household_health(order, months, level):
    return 0.045 * level * (1, 0.7, 0.6, 0.5, 0.4)[min(int(order), 5) - 1] * months


def supported_health(percent, months, level):
    if percent and percent < 1:
        raise ValueError('mức hỗ trợ ghi phần trăm như 50')
    return 0.045 * level * months * (100 - percent) / 100


def regional_once(rate, months, level):
    return rate * months * 0.15 * level


def sick_leave(pay, days, insured, used=0, long_term=0, hard=0):
    """Hết số ngày trong năm thì chỉ bệnh cần chữa dài ngày được trả tiếp, theo khoản 3 Điều 45."""
    grade = 0 if insured < 180 else 1 if insured < 360 else 2
    left = max((30, 40, 60)[grade] + (10 if _yes(hard) else 0) - used, 0)
    # Nghỉ dưới nửa ngày tính nửa ngày, từ nửa ngày tính một ngày (khoản 5 Điều 45); đúng ,5 là nửa ngày đã đổi sẵn.
    days = days if days % 1 in (0, .5) else int(days) + (.5 if days % 1 < .5 else 1)
    normal = min(days, left)
    beyond = (days - normal) * (50, 55, 65)[grade] / 100 if _yes(long_term) else 0
    return (normal * 0.75 + beyond) * pay / 24


def sick_rates(days, insured, used=0, long_term=0, hard=0):
    """Các mức % thật sự được dùng trong ``sick_leave``."""
    grade = 0 if insured < 180 else 1 if insured < 360 else 2
    left = max((30, 40, 60)[grade] + (10 if _yes(hard) else 0) - used, 0)
    return ({75} if left else set()) | ({(50, 55, 65)[grade]} if days > left and _yes(long_term) else set())


def sick_child(pay, days):
    return days * 0.75 * pay / 24


def maternity(average, months, days=0):
    return average * months + average / 30 * days


def father_leave(average, days):
    return average / 24 * days


def recovery(days, level):
    return 0.3 * level * days


def survivors_monthly(people, alone, level):
    if people + alone > 4:
        raise ValueError('tối đa 4 thân nhân được tuất hằng tháng')
    return (0.5 * people + 0.7 * alone) * level


def pay_for_missing(pay, months):
    if months > 6:
        raise ValueError('chỉ được đóng tiếp một lần tối đa 6 tháng')
    return 0.22 * pay * months


def voluntary(income, months, support=0, poverty_line=0, supported=0):
    """Khoản 2 Điều 5 Nghị định 159/2025/NĐ-CP: Nhà nước hỗ trợ tối đa 120 tháng; ``supported``: số tháng đã được hỗ trợ trước đó."""
    helped = min(months, max(120 - supported, 0))
    # Chuẩn nghèo luôn trên 600.000 đồng; số nhỏ hơn là mức đóng 22% đã nhân sẵn mà nơi thu báo.
    base = poverty_line if poverty_line < 600_000 else 0.22 * poverty_line
    return 0.22 * min(income, 20 * REFERENCE_LEVEL) * months - base * support / 100 * helped


def company_fine(personal, ceiling=0):
    """Khoản 1 Điều 7 Nghị định 283/2026/NĐ-CP: tổ chức bị phạt gấp 2 lần mức của cá nhân; ``ceiling``: mức tối đa của cá nhân."""
    return 2 * (min(personal, ceiling) if ceiling else personal)


def self_referred(card, place):
    shares = {'noi_tru_chuyen_sau': 0.4, 'ngoai_tru_tinh': 0.5}
    if place not in shares:
        raise ValueError(f'nơi khám phải là một trong {", ".join(shares)}')
    return card * shares[place]


def fund_share_self_referred(inside, card, place):
    """Tiền quỹ trả khi tự đi không giấy chuyển."""
    # Khoản 2 Điều 17 Nghị định 188/2025/NĐ-CP: chi phí dưới 15% thì mức hưởng là 100% rồi mới nhân tỷ lệ.
    return inside * self_referred(100 if inside < .15 * REFERENCE_LEVEL else card, place) / 100


def overtime(hour, hours, day, night='khong'):
    times = {'thuong': 1.5, 'tuan': 2, 'le': 3}
    if day not in times:
        raise ValueError(f'loại ngày phải là một trong {", ".join(times)}')
    rate = times[day]
    return hour * hours * (rate + 0.3 + 0.2 * (1 if day == 'thuong' else rate) if _yes(night) else rate)


def lost_pregnancy_days(weeks):
    return 10 if weeks < 5 else 20 if weeks < 13 else 40 if weeks < 22 else 50


def _month(text):
    year, month = re.fullmatch(r'(\d{4})-(\d{1,2})(?:-\d{1,2})?', text.strip()).groups()
    if not 1 <= int(month) <= 12:
        raise ValueError(f'tháng không đúng: {text}')
    return int(year) * 12 + int(month) - 1


def paid_before_birth(born, length, in_birth_month, spells):
    """Số tháng đã đóng trong ``length`` tháng trước khi sinh, theo khoản 2 Điều 8 Thông tư 12/2025/TT-BNV."""
    day = date.fromisoformat(born)
    month = _month(born)
    counted = day.day >= 15 and _yes(in_birth_month)
    last = month if counted else month - 1
    paid = {month} if counted else set()
    for spell in filter(str.strip, spells.split(',')):
        first, _, end = spell.partition('..')
        paid.update(range(_month(first), _month(end or first) + 1))
    return sum(last - length < item <= last for item in paid)


def accident_monthly(loss, years, pay, level):
    if loss < 31:
        raise ValueError('suy giảm dưới 31% thì trả một lần, dùng tai_nan_mot_lan')
    return (0.30 + 0.02 * (loss - 31)) * level + (0.005 + 0.003 * max(years - 1, 0)) * pay


def accident_once(loss, years, pay, level):
    if not 5 <= loss <= 30:
        raise ValueError('khoản một lần dành cho suy giảm từ 5% đến 30%')
    return (5 + 0.5 * (loss - 5)) * level + (0.5 + 0.3 * max(years - 1, 0)) * pay


def accident_part_by_loss(loss, level):
    """Phần trợ cấp hằng tháng theo mức suy giảm; giám định lại thì chỉ phần này được tính lại."""
    return accident_monthly(loss, 0, 0, level)


def accident_again(before, after, level):
    """Điểm a khoản 2 Điều 10 Thông tư 28/2021/TT-BLĐTBXH: đã nhận một lần, tăng mà chưa tới 31% thì trả phần chênh."""
    if after >= 31:
        raise ValueError('giám định lại từ 31% thì chuyển sang trợ cấp hằng tháng, dùng tai_nan_thang')
    return .5 * max(after - before, 0) * level


def annual_leave(work, months, years):
    """Điều 113, 114 Bộ luật Lao động: phép năm theo loại việc, thêm 1 ngày mỗi 5 năm, chưa đủ năm thì theo tỷ lệ."""
    days = {'thuong': 12, 'nang': 14, 'dac_biet': 16}
    if work not in days or not 0 <= months <= 12 or not 0 <= years <= 60:
        raise ValueError('cách gọi: phep_nam("thuong"/"nang"/"dac_biet", số tháng làm trong năm (0–12), tổng số NĂM đã làm ở công ty này)')
    return (days[work] + years // 5) * months / 12


def moving_patient(way, km, usual_price, receipt):
    """Điều 14 Nghị định 188/2025/NĐ-CP: 0,2 lít xăng mỗi km; xe bệnh viện tính hai chiều, tự thuê xe tính một chiều."""
    if way == 'xe_vien':
        return 2 * km * .2 * min(usual_price, receipt)
    if way == 'tu_tuc':
        return min(receipt, km * .2 * usual_price)
    raise ValueError('tham số thứ 1 phải là "xe_vien" hoặc "tu_tuc"')


def accident_company(loss, pay, own_fault='khong'):
    if loss < 5:
        raise ValueError('suy giảm dưới 5% thì không có khoản này')
    months = 1.5 if loss <= 10 else 1.5 + 0.4 * (loss - 10) if loss <= 80 else 30
    return months * pay * (0.4 if _yes(own_fault) else 1)


def left_to_six_months(paid, old_level, level=None):
    """Điều 18 Nghị định 188/2025/NĐ-CP: số còn phải cùng trả để tới 6 tháng lương cơ sở."""
    return max(6 - paid / old_level, 0) * (level or old_level)


def patient_share(inside, card, level=REFERENCE_LEVEL):
    return 0 if inside < .15 * level else inside * (100 - card) / 100


def fund_share(inside, card, level=REFERENCE_LEVEL):
    return inside - patient_share(inside, card, level)


def patient_share_after_five_years(inside, card, left):
    return min(patient_share(inside, card), left)


def pension_rise_july_2026(june, before_1995='khong'):
    """Điều 2 Nghị định 162/2026/NĐ-CP: tăng 8%; người nghỉ trước 1995 còn dưới 3,8 triệu thì được nâng thêm."""
    raised = june * 108 / 100
    if not _yes(before_1995) or raised >= 3_800_000:
        return raised
    return raised + 300_000 if raised <= 3_500_000 else 3_800_000


def last_day(start, days):
    """Ngày cuối của kỳ nghỉ liên tục ``days`` ngày, tính cả ngày đầu."""
    return f'{date.fromisoformat(start) + timedelta(days=int(days) - 1):%d/%m/%Y}'


def days_in_month(start, days, month):
    first, month = date.fromisoformat(start), _month(re.search(r'\d{4}-\d{1,2}', month)[0])
    return sum(_month(f'{first + timedelta(days=offset):%Y-%m}') == month for offset in range(int(days)))


def benefit_month(start, day):
    """``day`` nằm trong tháng hưởng thứ mấy, tính từ ngày bắt đầu hưởng (khoản 6 Điều 8 Nghị định 374/2025/NĐ-CP)."""
    start, day = date.fromisoformat(start), date.fromisoformat(day)
    if day < start:
        raise ValueError('ngày xét nằm trước ngày bắt đầu hưởng')
    return (day.year - start.year) * 12 + day.month - start.month + (day.day >= start.day)


def months_after(day, months, extra=0):
    """Cùng ngày ấy sau ``months`` tháng dương lịch (tháng đó không có ngày ấy thì lấy ngày cuối tháng), rồi cộng ``extra`` ngày."""
    day = date.fromisoformat(day)
    month = day.year * 12 + day.month - 1 + int(months)
    first = date(month // 12, month % 12 + 1, 1)
    following = date((month + 1) // 12, (month + 1) % 12 + 1, 1)
    return f'{first.replace(day=min(day.day, (following - first).days)) + timedelta(days=int(extra)):%d/%m/%Y}'


def _pension_age(sex, year):
    """Tuổi nghỉ hưu của năm ``year``, tính bằng tháng."""
    first, step, top = (60 * 12, 3, 62 * 12) if _sex(sex) == 'nam' else (55 * 12, 4, 60 * 12)
    return min(top, first + step * max(0, year - 2020))


def months_early(sex, leaving, age):
    """Nghỉ sớm mấy tháng so với tuổi nghỉ hưu của năm nghỉ; ``age``: tuổi lúc nghỉ, tính bằng tháng."""
    if not 40 * 12 <= age <= 70 * 12:
        raise ValueError('cách gọi: thang_nghi_som("nu"/"nam", "tháng nghỉ 2026-09", tuổi lúc nghỉ tính bằng tháng, vd. 55*12+6)')
    return max(_pension_age(sex, _month(leaving) // 12) - age, 0)


def pension_start(born, sex, younger=0):
    """Ngày bắt đầu hưởng lương hưu: tháng liền sau tháng đủ tuổi (Điều 4, 5 Nghị định 135/2020/NĐ-CP). ``younger`` là số tuổi được giảm vì nghề nặng nhọc, vùng khó khăn, hầm lò."""
    if not 0 <= younger <= 10:
        raise ValueError('số tuổi được giảm phải từ 0 đến 10')
    born = _month(born)
    month = next(month for month in range(born, born + 1000) if month - born >= _pension_age(sex, month // 12) - younger * 12) + 1
    return f'01/{month % 12 + 1:02}/{month // 12}'


def three_months_after(day):
    return months_after(day, 3)


# Hệ số điều chỉnh tiền lương, thu nhập đã đóng cho người hưởng trong năm 2026 (Công văn 340/BHXH-CSXH ngày 03/02/2026).
PAST_PAY = dict(zip(range(1994, 2027), (
    5.81, 4.91, 4.65, 4.50, 4.18, 4.01, 4.07, 4.09, 3.94, 3.81, 3.54, 3.27, 3.05, 2.81, 2.29, 2.14, 1.96,
    1.65, 1.51, 1.42, 1.36, 1.36, 1.32, 1.28, 1.23, 1.20, 1.16, 1.14, 1.11, 1.07, 1.03, 1.00, 1.00)))


def past_pay_factor(year):
    if year not in PAST_PAY and year > 1994:
        raise ValueError(f'chỉ có hệ số trượt giá tới năm 2026, chưa có năm {year}')
    return PAST_PAY[max(int(year), 1994)]


def _spells(periods, size):
    """Các đợt đóng (tháng đầu, tháng cuối, ...) xếp theo thời gian, không ngược và không chồng lên nhau."""
    if not periods or len(periods) % size:
        raise ValueError('mỗi đợt đóng phải đủ tháng đầu, tháng cuối' + (', mức lương' if size == 3 else ''))
    spells = sorted((_month(spell[0]), _month(spell[1]), *spell[2:]) for spell in zip(*[iter(periods)] * size))
    if any(spell[1] < spell[0] for spell in spells) or any(after[0] <= before[1] for before, after in zip(spells, spells[1:])):
        raise ValueError('các đợt đóng bị ngược hoặc chồng tháng lên nhau')
    return spells


def months_paid(*periods):
    return sum(spell[1] - spell[0] + 1 for spell in _spells(periods, 2))


def average_past_pay(*periods):
    """Bình quân lương đã đóng sau trượt giá; mỗi đợt gồm tháng đầu, tháng cuối và mức lương."""
    spells = _spells(periods, 3)
    paid = [pay * past_pay_factor(month // 12) for start, end, pay in spells for month in range(start, end + 1)]
    return sum(paid) / len(paid)


FUNCTIONS = {
    'so_ngay_cham': late_days,
    'min': min, 'max': max, 'round': round, 'int': int, 'nam_nua': years_counted, 'ty_le_huu': pension_rate, 'luong_huu': pension, 'tro_cap_vuot_huu': beyond_the_top,
    'rut_mot_lan': withdraw, 'tuat_mot_lan': survivors_once, 'tuat_dang_huong_huu': survivors_of_pensioner, 'thoi_viec': severance, 'mat_viec': job_loss, 'thoi_viec_con_lai': severance_left, 'mat_viec_con_lai': job_loss_left, 'thang_bao_luu': months_kept,
    'that_nghiep_thang': jobless_monthly, 'thang_that_nghiep': jobless_months, 'tru_bhxh': employee_social, 'tru_luong': employee_all, 'cong_ty_dong': employer_all,
    'bhyt_ho': household_health, 'om_dau': sick_leave, 'con_om': sick_child, 'ngay_nghi_mat_thai': lost_pregnancy_days, 'thang_dong_truoc_sinh': paid_before_birth,
    'tai_nan_thang': accident_monthly, 'tai_nan_mot_lan': accident_once, 'cong_ty_tai_nan': accident_company, 'con_thieu_6_thang': left_to_six_months,
    'thai_san': maternity, 'chong_nghi_sinh': father_leave, 'kham_thai': father_leave, 'duong_suc': recovery, 'tuat_thang': survivors_monthly, 'dong_bu': pay_for_missing,
    'tu_nguyen': voluntary, 'phat_cong_ty': company_fine, 'thang_nghi_som': months_early, 'thang_binh_quan': _months_of_pay, 'the_trai_tuyen': self_referred, 'quy_tra_tu_di': fund_share_self_referred, 'lam_them': overtime, 'cung_tra': patient_share, 'quy_tra': fund_share, 'tru_bhyt': employee_health, 'tru_bhtn': employee_jobless, 'cham_dong': late_payment, 'cung_tra_du_5_nam': patient_share_after_five_years, 'han_3_thang': three_months_after, 'them_thang': months_after,
    'huu_dinh_cu': moving_abroad, 'bhyt_co_ho_tro': supported_health, 'tro_cap_khu_vuc': regional_once,
    'giam_dinh_lai': accident_again, 'phan_suy_giam': accident_part_by_loss, 'phep_nam': annual_leave, 'van_chuyen': moving_patient,
    'huu_tang_7_2026': pension_rise_july_2026, 'ngay_cuoi': last_day, 'ngay_trong_thang': days_in_month, 'thang_huong_thu': benefit_month, 'thang_huong_huu': pension_start, 'vung_luong': wage_region, 'he_so_truot_gia': past_pay_factor, 'binh_quan_truot_gia': average_past_pay, 'so_thang': months_paid,
}
_OPERATORS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv}


_MONTHS = (0, 720, 'số tháng')
_MONEY = (100_000, 10 ** 10, 'số tiền bằng đồng')
_KINDS = {name: kind for names, kind in (
    ('months worked insured settled received before_2014 since_2014 until_age after_age early supported', _MONTHS), ('pay average income inside june owed pension_now', _MONEY), ('years', (0, 60, 'số năm')),
    ('region', (1, 4, 'vùng 1 đến 4')), ('card', (32, 100, 'phần trăm như 80')), ('loss', (1, 100, 'phần trăm suy giảm')), ('days used', (0, 366, 'số ngày')), ('late', (0, 7300, 'số ngày'))) for name in names.split()}


def _checked(function, args):
    """Báo lỗi khi truyền nhầm chỗ, vd. đưa số tiền vào chỗ số tháng."""
    names = list(inspect.signature(function).parameters) if inspect.isfunction(function) else []
    # Vùng hay bị ghi bằng mức lương tối thiểu của vùng ấy.
    args = [next((region for region, pay in REGION_PAY.items() if name == 'region' and pay == value), value) for name, value in zip(names, args)] + list(args[len(names):]) if names else args
    for index, (name, value) in enumerate(zip(names, args), 1):
        if name in ('level', 'old_level') and value not in (OLD_REFERENCE_LEVEL, REFERENCE_LEVEL):
            raise ValueError(f'tham số thứ {index} phải là LCS 2340000 hoặc 2530000, không phải {value}')
        low, high, what = _KINDS.get(name, (None, None, ''))
        # Thời gian đóng không có nửa tháng: 1,5 ở chỗ số tháng là một năm rưỡi, để nguyên thì hàm lặng lẽ ra số sai.
        if _KINDS.get(name) is _MONTHS and isinstance(value, float) and value % 1 and value <= 60:
            args[index - 1] = value = round(value * 12)
        if what and (isinstance(value, str) or not low <= value <= high):
            raise ValueError(f'tham số thứ {index} phải là {what}, không phải {value}')
    return function(*args)


def _plain(name):
    return ''.join(letter for letter in unicodedata.normalize('NFD', name.replace('đ', 'd')) if not unicodedata.combining(letter))


def _tree(expression):
    text = re.sub(r'(\d+(?:\.\d+)?)\s*%', r'(\1/100)', re.sub(r'[\u0370-\u1dff\u2e80-\uffff]', '', str(expression)).replace('−', '-').replace('×', '*').replace('÷', '/'))
    # "quỹ_tra(...)" là quy_tra(...).
    text = re.sub(r'[^\W\d]\w*(?=\s*\()', lambda found: _plain(found[0]) if _plain(found[0]) in FUNCTIONS else found[0], text)
    return ast.parse(text, mode='eval').body


def rate_by_hand(expression, results=()):
    """Biểu thức có tự nhân tỷ lệ (0.75, 20%, 3/4) ngoài các hàm luật không. Tỷ lệ nào cũng đi kèm trần, ngưỡng nên phải để hàm áp."""
    def found(node):
        if isinstance(node, ast.Constant):
            return isinstance(node.value, float) and node.value != int(node.value)
        if isinstance(node, ast.Call):
            return node.func.id in ('min', 'max', 'round', 'int') and any(map(found, node.args))
        if isinstance(node, ast.BinOp):
            if isinstance(node.op, ast.Div) and isinstance(node.right, ast.Constant) and node.right.value == 100:
                # "bình quân * 75 / 100" với 75% do hàm vừa tính ra thì được.
                return not any(isinstance(item, ast.Name) or isinstance(item, ast.Constant) and item.value in results for item in ast.walk(node.left))
            divisor = node.right.value if isinstance(node.op, ast.Div) and isinstance(node.right, ast.Constant) else 1
            return divisor not in (1, 2, 3, 7, 12, 24, 26, 30) or found(node.left) or found(node.right)
        return isinstance(node, ast.UnaryOp) and found(node.operand)
    return found(_tree(expression))


def evaluate(expression, known):
    """Giá trị của biểu thức; ``known``: các phép đã tính trước. Chỉ nhận số, + - * / //, hàm luật và chữ trong ngoặc kép."""
    def value(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float, str):
            return node.value
        if isinstance(node, ast.Name):
            return known[node.id]
        if isinstance(node, ast.BinOp) and type(node.op) in _OPERATORS:
            return _OPERATORS[type(node.op)](value(node.left), value(node.right))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -value(node.operand)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in FUNCTIONS and not node.keywords:
            try:
                return _checked(FUNCTIONS[node.func.id], [value(item) for item in node.args])
            except (TypeError, AttributeError, IndexError) as error:
                raise ValueError(f'{node.func.id}: {error}') from None
        raise ValueError(f'không tính được: {expression}')

    result = value(_tree(expression))
    if isinstance(result, complex) or isinstance(result, str) and not re.fullmatch(r'\d\d/\d\d/\d{4}', result):
        raise ValueError(f'không tính được: {expression}')
    return result
