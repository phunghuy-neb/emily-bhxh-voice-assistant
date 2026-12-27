"""Dữ kiện nêu sẵn cho ba chủ đề Gemini hay trả lời thiếu điều kiện (rà soát 28/11/2026).

- Rút BHXH một lần: hay nói "sau 12 tháng là rút được", bỏ điều kiện đóng trước 01/7/2025 và chưa đủ 20 năm.
- Bị trừ 10,5% lương: hay cộng nhầm 8% + 3% (3% là phần người sử dụng lao động đóng).
- Thiếu năm đóng để có lương hưu: hay chỉ nêu cách đóng bù tối đa 6 tháng, bỏ cách đóng tự nguyện một lần.
"""
import re

from datetime import date

from money import REFERENCE_LEVEL, salary_vnd, vnd as _vnd
from paid_time import paid_months
from spoken_quantities import date_is_bound, date_mentions, money_mentions, normalize
from retirement_age import _PERSON_AGE, _say, retire_year, retirement_age

_WITHDRAW = re.compile(r'rút\s+(?:(?:tiền|hết|luôn|ra)\s+)*(?:bảo hiểm|bhxh|sổ|1 lần|một lần)'
                       r'|(?:bảo hiểm xã hội|bhxh)\s+(?:1|một)\s+lần|\brút\s+(?:thì\s+)?(?:được|ra|về)\s+(?:bao nhiêu|mấy)', re.I)
_CONTRIB_RATE = re.compile(r'10[,.]5\s*%')
_DEDUCT = re.compile(r'\btrừ\b', re.I)
_INSURANCE = re.compile(r'bảo hiểm|\bbh(?:xh|yt|tn)?\b', re.I)
_PERCENT = re.compile(r'%|phần trăm|bao nhiêu', re.I)
# "công ty phải đóng bao nhiêu phần trăm cho tôi": không nhắc chữ bảo hiểm.
_RATE_FOR_ME = re.compile(r'đóng[^.?!]{0,12}(?:%|phần trăm)[^.?!]{0,12}cho (?:tôi|em|mình|nhân viên|người lao động|công nhân)', re.I)
# "người lao động / tôi (phải) đóng bảo hiểm bao nhiêu (tiền/mỗi tháng)": như hỏi bị trừ bao nhiêu (thử giọng 30/11).
_WORKER_PAYS = re.compile(r'(?:người lao động|tôi|mình|em|lương\s[^.?!]{0,30}\bthì)\s+(?:phải\s+|sẽ\s+|cần\s+)?đóng\b'
                          r'(?:(?!bao nhiêu).)*bao nhiêu(?!\s+(?:năm|tháng)\b)', re.I)
# "tôi đóng 9 năm, lương 5 triệu, rút một lần được bao nhiêu": hỏi tiền nhận, không hỏi tiền đóng (câu khó 23/12).
_RECEIVES = re.compile(r'\brút\b|một lần|\bốm\b|nghỉ bệnh|thai sản|sinh con|trợ cấp|lương hưu|được (?:nhận|hưởng|bao nhiêu)|nhận (?:tiền |trợ cấp )*thất nghiệp', re.I)
_PENSION = re.compile(r'lương hưu|nghỉ hưu|về hưu', re.I)
_PAY = re.compile(r'\bđóng\b', re.I)
# "suy giảm 61%" là nói tắt suy giảm khả năng lao động (M6 lỗi 6).
_DISABILITY = re.compile(r'suy giảm (?:khả năng|sức) (?:lao động|khỏe|khoẻ)|suy giảm\s*(?:từ\s*)?\d{1,3}\s*%|mất sức lao động', re.I)
_VOLUNTARY = re.compile(r'tự nguyện', re.I)
# Không dùng riêng chữ "sinh": "sinh năm 1965" không phải sinh con.
_BIRTH = re.compile(r'thai sản|sinh con|sinh em bé|\bđẻ\b|mang thai|có bầu', re.I)
_COMPULSORY = re.compile(r'bắt buộc', re.I)
# Người nước ngoài có khoản luật riêng (khoản 2 Điều 2, khoản 2 Điều 70); người đang hưởng lương hưu không thuộc
# diện đóng bắt buộc (khoản 7 Điều 2 Luật BHXH 2024).
_FOREIGN = re.compile(r'người nước ngoài|quốc tịch|giấy phép lao động|công dân (?!việt)\w+|người (?:mỹ|nhật|hàn|trung quốc|đài loan|pháp|anh|đức|úc|thái|lào|campuchia|ấn độ|nga|singapore|philippines|indonesia|malaysia)\b', re.I)
_PENSIONER = re.compile(r'đang (?:hưởng|nhận|lãnh) lương hưu', re.I)
DISABILITY_PENSION_MONTHS = 20 * 12
MIN_PENSION_MONTHS = 15 * 12


def withdraw_once_fact(text: str) -> str | None:
    """Các trường hợp được hưởng BHXH một lần theo khoản 1 Điều 70 Luật BHXH 2024."""
    if not _WITHDRAW.search(text) or _FOREIGN.search(text):
        return None
    if re.search(r'\bđã (?:từng )?(?:rút|nhận)\b.*(?:đi làm lại|đóng lại|từ đầu)', text, re.I):
        return None
    return ('Theo khoản 1 Điều 70 Luật Bảo hiểm xã hội số 41/2024/QH15, người đã chấm dứt tham gia có thể đề nghị hưởng bảo hiểm xã hội một lần. '
            'Phải thuộc một trong các trường hợp sau. '
            'Trường hợp thứ nhất là đủ tuổi hưởng lương hưu mà chưa đủ 15 năm đóng. '
            'Trường hợp thứ hai là ra nước ngoài để định cư. '
            'Trường hợp thứ ba là đang mắc ung thư, bại liệt, xơ gan mất bù, lao nặng, AIDS. '
            'Trường hợp thứ tư là suy giảm khả năng lao động từ 81% trở lên hoặc khuyết tật đặc biệt nặng. '
            'Trường hợp còn lại là có thời gian đóng bảo hiểm xã hội trước ngày 01/7/2025, ngày Luật có hiệu lực. '
            'Sau 12 tháng phải không thuộc đối tượng tham gia bảo hiểm xã hội bắt buộc, cũng không tham gia tự nguyện. '
            'Đồng thời phải có thời gian đóng chưa đủ 20 năm. '
            'Người chỉ bắt đầu đóng từ ngày 01/7/2025 trở đi thì không thuộc trường hợp "sau 12 tháng" này.' + _withdraw_amount(text))


_START_YEAR = re.compile(r'\btừ\s+(?:năm\s+)?((?:19|20)\d{2})\b', re.I)
# "1,5 năm đóng trước 2014": đọc trọn số thập phân, không bắt đầu giữa số (M6 lỗi 3).
_BEFORE_2014 = re.compile(r'(?<![\d,.])(\d{1,2}(?:[,.]\d)?)\s*năm(?:\s+(?:và\s+)?(\d{1,2})\s*tháng)?\s+(?:đóng\s+)?trước\s+(?:năm\s+)?2014', re.I)
_FROM_2014 = re.compile(r'(?<![\d,.])(\d{1,2}(?:[,.]\d)?)\s*năm(?:\s+(?:và\s+)?(\d{1,2})\s*tháng)?\s+(?:đóng\s+)?(?:(?:từ|sau)\s+(?:năm\s+)?2014'
                        r'|sau\s+(?:năm\s+)?2013)', re.I)
_BEFORE_WORDS = re.compile(r'trước\s+(?:năm\s+)?2014', re.I)
_AFTER_WORDS = re.compile(r'từ\s+(?:năm\s+)?2014|sau\s+(?:năm\s+)?201[34]', re.I)
# Điểm b khoản 1 Điều 70: ra nước ngoài định cư không cần điều kiện "sau 12 tháng" của điểm đ (M6 lỗi 12).
_SETTLE = re.compile(r'định cư', re.I)


def _year_months(match: re.Match) -> int:
    return round(float(match.group(1).replace(',', '.')) * 12) + int(match.group(2) or 0)


def _num(value: float) -> str:
    return f'{value:g}'.replace('.', ',')


def _say_years(months: int) -> float:
    """Số năm tính hưởng: tháng lẻ từ 01 đến 06 tháng là nửa năm, từ 07 đến 11 tháng là một năm (khoản 6 Điều 5)."""
    years, rest = divmod(months, 12)
    return years + (0 if not rest else 0.5 if rest <= 6 else 1)
_JUST_QUIT = re.compile(r'\b(?:vừa|mới)\s+(?:mới\s+)?(?:nghỉ (?:việc|làm)|thôi việc)(?!\s*(?:được\s*)?\d)', re.I)
_NO_WAIT = re.compile(r'ung thư|bại liệt|xơ gan|lao nặng|aids|hiv|khuyết tật|suy giảm|bệnh hiểm nghèo|đủ tuổi', re.I)
_QUIT_MONTHS = re.compile(r'nghỉ (?:việc|làm)(?: được)?\s*(\d{1,2})\s*tháng', re.I)


_FIRST_JOB = re.compile(r'(?:mới|bắt đầu|lần đầu)(?:\s+(?:bắt đầu|đi|vào))*\s+(?:đi làm|làm|đóng)[^.?!,]{0,30}?\btháng\s+(\d{1,2})\s*(?:/|năm)\s*(20\d{2})', re.I)


def _starts_after_law(text: str) -> bool:
    """Mới đóng lần đầu từ ngày 01/7/2025: không có đường rút sau 12 tháng của điểm đ khoản 1 Điều 70 (V04 23/12)."""
    first = _FIRST_JOB.search(text)
    return bool(first and (int(first[2]), int(first[1])) >= (2025, 7))


_SPAN = re.compile(r'\btừ (?:(đầu)|tháng (\d{1,2}))?\s*(?:năm |/)?((?:19|20)\d{2})[^.?!,;\d]{0,12}?(?:đến|tới) (?:(hết|cuối)|(?:hết )?tháng (\d{1,2}))?\s*(?:năm |/)?((?:19|20)\d{2})', re.I)


def _paid_span(text: str) -> tuple[int, int] | None:
    """(số tháng trước 2014, số tháng từ 2014) của "từ đầu năm 2012 đến hết năm 2019"; mốc không rõ đầu hay cuối năm thì bỏ (TT10 23/12)."""
    span = _SPAN.search(text)
    if not span or not (span[1] or span[2]) or not (span[4] or span[5]) or paid_months(text) is not None:
        return None
    first, last = int(span[3]) * 12 + int(span[2] or 1) - 1, int(span[6]) * 12 + int(span[5] or 12)
    middle = 2014 * 12
    if last <= first or max(int(span[2] or 1), int(span[5] or 1)) > 12:
        return None
    return max(min(last, middle) - first, 0), max(last - max(first, middle), 0)


