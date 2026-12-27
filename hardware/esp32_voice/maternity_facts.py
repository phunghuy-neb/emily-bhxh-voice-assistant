"""Dữ kiện nêu sẵn về chế độ thai sản bắt buộc (Luật BHXH 2024): dưỡng sức sau sinh, chồng nghỉ khi vợ sinh,
sảy thai/thai lưu, nghỉ việc trước khi sinh.

Chẩn đoán 28/11/2026: Gemini có đúng điều trong ngữ cảnh nhưng chọn nhầm (dùng Điều 94 tự nguyện cho người nghỉ việc
trước sinh, bỏ ý "liên tục", bỏ trợ cấp 02 lần, coi thai lưu tuần 32 như sảy thai nghỉ 50 ngày).
"""
import re
import unicodedata

from bhyt_facts import LAW as HEALTH_LAW
from money import OLD_REFERENCE_LEVEL, REFERENCE_LEVEL, leave_days, salary_vnd, vnd
from paid_time import paid_months

LAW = 'Luật Bảo hiểm xã hội số 41/2024/QH15'

_RECOVERY = re.compile(r'dưỡng sức|phục hồi sức', re.I)
_AFTER_BIRTH = re.compile(r'sau sinh|sinh con|thai sản|\bsinh\b|\bđẻ\b|sảy thai|sẩy thai|phá thai', re.I)
_VOLUNTARY = re.compile(r'tự nguyện', re.I)
_CAESAREAN = re.compile(r'\bmổ\b|phẫu thuật', re.I)
_MANY = re.compile(r'(?:sinh|đẻ|con) (?:đôi|ba|tư)\b|(?:hai|2|ba|3) con', re.I)
# "nghỉ dưỡng sức 10 ngày thì tháng đó có đóng bhxh không" hỏi chuyện đóng, không hỏi dưỡng sức (GQ063).
_PAY = re.compile(r'\bđóng\b', re.I)


def _recovery_total(text: str) -> str:
    """Có số ngày nghỉ thì nhân ra tiền (TT25 23/12: chỉ nói tiền một ngày)."""
    days = leave_days(text)
    if not days:
        return ''
    most = 10 if _MANY.search(text) else 7 if _CAESAREAN.search(text) else 5
    if days > most:
        return f' Hỏi nghỉ {days} ngày nhưng chỉ được hưởng tối đa {most} ngày, tổng cộng {vnd(REFERENCE_LEVEL * 0.3 * most)}.'
    return f' Nghỉ {days} ngày thì tổng cộng được {vnd(REFERENCE_LEVEL * 0.3 * days)}.'


def maternity_recovery_fact(text: str) -> str | None:
    """Dưỡng sức sau thai sản: trong 30 ngày, nghỉ liên tục, 10/07/05 ngày, 30% mức tham chiếu (Điều 60)."""
    if not (_RECOVERY.search(text) and _AFTER_BIRTH.search(text)) or _PAY.search(text):
        return None
    return (f'Theo khoản 1 Điều 60 {LAW}, lao động nữ chưa phục hồi sức khỏe được nghỉ dưỡng sức, phục hồi sức khỏe sau thai sản. '
            'Việc nghỉ phải trong 30 ngày kể từ ngày hết thời gian nghỉ hưởng chế độ thai sản. '
            'Thời gian nghỉ này là liên tục, tính cả ngày nghỉ lễ, tết và ngày nghỉ hằng tuần. '
            'Theo khoản 2 Điều 60 Luật này, tối đa là 10 ngày nếu sinh một lần từ hai con trở lên. '
            'Nếu sinh con phải phẫu thuật thì tối đa 07 ngày. Trường hợp khác tối đa 05 ngày. '
            'Số ngày do người sử dụng lao động và công đoàn cơ sở quyết định. '
            'Theo khoản 1 Điều 11 Thông tư số 12/2025/TT-BNV, số ngày tối đa này tính cho từng lần nghỉ việc hưởng chế độ thai sản. '
            'Theo khoản 3 Điều 60 Luật này, mỗi ngày được hưởng 30% mức tham chiếu. '
            'Như vậy, những ngày nghỉ dưỡng sức sau thai sản phải nghỉ liên tục trong một đợt, kể cả ngày lễ, tết và cuối tuần. '
            'Không tách thành nhiều đợt rời nhau. Tối đa 10, 07 hoặc 05 ngày tùy trường hợp sinh.'
            + (' Sinh mổ thì được nghỉ tối đa 07 ngày.' if _CAESAREAN.search(text) and not _MANY.search(text) else '')
            + f' Mỗi ngày được {vnd(REFERENCE_LEVEL * 0.3)}.' + _recovery_total(text))


_ON_LEAVE_PAYS = re.compile(r'(?:nghỉ|thời gian|đang)\s+(?:hưởng\s+|chế độ\s+)*(?:thai sản|sinh|đẻ)\b[^.?!;]{0,40}?'
                            r'\b(?:có|phải|vẫn|bị)\s+(?:phải\s+)?đóng\b', re.I)


def maternity_contribution_fact(text: str) -> str | None:
    """Nghỉ sinh có phải đóng bảo hiểm không (khoản 8 Điều 53); hỏi cả BHYT thì nêu ai đóng (khoản 2 Điều 12)."""
    if not _ON_LEAVE_PAYS.search(text) or _VOLUNTARY.search(text) or _LOSS.search(text):
        return None
    health = ''
    if re.search(r'y tế|bhyt', text, re.I):
        health = (f' Bảo hiểm y tế do cơ quan bảo hiểm xã hội đóng khi nghỉ thai sản từ 14 ngày làm việc trở lên trong tháng, '
                  f'theo khoản 2 Điều 12 {HEALTH_LAW}.')
    return (f'Theo khoản 8 Điều 53 {LAW}, lao động nữ nghỉ sinh con hưởng chế độ thai sản thì không phải đóng bảo hiểm xã hội. '
            'Như vậy, trong thời gian nghỉ sinh, người lao động và người sử dụng lao động đều không phải đóng bảo hiểm xã hội. '
            f'Thời gian nghỉ này vẫn được tính là thời gian đóng bảo hiểm xã hội bắt buộc.{health}')


# "vợ tôi sinh tháng 5 năm 1972": năm sinh của người vợ, không phải vợ sinh con (c1 B02).
_OWN_BIRTH = re.compile(r'\bsinh\s+(?:ngày|tháng|năm|\d)?[\s\d/]*(?:(?:tháng|năm)[\s\d/]*)*?(?:19\d{2}|200\d|201[0-2])\b', re.I)
# "chăm vợ đẻ" (NT008, 28/11): người thường nói "đẻ" thay "sinh".
_HUSBAND = re.compile(r'vợ\b.{0,40}\b(?:sinh|đẻ)|chồng (?:em |tôi |mình )?(?:được|có được|thì được) nghỉ(?! hưu)', re.I)
_MONEY = re.compile(r'tiền|trợ cấp|được trả|được hưởng (?:gì|bao nhiêu)|hưởng bao nhiêu|mức hưởng|lương', re.I)
# Tầng A24: gõ sai "con thuu 2", "con thư 2".
_SECOND_CHILD = re.compile(r'con th\w{0,3} (?:hai|2)\b', re.I)
_HOLIDAY = re.compile(r'ngày (?:nghỉ )?(?:lễ|tết)|\btết\b|\blễ\b|nghỉ hằng tuần|thứ bảy|thứ 7|chủ nhật', re.I)
_LOSS = re.compile(r'sảy thai|sẩy thai|phá thai|thai lưu|thai bị lưu|lưu thai|thai chết|ngoài tử cung', re.I)
_TWINS = re.compile(r'sinh đôi|song thai|(?:thai|bầu|chửa) đôi|sinh ba|sinh tư', re.I)
_MORE_THAN_TWO = {'sinh ba': 3, 'sinh tư': 4}
# Tầng A 29/11: "sinh thường ở tuần thứ 30" là sinh con dưới 32 tuần tuổi → 07 ngày (điểm b khoản 2 Điều 53).
_WEEK = re.compile(r'(?:ở|lúc|khi|thai(?: được)?|non)\s+(?:tuần\s+(?:thứ\s+)?(\d{1,2})\b|(\d{1,2})\s*tuần)|'
                   r'(\d{1,2})\s*tuần tuổi', re.I)
