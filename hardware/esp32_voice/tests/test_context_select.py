import sys
import unicodedata
import unittest
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from context_select import article_fetcher, complete_short_articles, diversify, drop_voluntary_twins, named_sources


TT88 = 'Th\u00f4ng-t\u01b0-88-2025-TT-BCA.docx'
LAW41 = 'Lu\u1eadt-41-2024-QH15.docx'
OTHER = 'Ngh\u1ecb-\u0111\u1ecbnh-158-2025-N\u0110-CP.docx'


class VoluntaryTwinTests(unittest.TestCase):
    """Điều 66 (bắt buộc) và Điều 99 (tự nguyện) của Luật 41 cùng tên: câu hỏi chung từng bị dẫn Điều 99 (22/12)."""
    TITLE = 'Mức lương hưu hằng tháng'

    def chunk(self, article, title=TITLE, source=LAW41):
        return SimpleNamespace(original=SimpleNamespace(source_file=source, dieu=f'Điều {article}. {title}',
                                                        chuong='Chương VI' if article >= 94 else 'Chương V'))

    def kept(self, chunks, *texts):
        return [int(c.original.dieu.split('.')[0].split()[1]) for c in drop_voluntary_twins(chunks, texts)]

    def test_general_question_keeps_only_the_compulsory_article(self):
        chunks = [self.chunk(99), self.chunk(66), self.chunk(94, 'Đối tượng áp dụng'), self.chunk(99)]
        self.assertEqual(self.kept(chunks, 'lao động nam đóng 15 năm thì tỷ lệ lương hưu là bao nhiêu'), [66, 94])

    def test_voluntary_question_keeps_both(self):
        chunks = [self.chunk(99), self.chunk(66)]
        for text in ('đóng bảo hiểm tự nguyện 15 năm được bao nhiêu', 'đóng BHXH Tự nguyện', 'tôi buôn bán tự do đóng 15 năm',
                     'nội trợ đóng 15 năm', 'nông dân đóng 15 năm'):
            self.assertEqual(self.kept(chunks, 'câu viết lại', text), [99, 66])

    def test_nothing_is_dropped_without_its_twin(self):
        self.assertEqual(self.kept([self.chunk(99), self.chunk(64, 'Điều kiện')], 'lương hưu'), [99, 64])
        other = self.chunk(99, source=OTHER)
        self.assertEqual(self.kept([other, self.chunk(66)], 'lương hưu'), [99, 66])


class ContextSelectTests(unittest.TestCase):
    def chunks(self, sources, processed=False, articles=None):
        articles = articles or [f'Điều {i + 1}. Tên' for i in range(len(sources))]
        chunks = [SimpleNamespace(source_file=source, chunk_id=i, dieu=article)
                  for i, (source, article) in enumerate(zip(sources, articles))]
        if processed:
            return [SimpleNamespace(original=chunk) for chunk in chunks]
        return chunks

    def test_caps_three_chunks_per_source(self):
        # TT 88/2025/TT-BCA (công an) không được chiếm hết ngữ cảnh câu hỏi chung.
        for processed in (False, True):
            with self.subTest(processed=processed):
                chunks = self.chunks([TT88] * 6 + [LAW41] * 2 + [OTHER], processed)
                self.assertEqual(diversify(chunks, 5, ''),
                                 chunks[:3] + chunks[6:8])

    def test_main_law_keeps_a_third_article(self):
        # T019: Điều 50 Luật 41 là đoạn thứ ba của luật này; giới hạn 2 đoạn/văn bản cũ làm mất nó.
        chunks = self.chunks([LAW41, LAW41, LAW41, TT88, OTHER],
                             articles=['Điều 94. A', 'Điều 55. B', 'Điều 50. C', 'Điều 5. D', 'Điều 1. E'])
        self.assertEqual(diversify(chunks, 4, ''), chunks[:4])

    def test_caps_two_chunks_per_article(self):
        chunks = self.chunks([LAW41] * 4 + [TT88],
                             articles=['Điều 21. A'] * 3 + ['Điều 22. B', 'Điều 5. C'])
        self.assertEqual(diversify(chunks, 4, ''), chunks[:2] + chunks[3:])

    def test_fills_up_when_not_enough_sources(self):
        chunks = self.chunks([TT88] * 5)
        self.assertEqual(diversify(chunks, 3, ''), chunks[:3])
        self.assertEqual(diversify(chunks, 8, ''), chunks)
        self.assertEqual(diversify(chunks, 0, ''), [])
        self.assertEqual(diversify([], 3, ''), [])
        mixed = self.chunks([TT88] * 4 + [LAW41])
        self.assertEqual(diversify(mixed, 4, ''), mixed[:3] + mixed[4:])

    def test_named_source_is_not_capped(self):
        question = 'Theo Th\u00f4ng t\u01b0 88/2025/TT-BCA th\u00ec...'
        for processed in (False, True):
            with self.subTest(processed=processed):
                chunks = self.chunks([TT88] * 4 + [LAW41], processed)
                self.assertEqual(diversify(chunks, 4, question), chunks[:4])

    def test_named_sources_matches_number_and_year(self):
        source = 'Ngh\u1ecb-\u0111\u1ecbnh-158-2025-N\u0110-CP.docx'
        question = 'Ngh\u1ecb \u0111\u1ecbnh 158/2025 quy \u0111\u1ecbnh g\u00ec'
        for form in ('NFC', 'NFD'):
            with self.subTest(form=form):
                original = unicodedata.normalize(form, source)
                self.assertEqual(
                    named_sources(unicodedata.normalize(form, question),
                                  [original, LAW41, '1158-2025.docx', '158-20250.docx']),
                    {original},
                )
        self.assertEqual(named_sources('158/2024', [source]), set())



