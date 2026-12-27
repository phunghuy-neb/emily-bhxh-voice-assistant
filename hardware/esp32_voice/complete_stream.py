"""Chỉ chuyển câu trả lời hoàn tất sang bridge; không phát phần bị cắt.

Mỗi câu hỏi gọi Gemini một lần. Chỉ gọi lại một lần khi lỗi tạm thời
(429/5xx/timeout/mất kết nối) để không trả tiền cho câu trả lời bị bỏ.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from concurrent.futures import FIRST_COMPLETED, Future, wait
from copy import deepcopy
import contextvars
import logging
import os
import threading
import time

from adaptive_prompt import HEARD_RULE

LOG = logging.getLogger('astrobot.gemini')

# Gemini thường trả trong 1-2 giây, p99 8 giây (3.059 lượt ngày 29/11); lượt treo bị cắt ở 15 giây rồi gọi lại một lần,
# để robot (chờ 40 giây) còn kịp nhận câu trả lời. Hạn là cho mỗi lần đọc, không phải cả luồng.
TIMEOUT_MS = 15000
MAX_OUTPUT_TOKENS = 4096
# Cố định seed: cùng câu hỏi + cùng ngữ cảnh cho câu trả lời giống nhau hơn giữa các lần gọi (B6 dao động 5–7 điểm).
GEMINI_SEED = 20261127
THINKING_LEVEL = os.getenv('ASTROBOT_GEMINI_THINKING', 'minimal')
_thinking = ContextVar('astrobot_thinking', default=THINKING_LEVEL)
_hedge = ContextVar('astrobot_hedge', default=None)
_request_deadline = ContextVar('request_deadline', default=None)
# Lúc người hỏi gửi câu (đồng hồ monotonic): bước tra luật xong mới tới bộ giải, nên hạn trả lời phải đếm từ đây.
question_started = ContextVar('question_started', default=None)
RETRY_PAUSE_S = 1.0
# Model quá tải (503 "high demand") trả lỗi ngay: được thử lần ba sau 3 giây (moi11 DG060). Lỗi khác chỉ thử lại một lần.
OVERLOAD_PAUSE_S = 3.0
# Mô hình chính chưa viết chữ nào sau chừng này giây thì hỏi song song mô hình dự phòng, ai xong trước dùng trước.
# Đo 23/12: 3.5-flash-lite ra chữ đầu sau 0,65-9,8 giây; 3.1-flash-lite đều 0,9-1,2 giây và trọn câu 1,2-1,5 giây.
HEDGE_S = 0.8
# Lượt thường xong trong 1-3 giây nhưng cả hai mô hình đều có lượt kẹt 10-36 giây: quá mức này thì hỏi thêm đúng một lần.
HEDGE_AGAIN_S = 3.0
# Đang viết mà quá chừng này giây chưa xong là treo giữa chừng (m1 J10 chờ hết 15 giây): hỏi mô hình dự phòng.
WRITING_S = 4.0
_OVERLOADED = ('503', 'unavailable', 'high demand')
# Mô hình chính quá tải thì được hỏi lại tối đa chừng này lần trong khi chờ mô hình dự phòng.
MAIN_AGAIN = 2
_heard = ContextVar('astrobot_heard_before', default='')
_watcher = ContextVar('astrobot_text_watcher', default=None)


@contextmanager
def heard_before(answer):
    """Trong khối này Gemini biết người nghe vừa nghe ``answer`` để không nói lại."""
    token = _heard.set(answer or '')
    try:
        yield
    finally:
        _heard.reset(token)


@contextmanager
def watch_text(watcher):
    """``watcher(chữ đã có)`` được gọi mỗi khi Gemini viết thêm. Chỉ để chuẩn bị trước, chưa phải câu trả lời."""
    token = _watcher.set(watcher)
    try:
        yield
    finally:
        _watcher.reset(token)


def _report(chunks):
    watcher = _watcher.get()
    if watcher is None:
        return
    try:
        watcher(''.join(chunk.text or '' for chunk in chunks))
    except Exception as exc:
        LOG.warning('Không báo được phần chữ đang viết: %s', type(exc).__name__)


def current_thinking():
    return _thinking.get()


@contextmanager
def use_thinking(level):
    token = _thinking.set(level)
    try:
        yield
    finally:
        _thinking.reset(token)


@contextmanager
def hedge_after(seconds):
    """Trong khối này chờ mô hình chính ``seconds`` giây rồi mới hỏi thêm mô hình dự phòng."""
    token = _hedge.set(seconds)
    try:
        yield
    finally:
        _hedge.reset(token)


@contextmanager
def request_deadline(deadline):
    token = _request_deadline.set(deadline)
    try:
        check_request_time()
        yield
    finally:
        _request_deadline.reset(token)


def check_request_time(wait=0):
    """Dừng trước khi chờ hoặc gửi tiếp nếu lần thử không còn nằm trong lượt gọi."""
    deadline = _request_deadline.get()
    if deadline is not None and time.monotonic() + wait >= deadline:
        raise TimeoutError('Đã hết thời gian cho lượt gọi.')


_TRANSIENT = ('429', '500', '502', '503', '504', 'resource_exhausted', 'unavailable',
              'deadline', 'timeout', 'timed out', 'connection', 'disconnect')


def is_quota_exhausted(exc) -> str | None:
    message = str(exc).lower()
    if not ('resource_exhausted' in message or '429' in message):
        return None
    if not ('free_tier' in message or 'freetier' in message):
        # Google chặn vì gọi dồn dập thì chỉ ghi "Resource has been exhausted (e.g. check quota)": khóa khác vẫn gọi được.
        return 'burst' if 'check quota' in message else None
    return 'day' if 'per day' in message or 'perday' in message else 'minute'


def is_transient(exc):
    if is_quota_exhausted(exc) == 'day':
        return False
    if isinstance(exc, (ConnectionError, TimeoutError)):
        return True
    message = f'{type(exc).__name__} {exc}'.lower()
    return any(signal in message for signal in _TRANSIENT)


class TruncatedError(RuntimeError):
    """Gemini dừng vì MAX_TOKENS: câu trả lời bị cắt dở."""


def bounded_config(config):
    config = deepcopy(config)
    options = getattr(config, 'http_options', None)
    thinking = {'thinking_level': current_thinking()}
    if type(config).__module__.startswith('google.'):
        from google.genai.types import HttpOptions, HttpRetryOptions, ThinkingConfig
        options = options or HttpOptions()
        options.timeout = TIMEOUT_MS if options.timeout is None else min(options.timeout, TIMEOUT_MS)
        options.retry_options = options.retry_options or HttpRetryOptions()
        options.retry_options.attempts = 1
        thinking = ThinkingConfig(**thinking)
    else:
        options = dict(options or {})
        timeout = options.get('timeout')
        options['timeout'] = TIMEOUT_MS if timeout is None else min(timeout, TIMEOUT_MS)
        options['retry_options'] = {**(options.get('retry_options') or {}), 'attempts': 1}
    config.http_options = options
    config.thinking_config = thinking
    config.seed = GEMINI_SEED
    return config


def _finish_reason(chunk):
    for candidate in chunk.candidates or []:
        if candidate.finish_reason:
            return str(getattr(candidate.finish_reason, 'value', candidate.finish_reason)).split('.')[-1]
    return None


class _Race:
    """Một lượt hỏi chạy song song: thua cuộc thì thôi báo chữ đang viết."""
    def __init__(self, silent=False):
        self.writing = threading.Event()
        self._silent, self._lock = silent, threading.Lock()

    def report(self, chunks):
        self.writing.set()
        with self._lock:
            if not self._silent:
                _report(chunks)

    def stop(self):
        with self._lock:
            self._silent = True


def _in_thread(ask, request, race):
    future, context = Future(), contextvars.copy_context()

    def run():
        try:
            future.set_result(context.run(ask, request, race))
        except BaseException as exc:
            future.set_exception(exc)
    threading.Thread(target=run, name='gemini', daemon=True).start()
    return future


def _is_overloaded(error):
    return any(signal in f'{type(error).__name__} {error}'.lower() for signal in _OVERLOADED)


class CompleteModels:
    def __init__(self, models, backup_model=None):
        self.models = models
        self.backup_model = backup_model

    def __getattr__(self, name):
        return getattr(self.models, name)

    def generate_content(self, **kwargs):
        request = dict(kwargs)
        request['config'] = bounded_config(kwargs['config'])
        check_request_time()
        return self._race(request, lambda asked, race: self.models.generate_content(**asked))

    def _race(self, request, ask):
        """Hỏi mô hình chính; nó quá tải hoặc im quá HEDGE_S thì hỏi thêm mô hình dự phòng."""
        if not self.backup_model or request.get('model') == self.backup_model:
            return ask(request, None)
        first = _Race()
        primary = _in_thread(ask, request, first)
        deadline = time.monotonic() + (HEDGE_S if _hedge.get() is None else _hedge.get())
        while not primary.done() and not first.writing.is_set() and time.monotonic() < deadline:
            wait([primary], timeout=.02)
        if first.writing.is_set():
            wait([primary], timeout=WRITING_S)
        if primary.done():
            error = primary.exception()
            if error is None:
                return primary.result()
            # Lỗi hạn mức lên tới đây nghĩa là mọi khóa đã hết lượt của mô hình chính; mô hình dự phòng có hạn mức riêng.
            if not is_quota_exhausted(error) and not is_transient(error):
                raise error
        LOG.warning('Mô hình chính %s, hỏi mô hình dự phòng %s',
                    'lỗi' if primary.done() else 'chưa trả lời', self.backup_model)
        def ask_backup():
            # Chữ của mô hình dự phòng không báo trước: đoạn đầu có thể khác đoạn mô hình chính đang viết.
            return _in_thread(ask, {**request, 'model': self.backup_model}, _Race(silent=True))

        # Quá tải (503) thì báo lỗi ngay và lượt sau thường qua: hỏi lại mô hình chính song song với mô hình dự phòng.
        mains, retried = {primary}, 0

        def ask_main_again(failed):
            nonlocal retried
            if retried < MAIN_AGAIN and _is_overloaded(failed.exception()):
                retried += 1
                future = _in_thread(ask, request, _Race(silent=True))
                mains.add(future)
                return {future}
            return set()

        waiting = {ask_backup(), *ask_main_again(primary)} if primary.done() else {primary, ask_backup()}
        again_at = time.monotonic() + HEDGE_AGAIN_S
        while waiting:
            wait_s = None if again_at is None else max(0, again_at - time.monotonic())
            done, waiting = wait(waiting, timeout=wait_s, return_when=FIRST_COMPLETED)
            for future in done:
                if future.exception() is None:
                    first.stop()
                    return future.result()
            for future in done & mains:
                waiting = {*waiting, *ask_main_again(future)}
            if again_at is None:
                continue
            busy = any(future not in mains and not is_quota_exhausted(future.exception())
                       and is_transient(future.exception()) for future in done)
            if first.writing.is_set():
                again_at = None
            elif busy or time.monotonic() >= again_at:
                again_at = None
                LOG.warning('Cả hai mô hình chưa trả lời, hỏi lại %s', self.backup_model)
                waiting = {*waiting, ask_backup()}
        raise primary.exception()

    def _complete_once(self, request, race=None):
        chunks, reason = [], None
        stream = self.models.generate_content_stream(**request)
        try:
            for chunk in stream:
                chunks.append(chunk)
                reason = _finish_reason(chunk) or reason
                if race is None:
                    _report(chunks)
                else:
                    race.report(chunks)
        finally:
            close = getattr(stream, 'close', None)
            if close:
                close()
        LOG.info('Gemini completion: finish=%s chunks=%s', reason, len(chunks))
        if reason == 'MAX_TOKENS':
            raise TruncatedError(f'Gemini chưa hoàn tất câu trả lời: {reason}')
        if reason != 'STOP':
            raise RuntimeError(f'Gemini chưa hoàn tất câu trả lời: {reason}')
        return chunks

    def generate_content_stream(self, **kwargs):
        request = dict(kwargs)
        if _heard.get() and isinstance(request.get('contents'), str):
            request['contents'] += HEARD_RULE.format(heard=_heard.get())
        config = bounded_config(kwargs['config'])
        config.max_output_tokens = MAX_OUTPUT_TOKENS
        request['config'] = config
        for attempt in (1, 2, 3):
            try:
                chunks = self._race(request, self._complete_once)
                break
            except TruncatedError:
                # Suy nghĩ ăn hết ngân sách token nên câu bị cắt: thử lại một lần, không suy nghĩ thêm.
                if attempt == 2 or current_thinking() == 'minimal':
                    raise
                LOG.warning('Gemini hết token khi thinking=%s, thử lại với minimal', current_thinking())
                with use_thinking('minimal'):
                    config = bounded_config(kwargs['config'])
                config.max_output_tokens = MAX_OUTPUT_TOKENS
                request['config'] = config
            except Exception as exc:
                overloaded = _is_overloaded(exc)
                if not is_transient(exc) or attempt == 3 or (attempt == 2 and not overloaded):
                    raise
                LOG.warning('Gemini lỗi tạm thời (%s), thử lại lần %s', type(exc).__name__, attempt + 1)
                time.sleep(RETRY_PAUSE_S if attempt == 1 else OVERLOAD_PAUSE_S)
        yield from chunks


class CompleteClient:
    """Giữ client gốc sống để SDK không đóng HTTP transport khi GC."""
    def __init__(self, client, backup_model=None):
        self.client = client
        self.models = CompleteModels(client.models, backup_model)

    def __getattr__(self, name):
        return getattr(self.client, name)