_DATE = re.compile(r'\b(\d{1,2})/(\d{1,2})/(\d{4})\b')
# Tìm trên chữ bỏ dấu, chữ thường: câu gõ không dấu và lỗi gõ "xinh" (tầng A31, 28 câu).
_PLAIN_BIRTH = re.compile(r'\b(?:[sx]+i+n+h+|d+e+)\b(?:(?!\b(?:nop|ho so|nghi|kham)\b)[^.!?;/]){0,60}?'
                          + _DATE.pattern)
# Ngày gắn với việc khác: đứng ngay sau chữ chỉ việc đó, hoặc chữ đó đứng ngay sau ngày.
_EVENT = r'(?:nop|ho so|kham|di lam|lam lai|het|ket thuc|tro lai)'
_EVENT_BEFORE = re.compile(r'\b' + _EVENT + r'\b[^.,!?;]{0,15}$')
_EVENT_AFTER = re.compile(r'^\s*' + _EVENT + r'\b')
_BIRTH_WORD = re.compile(r'\b(?:[sx]+i+n+h+|d+e+)\b')
POPULATION_LAW_START = (2026, 7, 1)


# Trước 01/7/2026 mức tham chiếu bằng lương cơ sở 2.340.000 đồng (ví dụ tại Thông tư 88/2025/TT-BCA) (M6 lỗi 7).


def _reference(text: str) -> int:
    return OLD_REFERENCE_LEVEL if _born_before_population_law(text) else REFERENCE_LEVEL


def _children(text: str) -> int:
    """Số con trong một lần sinh: sinh đôi 2, sinh ba 3, sinh tư 4, còn lại 1."""
    if not _TWINS.search(text):
        return 1
    return next((n for word, n in _MORE_THAN_TWO.items() if word in text.lower()), 2)


def _premature(text: str) -> bool:
    return any(int(a or b or c) < 32 for a, b, c in _WEEK.findall(text))


def _plain(text: str) -> str:
    text = unicodedata.normalize('NFD', text.lower().replace('đ', 'd'))
    return ''.join(char for char in text if unicodedata.category(char) != 'Mn')


def _birth_date(text: str) -> tuple[int, int, int] | None:
    """Ngày sinh: ngày đứng sau chữ "sinh"; không thì ngày duy nhất không gắn với nộp hồ sơ, khám, đi làm lại.

    R7 (29/11): "sinh ngày 30/6, nộp hồ sơ ngày 10/8" từng lấy ngày lớn nhất. Câu "Ngày X em bắt đầu nghỉ và sinh"
    nêu chung ngày cho hai việc, vẫn là ngày sinh.
    """
    plain = _plain(text)
    def tied_to_event(match):
        return bool(_EVENT_BEFORE.search(plain[max(0, match.start() - 25):match.start()])
                    or _EVENT_AFTER.search(plain[match.end():match.end() + 20]))
    for birth in _PLAIN_BIRTH.finditer(plain):
        date_at = _DATE.search(plain, birth.start(), birth.end())
        if date_at and not tied_to_event(date_at):
            return tuple(int(part) for part in date_at.groups())
    candidates = [match for match in _DATE.finditer(plain) if not tied_to_event(match)]
    if len(candidates) == 1 and _BIRTH_WORD.search(plain):
        return tuple(int(part) for part in candidates[0].groups())
    return None


def _born_before_population_law(text: str) -> bool:
    """Chỉ ngày gắn với sự kiện sinh, không lấy ngày khám, nghỉ hay nộp hồ sơ làm ngày sinh."""
    birth = _birth_date(text)
    if birth is None:
        return False
    day, month, year = birth
    return (year, month, day) < POPULATION_LAW_START


_SURGERY = re.compile(r'sinh mổ|mổ đẻ|đẻ mổ|phẫu thuật|\bmổ\b|dưới 32 tuần', re.I)
_NORMAL = re.compile(r'sinh thường|đẻ thường', re.I)
POPULATION_LAW = 'Luật Dân số số 113/2025/QH15'


# "vợ tôi sinh đôi thì được nghỉ thai sản mấy tháng": nghỉ tính bằng tháng là của người mẹ, dù người hỏi là chồng.
_WIFE_LEAVE = re.compile(r'vợ\b[^.?!;]{0,40}\bnghỉ\s+(?:thai sản\s+|sinh\s+|đẻ\s+)?(?:được\s+)?(?:mấy|bao nhiêu)\s+tháng', re.I)
_WIFE_UNINSURED = re.compile(r'vợ\b[^.?!;]{0,40}\b(?:không|chưa)\s+(?:đi làm|đóng|tham gia|có bảo hiểm)|vợ\b[^.?!;]{0,20}\bnội trợ', re.I)


def _wife_asks_months(text: str) -> bool:
    return bool(_WIFE_LEAVE.search(text) and not re.search(r'\b(?:chồng|tôi|em|anh)\s+(?:thì\s+)?được nghỉ', text, re.I))


_WIFE = re.compile(r'\bvợ\b(?:(?: của)? (?:tôi|em|mình|anh|tui)\b)?', re.I)
_WIFE_WORKS = re.compile(r'^(?=.*\bvợ\b).*\b(?:lương|đóng|bình quân)\b', re.I | re.S)
_HIMSELF = re.compile(r'\b(?:tôi|em|mình|anh|tui|chồng|bố|cha|nam)\b', re.I)


def about_the_wife(text: str) -> str:
    """"vợ tôi sinh đôi, lương 9 triệu thì được bao nhiêu tiền" là tiền của vợ: gọi là lao động nữ để tính phần của mẹ (23/12 M04)."""
    if (_WIFE_WORKS.search(text) and re.search(r'\b(?:sinh|đẻ|thai)\b', text, re.I) and re.search(r'bao nhiêu tiền|bao nhiêu$|tiền', text, re.I)
            and not _WIFE_UNINSURED.search(text) and not _HIMSELF.search(_WIFE.sub(' ', text))):
        return _WIFE.sub('lao động nữ', text)
    return text


_HER_PAY = re.compile(r'(?:cô ấy|bà xã|(?:người )?vợ(?: (?:tôi|em|mình|anh|tui))?)\s+(?:thì\s+)?(?:có\s+)?(?:(?:tiền|mức|bình quân)\s+)*lương[^.?!;]*', re.I)
_HIS_LEAVE = re.compile(r'\b(?:tôi|em|mình|anh|tui|chồng|bố|cha)\s+(?:thì\s+)?(?:được\s+)?(?:nghỉ|hưởng)', re.I)
_HER_BIRTH = re.compile(r'\b(?:sinh|đẻ)\b(?:(?!\bthì\b)[^,.?!;])*', re.I)


def split_couple(text: str) -> tuple[str, str | None]:
    """(phần hỏi cho chồng, phần hỏi cho vợ) khi một câu hỏi ngày nghỉ của chồng và tiền của vợ (Z05 23/12: lương vợ tính ra tiền chồng)."""
    pay, birth = _HER_PAY.search(text), _HER_BIRTH.search(text)
    if not (pay and birth and birth.start() < pay.start() and re.search(r'tiền|bao nhiêu(?!\s*(?:ngày|tháng))', pay[0], re.I)):
        return text, None
    his = re.sub(r'[\s,]*(?:\b(?:và|còn)\b)?\s*$', '', text[:pay.start()]) + text[pay.end():]
    if not _HIS_LEAVE.search(his):
        return text, None
    return his, f'lao động nữ {birth[0].strip()}, {re.sub(r"^(?:cô ấy|bà xã|(?:người )?vợ(?: (?:tôi|em|mình|anh|tui))?)", "", pay[0], flags=re.I).strip()}'


# "tôi nghỉ việc từ cuối năm 2025, vợ sinh tháng 10 năm 2026" (TH18 23/12): đã nghỉ việc thì không còn đang đóng.
_FATHER_LEFT = re.compile(r'\b(?:tôi|em|mình|chồng)\b(?:\s+(?:đã|vừa|mới|tôi|em|thì))*\s+(?:nghỉ việc|thôi việc|nghỉ làm|thất nghiệp)', re.I)
_LEFT_WHEN = re.compile(r'(?:nghỉ việc|thôi việc|nghỉ làm)[^.?!]{0,12}?(?:(cuối|đầu|giữa)|tháng (\d{1,2}))\s*(?:năm|/)\s*(20\d\d)', re.I)
_BORN_WHEN = re.compile(r'\b(?:sinh|đẻ)\b[^.?!]{0,25}?tháng (\d{1,2})\s*(?:năm|/)\s*(20\d\d)', re.I)


