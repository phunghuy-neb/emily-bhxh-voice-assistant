"""Chuyển khóa Gemini khi hết hạn mức: khóa chính → các khóa miễn phí dự phòng → khóa trả phí.

Google tính hạn mức riêng cho từng khóa và từng mô hình, nên ``KeyPool`` cũng nhớ riêng theo cặp đó.
"""
from datetime import datetime, timedelta
import fcntl
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import threading
import time
from zoneinfo import ZoneInfo

from complete_stream import CompleteClient, check_request_time, is_quota_exhausted, is_transient

LOG = logging.getLogger('astrobot.gemini')
PACIFIC = ZoneInfo('America/Los_Angeles')
# Khóa báo hết lượt ngày bị bỏ qua tối đa 1 giờ rồi thử lại (29/11: khóa bị chặn tới nửa đêm Pacific vẫn còn lượt).
DAY_RECHECK_S = 3600
MINUTE_BLOCK_S = 60
# Mỗi lượt giải gửi khoảng 18.000 token, hạn mức phút của một khóa là 250.000: quá chừng này lượt một phút thì nhường khóa sau.
BUSY_CALLS = 8
# Google chặn vì gọi dồn dập: khóa ấy nghỉ chừng này giây.
BURST_BLOCK_S = 5
# Mô hình có hạn mức chặt: lỗi thì đổi khóa ngay, một lượt hỏi thử tối đa chừng này khóa.
MOST_KEYS = 6


class KeyFallbackClient:
    def __init__(self, primary, paid=None, clock=time.time, name='khóa chính'):
        self.primary = primary
        self.name = name
        self.paid = paid
        self.clock = clock
        self._blocked_until = 0.0
        self._lock = threading.Lock()
        self.models = _KeyFallbackModels(self)

    def __getattr__(self, name):
        return getattr(self.primary, name)

    def _call(self, invoke):
        check_request_time()
        with self._lock:
            blocked = self.paid is not None and self.clock() < self._blocked_until
        if blocked:
            return invoke(self.paid)
        try:
            return invoke(self.primary)
        except Exception as exc:
            quota = is_quota_exhausted(exc)
            if quota is None or self.paid is None:
                raise
            if quota == 'minute':
                with self._lock:
                    self._blocked_until = max(self._blocked_until, self.clock() + MINUTE_BLOCK_S)
            if quota == 'day':
                with self._lock:
                    now = datetime.fromtimestamp(self.clock(), PACIFIC)
                    # Advance the local calendar day so DST resets at midnight too.
                    midnight = (now + timedelta(days=1)).replace(
                        hour=0, minute=0, second=0, microsecond=0)
                    self._blocked_until = min(midnight.timestamp(), self.clock() + DAY_RECHECK_S)
            LOG.warning('Gemini quota exhausted (%s) on %s; using next fallback key', quota, self.name)
            check_request_time()
            return invoke(self.paid)


class _KeyFallbackModels:
    def __init__(self, client):
        self.client = client

    def __getattr__(self, name):
        return getattr(self.client.primary.models, name)

    def generate_content(self, **kwargs):
        return self.client._call(lambda client: client.models.generate_content(**kwargs))

    def generate_content_stream(self, **kwargs):
        chunks = self.client._call(
            lambda client: list(client.models.generate_content_stream(**kwargs)))
        yield from chunks


MAX_MINUTE_WAIT_S = 30


def _minute_wait(exc) -> float:
    # Gemini ghi sẵn "Please retry in 21.08s" hoặc retryDelay '21s'; chờ thêm 1 giây cho chắc.
    match = re.search(r'retry in (\d+(?:\.\d+)?)s|retrydelay\W+(\d+(?:\.\d+)?)s', str(exc), re.IGNORECASE)
    seconds = float(match.group(1) or match.group(2)) if match else MINUTE_BLOCK_S / 2
    return min(seconds + 1, MAX_MINUTE_WAIT_S)


