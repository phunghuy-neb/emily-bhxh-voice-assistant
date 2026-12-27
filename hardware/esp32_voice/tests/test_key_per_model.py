"""23/12: mô hình dự phòng hết lượt ở khóa đang dùng thì 156/156 lần hỏi bị từ chối, dù năm khóa khác còn lượt."""
import sys
import time
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from complete_stream import watch_text
from key_fallback import gemini_with_keys

DAY = '429 RESOURCE_EXHAUSTED quotaId: GenerateRequestsPerDayPerProjectPerModel-FreeTier'
MINUTE = '429 RESOURCE_EXHAUSTED quotaId: GenerateRequestsPerMinutePerProjectPerModel-FreeTier. Please retry in 5s.'


def chunk(text, reason=None):
    return NS(text=text, candidates=[NS(finish_reason=reason)])


class Key:
    """Một khóa: ``left`` là lỗi hạn mức theo mô hình, ``slow`` là số giây mô hình im lặng."""
    def __init__(self, name, left=None, slow=None):
        self.name, self.left, self.slow, self.calls = name, left or {}, slow or {}, []
        self.models = self

    def generate_content_stream(self, model, **_):
        self.calls.append(model)
        if model in self.left:
            raise RuntimeError(self.left[model])
        time.sleep(self.slow.get(model, 0))
        yield chunk(f'{self.name} ')
        yield chunk(model, 'STOP')

    def generate_content(self, model, **_):
        return ''.join(part.text for part in self.generate_content_stream(model))