def _father_left_fact(text: str) -> str:
    left, born = _LEFT_WHEN.search(text), _BORN_WHEN.search(text)
    short = ''
    if left and born:
        month = {'đầu': 1, 'giữa': 6, 'cuối': 12}[left[1].lower()] if left[1] else int(left[2])
        gap = int(born[2]) * 12 + int(born[1]) - int(left[3]) * 12 - month
        if gap > 6:
            short = f'Nghỉ việc trước khi vợ sinh khoảng {gap} tháng thì không đủ 6 tháng đóng này, nên người chồng cũng chưa được trợ cấp một lần. '
    return (f'Theo khoản 2 Điều 53 {LAW}, ngày nghỉ khi vợ sinh con chỉ dành cho lao động nam đang đóng bảo hiểm xã hội bắt buộc. '
            'Theo khoản 1 Điều 58 Luật này, vợ không đủ điều kiện thì người chồng được trợ cấp một lần. '
            'Điều kiện là đã đóng từ đủ 06 tháng trong 12 tháng trước khi vợ sinh. '
            'Như vậy, đã nghỉ việc thì người chồng không được nghỉ hưởng chế độ khi vợ sinh. '
            f'Trợ cấp một lần {vnd(2 * REFERENCE_LEVEL)} chỉ có khi đóng đủ 6 tháng trong 12 tháng trước khi vợ sinh. {short}'
            'Vợ có đóng bảo hiểm xã hội thì vợ hưởng theo phần của vợ.')


_GRANT_ASK = re.compile(r'\b(?:sinh|đẻ)\b[^.?!]*(?:nhận|được|trợ cấp)[^.?!]*\b(?:một|1) lần\b[^.?!]*bao nhiêu|trợ cấp (?:một|1) lần khi sinh', re.I)


def birth_grant_fact(text: str) -> str | None:
    """Trợ cấp một lần khi sinh con: 02 lần mức tham chiếu mỗi con (Điều 58; CB07 23/12: Gemini không ra số tiền)."""
    if not _GRANT_ASK.search(text) or _HUSBAND.search(text) or _VOLUNTARY.search(text) or salary_vnd(text) or re.search(r'rút|lương hưu|tuất', text, re.I):
        return None
    children = _children(text)
    many = f' Sinh {children} con thì được {vnd(2 * _reference(text) * children)}.' if children > 1 else ''
    return (f'Theo khoản 4 Điều 58 {LAW}, trợ cấp một lần khi sinh con bằng 02 lần mức tham chiếu cho mỗi con. '
            'Theo khoản 2 Điều 50 Luật này, người mẹ cần đóng bắt buộc từ đủ 06 tháng trong 12 tháng trước khi sinh. '
            f'Như vậy, trợ cấp một lần khi sinh con là {vnd(2 * _reference(text))} cho mỗi con.{many} '
            'Ngoài khoản này còn có tiền thai sản của những tháng nghỉ sinh.')


def father_leave_fact(text: str) -> str | None:
    """Chồng nghỉ khi vợ sinh (khoản 2, 3 Điều 53, điểm c sửa bởi Luật Dân số) và trợ cấp một lần (Điều 58)."""
    text = _OWN_BIRTH.sub(' ', text)
    if not _HUSBAND.search(text) or _LOSS.search(text) or _VOLUNTARY.search(text) or _wife_asks_months(text):
        return None
    if _FATHER_LEFT.search(text) and re.search(r'chế độ|được (?:những )?gì|được (?:nghỉ|nhận|hưởng)|không', text, re.I):
        return _father_left_fact(text)
    if _TWINS.search(text):
        children = next((n for word, n in _MORE_THAN_TWO.items() if word in text.lower()), 2)
        work_days = (14 if _SURGERY.search(text) else 10) + 3 * (children - 2)
        days = f'{work_days} ngày làm việc'
        kind = {2: 'sinh đôi', 3: 'sinh ba', 4: 'sinh tư'}[children] + (' phải phẫu thuật' if _SURGERY.search(text) else '')
        leave = f'người chồng được nghỉ {days} vì vợ {kind}'
        if children > 2:
            leave += (f'. Cách tính là {work_days - 3 * (children - 2)} ngày cho hai con đầu, cộng 03 ngày cho mỗi con từ con '
                      'thứ ba')
    elif _SECOND_CHILD.search(text) and not _born_before_population_law(text):
        work_days = 10
        leave = 'người chồng được nghỉ 10 ngày làm việc vì vợ sinh con thứ hai. Quy định áp dụng từ ngày 01/7/2026'
    elif _SURGERY.search(text):
        work_days = 7
        leave = 'người chồng được nghỉ 07 ngày làm việc vì vợ sinh con phải phẫu thuật'
    elif _premature(text):
        work_days = 7
        leave = 'người chồng được nghỉ 07 ngày làm việc vì vợ sinh con dưới 32 tuần tuổi'
    elif _NORMAL.search(text):
        work_days = 5
        leave = 'người chồng được nghỉ 05 ngày làm việc vì vợ sinh thường'
    else:
        work_days = None
        # Tầng C NT008: thiếu sinh đôi mổ và sinh ba thì Gemini tóm thành "5 đến 14 ngày" (sai với sinh ba).
        leave = ('người chồng được nghỉ 05 ngày làm việc nếu vợ sinh thường. '
                 'Nếu vợ sinh mổ hoặc sinh con dưới 32 tuần tuổi thì được nghỉ 07 ngày làm việc. '
                 'Nếu vợ sinh đôi hoặc sinh con thứ hai thì được nghỉ 10 ngày làm việc. '
                 'Nếu vợ sinh đôi phải phẫu thuật thì được nghỉ 14 ngày làm việc. '
                 'Sinh ba trở lên thì thêm 03 ngày làm việc cho mỗi con từ con thứ ba')
        if _born_before_population_law(text):
            leave = leave.replace('sinh đôi hoặc sinh con thứ hai', 'sinh đôi')
    rule = f'Theo khoản 2 Điều 53 {LAW}, lao động nam đang đóng bảo hiểm xã hội bắt buộc được nghỉ khi vợ sinh con. '
    if (work_days is None or _SECOND_CHILD.search(text)) and not _born_before_population_law(text):
        rule += (f'Điểm c được sửa đổi bởi khoản 2 Điều 29 {POPULATION_LAW}. Quy định có hiệu lực từ ngày 01/7/2026. ')
    rule += f'Khi đó, {leave}.'
    if _LEAVE_START_ASK.search(text):
        rule += (' Theo khoản 3 Điều 53 Luật Bảo hiểm xã hội này, ngày bắt đầu nghỉ phải trong 60 ngày kể từ ngày vợ sinh con. Nghỉ nhiều lần '
                 'thì lần cuối cùng cũng phải bắt đầu trong 60 ngày đó.')
        leave += '. Ngày bắt đầu nghỉ phải trong 60 ngày kể từ ngày vợ sinh'
    uninsured = bool(_WIFE_UNINSURED.search(text) and (_MONEY.search(text) or re.search(r'được (?:những )?gì|chế độ', text, re.I)))
    once_asked = uninsured or _ONCE_ASK.search(text)
    if once_asked:
        rule += (' Theo khoản 1 và khoản 4 Điều 58 Luật Bảo hiểm xã hội này, trợ cấp một lần khi sinh con bằng 02 lần mức tham chiếu cho mỗi con. '
                 'Người vợ nhận nếu đủ điều kiện hưởng thai sản. '
                 'Nếu vợ không đủ điều kiện, người chồng nhận khi đã đóng bảo hiểm xã hội bắt buộc từ đủ 06 tháng trong 12 tháng trước khi sinh.')
    if _FILING_ASK.search(text):
        rule += f' {_FILING}'
    if _HOLIDAY.search(text):
        # GQ062 (moi7): Gemini đọc khoản 9 Điều 53 thành "5 ngày của chồng tính cả ngày Tết".
        rule += (' Theo khoản 9 Điều 53 Luật Bảo hiểm xã hội này, thời gian nghỉ tại các khoản 1, 4, 5, 6 và 7 Điều 53 tính cả ngày lễ, tết và nghỉ hằng tuần. '
                 'Thời gian nghỉ của lao động nam tại khoản 2 không thuộc các khoản này.')
        leave += ('. Thời gian nghỉ này tính bằng ngày làm việc nên không tính ngày nghỉ lễ, tết, ngày nghỉ hằng tuần')
    if _SECOND_CHILD.search(text) and _born_before_population_law(text):
        # C15 M6-07a: M8 bỏ câu này nên Gemini theo đoạn Luật Dân số trong ngữ cảnh (10 ngày) thay vì 5 ngày.
        leave += f'. Vợ sinh con thứ hai trước ngày 01/7/2026 nên chưa áp dụng mức 10 ngày làm việc của {POPULATION_LAW}'
    pay_rule = pay = amount = ''
    if _MONEY.search(text):
        pay_rule = (' Theo khoản 1 và khoản 2 Điều 59 Luật Bảo hiểm xã hội này, trợ cấp thai sản một tháng bằng 100% mức bình quân tiền lương làm căn cứ đóng. '
                    'Bình quân tính theo 06 tháng đóng bảo hiểm xã hội bắt buộc gần nhất trước khi nghỉ. '
                    'Với lao động nam nghỉ khi vợ sinh con, trợ cấp một ngày bằng trợ cấp một tháng chia cho 24 ngày.')
        pay = ('. Mỗi ngày nghỉ được trợ cấp bằng 100% bình quân lương đóng bảo hiểm xã hội 06 tháng gần nhất chia cho 24 ngày')
        salary = salary_vnd(text)
        if salary and work_days:
            # Câu mốc M04: lương 8 triệu, vợ sinh mổ → 8.000.000 / 24 × 7 = 2.333.333 đồng.
            # C6-C8 (29/11): số tiền đứng sau phép tính trong câu dài thì Gemini bỏ; nêu số tiền trước.
            amount = (f' Cụ thể, người chồng nhận khoảng {vnd(salary / 24 * work_days)} cho {work_days} ngày nghỉ. '
                      f'Cách tính là bình quân tiền lương đóng 06 tháng gần nhất {vnd(salary)} chia 24 ngày rồi nhân {work_days} ngày.')
    total = vnd(2 * _reference(text) * _children(text))
    once = (f'. Trợ cấp một lần là 02 lần mức tham chiếu cho mỗi con, tổng là {total}, do vợ nhận nếu vợ đủ điều kiện'
            if once_asked else '')
    if uninsured:
        return (f'Theo khoản 1 và khoản 4 Điều 58 {LAW}, vợ sinh con mà không đủ điều kiện hưởng thì người chồng được trợ cấp một lần. '
                f'Mức này bằng 02 lần mức tham chiếu cho mỗi con. Như vậy, vợ không đóng bảo hiểm xã hội thì người chồng nhận trợ cấp một lần {total}. '
                f'Điều kiện là người chồng đã đóng bắt buộc từ đủ 06 tháng trong 12 tháng trước khi vợ sinh. '
                'Ngoài ra, theo khoản 2 Điều 53 Luật này, người chồng còn được nghỉ từ 05 ngày làm việc có hưởng trợ cấp.')
    return f'{rule}{pay_rule} Như vậy, {leave}{pay}{once}.{amount}'


