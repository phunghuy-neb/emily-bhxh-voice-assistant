"""Nhớ những gì đã khai trong cả cuộc trò chuyện, riêng cho từng người (tôi, vợ, bố, mẹ...).

Đo 23/12: hỏi bố rồi hỏi mẹ thì số năm của mẹ bị ghép vào câu của bố; câu thứ năm quên người hỏi là nam, đóng 18 năm;
Emily hỏi "đóng bao nhiêu tháng" mà "30 tháng" không được hiểu là câu trả lời. Gemini vẫn viết lại câu để tìm luật, còn
người nào, con số nào thì lấy từ lời đã nói.
"""
import re

from money import salary_mentions
from paid_time import paid_durations
from spoken_quantities import normalize

_SELF = 'tôi'
_OWNED = r'(?:\s+(?:của\s+)?(?:tôi|em|mình|tui|tớ|cháu|con)\b(?!\s+(?:trai|gái)))'
# (tên gọi, giới tính, mẫu nhận); người dễ nhầm với lời xưng hô thì phải có "tôi", "trai", "gái" đi kèm.
_KIN = (
    ('vợ', 'nữ', r'(?<!hai )(?<!có )\bvợ\b(?!\s+chồng)' + _OWNED + '?'),
    ('chồng', 'nam', r'(?<!vợ )\bchồng\b' + _OWNED + '?'),
    ('bố', 'nam', r'\b(?:bố|cha|ba)\b(?!\s+(?:mẹ|má))' + _OWNED),
    ('bố', 'nam', r'\bbố\b(?!\s+(?:mẹ|má))'),
    ('mẹ', 'nữ', r'(?<!cha )(?<!bố )\b(?:mẹ|má)\b' + _OWNED + '?'),
    ('ông', 'nam', r'\bông\b(?:\s+(?:nội|ngoại))' + _OWNED + '?|' + r'\bông' + _OWNED),
    ('bà', 'nữ', r'\bbà\b(?:\s+(?:nội|ngoại))' + _OWNED + '?|' + r'\bbà' + _OWNED),
    ('anh trai', 'nam', r'\banh\s+trai' + _OWNED + r'?|\banh' + _OWNED),
    ('chị gái', 'nữ', r'\bchị\s+(?:gái|dâu)' + _OWNED + r'?|\bchị' + _OWNED),
    ('em trai', 'nam', r'\bem\s+(?:trai|rể)' + _OWNED + '?'),
    ('em gái', 'nữ', r'\bem\s+(?:gái|dâu)' + _OWNED + '?'),
    ('chú', 'nam', r'\bchú' + _OWNED), ('cậu', 'nam', r'\bcậu' + _OWNED),
    ('cô', 'nữ', r'\bcô' + _OWNED), ('dì', 'nữ', r'\bdì' + _OWNED),
)
_KIN = tuple((name, sex, re.compile(pattern, re.I)) for name, sex, pattern in _KIN)
_SEX = {name: sex for name, sex, _ in _KIN}
_PRONOUN = (('nữ', re.compile(r'\b(?:cô|chị|bà) (?:ấy|ý|đó)\b|\b(?:bả|cổ|chỉ) (?=\d|lương|đóng)', re.I)),
            ('nam', re.compile(r'\b(?:anh|ông) (?:ấy|ý|đó)\b|\bổng\b', re.I)))
_I = re.compile(r'\b(?:tôi|em|mình|tui|tớ)\b(?!\s+(?:trai|gái|rể|dâu|bé))', re.I)

