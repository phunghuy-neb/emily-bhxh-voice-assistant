"""Mô hình mạnh có ít lượt: 5 lượt/phút và 20 lượt/ngày mỗi khóa, nên chọn khóa chặt hơn và nhớ qua lần khởi động lại."""
import json
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace as NS
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from complete_stream import is_quota_exhausted, is_transient
from key_fallback import KeyPool, NoKeyLeft, QuotaBook

DAY = '429 RESOURCE_EXHAUSTED quotaId: GenerateRequestsPerDayPerProjectPerModel-FreeTier'
MINUTE = '429 RESOURCE_EXHAUSTED quotaId: GenerateRequestsPerMinutePerProjectPerModel-FreeTier. Please retry in 40s.'
BURST = "429 RESOURCE_EXHAUSTED. {'error': {'code': 429, 'message': 'Resource has been exhausted (e.g. check quota).', 'status': 'RESOURCE_EXHAUSTED'}}"


class Key:
    def __init__(self, name, *errors):
        self.name, self.errors, self.calls = name, list(errors), 0
        self.models = self

    def generate_content(self, **_):
        self.calls += 1
        if self.errors:
            raise RuntimeError(self.errors.pop(0))
        return self.name


class StrongKeyTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 24, 6, tzinfo=ZoneInfo('America/Los_Angeles')).timestamp()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'so.json'

    def pool(self, *keys, paid=None, limit=(4, 20)):
        return KeyPool(keys, paid, clock=lambda: self.now, limits={'manh': limit},
                       book=QuotaBook(self.path, [f'bi-mat-{key.name}' for key in keys]))

    def ask(self, pool, model='manh'):
        return pool.models.generate_content(model=model, contents='hỏi')

    def test_a_key_gives_at_most_four_calls_a_minute(self):
        keys = Key('k1'), Key('k2')
        pool = self.pool(*keys)
        for _ in range(8):
            self.ask(pool)
        self.assertEqual([key.calls for key in keys], [4, 4])
        with self.assertRaises(NoKeyLeft) as caught:
            self.ask(pool)
        self.assertEqual(caught.exception.quota, 'minute')
        self.now += 61
        self.ask(pool)

    def test_the_other_models_keep_their_own_limit(self):
        key = Key('k1')
        pool = self.pool(key)
        for _ in range(12):
            self.ask(pool, 'nhẹ')
        self.assertEqual(key.calls, 12)

    def test_two_calls_in_a_row_use_different_keys(self):
        pool = self.pool(Key('k1'), Key('k2'), Key('k3'))
        self.assertEqual(len({self.ask(pool) for _ in range(3)}), 3)

    def test_an_overloaded_or_refused_key_gives_way_at_once(self):
        for error in ('503 UNAVAILABLE high demand', '504 DEADLINE_EXCEEDED', MINUTE, DAY, BURST):
            with self.subTest(error=error):
                self.path.unlink(missing_ok=True)
                self.assertEqual(self.ask(self.pool(Key('k1', error), Key('k2'))), 'k2')

    def test_a_key_google_does_not_serve_is_left_alone(self):
        refused = "403 PERMISSION_DENIED. {'error': {'code': 403, 'message': 'The Gemini API free tier is not available for this project.'}}"
        for model in ('manh', 'nhẹ'):
            with self.subTest(model=model):
                self.path.unlink(missing_ok=True)
                bad = Key('k1', refused)
                pool = self.pool(bad, Key('k2'))
                self.assertEqual([self.ask(pool, model) for _ in range(4)], ['k2'] * 4)
                self.assertEqual(bad.calls, 1)

    def test_a_wrong_request_is_not_sent_to_every_key(self):
        keys = Key('k1', '400 INVALID_ARGUMENT'), Key('k2')
        with self.assertRaisesRegex(RuntimeError, '400'):
            self.ask(self.pool(*keys))
        self.assertEqual(keys[1].calls, 0)

    def test_a_restart_still_knows_which_keys_ran_out_today(self):
        self.ask(self.pool(Key('k1', DAY), Key('k2')))
        first, second = Key('k1'), Key('k2')
        self.assertEqual(self.ask(self.pool(first, second)), 'k2')
        self.assertEqual(first.calls, 0)

    def test_a_restart_still_knows_how_many_calls_were_spent(self):
        self.ask(self.pool(Key('k1'), limit=(4, 2)))
        self.ask(self.pool(Key('k1'), limit=(4, 2)))
        with self.assertRaises(NoKeyLeft) as caught:
            self.ask(self.pool(Key('k1'), limit=(4, 2)))
        self.assertEqual(caught.exception.quota, 'day')

    def test_the_quota_comes_back_at_midnight_pacific(self):
        pool = self.pool(Key('k1', DAY))
        with self.assertRaises(NoKeyLeft):
            self.ask(pool)
        self.now += 17 * 3600
        with self.assertRaises(NoKeyLeft):
            self.ask(pool)
        self.now += 3601  # 00:00 ở California là 15:00 ở Việt Nam
        self.assertEqual(self.ask(pool), 'k1')

    def test_a_key_that_ran_out_just_before_midnight_is_back_right_after(self):
        self.now += 18 * 3600 - 60
        pool = self.pool(Key('k1', DAY))
        with self.assertRaises(NoKeyLeft):
            self.ask(pool)
        self.now += 120
        self.assertEqual(self.ask(pool), 'k1')

    def test_a_restart_does_not_try_the_light_models_on_empty_keys_again(self):
        self.ask(self.pool(Key('k1', DAY), Key('k2')), 'nhẹ')
        first = Key('k1')
        self.assertEqual(self.ask(self.pool(first, Key('k2')), 'nhẹ'), 'k2')
        self.assertEqual(first.calls, 0)
        # Khóa kia cũng hết thì khóa cũ vẫn được thử lại sau một giờ, như trước.
        self.now += 3601
        self.assertEqual(self.ask(self.pool(first, Key('k2', DAY)), 'nhẹ'), 'k1')

    def test_a_failed_call_is_not_counted_as_spent(self):
        self.ask(self.pool(Key('k1', '503 UNAVAILABLE', '503 UNAVAILABLE'), Key('k2'), limit=(4, 1)))
        self.assertEqual(self.ask(self.pool(Key('k1'), Key('k2'), limit=(4, 1))), 'k1')

    def test_the_file_never_holds_a_key(self):
        self.ask(self.pool(Key('k1', DAY), Key('k2')))
        self.assertNotIn('bi-mat', self.path.read_text())
        self.assertTrue(json.loads(self.path.read_text()))

    def test_a_new_key_does_not_shift_what_is_known_of_the_others(self):
        self.ask(self.pool(Key('k1', DAY), Key('k2')))
        old = Key('k1')
        self.ask(self.pool(Key('k0'), old))
        self.assertEqual(old.calls, 0)

    def test_a_broken_file_does_not_stop_emily(self):
        self.path.write_text('{hỏng')
        self.assertEqual(self.ask(self.pool(Key('k1'))), 'k1')

    def test_the_paid_key_is_never_used(self):
        paid = Key('trả phí')
        with self.assertRaises(NoKeyLeft):
            self.ask(self.pool(Key('k1', DAY), paid=paid))
        self.assertEqual(paid.calls, 0)

    def test_the_light_model_goes_to_the_paid_key_when_the_free_ones_cannot_serve(self):
        # Đo 25/12: 34 trên 86 lượt gọi 3.5-flash-lite bị từ chối vì hết lượt hoặc quá tải.
        paid = Key('trả phí')
        self.assertEqual(self.ask(self.pool(Key('k1', DAY), Key('k2', DAY), paid=paid), 'nhẹ'), 'trả phí')
        self.assertEqual(self.ask(self.pool(Key('k3', '503 UNAVAILABLE'), Key('k4'), paid=paid), 'nhẹ'), 'trả phí')
        self.assertEqual(self.ask(self.pool(Key('k5'), paid=paid), 'nhẹ'), 'k5')
        self.assertEqual(paid.calls, 2)

    def test_a_wrong_request_does_not_spend_the_paid_key(self):
        paid = Key('trả phí')
        with self.assertRaisesRegex(RuntimeError, '400'):
            self.ask(self.pool(Key('k1', '400 INVALID_ARGUMENT'), paid=paid), 'nhẹ')
        self.assertEqual(paid.calls, 0)

    def test_a_model_kept_free_never_spends_the_paid_key(self):
        paid = Key('trả phí')
        pool = KeyPool([Key('k1', '503 UNAVAILABLE')], paid, free_only='nhẹ 2', clock=lambda: self.now)
        with self.assertRaisesRegex(RuntimeError, '503'):
            self.ask(pool, 'nhẹ 2')
        self.assertEqual(paid.calls, 0)

    def test_a_burst_refusal_moves_the_light_models_too(self):
        self.assertEqual(is_quota_exhausted(RuntimeError(BURST)), 'burst')
        self.assertTrue(is_transient(RuntimeError(BURST)))
        self.assertEqual(self.ask(self.pool(Key('k1', BURST), Key('k2')), 'nhẹ'), 'k2')


if __name__ == '__main__':
    unittest.main()
