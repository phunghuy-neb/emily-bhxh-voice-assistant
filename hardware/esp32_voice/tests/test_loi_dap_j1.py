"""Lời đáp thật ngày 23/12 (lượt đo j1, k6): sai căn cứ của người được nghỉ hưu ngay, không nói thẳng "chưa đủ tuổi", nói lặp."""
import unittest
from datetime import date

import adaptive_rag
from adaptive_rag import AdaptiveRAG
from question_text import clean_question

TODAY = date(2026, 12, 23)


def facts(question):
    engine = AdaptiveRAG(None, None, None, None, None, None, today=lambda: TODAY)
    return engine._facts(clean_question(question, today=TODAY))


class MinerTests(unittest.TestCase):
    question = ('tôi là thợ lò than 48 tuổi làm hầm lò 16 năm, đóng 22 năm, suy giảm 65% sức lao động thì nghỉ hưu ngay được không')

    def test_enough_years_gives_a_verdict_without_the_sex(self):
        said = facts(self.question)
        self.assertEqual(len(said), 1)
        self.assertTrue(said[0].startswith('Theo điểm c khoản 1 Điều 65 '))
        self.assertIn('được nghỉ hưu ngay vì đã đóng 22 năm', said[0])

    def test_short_of_twenty_years_is_not_told_to_retire(self):
        self.assertNotIn('được nghỉ hưu ngay vì', ' '.join(facts(self.question.replace('22 năm', '18 năm'))))


if __name__ == '__main__':
    unittest.main()
