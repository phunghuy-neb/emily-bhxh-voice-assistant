"""Rà ngày 23/12 buổi sáng: lượt hỏi tự nêu chủ đề vẫn dùng số liệu đã kể; các câu bộ tính còn bỏ trống."""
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


def facts(question):
    return engine()._facts(clean_question(question, today=TODAY))


if __name__ == '__main__':
    unittest.main()
