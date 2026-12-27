"""Bộ tính phải đến được lời đáp khi dữ kiện đã đủ, kể cả khi bước trích gắn nhãn câu hỏi quy tắc."""
import threading
import unittest
from contextlib import nullcontext
from datetime import date

from adaptive_rag import AdaptiveRAG
from conversation_memory import ConversationMemory
from tests.test_adaptive_rag import FakePre, FakeRetriever, FakePost, FakeGenerator
from tests.test_legal_calc_extract import FakeGemini
from tests.test_legal_calc_flow import QUESTION, SEX, YEAR, extraction


def planned(*facts, op='retirement_age', answer_type='quy_tac', target='schedule'):
    return {**extraction(*facts, op=op), 'dang_ket_qua': answer_type, 'muc_tieu': target}


class Engine:
    def __init__(self, llm, generator=None):
        self.llm = llm
        self.gen = generator or FakeGenerator({'level': 'low'}, ['Lao động nữ nghỉ hưu ở tuổi 99 theo Điều 999.'])
        self.engine = AdaptiveRAG(FakePre(), FakeRetriever(), FakePost(), self.gen,
                                  lambda **kw: 'văn bản tìm được, Điều 999', lambda level: nullcontext(),
                                  llm=llm, memory=ConversationMemory(), today=lambda: date(2026, 12, 10),
                                  calc_mode='on')

    def ask(self, question, session='a'):
        return self.engine.answer(question, session)


class RuleLabelTests(unittest.TestCase):
    def test_schedule_labelled_as_rule_still_uses_the_calculator(self):
        # Gemini gắn "quy_tac" cho câu tra lộ trình tuổi theo năm dù lời nhắc bảo dùng "ho_so"
        # (phát lại 75 câu công khai ngày 18/12/2026: H001).
        run = Engine(FakeGemini(planned(YEAR, SEX)))
        answer = run.ask(QUESTION)
        self.assertEqual(run.engine.calc_choice, ('calculator', 'verified'))
        self.assertIn('57 tuổi', answer)
        self.assertNotIn('99', answer)

    def test_rule_follow_up_without_stated_facts_does_not_repeat_the_previous_result(self):
        # H001 lượt hai: "Còn lao động nam thì sao?" được trích quy_tac/schedule nhưng không có dữ kiện,
        # hồ sơ lượt trước (nữ, năm 2026) không được dùng để trả lại kết quả của lao động nữ.
        llm = FakeGemini(planned(YEAR, SEX))
        run = Engine(llm)
        run.ask(QUESTION)
        llm.reply = planned()
        answer = run.ask('Còn lao động nam thì sao?')
        self.assertEqual(run.engine.calc_choice[0], 'legacy')
        self.assertNotIn('57 tuổi', answer)

    def test_profile_follow_up_without_facts_or_new_target_is_not_recomputed(self):
        # Cùng lỗi ở nhãn ho_so: tính lại hồ sơ cũ chỉ lặp kết quả lượt trước.
        llm = FakeGemini(planned(YEAR, SEX, answer_type='ho_so'))
        run = Engine(llm)
        run.ask(QUESTION)
        llm.reply = planned(answer_type='ho_so')
        answer = run.ask('Còn lao động nam thì sao?')
        self.assertEqual(run.engine.calc_choice[0], 'legacy')
        self.assertNotIn('57 tuổi', answer)

    def test_rule_follow_up_with_a_new_fact_uses_the_earlier_year(self):
        llm = FakeGemini(planned(YEAR, SEX))
        run = Engine(llm)
        run.ask(QUESTION)
        llm.reply = planned(('sex', 'male', 'lao động nam'))
        answer = run.ask('Còn lao động nam thì sao?')
        self.assertEqual(run.engine.calc_choice, ('calculator', 'verified'))
        self.assertIn('61 tuổi 6 tháng', answer)

    def test_general_rule_target_still_goes_to_legacy(self):
        run = Engine(FakeGemini(planned(YEAR, SEX, target='quy_dinh')))
        answer = run.ask(QUESTION)
        self.assertEqual(run.engine.calc_choice[0], 'legacy')
        self.assertIn('99', answer)

    def test_target_the_calculator_does_not_have_still_goes_to_legacy(self):
        # Mục tiêu "limit" không phải đầu ra của bộ tính tuổi nghỉ hưu.
        run = Engine(FakeGemini(planned(YEAR, SEX, target='limit')))
        run.ask(QUESTION)
        self.assertEqual(run.engine.calc_choice[0], 'legacy')


