"""Số tháng và mức hưởng trợ cấp thất nghiệp theo Điều 39 Luật Việc làm số 74/2025/QH15.

Gemini hay tính sai số tháng hưởng (ví dụ đóng 24 tháng nói thành 2 tháng); module này tính
đúng theo công thức trong luật rồi đưa kết quả vào ngữ cảnh, giống tuổi nghỉ hưu.
"""
import calendar
import re
from datetime import date

from doc_names import document_name
from money import salary_vnd, vnd
from paid_time import paid_durations, paid_months
from spoken_quantities import END_EVENT, date_is_bound, date_mentions, duration_mentions, normalize

_TOPIC = re.compile(r'thất nghiệp|\bbhtn\b', re.I)
# Hỏi tiền tối đa ("tối đa được bao nhiêu tiền"), không phải thời gian hưởng tối đa (T041).
_CAP = re.compile(r'tối đa[^.?!]*(?:tiền|mức hưởng)|(?:tiền|mức hưởng)[^.?!]*tối đa', re.I)
_CONTRIBUTION_ASK = re.compile(r'trừ vào lương|bị trừ|phải đóng|tiền đóng|mức đóng|đóng (?:là |hết )?bao nhiêu|'
                               r'người lao động đóng|công ty đóng|doanh nghiệp đóng', re.I)
_RATE = ('Theo khoản 1 Điều 39 Luật Việc làm số 74/2025/QH15, trợ cấp thất nghiệp hằng tháng bằng 60% bình quân lương đóng. '
         'Bình quân này tính theo tiền lương tháng đóng bảo hiểm thất nghiệp của 06 tháng gần nhất. '
         'Mức hưởng tối đa không quá 05 lần mức lương tối thiểu vùng.')
_NEXT_STEPS = ('Theo điểm c khoản 1 Điều 38 Luật Việc làm số 74/2025/QH15, hồ sơ hưởng trợ cấp thất nghiệp phải nộp đủ trong 03 tháng. '
               'Thời hạn này tính từ ngày chấm dứt hợp đồng lao động. '
               'Theo Điều 16 Nghị định số 374/2025/NĐ-CP, hồ sơ nộp tại tổ chức dịch vụ việc làm công. '
               'Hồ sơ được xem xét trong 15 ngày làm việc kể từ ngày nhận đủ. '
               'Theo khoản 3 Điều 39 Luật Việc làm này, thời điểm hưởng là ngày làm việc thứ 11 kể từ ngày nộp đủ hồ sơ. '
               'Theo Điều 40 Luật này, hằng tháng phải thông báo tìm kiếm việc làm cho tổ chức dịch vụ việc làm công nơi đang hưởng.')
# "nghỉ việc ngày 30/4", "nghỉ 28/02/2026", "chấm dứt hợp đồng từ 15/3/2026"; nghỉ thai sản/phép/ốm không tính.
_QUIT_DATE = re.compile(rf'\b(?:{END_EVENT}|nghỉ làm)\s+(?:(?:kể từ|từ|vào|hôm|ngày|đúng|là)\s+)*'
                        r'(\d{1,2})/(\d{1,2})(?:/((?:19|20)\d{2}))?\b', re.I)


# Chỉ gắn một thời lượng với BHTN khi tên bảo hiểm đi cùng con số.
_BHTN = r'(?:bảo hiểm thất nghiệp|bhtn)'
_BHTN_BEFORE = re.compile(rf'\b(?:{_BHTN}|(?:đóng|tham gia) thất nghiệp)(?:\s+(?:đã|đóng|được|đủ|là|trong|thêm|tổng cộng))*\s*$')
_BHTN_AFTER = re.compile(rf'\s+(?:(?:đóng\s+)?{_BHTN}|đóng thất nghiệp)\b')
_RECEIVING = re.compile(r'\b(?:hưởng|nhận|lĩnh|trợ cấp)(?:\s+trợ cấp)?\s*$')
_UNCONFIRMED_PERIOD = re.compile(
    r'\b(?:chưa|không|thiếu|cần|phải|sắp|sẽ|dự kiến|dự định|muốn)\b')
