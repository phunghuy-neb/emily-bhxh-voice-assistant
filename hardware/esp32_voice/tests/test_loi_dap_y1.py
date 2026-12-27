"""Câu gài bẫy 23/12: sa thải vẫn được trợ cấp thất nghiệp, viện trung ương, chậm đóng, hai công ty, bệnh dài ngày."""
import unittest
from datetime import date

from adaptive_rag import AdaptiveRAG
from question_text import clean_question

TODAY = date(2026, 12, 23)


def facts(question):
    return AdaptiveRAG(None, None, None, None, None, None, today=lambda: TODAY)._facts(clean_question(question, today=TODAY))


def given(question):
    return ' '.join(facts(question))


class DismissedTests(unittest.TestCase):
    question = 'Tôi bị sa thải vì trộm đồ công ty, đóng thất nghiệp 4 năm, có được trợ cấp thất nghiệp không?'


    def test_leaving_without_notice_is_still_denied(self):
        question = 'Tôi tự ý bỏ việc không báo trước rồi bị sa thải, đã đóng thất nghiệp 3 năm, có được trợ cấp thất nghiệp không?'
        self.assertNotIn('vẫn được hưởng trợ cấp thất nghiệp nếu', given(question))


class EmployerTests(unittest.TestCase):

    def test_two_employers(self):
        said = given('Tôi làm hai công ty cùng lúc thì bảo hiểm xã hội, y tế, tai nạn lao động đóng ở đâu?')
        for part in ('hợp đồng lao động giao kết đầu tiên', 'bảo hiểm y tế', 'từng hợp đồng', 'thất nghiệp'):
            self.assertIn(part, said)
        self.assertNotIn('giao kết đầu tiên', given('hai công ty sáp nhập thì mức đóng bảo hiểm có đổi không'))

    def test_deducted_but_not_paid_before_birth(self):
        said = given('Công ty vẫn trừ lương tôi đóng bảo hiểm nhưng 8 tháng nay không nộp, tôi sắp sinh thì có mất quyền lợi không?')
        for part in ('khoản 3 Điều 8', 'khoản 8 Điều 13', 'bồi thường', '4 tháng', '06 tháng'):
            self.assertIn(part, said)


class OtherTests(unittest.TestCase):


    def test_drunk_on_the_way_home(self):
        said = given('Tôi say rượu ngã xe trên đường đi làm về thì có được hưởng tai nạn lao động không?')
        for part in ('khoản 1 Điều 40', 'không nêu rượu, bia', 'tuyến đường', '5%'):
            self.assertIn(part, said)


class AskedAboutTheWifeTests(unittest.TestCase):
    """23/12 M04-3: "vợ tôi sinh đôi, lương 9 triệu thì nhận được bao nhiêu" là tiền của vợ, không phải ngày nghỉ của chồng."""
    def facts(self, question):
        from adaptive_rag import AdaptiveRAG
        return ' '.join(AdaptiveRAG(None, None, None, None, None, None)._facts(question))

    def test_wife_with_a_salary_is_the_one_paid(self):
        for question in ('vợ tôi sinh đôi, lương 9 triệu thì nhận được bao nhiêu tiền',
                         'vợ tôi đóng 5 năm, lương 9 triệu, sinh đôi thì vợ tôi nhận được bao nhiêu tiền'):
            with self.subTest(question=question):
                self.assertIn('73.120.000 đồng', self.facts(question))
                self.assertNotIn('người chồng', self.facts(question))

    def test_wife_with_one_child(self):
        # 6 tháng x 9 triệu + 2 x 2.530.000 đồng
        self.assertIn('59.060.000 đồng', self.facts('vợ tôi nếu chỉ sinh 1 con, đóng 5 năm, lương 9 triệu. Về chế độ thai sản, vợ tôi nhận được bao nhiêu tiền'))


    def test_husband_asking_for_himself_is_unchanged(self):
        for question in ('vợ tôi sinh đôi, tôi lương 9 triệu thì tôi nhận được bao nhiêu tiền', 'vợ tôi sinh đôi, lương tôi 9 triệu thì được bao nhiêu tiền'):
            with self.subTest(question=question):
                self.assertIn('3.750.000 đồng', self.facts(question))


if __name__ == '__main__':
    unittest.main()
