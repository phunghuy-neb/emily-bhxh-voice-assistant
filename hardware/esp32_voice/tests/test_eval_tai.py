import json
import threading
import unittest

from eval_tai import ANSWER, FakeGeminiModels, percentile, run_load, summarize

REWRITE = ('[System]\nViết lại câu hỏi ... Chỉ trả JSON đúng dạng:\n{"cau_hoi_doc_lap": "...", "truy_van": ["..."]}'
           '\n\n[User]\n' + json.dumps({'lich_su': [], 'cau_hoi': 'Tuổi nghỉ hưu năm 2030?'}, ensure_ascii=False))


class FakeGemini(unittest.TestCase):
    def setUp(self):
        self.waits = []
        self.models = FakeGeminiModels(1.5, sleep=self.waits.append)

    def test_rewrite_returns_valid_json_for_the_same_question(self):
        text = self.models.generate_content(model='m', contents=REWRITE, config=None).text
        data = json.loads(text)
        self.assertEqual(data['cau_hoi_doc_lap'], 'Tuổi nghỉ hưu năm 2030?')
        self.assertEqual(data['truy_van'], ['Tuổi nghỉ hưu năm 2030?'])
        self.assertEqual((self.waits, self.models.calls), ([1.5], {'viet_lai': 1}))

    def test_stream_ends_with_stop_and_carries_the_answer(self):
        chunks = list(self.models.generate_content_stream(model='m', contents='[User]\nhỏi', config=None))
        self.assertEqual(''.join(c.text for c in chunks), ANSWER)
        self.assertEqual(chunks[-1].candidates[0].finish_reason, 'STOP')
        self.assertEqual((self.waits, self.models.calls), ([1.5], {'sinh_loi_dap': 1}))

    def test_other_calls_are_counted_apart(self):
        self.models.generate_content(model='m', contents='[User]\nkhác', config=None)
        self.assertEqual(self.models.calls, {'khac': 1})


class Load(unittest.TestCase):
    def test_each_user_asks_every_question_in_its_own_session(self):
        seen = []
        lock = threading.Lock()

        def answer(question, session):
            with lock:
                seen.append((question, session))
            return 'ok'

        records = run_load(answer, ['a', 'b', 'c'], users=2)
        self.assertEqual(len(records), 6)
        self.assertEqual(len({s for _, s in seen}), 6)
        for user in (0, 1):
            self.assertEqual([r['question'] for r in records if r['user'] == user], ['a', 'b', 'c'])
        self.assertTrue(all(r['users'] == 2 and r['error'] == '' for r in records))

    def test_users_really_run_at_the_same_time(self):
        barrier = threading.Barrier(3, timeout=5)

        def answer(question, session):
            barrier.wait()
            return 'ok'

        records = run_load(answer, ['a'], users=3)
        self.assertEqual([r['error'] for r in records], ['', '', ''])

    def test_failure_is_recorded_not_raised(self):
        def answer(question, session):
            raise TimeoutError('chậm')

        self.assertEqual(run_load(answer, ['a'], users=1)[0]['error'], 'TimeoutError')


class Summary(unittest.TestCase):
    def test_percentile_interpolates(self):
        self.assertEqual(percentile([1, 2, 3, 4], 50), 2.5)
        self.assertAlmostEqual(percentile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 90), 9.1)
        self.assertIsNone(percentile([], 50))

    def test_summary_per_user_count(self):
        records = [{'users': 1, 'seconds': s, 'error': '', 'started': 0.0, 'finished': s} for s in (2.0, 4.0)]
        records += [{'users': 2, 'seconds': 6.0, 'error': 'X', 'started': 10.0, 'finished': 16.0}]
        result = summarize(records)
        self.assertEqual(result['1']['requests'], 2)
        self.assertEqual((result['1']['p50'], result['1']['mean']), (3.0, 3.0))
        self.assertEqual(result['1']['wall_seconds'], 4.0)
        self.assertEqual(result['1']['per_minute'], 30.0)
        self.assertEqual((result['2']['errors'], result['2']['p50']), (1, None))


if __name__ == '__main__':
    unittest.main()
