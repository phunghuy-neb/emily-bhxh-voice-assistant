"""Công cụ đo nhánh bộ tính: chọn bộ đề công khai, ghi/phát lại phản hồi trích, đếm lý do."""
import json
import tempfile
import unittest
from pathlib import Path

import eval_bo_tinh
from tests.test_legal_calc_flow import QUESTION, SEX, YEAR, extraction
from tests.test_legal_calc_extract import FakeGemini


class PublicSetTests(unittest.TestCase):
    def test_public_set_has_75_questions_and_98_turns(self):
        rows = eval_bo_tinh.public_rows()
        self.assertEqual(len(rows), 75)
        self.assertEqual(sum(1 + len(r.get('history', [])) for r in rows), 98)
        self.assertEqual(len({r['id'] for r in rows}), 75)


class CacheTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / 'dem.jsonl'

    def tearDown(self):
        self.tmp.cleanup()

    def request(self, question):
        return {'contents': json.dumps({'cau_hoi': question}, ensure_ascii=False),
                'system_instruction': 'hướng dẫn', 'schema': {'type': 'object'}}

    def test_records_reply_then_replays_offline_without_calling(self):
        real = FakeGemini({'bai_toan': 'none'})
        online = eval_bo_tinh.CachingClient(self.path, real)
        first = online.generate_structured(**self.request('câu một'))
        self.assertEqual(len(real.calls), 1)
        offline = eval_bo_tinh.CachingClient(self.path, None)
        again = offline.generate_structured(**self.request('câu một'))
        self.assertEqual(again.text, first.text)
        self.assertEqual(getattr(again.candidates[0].finish_reason, 'value', again.candidates[0].finish_reason),
                         'STOP')
        self.assertEqual((offline.calls, offline.hits, offline.misses), (0, 1, 0))

    def test_offline_miss_raises_and_is_counted(self):
        offline = eval_bo_tinh.CachingClient(self.path, None)
        with self.assertRaises(RuntimeError):
            offline.generate_structured(**self.request('chưa ghi'))
        self.assertEqual(offline.misses, 1)

    def test_service_error_is_recorded_and_replayed_as_error(self):
        online = eval_bo_tinh.CachingClient(self.path, FakeGemini(TimeoutError('quá hạn')))
        with self.assertRaises(RuntimeError):
            online.generate_structured(**self.request('lỗi'))
        offline = eval_bo_tinh.CachingClient(self.path, None)
        with self.assertRaises(RuntimeError):
            offline.generate_structured(**self.request('lỗi'))
        self.assertEqual(offline.misses, 0)

    def test_drop_errors_keeps_only_replies(self):
        eval_bo_tinh.CachingClient(self.path, FakeGemini({'bai_toan': 'none'})).generate_structured(
            **self.request('được'))
        try:
            eval_bo_tinh.CachingClient(self.path, FakeGemini(TimeoutError('x'))).generate_structured(
                **self.request('lỗi'))
        except RuntimeError:
            pass
        self.assertEqual(eval_bo_tinh.drop_errors(self.path), 1)
        self.assertEqual(len(self.path.read_text(encoding='utf-8').splitlines()), 1)


class ReplayTests(unittest.TestCase):
    def test_counts_turns_that_use_the_calculator(self):
        rows = [{'id': 'X1', 'group': 'tra_cuu', 'question': QUESTION,
                 'must_include': [['57 tuổi']], 'must_not_include': []}]
        report = eval_bo_tinh.replay(rows, FakeGemini(extraction(YEAR, SEX)))
        turn = report['turns'][0]
        self.assertEqual((turn['route'], turn['reason']), ('calculator', 'verified'))
        self.assertTrue(turn['correct'])
        self.assertEqual(report['summary']['final_route'], {'calculator': 1})
        self.assertEqual(report['summary']['calculator_correct'], 1)

    def test_stub_answer_is_never_scored_as_correct(self):
        rows = [{'id': 'X2', 'group': 'tra_cuu', 'question': 'Thủ tục hưởng chế độ ốm đau gồm gì?',
                 'must_include': [['công thức']], 'must_not_include': []}]
        report = eval_bo_tinh.replay(rows, FakeGemini({'bai_toan': 'none', 'chu_the': 'self', 'du_kien': [],
                                                        'truy_van': ['thủ tục ốm đau']}))
        turn = report['turns'][0]
        self.assertEqual(turn['route'], 'legacy')
        self.assertIsNone(turn['correct'])

    def test_recorded_legacy_answers_replace_the_stub_and_are_scored(self):
        rows = [{'id': 'X3', 'group': 'tra_cuu', 'question': 'Thủ tục hưởng chế độ ốm đau gồm gì?',
                 'must_include': [['giấy ra viện']], 'must_not_include': []}]
        none = FakeGemini({'bai_toan': 'none', 'chu_the': 'self', 'du_kien': [], 'truy_van': ['thủ tục ốm đau']})
        report = eval_bo_tinh.replay(rows, none, candidates={('X3', 0): 'Cần giấy ra viện.'})
        turn = report['turns'][0]
        self.assertEqual((turn['route'], turn['answer'], turn['correct']), ('legacy', 'Cần giấy ra viện.', True))


class CandidateFileTests(unittest.TestCase):
    def test_keys_are_question_id_and_turn(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'ung-vien.json'
            path.write_text(json.dumps({'M6-02|0': 'Còn thiếu 6 tháng.', 'H001|1': 'Nam 61 tuổi 6 tháng.'}),
                            encoding='utf-8')
            self.assertEqual(eval_bo_tinh.load_candidates(path),
                             {('M6-02', 0): 'Còn thiếu 6 tháng.', ('H001', 1): 'Nam 61 tuổi 6 tháng.'})


if __name__ == '__main__':
    unittest.main()