_SUPPOSED = re.compile(r'\b(?:nếu|giả sử|giả dụ|lỡ|nhỡ|ví dụ|chỉ)\b|\bđóng (?:thêm|tiếp|bù)\b|\b(?:năm|tháng) nữa\b', re.I)
_AGE = re.compile(r'(?<![\d.,])(\d{2}) tuổi(?: \d{1,2} tháng)?')
_BORN = re.compile(r'\bsinh (?:(?:ngày \d{1,2}[/ ])?(?:tháng )?\d{1,2}(?:/| năm )|năm |ngày \d{1,2}/\d{1,2}/)?(?:19[3-9]\d|20[01]\d)\b')
_SAID_SEX = re.compile(r'(?<!việt )(?<!miền )\b(nam|nữ)\b(?! hay)(?<!hay nam)(?<!hay nữ)')
_HARD_JOB = re.compile(r'(?:làm )?(?:nghề |công việc )?(?:đặc biệt )?nặng nhọc(?:,? độc hại)?(?:,? nguy hiểm)?|(?:làm )?(?:trong )?hầm lò')
_BIRTH = re.compile(r'\bsinh (?:đôi|ba|tư)(?: phải mổ| mổ)?|\bsinh (?:mổ|thường|non)|\bsinh (?:một|1) (?:con|bé|cháu)|\bsinh con(?: thứ (?:nhất|hai|ba|\d))?|\bđẻ (?:mổ|thường|con)|\bsảy thai|\bsẩy thai')
_ILLNESS = re.compile(r'\b(?:bị |mắc )?(?:bệnh (?:cần chữa trị )?dài ngày|ung thư)(?:[^,.?!]*?hết (?:\d{1,2} ngày|(?:thời )?hạn)[^,.?!]*?(?:điều trị)?(?= thì|[,.?!]|$))?')
_LOSS = re.compile(r'(?:bị )?(?:suy giảm|mất sức|mất|giám định|thương tật)[^.?!,\d]{0,30}\d{1,3} ?(?:%|phần trăm)', re.I)
_LEFT_JOB = re.compile(r'\bbị (?:sa thải|đuổi việc|buộc thôi việc)|\btự ý (?:nghỉ|bỏ) việc|\bnghỉ việc')
_SCHEME = re.compile(r'thất nghiệp|bhtn|tự nguyện', re.I)

_TOPICS = (
    ('bhyt', re.compile(r'y tế|hộ gia đình|\bbhyt\b|\bkhám\b|\bviện\b|cấp cứu', re.I), ()),
    ('tuat', re.compile(r'\btuất\b|mai táng|qua đời|\bchết\b', re.I), ('tuoi', 'sinh', 'dong', 'luong')),
    ('mot_lan', re.compile(r'\brút\b|(?:nhận|lãnh|hưởng|bảo hiểm|bhxh)[^.?!]{0,20} (?:một|1) lần', re.I), ('dong', 'luong')),
    ('that_nghiep', re.compile(r'thất nghiệp|\bbhtn\b|sa thải|đuổi việc', re.I), ('viec', 'dong', 'luong')),
    ('tai_nan', re.compile(r'tai nạn (?:lao động|(?:khi|lúc|trong khi) (?:đang )?làm)|bệnh nghề nghiệp', re.I), ('suy', 'dong', 'luong')),
    # "Không có lương hưu, có được trợ cấp hưu trí xã hội không" là hỏi trợ cấp hưu trí xã hội (H011, 23/12).
    ('xa_hoi', re.compile(r'hưu trí xã hội|trợ cấp xã hội|(?:không|chưa)(?: hề| có| được| hưởng| nhận)* lương hưu[^.?!]*(?:trợ cấp|hỗ trợ|được gì|khoản (?:gì|nào))', re.I), ('tuoi', 'sinh')),
    ('huu', re.compile(r'lương hưu|(?:nghỉ|về|tuổi) hưu|hưu trí|đủ tuổi|nghỉ sớm', re.I), ('gioi', 'tuoi', 'sinh', 'nghe', 'dong', 'luong')),
    ('thai_san', re.compile(r'thai|\bđẻ\b|\bsinh (?!năm|tháng|ngày|\d)', re.I), ('de', 'dong', 'luong')),
    ('om', re.compile(r'\bốm\b|\bbệnh\b|ung thư|dưỡng sức', re.I), ('benh', 'dong', 'luong')),
)
_ORDER = ('gioi', 'tuoi', 'sinh', 'viec', 'de', 'benh', 'suy', 'nghe', 'dong', 'luong')
_ASKS = re.compile(r'\b(?:bao nhiêu|bao lâu|bao giờ|khi nào|mấy|thế nào|ra sao|làm sao|không|chưa|gì|đâu|nào)\b', re.I)
_ASKS_BACK = re.compile(r'\bthì (?:sao|thế nào|như thế nào)\s*(?:ạ|nhỉ|vậy|hả)?\s*[?.]?\s*$', re.I)
_ASKS_DOCUMENT = re.compile(r'(?:luật|thông tư|nghị định|điều|khoản|văn bản|quyết định)\s*(?:số\s*)?(?:mấy|nào|gì|bao nhiêu)|số hiệu|căn cứ (?:vào )?đâu', re.I)
# Hỏi quy định chung, giấy tờ, hay người lao động nói chung: số liệu riêng của người hỏi không liên quan.
_GENERAL = re.compile(r'\bngười (?:lao động|ta|nào|khác|đóng|tham gia|hưởng|dân|nghỉ)\b|\b(?:mọi|những|các) người\b|\blao động (?:nam|nữ)\b|'
                      r'\b(?:hồ sơ|thủ tục|giấy tờ|điều kiện|quy định|nộp ở đâu|chế độ (?:nào|gì)|những chế độ|cách tính|công thức)\b', re.I)