_CLAUSE_BREAK = re.compile(r'[;?!]|[.,](?!\d)|\b(?:nhưng|sau đó|và)\b')
_SUCCESSIVE = re.compile(r'\b(?:sau đó|tiếp đó|kế tiếp|tiếp theo|đóng (?:tiếp|thêm))\b')
_UNUSED_TOTAL = re.compile(
    rf'\b(?:tổng(?: số tháng| thời gian)?(?: đã)? đóng\s+{_BHTN}\s+(?:còn lại|chưa hưởng)|'
    rf'tổng thời gian (?:đóng )?(?:{_BHTN} )?còn được (?:tính|sử dụng))'
    r'(?:\s+(?:đã |tính |gồm )?(?:cả )?(?:số tháng )?bảo lưu)?(?:\s+(?:là|được|còn))*\s*:?\s*$')
_PAST_BENEFIT = re.compile(
    rf'\b(?:đã|từng|vừa) (?:được )?(?:hưởng|nhận|lĩnh|lãnh)'
    rf'(?:\s+\d+\s+(?:tháng|năm))?\s+(?:trợ cấp(?:\s+thất nghiệp)?|{_BHTN}|thất nghiệp)\b')
_NEGATED_EVENT = re.compile(r'\b(?:chưa|không|chẳng)(?: hề| bao giờ| phải(?: là)?)?\s*$')
_OTHER_SCHEME = re.compile(r'\b(?:bảo hiểm (?:xã hội|y tế|tự nguyện)|bhxh|bhyt)\b')
_LAST_PAYMENT = re.compile(rf'\b(?:tháng (?:cuối(?: cùng)? (?:(?:tôi|em|mình) )?đóng|đóng (?:{_BHTN} )?cuối(?: cùng)?)|'
                           rf'đóng (?:{_BHTN} )?lần cuối)(?:\s+{_BHTN})?\b')
_REGION = re.compile(r'\bvùng\s+(iv|iii|ii|i|[1-4])\b')
_WORK_LINK = re.compile(r'(?:[\s,:]|(?:là|ở|tại|vào|tháng|ngày|thuộc|nơi làm việc|nơi đóng|'
                        r'địa bàn|công ty|làm việc|tôi)\b)*')


def _unemployment_periods(words):
    explicit, implicit = [], []
    paid = set(paid_durations(words)) if not _OTHER_SCHEME.search(words) else set()
    for duration in duration_mentions(words):
        before = words[:duration.start]
        after = words[duration.end:]
        clause = _CLAUSE_BREAK.split(before)[-1]
        label = _BHTN_BEFORE.search(before)
        if (_UNCONFIRMED_PERIOD.search(clause) or re.match(r'\s+(?:sắp )?tới\b', after)
                or _RECEIVING.search(before[:label.start()] if label else before)):
            continue
        if label or _BHTN_AFTER.match(after):
            explicit.append(duration)
        elif duration in paid:
            implicit.append(duration)
    if not explicit:
        return implicit
    # Sau một đợt đóng BHTN, "sau đó đóng thêm …" có thể lược tên bảo hiểm.
    selected = []
    for period in sorted(explicit + implicit, key=lambda p: p.start):
        if period in explicit or (selected and _SUCCESSIVE.search(words[selected[-1].end:period.start])):
            selected.append(period)
    return selected


def _total_months(words, periods):
    if not periods:
        return None
    totals = [p for p in periods if re.search(r'\b(?:tổng cộng|tổng thời gian|cộng dồn)\b[^.,;?!\d]*$', words[:p.start])]
    if len(periods) == 1:
        value = periods[0].value
    elif len(totals) == 1:
        value = totals[0].value
    elif all(_SUCCESSIVE.search(words[a.end:b.start]) for a, b in zip(periods, periods[1:])):
        value = sum(p.value for p in periods)
    else:
        return None
    return int(value) if value == value.to_integral_value() else None


# "tôi làm ở vùng 1": nơi làm việc, khác "nhà tôi ở vùng 1".
_WORK_REGION = re.compile(r'\b(?:làm(?: việc)?|công ty|cty|đóng|lương|triệu(?: đồng)?)\b(?:\s+(?:tôi|em|mình|ở|tại|thuộc|nằm))*'
                          r'(?:\s+(?!nhà|quê|sống|trọ)[^\W\d]+){0,3},?\s+vùng\s+(iv|iii|ii|i|[1-4])\b')


