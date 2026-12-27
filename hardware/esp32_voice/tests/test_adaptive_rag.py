import sys
import ast
import io
import json
import threading
import time
import unittest
from question_text import clean_question
from datetime import date
from http.server import BaseHTTPRequestHandler
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from understanding import Understood
from adaptive_rag import UNREAD_TEXT, AdaptiveRAG, K_BY_KIND, drop_fact_label
from adaptive_prompt import FEW_SHOT_EXAMPLES, SYSTEM_PROMPT, USER_TEMPLATE
from refusal import REFUSAL_TEXT


class FakePre:
    def run(self, *, query, use_hyde, use_expand):
        self.call = (query, use_hyde, use_expand)
        self.result = SimpleNamespace(query=query)
        return self.result


@dataclass
class FakeRetrievalResult:
    query: str
    n_returned: int
    chunks: list
    n_candidates: int = 48
    latency_ms: dict = field(default_factory=lambda: {'rerank_ms': 1})


class FakeRetriever:
    def __init__(self, n_returned=16):
        self.n_returned = n_returned

    def retrieve(self, *, pr_result, top_k):
        self.pr_result = pr_result
        self.top_k = top_k
        chunks = [SimpleNamespace(chunk_id=i, rerank_score=1 - i / 100,
                                  source_file='source-a' if i < 8 else 'source-b')
                  for i in range(self.n_returned)]
        self.result = FakeRetrievalResult(pr_result.query, self.n_returned, chunks)
        return self.result


@dataclass
class FakePostResult:
    chunks: list
    query: str
    context_string: str
    n_input: int
    n_filtered: int
    n_output: int
    token_estimate: int
    latency_ms: dict = field(default_factory=dict)


class FakePost:
    def __init__(self):
        self.final_top_k = None

    def process(self, *, ret_result, final_top_k):
        self.ret_result = ret_result
        self.final_top_k = final_top_k
        chunks = [SimpleNamespace(original=SimpleNamespace(
            source_file='source-a' if i < 8 else 'source-b', chunk_id=i,
        )) for i in range(min(final_top_k, ret_result.n_returned))]
        self.result = FakePostResult(
            chunks=chunks, query=ret_result.query, context_string='context',
            n_input=ret_result.n_returned, n_filtered=0,
            n_output=len(chunks), token_estimate=100,
            latency_ms={'filter_ms': 1},
        )
        return self.result


class FakeGenerator:
    def __init__(self, state, tokens=None):
        self.state = state
        self.tokens = tokens if tokens is not None else ['answer']
        self.calls = []

    def stream(self, post_result):
        self.calls.append((post_result, self.state['level']))
        yield from self.tokens


@contextmanager
def fake_thinking(state, level):
    previous = state['level']
    state['levels'].append(level)
    state['level'] = level
    try:
        yield
    finally:
        state['level'] = previous