_ASKS_RESULT = re.compile(r'\b(?:bao nhiêu|bao lâu|bao giờ|khi nào|mấy)\b|\b(?:được|đủ|bị|có)\b.*\b(?:không|chưa)\b', re.I)


# Trỏ về lời đáp trước, không phải về người: để phần hiểu ba lượt gần nhất lo.
_POINTS_BACK = re.compile(r'\b(?:khoản|mức|số|tiền|chế độ|trường hợp|quy định|cái|điều) (?:tiền )?(?:này|đó|ấy|trên|vừa nêu)\b', re.I)
# "có mất khoản này không" ngay sau chuyện trợ cấp thất nghiệp: chính là khoản trợ cấp đó, nên vẫn dùng được số tháng đã khai.
_THIS_ALLOWANCE = re.compile(r'\b(?:khoản|chế độ|tiền) (?:tiền |trợ cấp )?(?:này|đó|ấy)\b', re.I)
_NEXT_PERSON = re.compile(r'^\s*(?:còn|thế|vậy|dạ|à)\b|\bthì (?:sao|thế nào)\b', re.I)
_TOPIC_NAME = {'tuat': 'chế độ tử tuất', 'mot_lan': 'bảo hiểm xã hội một lần', 'that_nghiep': 'trợ cấp thất nghiệp',
               'huu': 'lương hưu', 'tai_nan': 'trợ cấp tai nạn lao động', 'xa_hoi': 'trợ cấp hưu trí xã hội', 'thai_san': 'chế độ thai sản', 'om': 'chế độ ốm đau'}
# Chỉ thêm mức lương là đang hỏi tiền, dù câu trước hỏi chuyện khác.
_MONEY_FRAME = {'huu': 'lương hưu được bao nhiêu tiền', 'that_nghiep': 'trợ cấp thất nghiệp mỗi tháng được bao nhiêu tiền',
                'mot_lan': 'bảo hiểm xã hội một lần được bao nhiêu tiền', 'thai_san': 'tiền thai sản được bao nhiêu tiền'}


def _mentions(text, last):
    """[(vị trí, tên người)] theo thứ tự trong câu; ``last`` là người thân vừa nhắc của từng giới."""
    found, taken = [], []
    for name, sex, pattern in _KIN:
        for match in pattern.finditer(text):
            if not any(start < match.end() and match.start() < end for start, end in taken):
                taken.append(match.span())
                found.append((match.start(), name))
    for sex, pattern in _PRONOUN:
        for match in pattern.finditer(text):
            if last.get(sex):
                taken.append(match.span())
                found.append((match.start(), last[sex]))
    for match in _I.finditer(text):
        if not any(start <= match.start() < end for start, end in taken):
            found.append((match.start(), _SELF))
    return sorted(found)


def _facts_in(text):
    """[(vị trí, loại, chữ, loại bảo hiểm)] của các số liệu và hoàn cảnh nêu trong câu đã chuẩn hóa."""
    found = []
    for kind, pattern in (('tuoi', _AGE), ('sinh', _BORN), ('nghe', _HARD_JOB), ('de', _BIRTH), ('benh', _ILLNESS), ('suy', _LOSS), ('viec', _LEFT_JOB)):
        found += [(match.start(), match.end(), kind, match[0].strip(), '') for match in pattern.finditer(text)]
    found += [(match.start(), match.end(), 'gioi', match[1], '') for match in _SAID_SEX.finditer(text)]
    for item in dict.fromkeys(paid_durations(text)):
        start = max(text.rfind('đóng', 0, item.start), text.rfind('tham gia', 0, item.start))
        lead = text[start:item.start] if start >= 0 and item.start - start < 60 else ''
        scheme = _SCHEME.search(lead) or re.match(r'\s+(?:bảo hiểm\s+)?(thất nghiệp|bhtn|tự nguyện)\b', text[item.end:], re.I)
        found.append((start if lead else item.start, item.end, 'dong', text[item.start:item.end], scheme[scheme.lastindex or 0] if scheme else ''))
    for amount in dict.fromkeys(salary_mentions(text)):
        words = list(re.finditer(r'(?:mức )?lương|bình quân|căn cứ đóng|mức đóng', text[:amount.start]))
        start = words[-1].start() if words else amount.start
        if words and words[-1][0] == 'bình quân' and len(words) > 1 and text[words[-2].end():start].strip() == '':
            start = words[-2].start()
        found.append((start, amount.end, 'luong', text[start:amount.end], ''))
    return sorted(found)


