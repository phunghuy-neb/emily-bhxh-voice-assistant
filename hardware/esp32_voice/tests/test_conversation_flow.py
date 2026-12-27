"""Cả luồng trả lời với Gemini giả: hiểu câu, tính, nói lại, tra luật, nhớ lời (23/12)."""
import json
import unittest
from question_text import clean_question
from datetime import date
from types import SimpleNamespace

from adaptive_prompt import FEW_SHOT_EXAMPLES, HEARD_RULE, SYSTEM_PROMPT, prompts_for_mode
from adaptive_rag import UNREAD_TEXT, AdaptiveRAG, said_by_fact
from refusal import REFUSAL_TEXT
from tests.test_adaptive_rag import FakeGenerator, FakePost, FakePre, FakeRetriever, fake_thinking

ERROR = 'Xin lỗi, hệ thống đang gặp sự cố khi tạo câu trả lời. Vui lòng thử lại sau.'


def read(kind='hoi', topic='khac', question='', sum='', asks=(), person='bạn', **facts):
    return {'loai': kind, 'chu_de': topic, 'xay_ra': '', 'cau_hoi_doc_lap': question, 'truy_van': [], 'bai_tinh': sum,
            'y_hoi': list(asks), 'nguoi': person, 'du_kien': facts}


class FlowTests(unittest.TestCase):
    def setUp(self):
        self.replies, self.asked = [], []
        state = {'level': None, 'levels': []}
        self.generator = FakeGenerator(state)
        self.generator.stream = self._stream
        self.said = []
        llm = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=self._read)))
        self.retriever = FakeRetriever()
        self.engine = AdaptiveRAG(FakePre(), self.retriever, FakePost(), self.generator, lambda **_: 'assembled',
                                  lambda level: fake_thinking(state, level), llm=llm, today=lambda: date(2026, 12, 23))
        self.engine.calc_mode = 'legacy'

    def _read(self, messages, **_):
        self.asked.append(json.loads(messages[1]['content']))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(reply, ensure_ascii=False)))])

    def _stream(self, given):
        self.given = given
        yield self.said.pop(0)

    def ask(self, question, understood, *said):
        self.replies, self.said = [understood], list(said)
        return self.engine.answer(question, 'a')

    PENSION = ('tôi nữ đóng 25 năm bình quân 8 triệu hưu nhiêu',
               read(topic='huu_tri', question='Tôi là nữ, đóng 25 năm, lương bình quân 8 triệu đồng. Lương hưu bao nhiêu?',
                    sum='luong_huu', asks=['tien'], gioi='nữ', dong_thang=300, luong=8_000_000))

    def test_small_talk_does_not_search(self):
        self.assertIn('Emily', self.ask('alo có ai không', read('chao')))
        self.assertTrue(self.ask('trả lời dở quá', read('che')).startswith('Xin lỗi'))
        self.assertFalse(hasattr(self.retriever, 'top_k'))

    def test_worked_out_result_may_be_said_in_other_words(self):
        said = ('Bạn được 5.200.000 đồng mỗi tháng, bằng 65% lương bình quân, khi đủ tuổi nghỉ hưu. Theo khoản 1 Điều 66 Luật Bảo hiểm '
                'xã hội số 41/2024/QH15, 15 năm đầu là 45% và 10 năm sau thêm 20%. Bạn sinh năm nào vậy?')
        self.assertEqual(self.ask(*self.PENSION, said), said)

    def test_changed_or_extra_numbers_fall_back_to_the_worked_out_text(self):
        for said in ('Bạn được 5.500.000 đồng mỗi tháng. Bạn sinh năm nào?', 'Bạn được 5.200.000 đồng.', REFUSAL_TEXT, ERROR):
            with self.subTest(said=said):
                self.setUp()
                answer = self.ask(*self.PENSION, said)
                self.assertTrue(answer.startswith('Bạn được 5.200.000 đồng mỗi tháng, bằng 65%'), answer)

    def test_another_matter_of_the_same_topic_goes_to_the_law(self):
        said = 'Bạn được thêm 1 tháng lương bình quân. Theo khoản 1 Điều 68 Luật Bảo hiểm xã hội số 41/2024/QH15, mỗi năm đóng thừa được 0,5 tháng.'
        self.engine.assemble_context = lambda **_: 'Mỗi năm đóng cao hơn được tính bằng 0,5 tháng lương, 2 năm là 1 tháng.'
        answer = self.ask('nữ đóng 32 năm được thêm mấy tháng lương', read(
            topic='huu_tri', question='Tôi là nữ, đóng 32 năm. Được trợ cấp thêm mấy tháng lương khi nghỉ hưu?', gioi='nữ', dong_thang=384), said)
        self.assertEqual(answer, said)

    def test_whole_conversation_reaches_the_reader(self):
        self.ask(*self.PENSION, REFUSAL_TEXT)
        for at in range(6):
            self.ask('ok', read('cam_on'))
        self.ask('chồng tôi thì sao', read('chao'))
        self.assertEqual(self.asked[-1]['lich_su'][0]['nguoi_hoi'], clean_question(self.PENSION[0]))

    def test_question_is_remembered_even_when_refused(self):
        self.ask('tôi nam đóng 18 năm, cho hỏi chuyện lạ', read(question='Tôi là nam, đóng 18 năm. Chuyện lạ thì sao?'), REFUSAL_TEXT, REFUSAL_TEXT)
        self.assertEqual(self.engine.memory.told('a')[0][0], 'tôi nam đóng 18 năm, cho hỏi chuyện lạ')

    def test_number_without_a_source_is_not_said(self):
        said = 'Bạn nộp hồ sơ ở công ty. Bạn được thêm 7.654.321 đồng nữa.'
        self.assertEqual(self.ask('nộp hồ sơ ốm ở đâu', read(topic='om_dau', question='Nộp hồ sơ ốm đau ở đâu?'), said), 'Bạn nộp hồ sơ ở công ty, theo khoản 1 Điều 48 Luật Bảo hiểm xã hội số 41/2024/QH15.')

    def test_gemini_down_still_gives_the_computed_result(self):
        answer = self.ask('tôi là nam đóng 28 năm thì lương hưu bao nhiêu phần trăm', TimeoutError(), ERROR, ERROR)
        self.assertIn('61%', answer)
        self.assertIn('Điều 66', answer)

    def test_result_of_a_fact(self):
        self.assertEqual(said_by_fact(['Không có căn cứ.', 'Theo khoản 1 Điều 66 Luật A số 1/2024/QH15, x. Như vậy, bạn được 45%.']),
                         'Bạn được 45%. Căn cứ là khoản 1 Điều 66 Luật A số 1/2024/QH15.')
        self.assertEqual(said_by_fact([]), '')

    def test_facts_of_the_last_turn_are_handed_over(self):
        self.ask(*self.PENSION, 'x')
        self.ask('cảm ơn nha', read('cam_on'))
        self.ask('à 26 năm mới đúng', read(topic='huu_tri', question='Tôi là nữ, đóng 26 năm. Lương hưu bao nhiêu?', sum='luong_huu', asks=['tien'],
                                         gioi='nữ', dong_thang=312, luong=8_000_000), 'x')
        self.assertEqual(self.asked[-1]['cac_ho_so'][0]['du_kien'], {'gioi': 'nữ', 'dong_thang': 300, 'luong': 8_000_000})

    def test_a_missed_question_is_not_guessed_in_the_middle_of_a_case(self):
        # 23/12: Gemini quá tải, đường dự phòng đoán "tháng 1 đến tháng 6 được tính là nửa năm" thay vì xét điều kiện.
        self.ask(*self.PENSION, 'x')
        down = RuntimeError('503')
        self.replies, self.said = [down] * 4, ['đoán bừa']
        answer = self.engine.answer('thế đóng thêm 2 năm thì sao', 'a')
        self.assertEqual(answer, UNREAD_TEXT)
        # Đọc lại được ở lần sau thì trả lời bình thường, và dữ kiện cũ vẫn còn.
        self.replies, self.said = [down, down, self.PENSION[1]], ['x']
        self.assertTrue(self.engine.answer('hưu của tôi bao nhiêu', 'a').startswith('Bạn được 5.200.000 đồng'))
        self.assertEqual(self.asked[-1]['cac_ho_so'][0]['du_kien']['dong_thang'], 300)

    def test_a_new_talk_starts_without_old_facts(self):
        self.ask(*self.PENSION, 'x')
        self.engine.memory.replace('a', [])
        self.ask('thai sản được mấy tháng', read(topic='thai_san', question='Thai sản được mấy tháng?', sum='thai_san', asks=['thoi_gian']), 'x', 'x')
        self.assertNotIn('cac_ho_so', self.asked[-1])


class PromptTests(unittest.TestCase):
    def test_one_short_set_of_rules(self):
        # Trước 23/12 lời dặn dài gần 5.900 từ vì mỗi lần sửa chỉ thêm. Muốn thêm quy tắc mới thì phải bỏ hoặc thay quy tắc cũ.
        words = len(' '.join([SYSTEM_PROMPT, HEARD_RULE, *(item['content'] for item in FEW_SHOT_EXAMPLES)]).split())
        self.assertLess(words, 1000)

    def test_examples_follow_the_answer_shape(self):
        for item in FEW_SHOT_EXAMPLES[1::2]:
            answer = item['content']
            self.assertNotIn('Điều', answer.split('. ')[0])
            self.assertRegex(answer, r'số \d+/20\d\d/')
            self.assertLessEqual(len(answer.split()), 80)
            self.assertNotRegex(answer, 'Như vậy|muốn biết thêm')

    def test_off_mode_says_nothing_about_worked_out_facts(self):
        self.assertNotIn('tính sẵn', prompts_for_mode('off')[0].lower())
        self.assertEqual(prompts_for_mode('on'), prompts_for_mode('legacy'))


if __name__ == '__main__':
    unittest.main()