def _withdraw_amount(text: str) -> str:
    """Câu mốc M02: năm đóng từ 2014 trở đi tính 02 tháng bình quân mỗi năm (điểm b khoản 3 Điều 70)."""
    paid, start = paid_months(text), _START_YEAR.search(text)
    quit_match = _QUIT_MONTHS.search(text)
    parts = []
    if _SETTLE.search(text):
        parts.append('ra nước ngoài để định cư thì được rút bảo hiểm xã hội một lần theo điểm b khoản 1 Điều 70, không phải chờ đủ 12 tháng '
                     'sau khi nghỉ việc như trường hợp điểm đ')
        if paid and paid >= MIN_PENSION_MONTHS:
            parts.append('Đã đóng từ đủ 15 năm mà đủ tuổi thì được chọn lương hưu hằng tháng hoặc nhận một lần, theo khoản 6 Điều này')
    elif _starts_after_law(text) and not _NO_WAIT.search(text):
        parts.append('chỉ đóng từ ngày 01/7/2025 trở đi thì không được rút theo cách chờ 12 tháng sau khi nghỉ việc. Khi đó chỉ được rút nếu đủ tuổi nghỉ hưu mà '
                     'chưa đủ 15 năm đóng, ra nước ngoài định cư, mắc bệnh hiểm nghèo hoặc suy giảm khả năng lao động từ 81%')
    elif quit_match and int(quit_match.group(1)) < 12:
        parts.append(f'mới nghỉ việc {quit_match.group(1)} tháng thì chưa đủ 12 tháng. Bạn còn khoảng '
                     f'{12 - int(quit_match.group(1))} tháng nữa nếu trong thời gian đó không đóng bảo hiểm xã hội bắt buộc hay tự nguyện')
    elif _JUST_QUIT.search(text) and not _NO_WAIT.search(text):
        parts.append('mới nghỉ việc thì chưa rút một lần được ngay, phải chờ đủ 12 tháng không đóng bảo hiểm xã hội bắt buộc '
                     'hay tự nguyện, theo điểm đ khoản 1 Điều 70')
    before, after = _BEFORE_2014.search(text), _FROM_2014.search(text)
    before_months, after_months = (_year_months(part) if part else None for part in (before, after))
    if not before and not after and (span := _paid_span(text)):
        before_months, after_months = span
    elif bool(before) != bool(after) and paid and re.search(r'trong đó|\bgồm\b', text, re.I):
        # "10 năm, trong đó 4 năm trước 2014": phần còn lại thuộc giai đoạn kia.
        rest = paid - (before_months if before else after_months)
        if rest > 0:
            before_months, after_months = (before_months, rest) if before else (rest, after_months)
    elif (bool(before) != bool(after) and paid == (before_months if before else after_months)
            and not (_AFTER_WORDS if before else _BEFORE_WORDS).search(text)):
        # Cả thời gian đóng nằm ở một giai đoạn: "đóng 5 năm trước 2014".
        before_months, after_months = (before_months, 0) if before else (0, after_months)
    if before_months is not None and after_months is not None:
        odd = before_months % 12
        before_years, after_years = before_months // 12, _say_years(after_months + odd)
        months = before_years * 1.5 + after_years * 2
        say = f'{months:g}'.replace('.', ',')
        after_say = f'{after_years:g}'.replace('.', ',')
        amount = f'{say} tháng mức bình quân tiền lương tháng đóng bảo hiểm xã hội đã điều chỉnh'
        salary = salary_vnd(text)
        if salary:
            amount += f'. Với bình quân {_vnd(salary)} thì số tiền là {_vnd(months * salary)}'
        moved = (f'{odd} tháng lẻ trước 2014 chuyển sang giai đoạn từ 2014. ' if odd else '')
        parts.append(f'{moved}{before_years} năm trước 2014 tính 1,5 tháng mỗi năm. {after_say} năm từ 2014 tính 02 '
                     f'tháng mỗi năm. Tổng là {amount}')
        return (' Theo điểm a và điểm b khoản 3 Điều 70 Luật này, mỗi năm đóng trước năm 2014 tính bằng 1,5 tháng bình quân lương đóng. '
                'Mỗi năm từ năm 2014 trở đi tính bằng 02 tháng mức bình quân tiền lương tháng đóng bảo hiểm xã hội. '
                'Thời gian đóng trước năm 2014 có tháng lẻ thì chuyển những tháng lẻ đó sang giai đoạn từ năm 2014 trở đi. '
                'Theo khoản 6 Điều 5 Luật này, tháng lẻ từ 01 đến 06 tháng tính là nửa năm. '
                'Từ 07 đến 11 tháng tính là một năm. '
                f'Cụ thể, {". ".join(parts)}.')
    if paid and start and 2014 <= int(start.group(1)) <= 2025:
        months = _num(_say_years(paid) * 2)
        amount = f'{months} tháng mức bình quân tiền lương tháng đóng bảo hiểm xã hội đã điều chỉnh'
        salary = salary_vnd(text)
        if salary:
            amount += (f'. Nếu bình quân là {_vnd(salary)} thì khoảng {_vnd(_say_years(paid) * 2 * salary)}. Chưa tính hệ số '
                       'điều chỉnh theo Điều 73')
        parts.append(f'{_say_months(paid)} đóng từ năm {start.group(1)} được {amount}')
    if not parts and re.search(r'mỗi năm|(?:một|1) năm[^.?!]{0,20}(?:mấy|bao nhiêu)', text, re.I):
        # "mỗi năm được mấy tháng lương" (CB16 23/12).
        return (' Theo điểm a và điểm b khoản 3 Điều 70 Luật này, mức hưởng tính theo số năm đã đóng. '
                'Như vậy, mỗi năm đóng trước năm 2014 được 1,5 tháng bình quân tiền lương đóng, còn từ năm 2014 trở đi được 2 tháng. '
                'Đóng chưa đủ một năm thì được bằng số tiền đã đóng, tối đa 2 tháng bình quân.')
    if not parts:
        return ''
    return (' Theo điểm b khoản 3 Điều 70 Luật này, mỗi năm đóng từ năm 2014 trở đi được 02 tháng bình quân lương đóng bảo hiểm xã hội. '
            f'Cụ thể, {". ".join(parts)}.')


# "công ty phải đóng", và câu viết lại của câu hỏi tiếp "mức đóng ... đối với người sử dụng lao động" (tầng C NT015).
_EMPLOYER_ASK = re.compile(r'(?:công ty|cty|doanh nghiệp|chủ|người sử dụng lao động|sếp)[^.?!]{0,30}\bđóng'
                           r'|\bđóng\b[^.?!]{0,40}\b(?:đối với|của|phần) (?:người sử dụng lao động|công ty|doanh nghiệp)',
                           re.I)
_CONTRIBUTION_CAP_RULE = (' Theo điểm đ khoản 1 Điều 31 Luật Bảo hiểm xã hội này, căn cứ đóng bắt buộc cao nhất bằng 20 lần mức tham chiếu. '
                          f'Với mức tham chiếu {_vnd(REFERENCE_LEVEL)}, trần này là {_vnd(20 * REFERENCE_LEVEL)}. '
                          'Bảo hiểm y tế cũng tính trên căn cứ đóng bảo hiểm xã hội bắt buộc. '
                          'Theo khoản 2 Điều 34 Luật Việc làm số 74/2025/QH15, trần căn cứ đóng thất nghiệp bằng 20 lần lương tối thiểu tháng theo vùng. '
                          'Số tiền thất nghiệp và tổng đóng dưới đây giả sử tiền lương chưa vượt trần vùng này.')


_KINDS = (re.compile(r'bảo hiểm xã hội|\bbhxh\b', re.I), re.compile(r'bảo hiểm y tế|\bbhyt\b', re.I), re.compile(r'thất nghiệp|\bbhtn\b', re.I))


def _one_kind(text: str, amounts: list[float], salary: int) -> str:
    """Chỉ hỏi một loại bảo hiểm thì nêu riêng số tiền của loại đó (vòng 1 hỏi rộng 23/12)."""
    asked = [i for i, kind in enumerate(_KINDS) if kind.search(text)]
    if len(asked) != 1:
        return ''
    name = ('xã hội', 'y tế', 'thất nghiệp')[asked[0]]
    # Phần trần đứng trước kết thúc bằng Luật Việc làm: hỏi riêng bảo hiểm xã hội thì nhắc lại đúng căn cứ của nó (e1_10 23/12).
    basis = ' Theo khoản 1 Điều 33 Luật Bảo hiểm xã hội số 41/2024/QH15, người lao động đóng 8% của mức trần này vào quỹ hưu trí và tử tuất.' if asked[0] == 0 and salary > 20 * REFERENCE_LEVEL and not _EMPLOYER_ASK.search(text) else ''
    return f'{basis} Cụ thể, với tiền lương {_vnd(salary)}, riêng bảo hiểm {name} mỗi tháng đóng {_vnd(amounts[asked[0]])}.'


def _contribution_amounts(text: str, salary: int) -> str:
    # Tỷ lệ theo câu mốc M10 (đối chiếu nguyên văn kho): NLĐ 8% + 1,5% + 1%; NSDLĐ 3% + 14% + 0,5% (mức bình thường
    # quỹ TNLĐ-BNN, khoản 1 Điều 4 NĐ 58/2020 sửa bởi NĐ 158/2025) + 3% BHYT + 1% BHTN.
    social_base = min(salary, 20 * REFERENCE_LEVEL)
    worker = [social_base * 0.08, social_base * 0.015, salary * 0.01]
    lines = (_CONTRIBUTION_CAP_RULE if social_base < salary else '') + _one_kind(text, worker, salary)
    # Tổng ba khoản dẫn luật của khoản lớn nhất, không dẫn nghị định về thất nghiệp đứng cuối (vòng 5 23/12).
    lines += (' Theo điểm a khoản 1 Điều 33 Luật Bảo hiểm xã hội số 41/2024/QH15, phần bảo hiểm xã hội 8% là khoản trừ lớn nhất.'
              f' Cụ thể, với tiền lương {_vnd(salary)}, mỗi tháng bị trừ {_vnd(sum(worker))}. '
             f'Bảo hiểm xã hội là {_vnd(worker[0])}. Bảo hiểm y tế là {_vnd(worker[1])}. '
             f'Bảo hiểm thất nghiệp là {_vnd(worker[2])}. Lương còn {_vnd(salary - sum(worker))} trước thuế và khoản khấu trừ khác.')
    if social_base < salary:
        lines += f' Bảo hiểm xã hội và bảo hiểm y tế chỉ tính trên mức trần {_vnd(social_base)}.'
    if _EMPLOYER_ASK.search(text):
        employer = [social_base * (0.03 + 0.14 + 0.005), social_base * 0.03, salary * 0.01]
        lines += (' Theo khoản 1 Điều 34 Luật này, người sử dụng lao động đóng 3% vào quỹ ốm đau và thai sản. '
                  'Mức đóng vào quỹ hưu trí và tử tuất là 14%. '
                  'Theo Điều 43 Nghị định số 158/2025/NĐ-CP, mức đóng bình thường vào quỹ tai nạn lao động, bệnh nghề nghiệp là 0,5%. '
                  'Công ty còn đóng 3% bảo hiểm y tế, bằng hai phần ba của 4,5%. Mức đóng bảo hiểm thất nghiệp là 1%. '
                  f'Công ty đóng thêm {_vnd(sum(employer))}. Bảo hiểm xã hội là {_vnd(employer[0])}. '
                  f'Bảo hiểm y tế là {_vnd(employer[1])}. Bảo hiểm thất nghiệp là {_vnd(employer[2])}.')
    return lines


# Câu hỏi riêng phần công ty: công ty là chủ ngữ của "đóng" ("tôi làm công ty, lương làm căn cứ đóng" thì không),
# và không hỏi phần người lao động (tầng A 29/11: "phần người lao động bị trrừ" gõ sai chữ "trừ").
_EMPLOYER_PAYS = re.compile(r'(?:công ty|cty|doanh nghiệp|người sử dụng lao động|chủ)\s+(?:phải\s+|sẽ\s+|cần\s+|thì\s+)*'
                            r'(?:đóng|trả|chịu)(?! (?:mấy|bao nhiêu) (?:tháng|năm))'
                            r'|\bđóng\b[^.?!]{0,40}\b(?:đối với|của|phần) (?:người sử dụng lao động|công ty|doanh nghiệp)',
                            re.I)
_WORKER_SHARE = re.compile(r'phần (?:của )?người lao động|người lao động (?:bị|phải đóng)|của tôi|lương tôi|tôi bị', re.I)
_EMPLOYER_RULE = ('Theo khoản 1 Điều 34 Luật Bảo hiểm xã hội số 41/2024/QH15, người sử dụng lao động đóng 3% vào quỹ ốm đau và thai sản. '
                  'Mức đóng vào quỹ hưu trí và tử tuất là 14% tiền lương tháng làm căn cứ đóng bảo hiểm xã hội của người lao động. '
                  'Theo Điều 43 Nghị định số 158/2025/NĐ-CP, mức đóng bình thường vào quỹ bảo hiểm tai nạn lao động, bệnh nghề nghiệp là 0,5%. '
                  'Theo điểm a khoản 1 Điều 6 Nghị định số 188/2025/NĐ-CP, người sử dụng lao động đóng 3% bảo hiểm y tế. '
                  'Phần này bằng hai phần ba của mức 4,5%. '
                  'Theo khoản 2 Điều 4 Nghị định số 374/2025/NĐ-CP, người sử dụng lao động đóng 1% bảo hiểm thất nghiệp.')


def _employer_contribution(text: str) -> str:
    """Câu hỏi riêng phần công ty đóng (tầng C NT015): 17,5% + 3% + 1% = 21,5%, không trừ vào lương."""
    salary = salary_vnd(text)
    amount = ''
    if salary:
        social_base = min(salary, 20 * REFERENCE_LEVEL)
        parts = [social_base * 0.175, social_base * 0.03, salary * 0.01]
        amount = (_CONTRIBUTION_CAP_RULE if social_base < salary else '')
        amount += _one_kind(text, parts, salary).replace('mỗi tháng đóng', 'công ty đóng mỗi tháng')
        amount += (f' Cụ thể, với tiền lương {_vnd(salary)}, công ty đóng mỗi tháng {_vnd(sum(parts))}. '
                  f'Bảo hiểm xã hội là {_vnd(parts[0])}. Bảo hiểm y tế là {_vnd(parts[1])}. '
                  f'Bảo hiểm thất nghiệp là {_vnd(parts[2])}.')
    total = ('công ty đóng theo từng căn cứ sau khi áp trần riêng' if salary and salary > 20 * REFERENCE_LEVEL else
             'công ty đóng tổng cộng 21,5% tiền lương làm căn cứ đóng')
    worker_share = ('Riêng người lao động đóng theo căn cứ của từng loại.' if salary and salary > 20 * REFERENCE_LEVEL else
                    'Riêng người lao động bị trừ 10,5%.')
    return (f'{_EMPLOYER_RULE} Như vậy, {total}. '
            'Trong đó, bảo hiểm xã hội 17,5%, bảo hiểm y tế 3%, bảo hiểm thất nghiệp 1%. '
            f'Khoản này công ty tự trả, không trừ vào lương người lao động. {worker_share}' + amount)


