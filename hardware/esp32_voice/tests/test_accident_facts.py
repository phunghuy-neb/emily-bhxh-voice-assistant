"""Tai nạn lao động: quỹ trả gì, công ty trả gì (Điều 38, 39, 48, 49, 53, 54, 70 Luật An toàn, vệ sinh lao động). Số tính tay."""
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from adaptive_rag import AdaptiveRAG


class AccidentTests(unittest.TestCase):
    def setUp(self):
        self.engine = AdaptiveRAG(None, None, None, None, None, None)
        self.engine.today = lambda: date(2026, 12, 23)

    def told(self, question):
        return ' '.join(self.engine._facts(question))


    def test_what_the_company_adds(self):
        said = self.told('tôi bị tai nạn lao động suy giảm 40% thì được hưởng những gì')
        self.assertIn('bồi thường ít nhất 13,5 tháng tiền lương', said)
        self.assertIn('trợ cấp ít nhất 5,4 tháng', said)
        self.assertIn('ít nhất 1,5 tháng tiền lương', self.told('tai nạn lao động suy giảm 8% thì được hưởng gì'))
        self.assertIn('ít nhất 30 tháng tiền lương', self.told('tai nạn lao động suy giảm 85% thì được hưởng gì'))


    def test_who_pays_the_hospital(self):
        said = self.told('tôi bị tai nạn lao động suy giảm 40 phần trăm có được trợ cấp hằng tháng không, ai trả viện phí')
        self.assertIn('công ty trả viện phí từ lúc sơ cứu đến khi điều trị ổn định', said)
        self.assertIn('khoản 2 Điều 38', said)
        self.assertIn('1.214.400 đồng', said)

    def test_a_company_that_never_paid_insurance(self):
        said = self.told('công ty không đóng bảo hiểm cho tôi mà tôi bị tai nạn ở xưởng thì ai trả')
        self.assertIn('khoản 4 Điều 39', said)
        self.assertIn('công ty phải trả toàn bộ', said)

    def test_on_probation(self):
        said = self.told('Tôi thử việc 2 tháng theo hợp đồng thử việc riêng rồi bị tai nạn ở xưởng, ai trả tiền?')
        self.assertIn('khoản 2 Điều 70', said)
        self.assertIn('người thử việc bị tai nạn thì công ty chịu trách nhiệm như với người lao động chính thức', said)


    def test_recovery_leave_after_an_accident(self):
        said = self.told('tai nạn lao động suy giảm 40% đi làm lại còn yếu thì được nghỉ dưỡng sức mấy ngày, mỗi ngày bao nhiêu tiền')
        self.assertIn('tối đa 07 ngày', said)
        self.assertIn('759.000 đồng', said)

    def test_other_accidents_are_left_alone(self):
        for question in ('con tôi bị tai nạn xe máy vào viện được bảo hiểm y tế trả bao nhiêu', 'tôi bị ngã ở nhà gãy tay nghỉ 20 ngày được bao nhiêu tiền',
                         'tôi suy giảm 65% khả năng lao động đóng 21 năm thì lương hưu bao nhiêu phần trăm'):
            self.assertNotIn('Luật An toàn, vệ sinh lao động', self.told(question), question)


if __name__ == '__main__':
    unittest.main()