_FILING = ('Theo khoản 1 Điều 62 Luật Bảo hiểm xã hội này, người lao động nộp hồ sơ hưởng chế độ thai sản cho người sử dụng lao động. '
           'Hạn nộp chậm nhất là 45 ngày kể từ ngày hết thời gian nghỉ việc hưởng chế độ thai sản.')
_FILING_ASK = re.compile(r'hồ sơ|thủ tục|\bnộp\b|giấy tờ', re.I)
_LEAVE_START_ASK = re.compile(r'nghỉ\s+(?:(?:việc|thai sản|chăm vợ)\s+)?(?:khi nào|lúc nào|trong (?:thời hạn|bao lâu))|'
                              r'(?:khi nào|lúc nào|thời hạn|trong bao lâu)(?:\s+\w+){0,5}\s+nghỉ', re.I)
_BHYT_CARD = re.compile(r'bhyt|bảo hiểm y tế|\bthẻ\b', re.I)
_ONCE_ASK = re.compile(r'trợ cấp\s+(?:một|1)\s+lần|tiền sinh con|tổng (?:cộng |số )?tiền|'
                       r'(?:tổng cộng|tất cả)[^.?!,;]{0,25}(?:tiền|khoản|trợ cấp)|'
                       r'những khoản|được nhận những gì', re.I)
_PRENATAL_ASK = re.compile(r'nghỉ[^.?!,;]{0,30}trước (?:khi )?(?:sinh|đẻ)', re.I)
_MOTHER_LEAVE = re.compile(r'nghỉ (?:thai sản|sinh|đẻ)|sinh (?:một |1 |hai |2 )?con|sinh (?:đôi|ba|tư)|thai sản|đi đẻ', re.I)
# M03 (29/11): "chị đóng bhxh 3 năm, lương đóng 9 triệu" kể hoàn cảnh, không hỏi chuyện đóng; chỉ bỏ qua câu hỏi
# "nghỉ thai sản có phải đóng bhxh không".
_PAY_ASK = re.compile(r'(?:có|phải|vẫn|còn)\s+(?:phải\s+)?đóng|đóng[^.?!,]{0,30}\b(?:không|ko|k)\b', re.I)
_MALE_ASKER = re.compile(r'\b(?:cho nam|lao động nam|người chồng|chồng|bố|cha)\b', re.I)
_HOW_LONG = re.compile(r'mấy tháng|bao nhiêu tháng|bao lâu|được nghỉ (?:bao|mấy)', re.I)


# "tiền thai sản được bao nhiêu": cả tiền nghỉ lẫn trợ cấp một lần, trừ khi hỏi riêng mỗi tháng.
_BIRTH_MONEY = re.compile(r'^(?!.*(?:mỗi|một|hằng|hàng) tháng).*(?:tiền thai sản[^.?!;]{0,20}bao nhiêu|bao nhiêu tiền thai sản)', re.I | re.S)


# "sinh con, lương 9 triệu, được bao nhiêu tiền cả đợt" (t1 T04).
_BIRTH_PAYS = re.compile(r'^(?!.*(?:(?:mỗi|một|hằng|hàng) tháng|tiền nghỉ|dưỡng sức)).*(?:sinh (?:một |1 )?con|sinh đôi|sinh ba|nghỉ sinh|\bđẻ\b).*(?:được|nhận|hưởng) bao nhiêu tiền', re.I | re.S)


_HUSBAND_UNINSURED = re.compile(r'(?:chồng|bố (?:cháu|bé))\b[^,.?!;]{0,20}\b(?:không|chưa)\b[^,.?!;]{0,20}(?:đóng|tham gia|có)[^,.?!;]{0,25}(?:bảo hiểm|bhxh)[^,.?!;]{0,15}[,.]?', re.I)
_ALTOGETHER = re.compile(r'(?:tổng cộng|tất cả|cả thảy)(?![^.?!;]{0,25}\b(?:ngày|tháng))', re.I)


def _asks_total(text: str) -> bool:
    """Hỏi tổng tiền khi sinh và đã nêu lương: tính được cả tiền nghỉ lẫn trợ cấp một lần."""
    paid = paid_months(text)
    if _BIRTH_PAYS.search(text) and salary_vnd(text) and (paid is None or paid >= 6):
        return True
    return bool(salary_vnd(text) and (_BIRTH_MONEY.search(text)
                or re.search(r'(?:tất cả|tổng cộng|tổng)[^.?!;]{0,20}(?:bao nhiêu|tiền)', text, re.I)))


