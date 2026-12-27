"""Tuổi nghỉ hưu theo lộ trình khoản 2 Điều 169 Bộ luật Lao động 2019.

Viết khi kho chưa có NĐ 135/2020 (Gemini phải tự cộng tháng và hay tính sai); module này tính theo
công thức trong luật rồi đưa kết quả vào ngữ cảnh. Từ 10/12/2026 kho có NĐ 135/2020 kèm các bảng phụ lục.
"""
import re
from datetime import date

from paid_time import paid_months

# Khoản 2 Điều 169: từ 2021 nam 60 tuổi 3 tháng, nữ 55 tuổi 4 tháng; mỗi năm tăng 3 / 4 tháng
# đến khi nam đủ 62 tuổi (2028), nữ đủ 60 tuổi (2035). Trước 2021: 60 / 55 tuổi.
_RULE = {'nam': (60 * 12, 3, 62 * 12), 'nu': (55 * 12, 4, 60 * 12)}
_TOPIC = re.compile(r'nghỉ hưu|lương hưu|về hưu', re.I)
_AGE = re.compile(r'\btuổi\b', re.I)
# "năm 2026" là năm hỏi; bỏ "sinh năm 1966", "bắt đầu đóng năm 2000", "đi làm từ năm 2005" và số hiệu "41/2024".
_YEAR = re.compile(r'\bnăm\s+((?:19|20)\d{2})\b', re.I)
# "từ năm 2028" vẫn là năm hỏi; chỉ bỏ năm gắn với sinh/bắt đầu đóng/đi làm (sau làm sạch "đóng bảo hiểm xã hội năm").
_NOT_RETIRE_YEAR = re.compile(r'(?:sinh|đóng|bắt đầu|đi làm|vào làm|tham gia)\W*(?:\w+\W+){0,5}(?:từ\s+)?$', re.I)
# "tôi nghỉ hưu được chưa", "khi nào được nghỉ hưu": hỏi tuổi nghỉ hưu dù không có chữ "tuổi".
# "nghỉ hưu năm nào", "bao lâu nữa được về hưu" cũng vậy (buổi thử 22/12).
_RETIRE = r'(?:nghỉ|về) hưu'
_WHEN = re.compile(
    _RETIRE + r'\s+được\s+chưa'
    r'|(?:khi nào|bao giờ|lúc nào|năm nào|năm bao nhiêu|(?:bao lâu|mấy năm|bao nhiêu năm)\s+nữa)\s+'
    r'(?:(?:thì|mới|sẽ|được|đủ tuổi|hai vợ chồng|vợ chồng|vợ|chồng|bố|mẹ|tôi|mình|em|anh|chị)\s+){0,4}' + _RETIRE +
    r'|' + _RETIRE + r'\s+(?:được\s+)?(?:vào\s+)?(?:khi nào|bao giờ|lúc nào|năm nào|năm bao nhiêu)', re.I)
# "sinh tháng 7 năm 1969, đóng 29 năm 4 tháng thì được 74 hay 75%, bao giờ nghỉ" (TH26 23/12): bỏ chữ "hưu".
_SHORT_WHEN = re.compile(r'sinh (?:tháng|năm)[^?!]*đóng[^?!]*(?:khi nào|bao giờ|lúc nào) (?:thì |mới |sẽ |được )*nghỉ(?! (?:việc|thai|sinh|ốm))', re.I)
# Giới tính người hỏi; "Việt Nam", "miền Nam" không phải giới tính.
_SEX = {'nam': re.compile(r'(?<!việt )(?<!miền )\bnam\b', re.I), 'nu': re.compile(r'\bnữ\b', re.I)}
# Tuổi người hỏi ("60 tuổi", "61 tuổi 6 tháng"); "trước/dưới/trên/từ 60 tuổi" là mốc luật.
_PERSON_AGE = re.compile(r'(?<!\d)(?<!trước )(?<!dưới )(?<!trên )(?<!từ )(\d{2})\s*tuổi(?:\s+(\d{1,2})\s*tháng)?', re.I)
_SEX_WORD = {'nam': 'nam', 'nu': 'nữ'}
# "sinh tháng 8/1972", "sinh tháng 4 năm 1970", "sinh 3/1966", "sinh ngày 12/3/1966" (tầng A khung huu_nam_sinh).
# "nam sinh năm 1970", "sinh 1975": chỉ có năm sinh.
_BIRTH_YEAR = re.compile(r'sinh\s+(?:vào\s+)?(?:năm\s+)?((?:19|20)\d{2})\b', re.I)
_BIRTH = re.compile(r'sinh\s+(?:(?:ngày|mùng)\s+\d{1,2}\s*(?:/|tháng)\s*|tháng\s+)?(\d{1,2})\s*(?:/|năm\s+)\s*((?:19|20)\d{2})\b', re.I)


