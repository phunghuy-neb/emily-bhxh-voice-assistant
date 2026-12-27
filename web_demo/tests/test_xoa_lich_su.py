"""Xóa cuộc trò chuyện theo yêu cầu và dọn lịch sử quá thời hạn lưu."""

import re
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from emily_web.app import create_app
from emily_web.store import EmilyStore


VN = timezone(timedelta(hours=7))
BI_MAT = "Lương đóng của tôi 12.345.678 đồng"


def gio(text):
    return datetime.fromisoformat(text).replace(tzinfo=VN).timestamp()


def raw_bytes(path):
    """Mọi byte SQLite đang giữ trên đĩa: tệp chính và nhật ký WAL."""
    data = b""
    for suffix in ("", "-wal"):
        candidate = Path(str(path) + suffix)
        if candidate.exists():
            data += candidate.read_bytes()
    return data


class DeleteStoreTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "emily.db"
        self.store = EmilyStore(self.path)

    def test_delete_removes_the_conversation_and_its_turns(self):
        keep = self.store.record_robot_turn("emily-01", None, "Câu khác", "Đáp khác", [], now=gio("2026-12-01T08:00"))
        gone = self.store.record_robot_turn("emily-01", None, BI_MAT, "Đáp 1", [], now=gio("2026-12-02T08:00"))
        self.store.record_robot_turn("emily-01", gone, "Hỏi tiếp", "Đáp 2", [], now=gio("2026-12-02T08:01"))
        self.assertTrue(self.store.delete_conversation(gone))
        self.assertIsNone(self.store.get_conversation(gone))
        self.assertIsNotNone(self.store.get_conversation(keep))
        turns, total = self.store.list_turns()
        self.assertEqual((total, [turn["question"] for turn in turns]), (1, ["Câu khác"]))
        self.assertFalse(self.store.delete_conversation(gone))

    def test_deleted_text_does_not_stay_in_the_database_file(self):
        gone = self.store.record_robot_turn("emily-01", None, BI_MAT, "Đáp", [], now=gio("2026-12-02T08:00"))
        self.assertIn(BI_MAT.encode(), raw_bytes(self.path))
        self.store.delete_conversation(gone)
        self.assertNotIn(BI_MAT.encode(), raw_bytes(self.path))

    def test_old_web_conversations_cannot_be_deleted_from_the_robot_page(self):
        with sqlite3.connect(self.path) as conn:
            conn.execute("INSERT INTO accounts(username, display_name, password_hash, created_at) VALUES ('a', 'A', 'x', 0)")
            web = conn.execute("""INSERT INTO conversations(account_id, source, title, created_at, updated_at)
                                  VALUES (1, 'web', 'cũ', 0, 0)""").lastrowid
        self.assertFalse(self.store.delete_conversation(web))

    def test_purge_removes_only_turns_older_than_the_cutoff(self):
        old = self.store.record_robot_turn("emily-01", None, BI_MAT, "Đáp cũ", [], now=gio("2026-09-01T08:00"))
        mixed = self.store.record_robot_turn("emily-01", None, "Cũ trong cuộc dài", "Đáp", [], now=gio("2026-09-02T08:00"))
        self.store.record_robot_turn("emily-01", mixed, "Mới trong cuộc dài", "Đáp", [], now=gio("2026-12-10T08:00"))
        new = self.store.record_robot_turn("emily-01", None, "Câu mới", "Đáp mới", [], now=gio("2026-12-15T08:00"))
        self.store.record_robot_error("emily-01", "Lỗi cũ", "rag", now=gio("2026-09-03T08:00"))
        self.store.record_robot_error("emily-01", "Lỗi mới", "rag", now=gio("2026-12-16T08:00"))
        counted = self.store.purge_older_than(gio("2026-12-01T00:00"), dry_run=True)
        self.assertEqual(counted, {"messages": 2, "conversations": 1, "robot_errors": 1})
        self.assertEqual(self.store.list_turns()[1], 6)
        removed = self.store.purge_older_than(gio("2026-12-01T00:00"))
        self.assertEqual(removed, counted)
        self.assertIsNone(self.store.get_conversation(old))
        kept = self.store.get_conversation(mixed)
        self.assertEqual([m["question"] for m in kept["messages"]], ["Mới trong cuộc dài"])
        # Tiêu đề lấy từ câu hỏi đầu nên phải đổi theo câu còn lại.
        self.assertEqual(kept["title"], "Mới trong cuộc dài")
        self.assertIsNotNone(self.store.get_conversation(new))
        questions = sorted(turn["question"] for turn in self.store.list_turns()[0])
        self.assertEqual(questions, ["Câu mới", "Lỗi mới", "Mới trong cuộc dài"])
        self.assertNotIn(BI_MAT.encode(), raw_bytes(self.path))
        self.assertNotIn("Cũ trong cuộc dài".encode(), raw_bytes(self.path))


class DeletePageTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.app = create_app({"TESTING": True, "EMILY_DB": root / "emily.db", "EMILY_RUNTIME": root / "runtime",
                               "EMILY_RAG_URL": "http://127.0.0.1:9", "EMILY_SERVICES": ()})
        self.store = self.app.extensions["emily_store"]
        admin = self.store.create_admin("quantri", "Quản trị", "mat-khau-dung")
        self.client = self.app.test_client()
        with self.client.session_transaction() as session:
            session.update(account_id=admin, session_version=0, csrf_token="ma-csrf")
        self.conversation = self.store.record_robot_turn("emily-01", None, BI_MAT, "Đáp", [], now=gio("2026-12-02T08:00"))

    def test_conversation_page_offers_deletion(self):
        html = re.sub(r"\s+", " ", self.client.get(f"/lich-su/{self.conversation}").get_data(as_text=True))
        self.assertIn(f'action="/lich-su/{self.conversation}/xoa"', html)
        self.assertIn('name="csrf_token" value="ma-csrf"', html)
        self.assertIn('name="xac_nhan" value="1" required', html)

    def test_delete_then_back_to_history(self):
        response = self.client.post(f"/lich-su/{self.conversation}/xoa",
                                    data={"csrf_token": "ma-csrf", "xac_nhan": "1"}, follow_redirects=True)
        html = response.get_data(as_text=True)
        self.assertEqual(response.request.path, "/lich-su")
        self.assertIn("Đã xóa cuộc trò chuyện.", html)
        self.assertNotIn(BI_MAT, html)
        again = self.client.post(f"/lich-su/{self.conversation}/xoa", data={"csrf_token": "ma-csrf", "xac_nhan": "1"})
        self.assertEqual(again.status_code, 404)

    def test_delete_needs_the_confirmation_box(self):
        response = self.client.post(f"/lich-su/{self.conversation}/xoa", data={"csrf_token": "ma-csrf"},
                                    follow_redirects=True)
        self.assertEqual(response.request.path, f"/lich-su/{self.conversation}")
        self.assertIn("Hãy đánh dấu ô xác nhận trước khi xóa.", response.get_data(as_text=True))
        self.assertIsNotNone(self.store.get_conversation(self.conversation))

    def test_delete_requires_csrf(self):
        self.assertEqual(self.client.post(f"/lich-su/{self.conversation}/xoa", data={"xac_nhan": "1"}).status_code, 400)
        self.assertIsNotNone(self.store.get_conversation(self.conversation))


class PurgeCommandTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.db = Path(directory.name) / "emily.db"
        self.store = EmilyStore(self.db)
        self.store.record_robot_turn("emily-01", None, BI_MAT, "Đáp", [], now=gio("2026-09-01T08:00"))
        self.now = gio("2026-12-18T10:00")

    def run_command(self, *argv):
        from emily_web.don_lich_su import main
        lines = []
        code = main([*argv, "--db", str(self.db)], say=lines.append, now=self.now)
        return code, " ".join(lines)

    def test_without_confirmation_only_counts(self):
        code, text = self.run_command("--giu-ngay", "30")
        self.assertEqual(code, 0)
        self.assertIn("1 lượt hỏi", text)
        self.assertIn("--xoa", text)
        self.assertEqual(self.store.list_turns()[1], 1)

    def test_deletes_with_confirmation(self):
        code, text = self.run_command("--giu-ngay", "30", "--xoa")
        self.assertEqual(code, 0)
        self.assertIn("Đã xóa", text)
        self.assertEqual(self.store.list_turns()[1], 0)

    def test_keeps_turns_inside_the_retention_period(self):
        self.run_command("--giu-ngay", "120", "--xoa")
        self.assertEqual(self.store.list_turns()[1], 1)

    def test_retention_must_be_given_and_positive(self):
        with self.assertRaises(SystemExit):
            self.run_command()
        self.assertEqual(self.run_command("--giu-ngay", "0", "--xoa")[0], 2)
        self.assertEqual(self.store.list_turns()[1], 1)


if __name__ == "__main__":
    unittest.main()
