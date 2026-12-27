"""Lượt đo m1 ngày 23/12: Gemini viết dở rồi treo, Gemini hỏng hẳn, và ba câu bộ tính bỏ sót."""
import time
import unittest
from datetime import date
from types import SimpleNamespace
from unittest import mock

import adaptive_rag
import complete_stream
from adaptive_rag import AdaptiveRAG
from question_text import clean_question

TODAY = date(2026, 12, 23)


def facts(question):
    engine = AdaptiveRAG(None, None, None, None, None, None, today=lambda: TODAY)
    return engine._facts(clean_question(question, today=TODAY))


class StalledWhileWritingTests(unittest.TestCase):
    def ask(self, primary_seconds):
        calls = []

        def ask(request, race):
            calls.append(request['model'])
            race.report([SimpleNamespace(text='Theo')])
            time.sleep(primary_seconds if request['model'] == 'chinh' else 0)
            return request['model']
        models = complete_stream.CompleteModels(None, backup_model='phu')
        started = time.monotonic()
        with mock.patch.object(complete_stream, 'WRITING_S', .2, create=True):
            answer = models._race({'model': 'chinh'}, ask)
        return answer, calls, time.monotonic() - started

    def test_stalled_primary_is_replaced(self):
        answer, calls, seconds = self.ask(2)
        self.assertEqual((answer, calls), ('phu', ['chinh', 'phu']))
        self.assertLess(seconds, 1)

    def test_primary_that_finishes_is_not_asked_twice(self):
        self.assertEqual(self.ask(.05)[:2], ('chinh', ['chinh']))


if __name__ == '__main__':
    unittest.main()