def contribution_fact(text: str) -> str | None:
    """Tỷ lệ người lao động bị trừ lương để đóng BHXH, BHYT, BHTN."""
    if 'tự nguyện' in text.lower() or _FOREIGN.search(text) or _PENSIONER.search(text):
        return None
    if (_EMPLOYER_PAYS.search(text) and _PERCENT.search(text) and (_INSURANCE.search(text) or _RATE_FOR_ME.search(text))
            and not _DEDUCT.search(text) and not _CONTRIB_RATE.search(text) and not _WORKER_SHARE.search(text)):
        return _employer_contribution(text)
    if re.search(r'nhận (?:tiền |trợ cấp )*thất nghiệp', text, re.I) and not _DEDUCT.search(text):
        return None
    salary = salary_vnd(text)
    worker_pays = bool(salary and _INSURANCE.search(text) and _WORKER_PAYS.search(text) and not _RECEIVES.search(text))
    if not (_CONTRIB_RATE.search(text) or worker_pays or (_DEDUCT.search(text) and _INSURANCE.search(text)
                                                          and _PERCENT.search(text))):
        return None
    total = ('đóng theo căn cứ của từng loại sau khi áp trần riêng' if salary and salary > 20 * REFERENCE_LEVEL else
             'bị trừ tổng cộng 10,5% tiền lương tháng làm căn cứ đóng')
    return ('Theo điểm a khoản 1 Điều 33 Luật Bảo hiểm xã hội số 41/2024/QH15, người lao động đóng 8% tiền lương tháng làm căn cứ đóng bảo hiểm xã hội. '
            'Khoản này vào quỹ hưu trí và tử tuất. '
            'Theo điểm a khoản 1 Điều 6 Nghị định số 188/2025/NĐ-CP, người lao động đóng 1,5% bảo hiểm y tế. '
            'Phần này bằng một phần ba của mức 4,5%. '
            'Theo khoản 1 Điều 4 Nghị định số 374/2025/NĐ-CP, người lao động là công dân Việt Nam đóng 1% bảo hiểm thất nghiệp. '
            f'Như vậy, người lao động là công dân Việt Nam làm việc theo hợp đồng lao động {total}. '
            'Khoản 3% vào quỹ ốm đau và thai sản do người sử dụng lao động đóng, theo Điều 34 Luật Bảo hiểm xã hội này. '
            'Khoản này không trừ vào lương người lao động.'
            + (_contribution_amounts(text, salary) if salary else ''))


def _say_months(months: int) -> str:
    years, rest = divmod(months, 12)
    return ' '.join(part for part in (f'{years} năm' if years else '', f'{rest} tháng' if rest else '') if part)


_NOW_AND_THEN = re.compile(r'(?<!\d)(\d{2})\s*tuổi\b.*?\b(?:đến|tới|khi|lúc)\b[^.?!\d]{0,12}(\d{2})\s*tuổi', re.I)


def _time_left(text: str, short: int) -> str:
    """"46 tuổi, đến lúc 57 tuổi đóng thêm có kịp không": so số năm còn lại với số năm còn thiếu (TT30 23/12)."""
    ages = _NOW_AND_THEN.search(text)
    left = int(ages[2]) - int(ages[1]) if ages else 0
    if left <= 0:
        return ''
    enough = 'đủ để đóng nốt số còn thiếu' if left * 12 >= short else 'không đủ để đóng nốt số còn thiếu theo từng tháng'
    return f'Từ {ages[1]} tuổi đến {ages[2]} tuổi còn {left} năm, {enough}. '


def pension_shortfall_fact(text: str, today: date | None = None) -> str | None:
    """Số năm đóng còn thiếu để đủ 15 năm hưởng lương hưu và các cách đóng cho đủ."""
    lower = text.lower()
    if not _PENSION.search(text) or 'thất nghiệp' in lower or _WITHDRAW.search(text):
        return None
    paid = paid_months(text)
    if paid is None:
        return None
    # Nghỉ hưu khi suy giảm khả năng lao động (Điều 65) cần từ đủ 20 năm đóng bắt buộc, không phải 15 năm.
    disability = bool(_DISABILITY.search(text))
    needed = DISABILITY_PENSION_MONTHS if disability else MIN_PENSION_MONTHS
    if paid >= needed:
        return None
    if disability:
        return ('Theo Điều 65 Luật Bảo hiểm xã hội số 41/2024/QH15, nghỉ hưu khi suy giảm khả năng lao động cần đủ thời gian đóng. '
                'Người lao động phải đóng bảo hiểm xã hội bắt buộc từ đủ 20 năm trở lên. '
                f'Như vậy, chưa được nghỉ hưu sớm vì đã đóng {_say_months(paid)}, còn thiếu {_say_months(needed - paid)} để đủ 20 năm. Điều kiện hưởng '
                'lương hưu thông thường tại Điều 64 là đủ tuổi nghỉ hưu và có từ đủ 15 năm đóng bảo hiểm xã hội.')
    short = MIN_PENSION_MONTHS - paid
    # Khoản 7 Điều 33 chỉ cho đóng một lần khi thiếu tối đa 06 tháng: thiếu nhiều hơn thì nói rõ là không áp dụng (d1 S010 dẫn nhầm).
    rule = 'Theo khoản 7 Điều 33 Luật này, còn thiếu tối đa 06 tháng đóng bắt buộc thì được đóng tiếp một lần cho số tháng còn thiếu. '
    if short > 6:
        rule = ('Người đã chấm dứt đóng bảo hiểm xã hội bắt buộc có quyền đóng tiếp bảo hiểm xã hội tự nguyện. '
                'Theo khoản 1 Điều 7 Nghị định số 159/2025/NĐ-CP, người tham gia tự nguyện đã đủ tuổi nghỉ hưu được đóng một lần nếu thiếu không quá 5 năm. '
                'Khoản đóng này để đủ 15 năm. '
                'Cách đóng một lần tại khoản 7 Điều 33 Luật này chỉ dành cho người thiếu tối đa 06 tháng, nên không áp dụng ở đây. ')
    if short <= 6:
        verdict = ('Người này được đóng tiếp một lần cho số tháng còn thiếu để hưởng lương hưu. '
                   'Mức đóng bằng tổng mức đóng của người lao động và người sử dụng lao động trước khi nghỉ việc.')
    elif short <= 60:
        verdict = ('Người đã nghỉ việc có thể đóng tiếp bảo hiểm xã hội tự nguyện. Người còn đi làm thì tiếp tục đóng bắt buộc. '
                   'Người tham gia tự nguyện đã đủ tuổi nghỉ hưu thì được đóng một lần '
                   'cho số năm còn thiếu để đủ 15 năm và hưởng lương hưu.')
    else:
        verdict = ('Người đã nghỉ việc có thể đóng tiếp bảo hiểm xã hội tự nguyện cho đến khi đủ 15 năm. '
                   'Người còn đi làm thì tiếp tục đóng bắt buộc. Số còn thiếu trên 5 năm nên chưa thể đóng một '
                   'lần cho đủ.')
    return ('Theo khoản 1 Điều 64 Luật Bảo hiểm xã hội số 41/2024/QH15, người lao động đóng từ đủ 15 năm được hưởng lương hưu khi đủ tuổi nghỉ hưu. '
            f'{rule}Như vậy, đã đóng {_say_months(paid)} thì còn thiếu {_say_months(short)} nên chưa được hưởng lương hưu. {_time_left(text, short)}{verdict}'
            + _until_retirement(text, paid, today or date.today()))


_PAYS_ON = re.compile(r'đóng\s+(?:tiếp|liên tục|đều|mãi|hoài)[^.?!]{0,25}(?:đến|tới|cho đến|khi)|(?:đến|tới) (?:khi|lúc|tuổi) (?:nghỉ|về) hưu', re.I)


def _until_retirement(text: str, paid: int, today: date) -> str:
    """Đang thiếu năm nhưng đóng liên tục tới tuổi nghỉ hưu thì được bao nhiêu (x1 23/12)."""
    male = _asker_sex(text)
    numbers = _projection_numbers(text, _say_years(paid), male, today) if male is not None and _PAYS_ON.search(text) else None
    if numbers is None:
        return ''
    _, year, total = numbers
    who = 'lao động nam' if male else 'lao động nữ'
    if total < MIN_PENSION_MONTHS / 12:
        return f' Cụ thể, đóng liên tục đến khi đủ tuổi nghỉ hưu năm {year} thì {who} có khoảng {_num(total)} năm, vẫn chưa đủ 15 năm.'
    rate, salary = _pension_rate(total, male), salary_vnd(text)
    return (f' Theo khoản 1 Điều 66 Luật này, {"nam đóng đủ 20 năm được 45%" if male else "nữ đóng đủ 15 năm được 45%"}, sau đó mỗi năm thêm 2%, tối đa 75%. '
            f'Cụ thể, đóng liên tục đến khi đủ tuổi nghỉ hưu năm {year} thì {who} có khoảng {_num(total)} năm, tỷ lệ lương hưu là {_num(rate)}%.'
            + (f' Lương hưu khoảng {_vnd(salary * rate / 100)} mỗi tháng.' if salary else ''))


_RATE_ASK = re.compile(r'phần trăm|%|tỷ lệ|tỉ lệ', re.I)
_AMOUNT_ASK = re.compile(r'tính (?:giúp )?lương hưu|lương hưu (?:và|với|cùng|kèm) [^.?!]{0,45}bao nhiêu(?!\s*(?:năm|tuổi))|ngoài lương hưu|lương hưu (?:(?:hằng |mỗi |một )?tháng )?(?:được |là |sẽ |nhận )*'
                         r'(?:bao nhiêu|mấy)|bao nhiêu (?:tiền|lương hưu)|lương hưu của (?:tôi|em|mình) (?:được )?bao nhiêu'
                         r'|(?:nghỉ|về) hưu[^.?!]{0,30}\b(?:được|nhận|hưởng|lĩnh|lãnh)\s+(?:khoảng\s+|tầm\s+)?bao nhiêu(?!\s*(?:năm|tháng|ngày|tuổi|phần|%))'
                         r'|(?:nghỉ|về) hưu[^.?!]{0,40}trợ cấp (?:một|1) lần', re.I)
# "bình quân lương đã điều chỉnh" là cách tính bình quân, không hỏi mức điều chỉnh lương hưu (tầng A 29/11).
_RATE_NOT = re.compile(r'tăng|điều chỉnh lương hưu|lương hưu[^.?!]{0,20}điều chỉnh', re.I)
_MALE = re.compile(r'(?<!việt )\b(?:nam|đàn ông|anh|ông|chồng|bố|cha|thầy(?! cô)|ba (?:tôi|mình|em(?! bé)))\b', re.I)
_FEMALE = re.compile(r'\b(?:nữ|phụ nữ|chị|bà|vợ|mẹ|cô giáo)\b', re.I)
# "Chào anh", "anh ơi", "nhờ chị": gọi người nghe, không nói giới tính người hỏi (M6 lỗi 14).
_ADDRESSEE = re.compile(r'\b(?:chào|cảm ơn|cám ơn|nhờ|hỏi|thưa)\s+(?:anh|chị|ông|bà)\b|\b(?:anh|chị|ông|bà)\s+ơi\b', re.I)


def _pension_rate(years: float, male: bool) -> float:
    if male:
        rate = 40 + (years - 15) if years < 20 else 45 + 2 * (years - 20)
    else:
        rate = 45 + 2 * (years - 15)
    return min(rate, 75)


# C15 MOC01: "sau này lương hưu được bao nhiêu" là hỏi tỷ lệ lúc nghỉ hưu (chỉ dự tính khi biết tuổi).
_LATER = re.compile(r'đóng thêm|đóng tiếp|tiếp tục đóng|nghỉ hưu[^.?!,;]{0,20}năm nào|sau này|về hưu|'
                    r'(?:khi|lúc) (?:nghỉ hưu|đủ tuổi)', re.I)


def _projection_numbers(text: str, years: int, male: bool, today: date) -> tuple[int, int, int] | None:
    """(tuổi, năm đủ tuổi nghỉ hưu, tổng năm đóng lúc đó) khi hỏi đóng tiếp/sau này và nêu đúng một tuổi."""
    if not _LATER.search(text):
        return None
    ages = {int(match.group(1)) for match in _PERSON_AGE.finditer(text)}
    if len(ages) != 1:
        return None
    age = ages.pop()
    sex = 'nam' if male else 'nu'
    year = today.year
    def need_months(at_year):
        need_years, need_extra = retirement_age(sex, at_year)
        return need_years * 12 + need_extra

    while (age + year - today.year) * 12 < need_months(year):
        year += 1
    if year == today.year:
        return None
    return age, year, years + year - today.year


def _projection(text: str, years: int, male: bool, today: date) -> tuple[str, str]:
    """(căn cứ, kết luận) khi hỏi đóng tiếp/năm nghỉ hưu; nghề nặng nhọc và bảo lưu chỉ thêm khi được nhắc đến.

    C16b: tỷ lệ khi nghỉ hưu đứng ngay sau tỷ lệ hiện tại trong phần "Như vậy"; để ở câu "Cụ thể" xa phía sau thì
    Gemini chỉ giữ một trong hai.
    """
    numbers = _projection_numbers(text, years, male, today)
    if numbers is None:
        return '', ''
    age, year, later = numbers
    sex = 'nam' if male else 'nu'
    now_rate, later_rate = _pension_rate(years, male), _pension_rate(later, male)
    rule = (f' Theo khoản 2 Điều 169 Bộ luật Lao động số 45/2019/QH14, tuổi nghỉ hưu bình thường tính theo từng năm. '
            f'Năm {year}, lao động {"nam" if male else "nữ"} nghỉ hưu khi {_say(retirement_age(sex, year))}')
    work = re.sub(r'(?:không|chưa)\s+(?:làm\s+)?(?:nghề\s+|công việc\s+)?'
                  r'(?:nặng nhọc|độc hại|nguy hiểm)(?:\s*(?:,|và)?\s*(?:độc hại|nguy hiểm))*', '', text, flags=re.I)
    if re.search(r'nặng nhọc|độc hại|nguy hiểm', work, re.I):
        rule += ('. Theo khoản 3 Điều 169 Bộ luật này, người làm nghề, công việc nặng nhọc, độc hại, nguy hiểm có thể nghỉ hưu thấp hơn không quá 05 tuổi. '
                 'Theo điểm b khoản 1 Điều 64 Luật Bảo hiểm xã hội này, cần có từ đủ 15 năm đóng bắt buộc khi làm nghề, công việc thuộc danh mục đó')
    rule += '.'
    preservation = ''
    if re.search(r'nghỉ việc|nghỉ bây giờ|bảo lưu', text, re.I):
        rule += (' Theo Điều 71 Luật Bảo hiểm xã hội này, người nghỉ việc mà chưa hưởng bảo hiểm xã hội '
                 'một lần hoặc trợ cấp hằng tháng thì được bảo lưu thời gian đóng.')
        preservation = ('. Nếu nghỉ việc bây giờ và không rút một lần thì thời gian đóng được bảo lưu, đến tuổi vẫn '
                        f'hưởng {_num(now_rate)}%')
    return rule, (f' Người {age} tuổi năm {today.year} sẽ đủ tuổi nghỉ hưu vào khoảng năm {year}. Còn nếu tiếp tục đóng '
                  f'thêm đến lúc đó, tổng khoảng {_num(later)} năm, tỷ lệ là {_num(later_rate)}%{preservation}.')