def mother_leave_fact(text: str) -> str | None:
    """Lao động nữ sinh con nghỉ 06 tháng, con thứ hai 07 tháng (Điều 139 BLLĐ sửa bởi Luật Dân số, Điều 53)."""
    # Chồng không đóng bảo hiểm không làm đổi phần của mẹ (R02 23/12).
    text = _HUSBAND_UNINSURED.sub(' ', text)
    if (not (_MOTHER_LEAVE.search(text) and (_HOW_LONG.search(text) or _asks_total(text)))
            or (_HUSBAND.search(text) and not _wife_asks_months(text)) or _LOSS.search(text)
            or _VOLUNTARY.search(text) or _PAY_ASK.search(text) or _MALE_ASKER.search(text)):
        return None
    children = _children(text)
    second = bool(_SECOND_CHILD.search(text))
    second_after = second and not _born_before_population_law(text)
    prenatal = bool(_PRENATAL_ASK.search(text))
    rule = (f'Theo khoản 1 Điều 53 {LAW}, thời gian nghỉ thai sản khi sinh con thực hiện theo khoản 1 Điều 139 Bộ luật Lao động. ')
    if second_after:
        rule += (f'Theo khoản 1 Điều 29 {POPULATION_LAW}, sinh con thứ hai thì được nghỉ 07 tháng. '
                 'Quy định sửa khoản 1 Điều 139 Bộ luật này, có hiệu lực từ ngày 01/7/2026.')
    else:
        rule += 'Lao động nữ được nghỉ thai sản trước và sau khi sinh con 06 tháng.'
    if children > 1:
        rule += ' Sinh đôi trở lên thì tính từ con thứ hai, mỗi con người mẹ được nghỉ thêm 01 tháng.'
    if prenatal:
        rule += ' Thời gian nghỉ trước khi sinh không quá 02 tháng.'
    if _FILING_ASK.search(text):
        rule += f' {_FILING}'
    before = '. Nghỉ trước khi sinh không quá 02 tháng' if prenatal else ''
    if children > 1:
        months = (7 if _SECOND_CHILD.search(text) and not _born_before_population_law(text) else 6) + children - 1
        kind = {2: 'sinh đôi', 3: 'sinh ba', 4: 'sinh tư'}[children]
        extra = 'con thứ hai' if children == 2 else 'mỗi con từ con thứ hai'
        return (f'{rule} Như vậy, lao động nữ {kind} được nghỉ thai sản {months} tháng, gồm {months - children + 1:02d} tháng và thêm 01 tháng cho '
                f'{extra}{before}.' + _mother_amount(text, months, children))
    if _SECOND_CHILD.search(text) and _born_before_population_law(text):
        return (f'{rule} Như vậy, sinh con thứ hai trước ngày 01/7/2026 thì được nghỉ '
                f'thai sản 06 tháng{before}.'
                + _mother_amount(text, 6))
    if _SECOND_CHILD.search(text):
        return (f'{rule} Như vậy, lao động nữ sinh con thứ hai từ ngày 01/7/2026 được nghỉ thai sản 07 tháng{before}.'
                + _mother_amount(text, 7))
    return f'{rule} Như vậy, lao động nữ sinh con được nghỉ thai sản 06 tháng{before}.' + _mother_amount(text, 6)


def _mother_amount(text: str, months: int, children: int = 1) -> str:
    """Câu mốc M03: lương 9 triệu, con đầu → 6 × 9.000.000 = 54.000.000 + 2 × 2.530.000 = 59.060.000 đồng."""
    salary = salary_vnd(text)
    # Câu hỏi tiền sinh con nói chung giữ tổng tiền; hỏi riêng tiền mỗi tháng không kéo theo trợ cấp một lần.
    once_asked = _ONCE_ASK.search(text) or _BIRTH_MONEY.search(text) or _ALTOGETHER.search(text) or (
        re.search(r'(?:được|nhận|hưởng) bao nhiêu tiền', text, re.I)
        and not re.search(r'mỗi tháng|một tháng|hằng tháng|hàng tháng|tiền nghỉ', text, re.I))
    reference = _reference(text)
    once = 2 * reference * children
    if salary is None:
        return (f' Theo khoản 4 Điều 58 Luật Bảo hiểm xã hội này, trợ cấp một lần bằng 02 lần mức tham chiếu cho mỗi con. '
                f'Cụ thể, trợ cấp một lần{f" cho {children} con" if children > 1 else ""} là {vnd(once)}, '
                f'với mức tham chiếu {vnd(reference)}.' if once_asked else '')
    since = 'trước ngày 01/7/2026' if reference == OLD_REFERENCE_LEVEL else 'từ ngày 01/7/2026'
    each = f' cho {children} con' if children > 1 else ''
    once_rule = (f' Theo khoản 4 Điều 58 Luật Bảo hiểm xã hội này, trợ cấp một lần bằng 02 lần mức tham chiếu cho mỗi con. '
                 f'Mức tham chiếu bằng lương cơ sở {vnd(reference)} {since}.' if once_asked else '')
    once_amount = (f' Trợ cấp một lần{each} là {vnd(once)}. Tổng cộng là {vnd(months * salary + once)}'
                   if once_asked else '')
    return (' Theo khoản 2 Điều 50 Luật Bảo hiểm xã hội này, phải đóng bảo hiểm xã hội bắt buộc từ đủ 06 tháng trong 12 tháng liền kề trước khi sinh con. '
            'Theo khoản 1 Điều 59 Luật Bảo hiểm xã hội này, trợ cấp thai sản một tháng bằng 100% mức bình quân tiền lương làm căn cứ đóng. '
            f'Bình quân tính theo 06 tháng gần nhất trước khi nghỉ.{once_rule} '
            f'Cụ thể, nếu đủ điều kiện và bình quân tiền lương đóng 06 tháng gần nhất là {vnd(salary)}, '
            f'thì {months} tháng nghỉ được {vnd(months * salary)}.{once_amount}' + ('.' if once_asked else '') + _condition_note(text))


_ADOPT = re.compile(r'(?:nhận|xin)\s+(?:nuôi\s+)?(?:một\s+|1\s+)?(?:con nuôi|bé|cháu|em bé|trẻ)|nhận nuôi', re.I)
_CHILD_MONTHS = re.compile(r'(?<!\d)(\d{1,2})\s*tháng(?:\s*tuổi)?', re.I)
_ADOPT_ASK = re.compile(r'nghỉ|thai sản|chế độ|trợ cấp|bao nhiêu|được gì', re.I)


def adoption_fact(text: str) -> str | None:
    """Nhận nuôi con nuôi dưới 06 tháng tuổi: nghỉ tới khi con đủ 06 tháng tuổi (Điều 56, 58, 59)."""
    if not (_ADOPT.search(text) and _ADOPT_ASK.search(text)) or re.search(r'tuất|mai táng|y tế|bhyt|\bốm\b|tự nguyện|mang thai hộ', text, re.I):
        return None
    rule = (f'Theo khoản 1 Điều 56 {LAW}, nhận nuôi con nuôi dưới 06 tháng tuổi thì được nghỉ hưởng thai sản từ ngày giao nhận đến khi con đủ 06 tháng tuổi. '
            'Cả cha và mẹ cùng đủ điều kiện thì chỉ một người được nghỉ. '
            'Theo khoản 2 Điều 50 Luật này, phải đóng bảo hiểm xã hội bắt buộc từ đủ 06 tháng trong 12 tháng liền kề trước khi nhận con.')
    ages = {int(age) for age in _CHILD_MONTHS.findall(re.sub(r'(?:đóng[^,.?!]{0,30}?|dưới\s+|chưa\s+(?:đủ\s+|đến\s+|tới\s+|được\s+)?)\d+\s*tháng', ' ', text, flags=re.I))}
    years = re.search(r'(?<!\d)(\d{1,2})\s*(?:năm\s+)?tuổi', text)
    if years or (len(ages) == 1 and min(ages) >= 6):
        return f'{rule} Như vậy, con nuôi đã đủ 06 tháng tuổi thì không được nghỉ thai sản và không có trợ cấp một lần theo Điều 58.'
    once = 2 * REFERENCE_LEVEL
    lump = (f' Theo khoản 3 và khoản 4 Điều 58 Luật này, còn có trợ cấp một lần bằng 02 lần mức tham chiếu cho mỗi con. '
            f'Cụ thể, trợ cấp một lần là {vnd(once)}.')
    if len(ages) != 1:
        return f'{rule} Như vậy, người nhận con nuôi được nghỉ đến khi con đủ 06 tháng tuổi.{lump}'
    months, salary = 6 - ages.pop(), salary_vnd(text)
    said = f'{rule} Như vậy, người nhận con nuôi được nghỉ thai sản khoảng {months} tháng, đến khi con đủ 06 tháng tuổi.'
    if salary:
        said += (' Theo khoản 1 Điều 59 Luật này, mỗi tháng nghỉ hưởng 100% bình quân tiền lương đóng 06 tháng gần nhất. '
                 f'Cụ thể, bình quân {vnd(salary)} thì {months} tháng nghỉ được {vnd(months * salary)}.')
    return said + lump


def _condition_note(text: str) -> str:
    """Tầng C MOC03: Gemini lấy tổng số năm đã đóng làm điều kiện; điều kiện là 06 tháng trong 12 tháng trước sinh."""
    paid = paid_months(text)
    if paid is None or paid < 6:
        return ''
    return (f' Tổng thời gian đã đóng là {paid // 12} năm' + (f' {paid % 12} tháng' if paid % 12 else '') + '. '
            'Tổng thời gian này không phải điều kiện hưởng. '
            'Nếu vẫn đang đóng liên tục đến khi sinh thì đã có đủ 06 tháng trong 12 tháng trước khi sinh. '
            'Nếu đã nghỉ đóng thì cần đếm số tháng đóng trong 12 tháng đó.')