class AdaptiveRAGTests(unittest.TestCase):
    def setUp(self):
        self.state = {'level': None, 'levels': []}
        self.pre = FakePre()
        self.retriever = FakeRetriever()
        self.post = FakePost()
        self.generator = FakeGenerator(self.state)
        self.engine = AdaptiveRAG(
            self.pre, self.retriever, self.post, self.generator,
            lambda **kwargs: 'assembled',
            lambda level: fake_thinking(self.state, level),
        )

    def test_lookup_uses_k5_and_minimal(self):
        question = 'Lao động nữ sinh con được nghỉ thai sản bao nhiêu tháng?'
        self.engine.answer(question)
        self.assertEqual(self.post.final_top_k, 2 * K_BY_KIND['lookup'])
        self.assertEqual(len(self.generator.calls), 1)
        result, thinking = self.generator.calls[0]
        self.assertEqual(len(result.chunks), K_BY_KIND['lookup'])
        self.assertEqual(thinking, 'minimal')
        self.assertEqual(self.pre.call, (question, False, False))
        self.assertEqual(self.engine.last_plan.kind, 'lookup')
        self.assertEqual(self.engine.last_plan.queries, [question])
        self.assertIsNone(self.state['level'])

    def test_the_first_word_answers_what_was_really_asked(self):
        # #179 24/12: hỏi "bị loại đúng không" mà nghe "Có, bạn được".
        self.generator.tokens = ['Có, bạn được hưởng. Theo khoản 3 Điều 86 Luật số 41/2024/QH15, mức lương hưu của bạn vẫn thấp.']
        self.engine._understood = lambda *_: Understood('hoi', 'tu_tuat', 'Tôi có được hưởng tuất hằng tháng không?', ['x'])
        self.assertTrue(self.engine.answer('Có lương hưu thì chắc tôi bị loại, đúng không?').startswith('Không, bạn được'))

    def solved(self, text, kind='hoi'):
        seen = []
        self.engine.solver = lambda question, told, *_: seen.append((question, list(told))) or text
        self.engine._understood = lambda *_: Understood(kind, 'huu_tri', 'Lương hưu của bố tôi bao nhiêu?', ['x'])
        return seen

    def test_a_solved_question_is_answered_as_worked_out(self):
        seen = self.solved('Bố bạn được 9.000.000 đồng, theo khoản 1 Điều 66 Luật Bảo hiểm xã hội số 41/2024/QH15.')
        self.assertTrue(self.engine.answer('Lương hưu của ba em nhiêu?').startswith('Bố bạn được 9.000.000 đồng'))
        self.assertEqual(self.generator.calls, [])
        self.assertEqual(seen, [('Lương hưu của ba em nhiêu?', [])])

    def test_the_old_reading_is_not_asked_when_the_sum_is_ready(self):
        self.solved('Bố bạn được 9.000.000 đồng, theo khoản 1 Điều 66 Luật Bảo hiểm xã hội số 41/2024/QH15.')
        self.engine._understood = Mock(side_effect=AssertionError('không cần đọc lại'))
        self.assertTrue(self.engine.answer('Bố em đóng 38 năm, bình quân 12 triệu thì được bao nhiêu?').startswith('Bố bạn được 9.000.000 đồng'))

    def test_a_slow_sum_does_not_hold_up_the_old_reading(self):
        self.solved(None)
        gate = threading.Event()
        self.engine.solver = lambda *_: gate.wait(5) and None
        read = self.engine._understood
        self.engine._understood = lambda *args: gate.set() or read(*args)
        with patch('adaptive_rag.READ_LATER_S', .05):
            self.engine.answer('Bố em đóng 38 năm, bình quân 12 triệu thì được bao nhiêu?')
        self.assertTrue(gate.is_set())
        self.assertEqual(len(self.generator.calls), 1)

    def test_a_sum_ready_first_does_not_wait_for_the_slow_reader(self):
        self.solved('Bạn được 5.400.000 đồng, theo Điều 66 Luật Bảo hiểm xã hội số 41/2024/QH15.')
        solve, read = self.engine.solver, self.engine._understood
        self.engine.solver = lambda *args: time.sleep(.2) or solve(*args)
        self.engine._understood = lambda *args: time.sleep(1.5) or read(*args)
        began = time.monotonic()
        with patch('adaptive_rag.READ_LATER_S', .05):
            self.assertIn('5.400.000 đồng', self.engine.answer('Bố em đóng 38 năm, bình quân 12 triệu thì được bao nhiêu?'))
        self.assertLess(time.monotonic() - began, 1)

    def test_nothing_solved_goes_on_to_the_law(self):
        self.solved(None)
        self.engine.answer('Lương hưu của ba em nhiêu?')
        self.assertEqual(len(self.generator.calls), 1)

    def test_the_law_is_read_while_the_sum_is_still_being_worked_out(self):
        # Đo 24/12: câu hỏi thủ tục chờ bộ giải báo "không có phép tính" rồi mới tra luật, mất 6-8 giây.
        self.solved(None)
        written, stream = threading.Event(), self.generator.stream

        def told(result):
            written.set()
            return stream(result)
        self.generator.stream = told
        self.engine.solver = lambda *_: written.wait(3) and None
        began = time.monotonic()
        self.assertIn('answer', self.engine.answer('Thủ tục hưởng lương hưu làm ra sao?').lower())
        self.assertLess(time.monotonic() - began, 2)
        self.assertEqual(len(self.generator.calls), 1)
        self.assertEqual(self.engine.request_plan.kind, 'lookup')
        self.assertTrue(self.engine.sources())

    def test_a_sum_found_in_the_end_wins_over_the_answer_read_from_the_law(self):
        self.solved('Bố bạn được nghỉ hưu ngay, theo khoản 1 Điều 64 Luật Bảo hiểm xã hội số 41/2024/QH15.')
        solve, seen = self.engine.solver, []
        self.engine.solver = lambda *args: time.sleep(.2) or solve(*args)
        from complete_stream import _watcher, watch_text
        stream = self.generator.stream
        self.generator.stream = lambda result: seen.append(_watcher.get()) or stream(result)
        with watch_text(lambda text: None):
            self.assertTrue(self.engine.answer('Bố em nghỉ hưu ngay được chưa?').startswith('Bố bạn được nghỉ hưu ngay'))
        # Chữ viết sẵn có thể bị bỏ nên không được đưa trước cho người nghe.
        self.assertEqual(seen, [None])
        self.assertEqual(self.engine.request_plan.kind, 'solve')

    def test_a_question_about_an_amount_is_not_read_ahead(self):
        self.solved('Bố bạn được 9.000.000 đồng, theo khoản 1 Điều 66 Luật Bảo hiểm xã hội số 41/2024/QH15.')
        solve = self.engine.solver
        self.engine.solver = lambda *args: time.sleep(.2) or solve(*args)
        self.engine.answer('Lương hưu của ba em bao nhiêu?')
        self.assertEqual(self.generator.calls, [])

    def test_a_general_question_after_a_sum_is_read_at_once(self):
        # Vừa tính tiền xong hỏi "nộp hồ sơ ở đâu" thì không đứng đợi bộ giải rồi mới đọc câu.
        self.engine.answer('Lương 12 triệu đóng bảo hiểm thế nào?', session='tt')
        self.generator.calls.clear()
        self.solved(None)
        read_at, read = threading.Event(), self.engine._understood
        self.engine._understood = lambda *args: read_at.set() or read(*args)
        self.engine.solver = lambda *_: read_at.wait(3) and None
        began = time.monotonic()
        self.engine.answer('Vậy em nộp hồ sơ ở đâu và cần giấy tờ gì?', session='tt')
        self.assertLess(time.monotonic() - began, 2)
        self.assertEqual(len(self.generator.calls), 1)

    def test_a_general_question_reads_whole_articles(self):
        # "Ai được tham gia bảo hiểm tự nguyện" chỉ được đọc khoản 1 Điều 2, thiếu khoản 4 nên đáp mọi công dân đều được.
        asked = []

        def spy(chunks, fetch, **limits):
            asked.append(limits)
            return chunks
        self.solved(None)
        with patch('adaptive_rag.complete_short_articles', spy):
            self.engine.answer('Ai được tham gia bảo hiểm xã hội tự nguyện?')
        self.assertTrue(any(limits.get('min_present') == 1 and limits.get('max_article_chars', 0) >= 9200
                            and limits.get('max_article_chunks', 0) >= 14 for limits in asked))

    def test_a_long_list_keeps_the_law_it_rests_on(self):
        # Đo 24/12: danh sách người phải đóng dài hơn 120 từ một chút thì bị viết lại rồi cắt mất đúng câu nêu điều luật.
        law = 'Theo khoản 1 Điều 2 Luật Bảo hiểm xã hội số 41/2024/QH15, các nhóm này phải tham gia.'
        self.engine.assemble_context = lambda **_: law
        jobs = [' '.join(f'{job}{letter}' for letter in 'abcdefghijklmnopqrstuvwxyzabcdefghijklmnopqrstuvwxyz') for job in ('thợ', 'thầy', 'lính')]
        for times, calls in ((2, 1), (3, 2)):
            self.generator.calls.clear()
            self.generator.tokens = [' '.join([f'Có {job}.' for job in jobs[:times]] + [law])]
            answer = self.engine.answer('Những ai phải đóng bảo hiểm xã hội?', session=f'dai{times}')
            self.assertIn('khoản 1 Điều 2 Luật Bảo hiểm xã hội', answer)
            self.assertEqual(len(self.generator.calls), calls)

    def test_a_failed_closing_sum_is_asked_again_not_called_another_matter(self):
        self.engine.answer('Lương 12 triệu đóng bảo hiểm thế nào?', session='chot2')
        self.solved(None, kind='ngoai')
        self.assertNotIn('ngoài phạm vi', self.engine.answer('Cộng hai khoản thật lại giúp em là bao nhiêu?', session='chot2'))
        self.assertNotIn('chưa đọc kịp', self.engine.answer('Cuối tuần này trời có mưa không?', session='chot2'))

    def test_no_is_not_said_to_a_question_that_did_not_ask_yes_or_no(self):
        for said, told in (('Không, tiền tuất còn 1.771.000 đồng. Theo Điều 87, mức là 70%.', 'Tiền tuất còn 1.771.000 đồng.'),
                           ('Không, vì lương vượt mức trần. Theo Điều 31, bạn bị trừ 4.048.000 đồng.', 'Theo Điều 31, bạn bị trừ 4.048.000 đồng.')):
            self.solved(said)
            self.assertTrue(self.engine.answer('Giả sử không đóng thêm. Chỉ tính tuất của cháu thì còn bao nhiêu?').startswith(told), said)
            self.assertTrue(self.engine.answer('Kỳ trước là 3 chứ không phải 2. Công ty còn phải trả bao nhiêu?').startswith(told), said)
            self.assertTrue(self.engine.answer('Cháu được 3 triệu, đúng không?').startswith('Không, '))
            self.assertTrue(self.engine.answer('Có phải quỹ trả cả không? Nhà em trả bao nhiêu?').startswith('Không, '))

    def test_a_closing_sum_is_not_turned_away_as_another_matter(self):
        self.engine.answer('Lương 12 triệu đóng bảo hiểm thế nào?', session='chot')
        seen = self.solved('Tổng là 17.200.000 đồng, theo Điều 59 Luật Bảo hiểm xã hội số 41/2024/QH15.', kind='ngoai')
        self.assertTrue(self.engine.answer('Cộng hai khoản thật lại giúp em', session='chot').startswith('Tổng là 17.200.000 đồng'))
        self.assertEqual(len(seen[0][1]), 1)

    def test_an_amount_emily_worked_out_is_given_back_not_the_facts(self):
        # Bộ câu gốc 24/12: "ghi giúp em số tiền công ty phải trả" bị hiểu là nhờ nhắc lại lời kể.
        self.engine.answer('Em còn 6 ngày phép, lương ngày 620.000 đồng, công ty trả bao nhiêu?', session='ghi')
        self.solved('Công ty trả bạn 3.720.000 đồng, theo khoản 3 Điều 113 Bộ luật Lao động số 45/2019/QH14.')
        self.engine._understood = lambda *_: Understood('nhac', 'khac', 'Công ty phải trả bao nhiêu tiền phép?', ['x'], ('tien',))
        solve = self.engine.solver
        self.engine.solver = lambda *args: time.sleep(.2) or solve(*args)
        with patch('adaptive_rag.READ_LATER_S', .05):
            self.assertIn('3.720.000 đồng', self.engine.answer('Ghi giúp em số tiền phép công ty phải trả theo sổ đúng.', session='ghi'))

    def test_a_closing_sum_not_worked_out_is_asked_again_not_guessed(self):
        self.engine.answer('Em sảy thai nghỉ 23 ngày, bình quân 10,8 triệu, được bao nhiêu?', session='gop')
        self.solved(None)
        self.generator.calls.clear()
        self.assertEqual(self.engine.answer('Cộng cả hai lần thì bảo hiểm trả tổng bao nhiêu?', session='gop'), UNREAD_TEXT)
        self.assertEqual(self.generator.calls, [])

    def test_a_first_question_with_numbers_waits_for_the_sum(self):
        # Hỏi tiền phép không nhắc chữ bảo hiểm nên bước đọc câu hỏi có lúc xếp nhầm là chuyện ngoài.
        self.solved('Công ty trả bạn 4.960.000 đồng, theo khoản 3 Điều 113 Bộ luật Lao động số 45/2019/QH14.', kind='ngoai')
        solve = self.engine.solver
        self.engine.solver = lambda *args: time.sleep(.2) or solve(*args)
        with patch('adaptive_rag.READ_LATER_S', .05):
            self.assertIn('4.960.000 đồng', self.engine.answer('Em còn 8 ngày phép, lương ngày 620.000 đồng, công ty trả bao nhiêu?'))

    def test_internal_word_context_does_not_reach_the_listener(self):
        # Thử giọng 30/11: robot đọc "Ngữ cảnh chưa nêu mức đóng bảo hiểm y tế" — người nghe không biết "ngữ cảnh" là gì.
        self.generator.tokens = ['Bạn đóng 8%. Ngữ cảnh chưa nêu mức đóng bảo hiểm y tế. ',
                                 'Phần này trong ngữ cảnh không có. Theo NGỮ CẢNH, mức này áp dụng chung.']
        answer = self.engine.answer('Lương 12 triệu đóng bảo hiểm thế nào?')
        self.assertNotIn('ngữ cảnh', answer.lower())
        self.assertIn('Tài liệu mình có chưa nêu mức đóng bảo hiểm y tế.', answer)
        self.assertIn('trong tài liệu mình có không có', answer)

    def test_reasoning_uses_k8_and_low(self):
        question = 'Tôi là nữ 56 tuổi, đã đóng 16 năm, có được lương hưu không?'
        self.engine.answer(question, session='test')
        self.assertEqual(self.post.final_top_k, 2 * K_BY_KIND['reasoning'])
        self.assertEqual(len(self.generator.calls), 1)
        result, thinking = self.generator.calls[0]
        self.assertEqual(len(result.chunks), K_BY_KIND['reasoning'])
        self.assertEqual(thinking, 'low')
        self.assertEqual(self.engine.last_plan.kind, 'reasoning')
        self.assertIsNone(self.state['level'])

    def test_post_gets_double_k_and_context_rebuilt(self):
        self.engine.assemble_context = Mock(return_value='rebuilt context')
        self.engine.answer('Mức đóng bảo hiểm xã hội tự nguyện?')
        result, _ = self.generator.calls[0]
        self.assertEqual(self.post.final_top_k, 10)
        self.assertEqual(len(result.chunks), 5)
        self.assertEqual(result.n_output, 5)
        self.assertEqual(result.chunks,
                         self.post.result.chunks[:3] + self.post.result.chunks[8:])
        self.assertEqual(result.context_string, 'rebuilt context')
        self.engine.assemble_context.assert_called_once_with(
            chunks=result.chunks, query=self.post.result.query,
        )
        self.assertIsNot(result, self.post.result)
        self.assertEqual(self.post.result.context_string, 'context')
        self.assertEqual(self.post.result.n_output, 10)
        self.assertEqual(len(self.post.result.chunks), 10)
        for name in ('query', 'n_input', 'n_filtered', 'token_estimate', 'latency_ms'):
            self.assertEqual(getattr(result, name), getattr(self.post.result, name))

    def test_context_names_documents_with_number(self):
        # Người dùng muốn "theo Luật ... số 41/2024/QH15, ..." chứ không chỉ "Điều 33": ngữ cảnh phải có tên văn bản.
        self.engine.assemble_context = Mock(return_value='Nguồn: Luật-41-2024-QH15.docx | Chương III | Điều 33\nNội dung')
        self.engine.answer('Mức đóng bảo hiểm xã hội tự nguyện?')
        result, _ = self.generator.calls[0]
        self.assertIn('Nguồn: Luật Bảo hiểm xã hội số 41/2024/QH15 | Chương III | Điều 33', result.context_string)

    def test_retirement_fact_is_put_before_context(self):
        self.engine.answer('Tuổi nghỉ hưu năm 2026 là bao nhiêu?')
        result, _ = self.generator.calls[0]
        self.assertIn('đủ 61 tuổi 6 tháng với lao động nam', result.context_string)
        self.assertTrue(result.context_string.endswith('assembled'))

    def test_no_fact_for_other_questions(self):
        self.engine.answer('Mức đóng bảo hiểm xã hội tự nguyện?')
        result, _ = self.generator.calls[0]
        self.assertEqual(result.context_string, 'assembled')

    def test_unemployment_fact_added_to_context(self):
        self.engine.answer('Tôi đóng bảo hiểm thất nghiệp 24 tháng thì được hưởng mấy tháng?')
        result, _ = self.generator.calls[0]
        self.assertTrue(result.context_string.startswith('[DỮ KIỆN TÍNH SẴN THEO LUẬT]'))
        self.assertIn('được hưởng 3 tháng', result.context_string)

    def test_health_and_maternity_facts_added_to_context(self):
        # Chẩn đoán 28/11: Gemini không nối mã nhóm Điều 12 Luật BHYT với người hỏi, lấy nhầm mức bệnh dài ngày...
        cases = {
            'Người hưởng lương hưu khám chữa bệnh BHYT đúng quy định được thanh toán bao nhiêu phần trăm?': '95%',
            'Em vừa mua thẻ hộ gia đình rồi được hưởng thất nghiệp thì bhyt chuyển sang nhóm nào?': 'điểm d khoản 2 Điều 12',
            'Tiền ốm đau thông thường mỗi ngày tính theo tỷ lệ nào và chia bao nhiêu ngày?': '24 ngày',
            'dưỡng sức sau ốm đau được mấy ngày': 'lần nghỉ việc hưởng chế độ ốm đau cuối cùng',
            'Em đủ điều kiện nghỉ dưỡng sức sau sinh, có được tách 5 ngày thành hai đợt rời nhau không?': 'liên tục',
            'Vợ tôi sắp sinh mổ thì tôi được nghỉ mấy ngày': '07 ngày làm việc',
            'Thai bị lưu ở tuần 32 thì hưởng như sinh con không': 'như trường hợp lao động nữ sinh con',
            'Em nghỉ hẳn cty trước sinh có được hưởng thai sản không?': 'khoản 4 Điều 50',
            'Người hoạt động không chuyên trách cấp xã đóng bao nhiêu phần trăm?': 'điểm k khoản 1 Điều 2',
            'Tôi vừa là chủ hộ kinh doanh vừa có hợp đồng lao động thì đóng theo diện nào?': 'theo thứ tự đến trước',
            'bhxh tự nguyện có những chế độ gì?': 'khoản 3 Điều 4',
            'Đơn vị tôi chuyển địa bàn sang quận khác cần lập thủ tục gì?': 'TK3-TS',
            'tôi làm tự do, bán hàng ở chợ thì có đóng bảo hiểm xã hội được không': 'điểm a khoản 4 Điều 2',
            'Em là sinh viên đi làm thêm có hợp đồng thì bhyt đóng ở trường hay ở công ty?': 'điểm a khoản 5 Điều 13',
        }
        for question, expected in cases.items():
            self.generator.calls.clear()
            self.engine.answer(question)
            result, _ = self.generator.calls[0]
            self.assertTrue(result.context_string.startswith('[DỮ KIỆN TÍNH SẴN THEO LUẬT]'), question)
            self.assertIn(expected, result.context_string, question)

    def test_social_pension_fact_wins_over_retirement_age(self):
        # "76 tuổi không có lương hưu" có chữ "lương hưu" và "tuổi" nhưng hỏi trợ cấp hưu trí xã hội.
        self.engine.answer('bà ngoại tôi 76 tuổi không có lương hưu thì nhà nước có trợ cấp gì không')
        result, _ = self.generator.calls[0]
        self.assertIn('500.000 đồng/tháng', result.context_string)
        self.assertNotIn('Điều 169', result.context_string)

    def test_several_facts_combined(self):
        # 60 tuổi đóng 14 năm: cần cả tuổi nghỉ hưu năm nay lẫn cách đóng cho đủ 15 năm.
        self.engine.answer('tôi đã 60 tuổi rồi mà mới đóng được 14 năm thôi thì có cách nào để được nghỉ hưu có lương hưu không')
        result, _ = self.generator.calls[0]
        self.assertIn('còn thiếu 1 năm', result.context_string)
        self.assertIn('Điều 169', result.context_string)
        self.assertEqual(result.context_string.count('[DỮ KIỆN TÍNH SẴN THEO LUẬT]'), 1)

    def test_glossary_terms_do_not_feed_fact_parsers(self):
        # RT003: thuật ngữ thêm vào có chữ "đóng" làm "nghỉ việc 2 tháng" thành "đóng BHTN 2 tháng".
        self.engine.answer('Tôi nghỉ việc 2 tháng rồi mà cty cũ chưa chốt sổ, không có tờ rời để làm thất nghiệp thì phải làm sao')
        result, _ = self.generator.calls[0]
        self.assertNotIn('đóng bảo hiểm thất nghiệp 2 tháng', result.context_string)

    def test_local_inference_runs_under_lock_and_gemini_outside(self):
        held = []

        class RecordingLock:
            def __enter__(self_inner):
                held.append(True)

            def __exit__(self_inner, *exc):
                held.pop()

        seen = {}
        original_retrieve = self.retriever.retrieve

        def retrieve(*, pr_result, top_k):
            seen['retrieve'] = bool(held)
            return original_retrieve(pr_result=pr_result, top_k=top_k)

        self.retriever.retrieve = retrieve
        original_stream = self.generator.stream

        def stream(post_result):
            seen['generate'] = bool(held)
            yield from original_stream(post_result)

        self.generator.stream = stream
        engine = AdaptiveRAG(self.pre, self.retriever, self.post, self.generator,
                             lambda **kwargs: 'assembled', lambda level: fake_thinking(self.state, level),
                             local_lock=RecordingLock())
        ''.join(engine.answer('Tuổi nghỉ hưu năm 2026 là bao nhiêu?', 'robot'))
        self.assertEqual(seen, {'retrieve': True, 'generate': False})

    def test_retrieve_top_k_comes_from_profile(self):
        engine = AdaptiveRAG(self.pre, self.retriever, self.post, self.generator,
                             lambda **kwargs: 'assembled', lambda level: fake_thinking(self.state, level),
                             retrieve_top_k=8)
        ''.join(engine.answer('Tuổi nghỉ hưu năm 2026 là bao nhiêu?', 'robot'))
        self.assertEqual(self.retriever.top_k, 8)

    def test_sources_list_documents_used_for_the_answer(self):
        self.engine.answer('Mức đóng bảo hiểm xã hội tự nguyện?')
        sources = self.engine.sources()
        self.assertEqual(sorted({s['van_ban'] for s in sources}), ['source-a', 'source-b'])
        self.assertTrue(all(set(s) == {'van_ban', 'dieu', 'khoan'} for s in sources))

    def test_source_clause_is_short_label(self):
        from adaptive_rag import clause_label
        self.assertEqual(clause_label('2. Tuổi nghỉ hưu của người lao động ...'), 'khoản 2')
        self.assertEqual(clause_label('2.\xa0Cục Tổ chức cán bộ có trách nhiệm'), 'khoản 2')
        self.assertEqual(clause_label('Khoản 3'), 'khoản 3')
        self.assertEqual(clause_label(''), '')
        self.assertEqual(clause_label('a) Người lao động'), '')

    def test_sources_are_per_thread_and_reset(self):
        import threading
        self.engine.answer('Mức đóng bảo hiểm xã hội tự nguyện?')
        other = []
        thread = threading.Thread(target=lambda: other.append(self.engine.sources()))
        thread.start()
        thread.join()
        self.assertEqual(other, [[]])
        self.engine.reset_sources()
        self.assertEqual(self.engine.sources(), [])

    def test_retriever_gets_top_k_16(self):
        self.engine.answer('Mức đóng bảo hiểm xã hội tự nguyện?')
        self.assertEqual(self.retriever.top_k, 16)
        self.assertIs(self.retriever.pr_result, self.pre.result)
        self.assertEqual(self.post.ret_result, self.retriever.result)

    def test_lookup_does_not_call_llm_rewriter(self):
        self.engine.llm = Mock()
        self.assertEqual(self.engine.plan('nghỉ đẻ').queries, ['nghỉ đẻ (chế độ thai sản)'])
        self.engine.llm.chat.completions.create.assert_not_called()

    def test_complete_question_with_history_stands_alone_when_rewriter_fails(self):
        from conversation_memory import ConversationMemory
        self.engine.memory = ConversationMemory()
        self.engine.memory.add('web-1-2', 'Đóng bao lâu thì có lương hưu?', 'Đủ 15 năm.')
        self.engine.llm = None
        plan = self.engine.plan('Thai sản được nghỉ mấy tháng?', 'web-1-2')
        self.assertNotIn('lương hưu', plan.queries[0])

    def test_multi_query_merges_by_chunk_id_keeping_best_score(self):
        a = SimpleNamespace(chunk_id='a', rerank_score=.2)
        b = SimpleNamespace(chunk_id='b', rerank_score=.7)
        better_a = SimpleNamespace(chunk_id='a', rerank_score=.9)
        c = SimpleNamespace(chunk_id='c', rerank_score=.5)
        first = FakeRetrievalResult('q1', 2, [a, b])
        self.retriever.retrieve = Mock(side_effect=[first, FakeRetrievalResult('q2', 2, [better_a, c]),
                                                   FakeRetrievalResult('q3', 1, [a])])
        result = self.engine._retrieve(['q1', 'q2', 'q3', 'ignored'], 5)
        calls = self.retriever.retrieve.call_args_list
        self.assertEqual([call.kwargs['top_k'] for call in calls], [16, 8])
        self.assertEqual([call.kwargs['pr_result'].query for call in calls], ['q1', 'q2'])
        self.assertEqual(self.post.ret_result.chunks, [better_a, b, c])
        self.assertEqual(self.post.ret_result.n_returned, 3)
        self.assertEqual(self.post.ret_result.latency_ms, first.latency_ms)
        self.assertEqual(first.chunks, [a, b])
        self.assertEqual(result.query, 'q1')
        self.assertEqual(result.context_string, 'assembled')

    def test_logs_each_final_context_chunk(self):
        # 28/11: cần biết khoản nào thực sự gửi Gemini để phân biệt lỗi tìm tài liệu với lỗi Gemini chọn sai.
        original = SimpleNamespace(chunk_id='a', rerank_score=.9, source_file='Luật-41-2024-QH15.docx',
                                   dieu='Điều 45. Trợ cấp ốm đau', raw_text='không dùng')
        sent = SimpleNamespace(original=original, final_text='1. Mức hưởng trợ cấp ốm đau bằng 75% ...')
        self.retriever.retrieve = Mock(return_value=FakeRetrievalResult('q1', 1, [original]))
        self.post.process = Mock(return_value=FakePostResult(
            chunks=[sent], query='q1', context_string='context', n_input=1, n_filtered=0, n_output=1,
            token_estimate=10))
        with self.assertLogs('astrobot.context', 'INFO') as logs:
            self.engine._retrieve(['q1'], 5)
        line = next(message for message in logs.output if '[CTX]' in message)
        for part in ('Luật Bảo hiểm xã hội số 41/2024/QH15', 'Điều 45', '1. Mức hưởng trợ cấp ốm đau bằng 75%'):
            self.assertIn(part, line)

    def test_short_article_in_context_is_completed(self):
        # SM07 (18/12): Điều 25 BLLĐ có 4 khoản nhưng ngữ cảnh chỉ giữ 2 đoạn của một Điều.
        @dataclass
        class Sent:
            original: object
            final_text: str
            is_compressed: bool = False
        clause = lambda i, text: SimpleNamespace(chunk_id=f'k{i}', rerank_score=.5, source_file='Bộ-luật-45-2019-QH14.docx',
                                                 dieu='Điều 25. Thời gian thử việc', khoan=f'{i}. {text}',
                                                 raw_text=f'Điều 25. Thời gian thử việc\n{i}. {text}')
        k1, k2, k3, k4 = (clause(1, '180 ngày'), clause(2, '60 ngày'), clause(3, '30 ngày'),
                          clause(4, '06 ngày làm việc'))
        self.retriever.retrieve = Mock(return_value=FakeRetrievalResult('q1', 2, [k2, k1]))
        self.post.process = Mock(return_value=FakePostResult(
            chunks=[Sent(k2, k2.raw_text), Sent(k1, k1.raw_text)], query='q1', context_string='context', n_input=2,
            n_filtered=0, n_output=2, token_estimate=10))
        assembled = []
        engine = AdaptiveRAG(self.pre, self.retriever, self.post, self.generator,
                             lambda **kwargs: assembled.append(kwargs['chunks']) or 'assembled',
                             lambda level: fake_thinking(self.state, level),
                             article_chunks=lambda original: [k3, k4, k2, k1])
        result = engine._retrieve(['q1'], 5)
        self.assertEqual([c.original.chunk_id for c in result.chunks], ['k1', 'k2', 'k3', 'k4'])
        self.assertEqual([c.original.chunk_id for c in assembled[0]], ['k1', 'k2', 'k3', 'k4'])

    def test_sums_read_whole_articles_and_no_forms(self):
        # 24/12: hỏi mức hỗ trợ học phí mà cả tám chỗ là biểu mẫu, thủ tục và một khoản lẻ nên thiếu mức trần.
        @dataclass
        class Sent:
            original: object
            final_text: str
            is_compressed: bool = False
        def piece(name, head, file='Nghị-định-374-2025-NĐ-CP.docx', score=.5):
            return SimpleNamespace(chunk_id=name, rerank_score=score, source_file=file, dieu=head, khoan=name, raw_text=f'{head}\n{name}. nội dung')
        article = 'Điều 11. Mức hỗ trợ đào tạo'
        k1, k2 = piece('1', article), piece('2', article)
        forms = [piece(f'mau{i}', 'Phụ lục. CÁC BIỂU MẪU', score=.9) for i in range(9)] + [piece(f'tt{i}', 'PHỤ LỤC. THỦ TỤC HÀNH CHÍNH', 'Quyết-định-107-QĐ-BNV.docx', .8) for i in range(9)]
        self.retriever.retrieve = Mock(return_value=FakeRetrievalResult('q1', 19, [*forms, k2]))
        def process(*, ret_result, final_top_k):
            sent = [Sent(chunk, chunk.raw_text) for chunk in ret_result.chunks[:final_top_k]]
            return FakePostResult(chunks=sent, query='q1', context_string='c', n_input=len(sent), n_filtered=0, n_output=len(sent), token_estimate=10)
        self.post.process = process
        engine = AdaptiveRAG(self.pre, self.retriever, self.post, self.generator, lambda **kwargs: 'assembled',
                             lambda level: fake_thinking(self.state, level), article_chunks=lambda original: [k1, k2])
        self.assertEqual([c.original.chunk_id for c in engine._retrieve(['q1'], 8, for_sums=True).chunks], ['1', '2'])
        self.assertTrue(any('mau' in c.original.chunk_id for c in engine._retrieve(['q1'], 8).chunks))

    def _carry_setup(self, previous_scores):
        """Lượt trước hỏi mức trợ cấp mai táng; lượt này hỏi tiếp "gia đình có được nhận khoản này không"."""
        from conversation_memory import ConversationMemory
        from tests.test_query_rewriter import fake_llm
        previous = 'Trợ cấp mai táng bằng bao nhiêu lần mức tham chiếu?'
        self.engine.memory = ConversationMemory()
        self.engine.memory.add('robot', previous, 'Bằng 10 lần mức tham chiếu.')
        self.engine.llm = fake_llm('{"cau_hoi_doc_lap":"Bố đang hưởng lương hưu qua đời thì gia đình có được trợ cấp '
                                   'mai táng không?", "truy_van":["người được nhận trợ cấp mai táng"]}')
        carried = [SimpleNamespace(chunk_id=f'p{i}', rerank_score=score, source_file='Luật-41-2024-QH15.docx')
                   for i, score in enumerate(previous_scores)]
        current = [SimpleNamespace(chunk_id=i, rerank_score=1 - i / 100, source_file=f'source-{i}')
                   for i in range(16)]
        self.retriever.retrieve = Mock(side_effect=lambda *, pr_result, top_k: FakeRetrievalResult(
            pr_result.query, 0, carried if pr_result.query == previous else current))

        def process(*, ret_result, final_top_k):
            sent = [SimpleNamespace(original=chunk, final_text=str(chunk.chunk_id))
                    for chunk in ret_result.chunks[:final_top_k]]
            return FakePostResult(chunks=sent, query=ret_result.query, context_string='context', n_input=len(sent),
                                  n_filtered=0, n_output=len(sent), token_estimate=10)
        self.post.process = process
        return previous

    def test_standalone_question_answered_in_askers_words(self):
        # C16 MOC01: câu viết lại "tính đến năm 2026 thì tỷ lệ bao nhiêu" đổi nghĩa "sau này lương hưu được bao nhiêu";
        # câu viết lại chỉ để tìm luật, Gemini trả lời đúng lời người hỏi.
        from adaptive_rag import Plan
        self.engine.plan = Mock(return_value=Plan('reasoning', ['câu viết lại', 'q2'], 8, 'low'))
        self.engine.answer('câu người hỏi', session='moi')
        self.assertEqual(self.generator.calls[0][0].query, 'câu người hỏi')
        self.assertEqual(self.pre.call[0], 'q2')


    MOC01 = 'chào em, anh năm nay 58 tuổi, đóng bhxh được 22 năm thì sau này lương hưu được bao nhiêu phần trăm'

    def _answer_moc01(self, tokens):
        # C17 (29/11): người dùng chốt phải có cả 49% và 57%; Gemini lúc bỏ tỷ lệ này, lúc bỏ tỷ lệ kia.
        self.generator.tokens = tokens
        self.engine.today = lambda: date(2026, 11, 29)
        return self.engine.answer(clean_question(self.MOC01, date(2026, 11, 29)), session='moc01')

    def test_both_rates_present_answer_unchanged(self):
        text = 'Theo khoản 1 Điều 66, đóng 22 năm thì tỷ lệ là 49%. Nếu đóng tiếp đến năm 2030 thì tỷ lệ là 57%.'
        self.assertEqual(self._answer_moc01([text]), text)

    def test_no_carry_without_history(self):
        self.engine.answer('Trợ cấp mai táng bằng bao nhiêu lần mức tham chiếu?', session='new')
        self.assertEqual(len(self.generator.calls[0][0].chunks), K_BY_KIND['lookup'])

    def test_multi_query_empty_primary_still_uses_secondary(self):
        self.retriever.retrieve = Mock(side_effect=[FakeRetrievalResult('q1', 0, []),
            FakeRetrievalResult('q2', 1, [SimpleNamespace(chunk_id='a', rerank_score=.9)])])
        result = self.engine._retrieve(['q1', 'q2'], 5)
        self.assertEqual(result.query, 'q1')
        self.assertEqual(result.n_output, 1)

    def test_multi_query_no_candidates_skips_generation(self):
        from adaptive_rag import Plan
        self.engine.plan = Mock(return_value=Plan('reasoning', ['q1', 'q2', 'q3'], 8, 'low'))
        self.retriever.n_returned = 0
        self.assertEqual(self.engine.answer('hỏi'), REFUSAL_TEXT)
        self.assertEqual(self.generator.calls, [])

    def test_memory_updated_only_for_non_refusal(self):
        from conversation_memory import ConversationMemory
        self.engine.memory = ConversationMemory()
        self.engine.answer('nghỉ đẻ', 'robot')
        self.assertEqual(self.engine.memory.get('robot'), [('nghỉ đẻ', 'answer')])
        for answer in (REFUSAL_TEXT, 'Không có thông tin về việc đó.'):
            self.generator.tokens = [answer]
            self.engine.answer('Mức đóng?', 'robot')
        self.assertEqual(len(self.engine.memory.get('robot')), 1)
        # Bị từ chối thì lời người hỏi vẫn được nhớ, vì trong đó có thể có số liệu cần cho câu sau.
        self.assertEqual([said for said, _ in self.engine.memory.told('robot')], ['nghỉ đẻ', 'Mức đóng?', 'Mức đóng?'])

    def test_system_error_answer_not_saved_to_memory(self):
        from conversation_memory import ConversationMemory
        self.engine.memory = ConversationMemory()
        self.generator.tokens = ['Xin lỗi, hệ thống đang gặp sự cố khi tạo câu trả lời. '
                                 'Vui lòng thử lại sau.']
        self.engine.answer('nghỉ đẻ', 'robot')
        self.assertEqual(self.engine.memory.get('robot'), [])

    def _overloaded_then(self, *later):
        """Gemini báo lỗi ở lần đầu; các lần sau trả lần lượt ``later``."""
        self.engine.calc_mode = 'legacy'
        self.post.process = Mock(return_value=FakePostResult(
            [SimpleNamespace(source_file=f'source-{i}', rerank_score=.95) for i in range(12)], 'câu hỏi', 'context', 16, 0, 12, 100))
        self.generator.stream = Mock(side_effect=[['Xin lỗi, hệ thống đang gặp sự cố khi tạo câu trả lời.'], *([one] for one in later)])
        self.engine._retrieve = Mock(wraps=self.engine._retrieve)

    def test_overloaded_model_without_a_result_is_asked_once_more_with_the_same_law(self):
        self._overloaded_then('Thẻ được gửi về trong 5 ngày làm việc, theo khoản 1 Điều 9 Luật Bảo hiểm y tế.')
        self.engine.assemble_context = lambda **_: 'Điều 9. Cơ quan bảo hiểm xã hội cấp thẻ trong 5 ngày làm việc.'
        answer = self.engine.answer('cơ quan nào in phôi thẻ và in bao nhiêu màu', 'robot')
        self.assertIn('5 ngày', answer)
        self.assertEqual((self.engine._retrieve.call_count, self.generator.stream.call_count), (1, 2))

    def test_no_candidates_returns_refusal_without_llm(self):
        self.retriever.n_returned = 0
        self.assertEqual(self.engine.answer('Mức đóng bảo hiểm?'), REFUSAL_TEXT)
        self.assertEqual(self.generator.calls, [])
        self.assertIsNone(self.post.final_top_k)
        self.assertEqual(self.state['levels'], [])

    def test_retry_when_refused_with_high_score(self):
        question = 'Mức đóng bảo hiểm xã hội tự nguyện?'
        for score, wrapped in ((.9, True), (.5, False)):
            with self.subTest(score=score, wrapped=wrapped):
                self.setUp()
                chunks = [SimpleNamespace(source_file=f'source-{i}',
                                          rerank_score=.1 if i == 0 else score)
                          for i in range(12)]
                if wrapped:
                    chunks = [SimpleNamespace(original=chunk) for chunk in chunks]
                self.post.process = Mock(return_value=FakePostResult(
                    chunks, question, 'context', 16, 0, 12, 100))
                original_stream = self.generator.stream

                def stream(result):
                    self.generator.tokens = ([REFUSAL_TEXT] if not self.generator.calls
                                             else [' Đáp án ', 'cuối. '])
                    yield from original_stream(result)

                self.generator.stream = stream
                with self.assertLogs('astrobot.adaptive', level='INFO') as logs:
                    answer = self.engine.answer(question, 'alice')
                self.assertEqual(answer, 'Đáp án cuối.')
                self.assertEqual(len(self.generator.calls), 2)
                self.assertEqual([call.kwargs['final_top_k'] for call in
                                  self.post.process.call_args_list], [10, 20])
                self.assertEqual([level for _, level in self.generator.calls],
                                 ['minimal', 'medium'])
                self.assertEqual([len(result.chunks) for result, _ in
                                  self.generator.calls], [5, 10])
                self.assertIs(self.engine.last_plan.retried, True)
                self.assertEqual(self.engine.memory.get('alice'),
                                 [(question, 'Đáp án cuối.')])
                self.assertEqual(len(logs.output), 1)
                self.assertIn('lookup', logs.output[0])
                self.assertIn(str(score), logs.output[0])
                self.assertIsNone(self.state['level'])

    def _found_with(self, *score_lists):
        """Mỗi lần tìm luật trả các đoạn có điểm lần lượt theo ``score_lists``."""
        self.post.process = Mock(side_effect=[FakePostResult(
            [SimpleNamespace(original=SimpleNamespace(source_file='source-a', rerank_score=score)) for score in scores],
            'câu hỏi', 'context', 16, 0, len(scores), 100) for scores in score_lists])

    def _vague_then(self, second, question):
        chunks = [SimpleNamespace(rerank_score=.9, source_file='source-a')]
        self.post.process = Mock(return_value=FakePostResult(
            chunks, question, 'context', 16, 0, 1, 100))
        vague = ('Người lao động có thể hưởng lương hưu khi có thời gian đóng bảo hiểm xã hội tối thiểu '
                 'theo quy định của pháp luật. Căn cứ khoản 1 Điều 7 của Nghị định 159/2025/NĐ-CP.')
        self.generator.stream = Mock(side_effect=[[vague], [second]])
        return vague

    def test_answer_is_joined_and_stripped(self):
        self.generator.tokens = [' Lao ', 'động']
        self.assertEqual(self.engine.answer('Mức đóng bảo hiểm?'), 'Lao động')

    def test_prompt_has_no_markdown_examples(self):
        self.assertEqual([item['role'] for item in FEW_SHOT_EXAMPLES],
                         ['user', 'assistant', 'user', 'assistant', 'user', 'assistant'])
        for item in FEW_SHOT_EXAMPLES:
            self.assertNotIn('**', item['content'])
            self.assertNotIn('#', item['content'])
            self.assertNotIn('•', item['content'])
            self.assertFalse(any(line.lstrip().startswith('>')
                                 for line in item['content'].splitlines()))

    def test_prompt_keeps_exact_refusal_text(self):
        self.assertIn(REFUSAL_TEXT, SYSTEM_PROMPT)

    def test_prompt_does_not_say_answer_is_read_aloud(self):
        # Câu trả lời dài hơn (28/11) thì "sẽ được đọc thành tiếng" làm Gemini viết "Điều sáu mươi tư", "năm hai nghìn...".
        self.assertNotIn('đọc thành tiếng', SYSTEM_PROMPT)


