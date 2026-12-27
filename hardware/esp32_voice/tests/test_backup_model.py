"""Gemini quá tải (503) hoặc im quá lâu: hỏi ngay mô hình dự phòng thay vì chờ thử lại nhiều lần (22/12)."""
import sys
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def chunk(text, reason=None):
    return NS(text=text, candidates=[NS(finish_reason=reason)])


class Models:
    def __init__(self, **behaviour):
        self.behaviour, self.calls = behaviour, []

    def _run(self, kwargs):
        self.calls.append(kwargs['model'])
        return self.behaviour[kwargs['model']]()

    def generate_content_stream(self, **kwargs):
        return self._run(kwargs)

    generate_content = generate_content_stream


def busy():
    raise RuntimeError('503 UNAVAILABLE high demand')


def says(text, wait=0.0, then=0.0):
    def run():
        time.sleep(wait)
        yield chunk(text[:3])
        time.sleep(then)
        yield chunk(text[3:], 'STOP')
    return run


@patch('complete_stream.HEDGE_S', .1)
class BackupModelTests(unittest.TestCase):
    def ask(self, models, watcher=None):
        from complete_stream import CompleteModels, watch_text
        with watch_text(watcher):
            return ''.join(c.text for c in CompleteModels(models, backup_model='phu').generate_content_stream(
                model='chinh', contents='hỏi', config=NS()))

    @patch('complete_stream.HEDGE_AGAIN_S', .2)
    def test_both_models_silent_are_asked_once_more(self):
        # Đo 23/12: lượt thường 1-2 giây, nhưng cả hai mô hình đều có lượt kẹt 10-36 giây.
        turns = iter([says('Trả lời kẹt.', wait=1), says('Trả lời lại.')])
        models = Models(chinh=says('Trả lời chính.', wait=1), phu=lambda: next(turns)())
        started = time.monotonic()
        self.assertEqual(self.ask(models), 'Trả lời lại.')
        self.assertLess(time.monotonic() - started, .7)
        self.assertEqual(models.calls, ['chinh', 'phu', 'phu'])

    @patch('complete_stream.HEDGE_AGAIN_S', .2)
    def test_never_more_than_three_requests(self):
        models = Models(chinh=says('Trả lời chính.', wait=.8), phu=says('Trả lời phụ.', wait=2))
        self.assertEqual(self.ask(models), 'Trả lời chính.')
        self.assertEqual(models.calls, ['chinh', 'phu', 'phu'])

    def test_overloaded_backup_is_asked_again_while_the_main_model_is_silent(self):
        turns = iter([busy, says('Trả lời lại.')])
        models = Models(chinh=says('Trả lời chính.', wait=1), phu=lambda: next(turns)())
        started = time.monotonic()
        self.assertEqual(self.ask(models), 'Trả lời lại.')
        self.assertLess(time.monotonic() - started, .7)

    def test_a_longer_wait_may_be_asked_for(self):
        from complete_stream import hedge_after
        models = Models(chinh=says('Trả lời chính.', wait=.25), phu=says('Trả lời phụ.'))
        with hedge_after(1):
            self.assertEqual(self.ask(models), 'Trả lời chính.')
        self.assertEqual(models.calls, ['chinh'])

    def test_overloaded_model_is_replaced_at_once(self):
        models = Models(chinh=busy, phu=says('Trả lời phụ.'))
        with patch('complete_stream.time.sleep') as sleep:
            self.assertEqual(self.ask(models), 'Trả lời phụ.')
        self.assertEqual(sorted(models.calls)[-1], 'phu')
        self.assertLessEqual(len(models.calls), 4)
        self.assertNotIn(1.0, [c.args[0] for c in sleep.call_args_list])

    def test_an_overloaded_main_model_is_tried_again_beside_the_slow_backup(self):
        # Tối 24/12: mô hình chính báo 503 một nửa số lượt, lượt ngay sau thường qua; mô hình dự phòng mất 6-9 giây.
        turns = iter([busy, busy, says('Trả lời chính.')])
        models = Models(chinh=lambda: next(turns)(), phu=says('Trả lời phụ.', wait=1))
        started = time.monotonic()
        self.assertEqual(self.ask(models), 'Trả lời chính.')
        self.assertLess(time.monotonic() - started, .7)
        self.assertEqual(models.calls.count('chinh'), 3)

    def test_healthy_model_is_used_alone(self):
        models = Models(chinh=says('Trả lời chính.'), phu=says('phụ'))
        self.assertEqual(self.ask(models), 'Trả lời chính.')
        self.assertEqual(models.calls, ['chinh'])

    def test_model_already_writing_is_not_replaced(self):
        models = Models(chinh=says('Trả lời chính.', then=.3), phu=says('phụ'))
        self.assertEqual(self.ask(models), 'Trả lời chính.')
        self.assertEqual(models.calls, ['chinh'])

    def test_silent_model_loses_to_the_backup_and_stops_reporting(self):
        seen = []
        models = Models(chinh=says('Trả lời chính.', wait=.5), phu=says('Trả lời phụ.'))
        started = time.monotonic()
        self.assertEqual(self.ask(models, seen.append), 'Trả lời phụ.')
        self.assertLess(time.monotonic() - started, .4)
        time.sleep(.6)
        self.assertEqual(seen, [])

    def test_backup_failing_keeps_waiting_for_the_first(self):
        models = Models(chinh=says('Trả lời chính.', wait=.3), phu=busy)
        self.assertEqual(self.ask(models), 'Trả lời chính.')

    def test_quota_used_up_on_every_key_goes_to_the_backup_model(self):
        # Đổi khóa nằm dưới bước hỏi song song, nên lỗi hạn mức tới được đây là mọi khóa đã hết lượt.
        def quota():
            raise RuntimeError('429 RESOURCE_EXHAUSTED free_tier requests per day')
        models = Models(chinh=quota, phu=says('Trả lời phụ.'))
        self.assertEqual(self.ask(models), 'Trả lời phụ.')
        self.assertEqual(models.calls, ['chinh', 'phu'])

    def test_question_rewriting_uses_the_backup_too(self):
        from complete_stream import CompleteModels
        models = Models(chinh=busy, phu=lambda: 'viết lại')
        self.assertEqual(CompleteModels(models, backup_model='phu').generate_content(
            model='chinh', contents='hỏi', config=NS()), 'viết lại')


class ExtraWordsTests(unittest.TestCase):
    def extra(self, text, heard):
        from pc_ai import extra_words
        return extra_words(text, heard)

    def test_babble_after_a_long_passage_is_counted(self):
        text = 'mười lăm năm đóng bảo hiểm xã hội, sau đó cứ thêm mỗi năm đóng thì tính thêm một phần trăm.'
        clean = '15 năm đóng bảo hiểm xã hội sau đó cứ thêm mỗi năm đóng thì tính thêm 1%.'
        self.assertEqual(self.extra(text, clean), 0)
        self.assertEqual(self.extra(text, clean[:-1] + ' xì khí xì nghỉ nghỉ.'), 5)

    def test_misheard_words_are_not_babble(self):
        self.assertEqual(self.extra('Bạn có muốn biết thêm gì không?', 'bạn có muốn viết thêm gì không.'), 0)
        self.assertEqual(self.extra('Mức hưởng là bốn mươi phần trăm.', 'bước hưởng là bốn mươi phần chăm.'), 0)


if __name__ == '__main__':
    unittest.main()
