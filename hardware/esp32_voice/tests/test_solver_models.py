"""Đường gọi thẳng từng mô hình của bộ giải: không để mô hình dự phòng lặng lẽ thay mô hình được hỏi."""
import importlib.util
import os
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch

HAS_SDK = importlib.util.find_spec('google') is not None and importlib.util.find_spec('google.genai') is not None


class Pool:
    def __init__(self):
        self.asked, self.models = [], self

    def generate_content(self, **request):
        self.asked.append(request)
        return NS(text='{"tinh": false}')


def piece(text, end=None):
    """Một mẩu của lời đáp viết dần; mẩu cuối mới có lý do dừng."""
    return NS(candidates=[NS(content=NS(parts=[NS(text=text, thought=None)]), finish_reason=end)])


@unittest.skipUnless(HAS_SDK, 'cần google-genai')
class SolverModelsTests(unittest.TestCase):
    def test_each_model_is_asked_by_its_own_name(self):
        from solver_models import SolverModels
        pool = Pool()
        models = SolverModels(pool, 'manh', ('nhe1', 'nhe2'), 'minimal')
        for name in ('manh', 'nhe1', 'nhe2'):
            self.assertEqual(models.ask(name, 'luật', 'hỏi', .3, 5000), '{"tinh": false}')
        self.assertEqual([request['model'] for request in pool.asked], ['manh', 'nhe1', 'nhe2'])
        config = pool.asked[0]['config']
        self.assertEqual((config.temperature, config.max_output_tokens, config.response_mime_type), (.3, 5000, 'application/json'))
        self.assertEqual([request['config'].thinking_config.thinking_level.value.lower() for request in pool.asked], ['minimal', 'low', 'low'])
        self.assertIn('luật', pool.asked[0]['contents'])

    def test_the_strong_model_comes_from_the_environment(self):
        from solver_models import strong_from_env
        with patch.dict(os.environ, {'ASTROBOT_GEMINI_STRONG_MODEL': 'gemini-3.5-flash', 'ASTROBOT_GEMINI_STRONG_THINKING': 'minimal'}):
            self.assertEqual(strong_from_env(), ('gemini-3.5-flash', 'minimal'))
        with patch.dict(os.environ, {'ASTROBOT_GEMINI_STRONG_MODEL': ''}):
            self.assertEqual(strong_from_env()[0], '')
        with patch.dict(os.environ):
            os.environ.pop('ASTROBOT_GEMINI_STRONG_MODEL', None)
            self.assertEqual(strong_from_env()[0], 'gemini-3-flash-preview')


class Seller(Pool):
    """Khóa trả phí giả; ``error`` là lỗi trả về ở mọi lượt."""
    def __init__(self, error=None):
        super().__init__()
        self.error = error

    def generate_content(self, **request):
        super().generate_content(**request)
        if self.error:
            raise self.error
        return NS(text='tra phi')

    def generate_content_stream(self, **request):
        self.asked.append(request)
        if self.error:
            raise self.error
        yield from self.pieces()

    def pieces(self):
        yield piece('tra ')
        yield piece('phi', 'STOP')