def _capped_amount(code, at, salary, raw):
    if code.isdigit():
        code = ('i', 'ii', 'iii', 'iv')[int(code) - 1]
    # Legacy vẫn khởi động độc lập. Chỉ đường tính có đủ kỳ và vùng mới cần bảng lương.
    try:
        from legal_calc.params import NoAuthority, POLICY
    except (ModuleNotFoundError, FileNotFoundError):
        return None
    try:
        wage = POLICY.resolve('min_wage_' + code, at)
        rule = POLICY.resolve('unemployment_amount', at)
    except NoAuthority:
        return None
    source = wage.sources[0]
    name = document_name(source.path.rsplit('/', 1)[-1])
    cap = wage.value * rule.value['cap']
    return (f'lương tối thiểu vùng {code.upper()} tháng {at.month}/{at.year} là {vnd(wage.value)} '
            f'theo khoản 1 Điều {source.article} {name}. '
            f'Trần trợ cấp là {vnd(cap)}. Nếu {vnd(salary)} là bình quân lương đóng của 06 tháng gần nhất '
            f'và đủ điều kiện hưởng, mức hưởng mỗi tháng là {vnd(min(raw, cap))}.')


def _caps_by_region(raw, today) -> str:
    """Chưa biết vùng nơi làm việc: nói trần từng vùng, hoặc nói mức này chưa chạm trần (S26 23/12)."""
    try:
        from legal_calc.params import NoAuthority, POLICY
        at = today or date.today()
        caps = [POLICY.resolve('min_wage_' + code, at).value * POLICY.resolve('unemployment_amount', at).value['cap'] for code in ('i', 'ii', 'iii', 'iv')]
    except (ModuleNotFoundError, FileNotFoundError, NoAuthority):
        return 'Cần đối chiếu mức lương vùng của tháng đóng cuối để chốt số tiền.'
    if raw <= caps[-1]:
        return f'Theo lương tối thiểu năm {at.year}, số tiền này chưa chạm trần của vùng nào nên được nhận đủ.'
    names = ('vùng I', 'vùng II', 'vùng III', 'vùng IV')
    each = ', '.join(f'{name} nhận đủ {vnd(raw)}' if raw <= cap else f'{name} nhận tối đa {vnd(cap)}' for name, cap in zip(names, caps))
    return f'Theo lương tối thiểu năm {at.year}, mỗi tháng {each}. Vùng tính theo nơi công ty hoạt động.'


def _work_region_amount(words, salary, raw, today):
    """Nói vùng làm việc mà không nói tháng đóng cuối: áp mức lương vùng của tháng này và nói rõ giả định."""
    regions = {match[1] for match in _WORK_REGION.finditer(words)}
    if len(regions) != 1 or list(date_mentions(words, today)):
        return None
    at = (today or date.today()).replace(day=1)
    capped = _capped_amount(regions.pop(), at, salary, raw)
    return capped and f'nếu tháng đóng cuối là tháng {at.month}/{at.year} thì {capped}'