def retirement_age(sex: str, year: int) -> tuple[int, int]:
    base, step, cap = _RULE[sex]
    months = base if year < 2021 else min(base + step * (year - 2020), cap)
    return divmod(months, 12)


_HOW_LONG = re.compile(r'(?:bao lâu|mấy năm|bao nhiêu năm) nữa', re.I)


def asks_when(text: str) -> bool:
    """Câu hỏi thời điểm nghỉ hưu ("bao giờ", "năm nào", "bao lâu nữa")."""
    return bool(_WHEN.search(text) or _SHORT_WHEN.search(text) or re.search(r'thời điểm (?:đủ (?:điều kiện|tuổi) )(?:được )?(?:nghỉ hưu|về hưu)', text, re.I)
                or _HOW_LONG.search(text) and not re.search(r'đóng\s+(?:thêm|tiếp|nữa)', text, re.I) and re.search(_RETIRE, text, re.I)
                or re.search(r'(?:tháng nào|tháng mấy|năm nào|bao giờ|khi nào)', text, re.I)
                and re.search(_RETIRE, text, re.I))


def _say(age: tuple[int, int]) -> str:
    years, months = age
    return f'đủ {years} tuổi' + (f' {months} tháng' if months else '')


# (nhận ra nghề, tên nói trong lời đáp, số tuổi thấp hơn tối đa, căn cứ). Cả hai cần từ đủ 15 năm làm công việc đó.
_EARLY_JOBS = (
    (re.compile(r'hầm lò|thợ lò|thợ mỏ|khai thác (?:mỏ )?than', re.I), 'khai thác than trong hầm lò', 10,
     'điểm c khoản 1 Điều 64 Luật Bảo hiểm xã hội số 41/2024/QH15'),
    (re.compile(r'nặng nhọc|độc hại|nguy hiểm', re.I), 'nghề nặng nhọc, độc hại, nguy hiểm thuộc danh mục', 5,
     'khoản 3 Điều 169 Bộ luật Lao động và điểm b khoản 1 Điều 64 Luật Bảo hiểm xã hội số 41/2024/QH15'),
)
_NOT_EARLY_JOB = re.compile(r'(?:không|chưa)\s+(?:từng\s+)?(?:làm\s+)?(?:trong\s+)?(?:nghề\s+|công việc\s+)?'
                            r'(?:nặng nhọc|độc hại|nguy hiểm|hầm lò)(?:\s*(?:,|và)?\s*(?:độc hại|nguy hiểm))*', re.I)
# "làm 20 năm", "10 năm": thời gian đã làm; "3 năm nữa" là thời gian còn chờ.
_WORKED = re.compile(r'(?<![\d/.,])(\d{1,2})\s*năm(?!\s*(?:nữa|tới|sau|\d))', re.I)


_PAID_YEARS = re.compile(r'\bđóng\s+(?:(?:bảo hiểm(?:\s+xã hội)?|bhxh|bắt buộc|được|đủ|khoảng)\s+)*\d{1,2}\s*năm', re.I)


def _early_job(text: str) -> tuple[str, int, str, bool] | None:
    """(tên nghề, số tuổi thấp hơn tối đa, căn cứ, có thể đủ 15 năm làm nghề) khi người hỏi nêu nghề được nghỉ sớm."""
    said = _NOT_EARLY_JOB.sub(' ', text)
    for pattern, name, years, law in _EARLY_JOBS:
        if pattern.search(said):
            # "nặng nhọc 10 năm, đóng 19 năm": số năm làm nghề là 10, không phải số năm đóng.
            worked = [int(match.group(1)) for match in _WORKED.finditer(_PAID_YEARS.sub(' ', said))]
            worked = worked or [int(match.group(1)) for match in _WORKED.finditer(said)]
            return name, years, law, not worked or max(worked) >= 15
    return None


