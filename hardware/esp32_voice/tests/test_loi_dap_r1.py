"""Lượt đo r1 ngày 23/12: đóng thêm mấy năm, giới tính đã nói ở lượt trước, câu tuất một lần nhắc luật hai lần."""
import unittest
from dataclasses import dataclass
from datetime import date

from adaptive_rag import AdaptiveRAG
from question_text import clean_question

TODAY = date(2026, 12, 23)


@dataclass
class Found:
    context_string: str
    query: str = ''


def engine():
    return AdaptiveRAG(None, None, None, None, None, None, today=lambda: TODAY)


class KnownSexTests(unittest.TestCase):
    def test_sex_from_the_earlier_turn_is_kept(self):
        found = engine()._add_facts(Found('luật'), ['Nữ sinh tháng 3 năm 1970 bao giờ đủ tuổi nghỉ hưu? Hỏi tiếp: đóng 19 năm thì được bao nhiêu phần trăm',
                                                    'đóng 19 năm thì được bao nhiêu phần trăm'])
        self.assertIn('lao động nữ đóng 19 năm thì tỷ lệ lương hưu là 53%', found.context_string)
        self.assertNotIn('44%', found.context_string)


if __name__ == '__main__':
    unittest.main()
