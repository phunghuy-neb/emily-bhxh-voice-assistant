"""Những câu đời thường mà Gemini lúc đúng lúc sai, hoặc hết lượt gọi thì chỉ còn câu xin lỗi (bộ 93 câu, 23/12)."""
import re
import unittest
from datetime import date

from adaptive_prompt import reader_wording
from adaptive_rag import AdaptiveRAG, drop_fact_label, one_paragraph
from question_text import plain_wording


def facts(question):
    engine = AdaptiveRAG(None, None, None, None, None, None)
    engine.today = lambda: date(2026, 12, 23)
    return engine._facts(question)


class EverydayFactsTest(unittest.TestCase):

    def test_sick_note_with_pay_gives_the_money(self):
        question = 'tôi nghỉ ốm từ thứ hai đến thứ sáu, lương đóng 8 triệu thì được mấy ngày và bao nhiêu tiền'
        self.assertIn('1.250.000 đồng', ' '.join(facts(question)))

    def test_early_retirement_cites_the_early_rule_first(self):
        text = facts('tôi 54 tuổi đóng 20 năm, trong đó 16 năm làm việc độc hại thì được về hưu chưa')[0]
        self.assertTrue(text.startswith('Theo khoản 3 Điều 169'), text[:90])

    def test_internal_label_never_reaches_the_listener(self):
        said_aloud = drop_fact_label('Bạn được khoảng 35.000.000 đồng. Dữ kiện tính sẵn cho thấy 3 năm 5 tháng đóng từ năm 2021 với mức bình quân 5.000.000 đồng cho ra kết quả này.')
        self.assertNotIn('ữ kiện tính sẵn', said_aloud)
        self.assertNotIn('ài liệu được cung cấp', reader_wording('Theo các tài liệu được cung cấp, không có quy định nào yêu cầu nộp phí.'))

    def test_sentences_are_kept_apart(self):
        self.assertEqual(one_paragraph('bằng hai tháng tiền lương.3 năm 5 tháng tính là 3,5 năm, được 9.500.000 đồng.'),
                         'bằng hai tháng tiền lương. 3 năm 5 tháng tính là 3,5 năm, được 9.500.000 đồng.')

    def test_basic_rule_steps_aside_when_the_case_is_computed(self):
        for question in ('tôi 54 tuổi đóng 20 năm, trong đó 16 năm làm việc độc hại thì được về hưu chưa', 'vợ tôi đẻ mổ thì tôi được nghỉ mấy ngày',
                         'tôi đóng thất nghiệp 75 tháng, lương 12 triệu thì lãnh tổng cộng bao nhiêu'):
            self.assertFalse(any('đóng từ đủ 15 năm và đủ tuổi nghỉ hưu thì có lương hưu' in fact or 'sinh con đầu lòng được nghỉ' in fact
                                 for fact in facts(question)), question)
        self.assertEqual(facts('thời tiết hôm nay thế nào'), [])

    def test_sentences_stay_short_enough_to_hear(self):
        for question in ('giấy nghỉ ốm của tôi từ thứ sáu tuần này đến thứ năm tuần sau thì được trả mấy ngày', 'đang xin nghỉ không lương mà bị ốm thì có được tiền ốm đau không',
                         'tôi đóng thất nghiệp 166 tháng, đã lãnh 12 tháng rồi thì 22 tháng dư có được để dành không',
                         'đang có thẻ hộ gia đình mà được hưởng thất nghiệp thì thẻ cũ có dùng nữa không, tiền đóng có được trả lại không',
                         'tôi có hợp đồng 5 tháng năm 2024 rồi nghỉ, năm nay đóng 9 tháng thì cộng lại có được thất nghiệp không',
                         'đi làm về bị xe đụng có được tính là tai nạn lao động không', 'nằm viện thì cần giấy gì để lấy tiền ốm',
                         'muốn làm thất nghiệp thì nộp hồ sơ ở đâu', 'thử việc hai tháng có phải đóng bảo hiểm không', 'đẻ con đầu lòng thì được nghỉ mấy tháng',
                         'tôi tự lên bệnh viện trung ương nằm viện hết 20 triệu, thẻ 80 phần trăm thì bảo hiểm trả bao nhiêu',
                         'nữ đóng 33 năm về hưu đúng tuổi, bình quân 10 triệu thì được thêm một lần bao nhiêu',
                         'tôi nghỉ việc có 40 tháng đóng thất nghiệp thì được mấy tháng, còn dư mấy tháng',
                         'con tôi 4 tuổi có phải mua thẻ bảo hiểm y tế không', 'tôi nghỉ làm rồi có tự đóng bảo hiểm tiếp được không',
                         'hai vợ chồng tạm trú chung một nhà ở Hà Nội mua bảo hiểm y tế thì người thứ hai có được giảm không'):
            given = facts(question)
            self.assertTrue(given, question)
            for sentence in re.split(r'(?<=[.?!])\s+', ' '.join(given)):
                with self.subTest(question=question[:40]):
                    self.assertLessEqual(len(sentence.split()), 40, sentence)


if __name__ == '__main__':
    unittest.main()