def _reach(sex: str, month: int, born: int, early: int = 0) -> tuple[int, int, tuple[int, int]] | None:
    """(năm, tháng, tuổi cần đạt) khi người sinh tháng/năm đó đủ tuổi nghỉ hưu, thấp hơn early tuổi nếu có."""
    # Năm đủ tuổi Y phải khớp với tuổi nghỉ hưu của chính năm Y (lộ trình tăng theo năm).
    for year in range(born + 55 - early, born + 64 - early):
        need = retirement_age(sex, year)
        need = (need[0] - early, need[1])
        index = born * 12 + month - 1 + need[0] * 12 + need[1]
        if index // 12 == year:
            return year, index % 12 + 1, need
    return None


_LAW_64 = ('Theo điểm a khoản 1 Điều 64 Luật Bảo hiểm xã hội số 41/2024/QH15, để hưởng lương hưu còn cần đóng bảo hiểm xã hội '
           'từ đủ 15 năm.')
_ASKS_PAID_YEARS = re.compile(r'\bđóng (?:bảo hiểm(?: xã hội)? |bhxh )?(?:đủ |tối thiểu |ít nhất )?(?:bao nhiêu|mấy) năm', re.I)


def _birth_when(sex: str, born: int, month: int | None, early: int = 0) -> tuple[int, str, str] | None:
    """(năm đầu, "vào năm ...", tuổi cần đạt); chỉ biết năm sinh thì tính cả 12 tháng."""
    months = [month] if month else range(1, 13)
    reached = [r for r in (_reach(sex, m, born, early) for m in months) if r]
    if len(reached) != len(months):
        return None
    (first, at, _), last = reached[0], reached[-1][0]
    needs = sorted({r[2] for r in reached})
    need = _say(needs[0])[3:] + ('' if len(needs) == 1 else f' đến {_say(needs[-1])[3:]}')
    if month:
        start = f'{at % 12 + 1}/{first + at // 12}'
        return first, f'vào tháng {at}/{first}. Lương hưu tính từ tháng {start}, theo Điều 3 Nghị định số 135/2020/NĐ-CP', need
    return first, (f'vào năm {first}' if first == last
                   else f'vào năm {first} hoặc năm {last}, tùy tháng sinh'), need


def _enough_years(text: str) -> str:
    """Đã khai số năm đóng thì nói luôn là đủ, để Gemini không lấy mức 20 năm của Điều 65 (M05 23/12: 19 năm mà "còn thiếu")."""
    paid = paid_months(text)
    if not paid or paid < 180 or _early_job(text):
        return _LAW_64
    years = f'{paid // 12} năm' + (f' {paid % 12} tháng' if paid % 12 else '')
    return f'Theo điểm a khoản 1 Điều 64 Luật Bảo hiểm xã hội số 41/2024/QH15, đóng {years} đã đủ mức tối thiểu 15 năm để hưởng lương hưu.'


def _by_months(sex: str, born: int, early: int = 0) -> str:
    """Chỉ biết năm sinh mà rơi vào hai năm: nói rõ tháng nào thuộc năm nào (K04 23/12: Gemini tự đoán "tháng 1 đến tháng 6")."""
    years = [_reach(sex, month, born, early)[0] for month in range(1, 13)]
    if years[0] == years[-1]:
        return ''
    last = years.count(years[0])
    return f' Sinh từ tháng 1 đến tháng {last}/{born} thì vào năm {years[0]}. Sinh từ tháng {last + 1}/{born} thì vào năm {years[-1]}.'


def _early_basis(text: str, law: str, years: int) -> str:
    said = f'Theo {law}, tuổi này thấp hơn tối đa {years} tuổi so với điều kiện lao động bình thường.'
    if years == 10 and not re.search(r'hầm lò|thợ lò|\bthan\b', text, re.I):
        said += ' Mức này chỉ dành cho người khai thác than trong hầm lò.'
    return said


