"""Mọi con số trong lời đáp phải có nguồn: đoạn luật, dữ kiện đã tính hoặc lời người hỏi, hay suy ra được bằng một phép tính đơn giản."""
import re
from itertools import combinations

from spoken_quantities import money_mentions, normalize

_CODE = re.compile(r'(?:số\s+)?\d+/\d{4}/[\w-]+|(?:điểm\s+\w{1,2}\s+)?(?:khoản|điều|mục|chương|điểm)\s+\d+\w?(?:(?:\s*,\s*|\s+và\s+)(?:khoản\s+|điều\s+)?\d+(?!\s*(?:%|năm|tháng|ngày|đồng|triệu|tuổi|lần|con)))*|1900[ .]?9068', re.I)
_DATE = re.compile(r'\b(\d{1,2})/(\d{1,2})/(\d{4})\b|\b(\d{1,2})/(\d{4})\b|\b(\d{1,2})/(\d{1,2})\b')
# "07/2027", "01/7/2027": tháng và năm phải đi đúng cặp.
_MONTH_OF_YEAR = re.compile(r'(?<![\d/])(?:\d{1,2}/)?(\d{1,2})/((?:19|20)\d{2})\b')
_YEAR_MONTH = re.compile(r'\b((?:19|20)\d{2})-(0[1-9]|1[0-2])\b')
_GROUPED = re.compile(r'(?<![\d.,])\d{1,3}(?:\.\d{3})+(?![\d])')
_NUMBER = re.compile(r'(?<![\w.,/])\d+(?:[.,]\d+)*')
_UNIT = re.compile(r'\s*(%|phần trăm|năm\b|tháng\b|ngày\b|tuổi\b|lần\b|tuần\b|giờ\b)')
_ARTICLE = re.compile(r'\bđiều (\d+)', re.I)
_DOCUMENT = re.compile(r'\b\d+/(?:19|20)\d{2}/[\w-]+')
_SENTENCE = re.compile(r'(?<=[.?!])\s+(?=\S)')


def _value(token):
    token = re.sub(r'\.(?=\d{3}(?:\D|$))', '', token).replace(',', '.')
    try:
        return round(float(token), 4)
    except ValueError:
        return None


class _Numbers:
    def __init__(self, text):
        text = _CODE.sub(' ', normalize(text))
        self.money = set()
        for mention in reversed(list(money_mentions(text))):
            if mention.value >= 1000:
                self.money.add(int(mention.value))
                text = text[:mention.start] + ' ' + text[mention.end:]
        # Số viết đủ dấu chấm nghìn luôn là tiền, kể cả sau chữ "ít nhất", "khoảng".
        for found in reversed(list(_GROUPED.finditer(text))):
            self.money.add(int(found[0].replace('.', '')))
            text = text[:found.start()] + ' ' + text[found.end():]
        months = [(int(year) * 100 + int(month), 'mốc tháng') for month, year in _MONTH_OF_YEAR.findall(text)]
        # ``normalize`` viết "tháng 7 năm 2027" thành "2027-07".
        months += [(int(year + month), 'mốc tháng') for year, month in _YEAR_MONTH.findall(text)]
        text = _DATE.sub(lambda found: ' ' + ' ; '.join(part for part in found.groups() if part) + ' ', text)
        self.plain, self.percent, self.with_unit = {float(value) for value, _ in months}, set(), months
        for found in _NUMBER.finditer(text):
            value = _value(found[0])
            if value is None:
                continue
            unit = _UNIT.match(text, found.end())
            self.plain.add(value)
            if unit and unit[1] in ('%', 'phần trăm'):
                self.percent.add(value)
            before = text[:found.start()].rstrip()
            if unit or before.endswith('năm') and 1900 <= value <= 2100:
                self.with_unit.append((value, unit[1] if unit else 'mốc năm'))


def _sums(values, most=3):
    values = sorted(values)[:40]
    found = set(values)
    for size in range(2, most + 1):
        found |= {round(sum(group), 4) for group in combinations(values, size)}
    return found


def _known_money(value, given):
    if any(abs(value - known) <= 1 for known in given.money):
        return True
    small = {number for number in given.plain if 0 < number <= 400}
    rates = _sums(given.percent) if len(given.percent) <= 12 else given.percent
    if len(given.percent) <= 12:
        # "50% của mức hưởng 95%" là 47,5%.
        rates = rates | {round(one * two / 100, 4) for one, two in combinations(sorted(given.percent), 2)}
    factors = {rate / 100 for rate in rates} | small | {rate / 100 * number for rate in rates for number in small}
    factors |= {factor / 24 for factor in factors} | {1 / 24, 0.5, 12}
    products = {known * factor for known in given.money for factor in factors}
    if any(abs(value - product) <= 1 for product in products):
        return True
    return any(abs(value - one - two) <= 2 or abs(value - abs(one - two)) <= 2 for one, two in combinations(given.money, 2)) if len(given.money) <= 40 else False


def _known(value, unit, given, asked):
    if value in given.plain or value <= 1:
        return True
    if unit == 'mốc tháng':
        return False
    if unit == 'tháng' and value / 12 in given.plain or unit == 'năm' and value * 12 in given.plain:
        return True
    if unit == 'tháng' and value < 12 and any(number > 12 and number % 12 == value for number in given.plain):
        return True
    if unit == 'năm' and any(number >= 12 and number // 12 == value for number in asked.plain if number < 1900):
        return True
    if unit in ('%', 'phần trăm'):
        return value in _sums(given.percent) if len(given.percent) <= 12 else False
    # Cộng, trừ với chính số người hỏi nói: "còn thiếu 3 năm", "đủ tuổi năm 2041".
    return any(round(abs(one - two), 4) == value or round(one + two, 4) == value for one in asked.plain for two in given.plain)


def _laws(text):
    """Số điều và số hiệu văn bản được nhắc tới."""
    return {f'Điều {number}' for number in _ARTICLE.findall(text)} | set(_DOCUMENT.findall(text))


def strange_numbers(answer, sources):
    """Con số, điều luật, số hiệu văn bản trong ``answer`` không có trong ``sources`` và không suy ra được; nguồn cuối là lời người hỏi."""
    said, given = _Numbers(answer), _Numbers(' ; '.join(sources))
    asked = _Numbers(sources[-1]) if sources else given
    odd = [f'{value:g}' for value, unit in said.with_unit if not _known(value, unit, given, asked)]
    odd += sorted(_laws(answer) - _laws(' ; '.join(sources)))
    unknown = []
    for value in sorted(said.money):
        if _known_money(value, given):
            # Phần còn lại sau khi trừ một khoản vừa tính ra cũng là số có nguồn.
            given.money.add(value)
        else:
            unknown.append(value)
    return odd + [str(value) for value in unknown if not _known_money(value, given)]


def drop_strange(answer, sources):
    """Bỏ câu có số không rõ nguồn; các câu còn lại giữ nguyên."""
    return ' '.join(sentence for sentence in _SENTENCE.split(answer.strip()) if not strange_numbers(sentence, sources))


def figures(text):
    """Mọi (con số, đơn vị) trong một đoạn, không kể số điều luật."""
    found = _Numbers(text)
    return {(value, 'đồng') for value in found.money} | set(found.with_unit)
