"""Dọn lịch sử tư vấn quá thời hạn lưu. Lệnh không tự chạy: người vận hành chạy tay hoặc đặt lịch.

Chạy trong thư mục web_demo:  ../.venv/bin/python -m emily_web.don_lich_su --giu-ngay 90 [--xoa]
Thiếu --xoa thì chỉ đếm số lượt sẽ bị xóa.
"""

import argparse
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .store import EmilyStore

_VN = timezone(timedelta(hours=7))


def main(argv=None, say=print, now=None) -> int:
    parser = argparse.ArgumentParser(description="Xóa lịch sử tư vấn cũ hơn số ngày giữ")
    parser.add_argument("--giu-ngay", type=int, required=True, help="số ngày giữ lịch sử, tính lùi từ lúc chạy")
    parser.add_argument("--xoa", action="store_true", help="xóa thật; thiếu cờ này chỉ đếm")
    parser.add_argument("--db", default=str(Path(__file__).resolve().parents[1] / "emily.db"))
    args = parser.parse_args(argv)
    if args.giu_ngay < 1:
        say("Số ngày giữ phải từ 1 trở lên.")
        return 2
    if not Path(args.db).exists():
        say(f"Không thấy tệp dữ liệu {args.db}.")
        return 1
    cutoff = (time.time() if now is None else now) - args.giu_ngay * 86400
    counts = EmilyStore(args.db).purge_older_than(cutoff, dry_run=not args.xoa)
    moc = datetime.fromtimestamp(cutoff, _VN).strftime("%d/%m/%Y %H:%M")
    what = (f"{counts['messages']} lượt hỏi, {counts['robot_errors']} lượt lỗi và "
            f"{counts['conversations']} cuộc trò chuyện trước {moc}")
    say(f"Đã xóa {what}." if args.xoa else f"Sẽ xóa {what}. Thêm --xoa để xóa thật.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