_EARLY_RULE = re.compile(r' ?Theo ([^.]{10,170}), tuổi này thấp hơn tối đa (\d+) tuổi so với điều kiện lao động bình thường\.')


def _early_verdict_by_age(text: str, job, sexes: list[str], age: int, months: int, year: int) -> str | None:
    """Người làm nghề được nghỉ sớm chỉ nêu tuổi hiện tại."""
    name, years, law, _ = job
    parts = []
    for sex in sexes:
        need = retirement_age(sex, year)
        need = (need[0] - years, need[1])
        if age * 12 + months >= need[0] * 12 + need[1]:
            # P16 23/12: nữ 52 tuổi làm nghề độc hại bị nói "đến năm 2033" vì bỏ qua trường hợp đã đủ tuổi nghỉ sớm.
            parts.append(f'lao động {_SEX_WORD[sex]} {age} tuổi, có từ đủ 15 năm làm {name}, đã đủ tuổi nghỉ hưu sớm. '
                         f'Năm {year} mức này là {_say(need)}')
            continue
        if retire_year(sex, age, year, months, years) == year:
            return None
        parts.append(f'lao động {_SEX_WORD[sex]} {age} tuổi năm {year}, có từ đủ 15 năm làm {name}, được nghỉ hưu '
                     f'sớm nhất {_when_by_age(sex, age, year, months, years)}')
    if len(sexes) == 2 and any('đã đủ tuổi' in part for part in parts) and any('đã đủ tuổi' not in part for part in parts):
        # Chưa biết nam hay nữ mà kết luận khác nhau (TH31 23/12): nữ đã đủ, nam thì chưa.
        need = retirement_age('nu', year)
        parts = [f'có từ đủ 15 năm làm {name} thì lao động nữ {age} tuổi đã đủ tuổi nghỉ hưu sớm, vì năm {year} chỉ cần {_say((need[0] - years, need[1]))}. '
                 f'Lao động nam {age} tuổi thì chưa, sớm nhất {_when_by_age("nam", age, year, months, years)}']
    return f'Như vậy, {". Còn ".join(parts)}. {_early_basis(text, law, years)}'


def _birth_verdict(text: str) -> tuple[int, str] | None:
    """Thời điểm đủ tuổi nghỉ hưu theo tháng năm sinh (hoặc chỉ năm sinh); chưa rõ giới tính thì nêu cả nam và nữ."""
    sexes = [sex for sex, pattern in _SEX.items() if pattern.search(text)]
    births = {(int(m.group(1)), int(m.group(2))) for m in _BIRTH.finditer(text)}
    if not births:
        births = {(None, int(m.group(1))) for m in _BIRTH_YEAR.finditer(text)}
    if len(births) != 1 or len(sexes) > 1:
        return None
    month, born = births.pop()
    if month is not None and not 1 <= month <= 12:
        return None
    said = f'sinh tháng {month}/{born}' if month else f'sinh năm {born}'
    job = _early_job(text)
    early = job[1] if job and job[3] else 0
    results = [(sex, _birth_when(sex, born, month, early)) for sex in sexes or _RULE]
    if any(when is None for _, when in results):
        return None
    split = _by_months(sexes[0], born, early) if sexes and month is None else ''
    if early:
        name, years, law, _ = job
        parts = [f'lao động {_SEX_WORD[sex]} {said}, có từ đủ 15 năm làm {name}, được nghỉ hưu sớm nhất {when}. '
                 f'Khi đó tuổi cần đạt là {need}' for sex, (_, when, need) in results]
        return results[0][1][0], f'Như vậy, {". Còn ".join(parts)}.{split} {_early_basis(text, law, years)}'
    normal = 'làm việc trong điều kiện lao động bình thường'
    parts = [f'lao động {_SEX_WORD[sex]} {said} {normal} sẽ đủ tuổi nghỉ hưu {when}. Tuổi cần đạt là {need}'
             for sex, (_, when, need) in results]
    short = (f' Muốn nghỉ sớm hơn theo {job[2]} thì phải có từ đủ 15 năm làm {job[0]}.' if job else '')
    return results[0][1][0], f'Như vậy, {". Còn ".join(parts)}.{split}{short} {_LAW_64}'


