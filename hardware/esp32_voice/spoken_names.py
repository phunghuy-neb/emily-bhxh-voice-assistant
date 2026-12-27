"""Tên văn bản dùng khi đọc. Mỗi lần soạn lời chỉ làm việc trên bản sao của các căn cứ đã nghe."""
import re

_MINISTRIES = {
    'BNV': 'Bộ Nội vụ', 'BYT': 'Bộ Y tế', 'BTC': 'Bộ Tài chính',
    'BLĐTBXH': 'Bộ Lao động Thương binh và Xã hội', 'BQP': 'Bộ Quốc phòng', 'BCA': 'Bộ Công an',
}
_KIND = r'nghị định|thông tư liên tịch|thông tư|quyết định|công văn|nghị quyết'
_LAW = r'(?:bộ luật|luật)(?:\s+(?!luật\b|bộ luật\b|này\b|số\s+\d)[^\W\d_]+){0,12}'
_HEALTH = r'luật bảo hiểm y tế,\s*văn bản hợp nhất\s+(?:số\s+)?40/VBHN-VPQH'
_CODE = r'[A-ZĐ][A-Za-zĐ0-9]*(?:-[A-ZĐ][A-Za-zĐ0-9]*)*'
_DOC = re.compile(
    rf'\b(?:(?P<health>{_HEALTH})|(?P<title>luật an toàn, vệ sinh lao động|{_LAW}|{_KIND})'
    rf'\s+(?:số\s+)?(?P<number>\d+)(?:[/-](?P<year>(?:19|20)\d{{2}})(?:[/-](?P<code>{_CODE}))?'
    rf'|[/-](?P<no_year>{_CODE})))(?![\w/-])', re.I)
_ASK = re.compile(r'\b(?:số hiệu|số mấy|năm nào|căn cứ (?:vào )?đâu|(?:bộ luật|luật|văn bản|'
                  + _KIND + r') (?:nào|gì)|tên (?:của )?(?:luật|văn bản|'+ _KIND + r'))\b', re.I)


def _issuer(code):
    if code == 'NĐ-CP':
        return 'Chính phủ'
    if code == 'QĐ-TTG':
        return 'Thủ tướng Chính phủ'
    if code == 'QĐ-BHXH' or code.split('-')[0] == 'BHXH':
        return 'cơ quan Bảo hiểm xã hội'
    committee = re.fullmatch(r'(?:NQ-)?UBTVQH(\d*)', code)
    if committee:
        return 'Ủy ban Thường vụ Quốc hội' + (' khóa ' + committee[1] if committee[1] else '')
    kind, *units = code.split('-')
    if kind in ('TT', 'QĐ', 'TTLT') and units and all(u in _MINISTRIES for u in units):
        names = [_MINISTRIES[u] for u in units]
        return ', '.join(names[:-1]) + ' và ' + names[-1] if len(names) > 1 else names[0]
    return ''


def render_names(text, heard=(), question=''):
    """Trả chữ để chuẩn hóa tiếp và vị trí kết thúc từng tên để xác nhận khi phát."""
    seen = set(heard)
    explicit = bool(_ASK.search(question))
    parts, ends = [], []
    pos = length = 0
    for match in _DOC.finditer(text):
        if match.start() < pos:
            continue
        end = match.end()
        if match['health']:
            title, number, year, code = 'Luật Bảo hiểm y tế', '40', '2026', 'VBHN-VPQH'
        else:
            title, number = match['title'], str(int(match['number']))
            year, code = match['year'] or '', (match['code'] or match['no_year'] or '').upper()
        kind = title.casefold()
        law = kind.startswith(('luật', 'bộ luật'))
        key = (kind, number, year)
        full = explicit or key not in seen
        ambiguous = any(k == kind and n == number and y != year for k, n, y in seen)
        issuer = _issuer(code)
        if issuer:
            suffix = re.match(r'\s+của\s+' + re.escape(issuer) + r'\b', text[end:], re.I)
            if suffix:
                end += suffix.end()
        name = title
        if match['health'] and full:
            name += ', văn bản hợp nhất'
        if explicit or not law or kind in ('luật', 'bộ luật'):
            name += (' số ' if full else ' ') + number
        if year and (full or ambiguous):
            name += ' năm ' + year
        if full and issuer and not law:
            name += ' của ' + issuer
        gap = text[pos:match.start()]
        parts.extend((gap, name))
        length += len(gap) + len(name)
        ends.append((length, key))
        seen.add(key)
        pos = end
    return ''.join(parts) + text[pos:], ends