_WEEKS = re.compile(r'(?:tuần\s+(?:thứ\s+)?(\d{1,2}))|(?:(\d{1,2})\s*tuần)', re.I)
_FETUS_MONTHS = re.compile(r'(?:thai|bầu|chửa)[^.?!;\d]{0,15}([1-9])\s*tháng', re.I)
_UNDER = re.compile(r'(?:dưới|gần|chưa (?:đủ|đến|tới|được))\s*$', re.I)
_LOSS_DAYS = ((5, '10 ngày', 'dưới 05 tuần tuổi'), (13, '20 ngày', 'từ đủ 05 tuần đến dưới 13 tuần tuổi'),
              (22, '40 ngày', 'từ đủ 13 tuần đến dưới 22 tuần tuổi'))


def _loss_pay(text: str, most: int) -> str:
    """Tiền nghỉ sảy thai: một ngày bằng mức tháng chia 30 (khoản 3 Điều 59), không chia 24 như nghỉ khám thai (v1 V07)."""
    salary, off = salary_vnd(text), re.search(r'\bnghỉ\s+(?:\S+\s+){0,3}?(\d{1,2})\s*ngày', text, re.I)
    if salary is None:
        return ''
    days = min(int(off[1]), most) if off else most
    return (f' Theo khoản 1 và khoản 3 Điều 59 Luật này, trợ cấp mỗi ngày bằng mức bình quân tiền lương đóng 06 tháng gần nhất chia cho 30 ngày. '
            f'Với bình quân {vnd(salary)}, nghỉ sảy thai {"" if off else "đủ "}{days} ngày được {vnd(salary / 30 * days)}.')


def miscarriage_fact(text: str) -> str | None:
    """Sảy thai, phá thai, thai chết lưu: 10/20/40/50 ngày; từ đủ 22 tuần và đủ điều kiện thì như sinh con (Điều 52)."""
    if not _LOSS.search(text) or _RECOVERY.search(text):
        return None
    rule = (f'Theo khoản 2 Điều 52 {LAW}, một số trường hợp mất thai từ đủ 22 tuần tuổi trở lên được hưởng thai sản như sinh con. '
            'Điều kiện là thuộc khoản 2, khoản 3 hoặc khoản 5 Điều 50. '
            'Áp dụng khi lao động nữ bị sảy thai, phá thai, thai chết trong tử cung, thai chết khi chuyển dạ. '
            'Khi đó, lao động nữ và người chồng được nghỉ hưởng chế độ thai sản như trường hợp lao động nữ sinh con. '
            'Theo khoản 1 Điều 52 Luật này, các trường hợp còn lại được nghỉ theo chỉ định của cơ sở khám bệnh, chữa bệnh, trong mức tối đa. '
            'Thai dưới 05 tuần tuổi được tối đa 10 ngày. Từ đủ 05 tuần đến dưới 13 tuần tuổi được tối đa 20 ngày. '
            'Từ đủ 13 tuần đến dưới 22 tuần tuổi được tối đa 40 ngày. Từ đủ 22 tuần tuổi trở lên được tối đa 50 ngày. '
            'Theo khoản 3 Điều 52 Luật này, thời gian này tính cả ngày nghỉ lễ, tết, nghỉ hằng tuần.')
    found = _WEEKS.search(text)
    by_month = None if found else _FETUS_MONTHS.search(text)
    if by_month and int(by_month[1]) >= 6:
        # Từ 6 tháng là khoảng 26 tuần, chắc chắn trên 22 tuần; 5 tháng nằm ngay ranh giới nên không tự đổi (R05 23/12).
        return (f'{rule} Như vậy, thai {by_month[1]} tháng đã quá 22 tuần tuổi, nên đóng đủ 06 tháng bảo hiểm trong 12 tháng trước đó thì được nghỉ 06 tháng và nhận tiền như sinh con. '
                'Chưa đóng đủ 06 tháng thì được nghỉ tối đa 50 ngày, vẫn có trợ cấp thai sản cho những ngày nghỉ.')
    if not found:
        return (f'{rule} Như vậy, số ngày nghỉ tùy tuổi thai. Thai từ đủ 22 tuần tuổi trở lên và đủ điều kiện hưởng thai '
                'sản thì được hưởng như trường hợp lao động nữ sinh con.')
    weeks = int(found.group(1) or found.group(2))
    # "dưới 5 tuần" thuộc mức của tuần liền trước, không phải mức từ đủ 5 tuần.
    under = 'dưới ' if _UNDER.search(text[:found.start()]) else ''
    if weeks - bool(under) >= 22:
        return (f'{rule} Như vậy, thai {weeks} tuần đã từ đủ 22 tuần tuổi trở lên. Nếu đủ điều kiện hưởng thai sản thì '
                'lao động nữ và người chồng được hưởng như trường hợp lao động nữ sinh con. Không chỉ nghỉ theo số ngày '
                'của khoản 1 Điều 52.')
    days, band = next((days, band) for limit, days, band in _LOSS_DAYS if weeks - bool(under) < limit)
    return f'{rule} Như vậy, thai {under}{weeks} tuần thuộc mức {band} nên được nghỉ tối đa {days}.' + _loss_pay(text, int(days.split()[0]))


_QUIT = re.compile(r'nghỉ (?:hẳn|việc|làm)|thôi việc|chấm dứt hợp đồng|nghỉ cty|nghỉ công ty|xin nghỉ', re.I)
_BEFORE_BIRTH = re.compile(r'trước (?:khi )?sinh|trước khi đẻ|sắp sinh|đang mang thai|đang có bầu|đang bầu|có bầu', re.I)
_ON_JOBLESS = re.compile(r'(?:hưởng|nhận|lĩnh|lãnh)\s+(?:trợ cấp\s+|tiền\s+)?thất nghiệp', re.I)
_MATERNITY = re.compile(r'thai sản|trợ cấp sinh|tiền sinh', re.I)


_BACK_EARLY = re.compile(r'đi làm (?:lại )?(?:sớm|trước)|(?:trở lại|quay lại|đi) làm (?:việc )?(?:lại|sớm|trước)', re.I)
_RESTED = re.compile(r'(?:sinh|đẻ|nghỉ)(?: con| xong| thai sản)*(?: được| mới| đã)* (\d{1,2}) tháng', re.I)


def early_return_fact(text: str) -> str | None:
    """Đi làm trước khi hết thời gian nghỉ thai sản (khoản 4 Điều 139 Bộ luật Lao động, Y14 23/12)."""
    if not (_BACK_EARLY.search(text) and _BIRTH.search(text)):
        return None
    rule = ('Theo khoản 4 Điều 139 Bộ luật Lao động số 45/2019/QH14, lao động nữ được đi làm sớm khi đã nghỉ ít nhất 04 tháng. '
            'Phải báo trước, được công ty đồng ý và có xác nhận của cơ sở khám chữa bệnh là không hại cho sức khỏe.')
    both = 'người mẹ vừa có tiền lương vừa vẫn hưởng trợ cấp thai sản đến hết thời gian nghỉ'
    rested = _RESTED.search(text)
    if not rested:
        return f'{rule} Như vậy, nghỉ đủ 04 tháng rồi đi làm sớm thì {both}.'
    if int(rested[1]) < 4:
        return f'{rule} Như vậy, mới nghỉ {int(rested[1])} tháng thì chưa được đi làm sớm. Từ đủ 04 tháng trở đi, {both}.'
    return f'{rule} Như vậy, sinh được {int(rested[1])} tháng thì được đi làm sớm. Khi đó {both}.'


_VISITS = re.compile(r'khám thai', re.I)
_TIMES = re.compile(r'(\d{1,2})\s*lần', re.I)
_DAYS_EACH = re.compile(r'(?:mỗi|một|1) lần[^.?!;\d]{0,15}?\b(\d|một|hai|nửa)\s*(?:ngày|buổi)', re.I)