# "vợ tôi sinh năm 1972", "bố em 58 tuổi": người thân đứng ngay trước năm sinh hoặc tuổi của chính họ.
_THEIR_AGE = r')(?:\s+(?:của\s+)?(?:tôi|em|mình|anh|chị|cháu|con|tui))?(?:\s+(?:năm nay|đã|được|thì|là))*\s+(?:sinh|\d{2}\s*tuổi)\b'
_KIN = {'nu': re.compile(r'\b(?:vợ|mẹ|bà|chị gái|em gái' + _THEIR_AGE, re.I),
        'nam': re.compile(r'\b(?:chồng|bố|ba|ông|anh trai|em trai' + _THEIR_AGE, re.I)}


def _with_sex(text: str) -> str:
    """Thêm "nam"/"nữ" khi người được hỏi chỉ được gọi là vợ, chồng, bố, mẹ."""
    if any(pattern.search(text) for pattern in _SEX.values()):
        return text
    kin = [sex for sex, pattern in _KIN.items() if pattern.search(text)]
    return f'{text} {_SEX_WORD[kin[0]]}' if len(kin) == 1 else text


def _couple_verdict(text: str) -> tuple[int, str] | None:
    """Hai người khác giới cùng nêu tháng năm sinh ("tôi sinh 5/1966, vợ tôi sinh 5/1972"): tính riêng từng người."""
    births = list(_BIRTH.finditer(text)) or list(_BIRTH_YEAR.finditer(text))
    if len(births) != 2:
        return None
    parts = [_with_sex(part) for part in (text[:births[0].end()], text[births[0].end():births[1].end()])]
    sexes = [[sex for sex, pattern in _SEX.items() if pattern.search(part)] for part in parts]
    for own, other in ((0, 1), (1, 0)):
        # "chồng em sinh 1967, em sinh 1971": người còn lại là vợ.
        if not sexes[own] and len(sexes[other]) == 1 and re.search(r'\b(?:vợ|chồng)\b', parts[other], re.I):
            sexes[own] = ['nam' if sexes[other] == ['nu'] else 'nu']
            parts[own] += ' ' + _SEX_WORD[sexes[own][0]]
    if sorted(sum(sexes, [])) != ['nam', 'nu']:
        return None
    found = [_birth_verdict(part) for part in parts]
    if None in found:
        return None
    said = [verdict.removeprefix('Như vậy, ').removesuffix(' ' + _LAW_64) for _, verdict in found]
    return found[0][0], f'Như vậy, {said[0]} Còn {said[1]} {_LAW_64}'


def retire_year(sex: str, age: int, year: int, months: int = 0, early: int = 0) -> int:
    """Năm người age tuổi (tính ở năm year) đủ tuổi nghỉ hưu theo lộ trình; không biết tháng sinh nên chỉ là khoảng năm."""
    later = year
    while True:
        need = retirement_age(sex, later)
        if (age + later - year) * 12 + months >= (need[0] - early) * 12 + need[1]:
            return later
        later += 1


def _when_by_age(sex: str, age: int, year: int, months: int = 0, early: int = 0) -> str:
    """"vào khoảng năm ..., khi đủ ..."; chỉ biết tuổi mà 12 tháng sinh ra hai năm khác nhau thì nêu cả hai (d4 S014)."""
    if not months:
        born = _birth_when(sex, year - age, None, early)
        if born and ' hoặc năm ' in born[1]:
            return f'{born[1]}, khi đủ {born[2]}'
    at = retire_year(sex, age, year, months, early)
    need = retirement_age(sex, at)
    return f'vào khoảng năm {at}, khi {_say((need[0] - early, need[1]))}'


def _wait(sex: str, age: int, year: int, months: int = 0) -> str:
    """Số năm còn phải đợi; Gemini lấy tuổi của năm nay trừ đi nên ra thiếu (l1 L02, L03)."""
    said = [int(y) for y in re.findall(r'năm (\d{4})', _when_by_age(sex, age, year, months))]
    first, last = said[0] - year, said[-1] - year
    if last < 1:
        return ''
    return f'Tính từ năm {year} thì còn khoảng {f"{first} đến " if 0 < first < last else ""}{last} năm nữa. '


