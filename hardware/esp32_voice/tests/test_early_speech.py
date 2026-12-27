"""Câu nối tiếp trả lời thẳng và tạo giọng sớm cho câu đầu khi Gemini còn đang viết."""
import io
import json
import sys
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

FULL = ('Theo khoản 1 Điều 66 Luật Bảo hiểm xã hội số 41/2024/QH15, lao động nam đóng từ đủ 15 năm đến dưới 20 năm '
        'thì mức khởi đầu là 40%. Như vậy, lao động nam đóng 15 năm hưởng 40%. Bạn có muốn biết thêm gì không?')


def chunk(text, reason=None):
    return NS(text=text, candidates=[NS(finish_reason=reason)])


class PartialTextTests(unittest.TestCase):
    def test_model_reports_text_so_far(self):
        from complete_stream import CompleteModels, watch_text
        seen = []
        models = NS(generate_content_stream=lambda **kw: iter([chunk('Một. '), chunk('Hai.', 'STOP')]))
        with watch_text(seen.append):
            out = list(CompleteModels(models).generate_content_stream(model='m', contents='hỏi', config=NS()))
        self.assertEqual(seen, ['Một. ', 'Một. Hai.'])
        self.assertEqual(len(out), 2)

    def test_broken_watcher_does_not_break_the_answer(self):
        from complete_stream import CompleteModels, watch_text
        models = NS(generate_content_stream=lambda **kw: iter([chunk('Một.', 'STOP')]))
        with watch_text(lambda text: 1 / 0):
            self.assertEqual(len(list(CompleteModels(models).generate_content_stream(
                model='m', contents='hỏi', config=NS()))), 1)


