"""Nhớ điểm reranker đã chấm.

Một câu hỏi chấm lại phần lớn các đoạn sau khi mở rộng Điều, và câu hỏi tiếp chấm lại câu của lượt trước.
Cùng câu hỏi và cùng đoạn luật thì điểm không đổi, nên chỉ đưa cặp mới qua mô hình.
"""
from collections import OrderedDict


def remember_scores(model, limit=4096):
    """Thay model.predict bằng bản chỉ chấm cặp chưa có. Người gọi giữ khóa mô hình cục bộ như cũ."""
    predict, known = model.predict, OrderedDict()

    def cached(pairs, **options):
        pairs = [tuple(pair) for pair in pairs]
        new = [pair for pair in dict.fromkeys(pairs) if pair not in known]
        fresh = dict(zip(new, predict(new, **options))) if new else {}
        scores = [fresh[pair] if pair in fresh else known[pair] for pair in pairs]
        for pair, score in zip(pairs, scores):
            known[pair] = score
            known.move_to_end(pair)
        while len(known) > limit:
            known.popitem(last=False)
        return scores

    model.predict = cached
