"""Nối cụm dẫn luật trong lời đáp với nguyên văn của đúng văn bản trong kho."""
import re
import unicodedata
from collections import OrderedDict, defaultdict
from pathlib import Path
from threading import Lock

from doc_names import document_name
from eval_trich_dan import (CLAUSE_LINE, DOC, GAP, POINT_HEAD, Documents, Token,
                           article_no, clause_no, fold, ident)
from persona import GREETING
from refusal import is_refusal


_APPENDIX = re.compile(r'\bphu luc\s+([ivxlcdm]+|\d+[a-z]?)\b')
_POINTER = re.compile(r'\b(diem|khoan|dieu)\s+(?:(?<=diem\s)([a-z])|'
                      r'(?<=khoan\s)(\d+(?:\.\d+)*[a-z]?)|(?<=dieu\s)(\d+[a-z]?|nay))\b')
_LEVEL = {'diem': 0, 'khoan': 1, 'dieu': 2, 'doc': 3}


# Văn bản đánh số Điều tự động trong tệp .doc: kho chỉ còn tên điều, nên lấy số từ chính tệp gốc đã xuất ra chữ.
NUMBERED = Path(__file__).with_name('kho') / 'nguyen_van'
_HEADING = re.compile(r'Điều \d+[a-z]?\.')
_DIVISION = re.compile(r'(?:Chương|Mục|Phần) (?:[IVXLC]+|\d+)\b|[A-ZÀ-Ỹ][^a-zà-ỹ]{11,}$')


def _numbered_rows(file):
    source = (NUMBERED / file).with_suffix('.txt')
    if not source.exists():
        return []
    rows, lines = [], []
    for line in source.read_text(encoding='utf-8').splitlines():
        if _HEADING.match(line):
            lines = [line]
            rows.append((line, lines))
        elif _DIVISION.match(line):
            lines = []
        else:
            lines.append(line)
    return [{'source_file': file, 'dieu': title, 'khoan': '', 'raw_text': '\n'.join(body)} for title, body in rows]


def _section(title):
    appendix = _APPENDIX.match(fold(title))
    return appendix[0] if appendix else article_no(title)


def _order(value):
    return tuple((0, int(v)) if v.isdecimal() else (1, v)
                 for v in re.findall(r'\d+|\D+', value))


def _content(lines):
    text = '\n'.join(lines)
    return text if len(text) <= 6000 else text[:5999] + '…'


def _part_order(lines):
    for line in lines:
        point = POINT_HEAD.match(line)
        if point:
            return 'abc dđ eghiklmnopqrstuvxy'.replace(' ', '').find(point[1].lower())
    return -1


