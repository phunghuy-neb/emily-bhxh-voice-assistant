import ast
import io
import json
import sys
import unicodedata
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

VOICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(VOICE))

from tests.test_kho_api import FakeQdrant

VIEC = 'Luật Việc làm số 74/2025/QH15'
BHXH = 'Luật Bảo hiểm xã hội số 41/2024/QH15'
D38 = 'Điều 38. Điều kiện hưởng'
# Ba đoạn Điều 38 theo đúng thứ tự đọc từ bản sao kho.
CUOI = (
    'Điều 38. Điều kiện hưởng\n'
    '1. Người lao động quy định tại khoản 1 Điều 31 của Luật này đang đóng bảo hiểm thất nghiệp được hưởng trợ cấp thất nghiệp khi có đủ các điều kiện sau đây:\n'
    'd) Trong thời hạn 10 ngày làm việc kể từ ngày nộp đủ hồ sơ hưởng trợ cấp thất nghiệp mà người lao động không thuộc một trong các trường hợp có việc làm và thuộc đối tượng tham gia bảo hiểm xã hội bắt buộc theo quy định tại Luật Bảo hiểm xã hội hoặc thực hiện nghĩa vụ quân sự, nghĩa vụ tham gia Công an nhân dân, dân quân thường trực hoặc đi học tập có thời hạn trên 12 tháng hoặc chấp hành quyết định áp dụng biện pháp đưa vào cơ sở giáo dục bắt buộc, cơ sở cai nghiện bắt buộc hoặc bị tạm giam, chấp hành hình phạt tù hoặc ra nước ngoài định cư hoặc chết.'
)
DAU = (
    'Điều 38. Điều kiện hưởng\n'
    '1. Người lao động quy định tại khoản 1 Điều 31 của Luật này đang đóng bảo hiểm thất nghiệp được hưởng trợ cấp thất nghiệp khi có đủ các điều kiện sau đây:\n'
    'a) Chấm dứt hợp đồng lao động, hợp đồng làm việc hoặc chấm dứt làm việc theo quy định của pháp luật mà không thuộc một trong các trường hợp người lao động đơn phương chấm dứt hợp đồng lao động trái pháp luật theo quy định của Bộ luật Lao động hoặc người lao động nghỉ việc khi đủ điều kiện hưởng lương hưu.\n'
    'b) Đã đóng bảo hiểm thất nghiệp từ đủ 12 tháng trở lên trong thời gian 24 tháng trước khi chấm dứt hợp đồng lao động, hợp đồng làm việc hoặc chấm dứt làm việc theo quy định của pháp luật.\n'
    'Trường hợp người lao động làm việc theo hợp đồng lao động có thời hạn từ đủ 01 tháng đến dưới 12 tháng thì phải đóng đủ 12 tháng trở lên trong thời gian 36 tháng trước khi chấm dứt hợp đồng lao động.\n'
    'c) Đã nộp đủ hồ sơ hưởng trợ cấp thất nghiệp trong thời hạn 03 tháng kể từ ngày chấm dứt hợp đồng lao động, hợp đồng làm việc hoặc chấm dứt làm việc.'
)
HAI = (
    'Điều 38. Điều kiện hưởng\n'
    '2. Chính phủ quy định chi tiết Điều này.'
)


def chunk(file, title, body, clause=''):
    return dict(source_file=file, dieu=title, raw_text=body, khoan=clause)


class CitationTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue((VOICE / 'citation_links.py').exists(), 'Thiếu bộ truy căn cứ')
        import citation_links
        self.rows = [chunk('Luật-74-2025-QH15.docx', D38, raw, raw.splitlines()[1])
                     for raw in (CUOI, DAU, HAI)]
        for n, clause in [(43, 2), (45, 3), (46, 2), (46, 1)]:
            title = f'Điều {n}. Chế độ'
            self.rows.append(chunk('Luật-41-2024-QH15.docx', title, f'{title}\n{clause}. Quy định.', str(clause)))
        self.client = FakeQdrant(self.rows)
        self.links = citation_links.CitationLinks(self.client, 'BHXH')

    def test_dung_nguyen_khoan_va_vi_tri_unicode(self):
        cite = 'điểm b khoản 1 Điều 38 ' + VIEC
        answer = '🤖 A\u0301 nói ' + cite + '.'
        expected = DAU + '\n' + CUOI.splitlines()[-1]
        for form in ('NFC', 'NFD'):
            s = unicodedata.normalize(form, answer)
            phrase = unicodedata.normalize(form, cite)
            start = s.index(phrase)
            self.assertEqual(self.links.find(s), [dict(tu=start, den=start + len(phrase), van_ban=VIEC,
                                                       dieu=D38, khoan='khoản 1', diem='điểm b', noi_dung=expected)])

    def test_nhieu_can_cu_khong_chong_len_nhau(self):
        for text, prev, want in [
            ('khoản 2 Điều 43 và khoản 3 Điều 45 Luật này', BHXH,
             [('khoản 2 Điều 43', '43', 'khoản 2', ''), ('khoản 3 Điều 45 Luật này', '45', 'khoản 3', '')]),
            ('khoản 1, khoản 2 Điều 46', BHXH,
             [('khoản 1', '46', 'khoản 1', ''), ('khoản 2 Điều 46', '46', 'khoản 2', '')]),
            ('điểm a, điểm b khoản 1 Điều 38', VIEC,
             [('điểm a', '38', 'khoản 1', 'điểm a'), ('điểm b khoản 1 Điều 38', '38', 'khoản 1', 'điểm b')])]:
            with self.subTest(text=text):
                res = self.links.find(text, self.links.find(prev))
                self.assertEqual([(text[x['tu']:x['den']], x['dieu'].split()[1].rstrip('.'), x['khoan'], x['diem'])
                                  for x in res], want)

    def test_tham_chieu_lien_luot_va_khoan_thieu(self):
        prev = self.links.find('Điều 38 Luật Việc làm')
        self.assertEqual(self.links.find('Theo khoản 2 Điều này.', prev)[0]['noi_dung'], HAI)
        whole, = self.links.find('khoản 9 Điều 38', prev)
        self.assertEqual((whole['khoan'], whole['diem'], whole['noi_dung']),
                         ('', '', DAU + '\n' + CUOI.splitlines()[-1] + '\n' + HAI.splitlines()[-1]))
        self.assertEqual(self.links.find('Điều 999 Luật Việc làm'), [])
        self.assertEqual(self.links.find('Điều 38 Luật số 999/2099/QH15', prev), [])
        self.assertEqual(self.links.find('Điều 38'), [])

    def test_ten_van_ban_va_phu_luc(self):
        for stem, name in [('Nghị-định-374-2025-NĐ-CP', 'Nghị định 374'),
                           ('Thông-tư-12-2025-TT-BNV', 'Thông tư 12'),
                           ('Quyết-định-366-QĐ-BHXH', 'Quyết định số 366/QĐ-BHXH'),
                           ('Công-văn-890-BHXH-QLT', 'Công văn số 890/BHXH-QLT'),
                           ('Nghị-quyết-78-2025-UBTVQH15', 'Nghị quyết số 78/2025/UBTVQH15'),
                           ('Văn-bản-hợp-nhất-40-VBHN-VPQH', 'Luật Bảo hiểm y tế, Văn bản hợp nhất số 40/VBHN-VPQH')]:
            self.rows.append(chunk(stem + '.docx', 'Phụ lục I. Đối tượng', '[BẢNG]\nDòng nguyên văn'))
            for prefix in ['', 'Phụ lục I ']:
                s = prefix + name
                hit, = self.links.find(s)
                self.assertEqual(s[hit['tu']:hit['den']], s)
                self.assertIn('Dòng nguyên văn', hit['noi_dung'])
                self.assertNotIn('[BẢNG]', hit['noi_dung'])
                self.assertEqual(hit['dieu'], 'Phụ lục I. Đối tượng' if prefix else '')
        self.assertEqual(self.links.find('Luật Bảo hiểm xã hội năm 2024')[0]['van_ban'], BHXH)
        self.assertEqual(self.links.find('Luật Bảo hiểm xã hội năm 2014'), [])

    def test_ten_rut_gon_trung_so(self):
        self.rows.extend(chunk(f'Thông-tư-12-{year}-TT-BNV.docx', 'Điều 1', '1. Văn bản')
                         for year in (2024, 2025))
        self.assertEqual(self.links.find('Thông tư 12'), [])
        prev = self.links.find('Thông tư số 12/2025/TT-BNV')
        self.assertEqual(self.links.find('Điều 1 Thông tư 12', prev)[0]['van_ban'], 'Thông tư số 12/2025/TT-BNV')

    def test_luat_mat_so_dieu_trong_kho_lay_tu_ban_goc(self):
        import citation_links
        # Luật 84/2015: tệp .doc đánh số Điều tự động nên kho chỉ còn tên điều, 23/12 "Điều 49" không ra đoạn nào.
        index = citation_links._Index([{'source_file': 'Luật-84-2015-QH13.doc', 'dieu': 'Chưa xác định', 'khoan': '',
                                        'raw_text': 'Trợ cấp hằng tháng'}])
        answer = 'Theo điểm a khoản 2 Điều 49 Luật An toàn, vệ sinh lao động số 84/2015/QH13, bạn được hưởng.'
        hit, = index.find(answer, ())
        self.assertEqual((hit['dieu'], hit['khoan'], hit['diem']), ('Điều 49. Trợ cấp hằng tháng', 'khoản 2', 'điểm a'))
        self.assertIn('30% mức lương cơ sở', hit['noi_dung'])
        self.assertNotIn('Thời điểm hưởng trợ cấp', hit['noi_dung'])

    def test_diem_nam_trong_khoan_con_hoac_khong_tach_rieng(self):
        import citation_links
        rows = [{'source_file': 'Quyết-định-366-QĐ-BHXH.docx', 'dieu': 'Điều 5. Gộp sổ', 'khoan': '2.2. Đơn vị:',
                 'raw_text': 'Điều 5. Gộp sổ\n2.2. Đơn vị:\nđ) Lập danh sách.\ne) Làm thủ tục gộp sổ.'},
                {'source_file': 'Luật-113-2025-QH15.docx', 'dieu': 'Điều 29. Sửa đổi', 'khoan': '2. Sửa đổi khoản 2 Điều 53',
                 'raw_text': 'Điều 29. Sửa đổi\n2. Sửa đổi khoản 2 Điều 53 như sau: nghỉ 10 ngày.'}]
        index = citation_links._Index(rows)
        hit, = index.find('Theo điểm e khoản 2 Điều 5 Quyết định số 366/QĐ-BHXH, đơn vị phải gộp sổ.', ())
        self.assertIn('thủ tục gộp sổ', hit['noi_dung'])
        hit, = index.find('Theo điểm c khoản 2 Điều 29 Luật Dân số số 113/2025/QH15, bạn được nghỉ 10 ngày.', ())
        self.assertEqual((hit['khoan'], hit['diem']), ('khoản 2', ''))
        self.assertIn('10 ngày', hit['noi_dung'])

    def test_cache_doc_lai_va_phuc_hoi_loi(self):
        self.assertEqual(self.client.scrolls, 0)
        self.links.find('Luật Việc làm')
        self.links.find('Điều 38 Luật Việc làm')
        self.assertEqual(self.client.scrolls, 1)
        self.rows.append(chunk('Luật-74-2025-QH15.docx', 'Điều 99', 'x' * 6100))
        with patch.object(self.client, 'scroll', side_effect=OSError):
            self.assertEqual(self.links.find('Luật Việc làm'), [])
        hit, = self.links.find('Điều 99 Luật Việc làm')
        self.assertEqual(self.client.scrolls, 2)
        self.assertEqual((len(hit['noi_dung']), hit['noi_dung'][-1]), (6000, '…'))

    def test_luot_khong_dan_luat_khong_lam_mat_can_cu_truoc(self):
        self.links.for_session('a', 'Bạn được hưởng, theo khoản 3 Điều 45 Luật Bảo hiểm xã hội số 41/2024/QH15.')
        self.links.for_session('a', 'Bạn đã đóng được bao nhiêu tháng?')
        hit, = self.links.for_session('a', 'Mức này là 55%, cũng theo khoản 3 Điều 45.')
        self.assertEqual(hit['van_ban'], BHXH)

    def test_api_theo_phien_va_thu_tu_sources(self):
        import citation_links
        tree = ast.parse((VOICE / 'rag_hybrid.py').read_text())
        node = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'AdaptiveHandler')
        source = dict(van_ban=VIEC, dieu='Điều 38', khoan='khoản 1')
        other = dict(van_ban='Khác', dieu='Điều 1', khoan='')
        engine = SimpleNamespace(reset_sources=Mock(), sources=lambda: [other, source])
        namespace = dict(rag=SimpleNamespace(RAGHandler=object, log=Mock(), process_web_query=lambda text, *a, **kw: text),
                         json=json, engine=engine)
        exec(compile(ast.Module(body=[node], type_ignores=[]), '<handler>', 'exec'), namespace)
        handler = namespace['AdaptiveHandler']()
        handler.path = '/api/chat'
        handler._send_json = Mock()

        def chat(text, session):
            raw = json.dumps(dict(text=text, session=session)).encode()
            handler.rfile = io.BytesIO(raw)
            handler.headers = {'Content-Length': str(len(raw))}
            handler.do_POST()
            return handler._send_json.call_args.args[0]

        with patch.object(citation_links, 'catalog', self.links):
            payload = chat('điểm a, điểm b khoản 1 Điều 38 Luật Việc làm', 'a')
            hits = payload['citations']
            self.assertEqual(payload['sources'], [{k: hits[0][k] for k in ('van_ban', 'dieu', 'khoan', 'noi_dung')}, other])
            self.assertEqual(chat('khoản 2 Điều này', 'b')['citations'], [])
            self.assertEqual(chat('khoản 2 Điều này', 'a')['citations'][0]['noi_dung'], HAI)
            self.assertEqual(chat('Tôi chưa tìm thấy thông tin về Điều 38 Luật Việc làm.', 'a')['citations'], [])
            # Câu từ chối ở giữa không làm mất văn bản đang nói tới.
            self.assertEqual(chat('Điều 38', 'a')['citations'][0]['dieu'], D38)
            for i in range(201):
                chat('Luật Việc làm', str(i))
            self.assertEqual(chat('Điều 38', '0')['citations'], [])
            self.assertEqual(chat('Điều 38', '200')['citations'][0]['dieu'], D38)