class MinuteRetryClient:
    """Ngoài cùng chuỗi khóa: mọi khóa đều chạm giới hạn mỗi phút thì chờ theo Gemini rồi thử lại cả chuỗi.

    Hồi quy moi8 (29/11): khóa cuối chuỗi bị 429 mỗi phút nên người dùng nhận "hệ thống gặp sự cố",
    trong khi chỉ cần chờ khoảng 20 giây.
    """

    def __init__(self, client, sleep=time.sleep, attempts=3):
        self.client = client
        self.sleep = sleep
        self.attempts = attempts
        self.models = _MinuteRetryModels(self)

    def __getattr__(self, name):
        return getattr(self.client, name)

    def _call(self, invoke):
        for attempt in range(1, self.attempts + 1):
            check_request_time()
            try:
                return invoke(self.client)
            except Exception as exc:
                if attempt == self.attempts or is_quota_exhausted(exc) != 'minute':
                    raise
                wait = _minute_wait(exc)
                check_request_time(wait)
                LOG.warning('Mọi khóa Gemini chạm giới hạn mỗi phút; chờ %.0f giây rồi thử lại', wait)
                self.sleep(wait)


class _MinuteRetryModels:
    def __init__(self, client):
        self.client = client

    def __getattr__(self, name):
        return getattr(self.client.client.models, name)

    def generate_content(self, **kwargs):
        return self.client._call(lambda client: client.models.generate_content(**kwargs))

    def generate_content_stream(self, **kwargs):
        yield from self.client._call(lambda client: list(client.models.generate_content_stream(**kwargs)))


def paid_client_from_env(make_client) -> object | None:
    key = os.getenv('GEMINI_API_KEY_PAID', '').strip()
    return make_client(key) if key else None


BACKUP_KEY_NAMES = tuple(f'GEMINI_API_KEY_{n}' for n in range(2, 41))


def backup_clients_from_env(make_client) -> list:
    """Khóa miễn phí dự phòng GEMINI_API_KEY_2..40, theo thứ tự; bỏ qua dòng trống."""
    keys = (os.getenv(name, '').strip() for name in BACKUP_KEY_NAMES)
    return [make_client(key) for key in keys if key]


def fallback_chain(backups, paid, clock=time.time):
    """Ghép các khóa dự phòng thành một client: hết lượt khóa này thì sang khóa sau, cuối cùng là paid."""
    chain = paid
    for index in range(len(backups), 0, -1):
        chain = KeyFallbackClient(backups[index - 1], chain, clock=clock, name=f'khóa dự phòng {index}')
    return chain


def key_trouble(exc):
    """Vì sao khóa này không dùng được lúc này: hết lượt ('day', 'minute', 'burst') hay bị Google từ chối hẳn ('refused')."""
    message = str(exc).lower()
    refused = '403 permission_denied' in message or '401 unauthenticated' in message or 'api key not valid' in message
    return 'refused' if refused else is_quota_exhausted(exc)


class NoKeyLeft(RuntimeError):
    """Không khóa miễn phí nào còn lượt của mô hình; ``quota`` là 'day' hay 'minute'."""

    def __init__(self, model, quota):
        super().__init__(f'Mọi khóa đã hết lượt {"ngày" if quota == "day" else "phút"} của {model}')
        self.quota = quota


class QuotaBook:
    """Sổ lượt đã dùng trong ngày của mô hình có ít lượt, ghi ra tệp để khởi động lại vẫn nhớ khóa nào đã hết.

    Tệp chỉ giữ mã băm của khóa. Nhiều tiến trình dùng chung một tệp được.
    """

    def __init__(self, path, keys):
        self.path = Path(path)
        self.names = [hashlib.sha256(key.encode()).hexdigest()[:12] for key in keys]
        self._lock = threading.Lock()

    def _read(self):
        try:
            return json.loads(self.path.read_text())
        except (OSError, ValueError):
            return {}

    def today(self, model, day):
        """Số lượt đã dùng của từng khóa trong ngày; khóa Google báo hết là vô cực."""
        used = self._read().get(model, {})
        rows = [used.get(name, {}) for name in self.names]
        return [0 if row.get('ngay') != day else float('inf') if row.get('het') else row.get('luot', 0) for row in rows]

    def ran_out(self, day):
        """{(số thứ tự khóa, mô hình): lúc Google báo hết lượt ngày} của hôm nay."""
        return {(self.names.index(name), model): row.get('luc', 0) for model, rows in self._read().items() for name, row in rows.items()
                if name in self.names and row.get('ngay') == day and row.get('het')}

    def add(self, model, index, day, out=None):
        """Ghi thêm một lượt đã dùng; ``out``: lúc Google báo khóa này hết lượt ngày."""
        with self._lock:
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with open(self.path.with_suffix('.lock'), 'w') as gate:
                    fcntl.flock(gate, fcntl.LOCK_EX)
                    book = self._read()
                    row = book.setdefault(model, {}).setdefault(self.names[index], {})
                    if row.get('ngay') != day:
                        row.clear()
                        row.update(ngay=day, luot=0)
                    if out is not None:
                        row.update(het=True, luc=out)
                    else:
                        row['luot'] += 1
                    fresh = self.path.with_suffix('.moi')
                    fresh.write_text(json.dumps(book))
                    fresh.replace(self.path)
            except OSError as error:
                LOG.warning('Không ghi được sổ lượt ngày: %s', type(error).__name__)


