"""Lượt đo p1 ngày 23/12: "hàng tháng" không được nhận ra, số tiền lạ ngoài dữ kiện, câu nối tiếp giữ mức lương cũ."""
import unittest
from datetime import date

import adaptive_rag
from adaptive_rag import AdaptiveRAG
from question_text import clean_question

TODAY = date(2026, 12, 23)


def facts(question):
    engine = AdaptiveRAG(None, None, None, None, None, None, today=lambda: TODAY)
    return engine._facts(clean_question(question, today=TODAY))


class SickChildTests(unittest.TestCase):

    def test_child_over_the_limit(self):
        said = ' '.join(facts('con 5 tuổi ốm nghỉ chăm con 18 ngày lương 8 triệu được bao nhiêu tiền'))
        self.assertIn('15 ngày một năm cho mỗi con từ đủ 03 tuổi đến dưới 07 tuổi', said)
        self.assertIn('3.750.000 đồng', said)  # 250.000 × 15 ngày
        self.assertNotIn('4.500.000 đồng', said)
        self.assertIn('không thuộc', ' '.join(facts('con 8 tuổi ốm nghỉ chăm con 3 ngày lương 8 triệu được bao nhiêu tiền')))


class PensionerSurvivorTests(unittest.TestCase):
    question = 'bố tôi mất, ông đang hưởng lương hưu 6 triệu được 3 năm, gia đình được gì'

    def test_years_paid_are_not_years_drawn(self):
        said = ' '.join(facts('bố tôi đang hưởng lương hưu 6 triệu thì mất, ông đóng bảo hiểm được 30 năm, gia đình được gì'))
        self.assertNotIn('Đã hưởng lương hưu 30 năm', said)
        self.assertNotIn('18.000.000 đồng', said)


if __name__ == '__main__':
    unittest.main()
