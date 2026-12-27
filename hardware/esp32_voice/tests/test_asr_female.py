"""ASR hay chép "lao động nữ" thành "lao động nữa": mất chữ "nữ" thì câu hỏi tiếp bị hiểu là vẫn hỏi về nam."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from asr_fix import fix_terms


class FemaleWorkerTests(unittest.TestCase):
    def test_female_worker_is_restored(self):
        for heard, meant in (
                ('nếu còn lao động nữa thì sao.', 'thế còn lao động nữ thì sao.'),
                ('thế còn lao động nữa thì sao.', 'thế còn lao động nữ thì sao.'),
                ('Lao động nữa đóng 15 năm thì được bao nhiêu?', 'lao động nữ đóng 15 năm thì được bao nhiêu?'),
                ('thế còn nữa thì sao', 'thế còn nữ thì sao')):
            self.assertEqual(fix_terms(heard).lower(), meant.lower())

    def test_real_nua_is_kept(self):
        for text in ('tôi không lao động nữa thì sao', 'nếu không còn lao động nữa thì được hưởng gì',
                     'chưa muốn đi lao động nữa thì sao', 'tôi nghỉ, thôi lao động nữa thì sao', 'tôi muốn đóng thêm 5 năm nữa thì sao',
                     'còn gì nữa không', 'tôi muốn tiếp tục lao động nữa', 'nếu còn đi làm thì sao'):
            self.assertEqual(fix_terms(text), text)


class WorkerStartTests(unittest.TestCase):
    def test_worker_at_the_start_is_restored(self):
        for heard in ('hoa đậu nam đóng 15 năm', 'lớp động nam đóng 15 năm', 'lê động nam đóng 15 năm', 'đậu nam đóng 15 năm',
                      'lao động nam đóng 15 năm'):
            self.assertEqual(fix_terms(heard), 'lao động nam đóng 15 năm')
        self.assertEqual(fix_terms('đậu nành có tốt không'), 'đậu nành có tốt không')


class WeatherTests(unittest.TestCase):
    def test_misheard_weather_question_is_refused_at_once(self):
        # 22/12: chữ "thời tiết" đầu câu nghe thành "tiếp theo" nên robot đi tìm luật và gọi Gemini hai lần, chờ 10 giây.
        from intents import match_intent
        for heard in ('tiếp theo hôm nay thế nào.', 'thời tiếp hôm nay thế nào', 'tiết hôm nay thế nào', 'thời tiết hôm nay thế nào.'):
            fixed = fix_terms(heard)
            self.assertIn('thời tiết hôm nay', fixed)
            self.assertIn('bảo hiểm xã hội', match_intent(fixed))

    def test_other_next_questions_are_kept(self):
        for text in ('tiếp theo tôi cần nộp hồ sơ thế nào', 'bước tiếp theo hôm nay làm gì', 'tiếp theo hôm nay thế nào thì được hưởng lương hưu'):
            self.assertEqual(fix_terms(text), text)


if __name__ == '__main__':
    unittest.main()