# "đã đóng 15 năm thì được hưởng bao nhiêu phần trăm": không nói chữ lương hưu vẫn là hỏi tỷ lệ lương hưu (buổi thử
# 22/12), trừ khi câu nhắc chế độ khác hoặc hỏi mức phải đóng.
_RATE_BY_YEARS = re.compile(r'(?:được|hưởng|nhận)\b[^.?!]{0,25}?(?:bao nhiêu|mấy|\d{1,2})\s*(?:phần trăm|%)', re.I)
_OTHER_BENEFIT = re.compile(r'thất nghiệp|y tế|bhyt|bhtn|khám|\bbệnh\b|điều trị|nằm viện|\bốm\b|tai nạn|'
                            r'trợ cấp|tử tuất|mai táng|dưỡng sức|\bcon\b|(?:phải|cần|đang|bị)\s+(?:đóng|trừ)', re.I)


def _asks_pension_rate(text: str) -> bool:
    if _PENSION.search(text):
        return True
    return bool(_PAY.search(text) and _RATE_BY_YEARS.search(text)
                and not _OTHER_BENEFIT.search(text) and not _BIRTH.search(text))


def _too_young(text: str, sexes: list[str], today: date) -> str:
    """Câu nhắc khi người hỏi chắc chắn chưa đủ tuổi: có tỷ lệ nhưng chưa được nhận lương hưu ngay."""
    ages = {int(match.group(1)) for match in _PERSON_AGE.finditer(text)}
    if len(ages) != 1:
        return ''
    age = ages.pop()
    years = {sex: retire_year(sex, age, today.year) for sex in sexes}
    if min(years.values()) == today.year or any(age + 1 >= retirement_age(sex, today.year)[0] for sex in sexes):
        return ''
    when = ', '.join(f'{"nam" if sex == "nam" else "nữ"} khoảng năm {year}' for sex, year in years.items())
    return f' Người {age} tuổi thì chưa đủ tuổi nghỉ hưu nên chưa được nhận lương hưu ngay. Đủ tuổi nghỉ hưu: {when}.'


# "đủ tuổi thì được những khoản gì" (v1 V03).
_ALL_DUE = re.compile(r'(?:đủ tuổi|nghỉ hưu|về hưu)[^?]*\b(?:được|nhận|hưởng)\s+(?:(?:hưởng|nhận|những|các)\s+)*(?:(?:khoản|chế độ|quyền lợi)\s+)?(?:gì|nào)\b', re.I)


def _rate_case(text: str) -> tuple[int | None, float, bool, bool] | None:
    """(lương, số năm tính hưởng, nam, nữ) khi câu hỏi tỷ lệ lương hưu theo số năm đóng; None nếu không phải."""
    salary = salary_vnd(text)
    due = salary and _ALL_DUE.search(text) and not _OTHER_BENEFIT.search(text) and not _BIRTH.search(text)
    # Chưa nói mức lương vẫn cho tỷ lệ, rồi hỏi lại mức bình quân (M07 23/12: "còn bố tôi" mất hẳn 44%).
    asks = _RATE_ASK.search(text) or (_AMOUNT_ASK.search(text) and (salary or not _OWN_PAYMENT_ASK.search(text))) or due
    if not (asks and (due or _asks_pension_rate(text))) or _RATE_NOT.search(text):
        return None
    if _DISABILITY.search(text) or _WITHDRAW.search(text):
        return None
    paid = paid_months(text)
    if paid is None or paid < MIN_PENSION_MONTHS:
        return None
    years = _say_years(paid)
    asker = _ADDRESSEE.sub(' ', text)
    male, female = bool(_MALE.search(asker)), bool(_FEMALE.search(asker))
    return salary, years, male, female


_MORE_YEARS = re.compile(r'\bđóng\s+(?:thêm|tiếp)\s+(\d{1,2})\s*năm\b(?!\s*(?:rưỡi|\d))', re.I)


def pension_rate_fact(text: str, today: date | None = None) -> str | None:
    """Tỷ lệ lương hưu theo số năm đóng và giới tính (khoản 1 Điều 66); Gemini không tự cộng 2% mỗi năm."""
    case = _rate_case(text)
    if case is None:
        return None
    salary, years, male, female = case
    paid = paid_months(text)
    time, odd = f'{_num(years)} năm', ''
    if paid % 12:
        time = f'{_say_months(paid)}, tính là {time},'
        odd = (' Theo khoản 6 Điều 5 Luật này, khi tính mức hưởng, tháng lẻ từ 01 đến 06 tháng là nửa năm. '
               'Từ 07 đến 11 tháng là một năm.')
    if male != female:
        who = 'lao động nam' if male else 'lao động nữ'
        result = f'{who} đóng {time} thì tỷ lệ lương hưu là {_num(_pension_rate(years, male))}%'
        if male and years < 20:
            rule = ('lao động nam đóng từ đủ 15 năm đến dưới 20 năm có mức khởi đầu là 40%. '
                    'Mức này tương ứng 15 năm, sau đó mỗi năm tính thêm 1%')
        else:
            rule = (f'lương hưu hằng tháng của {who} có mức khởi đầu là 45%. '
                    f'Mức này tính trên bình quân tiền lương làm căn cứ đóng bảo hiểm xã hội, tương ứng {20 if male else 15} năm đóng. '
                    'Sau đó cứ thêm mỗi năm đóng thì tính thêm 2%. Mức tối đa bằng 75%')
    else:
        result = (f'đóng {time} thì lao động nữ có tỷ lệ lương hưu {_num(_pension_rate(years, False))}%, lao động nam '
                  f'{_num(_pension_rate(years, True))}%')
        rule = ('lương hưu hằng tháng của lao động nữ có mức khởi đầu là 45%, tương ứng 15 năm đóng. '
                'Lao động nam có mức khởi đầu bằng 45%, tương ứng 20 năm đóng. '
                'Các mức này tính trên bình quân tiền lương làm căn cứ đóng bảo hiểm xã hội. '
                'Sau đó cứ thêm mỗi năm đóng thì tính thêm 2%. Mức tối đa bằng 75%. '
                'Lao động nam đóng từ đủ 15 năm đến dưới 20 năm thì bằng 40% tương ứng 15 năm. Sau đó mỗi năm tính thêm 1%')
    basis, later = _projection(text, years, male, today or date.today()) if male != female else ('', '')
    more = _MORE_YEARS.search(normalize(text)) if not later else None
    if more and paid % 12 == 0 and male == female:
        # Đã hỏi cả nữ lẫn nam rồi mới "nếu đóng thêm 2 năm nữa": nêu kết quả của cả hai.
        before = f'Đóng {time} thì lao động nữ được {_num(_pension_rate(years, False))}%, lao động nam được {_num(_pension_rate(years, True))}%'
        years += int(more[1])
        rule += f'. {before}'
        result = (f'đóng thêm {int(more[1])} năm thành {_num(years)} năm thì lao động nữ có tỷ lệ lương hưu {_num(_pension_rate(years, False))}%, '
                  f'lao động nam {_num(_pension_rate(years, True))}%')
    elif more and paid % 12 == 0:
        # "nếu đóng thêm 3 năm nữa": kết quả là của tổng số năm, không phải số năm hiện có (r1 R01).
        before, years = f'{_num(_pension_rate(years, male))}% khi đóng {time}', years + int(more[1])
        result = (f'{who} đóng thêm {int(more[1])} năm thành {_num(years)} năm thì tỷ lệ lương hưu là {_num(_pension_rate(years, male))}%, '
                  f'so với {before}')
        if male:
            rule = ('lương hưu hằng tháng của lao động nam có mức khởi đầu là 45%, tương ứng 20 năm đóng. Sau đó mỗi năm tính thêm 2%, tối đa 75%. '
                    'Lao động nam đóng từ đủ 15 năm đến dưới 20 năm thì bằng 40% tương ứng 15 năm. Sau đó mỗi năm tính thêm 1%')
    sexes = ['nam', 'nu'] if male == female else ['nam' if male else 'nu']
    young = '' if later or _PENSION.search(text) else _too_young(text, sexes, today or date.today())
    continuation = ('. Khi đó, nếu tiếp tục đóng thêm thì tỷ lệ tính theo tổng số năm đóng khi nghỉ hưu'
                    if _LATER.search(text) and not later and not more else '')
    # Chỉ đóng tự nguyện thì cùng tỷ lệ nhưng nằm ở Điều 99.
    law = 'khoản 1 Điều 99' if re.search(r'tự nguyện', text, re.I) and not re.search(r'bắt buộc|công ty|đi làm', text, re.I) else 'khoản 1 Điều 66'
    return (f'Theo {law} Luật Bảo hiểm xã hội số 41/2024/QH15, {rule}.{odd}{basis} '
            f'Như vậy, {result}.{young}{later} Tỷ lệ tính trên mức bình quân tiền lương làm căn cứ đóng bảo hiểm xã hội, khi đủ điều kiện hưởng lương hưu{continuation}.'
            + (_pension_amount(salary, years, male, female) if salary else
               ' Muốn ra số tiền thì cần biết mức bình quân tiền lương đóng bảo hiểm xã hội.' if not _RATE_ASK.search(text) else '')
            + _extra_years_allowance(salary, years, male, female, bool(_ONE_TIME_ASK.search(text))))


_ONE_TIME_ASK = re.compile(r'trợ cấp (?:một|1) lần|ngoài lương hưu', re.I)


def _extra_years_allowance(salary, years, male, female, asked=False) -> str:
    """Trợ cấp một lần khi nghỉ hưu cho số năm đóng trên 35 (nam), 30 (nữ): 0,5 lần bình quân mỗi năm (Điều 68)."""
    if male == female:
        return ''
    extra = years - (35 if male else 30)
    if extra <= 0:
        return (f' Theo Điều 68 Luật này, đóng {_num(years)} năm là chưa quá {35 if male else 30} năm của lao động {"nam" if male else "nữ"} '
                'nên không có trợ cấp một lần khi nghỉ hưu.' if asked else '')
    return (f' Theo Điều 68 Luật này, {"lao động nam đóng trên 35" if male else "lao động nữ đóng trên 30"} năm còn được '
            f'trợ cấp một lần khi nghỉ hưu, mỗi năm cao hơn bằng 0,5 tháng bình quân. Phần cao hơn là {_num(extra)} năm '
            f'nên được thêm {_num(extra / 2)} tháng bình quân' + (f', là {_vnd(salary * extra / 2)}' if salary else '') + '.')


def _pension_amount(salary, years, male, female):
    """C6 M6-14 (29/11): số tiền đứng trước phép tính; chưa rõ giới tính thì nêu mức của cả nữ và nam."""
    if male != female:
        return (f' Cụ thể, lương hưu khoảng {_vnd(salary * _pension_rate(years, male) / 100)} mỗi tháng, bằng '
                f'{_num(_pension_rate(years, male))}% của mức bình quân tiền lương làm căn cứ đóng {_vnd(salary)}.')
    return (f' Cụ thể, lương hưu khoảng {_vnd(salary * _pension_rate(years, False) / 100)} mỗi tháng nếu là lao động nữ. '
            f'Nếu là lao động nam thì khoảng {_vnd(salary * _pension_rate(years, True) / 100)} mỗi tháng. '
            f'Các mức này tính trên bình quân tiền lương làm căn cứ đóng {_vnd(salary)}.')


_DISABILITY_PERCENT = re.compile(r'suy giảm(?:\s+(?:khả năng|sức)(?:\s+(?:lao động|khỏe|khoẻ))?)?\s*(?:là|từ|khoảng)?\s*(\d{1,3})\s*%', re.I)
_PAID_DURATION = (r'(?<![\d.,/])\d{1,2}(?:[.,]\d+)?\s*năm(?:\s+rưỡi)?'
                  r'(?:\s*(?:và\s*)?\d{1,2}\s*tháng)?|(?<![\d.,/])\d{1,3}\s*tháng')
_COMPULSORY_TIME = re.compile(r'(?P<before>' + _PAID_DURATION + r')\s+(?:(?:đóng|bảo hiểm xã hội|bhxh)\s+)*bắt buộc'
                              r'|bắt buộc\s+(?:(?:là|được|đã|tổng cộng)\s+)?(?P<after>' + _PAID_DURATION + r')', re.I)
_SPECIAL_JOB_TIME = re.compile(r'(?P<duration>' + _PAID_DURATION + r')\s+làm\s+(?:nghề|công việc)\s+'
                               r'đặc biệt nặng nhọc[^.!?;]{0,70}?thuộc danh mục', re.I)


