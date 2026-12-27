"""Câu trò chuyện quanh lời đáp: mới kể về mình, hỏi lại căn cứ vừa nghe (23/12)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from answer_flow import wrap_answerer
from conversation_memory import ConversationMemory


class TalkingAroundTheAnswerTests(unittest.TestCase):
    def setUp(self):
        self.memory, self.asked = ConversationMemory(), []

        def process(question, session):
            self.asked.append(question)
            answer = 'Bạn được hưởng mức 55%. Căn cứ là khoản 3 Điều 45 Luật Bảo hiểm xã hội số 41/2024/QH15.'
            self.memory.add(session, question, answer)
            return answer
        self.answer = wrap_answerer(process, memory=self.memory)

    def test_asking_which_law_reads_the_last_basis_again(self):
        self.answer('tôi bệnh dài ngày đóng 20 năm được bao nhiêu phần trăm', 'a')
        self.assertIn('khoản 3 Điều 45 Luật Bảo hiểm xã hội số 41/2024/QH15', self.answer('luật số mấy vậy', 'a'))
        self.assertEqual(len(self.asked), 1)

    def test_a_first_question_about_a_law_is_searched(self):
        self.answer('luật số mấy vậy', 'a')
        self.assertEqual(len(self.asked), 1)


if __name__ == '__main__':
    unittest.main()