def antenatal_visit_fact(text: str) -> str | None:
    """Khám thai: tối đa 05 lần, mỗi lần 02 ngày, một ngày bằng lương bình quân chia 24 (Điều 51, khoản 2 Điều 59; Q09 23/12)."""
    if not _VISITS.search(text) or _BHYT_CARD.search(text) or not re.search(r'nghỉ|lương|tiền|mấy lần|bao nhiêu', text, re.I) or _LOSS.search(text):
        return None
    times, each = _TIMES.search(text), _DAYS_EACH.search(text)
    salary = salary_vnd(text)
    rule = (f'Theo khoản 1 Điều 51 {LAW}, lao động nữ mang thai được nghỉ khám thai tối đa 05 lần, mỗi lần không quá 02 ngày làm việc. '
            'Theo khoản 2 Điều 59 Luật này, trợ cấp một ngày bằng mức bình quân tiền lương đóng 06 tháng gần nhất chia cho 24 ngày. ')
    if salary is None:
        return f'{rule}Như vậy, được nghỉ khám thai tối đa 05 lần, mỗi lần tối đa 02 ngày, và bảo hiểm xã hội trả tiền những ngày đó.'
    daily = salary / 24
    if not (times and each) or each[1] == 'nửa':
        return (f'{rule}Như vậy, bình quân lương đóng {vnd(salary)} thì mỗi ngày nghỉ khám thai được {vnd(daily)}. Nghỉ đủ 05 lần, mỗi lần 02 ngày thì được {vnd(daily * 10)}.')
    count = min(int(times[1]), 5)
    days = min({'một': 1, 'hai': 2}.get(each[1].lower(), 0) or int(each[1]), 2)
    return (f'{rule}Như vậy, bình quân lương đóng {vnd(salary)} thì mỗi ngày nghỉ khám thai được {vnd(daily)}. '
            f'Nghỉ {count * days} ngày cho {count} lần khám được {vnd(daily * count * days)}.')


_SICK_NEWBORN = re.compile(r'\b(?:con|bé|cháu)\b[^.?!]{0,40}(?:nằm viện|bị bệnh|lồng kính|nằm lồng|yếu)', re.I)
_JUST_BORN = re.compile(r'sinh ra|mới sinh|vừa sinh|sinh non|sơ sinh|sau sinh|đẻ ra', re.I)


def sick_newborn_fact(text: str) -> str | None:
    """Con mới sinh nằm viện: luật không kéo dài 06 tháng của mẹ; hết thai sản có chế độ con ốm (Q14 23/12)."""
    if not (_SICK_NEWBORN.search(text) and _JUST_BORN.search(text) and re.search(r'nghỉ', text, re.I)) or re.search(r'chồng|vợ|\bmất\b|chết', text, re.I):
        return None
    return (f'Theo khoản 1 Điều 139 Bộ luật Lao động số 45/2019/QH14, lao động nữ được nghỉ thai sản 06 tháng. Luật không cộng thêm thời gian vì con nằm viện. '
            f'Theo khoản 1 Điều 44 {LAW}, con dưới 03 tuổi bị ốm thì cha hoặc mẹ được nghỉ chăm con tối đa 20 ngày làm việc một năm. '
            'Theo khoản 3 Điều 139 Bộ luật Lao động, hết thai sản có thể xin nghỉ thêm không hưởng lương nếu công ty đồng ý. '
            'Như vậy, thời gian nghỉ thai sản vẫn là 06 tháng, không dài thêm vì con nằm viện. '
            'Hết thai sản mà con còn ốm thì được nghỉ chăm con tối đa 20 ngày làm việc một năm, có trợ cấp ốm đau. '
            'Cần nghỉ lâu hơn thì thỏa thuận với công ty nghỉ không lương.')


def quit_before_birth_fact(text: str) -> str | None:
    """Nghỉ việc trước khi sinh mà đủ 06 tháng đóng trong 12 tháng vẫn được hưởng thai sản (khoản 4 Điều 50)."""
    on_benefit = _ON_JOBLESS.search(text) and re.search(r'bầu|thai|\bsinh\b|đẻ', _MATERNITY.sub(' ', text), re.I)
    if not ((on_benefit or _QUIT.search(text) and _BEFORE_BIRTH.search(text)) and _MATERNITY.search(text)) or _VOLUNTARY.search(text):
        return None
    return (f'Theo khoản 4 Điều 50 {LAW}, người đủ điều kiện vẫn hưởng thai sản dù nghỉ việc trước sinh. '
            'Điều kiện này tại khoản 2, khoản 3 hoặc khoản 5 Điều 50. '
            'Người chấm dứt hợp đồng lao động hoặc thôi việc trước khi sinh vẫn hưởng chế độ thai sản theo Điều 53. '
            'Họ còn hưởng trợ cấp một lần khi sinh con theo Điều 58. '
            'Thời gian hưởng chế độ thai sản không được tính là thời gian đóng bảo hiểm xã hội. '
            'Theo khoản 2 Điều 50 Luật này, điều kiện chung là đóng bảo hiểm xã hội bắt buộc từ đủ 06 tháng trong 12 tháng liền kề trước sinh. '
            'Như vậy, đã đóng đủ 06 tháng trong 12 tháng trước khi sinh thì dù nghỉ việc trước khi sinh vẫn được hưởng chế độ thai sản khi sinh con. '
            'Theo khoản 2 Điều 62 Luật này, trường hợp này người lao động tự nộp hồ sơ cho cơ quan bảo hiểm xã hội.')


# GQ022, GQ043, T019 (moi7): câu hỏi điều kiện 06 tháng không có dữ kiện; tìm luật lúc lấy được khoản 2 Điều 50,
# lúc chỉ ra khoản 3 (dưỡng thai) hoặc khoản 5 (vô sinh) và Gemini trả lời "tài liệu chưa có quy định".
# "đã đủ điều kiện hưởng thai sản, ... trợ cấp bao nhiêu" là kể hoàn cảnh rồi hỏi tiền (tầng A19, khung thai_tien_thang).
_SHORT_PAID = re.compile(r'đóng[^.?!;]{0,30}?\b([1-5]|một|hai|ba|bốn|năm) tháng', re.I)
_PAID_WORDS = {'một': 1, 'hai': 2, 'ba': 3, 'bốn': 4, 'năm': 5}
_ANY_WAY = re.compile(r'có cách|được (?:hưởng |nhận )?bao nhiêu|cách nào|làm (?:sao|thế nào)|thiếu|có được|được gì|được không|thì sao', re.I)


def short_of_six_months_fact(text: str) -> str | None:
    """Mới đóng dưới 06 tháng thì sinh: chưa đủ, nhưng còn bốn điểm phải soát (R06 23/12)."""
    paid = _SHORT_PAID.search(text)
    if not (paid and _BIRTH.search(text) and _ANY_WAY.search(text)) or _VOLUNTARY.search(text) or _LOSS.search(text) or _ADOPT.search(text):
        return None
    if _HUSBAND.search(text) or _MONTH_OF_TEXT.search(text) or _INFERTILITY.search(text) or re.search(r'thất nghiệp|lương hưu|dưỡng thai', text, re.I):
        return None
    months = int(paid[1]) if paid[1].isdigit() else _PAID_WORDS[paid[1].lower()]
    birth_month = ('Theo điểm b khoản 2 Điều 8 Thông tư số 12/2025/TT-BNV, sinh từ ngày 15 trở đi mà tháng đó có đóng thì tính cả tháng sinh. '
                   if months == 5 else '')
    way = 'nếu sinh từ ngày 15 trở đi và tháng sinh vẫn đóng thì đủ 06 tháng. Ngoài ra, ' if months == 5 else ''
    return (f'Theo khoản 2 Điều 50 {LAW}, phải đóng bảo hiểm xã hội bắt buộc từ đủ 06 tháng trong 12 tháng liền kề trước khi sinh con. {birth_month}'
            'Theo khoản 1 Điều 58 Luật này, mẹ không đủ điều kiện mà chồng đủ thì chồng được trợ cấp một lần. '
            f'Như vậy, đóng {months} tháng là chưa đủ điều kiện hưởng thai sản, không đóng bù được cho tháng trước đó. '
            f'Nhưng {way}chồng đã đóng đủ 06 tháng trong 12 tháng trước đó thì chồng nhận trợ cấp một lần {vnd(2 * _reference(text))}.')


_ELIGIBILITY_ASK = re.compile(r'(?:đóng|đủ)[^.?;]{0,40}?(?:mấy|bao nhiêu) tháng|'
                              r'đủ điều kiện[^.?]{0,25}thai sản[^.?]{0,20}\b(?:không|chưa)\b|'
                              r'điều kiện (?:để |được )?(?:hưởng )?(?:chế độ )?thai sản[^.?]{0,20}'
                              r'(?:\bgì\b|thế nào|ra sao|như nào|\?)|'
                              r'có được (?:hưởng )?(?:chế độ )?thai sản', re.I)
_BIRTH = re.compile(r'sinh|thai sản|đẻ', re.I)
_NO_MONTH = re.compile(r'không đóng tháng nào|chưa đóng tháng nào|không đóng (?:bảo hiểm xã hội|bảo hiểm)?\s*(?:tháng nào|gì)',
                       re.I)