class KeyPool:
    """Nhiều khóa dùng như một client: mô hình hết lượt ở khóa này thì chuyển ngay sang khóa còn lượt của chính mô hình đó.

    Trước 23/12 mô hình dự phòng phải dùng chung khóa với mô hình chính: hết lượt ở khóa đang dùng thì
    156/156 lần hỏi bị từ chối, dù các khóa sau còn lượt.
    """

    def __init__(self, keys, paid=None, free_only=None, clock=time.time, limits=None, book=None):
        # ``limits``: {mô hình: (lượt mỗi phút, lượt mỗi ngày)} của từng khóa, cho mô hình có hạn mức chặt.
        self.limits, self.book = limits or {}, book
        self.keys = [*keys, *([paid] if paid is not None else [])]
        self.free = len(keys)
        self.free_only = free_only
        self.clock = clock
        self._out = {}
        self._asked = {}
        for (index, model), at in (book.ran_out(str(self._today())) if book else {}).items():
            if model not in self.limits:
                self._out[index, model] = (at + DAY_RECHECK_S, self._today())
        self._lock = threading.Lock()
        self.models = _PoolModels(self)

    def __getattr__(self, name):
        return getattr(self.keys[0], name)

    def _today(self):
        return datetime.fromtimestamp(self.clock(), PACIFIC).date()

    def order(self, model):
        """Khóa nên thử, theo thứ tự: khóa hôm nay chưa hết lượt, rồi khóa đã báo hết nhưng tới giờ thử lại."""
        usable = range(self.free if model == self.free_only else len(self.keys))
        with self._lock:
            state = {index: self._out.get((index, model), (0, None)) for index in usable}
        today, now = self._today(), self.clock()
        ready = [index for index in usable if state[index][1] not in (None, today) or state[index][0] <= now]
        # Khóa nào cũng đang hết thì vẫn thử khóa sớm có lại nhất: Google từng báo hết lượt ngày khi còn lượt (29/11).
        return sorted(ready, key=lambda index: (state[index][1] == today, self._busy(index, model, now))) or [min(usable, key=lambda index: state[index][0])]

    def _busy(self, index, model, now):
        """Số lượt đã hỏi trong phút này khi khóa miễn phí đã bận; khóa trả phí luôn đứng sau cùng."""
        if index >= self.free:
            return float('inf')
        recent = sum(now - at < MINUTE_BLOCK_S for at in self._asked.get((index, model), ()))
        return recent if recent >= BUSY_CALLS else 0

    def asked(self, index, model):
        with self._lock:
            self._note(index, model)

    def _recent(self, index, model):
        now = self.clock()
        return [at for at in self._asked.get((index, model), ()) if now - at < MINUTE_BLOCK_S]

    def _note(self, index, model):
        self._asked[index, model] = [*self._recent(index, model), self.clock()]

    def take(self, model, skip=()):
        """Giữ một lượt ở khóa rảnh nhất còn hạn mức của mô hình có hạn mức chặt; không còn khóa nào thì ``NoKeyLeft``."""
        per_minute, per_day = self.limits[model]
        spent = self.book.today(model, str(self._today()))
        with self._lock:
            left = [index for index in range(self.free) if spent[index] < per_day]
            if not left:
                raise NoKeyLeft(model, 'day')
            ready = [index for index in left if index not in skip and self._out.get((index, model), (0, None))[0] <= self.clock()
                     and len(self._recent(index, model)) < per_minute]
            if not ready:
                raise NoKeyLeft(model, 'minute')
            index = min(ready, key=lambda index: (len(self._recent(index, model)), spent[index]))
            self._note(index, model)
            return index

    def spent(self, index, model, out=None):
        self.book.add(model, index, str(self._today()), out)

    def used_up(self, index, model, quota, exc):
        # Mô hình có hạn mức chặt thì sổ lượt ngày giữ khóa ấy tới nửa đêm Pacific, không cần giờ thử lại.
        wait = (0 if model in self.limits else DAY_RECHECK_S) if quota == 'day' else DAY_RECHECK_S if quota == 'refused' else BURST_BLOCK_S if quota == 'burst' else _minute_wait(exc)
        if quota == 'day' and self.book:
            self.spent(index, model, out=self.clock())
        with self._lock:
            self._out[index, model] = (self.clock() + wait, self._today() if quota == 'day' else None)
        if quota == 'refused':
            LOG.warning('Khóa %d bị Google từ chối (%s), bỏ qua khóa này', index + 1, model)
            return
        LOG.warning('Khóa %d hết lượt %s của %s, chuyển khóa', index + 1, {'day': 'ngày', 'burst': 'dồn dập'}.get(quota, 'phút'), model)

    def works(self, index, model):
        with self._lock:
            self._out.pop((index, model), None)