_BARE = re.compile(r'(?:dạ|vâng|à|ừ|khoảng|tầm|được|là|thì|tôi|em|mình|\s)*(\d+(?:[.,]\d+)* (?:triệu|nghìn|ngàn|đồng)(?: \d+)?|\d+(?:,\d+)? (?:năm|tháng)(?: (?:rưỡi|\d{1,2} tháng))?)(?:\s+(?:ạ|thôi|rồi|đồng|nhé|em))*')


def _spell_bare(text):
    """"10 triệu" nói trống là mức lương, "30 tháng" nói trống là thời gian đóng."""
    bare = _BARE.fullmatch(text.strip(' .?!'))
    if not bare:
        return text
    return ('đóng ' if re.search(r'năm|tháng', bare[1]) else 'lương ') + bare[1]


def _topic(text):
    return next(((name, needs) for name, pattern, needs in _TOPICS if pattern.search(text)), None)


_RELATIVE = re.compile(r'\b(?:vợ|chồng|bố|ba(?= (?:tôi|em|mình))|cha|mẹ|má|(?<!sinh )con|anh trai|chị gái|em trai|em gái)\b', re.I)


def _own_ask(text):
    """Câu tự nêu điều muốn hỏi, không chỉ "thì sao"."""
    return bool(_ASKS.search(_ASKS_BACK.sub('', text)))


_BOTH = re.compile(r'\b(?:cả )?hai (?:người|ông bà|cụ|vợ chồng|bố mẹ|cha mẹ)\b|\bcả hai\b|\b(?:mỗi|từng) người\b|\bbố mẹ (?:tôi|em|mình)\b', re.I)


class _Told:
    """Đọc lần lượt mọi lời nói trong cuộc."""
    def __init__(self, utterances):
        self.known, self.last, self.asked, self.pair = {}, {}, [], []
        self.frame, self.frame_person, self.topic = None, _SELF, None
        for utterance in utterances:
            self.hear(_spell_bare(normalize(utterance)))

    def about(self, text):
        """Người được hỏi trong câu: người đứng gần chữ hỏi nhất về phía trước; không nêu ai thì [] ."""
        mentions = _mentions(text, self.last)
        if not mentions:
            return []
        ask = _ASKS.search(text)
        before = [name for at, name in mentions if not ask or at < ask.start()]
        return [before[-1] if before else mentions[-1][1]]

    def hear(self, text):
        mentions = _mentions(text, self.last)
        for _, name in mentions:
            self.known.setdefault(name, {})
            if name in _SEX:
                self.known[name].setdefault('gioi', _SEX[name])
                self.last[_SEX[name]] = name
        if any(name in ('vợ', 'chồng') for _, name in mentions):
            spouse = next(name for _, name in mentions if name in ('vợ', 'chồng'))
            self.known.setdefault(_SELF, {}).setdefault('gioi', 'nam' if spouse == 'vợ' else 'nữ')
        named = self.about(text)
        current = (named or self.pair or self.asked or [_SELF])[0]
        topic = _topic(text)
        if not _SUPPOSED.search(text):
            for start, _, kind, words, scheme in _facts_in(text):
                owner = next((name for at, name in reversed(mentions) if at <= start), None) or current
                if kind == 'gioi' and owner in _SEX:
                    continue
                person = self.known.setdefault(owner, {})
                person[kind] = words
                if kind == 'dong':
                    unemployed = (topic or self.topic or ('',))[0] == 'that_nghiep'
                    person['loai'] = scheme or ('thất nghiệp' if unemployed else '')
                if kind in ('tuoi', 'sinh'):
                    person.pop('sinh' if kind == 'tuoi' else 'tuoi', None)
        if _ASKS_DOCUMENT.search(text):
            return
        same = not topic or not self.topic or topic[0] == self.topic[0]
        both = list(dict.fromkeys(name for _, name in mentions if name in _SEX))
        if len(both) == 2 and _BOTH.search(text):
            # "Bố tôi 62 tuổi ..., mẹ tôi 58 tuổi ..., hai người có lương hưu chưa": hỏi cả hai ngay trong một câu (demo 23/12).
            self.pair, self.asked = both, both[:1]
        elif named:
            swapped = self.asked and named != self.asked[:1] and same and (not _own_ask(text) or re.match(r'\s*(?:còn|thế|vậy)\b', text))
            self.pair = [*named, self.asked[0]] if swapped else []
            self.asked = named
        if not topic and not self.topic and re.search(r'phần trăm|%', text):
            # "nữ đóng 25 năm được bao nhiêu phần trăm" nói trống là hỏi tỷ lệ lương hưu.
            topic = next((name, needs) for name, _, needs in _TOPICS if name == 'huu')
        self.topic = topic or self.topic
        if _own_ask(text):
            self.frame, self.frame_person = text, (named or self.asked or [_SELF])[0]


