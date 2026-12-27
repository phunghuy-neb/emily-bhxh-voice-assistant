"""Nhớ điểm đã chấm để không chấm lại cùng một cặp câu hỏi và đoạn luật."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from score_cache import remember_scores


class FakeModel:
    def __init__(self):
        self.calls = []

    def predict(self, pairs, batch_size=32, show_progress_bar=None):
        self.calls.append((list(pairs), batch_size))
        return [len(query) + len(text) / 100 for query, text in pairs]


class ScoreCacheTests(unittest.TestCase):
    def test_only_new_pairs_are_scored_and_order_is_kept(self):
        model = FakeModel()
        remember_scores(model)
        self.assertEqual(model.predict([('hỏi', 'a'), ('hỏi', 'bb')], batch_size=16), [3.01, 3.02])
        self.assertEqual(model.predict([('hỏi', 'ccc'), ('hỏi', 'a')], batch_size=16), [3.03, 3.01])
        self.assertEqual(model.calls, [([('hỏi', 'a'), ('hỏi', 'bb')], 16), ([('hỏi', 'ccc')], 16)])

    def test_nothing_new_does_not_touch_the_model(self):
        model = FakeModel()
        remember_scores(model)
        model.predict([('hỏi', 'a')])
        self.assertEqual(model.predict([('hỏi', 'a')]), [3.01])
        self.assertEqual(len(model.calls), 1)

    def test_other_question_is_scored_again(self):
        model = FakeModel()
        remember_scores(model)
        model.predict([('hỏi', 'a')])
        self.assertEqual(model.predict([('câu khác', 'a')]), [8.01])

    def test_oldest_scores_are_dropped(self):
        model = FakeModel()
        remember_scores(model, limit=2)
        model.predict([('hỏi', 'a'), ('hỏi', 'bb')])
        self.assertEqual(model.predict([('hỏi', 'a'), ('hỏi', 'ccc')]), [3.01, 3.03])
        model.predict([('hỏi', 'a')])
        self.assertEqual(len(model.calls), 2)
        model.predict([('hỏi', 'bb')])
        self.assertEqual(model.calls[-1][0], [('hỏi', 'bb')])

    def test_more_pairs_than_the_limit(self):
        model = FakeModel()
        remember_scores(model, limit=1)
        self.assertEqual(model.predict([('hỏi', 'a'), ('hỏi', 'bb')]), [3.01, 3.02])


if __name__ == '__main__':
    unittest.main()