class _PoolModels:
    def __init__(self, pool):
        self.pool = pool

    def __getattr__(self, name):
        return getattr(self.pool.keys[0].models, name)

    def _call_strictly(self, model, invoke):
        """Mô hình có hạn mức chặt: quá tải, quá giờ hay hết lượt thì đổi khóa ngay."""
        tried = []
        while True:
            check_request_time()
            index = self.pool.take(model, tried)
            tried.append(index)
            try:
                result = invoke(self.pool.keys[index].models)
            except Exception as exc:
                quota = key_trouble(exc)
                if quota:
                    self.pool.used_up(index, model, quota, exc)
                elif not is_transient(exc):
                    raise
                else:
                    LOG.warning('Khóa %d gọi %s lỗi %s, chuyển khóa', index + 1, model, str(exc)[:40])
                if len(tried) >= MOST_KEYS:
                    raise
            else:
                self.pool.spent(index, model)
                return result

    def _call(self, model, invoke):
        if model in self.pool.limits:
            return self._call_strictly(model, invoke)
        failed = None
        for index in self.pool.order(model):
            check_request_time()
            self.pool.asked(index, model)
            try:
                result = invoke(self.pool.keys[index].models)
            except Exception as exc:
                quota = key_trouble(exc)
                if quota is None:
                    if index < self.pool.free < len(self.pool.keys) and model != self.pool.free_only and is_transient(exc):
                        LOG.warning('Khóa %d gọi %s lỗi %s, chuyển sang khóa trả phí', index + 1, model, str(exc)[:40])
                        check_request_time()
                        return invoke(self.pool.keys[self.pool.free].models)
                    raise
                self.pool.used_up(index, model, quota, exc)
                # Còn khóa chỉ vướng hạn mức phút thì báo lỗi đó, để lớp ngoài chờ rồi hỏi lại.
                failed = exc if failed is None or quota == 'minute' else failed
            else:
                self.pool.works(index, model)
                return result
        raise failed

    def generate_content(self, **kwargs):
        return self._call(kwargs['model'], lambda models: models.generate_content(**kwargs))

    def generate_content_stream(self, **kwargs):
        def begin(models):
            # Lỗi hạn mức chỉ hiện ra khi đọc mảnh đầu tiên.
            chunks = iter(models.generate_content_stream(**kwargs))
            return next(chunks, None), chunks
        first, rest = self._call(kwargs['model'], begin)
        if first is not None:
            yield first
            yield from rest


def gemini_with_keys(keys, paid, backup_model, clock=time.time, sleep=time.sleep, pool=None):
    """Client Gemini của Emily: hỏi song song hai mô hình, mỗi mô hình tự chọn khóa còn lượt.

    ``keys``: các client miễn phí theo thứ tự ưu tiên. Khóa trả phí chỉ dùng cho mô hình chính, khi khóa miễn phí hết lượt.
    """
    pool = pool or KeyPool(keys, paid, free_only=backup_model, clock=clock)
    return MinuteRetryClient(CompleteClient(pool, backup_model), sleep=sleep)