def _monthly_amount(text, salary, today):
    raw = (salary * 60 + 50) // 100
    words = normalize(text)
    for last in _LAST_PAYMENT.finditer(words):
        # Kỳ đóng và vùng phải cùng nói về lần đóng cuối.
        clause = re.split(r'[;?!]|\.(?!\d)', words[last.end():], maxsplit=1)[0]
        months = [m for m in date_mentions(clause, today) if len(m.value) >= 7
                  and not date_is_bound(clause, m.start, m.end)]
        regions = list(_REGION.finditer(clause))
        if len(months) != 1 or len(regions) != 1:
            continue
        month, region = months[0], regions[0]
        # Bỏ hai giá trị đã nhận rồi kiểm phần nối để loại vùng cư trú hay kỳ nộp hồ sơ.
        spans = sorted([(month.start, month.end), region.span()])
        before = clause[:spans[0][0]]
        between = clause[spans[0][1]:spans[1][0]]
        if not all(_WORK_LINK.fullmatch(part) for part in (before, between)):
            continue
        # Vị ngữ sau tên vùng có thể xác định đây là nơi ở, kể cả khi kỳ đóng đứng ngay trước.
        tail = clause[region.end():].lstrip(' ,') if region.start() > month.start else ''
        if (re.match(r'(?:là|chỉ|mới|không|nơi|quê|cư trú|thường trú|tạm trú)\b', tail)
                and not re.match(r'(?:là )?nơi (?:tôi |em |mình )?(?:làm việc|đóng)\b', tail)):
            continue
        month_start = date.fromisoformat(month.value[:7] + '-01')
        capped = _capped_amount(region[1], month_start, salary, raw)
        if capped is None:
            break
        return capped
    now = _work_region_amount(words, salary, raw, today)
    if now:
        return now
    caps = _caps_by_region(raw, today) if 'vùng' not in words and not list(date_mentions(words, today)) else ''
    if 'chưa chạm trần' in caps:
        # "số tiền trước khi áp trần là 7.200.000 đồng" làm người nghe tưởng còn bị trừ (TT05 23/12).
        return f'nếu {vnd(salary)} là bình quân lương của 06 tháng đóng gần nhất thì mức hưởng mỗi tháng là {vnd(raw)}. {caps}'
    return (f'nếu {vnd(salary)} là bình quân lương của 06 tháng đóng gần nhất, số tiền trước khi áp trần là {vnd(raw)}. '
            'Mức thực hưởng bị giới hạn ở 05 lần mức lương tối thiểu vùng tại tháng cuối cùng đóng bảo hiểm thất nghiệp. '
            + (caps or 'Cần đối chiếu mức lương vùng của tháng đóng cuối để chốt số tiền.'))


_TOTAL_ASK = re.compile(r'\btổng\b|tất cả|cả thảy|cả đợt|hết đợt', re.I)
_EACH_MONTH = re.compile(r'(?:số tiền trước khi áp trần|mức hưởng mỗi tháng) là (\d{1,3}(?:\.\d{3})+) đồng')