_MAN = r'nam|chồng|bố|ba|cha|ông|anh trai|em trai'
_WOMAN = r'nữ|vợ|mẹ|má|bà|chị gái|em gái|chị'
_WHO = re.compile(rf'(?<!việt )(?<!miền )\b(?:(?P<nam>{_MAN})|(?P<nu>{_WOMAN})|(?P<asker>tôi|em|mình))\b', re.I)


def _couple_by_age(text: str, year: int) -> tuple[int, str] | None:
    """Hai người khác giới cùng nêu tuổi ("vợ tôi 54 tuổi, tôi 58 tuổi"): tính riêng từng người."""
    ages = list(_PERSON_AGE.finditer(text))
    if len(ages) != 2 or not asks_when(text) or any(match.group(2) for match in ages):
        return None
    sexes, start = [], 0
    for match in ages:
        named = list(_WHO.finditer(text, start, match.start()))
        if len(named) > 1 and named[-1].lastgroup == 'asker' and not text[named[-2].end():named[-1].start()].strip():
            named.pop()  # "vợ tôi": người được nói tới là vợ
        sexes.append(named[-1].lastgroup if named else None)
        start = match.end()
    if 'asker' in sexes and re.search(r'\b(?:vợ|chồng)\b', text, re.I):
        # Người hỏi khác giới với vợ hoặc chồng của mình.
        other = next((sex for sex in sexes if sex != 'asker'), None)
        sexes = [{'nam': 'nu', 'nu': 'nam'}.get(other) if sex == 'asker' else sex for sex in sexes]
    if set(sexes) != {'nam', 'nu'}:
        return None
    parts = []
    for sex, match in zip(sexes, ages):
        age, need = int(match.group(1)), retirement_age(sex, year)
        who = f'lao động {_SEX_WORD[sex]} {age} tuổi'
        if age * 12 >= need[0] * 12 + need[1]:
            parts.append(f'{who} đã đủ tuổi nghỉ hưu trong điều kiện lao động bình thường.')
        else:
            parts.append(f'{who} đủ tuổi nghỉ hưu {_when_by_age(sex, age, year)}. {_wait(sex, age, year)}'.strip())
    return year, f'Như vậy, {parts[0]} {parts[1][0].upper()}{parts[1][1:]} {_LAW_64}'


def _verdict_both(age: int, months: int, year: int) -> str | None:
    """Chưa rõ giới tính mà cả nam lẫn nữ đều chưa đủ tuổi: nêu năm của cả hai; tuổi ở giữa thì phải hỏi giới tính."""
    if (age + 1) * 12 > min(need * 12 + extra for need, extra in (retirement_age(sex, year) for sex in _RULE)):
        return None
    said = ' Còn '.join(f'lao động {_SEX_WORD[sex]} thì {_when_by_age(sex, age, year, months)}.' for sex in _RULE)
    return f'Như vậy, người {age} tuổi năm {year} chưa đủ tuổi nghỉ hưu. Đủ tuổi nghỉ hưu nếu là {said} {_LAW_64}'


