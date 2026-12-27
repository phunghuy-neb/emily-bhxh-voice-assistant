"""Trợ cấp thôi việc, trợ cấp mất việc làm thuộc Bộ luật Lao động: chuyển hướng ở tầng 1, không sinh lời đáp."""
import unittest

from answer_flow import wrap_answerer
from conversation_memory import ConversationMemory
from intents import match_intent
from refusal import is_refusal

SM01 = 'Công ty cho tôi nghỉ việc sau 6 năm làm, trợ cấp thôi việc theo Bộ luật Lao động được mấy tháng lương?'


class LaborAllowanceRedirect(unittest.TestCase):
    def test_severance_question_is_redirected_with_unemployment_deduction(self):
        reply = match_intent(SM01)
        self.assertIsNotNone(reply)
        self.assertIn('khoản 2 Điều 46', reply)
        self.assertIn('thời gian đã đóng bảo hiểm thất nghiệp không được tính', reply)
        self.assertTrue(is_refusal(reply))
        self.assertNotIn('?', reply)

    def test_job_loss_allowance_is_redirected_too(self):
        self.assertIn('khoản 2 Điều 47', match_intent('Bị mất việc do công ty cơ cấu lại thì trợ cấp mất việc làm tính sao?'))

    def test_question_without_accents(self):
        self.assertIsNotNone(match_intent('tro cap thoi viec duoc may thang luong'))

    def test_insurance_question_about_severance_still_goes_to_rag(self):
        for question in ('Đã nhận trợ cấp thôi việc thì có được hưởng trợ cấp thất nghiệp không?',
                         'Nhận trợ cấp thôi việc rồi có rút BHXH một lần được không?',
                         'Trợ cấp thôi việc có phải đóng bảo hiểm xã hội không?',
                         'Đủ điều kiện lương hưu thì còn được trợ cấp thôi việc không?'):
            with self.subTest(question=question):
                self.assertIsNone(match_intent(question))

    def test_leaving_job_without_allowance_word_still_goes_to_rag(self):
        for question in ('Tôi đã thôi việc trước lúc sinh con, có mất quyền hưởng thai sản không?',
                         'Nghỉ việc bao lâu thì được rút bảo hiểm xã hội một lần?'):
            with self.subTest(question=question):
                self.assertIsNone(match_intent(question))

    def test_colloquial_job_loss_benefit_goes_to_rag(self):
        # "Trợ cấp mất việc" nói tắt thường là trợ cấp thất nghiệp; chỉ thuật ngữ luật "trợ cấp mất việc làm" mới chuyển.
        for question in ('Tôi nghỉ việc rồi, xin trợ cấp mất việc ở đâu?',
                         'Bị công ty cho nghỉ thì có trợ cấp mất việc không?'):
            with self.subTest(question=question):
                self.assertIsNone(match_intent(question))

    def test_redirect_ends_without_an_offer(self):
        # Chốt 23/12: Emily không mời hỏi thêm nữa.
        asked = []
        answer = wrap_answerer(lambda question, session: asked.append(question) or 'Đáp.', memory=ConversationMemory())
        said = answer(SM01, 's')
        self.assertIn('khoản 2 Điều 46', said)
        self.assertNotIn('?', said)
        self.assertEqual(asked, [])

    def test_a_question_with_its_own_numbers_is_worked_out(self):
        # Vòng 10 (24/12): đã kể đủ số ở lượt trước mà câu cộng tổng vẫn nhận lời soạn sẵn.
        asked, memory = [], ConversationMemory()
        answer = wrap_answerer(lambda question, session: asked.append(question) or 'Đáp.', memory=memory)
        memory.add('s', 'Em làm 72 tháng, 48 tháng đóng bảo hiểm thất nghiệp, bình quân 16,8 triệu, hết hạn hợp đồng.', 'Vâng.')
        self.assertEqual(answer('Vậy trợ cấp thôi việc là bao nhiêu?', 's'), 'Đáp.')
        self.assertEqual(answer('Công ty chưa trả 4 giờ làm thêm, 12 giờ đêm và trợ cấp thôi việc, cộng lại bao nhiêu?', 'khac'), 'Đáp.')


if __name__ == '__main__':
    unittest.main()