@patch('complete_stream.HEDGE_S', .1)
class KeyPerModelTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 23, 6, tzinfo=ZoneInfo('America/Los_Angeles')).timestamp()

    def client(self, *keys, paid=None):
        return gemini_with_keys(keys, paid, 'phu', clock=lambda: self.now, sleep=self.fail)

    def ask(self, client):
        return ''.join(part.text for part in client.models.generate_content_stream(model='chinh', contents='hỏi', config=NS()))

    def test_backup_model_moves_to_a_key_that_still_has_it(self):
        used, fresh = Key('k9', left={'phu': DAY}, slow={'chinh': 1}), Key('k10')
        started = time.monotonic()
        self.assertEqual(self.ask(self.client(used, fresh)), 'k10 phu')
        self.assertLess(time.monotonic() - started, .6)

    def test_rewriting_the_question_moves_the_backup_model_too(self):
        used, fresh = Key('k9', left={'phu': DAY}, slow={'chinh': 1}), Key('k10')
        answer = self.client(used, fresh).models.generate_content(model='chinh', contents='hỏi', config=NS())
        self.assertEqual(answer, 'k10 phu')

    def test_a_key_out_of_the_backup_model_still_serves_the_main_one(self):
        used, fresh = Key('k9', left={'phu': DAY}, slow={'chinh': .3}), Key('k10', left={'phu': DAY})
        client = self.client(used, fresh)
        self.assertEqual(self.ask(client), 'k9 chinh')
        self.assertEqual(self.ask(client), 'k9 chinh')

    def test_an_exhausted_pair_is_not_asked_again(self):
        used, fresh = Key('k1', left={'chinh': DAY}), Key('k2')
        client = self.client(used, fresh)
        for _ in range(3):
            self.assertEqual(self.ask(client), 'k2 chinh')
        self.assertEqual(used.calls, ['chinh'])

    def test_after_an_hour_nobody_waits_for_keys_that_ran_out(self):
        used, fresh = [Key(f'k{number}', left={'chinh': DAY}) for number in range(1, 10)], Key('k10')
        client = self.client(*used, fresh)
        self.ask(client)
        self.now += 3601
        self.assertEqual(self.ask(client), 'k10 chinh')
        self.assertEqual([key.calls for key in used], [['chinh']] * 9)

    def test_a_key_that_recovered_is_used_when_the_others_run_out(self):
        early, last = Key('k3', left={'chinh': DAY}), Key('k10')
        client = self.client(early, last)
        self.ask(client)
        self.now += 3601
        early.left, last.left = {}, {'chinh': DAY}
        self.assertEqual(self.ask(client), 'k3 chinh')

    def test_after_the_daily_reset_the_first_key_is_first_again(self):
        first, second = Key('k1', left={'chinh': DAY}), Key('k2')
        client = self.client(first, second)
        self.ask(client)
        first.left = {}
        self.now += 24 * 3600
        self.assertEqual(self.ask(client), 'k1 chinh')

    def test_main_model_out_on_every_key_leaves_the_backup_model(self):
        keys = Key('k1', left={'chinh': DAY}), Key('k2', left={'chinh': DAY, 'phu': DAY})
        self.assertEqual(self.ask(self.client(*keys)), 'k1 phu')

    def test_minute_limit_moves_on_without_waiting(self):
        started = time.monotonic()
        self.assertEqual(self.ask(self.client(Key('k1', left={'chinh': MINUTE}), Key('k2'))), 'k2 chinh')
        self.assertLess(time.monotonic() - started, .5)

    def test_minute_limit_ends_after_the_delay_gemini_gives(self):
        first, second = Key('k1', left={'chinh': MINUTE}), Key('k2')
        client = self.client(first, second)
        self.ask(client)
        first.left = {}
        self.assertEqual(self.ask(client), 'k2 chinh')
        self.now += 7
        self.assertEqual(self.ask(client), 'k1 chinh')

    def test_all_keys_at_the_minute_limit_wait_once_then_answer(self):
        out = {'chinh': MINUTE, 'phu': MINUTE}
        keys, waits = [Key('k1', left=out), Key('k2', left=out)], []

        def sleep(seconds):
            waits.append(seconds)
            self.now += seconds
            for key in keys:
                key.left = {}
        client = gemini_with_keys(keys, None, 'phu', clock=lambda: self.now, sleep=sleep)
        with patch('complete_stream.time.sleep'):
            self.assertEqual(self.ask(client), 'k1 chinh')
        self.assertEqual(waits, [6.0])

    def test_everything_out_reports_the_quota(self):
        out = {'chinh': DAY, 'phu': DAY}
        with self.assertRaisesRegex(RuntimeError, 'PerDay'):
            self.ask(self.client(Key('k1', left=out), Key('k2', left=out)))

    def test_a_busy_minute_is_shared_with_the_next_keys(self):
        # 24/12: dồn hết vào một khóa tới khi chạm hạn mức phút thì các lượt song song bị từ chối.
        first, second, paid = Key('k1'), Key('k2'), Key('tra')
        client = self.client(first, second, paid=paid)
        for _ in range(20):
            self.ask(client)
        self.assertEqual((len(first.calls), len(second.calls), paid.calls), (10, 10, []))
        self.now += 61
        self.assertEqual(self.ask(client), 'k1 chinh')

    def test_paid_key_is_the_last_resort(self):
        out, paid = {'chinh': DAY, 'phu': DAY}, Key('mua')
        client = self.client(Key('k1', left=out), Key('k2'), paid=paid)
        self.assertEqual(self.ask(client), 'k2 chinh')
        self.assertEqual(paid.calls, [])

    def test_backup_model_never_spends_the_paid_key(self):
        paid = Key('mua')
        client = self.client(Key('k1', left={'phu': DAY}, slow={'chinh': .3}), paid=paid)
        self.assertEqual(self.ask(client), 'k1 chinh')
        self.assertEqual(paid.calls, [])

    def test_paid_key_answers_when_every_free_key_is_out(self):
        self.assertEqual(self.ask(self.client(Key('k1', left={'chinh': DAY}), paid=Key('mua'))), 'mua chinh')

    def test_other_errors_do_not_use_up_the_other_keys(self):
        broken, other = Key('k1', left={'chinh': '400 INVALID_ARGUMENT'}), Key('k2')
        with self.assertRaisesRegex(RuntimeError, '400'):
            self.ask(self.client(broken, other))
        self.assertEqual(other.calls, [])

    def test_text_is_reported_while_it_is_being_written(self):
        seen = []
        with watch_text(seen.append):
            self.ask(self.client(Key('k1')))
        self.assertEqual(seen, ['k1 ', 'k1 chinh'])


if __name__ == '__main__':
    unittest.main()