def _verdict(text: str, year: int) -> str | None:
    """So tuổi người hỏi với tuổi nghỉ hưu năm đó; None nếu không rõ giới tính hoặc có nhiều tuổi."""
    sexes = [sex for sex, pattern in _SEX.items() if pattern.search(text)]
    ages = {(int(m.group(1)), int(m.group(2) or 0)) for m in _PERSON_AGE.finditer(text)}
    if len(ages) != 1:
        return None
    if len(sexes) > 1:
        return None
    job = _early_job(text)
    if job and job[3]:
        early = _early_verdict_by_age(text, job, sexes or list(_RULE), *next(iter(ages)), year)
        if early:
            return early
    if not sexes:
        return _verdict_both(*ages.pop(), year)
    sex, (years, months) = sexes[0], ages.pop()
    need = retirement_age(sex, year)
    need_months = need[0] * 12 + need[1]
    who = f'Như vậy, lao động {_SEX_WORD[sex]} {years} tuổi' + (f' {months} tháng' if months else '') + f' trong năm {year}'
    normal = 'tuổi nghỉ hưu trong điều kiện lao động bình thường'
    if years * 12 + months >= need_months:
        return (f'{who} đã đủ {normal}. Tuổi cần đạt là {_say(need)}. ' + _enough_years(text))
    # Chỉ nói số năm tròn: người 61 tuổi có thể đã hoặc chưa tròn 61 tuổi 6 tháng.
    if not months and (years + 1) * 12 > need_months:
        said = f'{who} đủ {normal} khi tròn {_say(need)[3:]}.'
        born = year - years
        reached = [_reach(sex, month, born) for month in range(1, 13)]
        now = sum(1 for r in reached if r and r[0] == year)
        if not 0 < now < 12 or not reached[-1]:
            return said
        # d4 S011: Gemini tự nêu "61 tuổi 3 tháng" cho người sinh cuối năm; đúng ra họ sang năm sau với tuổi cao hơn.
        return (f'{said} Người sinh từ tháng 1 đến tháng {now}/{born} thì đủ tuổi trong năm {year}. '
                f'Người sinh từ tháng {now + 1}/{born} thì phải đến năm {reached[-1][0]}, khi tròn {_say(reached[-1][2])[3:]}. ' + _enough_years(text))
    # Lộ trình tăng theo năm: tuổi của năm hỏi không phải tuổi người này sẽ nghỉ (C18 NT018: nữ 50 tuổi năm 2026 được
    # nói "cần đủ 57 tuổi", đúng ra đủ 60 tuổi khoảng năm 2036). Không biết tháng sinh nên nói "khoảng năm".
    later = retire_year(sex, years, year, months)
    # Còn lâu mới tới tuổi thì tuổi của năm nay không dùng cho người này (b1 A23: nam 45 tuổi).
    now = f' Tuổi nghỉ hưu năm {year} trong điều kiện lao động bình thường là {_say(need)}.' if later - year <= 5 else ''
    early = f'Muốn nghỉ sớm hơn theo {job[2]} thì phải có từ đủ 15 năm làm {job[0]}. ' if job and not job[3] else ''
    return (f'{who} chưa đủ tuổi nghỉ hưu.{now} '
            f'Người này đủ tuổi nghỉ hưu {_when_by_age(sex, years, year, months)}. {_wait(sex, years, year, months)}' + early + _enough_years(text))


# Nghỉ sớm, nghỉ muộn chỉ nói khi người hỏi nhắc tới, hoặc khi chưa tính được cho riêng họ.
_ASKS_EXCEPTION = re.compile(r'sớm|muộn|trước tuổi|suy giảm|sức khỏe|kéo dài|chuyên môn|kỹ thuật cao|khó khăn', re.I)


_PRESCHOOL = re.compile(r'(?:giáo viên|cô giáo|nhà giáo|\bdạy)[^,.?!;]{0,15}(?:mầm non|mẫu giáo|nhà trẻ)|(?:mầm non|mẫu giáo)[^,.?!;]{0,15}giáo viên', re.I)


def _preschool_teacher(verdict: str | None, text: str, year: int) -> str | None:
    """Khoản 2 Điều 26 Luật Nhà giáo (từ 01/01/2026) cho giáo viên mầm non nghỉ sớm hơn; kho chưa có luật này (X08 23/12)."""
    if not _PRESCHOOL.search(text) or (verdict and 'chưa đủ tuổi nghỉ hưu' not in verdict):
        return None
    sex = 'nam' if re.search(r'\b(?:nam|thầy)\b', text, re.I) else 'nu' if re.search(r'\b(?:nữ|cô|mẹ|vợ|chị|bà)\b', text, re.I) else None
    age = (f'của lao động {"nữ" if sex == "nu" else "nam"} năm {year} là {_say(retirement_age(sex, year))}' if sex else
           f'năm {year} là {_say(retirement_age("nam", year))} với nam, {_say(retirement_age("nu", year))} với nữ')
    return (f'Theo khoản 2 Điều 169 Bộ luật Lao động số 45/2019/QH14, tuổi nghỉ hưu chung tăng dần theo từng năm. Như vậy, tuổi nghỉ hưu chung {age}, '
            'nhưng giáo viên mầm non có quy định riêng tại Luật Nhà giáo cho nghỉ sớm hơn. '
            'Tài liệu mình có chưa gồm Luật Nhà giáo nên bạn cần hỏi cơ quan bảo hiểm xã hội để biết chắc năm nào được nghỉ.')


