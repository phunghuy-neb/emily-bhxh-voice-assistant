"""Chỉ biết tuổi thì năm nghỉ hưu tùy tháng sinh; mức đóng BHYT hộ gia đình; cấp cứu ngoài nơi đăng ký (bộ đề 120 câu, d4)."""
import unittest
from datetime import date

from adaptive_rag import AdaptiveRAG
from question_text import clean_question
from retirement_age import _reach

TODAY = date(2026, 12, 23)


def facts(question):
    engine = AdaptiveRAG(None, None, None, None, None, None, today=lambda: TODAY)
    return engine._facts(clean_question(question, today=TODAY))


class RetirementByAgeTests(unittest.TestCase):
    def test_year_depends_on_the_birth_month(self):
        # Nữ sinh 1970: sinh tháng 1 đủ 57 tuổi 4 tháng vào 5/2027; sinh tháng 12 đủ 57 tuổi 8 tháng vào 8/2028.
        self.assertEqual(_reach('nu', 1, 1970)[0], 2027)
        self.assertEqual(_reach('nu', 12, 1970)[0], 2028)
        said = ' '.join(facts('Tôi là nữ 56 tuổi, đã đóng bảo hiểm xã hội 16 năm, tôi có được hưởng lương hưu không?'))
        self.assertIn('vào năm 2027 hoặc năm 2028, tùy tháng sinh, khi đủ 57 tuổi 4 tháng đến 57 tuổi 8 tháng', said)

    def test_same_year_for_every_month_stays_one_year(self):
        self.assertIn('vào khoảng năm 2043, khi đủ 62 tuổi', ' '.join(facts('tôi nam 45 tuổi bao giờ được nghỉ hưu')))

    def test_turning_the_right_age_this_year_or_next(self):
        # Nam sinh 1965: tháng 1–6 đủ 61 tuổi 6 tháng trong năm 2026; từ tháng 7 là 61 tuổi 9 tháng, năm 2027.
        said = ' '.join(facts('Tôi nam 61 tuổi năm 2026 đã nghỉ hưu được chưa?'))
        self.assertIn('điều kiện lao động bình thường khi tròn 61 tuổi 6 tháng', said)
        self.assertIn('sinh từ tháng 1 đến tháng 6/1965', said)
        self.assertIn('đến năm 2027, khi tròn 61 tuổi 9 tháng', said)


class HouseholdInsuranceTests(unittest.TestCase):


    def test_other_household_questions_are_left_alone(self):
        for question in ('hộ gia đình cận nghèo được hỗ trợ đóng bảo hiểm y tế bao nhiêu phần trăm',
                         'tham gia bảo hiểm y tế hộ gia đình đi khám được trả bao nhiêu phần trăm',
                         'thủ tục đăng ký bảo hiểm y tế hộ gia đình cần giấy tờ gì',
                         'học sinh đã có thẻ ở trường thì có phải đóng bảo hiểm y tế hộ gia đình không'):
            with self.subTest(question):
                self.assertNotIn('người thứ hai đóng 70%', ' '.join(facts(question)))


class EmergencyTests(unittest.TestCase):


    def test_said_not_to_be_an_emergency(self):
        for said in ('không cấp cứu', 'không phải cấp cứu', 'không thuộc trường hợp cấp cứu', 'chưa phải cấp cứu'):
            with self.subTest(said):
                self.assertNotIn('cấp cứu ở nơi khác vẫn', ' '.join(facts(
                    f'Em tự nhập viện nội trú ở bệnh viện tuyến trung ương, {said}, thì bảo hiểm y tế trả thế nào?')))
        self.assertIn('cấp cứu ở nơi khác vẫn', ' '.join(facts('không đúng tuyến nhưng cấp cứu thì bảo hiểm y tế trả thế nào')))

    def test_no_emergency_no_fact(self):
        self.assertNotIn('khoản 5 Điều 22', ' '.join(facts('khám bảo hiểm y tế đúng tuyến được trả bao nhiêu phần trăm')))


if __name__ == '__main__':
    unittest.main()