class RewrittenFactsTests(unittest.TestCase):
    """C9 (29/11): câu viết lại để tìm luật làm rơi con số người hỏi nêu ("bình quân lương 10 triệu" mất, "lương tôi
    đóng 8 triệu" thành "đóng mức 8 triệu"); dữ kiện chỉ tính từ câu viết lại nên không có số tiền."""

    def setUp(self):
        self.engine = AdaptiveRAG(None, None, None, None, None, None, today=lambda: date(2026, 11, 29))
        self.post = FakePostResult(chunks=[], query='q', context_string='context', n_input=0, n_filtered=0,
                                   n_output=0, token_estimate=0)

    def _context(self, rewritten, question):
        # answer_flow chuẩn hoá câu gốc (clean_question) trước khi vào AdaptiveRAG.
        cleaned = clean_question(question, date(2026, 11, 29))
        return self.engine._add_facts(self.post, [rewritten, cleaned]).context_string

    def test_salary_reworded_by_rewrite(self):
        context = self._context(
            'Lao động nam đóng bảo hiểm xã hội mức 8 triệu đồng có vợ sinh thường con thứ hai vào ngày 30/06/2026 thì '
            'được nghỉ mấy ngày và chế độ thai sản được bao nhiêu tiền?',
            'Vợ tôi sinh thường con thứ hai ngày 30/6/2026, lương tôi đóng 8 triệu, tôi được nghỉ mấy ngày, được bao '
            'nhiêu tiền?')
        self.assertIn('1.666.667 đồng', context)

    def test_follow_up_keeps_rewritten_topic(self):
        # Câu hỏi tiếp ngắn không tự có dữ kiện: vẫn dùng dữ kiện của câu viết lại.
        context = self._context('Lao động nữ đóng bảo hiểm xã hội 20 năm thì tỷ lệ lương hưu là bao nhiêu phần trăm?',
                                'còn nữ thì sao')
        self.assertIn('55%', context)


