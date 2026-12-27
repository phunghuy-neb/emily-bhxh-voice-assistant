"""Hỏi đáp quản trị với SQLite tạm và RAG giả trong bộ nhớ."""

import hashlib
import re
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import requests

from emily_web.app import create_app


ANSWER = "🤖 Theo Điều 66 Luật số 41/2024/QH15, mức hưởng là…"
LABEL = "Điều 66 Luật số 41/2024/QH15"
CITE = {"tu": 7, "den": 7 + len(LABEL), "van_ban": "Luật số 41/2024/QH15",
        "dieu": "Điều 66. Mức hưởng", "khoan": "khoản 1", "diem": "điểm b",
        "noi_dung": "Dòng một\nDòng hai <ví dụ>"}


class ChatTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.db = root / "emily.db"
        self.app = create_app({"TESTING": True, "EMILY_DB": self.db, "EMILY_RUNTIME": root / "runtime"})
        self.client = self.app.test_client()
        self.store = self.app.extensions["emily_store"]
        self.admin = self.store.create_admin("quantri", "Quản trị", "mat-khau-dung")
        self.login(self.admin)
        stub = patch("requests.Session.post")
        self.rag = stub.start()
        self.addCleanup(stub.stop)
        self.rag.return_value.json.return_value = {"answer": ANSWER, "citations": [CITE], "sources": []}

    def login(self, account):
        with self.client.session_transaction() as session:
            session.update(account_id=account, csrf_token="ma-thu")

    def ask(self, question="Hỏi về mức hưởng", cid=None):
        return self.client.post("/api/hoi-dap", json={"question": question, "conversation_id": cid},
                                headers={"X-CSRF-Token": "ma-thu"})

    def first(self):
        response = self.ask()
        self.assertEqual(response.status_code, 200)
        return response.json["conversation_id"]

    def test_page_and_permissions(self):
        page = self.client.get("/hoi-dap")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Cuộc trò chuyện mới", page.get_data(as_text=True))
        self.assertIn('href="/hoi-dap"', self.client.get("/robot").get_data(as_text=True))
        self.assertEqual(self.client.post("/api/hoi-dap", json={"question": "Hỏi"}).status_code, 400)
        guest = self.app.test_client()
        self.assertEqual(guest.get("/hoi-dap/1").status_code, 302)
        self.assertEqual(guest.post("/api/hoi-dap").status_code, 401)
        self.rag.assert_not_called()

    def test_stable_session_history_and_hashes(self):
        cid = self.first()
        url, = self.rag.call_args.args
        self.assertEqual(url, "http://127.0.0.1:4040/api/chat")
        expected_session = f"web-cuoc-{cid}"
        self.assertEqual(self.rag.call_args.kwargs["json"],
                         {"text": "Hỏi về mức hưởng", "session": expected_session, "history": []})
        self.assertEqual(self.rag.call_args.kwargs["timeout"], 60)
        answers = [(f"Câu {i}", f"Đáp {i}") for i in range(41)]
        answers[-1] = ("Câu 40", "đ" * 1501)
        with sqlite3.connect(self.db) as conn:
            conn.executemany("INSERT INTO messages(conversation_id, question, answer, created_at) VALUES (?,?,?,?)",
                             [(cid, q, a, 2200000000 + i) for i, (q, a) in enumerate(answers)])
        self.assertEqual(self.ask("Hỏi tiếp", cid).status_code, 200)
        payload = self.rag.call_args.kwargs["json"]
        self.assertEqual(payload["session"], expected_session)
        self.assertEqual(payload["history"], [[q, a[:1500]] for q, a in answers[1:]])
        self.assertEqual(payload["history_answer_hashes"], [hashlib.sha256(a.encode()).hexdigest() for _, a in answers[1:]])
        self.assertNotEqual(self.first(), cid)
        self.assertEqual(self.rag.call_args.kwargs["json"]["history"], [])

    def test_rag_failure_and_invalid_reply_leave_no_empty_conversation(self):
        self.rag.side_effect = requests.Timeout()
        self.assertEqual(self.ask().status_code, 502)
        self.rag.side_effect = None
        self.rag.return_value.json.return_value = {"answer": "  "}
        self.assertEqual(self.ask().status_code, 502)
        with sqlite3.connect(self.db) as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM conversations").fetchone()[0], 0)

    def test_citations_on_reopen_and_history(self):
        bad = [dict(CITE, tu=-1), dict(CITE, den=999), dict(CITE, tu=True), dict(CITE, tu=7, den=7)]
        self.rag.return_value.json.return_value["citations"] = [*bad, CITE, dict(CITE, tu=8)]
        cid = self.first()
        message, = self.store.get_conversation(cid)["messages"]
        self.assertEqual(message["answer"], ANSWER)
        self.assertGreaterEqual(message["duration_ms"], 0)
        self.assertEqual(message["status"], "tra_loi")
        self.assertIn(">Web<", self.client.get("/lich-su").get_data(as_text=True))
        for path in (f"/hoi-dap/{cid}", f"/lich-su/{cid}"):
            html = self.client.get(path).get_data(as_text=True)
            link = re.search(r'🤖 Theo <a [^>]*href="#([^"]+)"[^>]*>' + re.escape(LABEL) + r'</a>, mức hưởng là…', html)
            self.assertIsNotNone(link)
            self.assertEqual(html.count(f'href="#{link[1]}"'), 2)
            self.assertIn(f'<dialog id="{link[1]}"', html)
            self.assertEqual(html.count("<dialog "), 1)
            for word in ("điểm b", "khoản 1", "Điều 66. Mức hưởng", "Dòng một\nDòng hai &lt;ví dụ&gt;", "Căn cứ đã dùng"):
                self.assertIn(word, html)

    def test_refusal_and_legacy_sources(self):
        self.rag.return_value.json.return_value = {"answer": "Tôi chưa tìm thấy đủ thông tin.",
                                                   "sources": [{"van_ban": "Luật A", "dieu": "Điều 1"}]}
        cid = self.first()
        self.assertIn("Luật A, Điều 1", self.client.get(f"/hoi-dap/{cid}").get_data(as_text=True))
        self.assertEqual(self.store.get_conversation(cid)["messages"][0]["status"], "tu_choi")

    def test_robot_with_source_excerpt(self):
        cid = self.store.record_robot_turn("emily", None, "Hỏi", ANSWER, [CITE])
        html = self.client.get(f"/lich-su/{cid}").get_data(as_text=True)
        self.assertIn("<dialog ", html)
        self.assertRegex(html, r'🤖 Theo <a [^>]+>' + re.escape(LABEL) + r'</a>')

    def test_other_accounts_and_legacy_web_stay_out_of_chat(self):
        cid = self.first()
        other = self.store.create_admin("nguoi-khac", "Khác", "mat-khau-dung")
        self.login(other)
        self.assertNotIn("Hỏi về mức hưởng", self.client.get("/hoi-dap").get_data(as_text=True))
        self.assertEqual(self.client.get(f"/hoi-dap/{cid}").status_code, 404)
        self.assertEqual(self.ask(cid=cid).status_code, 404)
        with sqlite3.connect(self.db) as conn:
            old = conn.execute("INSERT INTO conversations(account_id, source, title, created_at, updated_at) "
                               "VALUES (?, 'web', 'Lịch sử riêng tư', 0, 0)", (other,)).lastrowid
            conn.execute("INSERT INTO messages(conversation_id, question, answer, created_at) "
                         "VALUES (?, 'Lịch sử riêng tư', 'Cũ', 0)", (old,))
        for path in ("/lich-su", "/hoi-dap"):
            self.assertNotIn("Lịch sử riêng tư", self.client.get(path).get_data(as_text=True))
            self.assertEqual(self.client.get(f"{path}/{old}").status_code, 404)
        self.assertEqual(self.ask(cid=old).status_code, 404)
        self.assertEqual(self.rag.call_count, 1)
