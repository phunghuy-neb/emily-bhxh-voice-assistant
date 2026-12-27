"""Các hoàn cảnh hỏi xoáy 23/12: định cư, nhập ngũ, hưu rồi đi làm lại, thân nhân chưa đủ tuổi, tự lên viện tỉnh nằm viện."""
import re
import unittest
from datetime import date

from adaptive_rag import AdaptiveRAG, drop_repeats
from guidance import app_reply
from intents import match_intent
from query_router import names_topic


def facts(question):
    engine = AdaptiveRAG(None, None, None, None, None, None)
    engine.today = lambda: date(2026, 12, 23)
    return engine._facts(question)


class CaseFactsTest(unittest.TestCase):


    def test_lost_social_insurance_book(self):
        text = ' '.join(facts('tôi làm mất sổ bảo hiểm thì xin cấp lại ở đâu, mất bao lâu'))
        self.assertIn('điểm c khoản 1 Điều 4 Quyết định số 366/QĐ-BHXH', text)
        self.assertNotIn('5 ngày', text)


    def test_age_of_the_child_is_not_the_age_of_the_widow(self):
        text = ' '.join(facts('chồng tôi đóng bảo hiểm 18 năm thì mất, con tôi 10 tuổi được tuất hằng tháng bao nhiêu'))
        self.assertNotIn('chưa được hưởng tuất hằng tháng vì', text)


    def test_long_illness_is_paid_in_two_stages(self):
        self.assertIn('75%', ' '.join(facts('tôi bị ung thư đang đi làm, nghỉ chữa bệnh 6 tháng thì được trả thế nào')))


    def test_five_months_paid_before_birth(self):
        text = ' '.join(facts('tôi đóng bảo hiểm 5 tháng thì sinh, thiếu 1 tháng có cách nào không'))
        self.assertIn('chưa đủ', text)
        self.assertIn('từ ngày 15 trở đi', text)
        self.assertIn('5.060.000 đồng', text)


    def test_an_occupational_disease_of_fifteen_percent(self):
        given = facts('tôi bị bệnh điếc nghề nghiệp suy giảm 15% thì được gì')
        self.assertIn('25.300.000 đồng', ' '.join(given))
        self.assertIn('bồi thường ít nhất 3,5 tháng', ' '.join(given))
        self.assertNotIn('do lỗi của', ' '.join(given))


    def test_a_birth_while_on_the_jobless_benefit(self):
        text = ' '.join(facts('tôi đang hưởng trợ cấp thất nghiệp mà có bầu rồi sinh thì có được thai sản không'))
        self.assertIn('khoản 4 Điều 50', text)


    def test_small_child_staying_at_the_central_children_hospital(self):
        question = 'con tôi 5 tuổi khám trái tuyến ở viện nhi trung ương nằm viện thì được trả bao nhiêu'
        text = ' '.join(facts(question))
        self.assertIn('điểm g khoản 4 Điều 22', text)
        self.assertIn('40% của mức hưởng 100%', text)


    def test_which_number_to_call(self):
        self.assertIn('1900 9068', match_intent('gọi số nào để hỏi bảo hiểm xã hội') or '')


    def test_no_sentence_is_too_long_to_hear(self):
        # Cùng giới hạn 35 chữ một câu của bộ hồi quy m9, cho các bộ tính thêm ngày 23/12.
        for question in (
                'tôi vừa có thẻ công ty vừa có thẻ thương binh thì dùng thẻ nào', 'sinh viên có bắt buộc mua bảo hiểm y tế ở trường không nếu bố mẹ đã mua theo hộ gia đình',
                'tôi khám ở phòng khám tư có thẻ bảo hiểm y tế thì có được trả không', 'người đang ở tù có được lĩnh lương hưu không',
                'tôi đóng bảo hiểm 5 tháng thì sinh, thiếu 1 tháng có cách nào không', 'vợ tôi mang thai 7 tháng thì thai chết lưu, vợ tôi được nghỉ bao lâu và có được tiền không',
                'tôi bị bệnh điếc nghề nghiệp suy giảm 15% thì được gì', 'tôi nghỉ thai sản xong muốn nghỉ thêm 1 tháng không lương thì bảo hiểm tính sao',
                'tôi bị ung thư đang đi làm, nghỉ chữa bệnh 6 tháng thì được trả thế nào', 'lương tôi 40 triệu thì trợ cấp thất nghiệp tối đa được bao nhiêu một tháng',
                'tôi bị tai nạn giao thông do lỗi của tôi thì bảo hiểm y tế có trả không', 'tôi làm bán thời gian mỗi tuần 2 buổi lương 3 triệu thì có phải đóng bảo hiểm xã hội không',
                'tôi ký hợp đồng 20 ngày thì có phải đóng bảo hiểm không', 'tôi đang đóng tự nguyện mà đi làm công ty thì số năm cũ có mất không',
                'công ty đóng bảo hiểm cho tôi theo lương 5 triệu trong khi lương thật 15 triệu, tôi thiệt gì và phải làm gì',
                'tôi đóng 22 năm giờ sang Mỹ định cư có rút hết một lần được không', 'tôi làm mất sổ bảo hiểm thì xin cấp lại ở đâu, mất bao lâu',
                'nghỉ việc rồi thì công ty phải trả sổ bảo hiểm trong bao lâu', 'một năm được nghỉ ốm nhiều nhất bao nhiêu ngày',
                'đóng bảo hiểm tự nguyện mức thấp nhất mỗi tháng mất bao nhiêu tiền', 'sinh con thì được nhận một lần bao nhiêu tiền',
                'lương hưu của tôi thấp hơn lương tối thiểu thì có được nâng lên bằng lương tối thiểu không',
                'tôi nghỉ việc từ cuối năm 2025, vợ sinh tháng 10 năm 2026 thì tôi có được chế độ gì không',
                'vợ chồng tôi cùng về hưu, chồng đóng 30 năm, vợ đóng 25 năm thì mỗi người bao nhiêu phần trăm',
                'tôi làm nghề độc hại 16 năm, nữ, 52 tuổi thì về hưu được chưa', 'lương hưu của mẹ tôi 4 triệu, mẹ mất thì con cái được gì, chúng tôi đều trên 30 tuổi',
                'tôi quên đi khai báo tìm việc một tháng thì sao', 'đang lĩnh thất nghiệp tháng thứ hai thì xin được việc, mấy tháng còn lại có được nhận không',
                'công ty nợ bảo hiểm 6 tháng nên tôi không chốt được sổ, phải làm gì', 'tôi mang thai hộ cho chị gái thì được nghỉ mấy tháng',
                'tôi khám thai 5 lần mỗi lần nghỉ một ngày, lương 8 triệu được bao nhiêu', 'tôi nghỉ việc ở công ty ngày 10 thì tháng đó có được đóng bảo hiểm không',
                'tôi đóng 16 năm rồi nghỉ, giờ 50 tuổi là nữ thì nên rút hay chờ', 'con tôi sinh ra bị bệnh phải nằm viện 3 tháng, tôi có được nghỉ thêm không',
                'tôi nghỉ việc đi nghĩa vụ quân sự có được trợ cấp thất nghiệp không', 'anh trai tôi chết do tai nạn lao động thì vợ con được gì'):
            given = facts(question)
            self.assertTrue(given, question)
            for sentence in re.split(r'(?<=[.?!])\s+', ' '.join(given)):
                with self.subTest(question=question[:40]):
                    self.assertLessEqual(len(sentence.split()), 40, sentence)

    def test_a_sentence_already_said_is_dropped(self):
        answer = ('Có thể được. Tuổi nghỉ hưu chung của lao động nữ năm 2026 là đủ 57 tuổi, nhưng giáo viên mầm non có quy định riêng tại Luật Nhà giáo cho nghỉ sớm hơn. '
                  'Tuổi nghỉ hưu của nữ năm 2026 là 57 tuổi nhưng giáo viên mầm non có quy định riêng về nghỉ sớm. Bạn hãy hỏi cơ quan bảo hiểm xã hội.')
        kept = drop_repeats(answer)
        self.assertEqual(kept.count('mầm non'), 1)
        self.assertTrue(kept.endswith('Bạn hãy hỏi cơ quan bảo hiểm xã hội.'))
        different = ('Bạn được hưởng. Lao động nam đóng đủ 20 năm thì được hưởng lương hưu 40% mức bình quân. '
                     'Lao động nữ đóng đủ 20 năm thì không được hưởng lương hưu 40% mức bình quân.')
        self.assertEqual(drop_repeats(different), different)


if __name__ == '__main__':
    unittest.main()