def said_in_full(turns):
    """Lời nói của từng lượt; câu trả lời cụt ("30 tháng") được viết đủ theo điều Emily vừa hỏi."""
    said, before = [], ''
    for utterance, answer in turns:
        said.append(reply_statement(utterance, before) or utterance)
        before = answer
    return said


def people(utterances):
    """{"bố": {"gioi": "nam", "tuoi": "61 tuổi", "dong": "19 năm", ...}, ...}"""
    return _Told(utterances).known


def _call(name):
    return _SELF if name == _SELF else f'{name} tôi'


def _describe(name, facts, needs):
    words = []
    for kind in _ORDER:
        if kind not in needs or not facts.get(kind):
            continue
        value = facts[kind]
        words.append({'gioi': f'là {value}', 'dong': f"đóng {'bảo hiểm ' + facts['loai'] + ' ' if facts.get('loai') else ''}{value}".replace('bảo hiểm bhtn', 'bhtn')}.get(kind, value))
    return f"{_call(name)} {', '.join(words)}" if words else ''


def _asked_of(name, told, stated=()):
    """Câu hỏi gần nhất, đổi sang hỏi về ``name`` và bỏ số liệu của người cũ."""
    text = told.frame
    for start, end, kind, _, _ in reversed(_facts_in(text)):
        if kind in stated or kind in ('tuoi', 'sinh', 'dong', 'luong', 'gioi', 'nghe') or (kind != 'viec' and name != told.frame_person):
            text = text[:start] + ' ' + text[end:]
    for _, pattern in _PRONOUN:
        text = pattern.sub(' ', text)
    text = re.sub(r'\blà(?=\s*(?:,|thì\b|$))', ' ', text)
    if name != told.frame_person:
        for kin, _, pattern in _KIN:
            if kin == told.frame_person:
                text = pattern.sub(_call(name), text)
        if told.frame_person == _SELF:
            text = _I.sub(_call(name), text)
    text = re.sub(r'\s*,(?:\s*,)+', ',', re.sub(r'\s+', ' ', text))
    text = re.sub(r'^[\s,]*(?:(?:thì|mà|là|và)\s+)*', '', re.sub(r'\s+,', ',', text))
    text = re.sub(r',\s*thì\b', ' thì', text)
    text = re.sub(rf'^((?:\w+ )?tôi)\s*,?\s+(?:thì|,)\s*', r'\1 ', text)
    return text if _call(name) in text else f'{_call(name)} {text}'


_LONGER = re.compile(r'(?:nếu )?(?:tôi |em |mình )?(?:mà )?đóng thêm (\d{1,2}) (năm|tháng)(?: nữa)?(?: thì)?', re.I)
_LENGTH = re.compile(r'(?:(\d+) năm)?\s*(?:(\d+) tháng)?')
_FILLER = re.compile(r'\b(?:quay lại|chuyện|của|cái|còn|thế|vậy|thì|sao|thế nào|như|nếu|giả sử|chỉ|mà|là|được|cũng|đã|có|lại|với|và|dạ|à|ạ|nhỉ|hả|bây giờ|giờ|nhưng|đang|khi|mới|trong|cho|tổng|cộng)\b', re.I)


