"""Số Điều của văn bản đánh số tự động: kho mất số, lấy lại từ nguyên văn (Y25 23/12)."""
import unittest

from article_numbers import SOURCE, article_of, with_headings

LAW = 'Luật-84-2015-QH13.doc'


class ArticleNumberTests(unittest.TestCase):
    def test_a_whole_clause_finds_its_article(self):
        self.assertTrue(article_of(LAW, '2. Người sử dụng lao động chịu trách nhiệm thực hiện các quy định về an toàn, vệ sinh lao động đối với người học nghề, '
                                        'tập nghề, thử việc như đối với người lao động tại Luật này, kể cả trường hợp bị tai nạn lao động.').startswith('Điều 70.'))

    def test_the_next_article_name_at_the_end_is_ignored(self):
        self.assertTrue(article_of(LAW, '1. Người lao động bị suy giảm khả năng lao động từ 5% đến 30% thì được hưởng trợ cấp một lần.' '\nTrợ cấp hằng tháng').startswith('Điều 48.'))

    def test_a_piece_across_two_articles_is_left_unnumbered(self):
        source = (SOURCE / LAW).with_suffix('.txt').read_text(encoding='utf-8').splitlines()
        at = next(at for at, line in enumerate(source) if line.startswith('Điều 45.'))
        self.assertEqual(article_of(LAW, '\n'.join([source[at - 1], 'Điều kiện hưởng chế độ tai nạn lao động', source[at + 1]])), '')

    def test_a_line_shared_by_many_articles_is_left_unnumbered(self):
        self.assertEqual(article_of(LAW, '3. Chính phủ quy định chi tiết Điều này.'), '')

    def test_a_piece_across_articles_gets_the_number_before_each_name(self):
        source = (SOURCE / LAW).with_suffix('.txt').read_text(encoding='utf-8').splitlines()
        at = next(at for at, line in enumerate(source) if line.startswith('Điều 53.'))
        name = source[at].partition('.')[2].strip()
        text = with_headings(LAW, '\n'.join([source[at - 1], name, source[at + 1]]))
        self.assertEqual(text.splitlines()[1], f'Điều 53. {name}')
        self.assertEqual(with_headings('Luật-41-2024-QH15.docx', name), name)

    def test_other_documents_are_untouched(self):
        self.assertEqual(article_of('Luật-41-2024-QH15.docx', '1. Người lao động'), '')


if __name__ == '__main__':
    unittest.main()
