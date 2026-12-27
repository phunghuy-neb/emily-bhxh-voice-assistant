"""Lượt đo v1 ngày 23/12: "đóng thêm" ghép thành một câu hỏi, khoản khi đủ tuổi, tiền sảy thai chia 30 ngày, chưa đủ thì nói chưa."""
import unittest
from datetime import date

from adaptive_rag import AdaptiveRAG
from question_text import clean_question

TODAY = date(2026, 12, 23)


def facts(question):
    return AdaptiveRAG(None, None, None, None, None, None, today=lambda: TODAY)._facts(clean_question(question, today=TODAY))


if __name__ == '__main__':
    unittest.main()
