"""Ba mô hình của bộ giải: một mô hình mạnh giải chính, hai mô hình nhẹ giải kèm để dự phòng.

Gọi thẳng từng mô hình, không qua ``CompleteModels._race``: hàm ấy lấy câu trả lời của mô hình dự phòng khi nó xong trước,
nên bản nhẹ sẽ lặng lẽ thay bản mạnh.
"""
import logging
import os
import re
import time
from contextvars import ContextVar

from complete_stream import check_request_time, question_started
from key_fallback import NoKeyLeft

LOG = logging.getLogger('astrobot.gemini')
TIMEOUT_MS = 15000
# Khóa trả phí im lặng quá chừng này thì coi là treo. Đo 25/12: Helium ra chữ đầu sau 2,0-4,6 giây rồi viết đều, không im quá 0,5 giây;
# câu dài viết tới 8,5 giây mới xong nên không được lấy tổng thời gian làm mốc.
PAID_SILENCE_MS = 6500
# Khóa trả phí hỏng thì nghỉ chừng này giây, để câu sau không phải chờ lỗi lần nữa.
PAID_REST_S = 60
PAID_REST_AFTER_HANGS_S = 20
MOST_HANGS = 2  # Số câu liên tiếp bị treo, không phải số lượt gọi: một câu chậm tự gửi hai lượt chồng nhau.
LITE_THINKING = 'low'
# (lượt mỗi phút, lượt mỗi ngày) của một khóa miễn phí; Google cho 5 lượt mỗi phút, chừa một lượt cho an toàn.
STRONG_LIMIT = (4, 20)
# ``Progress`` của lượt gọi đang chạy, để bộ giải biết bản mạnh đang viết hay im.
writing = ContextVar('writing', default=None)
PAUSE_S = 2.5  # Đang viết mà im quá chừng này giây thì không coi là đang viết nữa.


class Progress:
    """Lượt gọi viết ra chữ mới nhất lúc nào; ``stopped``: câu hỏi đã có lời đáp, khỏi viết tiếp."""

    def __init__(self):
        self.at, self.stopped = None, False

    def wrote(self):
        self.at = time.monotonic()

    def pauses_at(self):
        return self.at and self.at + PAUSE_S

    def going(self):
        return self.at is not None and time.monotonic() < self.at + PAUSE_S


class OutOfTime(TimeoutError):
    """Đang viết mà câu hỏi hết giờ: không phải lỗi của mô hình."""


class CutOff(ConnectionError):
    """Lời đáp đứt giữa chừng."""


def strong_from_env():
    """(tên mô hình mạnh, mức suy nghĩ). Tên để trống là tắt: bộ giải chạy như trước, chỉ bằng bản nhẹ."""
    return (os.getenv('ASTROBOT_GEMINI_STRONG_MODEL', 'gemini-3-flash-preview').strip(),
            os.getenv('ASTROBOT_GEMINI_STRONG_THINKING', 'low').strip() or 'low')


class PaidModel:
    """Mô hình mạnh gọi bằng khóa trả phí; được hỏi trước mô hình mạnh miễn phí."""

    def __init__(self, client, model, thinking='minimal', priority=True, clock=time.monotonic):
        self.client, self.model, self.thinking, self.priority, self.clock = client, model, thinking, priority, clock
        self._rest_until, self._hung, self._served, self.refused = float('-inf'), [], None, False

    def ready(self):
        return self.clock() >= self._rest_until

    def answered(self):
        self._hung, self._served, self._rest_until = [], question_started.get(), float('-inf')

    def failed(self, exc):
        """Treo hay đứt một câu là chuyện lẻ, câu sau vẫn hỏi; hai câu liền cùng treo hay bị từ chối thì mới nghỉ."""
        question, rest = question_started.get(), 0
        self.refused = not (isinstance(exc, CutOff) or 'timeout' in type(exc).__name__.lower())
        if self.refused:
            rest = PAID_REST_S
        elif question is None or question not in (*self._hung, self._served):
            self._hung = [*self._hung, question]
            rest = PAID_REST_AFTER_HANGS_S if len(self._hung) >= MOST_HANGS else 0
        if rest:
            self._rest_until, self._hung = self.clock() + rest, []
        reason = re.sub(r'(?:sk-|AIza)[\w-]+', '***', str(exc))[:160]
        LOG.warning('Khóa trả phí gọi %s lỗi, %sdùng mô hình mạnh miễn phí: %s %s', self.model, f'nghỉ {rest} giây và ' if rest else 'lượt này ', type(exc).__name__, reason)