@unittest.skipUnless(HAS_SDK, 'cần google-genai')
class PaidStrongModelTests(unittest.TestCase):
    def build(self, error=None, **more):
        from solver_models import PaidModel, SolverModels
        self.now = 100.0
        self.pool, self.seller = Pool(), Seller(error)
        paid = PaidModel(self.seller, 'helium', clock=lambda: self.now, **more)
        return SolverModels(self.pool, 'manh', ('nhe1', 'nhe2'), 'low', paid=paid)

    def test_the_strong_seat_uses_the_paid_model_with_priority(self):
        self.assertEqual(self.build().ask('manh', 'luật', 'hỏi', .3, 5000), 'tra phi')
        request, = self.seller.asked
        config = request['config']
        self.assertEqual((request['model'], config.thinking_config.thinking_level.value.lower(), config.service_tier.value.lower()), ('helium', 'minimal', 'priority'))
        self.assertEqual((config.temperature, config.max_output_tokens), (.3, 5000))
        self.assertEqual(self.pool.asked, [])

    def test_priority_can_be_turned_off(self):
        self.build(priority=False).ask('manh', 'luật', 'hỏi', .3, 5000)
        self.assertIsNone(self.seller.asked[0]['config'].service_tier)

    def test_light_models_never_spend_the_paid_key(self):
        models = self.build()
        for name in ('nhe1', 'nhe2'):
            models.ask(name, 'luật', 'hỏi', .3, 5000)
        self.assertEqual((self.seller.asked, [request['model'] for request in self.pool.asked]), ([], ['nhe1', 'nhe2']))

    def test_a_failing_paid_key_falls_back_to_the_free_strong_model_and_rests(self):
        models = self.build(RuntimeError('500 get_channel_failed'))
        with self.assertLogs('astrobot.gemini', 'WARNING'):
            self.assertEqual(models.ask('manh', 'luật', 'hỏi', .3, 5000), '{"tinh": false}')
        models.ask('manh', 'luật', 'hỏi', .3, 5000)
        self.assertEqual((len(self.seller.asked), [request['model'] for request in self.pool.asked]), (1, ['manh', 'manh']))
        self.now += 61
        with self.assertLogs('astrobot.gemini', 'WARNING'):
            models.ask('manh', 'luật', 'hỏi', .3, 5000)
        self.assertEqual(len(self.seller.asked), 2)

    def test_one_hang_does_not_bench_the_paid_key(self):
        models = self.build(TimeoutError('The read operation timed out'))
        with self.assertLogs('astrobot.gemini', 'WARNING'):
            models.ask('manh', 'luật', 'hỏi', .3, 5000)
        self.seller.error = None
        self.assertEqual(models.ask('manh', 'luật', 'hỏi', .3, 5000), 'tra phi')
        self.seller.error = TimeoutError('The read operation timed out')
        with self.assertLogs('astrobot.gemini', 'WARNING'):
            for _ in range(3):
                models.ask('manh', 'luật', 'hỏi', .3, 5000)
        self.assertEqual(len(self.seller.asked), 4)

    def test_two_calls_of_one_question_are_one_hang(self):
        # Đo 25/12: câu 2.4 gửi hai lượt chồng nhau, cả hai quá giờ, thế là Helium bị bỏ suốt bốn câu sau.
        from complete_stream import question_started
        models = self.build(TimeoutError('The read operation timed out'))
        def ask(question):
            token = question_started.set(question)
            try:
                with self.assertLogs('astrobot.gemini', 'WARNING'):
                    models.ask('manh', 'luật', 'hỏi', .3, 5000)
            finally:
                question_started.reset(token)
        ask(1.0), ask(1.0)
        self.assertTrue(models.paid.ready())
        ask(2.0)
        self.assertFalse(models.paid.ready())
        self.now += 21
        self.assertTrue(models.paid.ready())

    def test_a_late_hang_of_an_answered_question_is_not_held_against_the_next(self):
        from complete_stream import question_started
        models = self.build()
        for question, error in ((1.0, None), (1.0, TimeoutError('timed out')), (2.0, TimeoutError('timed out'))):
            self.seller.error = error
            token = question_started.set(question)
            try:
                models.ask('manh', 'luật', 'hỏi', .3, 5000)
            finally:
                question_started.reset(token)
        self.assertTrue(models.paid.ready())

    def test_it_says_when_the_paid_model_has_begun_to_write(self):
        from solver_models import Progress, writing
        models, begun, seen = self.build(), Progress(), []
        def pieces():
            seen.append(begun.going())
            yield piece('a')
            seen.append(begun.going())
            yield piece('b', 'STOP')
        self.seller.pieces = pieces
        token = writing.set(begun)
        try:
            self.assertEqual(models.ask('manh', 'luật', 'hỏi', .3, 5000), 'ab')
        finally:
            writing.reset(token)
        self.assertEqual(seen, [False, True])

    def test_empty_pieces_and_thoughts_are_not_writing(self):
        from solver_models import Progress, writing
        models, progress = self.build(), Progress()
        thought = piece('nghĩ')
        thought.candidates[0].content.parts[0].thought = True
        self.seller.pieces = lambda: iter([NS(candidates=None), piece(''), thought, NS(candidates=[NS(content=None, finish_reason=None)])])
        token = writing.set(progress)
        try:
            with self.assertLogs('astrobot.gemini', 'WARNING'):
                models.ask('manh', 'luật', 'hỏi', .3, 5000)
        finally:
            writing.reset(token)
        self.assertIsNone(progress.at)

    def test_it_stops_reading_once_the_question_is_answered(self):
        from solver_models import OutOfTime, Progress, writing
        models, progress, read = self.build(), Progress(), []
        def pieces():
            for word in 'abcdef':
                read.append(word)
                progress.stopped = word == 'b'
                yield piece(word)
        self.seller.pieces = pieces
        token = writing.set(progress)
        try:
            with self.assertRaises(OutOfTime):
                models.ask('manh', 'luật', 'hỏi', .3, 5000)
        finally:
            writing.reset(token)
        self.assertEqual(read, ['a', 'b'])
        self.assertTrue(models.paid.ready())

    def test_an_answer_cut_off_midway_is_not_used(self):
        models = self.build()
        self.seller.pieces = lambda: iter([piece('{"tinh": tr')])
        with self.assertLogs('astrobot.gemini', 'WARNING'):
            self.assertEqual(models.ask('manh', 'luật', 'hỏi', .3, 5000), '{"tinh": false}')
        self.assertTrue(models.paid.ready())

    def test_a_full_page_is_not_a_finished_answer(self):
        models = self.build()
        self.seller.pieces = lambda: iter([piece('{"tinh": true}', 'MAX_TOKENS')])
        with self.assertLogs('astrobot.gemini', 'WARNING'):
            self.assertEqual(models.ask('manh', 'luật', 'hỏi', .3, 5000), '{"tinh": false}')

    def test_a_line_dropped_midway_is_cut_off_not_a_dead_service(self):
        def pieces():
            yield piece('{"ti')
            raise RuntimeError('peer closed connection without sending complete message body')
        models = self.build()
        self.seller.pieces = pieces
        with self.assertLogs('astrobot.gemini', 'WARNING'):
            models.ask('manh', 'luật', 'hỏi', .3, 5000)
        self.assertTrue(models.paid.ready())

    def test_with_no_free_calls_left_a_dropped_line_may_be_asked_again(self):
        from key_fallback import NoKeyLeft
        from solver_models import CutOff
        models = self.build()
        self.pool.generate_content = lambda **_: (_ for _ in ()).throw(NoKeyLeft('manh', 'day'))
        self.seller.pieces = lambda: iter([piece('{"ti')])
        with self.assertLogs('astrobot.gemini', 'WARNING'), self.assertRaises(CutOff):
            models.ask('manh', 'luật', 'hỏi', .3, 5000)
        self.seller.error = RuntimeError('401 hết tiền')
        with self.assertLogs('astrobot.gemini', 'WARNING'), self.assertRaises(NoKeyLeft):
            models.ask('manh', 'luật', 'hỏi', .3, 5000)

    def test_a_resting_paid_key_works_on_when_no_free_call_is_left(self):
        # Đo 25/12: Helium nghỉ 20 giây vì treo, khóa miễn phí đã cạn, thế là các câu sau chỉ còn bản nhẹ và đáp sai.
        from key_fallback import NoKeyLeft
        models = self.build(TimeoutError('timed out'))
        def none_left(**_):
            raise NoKeyLeft('manh', 'day')
        self.pool.generate_content = none_left
        for _ in range(3):
            with self.assertLogs('astrobot.gemini', 'WARNING'), self.assertRaises(TimeoutError):
                models.ask('manh', 'luật', 'hỏi', .3, 5000)
        self.assertEqual(len(self.seller.asked), 3)
        self.seller.error = None
        self.assertEqual(models.ask('manh', 'luật', 'hỏi', .3, 5000), 'tra phi')
        self.assertTrue(models.paid.ready())
        # Bị từ chối (hết tiền, sai khóa) thì gọi nữa cũng vô ích.
        self.seller.error = RuntimeError('401 hết tiền')
        for _ in range(2):
            with self.assertRaises(NoKeyLeft):
                models.ask('manh', 'luật', 'hỏi', .3, 5000)
        self.assertEqual(len(self.seller.asked), 5)

    def test_running_out_of_time_while_writing_is_not_a_hang(self):
        import time
        from complete_stream import request_deadline
        from solver_models import OutOfTime
        models = self.build()
        def pieces():
            yield piece('a')
            time.sleep(.08)
            yield piece('b')
            yield piece('c', 'STOP')
        self.seller.pieces = pieces
        for _ in range(3):
            with self.assertRaises(OutOfTime), request_deadline(time.monotonic() + .05):
                models.ask('manh', 'luật', 'hỏi', .3, 5000)
        self.assertTrue(models.paid.ready())
        self.assertEqual(self.pool.asked, [])

    def test_the_warning_does_not_show_the_key(self):
        models = self.build(RuntimeError('401 sk-abcdefghijkl1234 sai'))
        with self.assertLogs('astrobot.gemini', 'WARNING') as logs:
            models.ask('manh', 'luật', 'hỏi', .3, 5000)
        self.assertNotIn('abcdefghijkl', ' '.join(logs.output))

    def test_only_the_key_has_to_be_filled_in(self):
        from solver_models import paid_from_env
        with patch.dict(os.environ):
            for name in [name for name in os.environ if name.startswith('ASTROBOT_GEMINI_PAID')]:
                del os.environ[name]
            self.assertIsNone(paid_from_env(None))
            paid = paid_from_env(Seller())
            self.assertEqual((paid.model, paid.thinking, paid.priority), ('gemini-4-helium', 'minimal', True))
            os.environ.update(ASTROBOT_GEMINI_PAID_MODEL='khac', ASTROBOT_GEMINI_PAID_THINKING='low', ASTROBOT_GEMINI_PAID_PRIORITY='0')
            paid = paid_from_env(Seller())
            self.assertEqual((paid.model, paid.thinking, paid.priority), ('khac', 'low', False))


if __name__ == '__main__':
    unittest.main()
