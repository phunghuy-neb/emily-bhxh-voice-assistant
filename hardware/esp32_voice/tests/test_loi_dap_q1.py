"""Lượt đo q1 ngày 23/12: mất phép tính ở câu nối tiếp có chữ "lương", tuất một lần, tổng trợ cấp thất nghiệp."""
import unittest
from dataclasses import dataclass
from datetime import date
from types import SimpleNamespace

import adaptive_rag
from adaptive_rag import AdaptiveRAG
from context_select import drop_voluntary_twins
from question_text import clean_question

TODAY = date(2026, 12, 23)


@dataclass
class Found:
    context_string: str
    query: str = ''


def engine():
    return AdaptiveRAG(None, None, None, None, None, None, today=lambda: TODAY)


def facts(question):
    return engine()._facts(clean_question(question, today=TODAY))


class FollowUpFactTests(unittest.TestCase):
    rewritten = ('Với mức bình quân tiền lương làm căn cứ đóng bảo hiểm xã hội là 9 triệu đồng, lao động nữ đóng bảo hiểm xã hội 28 năm khi đủ tuổi '
                 'nghỉ hưu sẽ nhận được mức lương hưu hàng tháng là bao nhiêu tiền?')

    def test_salary_alone_does_not_hide_the_rewritten_question(self):
        found = engine()._add_facts(Found('luật'), [self.rewritten, 'lương bình quân 9 triệu thì nữ được bao nhiêu tiền'])
        self.assertIn('6.390.000 đồng', found.context_string)


class SurvivorTests(unittest.TestCase):

    def test_voluntary_lump_sum_article_is_a_twin(self):
        def chunk(chapter, title):
            return SimpleNamespace(source_file='Luật-41-2024-QH15.docx', chuong=chapter, dieu=title)
        both = [chunk('Chương V', 'Điều 89. Mức trợ cấp tuất một lần'), chunk('Chương VI', 'Điều 110. Trợ cấp tuất một lần')]
        self.assertEqual(drop_voluntary_twins(both, ['tuất một lần của người hưởng lương hưu']), both[:1])
        self.assertEqual(drop_voluntary_twins(both, ['đóng bảo hiểm xã hội tự nguyện']), both)


if __name__ == '__main__':
    unittest.main()
