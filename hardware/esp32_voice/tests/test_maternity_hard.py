"""Câu khó về thai sản 23/12: vợ sinh đôi, tổng tiền khi sinh, vợ không đóng bảo hiểm (Điều 53, 58, 59)."""
import unittest

from maternity_facts import father_leave_fact, mother_leave_fact


class MaternityHardTests(unittest.TestCase):
    def test_wife_leave_months_is_the_mothers_question(self):
        question = 'vợ tôi sinh đôi thì được nghỉ thai sản mấy tháng và trợ cấp một lần bao nhiêu'
        self.assertIsNone(father_leave_fact(question))
        fact = mother_leave_fact(question)
        self.assertIn('7 tháng', fact)
        self.assertIn('10.120.000 đồng', fact)

    def test_husband_leave_stays_the_fathers_question(self):
        for question in ('vợ sinh đôi thì chồng được nghỉ mấy ngày', 'vợ tôi sinh con thì tôi được nghỉ bao lâu'):
            with self.subTest(question=question):
                self.assertIn('người chồng được nghỉ', father_leave_fact(question))
                self.assertIsNone(mother_leave_fact(question))

    def test_total_money_without_asking_months(self):
        question = 'bình quân lương 6 tháng trước khi nghỉ của tôi là 9 triệu, sinh một con thì được tất cả bao nhiêu tiền'
        fact = mother_leave_fact(question)
        self.assertIn('54.000.000 đồng', fact)
        self.assertIn('5.060.000 đồng', fact)
        self.assertIn('Tổng cộng là 59.060.000 đồng', fact)

    def test_uninsured_wife_gives_the_husband_the_lump_sum(self):
        question = 'vợ tôi không đi làm không đóng bảo hiểm, tôi có đóng 2 năm, vợ sinh con thì nhà tôi có được trợ cấp gì không'
        fact = father_leave_fact(question)
        self.assertIn('khoản 1 và khoản 4 Điều 58', fact)
        self.assertIn('5.060.000 đồng', fact.split('Như vậy,')[1])
        self.assertIn('người chồng', fact.split('Như vậy,')[1])

    def test_month_question_without_money_has_no_lump_sum(self):
        self.assertNotIn('Điều 58', mother_leave_fact('sinh con được nghỉ thai sản mấy tháng'))


if __name__ == '__main__':
    unittest.main()