def _compulsory_months(text: str) -> int | None:
    """Tách thời gian bắt buộc khi câu đã nêu riêng, không lấy tổng gồm cả tự nguyện."""
    found = _COMPULSORY_TIME.search(text)
    if found:
        return paid_months('đóng ' + (found.group('before') or found.group('after')))
    return None


def _asker_sex(text: str) -> bool | None:
    """True nếu người hỏi là nam, False nếu nữ, None nếu không rõ ("Chào anh" là gọi người nghe)."""
    asker = _ADDRESSEE.sub(' ', text)
    male, female = bool(_MALE.search(asker)), bool(_FEMALE.search(asker))
    return male if male != female else None


# "chờ thêm 1 năm nữa mới nghỉ": tính ở năm đó, tuổi khi đó; thời gian đóng giữ nguyên vì người hỏi không nói đóng tiếp.
_WAITS = re.compile(r'\b(?:(?:chờ|đợi|để|hoãn)\s+(?:thêm\s+)?|sau\s+(?:thêm\s+)?(?=\d\s*năm nữa))(\d)\s*năm\b')
_MINE_TIME = re.compile(r'hầm lò[^.?!,;]{0,15}?(?:được |đã )?\b(\d{1,2})\s*năm|(\d{1,2})\s*năm[^.?!,;]{0,45}hầm lò', re.I)


def _this_person(text: str) -> str:
    """"lao động nam 48 tuổi này" để lời đáp nói đúng về người hỏi, không chỉ nhắc quy định chung."""
    male, ages = _asker_sex(text), {match.group(1) for match in _PERSON_AGE.finditer(text)}
    who = {True: 'lao động nam', False: 'lao động nữ', None: 'người'}[male]
    return who + (f' {ages.pop()} tuổi' if len(ages) == 1 else '') + ' này'


def _worked_in_mine(text: str) -> bool:
    """Làm hầm lò từ đủ 15 năm."""
    match = _MINE_TIME.search(text)
    return bool(match and int(match.group(1) or match.group(2)) >= 15)


_EARLY_YEARS = re.compile(r'(?:sớm|trước tuổi)\s+(?:khoảng\s+)?(\d{1,2})\s*(?:năm|tuổi)|trước\s+(\d{1,2})\s*(?:năm|tuổi)', re.I)


def _disability_by_early_years(early: int, level: int, paid: int, male: bool, salary) -> str:
    """"về hưu sớm 2 năm do suy giảm 65%": không cần tuổi vẫn tính được mức giảm."""
    limit = 5 if level < 81 else 10
    if early > limit:
        return f'Như vậy, suy giảm {level}% chỉ được nghỉ sớm tối đa {limit} tuổi nên chưa thể nghỉ sớm {early} năm.'
    base = _pension_rate(_say_years(paid), male)
    rate = base - 2 * early
    return (f'Như vậy, nghỉ hưu sớm {early} năm thì tỷ lệ lương hưu còn {_num(rate)}%'
            + (f'. Số tiền khoảng {_vnd(salary * rate / 100)} mỗi tháng' if salary else '')
            + f'. Cụ thể, đóng {_say_months(paid)} thì tỷ lệ thông thường là {_num(base)}%, nghỉ sớm {early} năm bị giảm {2 * early}%.')


_EARLY_CUT_ASK = re.compile(r'^(?=.*(?:trước tuổi|(?:nghỉ|về) hưu sớm|(?:nghỉ|về) sớm))(?=.*(?:nghỉ|về) hưu)(?=.*\b(?:trừ|giảm|mất)\b[^.?!]{0,30}(?:bao nhiêu|mấy|%|phần trăm))', re.I | re.S)


