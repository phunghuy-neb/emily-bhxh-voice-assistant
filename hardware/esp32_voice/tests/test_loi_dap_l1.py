"""Lời đáp thật ngày 23/12 (lượt đo l1): Gemini tự trừ tuổi, tự cộng tiền khi bộ tính không có kết quả."""
import unittest
from datetime import date

import adaptive_rag
from adaptive_rag import AdaptiveRAG
from question_text import clean_question
from retirement_age import asks_when

TODAY = date(2026, 12, 23)
RULE = 'Theo khoản 2 Điều 169 Bộ luật Lao động số 45/2019/QH14, '


def facts(question):
    engine = AdaptiveRAG(None, None, None, None, None, None, today=lambda: TODAY)
    return engine._facts(clean_question(question, today=TODAY))


class CoupleTests(unittest.TestCase):

    def test_two_ages_of_one_person_or_unclear_sex(self):
        for question in ('tôi nam 58 tuổi, nghỉ hưu năm 60 tuổi được không', 'tôi 58 tuổi và bạn tôi 54 tuổi bao giờ được nghỉ hưu'):
            with self.subTest(question):
                self.assertNotRegex(' '.join(facts(question)), r'[Ll]ao động nữ 54 tuổi đủ|[Ll]ao động nam 60 tuổi đủ')


if __name__ == '__main__':
    unittest.main()