def _with_longer_time(text, known):
    """"nếu đóng thêm 5 năm" khi đã khai 25 năm: hỏi về người đóng 30 năm."""
    more, paid = _LONGER.search(text), _LENGTH.fullmatch(known.get('dong', '').strip())
    if not more or not paid or not any(paid.groups()):
        return text, known
    months = int(paid[1] or 0) * 12 + int(paid[2] or 0) + int(more[1]) * (12 if more[2] == 'năm' else 1)
    longer = f'{months} tháng' if not paid[1] and more[2] == 'tháng' else ' '.join(
        part for part in (f'{months // 12} năm' if months >= 12 else '', f'{months % 12} tháng' if months % 12 else '') if part)
    text = re.sub(r'\s+', ' ', text[:more.start()] + ' ' + text[more.end():]).strip(' ,')
    return text, dict(known, dong=longer)


def _own_situation(text):
    """Câu "... thì sao" tự nêu một tình huống ngoài số liệu và người ("kiếm được việc mới sau 2 tháng thì sao")."""
    for start, end, *_ in reversed(_facts_in(text)):
        text = text[:start] + ' ' + text[end:]
    for _, _, pattern in _KIN:
        text = pattern.sub(' ', text)
    for pattern in (*(pattern for _, pattern in _PRONOUN), _I, _FILLER, re.compile(r'\bđóng\b|\blương\b|\btuổi\b|\bnam\b|\bnữ\b')):
        text = pattern.sub(' ', text)
    return len(re.findall(r'\w+', text)) >= 2


def _full(question, name, told):
    """Câu hỏi đủ nghĩa về đúng một người, bằng lời đã nói; None nếu không cần thêm gì."""
    known = dict(told.known.get(name, {}))
    asked = _spell_bare(normalize(question))
    text, known = _with_longer_time(asked, known)
    longer = text != asked
    if told.topic and told.topic[0] == 'that_nghiep' and re.search(r'\b(?:mất|được|bị|còn|có)\b.*\bkhông\b', text, re.I):
        text, this = _THIS_ALLOWANCE.subn('trợ cấp thất nghiệp', text)
        if this and not re.search(r'bao nhiêu|mấy', text):
            known.pop('luong', None)  # hỏi còn được hay mất, không hỏi số tiền
    stated = {kind for _, _, kind, _, _ in _facts_in(text)}
    named, own_ask, said_sex = bool(told.about(text)), _own_ask(text), _SAID_SEX.search(text)
    if _GENERAL.search(text) or _POINTS_BACK.search(text) or (not named and said_sex and said_sex[1] != known.get('gioi', said_sex[1])):
        return None
    if not (stated or longer or _ASKS_RESULT.search(text) if own_ask else stated or longer or (named and _NEXT_PERSON.search(text))):
        return None
    topic = _topic(text)
    inherited = not topic
    topic = topic or told.topic
    if not topic or not topic[1]:
        return None
    if (topic[0] == 'that_nghiep') != bool(re.search('thất nghiệp|bhtn', known.get('loai', ''))):
        # 25 năm đóng bảo hiểm xã hội không phải số tháng đóng bảo hiểm thất nghiệp, và ngược lại.
        known.pop('dong', None)
    own_ask = own_ask or _own_situation(text)
    same_age = {'tuoi', 'sinh'} if stated & {'tuoi', 'sinh'} else set()
    lead = _describe(name, known, [kind for kind in topic[1] if kind not in stated | same_age])
    if topic[0] == 'thai_san' and name in (_SELF, 'chồng') and known.get('gioi') == 'nam':
        birth = told.known.get('vợ', {}).get('de')
        lead = f'vợ {birth}' if birth and 'de' not in stated else ''
    if own_ask:
        ask = text if named or name == _SELF else f'{_call(name)} {text}'
    elif told.frame:
        ask = _asked_of(name, told, stated)
        if stated == {'luong'} and topic[0] in _MONEY_FRAME and not re.search(r'tiền|phần trăm', ask):
            ask = _MONEY_FRAME[topic[0]]
        if stated:
            own = _ASKS_BACK.sub('', re.sub(r'^\s*(?:(?:còn|thế|vậy|dạ|à)\s+)+', '', text)).strip(' .?,')
            lead = ', '.join(part for part in (own, re.sub(rf'^{_call(name)} ', '', lead)) if part)
            if not told.about(own):
                lead = f'{_call(name)} {lead}'
    else:
        return None
    if inherited and not _topic(f'{lead}. {ask}') and topic[0] in _TOPIC_NAME:
        ask = f'Về {_TOPIC_NAME[topic[0]]}, {ask}'
    if not lead:
        return None if ask == text else ask
    return f'{lead}. {ask}'