def early_cut_fact(text: str, today: date | None = None) -> str | None:
    """Nghỉ hưu trước tuổi bị giảm bao nhiêu phần trăm khi chưa nói lý do nghỉ sớm (khoản 3 Điều 66)."""
    if not _EARLY_CUT_ASK.search(text) or _DISABILITY.search(text) or re.search(r'nặng nhọc|độc hại|nguy hiểm|tinh giản|nghị định', text, re.I):
        return None
    today, male, told = today or date.today(), _asker_sex(text), _EARLY_YEARS.search(text)
    ages = {(int(m.group(1)), int(m.group(2) or 0)) for m in _PERSON_AGE.finditer(text)}
    early = int(told[1] or told[2]) * 12 if told else None
    if early is None and male is not None and len(ages) == 1:
        years, months = ages.pop()
        normal = retirement_age('nam' if male else 'nu', today.year)
        early = max(normal[0] * 12 + normal[1] - years * 12 - months, 0)
    rule = ('Theo khoản 3 Điều 66 Luật Bảo hiểm xã hội số 41/2024/QH15, người nghỉ hưu trước tuổi do suy giảm khả năng lao động bị giảm 2% cho mỗi năm nghỉ trước tuổi. '
            'Lẻ dưới 06 tháng thì không giảm, từ đủ 06 tháng đến dưới 12 tháng thì giảm 1%. '
            'Theo khoản 1 Điều 65 Luật này, phải đóng bắt buộc từ đủ 20 năm và suy giảm từ 61% trở lên mới được nghỉ theo diện này.')
    if not early:
        return f'{rule} Như vậy, mỗi năm nghỉ hưu trước tuổi bị giảm 2% tỷ lệ lương hưu.'
    cut = 2 * (early // 12) + (1 if early % 12 >= 6 else 0)
    paid, result = paid_months(text), f'nghỉ hưu trước tuổi {_say_months(early)} thì bị giảm {cut}%'
    if early > 120:
        return f'{rule} Như vậy, mỗi năm nghỉ hưu trước tuổi bị giảm 2% tỷ lệ lương hưu. Chỉ được nghỉ sớm tối đa 10 tuổi.'
    if paid and paid >= DISABILITY_PENSION_MONTHS and male is not None:
        base = _pension_rate(_say_years(paid), male)
        result += f', từ {_num(base)}% còn {_num(base - cut)}%'
    return f'{rule} Như vậy, {result}, nếu đủ điều kiện nghỉ sớm vì suy giảm khả năng lao động.'


def disability_pension_fact(text: str, today: date | None = None) -> str | None:
    """Nghỉ hưu khi suy giảm khả năng lao động (Điều 65) và mức giảm 2% mỗi năm nghỉ trước tuổi (khoản 3 Điều 66).

    Tầng C7 29/11: thiếu dữ kiện này thì tìm luật lấy nhầm Điều 219 Bộ luật Lao động (sửa Luật BHXH 2014 cũ)."""
    percent = _DISABILITY_PERCENT.search(text)
    if not percent or _WITHDRAW.search(text):
        return None
    # "nghỉ bây giờ được bao nhiêu phần trăm" (câu khó 23/12): nghỉ sớm vì suy giảm, trừ khi do tai nạn lao động, bệnh nghề nghiệp.
    if not (_PENSION.search(text) or (re.search(r'\bnghỉ\b', text, re.I) and _RATE_BY_YEARS.search(text)
                                      and not _OTHER_BENEFIT.search(text))):
        return None
    paid, miner = paid_months(text), _worked_in_mine(text)
    if paid is None and miner and int(percent.group(1)) >= 61:
        return ('Theo điểm c khoản 1 Điều 65 Luật Bảo hiểm xã hội số 41/2024/QH15, có trường hợp nghỉ hưu sớm không giới hạn tuổi. '
                'Người đó đủ 15 năm làm nghề đặc biệt nặng nhọc thuộc danh mục và suy giảm khả năng lao động từ 61%. '
                f'Như vậy, {_this_person(text)} được nghỉ hưu ngay nếu đã đóng bảo hiểm xã hội bắt buộc từ đủ 20 năm. '
                'Trường hợp này không giới hạn tuổi. Chưa đủ 20 năm đóng thì chưa được nghỉ theo Điều 65. '
                'Cần biết đã đóng bảo hiểm xã hội bắt buộc bao nhiêu năm.')
    if paid is None or paid < DISABILITY_PENSION_MONTHS:
        return None
    rule = ('Theo khoản 1 Điều 65 Luật Bảo hiểm xã hội số 41/2024/QH15, người nghỉ hưu do suy giảm khả năng lao động cần đóng bắt buộc đủ thời gian. '
            'Thời gian cần từ đủ 20 năm trở lên để hưởng lương hưu với mức thấp hơn. '
            'Nếu suy giảm từ 61% đến dưới 81%, tuổi được thấp hơn tối đa 05 tuổi so với tuổi nghỉ hưu bình thường. '
            'Nếu suy giảm từ 81% trở lên, tuổi được thấp hơn tối đa 10 tuổi. '
            'Theo khoản 3 Điều 66 Luật này, lương hưu tính như thông thường, rồi giảm theo thời gian nghỉ trước tuổi. '
            + {True: 'Lao động nam hưởng 45% cho 20 năm đóng. ', False: 'Lao động nữ hưởng 45% cho 15 năm đóng. ',
               None: 'Lao động nữ hưởng 45% cho 15 năm đóng. Lao động nam hưởng 45% cho 20 năm đóng. '}[_asker_sex(text)] +
            'Mỗi năm thêm 2%, tối đa 75%. Cứ mỗi năm nghỉ hưu trước tuổi thì giảm 2%. '
            'Thời gian nghỉ trước tuổi dưới 06 tháng thì không giảm. Từ đủ 06 tháng đến dưới 12 tháng thì giảm 1%.')
    if paid % 12:
        rule += (' Theo khoản 6 Điều 5 Luật này, khi tính mức hưởng, tháng lẻ từ 01 đến 06 tháng được tính là nửa năm. '
                 'Từ 07 đến 11 tháng được tính là một năm.')
    compulsory = _compulsory_months(text)
    if compulsory is not None and compulsory < DISABILITY_PENSION_MONTHS:
        return (f'{rule} Như vậy, mới có {_say_months(compulsory)} đóng bắt buộc, chưa đủ 20 năm đóng bắt buộc. '
                'Thời gian tự nguyện không thay thế điều kiện này nên chưa đủ điều kiện hưởng lương hưu theo Điều 65.')
    level, male = int(percent.group(1)), _asker_sex(text)
    ages = {(int(m.group(1)), int(m.group(2) or 0)) for m in _PERSON_AGE.finditer(text)}
    if level < 61:
        return (f'{rule} Như vậy, suy giảm khả năng lao động {level}% chưa đến mức 61% nên không nghỉ hưu trước tuổi '
                'theo Điều 65.')
    job = _SPECIAL_JOB_TIME.search(text)
    special = bool(job and not re.search(r'(?:không|chưa)\s+(?:có\s+|đủ\s+)*$', text[:job.start()], re.I)
                   and paid_months('đóng ' + job.group('duration')) >= 15 * 12)
    lower = 10 if miner else 5
    if miner:
        special = True
        rule += (' Theo điểm c khoản 1 Điều 65 Luật này, đủ 15 năm làm nghề đặc biệt nặng nhọc thuộc danh mục và suy giảm từ 61% thì không giới hạn tuổi. '
                 'Theo điểm c khoản 2 Điều 13 Nghị định số 158/2025/NĐ-CP, người khai thác than trong hầm lò có mốc tuổi tính giảm thấp hơn 10 tuổi.')
    elif special:
        rule += (' Theo điểm c khoản 1 Điều 65 Luật này, đủ 15 năm làm nghề đặc biệt nặng nhọc thuộc danh mục và suy giảm từ 61% thì không giới hạn tuổi. '
                 'Theo điểm b khoản 2 Điều 13 Nghị định số 158/2025/NĐ-CP, mốc tuổi tính giảm theo điểm b khoản 1 Điều 64 Luật này. '
                 'Mốc này thấp hơn 05 tuổi so với tuổi nghỉ hưu bình thường.')
    if special and male is None:
        # j1 J06: chưa rõ giới tính vẫn kết luận được vì không giới hạn tuổi; thiếu kết luận thì Gemini dẫn nhầm Điều 64.
        return ('Theo điểm c khoản 1 Điều 65 Luật Bảo hiểm xã hội số 41/2024/QH15, có trường hợp nghỉ hưu sớm không giới hạn tuổi. '
                'Người đó đóng bắt buộc từ đủ 20 năm, đủ 15 năm làm nghề đặc biệt nặng nhọc thuộc danh mục và suy giảm khả năng lao động từ 61%. '
                f'Như vậy, {_this_person(text)} được nghỉ hưu ngay vì đã đóng {_say_months(paid)}, đủ 15 năm làm nghề đó và suy giảm {level}%. '
                'Trường hợp này không giới hạn tuổi. Lương hưu thấp hơn mức thông thường vì nghỉ trước tuổi, theo khoản 3 Điều 66 Luật này. '
                'Cần biết giới tính để tính tỷ lệ.')
    told = _EARLY_YEARS.search(text)
    if male is not None and not ages and told and not special:
        return f'{rule} {_disability_by_early_years(int(told[1] or told[2]), level, paid, male, salary_vnd(text))}'
    if male is None or len(ages) != 1:
        return (f'{rule} Như vậy, cần biết giới tính và tuổi hiện nay của người hỏi để tính số năm nghỉ trước tuổi và '
                'tỷ lệ bị giảm.')
    years, months = ages.pop()
    today = today or date.today()
    waits = _WAITS.search(normalize(text))
    at_year = today.year + (int(waits.group(1)) if waits else 0)
    years += at_year - today.year
    normal = retirement_age('nam' if male else 'nu', at_year)
    reference_age = (normal[0] - lower, normal[1]) if special else normal
    early = max(reference_age[0] * 12 + reference_age[1] - (years * 12 + months), 0)
    limit = 60 if level < 81 else 120
    who = 'lao động nam' if male else 'lao động nữ'
    head = (f'Tuổi nghỉ hưu bình thường năm {at_year} của {who} là {_say(normal)}. Người {years} '
            f'tuổi{f" {months} tháng" if months else ""} nghỉ trước '
            f'{_say_months(early) if early else "0 tháng"}')
    if special:
        head = (f'Người hỏi đủ điều kiện theo điểm c khoản 1 Điều 65 khi nghỉ việc. '
                f'Mốc tuổi tính giảm năm {at_year} là {_say(reference_age)}. Người {years} tuổi'
                f'{f" {months} tháng" if months else ""} nghỉ trước {_say_months(early) if early else "0 tháng"}')
    if early > limit and not special:
        return (f'{rule} Như vậy, {head[:1].lower()}{head[1:]}. Cụ thể, suy giảm {level}% chỉ được nghỉ sớm tối đa {limit // 12} tuổi nên hiện chưa đủ điều kiện '
                f'nghỉ hưu theo Điều 65, phải chờ thêm {_say_months(early - limit)}.')
    full, rest = divmod(early, 12)
    cut = 2 * full + (1 if rest >= 6 else 0)
    base = _pension_rate(_say_years(paid), male)
    rate = base - cut
    amount = salary_vnd(text)
    # C10 M6-06: hỏi "bao nhiêu phần trăm" thì Gemini viết lại câu "Cụ thể" quanh tỷ lệ và bỏ số tiền; câu "Như vậy"
    # thì giữ, nên tỷ lệ cuối cùng và số tiền nằm ở câu "Như vậy". Đứng đầu để 55% (chưa giảm) không bị nói thành kết quả.
    result = (f'nghỉ hưu trước tuổi năm {at_year} thì tỷ lệ lương hưu còn {_num(rate)}%'
              + (f'. Số tiền khoảng {_vnd(amount * rate / 100)} mỗi tháng' if amount else ''))
    if waits:
        # Phải nói rõ con số nào của lúc nào: e1 B05, C04 lấy tỷ lệ sau khi chờ làm tỷ lệ "bây giờ".
        now = disability_pension_fact(_WAITS.sub(' ', normalize(text)), today) or ''
        at_once = re.search(r'lương hưu còn ([\d,]+%)', now)
        result = (f'chờ thêm {waits.group(1)} năm, đến năm {at_year} mới nghỉ, thì tỷ lệ lương hưu là {_num(rate)}%'
                  + (f'. Số tiền khoảng {_vnd(amount * rate / 100)} mỗi tháng' if amount else '')
                  + (f'. Nghỉ ngay năm {today.year} thì tỷ lệ lương hưu là {at_once[1]}' if at_once
                     else f'. Nghỉ ngay năm {today.year} thì chưa đủ điều kiện'))
    return (f'{rule} Như vậy, {result}. {head}. Cụ thể, đóng {_say_months(paid)} thì tỷ lệ thông thường là {_num(base)}%, nghỉ trước tuổi bị giảm '
            f'{cut}%. Còn {_num(rate)}% mức bình quân tiền lương làm căn cứ đóng bảo hiểm xã hội'
            + (f' {_vnd(amount)}' if amount else '') + '.')


_DEATH = re.compile(r'\b(?:mất|qua đời|chết|từ trần|tạ thế)\b', re.I)
_ON_PENSION = re.compile(r'(?:đang|vẫn) (?:hưởng|nhận|lãnh|lĩnh|ăn) lương hưu', re.I)


# "tôi 70 tuổi đang hưởng lương hưu 6 triệu": thân nhân tự có lương hưu (khoản 3 Điều 86, M6 lỗi 13).
_OWN_PENSION = re.compile(r'(?:^|[.?!;,]\s*|\b(?:còn|nhưng|và)\s+)(?:tôi|em|mình)\b(?!\s+(?:tôi|em|mình)\b)'
                          r'(?:(?!\b(?:không|chưa|chồng|vợ|bố|mẹ|cha|con|ông|bà)\b)[^.?!;,]){0,30}?'
                          r'(?:đang|vẫn) (?:hưởng|nhận|lãnh|lĩnh) lương hưu'
                          r'(?:(?!\b(?:không|chưa)\b)[^.?!;,]){0,15}?\d', re.I)
_SENTENCE = re.compile(r'[;?!]|\.(?!\d)')
_DEATH_BEFORE_DATE = re.compile(_DEATH.pattern + r'(?:\s+(?:vào|hôm|ngày|tháng))*\s*$')
_DEATH_AFTER_DATE = re.compile(
    r'\s*,?\s*(?:(?:bố|mẹ|cha|ông|bà|chồng|vợ|người)\s+)?(?:(?:tôi|em|mình|ấy)\s+)?'
    r'(?:' + _ON_PENSION.pattern + r'\s+)?(?:(?:thì|đã|vừa|mới)\s+)*' + _DEATH.pattern)
_BENEFIT_BEFORE_DATE = re.compile(r'\b(?:tiền |trợ cấp )?tuất\b[^.;?!,\d]*(?:tháng|ngày|kỳ)\s*$')
_REFERENCE = re.compile(r'\b(?:(giả sử|giả định|nếu)\s+)?mức tham chiếu\b')
_DEATH_SCOPE = re.compile(r'\bth(?:áng)? (?:mất|chết)\b')
_BENEFIT_SCOPE = re.compile(r'\b(?:tháng|kỳ) hưởng\b')


def _survivor_periods(words, today):
    deaths, benefits = set(), set()
    for sentence in _SENTENCE.split(words):
        for m in date_mentions(sentence, today):
            if len(m.value) < 7 or date_is_bound(sentence, m.start, m.end):
                continue
            before, after = sentence[:m.start], sentence[m.end:]
            if (_DEATH_BEFORE_DATE.search(before)
                    or (re.fullmatch(r'\s*(?:(?:vào|hôm|ngày|tháng)\s+)*', before)
                        and _DEATH_AFTER_DATE.match(after))):
                deaths.add(m.value[:7])
            elif _BENEFIT_BEFORE_DATE.search(before):
                benefits.add(m.value[:7])
    death = next(iter(deaths)) if len(deaths) == 1 else None
    if death and not benefits:
        year, month = map(int, death.split('-'))
        benefits.add(f'{year + month // 12:04d}-{month % 12 + 1:02d}')
    benefit = next(iter(benefits)) if len(benefits) == 1 else None
    return death, benefit


def _assumed_reference(words, period, scope, today):
    values = set()
    for m in _REFERENCE.finditer(words):
        clause = re.split(r',(?!\s*(?:áp dụng |có hiệu lực |tính )?từ\b)|[;?!]|\.(?!\d)',
                          words[m.end():], maxsplit=1)[0]
        amount = next(money_mentions(clause), None)
        if amount is None:
            continue
        before, after = clause[:amount.start], clause[amount.end:]
        # Chỉ lấy trị số của chính cụm "mức tham chiếu", kể cả khi kỳ đứng sau số tiền.
        if not re.fullmatch(r'[\s:\d/.-]*(?:(?:tại|của|từ|ngày|tháng|th|kỳ|mất|chết|hưởng|là|bằng)[\s:\d/.-]*)*', before):
            continue
        period_text = before + ' ' + after
        death_scope = bool(_DEATH_SCOPE.search(period_text))
        benefit_scope = bool(_BENEFIT_SCOPE.search(period_text))
        if (death_scope and scope != 'death') or (benefit_scope and scope != 'benefit'):
            continue
        if not (m[1] or death_scope or benefit_scope):
            continue
        dates = list(date_mentions(period_text, today))
        if dates:
            if len(dates) != 1 or len(dates[0].value) < 7 or not period:
                continue
            at = dates[0].value[:7]
            since = re.search(r'\btừ(?: ngày| tháng)?\s*$', period_text[:dates[0].start])
            if date_is_bound(period_text, dates[0].start, dates[0].end) or (period < at if since else period != at):
                continue
        elif not (death_scope or benefit_scope):
            if scope != 'death' or re.search(r'\b(?:từ|tháng|năm|hiện nay)\b', period_text):
                continue
        values.add(int(amount.value))
    return next(iter(values)) if len(values) == 1 else None


def _reference_for_month(month):
    if month is None:
        return None
    try:
        from legal_calc.dates import DateRange
        from legal_calc.params import NoAuthority, POLICY
    except (ModuleNotFoundError, FileNotFoundError):
        return REFERENCE_LEVEL if month >= '2026-07' else None
    year, number = map(int, month.split('-'))
    at = DateRange.month(year, number)
    try:
        return POLICY.resolve('reference_link', at).value * POLICY.resolve('base_salary', at).value
    except NoAuthority:
        return None


def _has_date(words, today) -> bool:
    return bool(list(date_mentions(words, today)) or
                re.search(r'\b(?:ngày|tháng|năm|hôm|tuần)\s+(?:\d|trước|qua|sau|ngoái|này)', words))


def _survivor_amounts(text, today):
    words = normalize(text)
    death, benefit = _survivor_periods(words, today)
    undated = not _has_date(words, today)
    funeral_ref = _assumed_reference(words, death, 'death', today)
    if funeral_ref is not None:
        funeral = (f'Như vậy, nếu mức tham chiếu tháng mất là {_vnd(funeral_ref)} như người hỏi giả định, '
                   f'người lo mai táng nhận {_vnd(10 * funeral_ref)}. ')
    else:
        official = REFERENCE_LEVEL if undated else _reference_for_month(death)
        if official is None:
            funeral = 'Như vậy, cần đối chiếu mức tham chiếu áp dụng tại tháng mất để tính tiền mai táng. '
        else:
            condition = 'với mức tham chiếu tại tháng mất' if death else 'nếu tháng mất áp dụng mức từ ngày 01/7/2026'
            funeral = f'Như vậy, {condition}, người lo mai táng nhận {_vnd(10 * official)}. '
    if death and benefit and benefit <= death:
        return funeral + 'Theo khoản 3 Điều 87, kỳ hưởng tuất hằng tháng bắt đầu sớm nhất từ tháng liền sau tháng mất. '
    ref = _assumed_reference(words, benefit, 'benefit', today)
    if ref is None:
        ref = _reference_for_month(benefit)
    if ref is None and undated:
        # Chưa có kỳ hưởng: chỉ minh họa nếu kỳ đó cũng dùng mức giả định.
        ref = funeral_ref if funeral_ref is not None else REFERENCE_LEVEL
    if ref is None:
        return funeral + 'Cần đối chiếu mức tham chiếu của kỳ hưởng để tính tiền tuất hằng tháng. '
    period = f'tháng {int(benefit[5:])}/{benefit[:4]}' if benefit else 'kỳ hưởng'
    return (funeral + f'{_own_pension(text, ref)}Nếu {period} áp dụng mức tham chiếu {_vnd(ref)}, '
            f'mỗi thân nhân đủ điều kiện nhận tuất hằng tháng {_vnd(ref * 0.5)}. '
            f'Nếu không có người trực tiếp nuôi dưỡng thì nhận {_vnd(ref * 0.7)}. ')


_FUNERAL = re.compile(r'mai táng|ma chay|chôn cất', re.I)
_SURVIVOR = re.compile(r'\btuất\b|thân nhân', re.I)
# "vừa mất thì gia đình lấy một lần được bao nhiêu" (TT23 23/12) cũng là hỏi tuất một lần.
_ONE_TIME_SURVIVOR = re.compile(r'tuất (?:một|1) lần|\b(?:mất|qua đời|chết)\b[^.?!]{0,60}\b(?:gia đình|nhà|vợ con|thân nhân|người nhà)\b[^.?!]{0,30}(?:một|1) lần', re.I)
_PENSION_TIME = re.compile(r'(?<![\d.,/])(?:(\d{1,2})\s*năm)?\s*(?:(\d{1,3})\s*tháng)?\s*(?:thì|rồi|nay|mới)?\s*'
                           r'(?:(?:tôi|ông|bà|bố|mẹ|cụ|bị|ốm)\s+)*(?:mất|chết|qua đời)', re.I)
# "đang hưởng lương hưu 6 triệu được 3 năm": thời gian đã hưởng nói sau chữ lương hưu (p1 P02), không phải số năm đóng.
_DRAWN_TIME = re.compile(r'(?:hưởng|nhận|lãnh|lĩnh|ăn) lương hưu(?:(?!đóng|mất|chết|qua đời)[^.?!]){0,30}?\bđược\s+(?=\d)'
                         r'(?:(\d{1,2})\s*năm)?\s*(?:(\d{1,3})\s*tháng)?', re.I)
_LAW_2024 = 'Luật Bảo hiểm xã hội số 41/2024/QH15'


def _worker_survivor_fact(text: str) -> str | None:
    """Người đang đóng chết, hỏi tuất hằng tháng: đủ 15 năm đóng bắt buộc mới có (khoản 1 Điều 86, khoản 1 Điều 87)."""
    paid = paid_months(text)
    if paid is None or not re.search(r'tuất (?:hằng|hàng|mỗi) tháng', text, re.I):
        return None
    rule = (f'Theo khoản 1 Điều 87 {_LAW_2024}, mỗi thân nhân đủ điều kiện được trợ cấp tuất hằng tháng bằng 50% mức tham chiếu. '
            'Theo điểm a khoản 1 Điều 86 Luật này, người chết phải đóng bảo hiểm xã hội bắt buộc từ đủ 15 năm. '
            'Con được hưởng đến khi đủ 18 tuổi. ')
    if paid < MIN_PENSION_MONTHS:
        return (f'{rule}Như vậy, người mất đóng {_say_months(paid)}, chưa đủ 15 năm, nên thân nhân không có tuất hằng tháng. '
                'Thân nhân hưởng trợ cấp tuất một lần. Ngoại lệ là người mất do tai nạn lao động, bệnh nghề nghiệp.')
    return (f'{rule}Như vậy, mỗi thân nhân đủ điều kiện được {_vnd(REFERENCE_LEVEL * 0.5)} một tháng. '
            f'Nếu không có người trực tiếp nuôi dưỡng thì được {_vnd(REFERENCE_LEVEL * 0.7)}. '
            f'Số tiền này tính theo mức tham chiếu {_vnd(REFERENCE_LEVEL)}. Tối đa 04 thân nhân được hưởng.')


def _funeral_fact(text: str) -> str:
    """Câu khó U01: chỉ hỏi tiền mai táng thì không kể tuất hằng tháng, hồ sơ."""
    amount = (f'Như vậy, người lo mai táng được nhận một lần {_vnd(10 * REFERENCE_LEVEL)}, '
              f'với mức tham chiếu {_vnd(REFERENCE_LEVEL)} áp dụng từ ngày 01/7/2026.')
    rule = 'Mức trợ cấp mai táng bằng 10 lần mức tham chiếu tại tháng người đó chết. '
    if _ON_PENSION.search(text):
        return (f'Theo điểm c khoản 1 và khoản 2 Điều 85 {_LAW_2024}, người đang hưởng lương hưu chết thì người lo mai táng '
                f'được nhận trợ cấp mai táng. {rule}{amount}')
    law = (f'Theo điểm a khoản 1 và khoản 2 Điều 85 {_LAW_2024}, người đóng bảo hiểm xã hội bắt buộc từ đủ 12 tháng trở lên '
           f'mà chết thì người lo mai táng được nhận trợ cấp mai táng. ')
    paid = paid_months(text)
    if paid is not None and paid < 12:
        return (f'{law}Như vậy, mới đóng {_say_months(paid)} là chưa đủ 12 tháng nên chưa có trợ cấp mai táng. '
                'Trường hợp chết do tai nạn lao động, bệnh nghề nghiệp thì vẫn được nhận, theo điểm b khoản 1 Điều này.')
    if _COMPULSORY.search(text):
        return f'{law}{rule}{amount}'
    return (f'{law}{rule}{amount} Người chỉ đóng tự nguyện từ đủ 60 tháng cũng được mức này, theo khoản 1 Điều 109 '
            'Luật này.')


def _lump_months(received: int) -> float:
    """Số tháng lương hưu của tuất một lần theo số tháng đã hưởng (khoản 2 Điều 89)."""
    return max(48 - 0.5 * max(received - 2, 0), 3)


def _drawn_lump_sum(text: str) -> str:
    """Câu tuất một lần cho người đã hưởng lương hưu một thời gian đã nói rõ, để Gemini không tự tính và dẫn nhầm điều."""
    time = _DRAWN_TIME.search(text)
    if not time or not (time[1] or time[2]):
        return ''
    received = int(time[1] or 0) * 12 + int(time[2] or 0)
    left, pension = _lump_months(received), salary_vnd(text)
    money = f', là {_vnd(pension * left)}' if pension else ''
    return (f'Đã hưởng lương hưu {_say_months(received)} thì tuất một lần theo khoản 2 Điều 89 '
            f'bằng {_num(left)} tháng lương hưu{money}. ')


def _survivor_lump_sum(text: str) -> str | None:
    """Câu khó U02: tuất một lần của người đang hưởng lương hưu, 48 - 0,5 x (số tháng đã hưởng - 2), thấp nhất 3 tháng."""
    time = _PENSION_TIME.search(text)
    # "đóng 5 năm thì mất" là thời gian đóng, không phải thời gian đã hưởng lương hưu.
    if not time or not (time[1] or time[2]) or not re.search(r'\bhưu\b', _NOT_YET_PENSION.sub(' ', text), re.I):
        return None
    received = int(time[1] or 0) * 12 + int(time[2] or 0)
    left = _lump_months(received)
    pension = salary_vnd(text)
    amount = f' Cụ thể, với lương hưu {_vnd(pension)}, số tiền là {_vnd(pension * left)}.' if pension else ''
    return (f'Theo khoản 2 Điều 89 {_LAW_2024}, người đang hưởng lương hưu chết trong 02 tháng đầu thì tuất một lần bằng 48 tháng '
            'lương hưu. Từ tháng thứ ba, mỗi tháng đã hưởng giảm 0,5 tháng, nhưng không thấp hơn 03 tháng lương hưu. '
            f'Như vậy, đã hưởng {_say_months(received)} thì tuất một lần bằng {_num(left)} tháng lương hưu.{amount}')


_AVERAGE_ASK = re.compile(r'(?:mấy|bao nhiêu)\s+năm\s+cuối|bình quân[^.?!;]{0,40}(?:mấy|bao nhiêu)\s+năm(?!\s+đóng)', re.I)
_STATE_PAY = re.compile(r'công chức|viên chức|cán bộ|giáo viên|nhà nước|bộ đội|công an|quân đội|sĩ quan', re.I)
_PRIVATE_PAY = re.compile(r'tư nhân|công ty|doanh nghiệp|xí nghiệp|công nhân|hợp tác xã', re.I)
_FIRST_PAID_YEAR = re.compile(r'(?:từ|năm|đóng)\s+(?:năm\s+)?((?:19|20)\d{2})\b', re.I)
# (tham gia tới hết năm, số năm cuối, điểm của khoản 1 Điều 72).
_LAST_YEARS = ((1994, '05', 'a'), (2000, '06', 'b'), (2006, '08', 'c'), (2015, '10', 'd'), (2019, '15', 'đ'), (2024, '20', 'e'))


_ASKS_RATE_FOR = re.compile(r'(?:hưởng|lương hưu|nghỉ hưu|được)[^.?!;]{0,30}(?:bao nhiêu|mấy)\s*(?:phần trăm|%)', re.I)
_NOT_RATE_RULE = re.compile(r'suy giảm|trước tuổi|sớm|\btrừ\b|\btăng\b|điều chỉnh|bảo hiểm y tế|bhyt|khám|chữa|thất nghiệp|'
                            r'tự nguyện|tuất|thai sản|\btrả\b|trợ cấp|mai táng|\bốm\b|\bbệnh\b|tai nạn|\bcon\b|bị đóng', re.I)


def pension_rate_rule_fact(text: str) -> str | None:
    """Hỏi được bao nhiêu phần trăm mà chưa nói đã đóng mấy năm: nêu tỷ lệ theo số năm đóng (Điều 66)."""
    if (not (_PENSION.search(text) and _ASKS_RATE_FOR.search(text)) or paid_months(text) is not None
            or _NOT_RATE_RULE.search(text) or _WITHDRAW.search(text)):
        return None
    male, female = bool(_MALE.search(text)), bool(_FEMALE.search(text))
    if re.search(r'cao nhất|tối đa|nhiều nhất|kịch', text, re.I):
        # "lương hưu cao nhất được bao nhiêu phần trăm": điều cần nghe là đóng mấy năm thì tới mức đó (CB26 23/12).
        who = [said for shown, said in ((not male or female, 'lao động nữ đóng đủ 30 năm thì được mức cao nhất 75%'),
                                        (not female or male, 'lao động nam đóng đủ 35 năm thì được mức cao nhất 75%')) if shown]
        return (f'Theo khoản 1 Điều 66 {_LAW_2024}, tỷ lệ lương hưu cao nhất là 75% mức bình quân tiền lương làm căn cứ đóng. '
                f'Như vậy, {". Còn ".join(who)}. Đóng nhiều hơn số năm này thì được thêm trợ cấp một lần khi nghỉ hưu, theo Điều 68 Luật này.')
    women = 'lao động nữ đóng đủ 15 năm được 45%. Sau đó mỗi năm thêm 2%. Đóng đủ 30 năm thì được mức tối đa 75%'
    men = ('lao động nam đóng đủ 15 năm được 40%, đủ 20 năm được 45%. Từ sau năm thứ 20, mỗi năm thêm 2%. Đóng đủ 35 năm thì được mức '
           'tối đa 75%')
    said = women if female and not male else men if male and not female else f'{women}. Còn {men}'
    return (f'Theo khoản 1 Điều 66 {_LAW_2024}, tỷ lệ lương hưu tùy số năm đóng bảo hiểm xã hội. Như vậy, {said}. '
            'Tỷ lệ tính trên mức bình quân tiền lương làm căn cứ đóng.')


def pension_average_fact(text: str) -> str | None:
    """Lương hưu tính trên bình quân mấy năm cuối (Điều 72)."""
    if not (_PENSION.search(text) and _AVERAGE_ASK.search(text)):
        return None
    state, private = bool(_STATE_PAY.search(text)), bool(_PRIVATE_PAY.search(text))
    whole = ('người hưởng lương do người sử dụng lao động quyết định thì lấy bình quân tiền lương đóng bảo hiểm xã hội của toàn bộ '
             'thời gian đóng')
    if private and not state:
        return (f'Theo khoản 2 Điều 72 {_LAW_2024}, {whole}. Như vậy, làm công ty, doanh nghiệp ngoài nhà nước thì lương hưu tính '
                'theo bình quân toàn bộ thời gian đóng, không phải mấy năm cuối.')
    start = _FIRST_PAID_YEAR.search(text)
    if state and not private and start:
        year = int(start[1])
        last = next((item for item in _LAST_YEARS if year <= item[0]), None)
        point, result = (last[2], f'{last[1]} năm cuối trước khi nghỉ hưu') if last else ('g', 'toàn bộ thời gian đóng')
        return (f'Theo điểm {point} khoản 1 Điều 72 {_LAW_2024}, người hưởng lương do Nhà nước quy định trong toàn bộ thời gian đóng '
                f'thì số năm tính bình quân tùy thời điểm bắt đầu tham gia. Như vậy, bắt đầu đóng năm {year} thì lương hưu tính theo '
                f'bình quân tiền lương đóng của {result}.')
    return (f'Theo khoản 2 Điều 72 {_LAW_2024}, {whole}. Theo khoản 1 Điều này, người hưởng lương do Nhà nước quy định thì tùy năm bắt '
            'đầu đóng. Đóng trước năm 1995 lấy 05 năm cuối. Từ 1995 đến 2000 lấy 06 năm cuối. Từ 2001 đến 2006 lấy 08 năm cuối. '
            'Từ 2007 đến 2015 lấy 10 năm cuối. Từ 2016 đến 2019 lấy 15 năm cuối. Từ 2020 đến 2024 lấy 20 năm cuối. '
            'Từ năm 2025 thì lấy toàn bộ thời gian đóng. Như vậy, cần biết làm trong hay ngoài nhà nước và bắt đầu đóng năm nào.')


# "mức đóng trước hỗ trợ" là hỏi mức đóng, không hỏi mức hỗ trợ.
_SUPPORT_ASK = re.compile(r'(?<!trước )(?<!trước khi )(?<!chưa )(?<!chưa có )hỗ trợ', re.I)
_SUPPORT_LEVELS = (
    (re.compile(r'cận nghèo', re.I), 'người thuộc hộ cận nghèo', 40),
    (re.compile(r'(?<!cận )nghèo|xã đảo|đặc khu', re.I), 'người thuộc hộ nghèo hoặc sống ở xã đảo, đặc khu', 50),
    (re.compile(r'dân tộc', re.I), 'người dân tộc thiểu số', 30),
)


_INCOME = re.compile(r'thu nhập|mức đóng|lương|chọn mức|mức\s*\d', re.I)
_PAID_AMOUNT_ASK = re.compile(r'\bđóng\b.*bao nhiêu(?!\s*(?:năm|tháng))|bao nhiêu(?!\s*(?:năm|tháng)).*\bđóng\b', re.I)


# Hỏi cả tiền mình nộp lẫn tiền Nhà nước hỗ trợ.
_OWN_PAYMENT_ASK = re.compile(r'\b(?:nộp|đóng)\s+(?:khoảng\s+|tất cả\s+)?bao nhiêu(?!\s*(?:năm|tháng))', re.I)


_LOWEST = re.compile(r'(?:thấp|ít|tối) (?:nhất|thiểu)[^.?!]*(?:tiền|bao nhiêu)|bao nhiêu[^.?!]*(?:thấp|ít|tối) (?:nhất|thiểu)', re.I)


def voluntary_contribution_fact(text: str) -> str | None:
    """Tiền đóng tự nguyện mỗi tháng: 22% mức thu nhập người đóng chọn (khoản 1 Điều 36)."""
    # "trừ tiền nhà nước hỗ trợ thì mỗi tháng còn bao nhiêu" (TT18 23/12).
    left = re.search(r'\bcòn (?:phải đóng )?bao nhiêu', text, re.I)
    if not (_VOLUNTARY.search(text) and (_INCOME.search(text) or _LOWEST.search(text)) and (left or _LOWEST.search(text) or _PAID_AMOUNT_ASK.search(text))):
        return None
    if _SUPPORT_ASK.search(text) and not (left or _OWN_PAYMENT_ASK.search(text)):
        return None
    if _WITHDRAW.search(text) or _PENSION.search(text) or _BIRTH.search(text) or re.search(r'tuất|mai táng|y tế|\bốm\b|nghỉ bệnh|tai nạn|thất nghiệp', text, re.I):
        return None
    amounts = {int(amount.value) for amount in money_mentions(normalize(text))}
    support = next(((who, rate) for pattern, who, rate in _SUPPORT_LEVELS if pattern.search(re.sub(r'chuẩn (?:hộ )?nghèo', '', text, flags=re.I))), None)
    if not amounts and support and _LOWEST.search(text):
        who, rate = support
        return (f'Theo điểm {"a" if rate == 50 else "b" if rate == 40 else "c"} khoản 1 Điều 5 Nghị định số 159/2025/NĐ-CP, Nhà nước hỗ trợ {who} {rate}% mức đóng tính theo chuẩn hộ nghèo khu vực nông thôn. '
                f'Theo khoản 1 Điều 36 {_LAW_2024}, mức đóng bằng 22% thu nhập do mình chọn, thấp nhất bằng chuẩn này. '
                f'Như vậy, đóng mức thấp nhất thì Nhà nước trả {rate}%, bạn tự trả {100 - rate}% còn lại. Tài liệu ở đây không ghi số tiền của chuẩn hộ nghèo, bạn gọi tổng đài 1900 9068 để hỏi số chính xác.')
    if len(amounts) != 1:
        return None if amounts or not _LOWEST.search(text) else (
            f'Theo khoản 1 Điều 36 {_LAW_2024}, người đóng bảo hiểm xã hội tự nguyện đóng 22% mức thu nhập do mình chọn. '
            'Theo khoản 2 Điều 31 Luật này, mức thu nhập thấp nhất được chọn bằng chuẩn hộ nghèo khu vực nông thôn. '
            'Theo khoản 1 Điều 5 Nghị định số 159/2025/NĐ-CP, Nhà nước hỗ trợ từ 20% đến 50% của mức đóng thấp nhất này. '
            'Như vậy, mức đóng thấp nhất mỗi tháng bằng 22% chuẩn hộ nghèo khu vực nông thôn. Số này còn được Nhà nước hỗ trợ ít nhất 20%. '
            'Chuẩn hộ nghèo thay đổi theo giai đoạn và tài liệu ở đây không ghi số tiền, nên bạn gọi tổng đài 1900 9068 để hỏi số chính xác.')
    income, cap = amounts.pop(), 20 * REFERENCE_LEVEL
    capped = (f' Theo khoản 2 Điều 31 Luật này, mức thu nhập cao nhất được chọn là 20 lần mức tham chiếu, tức {_vnd(cap)}.'
              if income > cap else '')
    return (f'Theo khoản 1 Điều 36 {_LAW_2024}, người đóng bảo hiểm xã hội tự nguyện hằng tháng đóng 22% mức thu nhập do mình chọn.'
            f'{capped} Như vậy, chọn mức thu nhập {_vnd(min(income, cap))} thì mỗi tháng đóng {_vnd(min(income, cap) * 0.22)}. '
            'Số tiền này chưa trừ phần Nhà nước hỗ trợ. Phần hỗ trợ tính trên mức đóng thấp nhất, không tính trên mức đã chọn.')


def voluntary_support_fact(text: str) -> str | None:
    """Nhà nước hỗ trợ tiền đóng tự nguyện: mức theo nhóm và tối đa 10 năm (khoản 1, 2 Điều 5 Nghị định 159/2025)."""
    if not (_VOLUNTARY.search(text) and _SUPPORT_ASK.search(text)) or re.search(r'hoàn trả|trả lại|tuất|thai sản', text, re.I):
        return None
    asked = re.sub(r'chuẩn (?:hộ )?nghèo', '', text, flags=re.I)
    own = [(who, rate) for pattern, who, rate in _SUPPORT_LEVELS if pattern.search(asked)]
    said = '. '.join(f'{who[:1].upper() + who[1:]} được hỗ trợ {rate}%' for who, rate in own or (
        [(who, rate) for _, who, rate in sorted(_SUPPORT_LEVELS, key=lambda level: -level[2])] + [('những người còn lại', 20)]))
    return ('Theo khoản 1 và khoản 2 Điều 5 Nghị định số 159/2025/NĐ-CP, Nhà nước hỗ trợ một phần tiền đóng bảo hiểm xã hội tự nguyện. '
            'Mức hỗ trợ tính trên mức đóng theo chuẩn hộ nghèo khu vực nông thôn. '
            f'Như vậy, {said[:1].lower() + said[1:] if own else "mức hỗ trợ như sau. " + said}. Thời gian hỗ trợ không quá 10 năm, tức 120 tháng.')


_PAID_SINCE = re.compile(r'\b(?:trước|sau|từ)\s+(?:năm\s+)?(?:19|20)\d{2}\b|\b\d{1,2}\s*năm\s+\d{1,2}\s*tháng\b', re.I)
_NOT_YET_PENSION = re.compile(r'(?:chưa|không)\s+(?:được\s+)?(?:hưởng|nhận|có)\s+lương hưu', re.I)


def _worker_lump_sum(text: str) -> str | None:
    """Tuất một lần của người đang đóng hoặc bảo lưu: 1,5 tháng mỗi năm trước 2014, 02 tháng từ 2014 (khoản 1 Điều 89)."""
    paid = paid_months(text)
    if paid is None or _ON_PENSION.search(_NOT_YET_PENSION.sub(' ', text)):
        return None
    rule = (f'Theo khoản 1 Điều 89 {_LAW_2024}, tuất một lần của người chưa hưởng lương hưu tính theo số năm đóng. '
            'Mỗi năm đóng trước 2014 bằng 1,5 tháng bình quân tiền lương đóng, mỗi năm từ 2014 bằng 02 tháng. '
            'Mức thấp nhất là 03 tháng bình quân. ')
    choice = ' Gia đình nhận một lần khi không có thân nhân đủ điều kiện hưởng hằng tháng, hoặc khi thân nhân chọn nhận một lần.'
    before, after, start = _BEFORE_2014.search(text), _FROM_2014.search(text), _START_YEAR.search(text)
    if before and after:
        early, late = _year_months(before), _year_months(after)
    elif after or (start and int(start.group(1)) >= 2014):
        early, late = 0, _year_months(after) if after else paid
    else:
        return f'{rule}Như vậy, cần biết đã đóng bao nhiêu năm trước 2014 và bao nhiêu năm từ 2014 để tính số tiền.{choice}'
    months = max(early // 12 * 1.5 + _say_years(late + early % 12) * 2, 3)
    salary = salary_vnd(text)
    amount = f' Cụ thể, với bình quân {_vnd(salary)}, số tiền là {_vnd(months * salary)}.' if salary else ''
    if paid >= 12:
        rule = f'Theo khoản 2 Điều 85 {_LAW_2024}, mai táng bằng 10 lần mức tham chiếu, dành cho người đã đóng từ đủ 12 tháng. {rule}'
        choice = f' Ngoài ra, người lo mai táng được nhận {_vnd(10 * REFERENCE_LEVEL)}.{choice}'
    return f'{rule}Như vậy, tuất một lần bằng {_num(months)} tháng bình quân tiền lương đóng.{amount}{choice}'


def survivor_fact(text: str, today: date | None = None) -> str | None:
    """Câu mốc M09: người đang hưởng lương hưu (bắt buộc) mất → mai táng (Điều 85), tuất hằng tháng (Điều 86, 87)
    hoặc một lần (Điều 89), hồ sơ trong 90 ngày (Điều 91)."""
    if not _DEATH.search(text) or _VOLUNTARY.search(text):
        return None
    # Có ngày tháng hoặc mức tham chiếu riêng thì để phần đầy đủ bên dưới đối chiếu theo tháng mất.
    dated = _has_date(normalize(text), today) or _REFERENCE.search(normalize(text))
    if _FUNERAL.search(text) and not _SURVIVOR.search(text) and not dated:
        return _funeral_fact(text)
    lump = _survivor_lump_sum(text) if _ONE_TIME_SURVIVOR.search(text) and not _FUNERAL.search(text) else None
    if lump:
        return lump
    # "đóng 10 năm sau 2014" là giai đoạn đóng, không phải tháng mất.
    if (_ONE_TIME_SURVIVOR.search(text) and not _FUNERAL.search(text)
            and not _has_date(normalize(_PAID_SINCE.sub(' ', text)), today)):
        worker = _worker_lump_sum(text)
        if worker:
            return worker
    if not _ON_PENSION.search(text):
        return None if dated else _worker_survivor_fact(text)
    return ('Theo khoản 1 và khoản 2 Điều 85 Luật Bảo hiểm xã hội số 41/2024/QH15, người đang hưởng lương hưu chết thì người lo mai táng '
            'được nhận một lần bằng 10 lần mức tham chiếu tại tháng người đó chết. '
            'Theo khoản 2 Điều 86 Luật này, tuất hằng tháng dành cho con dưới 18 tuổi, vợ hoặc chồng đủ tuổi nghỉ hưu. '
            'Cha mẹ đủ tuổi nghỉ hưu mà người chết phải nuôi dưỡng cũng được. Chưa đủ tuổi thì phải suy giảm khả năng lao động từ 81% trở lên. '
            'Theo khoản 3 Điều 86, người đang có lương đóng bảo hiểm bắt buộc hoặc lương hưu từ mức tham chiếu trở lên thì không được. '
            'Theo khoản 1 Điều 87 Luật này, mỗi thân nhân được 50% mức tham chiếu một tháng, không có người trực tiếp nuôi dưỡng thì được 70%. '
            'Theo khoản 2 Điều 89 Luật này, tuất một lần bằng 48 tháng lương hưu nếu chết trong 02 tháng đầu hưởng lương hưu. '
            'Từ tháng thứ ba mỗi tháng giảm 0,5 tháng nhưng không thấp hơn 03 tháng lương hưu. '
            f'Theo khoản 13 Điều 141 Luật này và khoản 2 Điều 3 Nghị định số 161/2026/NĐ-CP, mức tham chiếu từ ngày 01/7/2026 là {_vnd(REFERENCE_LEVEL)}. '
            + _survivor_amounts(text, today) + _drawn_lump_sum(text) +
            'Theo khoản 1 Điều 91 Luật này, hồ sơ nộp trong 90 ngày kể từ ngày mất.')


def _own_pension(text: str, ref: int) -> str:
    match = _OWN_PENSION.search(text)
    amount = salary_vnd('lương ' + text[match.end() - 1:]) if match else None
    if not amount or amount < ref:
        return ''
    return (f'Người hỏi đang hưởng lương hưu {_vnd(amount)}, bằng hoặc cao hơn mức tham chiếu {_vnd(ref)}. '
            'Vì vậy, người hỏi không thuộc diện hưởng tuất hằng tháng. '
            'Nếu không còn thân nhân khác đủ điều kiện hưởng hằng tháng thì gia đình nhận tuất một lần. ')


def _voluntary_birth_amount(text: str) -> str:
    """Cha hay mẹ đóng tự nguyện, sinh mấy con thì được bao nhiêu (y1 Y18)."""
    if _COMPULSORY.search(text):
        return ''
    many = re.search(r'sinh (đôi|ba|tư)\b|(song) thai', text, re.I)
    children = 1 if not many else {'ba': 3, 'tư': 4}.get((many[1] or '').lower(), 2)
    father = re.search(r'\bvợ\b[^.?!]{0,40}\b(?:sinh|đẻ)\b', text, re.I)
    who = 'chồng đóng tự nguyện mà vợ sinh con thì chồng cũng được hưởng' if father else 'người đóng tự nguyện sinh con được hưởng'
    paid = paid_months(text)
    if paid is not None and paid < 6:
        # U06 23/12: Gemini nói "chỉ dành cho người đóng bắt buộc"; thiếu ở đây là số tháng.
        return (f' Như vậy, mới đóng {paid} tháng là chưa đủ 06 tháng trong 12 tháng trước khi sinh nên chưa được trợ cấp thai sản. '
                f'Đóng đủ 06 tháng trước khi sinh thì {"cha đóng tự nguyện có vợ sinh con" if father else "người đóng tự nguyện sinh con"} được {_vnd(2_000_000 * children)}.')
    return (f' Như vậy, {who} nếu đủ thời gian đóng. Cụ thể, sinh {children} con trong một lần thì trợ cấp thai sản là {_vnd(2_000_000 * children)}.')


def voluntary_maternity_fact(text: str) -> str | None:
    """Trợ cấp thai sản cho người đóng BHXH tự nguyện (Điều 94, Điều 95 Luật BHXH 2024)."""
    if not (_VOLUNTARY.search(text) and re.search(_BIRTH.pattern + r'|sinh (?:đôi|ba|tư)\b|\bvợ\b[^.?!,]{0,20}\bsinh\b(?! năm)', text, re.I)):
        return None
    return ('Theo khoản 1 Điều 94 Luật Bảo hiểm xã hội số 41/2024/QH15, người đóng tự nguyện đủ thời gian quy định được hưởng trợ cấp thai sản. '
            'Cần đóng từ đủ 06 tháng trở lên trong thời gian 12 tháng trước khi sinh con. '
            'Thời gian này có thể chỉ đóng tự nguyện hoặc vừa đóng bắt buộc vừa đóng tự nguyện. '
            'Theo khoản 1 Điều 95 Luật này, trợ cấp là 2.000.000 đồng cho mỗi con được sinh ra.'
            + _voluntary_birth_amount(text)
            + (' Theo khoản 4 Điều 94 Luật này, người đủ điều kiện cả hai chế độ chỉ được hưởng chế độ thai sản trong bảo hiểm xã hội bắt buộc. '
               'Theo khoản 3 Điều 94 Luật này, nếu cả cha và mẹ cùng đủ điều kiện hưởng trợ cấp tự nguyện thì chỉ cha hoặc mẹ được hưởng.'
               if _COMPULSORY.search(text) else ''))