class _Index:
    def __init__(self, rows):
        sections = defaultdict(lambda: defaultdict(list))
        self.titles = {}
        rows = list(rows)
        numbered = {file: found for file in {row.get('source_file') for row in rows} if file and (found := _numbered_rows(file))}
        rows = [row for row in rows if row.get('source_file') not in numbered] + [row for found in numbered.values() for row in found]
        for row in rows:
            file = row.get('source_file')
            raw = (row.get('raw_text') or '').removeprefix('[BẢNG]').strip()
            if not file or not raw:
                continue
            title = (row.get('dieu') or '').strip()
            section = _section(title)
            key = file, section or title
            self.titles[key] = title
            clause = clause_no(row.get('khoan'))
            parts = defaultdict(list)
            for line in raw.splitlines():
                if line == title or not line.strip():
                    continue
                number = CLAUSE_LINE.match(line)
                if number:
                    clause = ident(number[1])
                parts[clause].append(line)
            for number, lines in parts.items():
                sections[key][number].append(lines)

        self.docs = Documents({file for file, _ in sections})
        self.by_name = {document_name(file): file for file in self.docs.names.values()}
        self.text = {}
        self.points = {}
        documents = defaultdict(list)
        for (file, section), clauses in sorted(sections.items(), key=lambda item: _order(item[0][1])):
            title = self.titles[file, section]
            whole = [title] if title and title != 'Chưa xác định' else []
            for number, chunks in sorted(clauses.items(), key=lambda item: _order(item[0])):
                # Scroll có thể trả điểm cuối trước điểm đầu của khoản.
                lines = list(dict.fromkeys(line for chunk in sorted(chunks, key=_part_order) for line in chunk))
                if number:
                    self.text[file, section, number] = _content([title, *lines])
                self.points[file, section, number] = {m[1].lower() for line in lines if (m := POINT_HEAD.match(line))}
                whole.extend(lines)
            self.text[file, section, ''] = _content(whole)
            documents[file].append(self.text[file, section, ''])
        for file, passages in documents.items():
            self.text[file, '', ''] = _content(passages)

    def document(self, token, previous, folded):
        if token.file:
            return token.file
        if previous and self.docs.kind_ok(previous, token.head):
            if token.anaphor:
                return previous
            # Số rút gọn trùng nhau chỉ xác định được khi có văn bản trước.
            match = DOC.fullmatch(folded[token.start:token.end])
            code = match['code'] if match else None
            if code and code.isdigit() and any(f == previous and c.startswith(code + '/')
                                               for c, f in self.docs.codes.items()):
                return previous
        return None

    def find(self, answer, previous):
        normalized = unicodedata.normalize('NFC', answer)
        folded = fold(normalized)
        # Đổi vị trí chữ đã bỏ dấu về vị trí trong chính câu trả lời.
        offsets = range(len(answer) + 1)
        if len(folded) != len(answer) or normalized != answer:
            offsets = [0]
            for pos, char in enumerate(answer, 1):
                size = len(fold(char))
                if size:
                    offsets.extend([pos] * size)
                else:
                    offsets[-1] = pos

        tokens = list(self.docs.mentions(folded))
        for match in _POINTER.finditer(folded):
            kind = match[1]
            value = unicodedata.normalize('NFC', answer[offsets[match.start(match.lastindex)]:offsets[match.end()]])
            tokens.append(Token(match.start(), match.end(), kind, (ident(value),), anaphor=match[4] == 'nay'))
        tokens.extend(Token(m.start(), m.end(), 'dieu', (m[0],)) for m in _APPENDIX.finditer(folded))
        groups = []
        for token in sorted(tokens, key=lambda t: t.start):
            if not groups or not GAP.fullmatch(folded[groups[-1][-1].end:token.start]):
                groups.append([])
            groups[-1].append(token)

        last = previous[-1] if previous else {}
        file = self.by_name.get(last.get('van_ban'))
        section = _section(last.get('dieu', ''))
        result = []
        for group in groups:
            # Mỗi nhánh có một khoảng bấm riêng; các nhánh trước dùng chung phần đuôi.
            branches = []
            for token in group:
                if not branches or _LEVEL[token.kind] <= _LEVEL[branches[-1][-1].kind]:
                    branches.append([])
                branches[-1].append(token)
            suffix = {}
            targets = []
            for branch in reversed(branches):
                level = _LEVEL[branch[-1].kind]
                suffix = {k: v for k, v in suffix.items() if _LEVEL[k] > level}
                suffix.update((t.kind, t) for t in branch)
                targets.append(suffix)
            for branch, target in zip(branches, reversed(targets)):
                doc = target.get('doc')
                resolved = self.document(doc, file, folded) if doc else file
                art = target.get('dieu')
                clause = target['khoan'].values[0] if 'khoan' in target else ''
                point = target['diem'].values[0] if 'diem' in target else ''
                if art and not art.anaphor:
                    number = art.values[0]
                elif art or clause or point:
                    number = section if file == resolved else ''
                    if not number:
                        continue
                else:
                    number = ''
                file, section = resolved, number
                if (file, number, clause) not in self.text:
                    clause = point = ''
                elif point and point not in self.points.get((file, number, clause), ()):
                    # "điểm e khoản 2" có khi là điểm e của mục 2.2; luật sửa đổi thì không tách điểm: mở đúng khoản.
                    inner = [key[2] for key, found in self.points.items()
                             if clause and key[:2] == (file, number) and key[2].startswith(clause + '.') and point in found]
                    if len(inner) == 1:
                        clause = inner[0]
                    else:
                        point = ''
                text = self.text.get((file, number, clause))
                if text:
                    result.append(dict(tu=offsets[branch[0].start], den=offsets[branch[-1].end],
                                       van_ban=document_name(file), dieu=self.titles.get((file, number), ''),
                                       khoan=f'khoản {clause}' if clause else '',
                                       diem=f'điểm {point}' if point else '', noi_dung=text))
        return result


class CitationLinks:
    def __init__(self, client, collection):
        self.client, self.collection = client, collection
        self.lock = Lock()
        self.count = self.index = None
        self.sessions = OrderedDict()
        self.session_lock = Lock()

    def _rows(self):
        offset = None
        while True:
            page, offset = self.client.scroll(collection_name=self.collection, limit=1000, offset=offset,
                                              with_payload=['source_file', 'raw_text', 'dieu', 'khoan'], with_vectors=False)
            for point in page:
                yield point.payload or {}
            if offset is None:
                return

    def find(self, answer, previous=()):
        if answer == GREETING or is_refusal(answer):
            return []
        try:
            with self.lock:
                count = self.client.count(collection_name=self.collection, exact=True).count
                if self.count != count:
                    self.index = _Index(self._rows())
                    self.count = count
                index = self.index
        except Exception:
            return []
        return index.find(answer, previous)

    def for_session(self, session, answer):
        with self.session_lock:
            previous = self.sessions.get(session, ())
        hits = self.find(answer, previous)
        with self.session_lock:
            if hits:
                self.sessions.pop(session, None)
                self.sessions[session] = hits
                if len(self.sessions) > 200:
                    self.sessions.popitem(last=False)
        return hits


catalog = None


def find(answer, previous=()):
    return catalog.find(answer, previous) if catalog else []


def chat_sources(answer, session, sources):
    hits = catalog.for_session(session, answer) if catalog else []
    if answer == GREETING or is_refusal(answer):
        return {'citations': [], 'sources': []}
    cited = [{k: h[k] for k in ('van_ban', 'dieu', 'khoan', 'noi_dung')} for h in hits]
    merged, seen = [], set()
    for source in [*cited, *sources]:
        key = (source['van_ban'], _section(source['dieu']) or source['dieu'],
               re.sub(r'^điểm \w+ (khoản )', r'\1', source['khoan']))
        if key not in seen:
            merged.append(source)
            seen.add(key)
    return {'citations': hits, 'sources': merged}