def benefit_months(paid_months: int) -> int:
    """Khoản 2 Điều 39: đủ 12–36 tháng hưởng 3 tháng, mỗi 12 tháng thêm 1 tháng, tối đa 12 tháng."""
    if paid_months < 12:
        return 0
    return min(3 + max(0, paid_months - 36) // 12, 12)


def _add_months(year: int, month: int, day: int, months: int) -> tuple[int, int, int]:
    total = month - 1 + months
    year, month = year + total // 12, total % 12 + 1
    return year, month, min(day, calendar.monthrange(year, month)[1])


_NOW = re.compile(r'\b(?:giờ|nay|hiện tại|hiện)\b(?: (?:là|đang|đã|mới|đến|tới))*(?: (?:ngày |mùng |hôm )?(\d{1,2})/(\d{1,2})| (đầu |giữa |cuối )?tháng (\d{1,2}))', re.I)


def _already_late(text: str, day: int, month: int) -> bool | None:
    """Người hỏi nói "giờ là cuối tháng 12": đã quá 03 tháng từ ngày nghỉ chưa; sát ngày mà không rõ thì None."""
    now = _NOW.search(text)
    if not now:
        return None
    now_month = int(now[2] or now[4])
    gap = (now_month - month) % 12
    if gap != 3:
        return gap > 3
    first, last = (int(now[1]),) * 2 if now[1] else {'đầu ': (1, 10), 'giữa ': (11, 20), 'cuối ': (21, 31)}.get((now[3] or '').lower(), (1, 31))
    return False if last <= day else True if first > day else None


def _deadline(text: str, today: date | None) -> str | None:
    """Hạn nộp hồ sơ: 03 tháng kể từ ngày chấm dứt hợp đồng (điểm c khoản 1 Điều 38 Luật Việc làm 2025)."""
    match = _QUIT_DATE.search(text)
    if not match or date_is_bound(text, match.start(1), match.end()):
        return None
    day, month = int(match.group(1)), int(match.group(2))
    year = int(match.group(3)) if match.group(3) else None
    # Năm không nêu thì chỉ tính ngày/tháng (dùng năm nhuận để 29/2 không lỗi), không kết luận đã quá hạn.
    try:
        date(year or 2024, month, day)
    except ValueError:
        return None
    end_year, end_month, end_day = _add_months(year or 2024, month, day, 3)
    when = f'{end_day}/{end_month}' + (f'/{end_year}' if year else '')
    late = None if year else _already_late(text, day, month)
    if late is not None:
        result = (f'không kịp, nghỉ việc ngày {day}/{month} thì hạn nộp là hết ngày {when}, giờ đã quá hạn nên lần này không được hưởng. '
                  'Theo khoản 1 Điều 35 Luật này, những tháng đã đóng mà chưa hưởng vẫn được cộng vào lần sau.' if late else
                  f'còn kịp, nghỉ việc ngày {day}/{month} thì được nộp đến hết ngày {when}. Bạn nên nộp sớm tại trung tâm dịch vụ việc làm hoặc qua Cổng Dịch vụ công quốc gia.')
        return ('Theo điểm c khoản 1 Điều 38 Luật Việc làm số 74/2025/QH15, hồ sơ hưởng trợ cấp thất nghiệp phải nộp trong 03 tháng kể từ ngày chấm dứt hợp đồng lao động. '
                f'Như vậy, {result}')
    sentence = ('Theo điểm c khoản 1 Điều 38 Luật Việc làm số 74/2025/QH15, hồ sơ hưởng trợ cấp thất nghiệp phải nộp '
                'trong 03 tháng. Thời hạn này tính từ ngày chấm dứt hợp đồng lao động. '
                f'Như vậy, nghỉ việc ngày {day}/{month}{f"/{year}" if year else ""} thì nộp đến hết ngày {when}. '
                'Mốc tính là ngày chấm dứt hợp đồng lao động, không phải ngày nhận quyết định thôi việc.')
    if year and today and date(end_year, end_month, end_day) < today:
        sentence += f' Tính đến ngày {today.day}/{today.month}/{today.year} thì thời hạn này đã qua.'
    return sentence


_QUIT_ILLEGALLY = re.compile(r'nghỉ ngang|tự ý (?:nghỉ|bỏ)|bỏ việc|bỏ ngang|(?:không|chưa|chẳng)\s+(?:hề\s+)?báo trước|'
                             r'(?:đơn phương|nghỉ việc|chấm dứt)[^.?!;]{0,40}trái (?:pháp )?luật', re.I)
# Bị đuổi vì kỷ luật vẫn là chấm dứt hợp đồng đúng luật (khoản 8 Điều 34 Bộ luật Lao động) (y1 Y22).
_DISMISSED = re.compile(r'sa thải|(?:bị|được)\s+(?:công ty\s+|sếp\s+|chủ\s+)?đuổi|đuổi việc|buộc thôi việc', re.I)
_LATE_FILING = re.compile(r'(?:nghỉ (?:việc|làm)|thôi việc|chấm dứt hợp đồng)[^.?!;\d]{0,20}(\d{1,2})\s*(tháng|năm)\s*(?:rồi|nay|mới)'
                          r'[^.?!;]{0,40}(?:hồ sơ|\bnộp\b|đăng ký|làm thủ tục)', re.I)
# "trễ hạn thì sao": không nêu nghỉ đã bao lâu (M02 23/12: Gemini kể sang hạn nhận quyết định).
_LATE = r'(?:trễ|muộn|quá (?:thời )?hạn|quá 0?3 tháng)'
_FILED_LATE = re.compile(rf'(?:hồ sơ|đăng ký|làm thủ tục)[^.?!;]{{0,60}}{_LATE}|{_LATE}[^.?!;]{{0,20}}(?:hồ sơ|đăng ký|làm thủ tục)', re.I)
_FILING_TIME = re.compile(r'(?:nộp|hồ sơ|đăng ký|làm thủ tục)[^.?!;]*(?:bao lâu|mấy tháng|khi nào|thời hạn|hạn (?:nộp|cuối|chót))|'
                          r'(?:thời hạn|hạn|bao lâu|mấy tháng)[^.?!;]*(?:nộp|hồ sơ)', re.I)
_WORK_LAW = 'Luật Việc làm số 74/2025/QH15'


_LATER_JOB = re.compile(r'cộng|sau này|đi làm lại|bảo lưu|mất (?:luôn|hết|trắng)|lần sau', re.I)


def _denied(text: str) -> str | None:
    """Không được hưởng dù đủ số tháng đóng: nghỉ trái luật, hoặc nộp hồ sơ quá 03 tháng (khoản 1 Điều 38)."""
    if _QUIT_ILLEGALLY.search(text):
        return (f'Theo điểm a khoản 1 Điều 38 {_WORK_LAW}, người đơn phương chấm dứt hợp đồng lao động trái pháp luật không được hưởng '
                'trợ cấp thất nghiệp. Như vậy, nghỉ ngang mà không báo trước là trái pháp luật nên không được hưởng trợ cấp thất nghiệp. '
                'Trường hợp luật cho nghỉ không cần báo trước tại khoản 2 Điều 35 Bộ luật Lao động số 45/2019/QH14 thì vẫn được xét hưởng.'
                + (f' Theo khoản 1 Điều 35 {_WORK_LAW}, thời gian đóng mà chưa hưởng trợ cấp thì được tính gộp từ khi bắt đầu đóng. '
                   'Số tháng đã đóng không mất, vẫn được cộng với lần đi làm sau.' if _LATER_JOB.search(text) else ''))
    late = _LATE_FILING.search(text)
    if late:
        months = int(late[1]) * (12 if late[2].lower() == 'năm' else 1)
        said = f'{late[1]} {late[2].lower()}'
        result = (f'nghỉ việc {said} mới nộp là đã quá 03 tháng nên không còn đủ điều kiện hưởng trợ cấp thất nghiệp lần này'
                  if months > 3 else f'nghỉ việc {said} thì vẫn trong hạn nộp hồ sơ, cần nộp đủ trước khi hết 03 tháng')
        return (f'Theo điểm c khoản 1 Điều 38 {_WORK_LAW}, hồ sơ hưởng trợ cấp thất nghiệp phải nộp đủ trong 03 tháng kể từ ngày chấm '
                f'dứt hợp đồng. Như vậy, {result}.')
    if _FILED_LATE.search(text):
        return (f'Theo điểm c khoản 1 Điều 38 {_WORK_LAW}, hồ sơ hưởng trợ cấp thất nghiệp phải nộp đủ trong 03 tháng kể từ ngày chấm dứt '
                'hợp đồng. Như vậy, nộp trễ hạn thì không được hưởng trợ cấp thất nghiệp lần này. Theo khoản 1 Điều 35 Luật này, thời gian '
                'đã đóng mà chưa hưởng vẫn được cộng vào lần xét hưởng sau.')
    return None


_CONTRACT = re.compile(r'hợp đồng (?:lao động )?(?:có thời hạn |thời hạn )?(\d{1,2}) (tháng|năm)', re.I)
_SPREAD = re.compile(r'(?:rải(?: rác)?|trong(?: vòng| khoảng)?)\s+(?:trong\s+)?(\d{1,2}) tháng', re.I)


def _in_window(text: str, paid: int) -> str | None:
    """12 tháng đóng nằm rải trong bao lâu: xét 24 tháng, riêng hợp đồng từ đủ 1 đến dưới 12 tháng xét 36 tháng (điểm b khoản 1 Điều 38)."""
    contract, spread = _CONTRACT.search(text), _SPREAD.search(text)
    if not contract or not spread or not re.search(r'điều kiện|được|đủ', text, re.I) or int(spread[1]) < paid or paid < 12:
        return None
    short = contract[2].lower() == 'tháng' and int(contract[1]) < 12
    window, over = (36 if short else 24), int(spread[1])
    rule = (f'Theo điểm b khoản 1 Điều 38 {_WORK_LAW}, hợp đồng từ đủ 01 tháng đến dưới 12 tháng thì phải đóng đủ 12 tháng trong 36 tháng trước khi nghỉ. '
            if short else f'Theo điểm b khoản 1 Điều 38 {_WORK_LAW}, phải đóng đủ 12 tháng trong 24 tháng trước khi nghỉ. ')
    result = (f'vẫn nằm trong {window} tháng nên đủ điều kiện về thời gian đóng và được hưởng {benefit_months(paid)} tháng trợ cấp thất nghiệp'
              if over <= window else f'vượt quá {window} tháng nên chưa đủ điều kiện về thời gian đóng, trừ khi trong {window} tháng cuối vẫn có đủ 12 tháng')
    return (f'{rule}Như vậy, {paid} tháng đóng rải trong {over} tháng {result}. Cần thêm việc nghỉ đúng luật và nộp hồ sơ trong 03 tháng.')


_KEPT_ASK = re.compile(r'\bdư\b|bảo lưu|để dành|cộng (?:dồn|vào|cho)|còn lại|mất (?:không|luôn)', re.I)


def unemployment_fact(text: str, today: date | None = None) -> str | None:
    """Dòng dữ kiện tính sẵn cho câu hỏi về thời gian/mức hưởng trợ cấp thất nghiệp; None nếu không tính được."""
    if not _TOPIC.search(text):
        return None
    denied = _denied(text)
    if denied:
        return denied
    # Có ngày nghỉ, số tháng đóng thì phần tính bên dưới cho ra ngày hết hạn và số tháng hưởng.
    if _FILING_TIME.search(text) and not re.search(r'\d', text):
        return (f'Theo điểm c khoản 1 Điều 38 {_WORK_LAW}, phải nộp đủ hồ sơ hưởng trợ cấp thất nghiệp trong 03 tháng kể từ ngày chấm dứt hợp đồng. '
                'Như vậy, người nghỉ việc có 03 tháng kể từ ngày nghỉ việc để nộp hồ sơ. Nơi nộp là tổ chức dịch vụ việc làm công, theo Điều 16 '
                'Nghị định số 374/2025/NĐ-CP. Nộp trễ thì không được hưởng lần này.')
    parts = []
    words = normalize(text)
    periods = _unemployment_periods(words)
    paid = _total_months(words, periods)
    months = 0
    if _DISMISSED.search(text):
        parts.append(f'Theo điểm a khoản 1 Điều 38 {_WORK_LAW}, chỉ hai trường hợp nghỉ việc không được hưởng trợ cấp thất nghiệp. '
                     'Đó là tự ý chấm dứt hợp đồng trái pháp luật và nghỉ việc khi đã đủ điều kiện hưởng lương hưu. '
                     'Theo điểm b khoản 1 Điều 14 Nghị định số 374/2025/NĐ-CP, quyết định sa thải là giấy tờ dùng để nộp hồ sơ. '
                     'Như vậy, người bị sa thải vẫn được hưởng trợ cấp thất nghiệp'
                     + ('.' if paid and benefit_months(paid) else ' nếu đủ thời gian đóng và nộp hồ sơ trong 03 tháng.'))
    previous_award = any(not _NEGATED_EVENT.search(words[:m.start()]) for m in _PAST_BENEFIT.finditer(words))
    if previous_award:
        unused = [p for p in duration_mentions(words) if _UNUSED_TOTAL.search(words[:p.start])]
        available = _total_months(words, unused)
        if available is not None:
            paid = available
    if previous_award and available is None:
        declared = f'Người hỏi nêu đã đóng bảo hiểm thất nghiệp {paid} tháng. ' if paid is not None else ''
        parts.append('Theo khoản 1 và khoản 2 Điều 35 Luật Việc làm số 74/2025/QH15, thời gian đã dùng để hưởng trợ cấp không tính lại. '
                     + declared + 'Cần biết số tháng đóng từ sau lần hưởng trước và số tháng còn được bảo lưu để tính lượt này.')
    elif paid is not None and (window := _in_window(words, paid)):
        return window
    elif paid is not None:
        months = benefit_months(paid)
        if months:
            parts.append('Theo khoản 2 Điều 39 Luật Việc làm số 74/2025/QH15, đóng từ đủ 12 tháng đến đủ 36 tháng được hưởng 3 tháng trợ cấp thất nghiệp. '
                         'Sau đó cứ đủ thêm 12 tháng đóng được hưởng thêm 1 tháng. Tối đa là 12 tháng. '
                         f'Như vậy, đóng bảo hiểm thất nghiệp {paid} tháng thì được hưởng {months} tháng trợ cấp thất nghiệp, nếu đủ điều kiện hưởng tại Điều 38. '
                         'Các điều kiện gồm chấm dứt hợp đồng đúng luật, nộp hồ sơ đúng hạn, chưa có việc làm.')
            if 36 < paid <= 144 and re.search(r'\bdư\b|bảo lưu|để dành', text, re.I) and not previous_award:
                left = (paid - 36) % 12
                parts[-1] = parts[-1].replace(' Các điều kiện gồm', (f' Phần dư là {left} tháng đóng, được bảo lưu cho lần sau theo khoản 1 Điều 8 Nghị định số 374/2025/NĐ-CP.'
                                                                      if left else ' Không có tháng đóng nào dư.') + ' Các điều kiện gồm')
            if paid > 144 and _KEPT_ASK.search(text):
                return ('Theo khoản 1 Điều 8 Nghị định số 374/2025/NĐ-CP, đóng trên 144 tháng thì thời gian chưa được giải quyết hưởng không được bảo lưu. '
                        'Theo khoản 2 Điều 39 Luật Việc làm số 74/2025/QH15, mỗi lần được hưởng tối đa 12 tháng, ứng với 144 tháng đóng. '
                        f'Như vậy, {paid - 144} tháng dư không được bảo lưu cho lần sau. '
                        'Lần sau tính lại từ đầu, theo số tháng đóng mới khi đi làm lại.')
        else:
            parts.append('Theo điểm b khoản 1 Điều 38 Luật Việc làm số 74/2025/QH15, người lao động phải đóng bảo hiểm thất nghiệp từ '
                         'đủ 12 tháng trở lên mới đủ điều kiện hưởng trợ cấp thất nghiệp. '
                         f'Như vậy, đóng bảo hiểm thất nghiệp {paid} tháng là chưa đủ 12 tháng nên chưa đủ điều kiện '
                         'hưởng trợ cấp thất nghiệp.')
    elif len(periods) > 1:
        parts.append('Cần xác nhận các đợt đóng có nối tiếp nhau hay số tháng đã nêu là tổng thời gian đóng bảo hiểm thất nghiệp.')
    # "BHTN trừ vào lương bao nhiêu", "phần người lao động phải đóng" hỏi tiền đóng, không hỏi tiền hưởng (tầng A 29/11).
    salary = salary_vnd(text) if not _CONTRIBUTION_ASK.search(text) else None
    if salary:
        conclusion = 'Ngoài ra,' if paid is not None else 'Như vậy,'
        rule = _RATE.replace('Luật Việc làm số 74/2025/QH15', 'Luật này') if parts else _RATE
        amount = _monthly_amount(text, salary, today)
        monthly = _EACH_MONTH.search(amount)
        if months and monthly and _TOTAL_ASK.search(text):
            total = int(monthly[1].replace('.', '')) * months
            amount += f' Tổng cộng {months} tháng trợ cấp thất nghiệp là {vnd(total)}{", trước khi áp trần" if "trước khi áp trần" in monthly[0] else ""}.'
        parts.append(f'{rule} {conclusion} ' + amount)
    if _CAP.search(text) and not salary:
        parts.append(_RATE.replace('Luật Việc làm số 74/2025/QH15', 'Luật này') if parts else _RATE)
    deadline = _deadline(text, today)
    if deadline:
        if any('Như vậy,' in part for part in parts):
            deadline = deadline.replace('Như vậy,', 'Ngoài ra,')
        parts.append(deadline.replace('Luật Việc làm số 74/2025/QH15', 'Luật này') if parts else deadline)
    if not parts:
        if _OTHER_SCHEME.search(normalize(text)) and paid_months(text) is not None:
            return ('Theo khoản 2 Điều 39 Luật Việc làm số 74/2025/QH15, thời gian hưởng tính theo số tháng đóng bảo hiểm thất nghiệp. '
                    'Cần biết riêng số tháng đã đóng bảo hiểm thất nghiệp để tính thời gian hưởng.')
        return None
    # Người hỏi đủ điều kiện về thời gian đóng hoặc hỏi tiền hưởng thì chắc chắn hỏi tiếp nộp ở đâu, hạn nào, khi nào
    # nhận tiền (tầng C MOC06, NT005, NT020; đối chiếu nguyên văn Luật 74/2025 và Nghị định 374/2025 trong kho).
    if months or (salary and not (paid is not None and not months)):
        parts.append(_NEXT_STEPS.replace('Luật Việc làm số 74/2025/QH15', 'Luật này'))
    return ' '.join(parts)