def paid_from_env(client):
    """Có GEMINI_API_KEY_PAID là đủ; các biến còn lại chỉ để đổi mô hình, mức nghĩ hay tắt Priority."""
    if client is None:
        return None
    return PaidModel(client, os.getenv('ASTROBOT_GEMINI_PAID_MODEL', '').strip() or 'gemini-4-helium',
                     os.getenv('ASTROBOT_GEMINI_PAID_THINKING', '').strip() or 'minimal',
                     os.getenv('ASTROBOT_GEMINI_PAID_PRIORITY', '1').strip().lower() not in ('0', 'false', 'no'))


class SolverModels:
    def __init__(self, pool, strong, lites, thinking='low', paid=None):
        self.pool, self.strong, self.lites, self.thinking, self.paid = pool, strong, tuple(lites), thinking, paid

    def ask(self, model, system, user, temperature, max_tokens):
        paid, lost = self.paid if model == self.strong else None, None
        if paid and paid.ready():
            try:
                return self._ask_paid(paid, system, user, temperature, max_tokens)
            except OutOfTime:
                raise
            except Exception as exc:
                lost = exc
        try:
            return self._send(self.pool, model, self.thinking if model == self.strong else LITE_THINKING, system, user, temperature, max_tokens, TIMEOUT_MS)
        except NoKeyLeft:
            if not paid or paid.refused and not paid.ready():
                raise
            if lost:
                raise lost  # Khóa miễn phí đã cạn mà khóa trả phí chỉ trục trặc một lượt: báo đúng lỗi ấy để bộ giải được hỏi lại.
        # Đang cho khóa trả phí nghỉ vì treo mà không còn khóa miễn phí nào để thay: nghỉ nữa là bỏ luôn bản mạnh.
        return self._ask_paid(paid, system, user, temperature, max_tokens)

    def _ask_paid(self, paid, *request):
        try:
            text = self._written(paid, *request)
        except OutOfTime:
            raise
        except Exception as exc:
            paid.failed(exc)
            raise
        paid.answered()
        return text

    def _written(self, paid, system, user, temperature, max_tokens):
        """Nghe khóa trả phí viết dần: đang viết thì chờ tới hạn của câu hỏi, chỉ im lặng lâu mới là treo."""
        progress, text, ended = writing.get() or Progress(), [], False
        request = self._request(paid.model, paid.thinking, system, user, temperature, max_tokens, PAID_SILENCE_MS, 'priority' if paid.priority else None)
        started, first, gap = time.monotonic(), None, 0.0
        chunks = iter(paid.client.models.generate_content_stream(**request))
        while True:
            try:
                chunk = next(chunks, None)
            except Exception as error:
                if text and 'timeout' not in type(error).__name__.lower():
                    raise CutOff(f'đứt giữa chừng: {error}') from None
                raise
            if chunk is None:
                break
            for candidate in chunk.candidates or ():
                words = [part.text for part in (candidate.content and candidate.content.parts) or () if part.text and not part.thought]
                if words:
                    now = time.monotonic()
                    first, gap = first or now, max(gap, now - (progress.at or now))
                    progress.wrote()
                text += words
                if reason := candidate.finish_reason:
                    # Hết chỗ viết hay bị chặn giữa chừng thì bài có thể thiếu, dù JSON vẫn đọc được.
                    if getattr(reason, 'name', str(reason)) != 'STOP':
                        raise CutOff(f'dừng vì {reason}')
                    ended = True
            if not ended:
                try:
                    check_request_time()
                except TimeoutError as error:
                    raise OutOfTime(str(error)) from None
                if progress.stopped:
                    raise OutOfTime('câu hỏi đã có lời đáp')
        if not ended:
            raise CutOff('lời đáp đứt giữa chừng')
        LOG.info('%s viết xong sau %.1f giây (chữ đầu %.1f giây, khựng lâu nhất %.1f giây, %d chữ cái)', paid.model, time.monotonic() - started, (first or started) - started, gap, sum(map(len, text)))
        return ''.join(text)

    @classmethod
    def _send(cls, client, model, thinking, system, user, temperature, max_tokens, timeout):
        return client.models.generate_content(**cls._request(model, thinking, system, user, temperature, max_tokens, timeout)).text or ''

    @staticmethod
    def _request(model, thinking, system, user, temperature, max_tokens, timeout, tier=None):
        from google.genai import types
        return dict(model=model, contents=f'[System]\n{system}\n\n[User]\n{user}', config=types.GenerateContentConfig(
            temperature=temperature, max_output_tokens=max_tokens, response_mime_type='application/json',
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            thinking_config=types.ThinkingConfig(thinking_level=thinking), service_tier=tier,
            # Gemini đòi hạn phía máy chủ từ 10 giây trở lên, kể cả khi bên này chờ ít hơn.
            http_options=types.HttpOptions(timeout=timeout, headers={'X-Server-Timeout': str(max(15, timeout // 1000))}, retry_options=types.HttpRetryOptions(attempts=1))))
