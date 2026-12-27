"""Lượt đo t1 ngày 23/12: lượt đầu chỉ kể hoàn cảnh rồi mới hỏi, "đóng thêm" dựa vào lượt trước, tiền sinh con cả đợt."""
import unittest
from datetime import date

from adaptive_prompt import reader_wording
import adaptive_rag
from adaptive_rag import AdaptiveRAG
from question_text import clean_question

TODAY = date(2026, 12, 23)


def facts(question):
    return AdaptiveRAG(None, None, None, None, None, None, today=lambda: TODAY)._facts(clean_question(question, today=TODAY))


class BirthMoneyTests(unittest.TestCase):

    def test_too_few_months_gets_no_amount(self):
        self.assertNotIn('59.060.000', ' '.join(facts('em đóng bảo hiểm 4 tháng thì sinh con, lương 9 triệu, được bao nhiêu tiền cả đợt')))

    def test_year_of_birth_is_not_a_birth(self):
        self.assertNotIn('59.060.000', ' '.join(facts('tôi sinh năm 1970, lương 9 triệu, nghỉ hưu được bao nhiêu tiền')))


class SpellingTests(unittest.TestCase):
    def test_fourth_person(self):
        self.assertEqual(reader_wording('Người thứ tứ đóng bằng 50%.'), 'Người thứ tư đóng bằng 50%.')


if __name__ == '__main__':
    unittest.main()