LAO_DONG = 'Bộ-luật-45-2019-QH14.docx'
QD688 = 'Quyết-định-688-QĐ-BHXH.docx'
D24 = 'Điều 24. Thử việc'
D25 = 'Điều 25. Thời gian thử việc'


@dataclass
class Sent:
    original: object
    final_text: str
    is_compressed: bool = False


def part(chunk_id, khoan, body, source=LAO_DONG, dieu=D25):
    return SimpleNamespace(chunk_id=chunk_id, source_file=source, dieu=dieu, khoan=khoan,
                           raw_text=f'{dieu}\n{body}')


class CompleteShortArticleTests(unittest.TestCase):
    """SM07 (18/12): ngữ cảnh chỉ có khoản 1, 2 Điều 25 BLLĐ nên lời đáp thiếu mức 30 ngày và 6 ngày làm việc."""

    def setUp(self):
        self.lead = part('d25-0', '', 'Thời gian thử việc do hai bên thỏa thuận...')
        self.k1 = part('d25-1', '1. Không quá 180 ngày', '1. Không quá 180 ngày đối với người quản lý doanh nghiệp;')
        self.k2 = part('d25-2', '2. Không quá 60 ngày', '2. Không quá 60 ngày đối với trình độ từ cao đẳng trở lên;')
        self.k3 = part('d25-3', '3. Không quá 30 ngày', '3. Không quá 30 ngày đối với trình độ trung cấp;')
        self.k4 = part('d25-4', '4. Không quá 06 ngày làm việc', '4. Không quá 06 ngày làm việc đối với công việc khác.')
        self.d24 = part('d24-3', '3. Không áp dụng thử việc', '3. Không áp dụng thử việc...', dieu=D24)
        self.form = part('qd', '', '[BẢNG] Người làm việc theo HĐLĐ', source=QD688, dieu='Mẫu số 02')
        # Qdrant trả đoạn theo mã điểm, không theo thứ tự khoản.
        self.article = {D25: [self.k3, self.k4, self.lead, self.k2, self.k1], D24: [self.d24]}
        self.asked = []

    def fetch(self, original):
        self.asked.append(original.dieu)
        return list(self.article.get(original.dieu, []))

    def sent(self, *originals):
        return [Sent(original, original.raw_text) for original in originals]

    def test_short_article_gets_its_missing_clauses_in_order(self):
        chunks = self.sent(self.d24, self.k2, self.k1, self.form)
        result = complete_short_articles(chunks, self.fetch)
        self.assertEqual([c.original.chunk_id for c in result],
                         ['d24-3', 'd25-0', 'd25-1', 'd25-2', 'd25-3', 'd25-4', 'qd'])
        added = {c.original.chunk_id: c for c in result}
        self.assertEqual(added['d25-4'].final_text, self.k4.raw_text)
        self.assertFalse(added['d25-4'].is_compressed)
        # Đoạn đã có giữ nguyên đối tượng (văn bản đã qua hậu xử lý).
        self.assertIs(added['d25-2'], chunks[1])

    def test_article_with_one_chunk_in_context_is_not_completed(self):
        # Giới hạn 2 đoạn mỗi Điều chỉ cắt Điều đã có 2 đoạn; Điều 24 chỉ có 1 đoạn thì không tốn hạn mức cho nó.
        d24 = [part(f'd24-{i}', f'{i}. Khoản', f'{i}. Thử việc...', dieu=D24) for i in (1, 2)]
        self.article[D24] = d24 + [self.d24]
        chunks = self.sent(self.d24, self.k2, self.k1)
        result = complete_short_articles(chunks, self.fetch)
        self.assertEqual([c.original.chunk_id for c in result],
                         ['d24-3', 'd25-0', 'd25-1', 'd25-2', 'd25-3', 'd25-4'])
        self.assertNotIn(D24, self.asked)

    def test_long_article_is_left_as_is(self):
        chunks = self.sent(self.k2, self.k1)
        result = complete_short_articles(chunks, self.fetch, max_article_chars=200)
        self.assertEqual(result, chunks)

    def test_added_text_stays_within_budget(self):
        other = [part(f'o{i}', f'{i}. Khoản', f'{i}. ' + 'x' * 40, source='Luật-41-2024-QH15.docx',
                      dieu='Điều 33. Mức đóng') for i in range(1, 4)]
        self.article['Điều 33. Mức đóng'] = other
        chunks = self.sent(other[0], other[1], self.k2, self.k1)
        result = complete_short_articles(chunks, self.fetch, budget=len(other[2].raw_text))
        ids = [c.original.chunk_id for c in result]
        self.assertEqual(ids, ['o1', 'o2', 'o3', 'd25-2', 'd25-1'])

    def test_article_with_many_chunks_is_not_completed(self):
        self.article[D25] = [part(f'd25-{i}', f'{i}. Khoản', f'{i}. ngắn') for i in range(1, 14)]
        chunks = self.sent(*self.article[D25][:2])
        self.assertEqual(complete_short_articles(chunks, self.fetch, max_article_chunks=12), chunks)

    def test_chunks_outside_an_article_are_not_fetched(self):
        chunks = self.sent(self.form)
        self.assertEqual(complete_short_articles(chunks, self.fetch), chunks)
        self.assertEqual(self.asked, [])

    def test_without_fetch_nothing_changes(self):
        chunks = self.sent(self.k2, self.k1)
        self.assertEqual(complete_short_articles(chunks, None), chunks)

    def test_chunk_with_same_number_but_other_heading_is_kept(self):
        # Bộ lọc lấy đoạn theo đúng chuỗi "Điều", còn giới hạn mỗi Điều xét theo số Điều.
        other = part('d25-x', '', 'Điều 25 ghi theo tiêu đề khác', dieu='Điều 25. Thời gian thử việc (sửa đổi)')
        chunks = self.sent(self.k2, other, self.k1)
        result = complete_short_articles(chunks, self.fetch)
        self.assertEqual([c.original.chunk_id for c in result],
                         ['d25-0', 'd25-1', 'd25-2', 'd25-3', 'd25-4', 'd25-x'])