class CurrentRuleDateTests(unittest.TestCase):
    """Câu tính theo quy định hiện hành không nêu thời điểm thì lấy mốc là ngày hỏi."""

    def extract(self, question, reply):
        from legal_calc.extract import extract_turn
        return extract_turn(question, FakeGemini(reply), today=date(2026, 12, 10), history=[])

    def test_unemployment_rule_lookup_without_a_date_uses_today(self):
        # Phản hồi trích thật của S035 (18/12/2026).
        question = ('Tôi vừa nghỉ việc hợp pháp sau hợp đồng 24 tháng, đã đóng đủ BHTN và chưa có việc mới. '
                    'Tôi phải nộp hồ sơ hưởng trợ cấp trong bao lâu kể từ ngày nghỉ?')
        result = self.extract(question, planned(op='unemployment', target='filing_window'))
        self.assertEqual(result.status, 'ok')
        self.assertIn((3, 'tháng'), [(value.amount, value.unit) for value in result.result.values])

    def test_unemployment_rule_lookup_in_a_named_year_is_not_moved_to_today(self):
        result = self.extract('Năm 2020 thì phải nộp hồ sơ trợ cấp thất nghiệp trong bao lâu?',
                              planned(op='unemployment', target='filing_window'))
        self.assertEqual(result.status, 'need_input')
        self.assertEqual(result.state.missing_key, 'as_of')

    def test_monthly_contribution_without_a_period_asks_the_next_fact_not_the_month(self):
        # Phản hồi trích thật của NT014: chỉ có lương; trước đây bộ tính hỏi "thời điểm nào".
        reply = {**extraction(('insured_wage', 10_000_000, 'lương 10 triệu'), op='contributions'),
                 'dang_ket_qua': 'ho_so', 'muc_tieu': 'amount'}
        result = self.extract('lương 10 triệu thì mỗi tháng tôi bị trừ bao nhiêu tiền bảo hiểm xã hội', reply)
        self.assertEqual(result.status, 'need_input')
        self.assertNotEqual(result.state.missing_key, 'period')

    def test_arrears_keep_asking_for_the_month(self):
        reply = {**extraction(('kind', 'late_payment', 'chậm đóng'), op='contributions'),
                 'dang_ket_qua': 'ho_so', 'muc_tieu': 'amount'}
        result = self.extract('Công ty chậm đóng BHXH cho tôi thì phải nộp thêm bao nhiêu?', reply)
        self.assertEqual(result.status, 'need_input')
        self.assertEqual(result.state.missing_key, 'period')


class BlockingGemini(FakeGemini):
    """Chỉ trả lời khi lời đáp legacy đã bắt đầu sinh, tức hai việc chạy cùng lúc."""

    def __init__(self, reply, started):
        super().__init__(reply)
        self.started = started

    def generate_structured(self, **request):
        if not self.started.wait(1.0):
            raise TimeoutError('lượt trích chạy nối tiếp trước lời đáp legacy')
        return super().generate_structured(**request)


class SignallingGenerator(FakeGenerator):
    def __init__(self, started, tokens):
        super().__init__({'level': 'low'}, tokens)
        self.started = started

    def stream(self, post_result):
        self.started.set()
        yield from super().stream(post_result)


class ConcurrentExtractionTests(unittest.TestCase):
    def test_extraction_runs_while_the_legacy_answer_is_generated(self):
        started = threading.Event()
        generator = SignallingGenerator(started, ['Lao động nữ nghỉ hưu ở tuổi 99 theo Điều 999.'])
        run = Engine(BlockingGemini(extraction(YEAR, SEX), started), generator)
        answer = run.ask(QUESTION)
        self.assertEqual(run.engine.calc_choice, ('calculator', 'verified'))
        self.assertIn('57 tuổi', answer)

    def test_legacy_error_without_grounded_result_still_raises(self):
        class Broken(FakeGenerator):
            def stream(self, post_result):
                raise RuntimeError('mất kết nối')
                yield  # pragma: no cover

        run = Engine(FakeGemini(planned(YEAR, SEX, target='quy_dinh')), Broken({'level': 'low'}))
        with self.assertRaises(RuntimeError):
            run.ask(QUESTION)

    def test_bank_hit_without_grounded_result_skips_the_legacy_answer(self):
        hit = type('Hit', (), {'answer': 'Câu trả lời đã duyệt.'})()
        run = Engine(FakeGemini(planned(YEAR, SEX, target='quy_dinh')))
        answer = run.engine.answer(QUESTION, 'a', lookup_if_general=lambda q: hit)
        self.assertEqual(answer, 'Câu trả lời đã duyệt.')
        self.assertEqual(run.gen.calls, [])


if __name__ == '__main__':
    unittest.main()