class FirstChunkTests(unittest.TestCase):
    def test_first_chunk_never_changes_as_text_grows(self):
        from voice_bridge import robot_chunks, settled_first_chunk
        final = robot_chunks(FULL)[0]
        found = [settled_first_chunk(FULL[:n]) for n in range(len(FULL) + 1)]
        self.assertEqual({c for c in found if c}, {final})
        self.assertIsNone(found[40])
        # Phải chốt được sớm, trước khi có cả câu trả lời.
        self.assertTrue(found[len(FULL) * 3 // 4])


class ShortOpeningTests(unittest.TestCase):
    """Đoạn đầu ngắn thì tạo giọng nhanh, nhưng chỉ cắt ở chỗ người nói tự nghỉ."""
    def test_opening_stops_before_the_law_name_or_the_conclusion(self):
        from voice_bridge import robot_chunks, speech_chunks
        for text, opening in (
                (FULL.replace('khoản 1', 'điểm b khoản 1'), 'Theo điểm b khoản một, Điều sáu mươi sáu,'),
                (FULL, 'Theo khoản một, Điều sáu mươi sáu,'),
                ('Lao động nữ đóng bảo hiểm xã hội 15 năm thì mức lương hưu hằng tháng bằng 45% mức bình quân tiền '
                 'lương làm căn cứ đóng, cũng theo khoản 1 Điều 66. Bạn có muốn biết thêm gì không?',
                 # Thiếu dấu ở cuối vế thì XTTS hay đọc thêm chữ lạ: thêm dấu phẩy (đo 22/12).
                 'Lao động nữ đóng bảo hiểm xã hội mười lăm năm,'),
                # Vế dưới 32 ký tự dù có dấu vẫn bị đọc thừa đuôi: dừng ở dấu phẩy kế tiếp.
                ('Lao động nữ đóng 15 năm thì tỷ lệ lương hưu là 45%, cũng theo khoản 1 Điều 66. Bạn có muốn biết '
                 'thêm gì không?', 'Lao động nữ đóng mười lăm năm thì tỷ lệ lương hưu là bốn mươi lăm phần trăm,')):
            chunks = robot_chunks(text)
            self.assertEqual(chunks[0], opening)
            self.assertEqual(' '.join(chunks).replace(',', ''), ' '.join(speech_chunks(text)).replace(',', ''))

    def test_other_openings_are_unchanged(self):
        from voice_bridge import robot_chunks, speech_chunks
        for text in ('Mình chỉ hỗ trợ các câu hỏi về bảo hiểm xã hội thôi. Bạn cần hỏi gì về bảo hiểm cứ nói nhé.',
                     'Có, bạn được hưởng.',
                     # Phần sau quá ngắn: đọc lẻ sẽ lạ tai.
                     'Người lao động đóng đủ mười lăm năm thì được hưởng.',
                     'Người lao động được nghỉ hưởng chế độ khi sinh con. Thời gian nghỉ là 6 tháng, tính cả thời gian '
                     'nghỉ trước khi sinh, theo quy định của luật hiện hành.'):
            self.assertEqual(robot_chunks(text), speech_chunks(text))

    def test_exact_amounts_are_kept(self):
        from voice_bridge import robot_chunks, speech_chunks
        text = 'Lao động nữ đóng bảo hiểm xã hội 15 năm thì được nhận 1.234.567 đồng mỗi tháng theo quy định.'
        self.assertEqual(' '.join(robot_chunks(text, exact_amounts=True)).replace('năm, thì', 'năm thì'),
                         ' '.join(speech_chunks(text, exact_amounts=True)))

    def test_opening_is_settled_early(self):
        from voice_bridge import robot_chunks, settled_first_chunk
        found = [settled_first_chunk(FULL[:n]) for n in range(len(FULL) + 1)]
        self.assertEqual({c for c in found if c}, {robot_chunks(FULL)[0]})
        self.assertTrue(found[90])


class EarlyWriterTests(unittest.TestCase):
    class Handler:
        def __init__(self):
            self.wfile, self.status, self.headers_sent, self.json = io.BytesIO(), None, {}, None
        def send_response(self, status): self.status = status
        def send_header(self, name, value): self.headers_sent[name] = value
        def end_headers(self): pass
        def _send_json(self, data, status=200): self.json = (status, data)

    def test_sends_text_so_far_then_final(self):
        from early_speech import EarlyReply
        handler = self.Handler()
        reply = EarlyReply(handler)
        reply.text(FULL[:50])
        reply.text(FULL[:150])
        reply.finish({'success': True, 'answer': FULL})
        lines = [json.loads(line) for line in handler.wfile.getvalue().decode().splitlines()]
        self.assertEqual([line.get('dang_viet') for line in lines], [FULL[:50], FULL[:150], None])
        self.assertEqual(lines[2]['answer'], FULL)
        self.assertIsNone(handler.json)

    def test_refused_answer_is_plain_json(self):
        from early_speech import EarlyReply
        from refusal import REFUSAL_TEXT
        handler = self.Handler()
        reply = EarlyReply(handler)
        reply.text(REFUSAL_TEXT * 3)
        reply.finish({'success': True}, 200)
        self.assertEqual(handler.json, (200, {'success': True}))


class PrimedSpeechTests(unittest.TestCase):
    def service(self, delay=0.0, fail=False):
        from pc_ai import PCAI
        service = PCAI(None, 'x')
        service.made = []
        service.check_voice = lambda: None
        def synthesize(text, read_timeout=60):
            service.made.append(text)
            time.sleep(delay)
            if fail and len(service.made) == 1:
                raise RuntimeError('hỏng')
            return b'\1\0' * 100
        service._synthesize = synthesize
        service._without_tail = lambda text, pcm: (pcm, True)
        return service

    def test_speak_joins_the_audio_already_being_made(self):
        service = self.service(.1)
        service.prime('Theo khoản một.')
        self.assertTrue(service.speak('Theo khoản một.'))
        self.assertEqual(service.made, ['Theo khoản một.'])

    def test_failed_priming_falls_back(self):
        service = self.service(.05, fail=True)
        service.prime('Theo khoản một.')
        self.assertTrue(service.speak('Theo khoản một.'))
        self.assertEqual(len(service.made), 2)

    def test_chat_primes_first_chunk_and_returns_final_answer(self):
        from pc_ai import PCAI
        from voice_bridge import robot_chunks
        first = robot_chunks(FULL)[0]
        lines = [json.dumps({'dang_viet': FULL[:n]}).encode() for n in (20, 150, 200)] + [json.dumps({'success': True, 'answer': FULL}).encode()]
        response = NS(status_code=200, headers={'Content-Type': 'application/x-ndjson'}, close=lambda: None,
                      raise_for_status=lambda: None, iter_lines=lambda **kw: iter(lines))
        service, primed = PCAI(None, 'x'), []
        service.prime = primed.append
        with patch('pc_ai.requests.post', return_value=response) as post:
            result = service.chat('Lao động nam đóng 15 năm hưởng bao nhiêu?', turn_deadline_ns=5)
        self.assertTrue(post.call_args.kwargs['json']['tra_som'])
        self.assertEqual((primed, result['answer'], result['chunks'][0]), ([first], FULL, first))

    def test_stream_cut_or_failed_is_an_error_not_an_answer(self):
        from pc_ai import BackendError, PCAI
        for tail in ([], [json.dumps({'success': False, 'error': 'hỏng'}).encode()]):
            lines = [json.dumps({'dang_viet': 'Theo'}).encode()] + tail
            response = NS(status_code=200, headers={'Content-Type': 'application/x-ndjson'}, close=lambda: None,
                          raise_for_status=lambda: None, iter_lines=lambda **kw: iter(lines))
            service = PCAI(None, 'x')
            service.prime = lambda text: None
            with patch('pc_ai.requests.post', return_value=response), self.assertRaises(BackendError):
                service.chat('Lao động nam đóng 15 năm hưởng bao nhiêu?', turn_deadline_ns=5)


if __name__ == '__main__':
    unittest.main()