def with_known(question, told_words):
    """Câu hỏi ghép với những gì người được hỏi đã khai từ đầu cuộc; None nếu câu tự đủ hoặc không có gì để thêm."""
    told = _Told(told_words)
    text = normalize(question)
    if _ASKS_DOCUMENT.search(text):
        return None
    name = (told.about(text) or told.asked or [_SELF])[0]
    if name in _SEX or name == _SELF:
        told.known.setdefault(name, {})
        if name in _SEX:
            told.known[name].setdefault('gioi', _SEX[name])
    return _full(question, name, told)


_LAST_QUESTION = re.compile(r'([^.?!]+)\?\s*$')
_WHO_ASKED = re.compile(r'\b(vợ|chồng|bố|mẹ|ông|bà|anh trai|chị gái|em trai|em gái) (?:của )?bạn\b', re.I)
_YES = re.compile(r'(?:dạ|vâng|ừ|có|rồi|đúng|phải|đã)(?:\s+(?:ạ|rồi|có|vậy|thế|đúng))*', re.I)
_NO = re.compile(r'(?:dạ\s+)?(?:không|chưa)(?:\s+(?:ạ|có|phải|hề|nhé))*', re.I)


def reply_statement(utterance, answer):
    """Câu trả lời ngắn viết đủ; nói kèm nam hay nữ thì giữ lại (demo 23/12: "Nữ, đóng được 16 năm rồi" mất chữ nữ)."""
    stated = _reply_statement(utterance, answer)
    sex = _SAID_SEX.search(normalize(utterance)) if stated else None
    who = stated and re.match(rf'(?:\w+(?: \w+)? )?{_SELF}\b(?! là (?:nam|nữ))', stated)
    return f'{who[0]} là {sex[1]},{stated[who.end():]}' if sex and who and who[0] == _SELF else stated


def _reply_statement(utterance, answer):
    """"30 tháng" sau "Bạn đã đóng bảo hiểm thất nghiệp được bao nhiêu tháng?" -> "tôi đã đóng bảo hiểm thất nghiệp 30 tháng"."""
    asked = _LAST_QUESTION.search(answer or '')
    text = normalize(utterance).strip(' .?!')
    if not asked or '?' in utterance or len(text.split()) > 9 or 'muốn biết' in asked[1]:
        return None
    who = _WHO_ASKED.search(asked[1])
    if (_ASKS_BACK.search(text) or re.match(r'(?:còn|thế|nếu|vậy)\b', text)
            or any(name not in (_SELF, who and who[1].lower()) for _, name in _mentions(text, {}))):
        return None
    plain = _YES.fullmatch(text) or _NO.fullmatch(text)
    if not plain and _ASKS.search(text):
        return None
    asked = asked[1].strip()
    who = _call(who[1].lower()) if who else _SELF
    if plain:
        stated = re.sub(r'\bbạn\b', _SELF, asked, flags=re.I).strip()
        yes = bool(_YES.fullmatch(text))
        shape = re.fullmatch(r'(.*?)\b(?:đã|có)\b\s*(.*?)\s*\b(không|chưa)', stated, re.I)
        if not shape:
            return None
        word = 'đã' if yes and shape[3].lower() == 'chưa' else 'có' if yes else shape[3].lower()
        return f'{shape[1].strip()} {word} {shape[2]}'.lower()
    if {'tuoi', 'dong'} <= {kind for _, _, kind, _, _ in _facts_in(text)}:
        return None  # kể một lúc nhiều điều thì ghép theo người, không chỉ giữ điều vừa được hỏi
    number = re.search(r'(?<![\d.,])\d+(?:,\d+)?(?: (?:năm|tháng)(?: (?:rưỡi|\d{1,2} tháng))?)?(?! tuổi)', text)
    money = re.search(r'\d+(?:[.,]\d+)* (?:triệu|nghìn|ngàn|đồng)(?: \d+)?', text)
    sex = re.search(r'\b(nam|nữ)\b', text)
    if sex and re.search(r'\bnam\b.*\bnữ\b|\bnữ\b.*\bnam\b', asked, re.I):
        return f'{who} là {sex[1]}'
    if money and re.search(r'lương|bình quân|thu nhập|mức đóng', asked, re.I):
        average = 'lương bình quân' if re.search('bình quân', asked, re.I) else 'lương'
        return f'{average} của {who} là {money[0]}'
    if re.search(r'\btuổi\b', asked, re.I) and (age := re.search(r'(?<!\d)(\d{2})(?!\d)', text)):
        return f'{who} {age[1]} tuổi'
    iso = re.search(r'\b(\d{4})-(\d{2})(?:-\d{2})?\b', text)
    if re.search(r'\bsinh\b', asked, re.I) and iso:
        return f'{who} sinh tháng {int(iso[2])} năm {iso[1]}'
    if re.search(r'\bsinh\b', asked, re.I) and (born := re.search(r'(?:tháng )?\d{1,2}(?:/| năm )?(?:\d{4})?|\d{4}', text)):
        year = re.search(r'\b(19\d{2})\b', asked) if not re.search(r'\d{4}', text) else None
        month = re.fullmatch(r'\d{1,2}', born[0])
        said = f'tháng {born[0]}' if month else born[0] if not re.fullmatch(r'\d{4}', born[0]) else f'năm {born[0]}'
        return f'{who} sinh {said}' + (f' năm {year[1]}' if year else '')
    if number and re.search(r'\bđóng\b', asked, re.I):
        unit = '' if re.search('năm|tháng', number[0]) else ' tháng' if re.search(r'nhiêu tháng|mấy tháng', asked) else ' năm'
        scheme = re.search(r'(?:bảo hiểm (?:xã hội(?: bắt buộc| tự nguyện)?|thất nghiệp|y tế))', asked, re.I)
        return f'{who} đã đóng {scheme[0].lower() if scheme else "bảo hiểm xã hội"} {number[0]}{unit}'
    return None


