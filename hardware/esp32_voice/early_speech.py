"""Báo trước phần chữ Gemini đang viết để máy chủ giọng nói tạo sẵn âm thanh đoạn đầu.

Robot không phát phần này: nó vẫn chờ câu trả lời đã qua mọi bước kiểm tra. Phần báo trước chỉ giúp âm thanh
đoạn đầu được làm trong lúc Gemini viết tiếp. Không có gì để báo thì trả JSON một lần như cũ.
"""
import json

from refusal import is_refusal


class EarlyReply:
    def __init__(self, handler, clean=lambda text: text):
        self.handler, self.clean, self.started = handler, clean, False

    def _line(self, data):
        self.handler.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8') + b'\n')
        self.handler.wfile.flush()

    def text(self, text):
        text = self.clean(text)
        if not text.strip() or is_refusal(text):
            return
        if not self.started:
            self.started = True
            self.handler.send_response(200)
            self.handler.send_header('Content-Type', 'application/x-ndjson; charset=utf-8')
            self.handler.send_header('Connection', 'close')
            self.handler.end_headers()
        self._line({'dang_viet': text})

    def finish(self, payload, status=200):
        if self.started:
            self._line(payload)
        else:
            self.handler._send_json(payload, status=status)