def retirement_fact(text: str, today: date) -> str | None:
    """Dòng dữ kiện tính sẵn cho câu hỏi về tuổi nghỉ hưu; None nếu câu không hỏi về tuổi nghỉ hưu."""
    if not ((_TOPIC.search(text) and (_AGE.search(text) or _WHEN.search(text))) or _SHORT_WHEN.search(text)):
        return None
    ages = [int(age) for age in re.findall(r'(?<![\d.,])(\d{1,2}) tuổi', text)]
    if ages and max(ages) < 15:
        # "cháu ngoại 10 tuổi, bà đang lương hưu thì mất": tuổi của đứa trẻ, không phải hỏi tuổi nghỉ hưu (vòng 9 23/12).
        return None
    birth = _birth_verdict(_with_sex(text)) or _couple_verdict(text) or _couple_by_age(text, today.year)
    text = _with_sex(text)
    years = [int(match.group(1)) for match in _YEAR.finditer(text)
             if not _NOT_RETIRE_YEAR.search(text[max(0, match.start() - 40):match.start()])]
    year = years[0] if years else today.year
    if birth:
        year, verdict = birth
    else:
        verdict = _verdict(text, year)
    if teacher := _preschool_teacher(verdict, text, year if not birth else today.year):
        return teacher
    if verdict and not _ASKS_EXCEPTION.search(text):
        paid = ''
        if _ASKS_PAID_YEARS.search(text):
            # Hỏi "phải đóng bao nhiêu năm" thì điều luật về số năm đóng đứng trước, tách khỏi điều luật về tuổi.
            paid, verdict = _LAW_64.replace('còn cần', 'cần') + ' ', verdict.replace(' ' + _LAW_64, '')
        early = _EARLY_RULE.search(verdict) if not paid else None
        if early:
            # Kết luận theo nghề được nghỉ sớm thì căn cứ của nghề đó phải đứng đầu (TH31 23/12: dẫn khoản 2 Điều 169).
            law = early[1].replace('Bộ luật Lao động', 'Bộ luật Lao động số 45/2019/QH14') if 'số 45/2019' not in early[1] else early[1]
            return (f'Theo {law}, người làm nghề này được nghỉ hưu sớm hơn tối đa {early[2]} tuổi. '
                    'Theo khoản 2 Điều 169 Bộ luật Lao động, tuổi nghỉ hưu bình thường tăng dần theo từng năm. '
                    + verdict.replace(early[0], '').strip())
        return paid + ('Theo khoản 2 Điều 169 Bộ luật Lao động số 45/2019/QH14, tuổi nghỉ hưu tăng dần theo từng năm. '
                'Lao động nam đến năm 2028 là đủ 62 tuổi. Lao động nữ đến năm 2035 là đủ 60 tuổi. ' + verdict)
    return (
        # Chỉ nêu kết quả đã tính, không nêu mốc 2021, để Gemini không lấy nhầm mốc đó làm đáp án.
        'Theo khoản 2 Điều 169 Bộ luật Lao động số 45/2019/QH14, tuổi nghỉ hưu trong điều kiện lao động bình thường được tính theo từng năm. '
        f'Trong năm {year}, tuổi này là {_say(retirement_age("nam", year))} với lao động nam. '
        f'Tuổi này là {_say(retirement_age("nu", year))} với lao động nữ. '
        'Theo khoản 3 Điều 169 Bộ luật này, một số người có thể nghỉ hưu ở tuổi thấp hơn, không quá 5 tuổi. '
        'Đó là người suy giảm khả năng lao động, làm nghề nặng nhọc, độc hại hoặc ở vùng đặc biệt khó khăn. '
        'Mức thấp hơn này có ngoại lệ khi luật khác quy định. '
        'Một số trường hợp tại Điều 64, Điều 65 Luật Bảo hiểm xã hội số 41/2024/QH15 được thấp hơn tối đa 10 tuổi. '
        'Theo khoản 4 Điều 169 Bộ luật này, người có trình độ chuyên môn, kỹ thuật cao có thể nghỉ hưu muộn hơn, không quá 5 tuổi.'
        + (f' {verdict}' if verdict else '')
    )