_INFERTILITY = re.compile(r'điều trị vô sinh', re.I)
_PAID_IN_24 = re.compile(r'(\d{1,2})\s*tháng\s+(?:trở lên\s+)?trong\s+(?:thời gian\s+)?24\s*tháng\s+'
                         r'(?:liền kề\s+)?trước\s+(?:khi\s+)?sinh', re.I)


_MONTH_OF = r'(?:tháng\s*(\d{1,2})\s*(?:/|năm\s+)\s*(20\d{2})|\d{1,2}/(\d{1,2})/(20\d{2})|(?<![\d/])(\d{1,2})/(20\d{2}))'
_MONTH_OF_TEXT = re.compile(_MONTH_OF, re.I)
_PAID_FROM = re.compile(r'(?:đóng|tham gia|đi làm)[^.?!;]{0,30}?\btừ\s+(?:ngày\s+\d{1,2}\s+)?' + _MONTH_OF, re.I)
_BORN_IN = re.compile(r'\b(?:sinh|đẻ)\b[^.?!;,]{0,25}?' + _MONTH_OF, re.I)


def _months_since(text: str) -> int | None:
    """Số tháng đóng từ tháng bắt đầu đến trước tháng sinh, khi câu nêu cả hai mốc."""
    start, born = _PAID_FROM.search(text), _BORN_IN.search(text)
    if not (start and born) or re.search(r'nghỉ đóng|ngừng|gián đoạn|(?:đến|tới)\s+(?:hết\s+)?tháng', text, re.I):
        return None
    (month, year), (birth, birth_year) = ([int(v) for v in m.groups() if v] for m in (start, born))
    months = (birth_year - year) * 12 + birth - month
    return months if months >= 0 else None


def maternity_eligibility_fact(text: str) -> str | None:
    """Điều kiện thời gian đóng để hưởng thai sản khi sinh con (khoản 2, 3, 5 Điều 50)."""
    if not (_BIRTH.search(text) and _ELIGIBILITY_ASK.search(text)):
        return None
    treatment = _INFERTILITY.search(text)
    infertility = bool(treatment and not re.search(r'\b(?:không|chưa)\b[^,;.!?]{0,25}$', text[:treatment.start()], re.I))
    # Nghỉ việc để điều trị không có nghĩa đã chấm dứt hợp đồng trước sinh.
    quit_text = re.sub(r'nghỉ việc\s+để\s+điều trị vô sinh', '', text, flags=re.I) if infertility else text
    if _HUSBAND.search(text) or _LOSS.search(text) or _VOLUNTARY.search(text) or _QUIT.search(quit_text):
        return None
    if salary_vnd(text) or re.search(r'tiền|trợ cấp|mức hưởng|được bao nhiêu|nghỉ (?:bao lâu|mấy tháng)|'
                                     r'\d{1,3}(?:[.,]\d{3})+\s*(?:đồng|đ)\b|\d+\s*triệu', text, re.I):
        return None
    rule = (f'Theo khoản 2 Điều 50 {LAW}, lao động nữ sinh con phải đóng bảo hiểm xã hội bắt buộc đủ thời gian quy định. '
            'Thời gian chung là từ đủ 06 tháng trở lên trong thời gian 12 tháng liền kề trước khi sinh con. '
            'Theo khoản 3 Điều 50 Luật này, có điều kiện riêng khi phải nghỉ dưỡng thai theo chỉ định của người hành nghề khám bệnh, chữa bệnh. '
            'Lao động nữ phải đã đóng bảo hiểm xã hội bắt buộc từ đủ 12 tháng trở lên. '
            'Khi đó chỉ cần đóng từ đủ 03 tháng trở lên trong 12 tháng liền kề trước khi sinh con. '
            'Theo khoản 5 Điều 50 Luật này, có điều kiện riêng cho trường hợp phải nghỉ việc để điều trị vô sinh. '
            'Thời gian đóng cần từ đủ 06 tháng trở lên trong 24 tháng liền kề trước khi sinh con.')
    if infertility:
        paid = _PAID_IN_24.search(text)
        if paid:
            months = int(paid.group(1))
            enough = 'đủ điều kiện' if months >= 6 else 'chưa đủ điều kiện'
            return (f'{rule} Như vậy, đã đóng bắt buộc {months} tháng trong 24 tháng trước sinh thì {enough} '
                    'về thời gian đóng theo khoản 5 Điều 50. '
                    'Trường hợp phải nghỉ để điều trị vô sinh không bắt buộc đóng 06 tháng trong 12 tháng cuối.')
        return (f'{rule} Như vậy, trường hợp phải nghỉ để điều trị vô sinh áp dụng khoản 5 Điều 50. '
                'Cần xác định đã đóng bắt buộc đủ 06 tháng trong 24 tháng liền kề trước sinh hay chưa.')
    if _NO_MONTH.search(text):
        return (f'{rule} Như vậy, 12 tháng liền kề trước khi sinh không đóng tháng nào thì chưa đủ điều kiện hưởng chế '
                'độ thai sản khi sinh con. Điều kiện tại khoản 2 và khoản 3 Điều 50 chưa đạt, dù trước đó đã đóng nhiều năm.')
    since = _months_since(text)
    if since is not None and (since >= 6 or since < 5):
        # Ngày sinh trước hay sau ngày 15 quyết định có tính tháng sinh không, nên đúng 5 tháng thì chưa kết luận.
        return (f'{rule} Như vậy, đóng liên tục từ đó thì đến khi sinh có khoảng {min(since, 12)} tháng trong 12 tháng liền kề, '
                + ('nên đủ điều kiện hưởng thai sản.' if since >= 6 else 'chưa đủ 06 tháng nên chưa đủ điều kiện hưởng thai sản.'))
    return (f'{rule} Như vậy, sinh con thông thường cần đóng bảo hiểm xã hội bắt buộc từ đủ 06 tháng trong 12 tháng liền kề trước khi sinh con. '
            'Đây là điều kiện thời gian đóng để được hưởng chế độ thai sản.')


# C18 M6-04a: "điều trị vô sinh có được hưởng không"; Gemini đọc khoản 5 Điều 50 thành "được hưởng thai sản khi điều
# trị vô sinh". Luật 41/2024 chỉ nhắc vô sinh ở khoản 5 Điều 50 (điều kiện đóng khi sinh con) và giấy tờ hồ sơ.
# Bỏ dấu thì "vợ sinh" cũng thành "vo sinh": câu không dấu chỉ nhận khi đứng sau "điều trị/chữa/bị".
_INFERTILITY_ACCENTED = re.compile(r'\bvô sinh\b', re.I)
_INFERTILITY_PLAIN = re.compile(r'\b(?:dieu tri|chua|bi) vo sinh\b')
# Câu đã nói chuyện sinh con, khai sinh hay hồ sơ thì để dữ kiện điều kiện thai sản, hồ sơ trả lời.
_INFERTILITY_BIRTH = re.compile(r'\bsinh con\b|\b(?:truoc|khi|sau) (?:khi )?(?:sinh|dieu tri)\b|\bde\b|khai sinh|'
                                r'ho so|giay to|chung minh')


def infertility_fact(text: str) -> str | None:
    """Nghỉ điều trị vô sinh: không có thai sản cho thời gian điều trị; khi sinh con chỉ cần 06 tháng trong 24 tháng."""
    plain = _plain(text)
    if not (_INFERTILITY_ACCENTED.search(text) or _INFERTILITY_PLAIN.search(plain)):
        return None
    if _INFERTILITY_BIRTH.search(re.sub(r'\bvo sinh\b', ' ', plain)):
        return None
    return (f'Theo khoản 5 Điều 50 {LAW}, lao động nữ phải nghỉ việc để điều trị vô sinh thì khi sinh con được hưởng '
            'chế độ thai sản nếu đã đóng bảo hiểm xã hội bắt buộc từ đủ 06 tháng trở lên trong 24 tháng liền kề trước khi sinh con. '
            'Luật này không có chế độ thai sản cho chính thời gian nghỉ điều trị vô sinh. '
            'Luật này cũng không nêu riêng chế độ khác cho thời gian điều trị vô sinh; trường hợp cụ thể hỏi cơ quan bảo hiểm '
            'xã hội nơi cư trú hoặc tổng đài 1900 9068. '
            'Như vậy, thời gian điều trị vô sinh chưa được hưởng chế độ thai sản. '
            'Khi sinh con sau thời gian điều trị, chỉ cần đã đóng đủ 06 tháng trong 24 tháng trước khi sinh là được hưởng thai sản.')