class ArticleFetcherTests(unittest.TestCase):
    """Dịch vụ và công cụ đo dùng chung một hàm lấy đoạn cùng Điều; ARTICLE_COMPLETION=0 tắt bước bổ sung."""

    def setUp(self):
        self.calls = []
        self.retrieval = SimpleNamespace(MAX_SIBLINGS_PER_ARTICLE=15, build_filter=lambda: 'loc-cu',
                                         expand_same_article=self.expand)

    def expand(self, client, seeds, **kwargs):
        self.calls.append((client, seeds, kwargs))
        return ['doan']

    def test_fetch_reads_same_article_with_filter_at_call_time(self):
        fetch = article_fetcher('client', self.retrieval, environ={})
        # Bộ lọc hiệu lực được gắn sau khi dựng engine, nên phải lấy bộ lọc lúc gọi.
        self.retrieval.build_filter = lambda: 'loc-hieu-luc'
        self.assertEqual(fetch('goc'), ['doan'])
        self.assertEqual(self.calls, [('client', ['goc'], {'max_seed_articles': 1, 'max_siblings_per_article': 15,
                                                           'base_filter': 'loc-hieu-luc'})])

    def test_switch_turns_completion_off(self):
        for value in ('0', 'false', 'off', 'No '):
            self.assertIsNone(article_fetcher('client', self.retrieval, environ={'ARTICLE_COMPLETION': value}))
        for value in ('1', 'on', ''):
            self.assertTrue(callable(article_fetcher('client', self.retrieval, environ={'ARTICLE_COMPLETION': value})))


if __name__ == '__main__':
    unittest.main()