class FactLabelTests(unittest.TestCase):
    """22/5.280 câu trả lời đã lưu nhắc tên mục dữ kiện dù lời nhắc cấm; câu lấy nguyên từ kết quả đo (28–29/11)."""

    def test_leading_label(self):
        cases = {
            'Theo [DỮ KIỆN TÍNH SẴN THEO LUẬT], người lao động đóng 8% tiền lương.':
                'Người lao động đóng 8% tiền lương.',
            'Như trên. Theo dữ kiện tính sẵn trong ngữ cảnh, mức trợ cấp một ngày bằng trợ cấp tháng chia 24.':
                'Như trên. Mức trợ cấp một ngày bằng trợ cấp tháng chia 24.',
            'Theo phần dữ kiện tính sẵn, đóng 20 năm thì lao động nữ có tỷ lệ lương hưu 55%.':
                'Đóng 20 năm thì lao động nữ có tỷ lệ lương hưu 55%.',
        }
        for answer, expected in cases.items():
            with self.subTest(answer=answer):
                self.assertEqual(drop_fact_label(answer), expected)

    def test_label_after_conclusion_word(self):
        cases = {
            'Như vậy, theo dữ kiện tính sẵn dựa trên lộ trình này, tuổi nghỉ hưu của lao động nữ là 57 tuổi.':
                'Như vậy, tuổi nghỉ hưu của lao động nữ là 57 tuổi.',
            'Như vậy, theo dữ kiện tính sẵn theo luật, tuổi nghỉ hưu của lao động nam là 61 tuổi 6 tháng.':
                'Như vậy, tuổi nghỉ hưu của lao động nam là 61 tuổi 6 tháng.',
            'Mức này áp dụng với lao động nam; ngoài ra, theo dữ kiện tính sẵn, tuổi nghỉ hưu là 61 tuổi 6 tháng.':
                'Mức này áp dụng với lao động nam; ngoài ra, tuổi nghỉ hưu là 61 tuổi 6 tháng.',
        }
        for answer, expected in cases.items():
            with self.subTest(answer=answer):
                self.assertEqual(drop_fact_label(answer), expected)

    def test_trailing_label_and_label_sentence(self):
        self.assertEqual(drop_fact_label('Tuổi nghỉ hưu là đủ 57 tuổi theo dữ kiện tính sẵn. Do đó, bạn cần chờ.'),
                         'Tuổi nghỉ hưu là đủ 57 tuổi. Do đó, bạn cần chờ.')
        self.assertEqual(drop_fact_label('Đóng 1% bảo hiểm thất nghiệp. Căn cứ theo dữ kiện tính sẵn theo luật.'),
                         'Đóng 1% bảo hiểm thất nghiệp.')

    def test_generate_cleans_answer(self):
        state = {'level': None, 'levels': []}
        generator = FakeGenerator(state, tokens=['Như vậy, theo dữ kiện tính sẵn, ', 'tuổi nghỉ hưu là 57 tuổi.'])
        engine = AdaptiveRAG(None, None, None, generator, None, lambda level: fake_thinking(state, level))
        self.assertEqual(engine._generate(None, 'minimal'), 'Như vậy, tuổi nghỉ hưu là 57 tuổi.')

    def test_answer_without_label_unchanged(self):
        answer = 'Theo khoản 1 Điều 66 Luật Bảo hiểm xã hội số 41/2024/QH15, tỷ lệ là 45%. Như vậy, bạn được 45%.'
        self.assertEqual(drop_fact_label(answer), answer)


class AdaptiveHandlerTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[3]
        # Load only handler classes: importing rag_hybrid starts models and a server.
        from complete_stream import watch_text
        from conversation_memory import ConversationMemory
        from early_speech import EarlyReply
        self.memory = ConversationMemory()
        self.engine = SimpleNamespace(reset_sources=Mock(), sources=Mock(return_value=[]))
        namespace = {'BaseHTTPRequestHandler': BaseHTTPRequestHandler, 'json': json, 'memory': self.memory,
                     'engine': self.engine, 'EarlyReply': EarlyReply, 'watch_text': watch_text,
                     'reader_wording': lambda text: text, 'drop_fact_label': drop_fact_label}
        for path, name in ((root / 'rag_system/rag.py', 'RAGHandler'),
                           (root / 'hardware/esp32_voice/rag_hybrid.py', 'AdaptiveHandler')):
            tree = ast.parse(path.read_text())
            node = next(item for item in tree.body if isinstance(item, ast.ClassDef) and item.name == name)
            exec(compile(ast.Module(body=[node], type_ignores=[]), str(path), 'exec'), namespace)
            if name == 'RAGHandler':
                self.rag = SimpleNamespace(RAGHandler=namespace[name],
                                           process_web_query=Mock(return_value='Đáp án.'), log=Mock())
                namespace['rag'] = self.rag
        self.handler_type = namespace['AdaptiveHandler']

    def request(self, payload, path='/api/chat'):
        handler = object.__new__(self.handler_type)
        raw = json.dumps(payload).encode()
        handler.path = path
        handler.headers = {'Content-Length': str(len(raw))}
        handler.rfile, handler.wfile = io.BytesIO(raw), io.BytesIO()
        handler.send_response, handler.send_header, handler.end_headers = Mock(), Mock(), Mock()
        handler.do_POST()
        return handler

    def test_chat_preserves_json_keys_and_session_without_cors(self):
        handler = self.request({'text': ' Hỏi? ', 'session': 'alice', 'user_id': 'user-1'})
        self.rag.process_web_query.assert_called_once_with('Hỏi?', 'alice', use_bank=True)
        self.assertEqual(json.loads(handler.wfile.getvalue()),
                         {'success': True, 'answer': 'Đáp án.', 'sources': [], 'citations': [], 'user_id': 'user-1'})
        handler.send_response.assert_called_once_with(200)
        # Chỉ web (phía máy chủ) và pc_ai gọi cổng này; không trang nào được đọc từ trình duyệt.
        self.assertNotIn('Access-Control-Allow-Origin',
                         [call.args[0] for call in handler.send_header.call_args_list])

    def test_expired_robot_answer_does_not_enter_history(self):
        from answer_flow import wrap_answerer
        from pc_ai import PCAI
        from contextlib import nullcontext
        engine = AdaptiveRAG(FakePre(), FakeRetriever(), FakePost(), Mock(), lambda **kw: 'Luật',
                             lambda level: nullcontext(), memory=self.memory)
        now = [1_000_000_000]

        def finish_late(_):
            now[0] = 4_000_000_000
            yield 'Đã có câu trả lời.'

        engine.generator.stream.side_effect = finish_late
        self.rag.process_web_query.side_effect = wrap_answerer(engine.answer, memory=self.memory)
        service = PCAI(None, 'giọng thử')
        question = 'Thời gian đóng BHTN được tính thế nào?'

        def post(url, *, json, timeout, stream):
            handler = self.request(json)
            from json import loads
            payload = loads(handler.wfile.getvalue())
            response = Mock(status_code=200, headers={'Content-Type': 'application/json'})
            response.json.return_value = payload
            return response

        with patch('pc_ai.requests.post', side_effect=post), patch('time.time_ns', side_effect=lambda: now[0]):
            service.chat(question, turn_deadline_ns=3_000_000_000)
        self.assertEqual(self.memory.get('robot-' + service.session), [])

    def test_robot_gets_text_being_written_before_the_checked_answer(self):
        from complete_stream import _report

        def answer(*args, **kwargs):
            _report([SimpleNamespace(text='Theo khoản 1')])
            if fail:
                raise RuntimeError('hỏng')
            return 'Theo khoản 1 Điều 66.'

        for fail in (False, True):
            self.rag.process_web_query.side_effect = answer
            handler = self.request({'text': 'Hỏi?', 'tra_som': True})
            lines = [json.loads(line) for line in handler.wfile.getvalue().splitlines()]
            self.assertEqual(lines[0], {'dang_viet': 'Theo khoản 1'})
            self.assertEqual(lines[1].get('answer'), None if fail else 'Theo khoản 1 Điều 66.')
            self.assertEqual(lines[1]['success'], not fail)
            handler.send_response.assert_called_once_with(200)

    def test_invalid_sessions_default_to_robot(self):
        for session in (None, '', '   ', 42, [], {}):
            with self.subTest(session=session):
                self.request({'text': 'Hỏi?', 'session': session})
                self.rag.process_web_query.assert_called_with('Hỏi?', 'robot', use_bank=True)
        self.request({'text': 'Hỏi?'})
        self.rag.process_web_query.assert_called_with('Hỏi?', 'robot', use_bank=True)

    def test_empty_text_and_backend_failure_preserve_errors(self):
        handler = self.request({'text': ' '})
        handler.send_response.assert_called_once_with(400)
        self.assertEqual(json.loads(handler.wfile.getvalue()), {'success': False, 'error': 'Thiếu text'})
        self.rag.process_web_query.assert_not_called()
        self.rag.process_web_query.side_effect = RuntimeError('backend failed')
        handler = self.request({'text': 'Hỏi?'})
        handler.send_response.assert_called_once_with(500)
        self.assertEqual(json.loads(handler.wfile.getvalue()), {'success': False, 'error': 'backend failed'})

    def test_handler_seeds_memory_from_history(self):
        history = [['Đóng bao lâu thì có lương hưu?', 'Đủ 15 năm.'], ['Nữ bao nhiêu tuổi?', '57 tuổi.']]
        handler = self.request({'text': 'cụ thể là sao', 'session': 'web-1-9', 'history': history})
        handler.send_response.assert_called_once_with(200)
        self.assertEqual(self.memory.get('web-1-9'), [tuple(turn) for turn in history])
        self.rag.process_web_query.assert_called_once_with('cụ thể là sao', 'web-1-9', use_bank=True)

    def test_handler_rejects_bad_history_shape(self):
        self.memory.add('web-1-9', 'giữ', 'nguyên')
        for history in ('chuỗi', [['một phần tử']], [[1, 2]], [None], {'a': 'b'}):
            with self.subTest(history=history):
                handler = self.request({'text': 'Hỏi?', 'session': 'web-1-9', 'history': history})
                handler.send_response.assert_called_once_with(200)
                self.assertEqual(self.memory.get('web-1-9'), [('giữ', 'nguyên')])

    def test_other_paths_delegate_to_parent(self):
        with patch.object(self.rag.RAGHandler, 'do_POST') as parent:
            self.request({'text': 'Hỏi?'}, '/robot')
        parent.assert_called_once_with()


class ListenablePromptTests(unittest.TestCase):
    """Người dùng 29/11: Emily chủ yếu NÓI cho người nghe; câu ngắn, một ý, không ngoặc."""

    def test_examples_are_easy_to_listen(self):
        from adaptive_prompt import FEW_SHOT_EXAMPLES
        from eval_moc import MAX_SENTENCE_WORDS, longest_sentence
        for example in FEW_SHOT_EXAMPLES:
            if example['role'] == 'assistant':
                with self.subTest(answer=example['content'][:60]):
                    self.assertLessEqual(longest_sentence(example['content']), MAX_SENTENCE_WORDS)
                    self.assertNotIn(';', example['content'])


if __name__ == '__main__':
    unittest.main()