def short_reply(utterance, previous, answer):
    """Câu hỏi đang dở ghép với câu người nghe vừa trả lời; None nếu câu này không phải lời đáp."""
    stated = reply_statement(utterance, answer)
    return f'{previous.rstrip(" .?!")}. {stated}' if stated else None


def told_only(question, told_words):
    """Chưa hỏi gì, mới kể về mình: nhắc lại rồi hỏi muốn biết điều gì; None nếu câu có điều để trả lời."""
    text = normalize(question)
    if '?' in question or _topic(text) or _ASKS.search(text) or _Told(told_words).frame or _own_situation(text):
        return None
    if len({kind for _, _, kind, _, _ in _facts_in(text)}) < 2:
        return None
    told = _Told([question])
    name = next((name for name in told.known if any(kind in told.known[name] for kind in ('tuoi', 'sinh', 'dong', 'luong'))), None)
    if not name:
        return None
    said = _describe(name, told.known[name], _ORDER).replace(_call(name), 'bạn' if name == _SELF else f'{name} bạn', 1)
    return f'Vâng, {said}. Bạn muốn hỏi về lương hưu, bảo hiểm xã hội một lần hay chế độ nào?'


_WHICH_DOCUMENT = re.compile(r'(?:thế |vậy |là |theo |đó là |cái đó |ở |trong |nằm ở )*(luật|bộ luật|thông tư|nghị định|quyết định|văn bản|điều|khoản|căn cứ)(?: (?:số|vào))?'
                             r' (?:mấy|nào|gì|bao nhiêu|đâu)(?: (?:vậy|thế|ạ|nhỉ|hả|đó|em|emily))*', re.I)
_CITATION = re.compile(r'((?:(?:điểm \w+ )?khoản \d+(?: và khoản \d+)? )?Điều \d+\w? (?:của )?)?((?:Bộ luật|Luật|Nghị định|Thông tư|Quyết định)[^.,;?]*?số \d[\w/-]+)')


def document_reply(question, last_answer):
    """"Luật số mấy vậy": đọc lại đầy đủ căn cứ của câu trả lời vừa rồi; None nếu không phải câu hỏi đó."""
    asked = _WHICH_DOCUMENT.fullmatch(' '.join(question.lower().split()).strip(' .?!'))
    found = list(dict.fromkeys(f'{match[1] or ""}{match[2]}' for match in _CITATION.finditer(last_answer or ''))) if asked else []
    if not found:
        return None
    kind = asked[1].lower()
    same = [item for item in found if kind in item.lower()] if kind in ('thông tư', 'nghị định', 'quyết định') else found
    if not same:
        return f'Căn cứ này không phải {kind}. Đó là {found[0]}.'
    return f"Đó là {' và '.join(same[:2])}."
