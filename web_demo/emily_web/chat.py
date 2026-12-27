"""Hỏi đáp bằng chữ cho quản trị viên."""

import hashlib
import time

import requests
from flask import Blueprint, abort, current_app, jsonify, render_template, request, url_for

from .refusal import is_refusal
from .security import current_account


chat = Blueprint("chat", __name__)


@chat.get("/hoi-dap", defaults={"id": None})
@chat.get("/hoi-dap/<int:id>")
def page(id):
    store = current_app.extensions["emily_store"]
    account_id = current_account()["id"]
    conversation = None
    if id is not None:
        if not 0 < id < 2 ** 63:
            abort(404)
        conversation = store.get_conversation(id, account_id=account_id)
        if not conversation or not conversation["messages"]:
            abort(404)
    return render_template("chat.html", conversation=conversation, conversations=store.list_web_conversations(account_id))


def ask_rag(question, conversation_id, history):
    payload = {"text": question, "session": f"web-cuoc-{conversation_id}",
               "history": [[m["question"], m["answer"][:1500]] for m in history]}
    if any(len(m["answer"]) > 1500 for m in history):
        payload["history_answer_hashes"] = [hashlib.sha256(m["answer"].encode()).hexdigest() for m in history]
    with requests.Session() as client:
        client.trust_env = False
        url = current_app.config["EMILY_RAG_URL"].rstrip("/") + "/api/chat"
        response = client.post(url, json=payload, timeout=60, allow_redirects=False)
        response.raise_for_status()
        data = response.json()
    if not isinstance(data, dict) or not isinstance(data.get("answer"), str) or not data["answer"].strip():
        raise ValueError("Emily chưa trả lời.")
    return data


@chat.post("/api/hoi-dap")
def ask():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        abort(400)
    question = data.get("question")
    if not isinstance(question, str) or not 1 <= len(question.strip()) <= 1000:
        return jsonify(error="Câu hỏi phải có từ 1 đến 1000 ký tự."), 400
    question = question.strip()
    store = current_app.extensions["emily_store"]
    account_id = current_account()["id"]
    cid = data.get("conversation_id")
    new = cid is None
    history = []
    if new:
        cid = store.new_web_conversation(account_id, question)
    else:
        if type(cid) is not int or not 0 < cid < 2 ** 63:
            abort(400)
        history = store.web_history(account_id, cid)
        if not history:
            abort(404)
    message_id = None
    try:
        start = time.monotonic()
        reply = ask_rag(question, cid, history)
        duration = round((time.monotonic() - start) * 1000)
        answer = reply["answer"]
        sources = reply.get("sources")
        citations = reply.get("citations")
        message_id = store.save_web_turn(
            account_id, cid, history[-1]["id"] if history else None, question, answer,
            sources if isinstance(sources, list) else [], citations if isinstance(citations, list) else [],
            duration, "tu_choi" if is_refusal(answer) else "tra_loi")
    except (requests.RequestException, ValueError):
        return jsonify(error="Emily chưa trả lời được lúc này. Bạn hãy thử gửi lại."), 502
    finally:
        if new and message_id is None:
            store.discard_empty_web(account_id, cid)
    if message_id is None:
        return jsonify(error="Cuộc trò chuyện đã thay đổi. Bạn hãy mở lại trước khi gửi."), 409
    return jsonify(conversation_id=cid, url=url_for("chat.page", id=cid, _anchor=f"luot-{message_id}"))


@chat.app_template_filter("can_cu_loi_dap")
def answer_references(message):
    """Kiểm tra khoảng ký tự trước khi Jinja cắt chuỗi Unicode của Python."""
    citations = message["citations"]
    refs, end = [], 0
    for item in citations or message["sources"]:
        excerpt = isinstance(item, dict) and isinstance(item.get("noi_dung"), str) and item["noi_dung"].strip()
        if not excerpt:
            if not citations:
                refs.append({"source": item})
            continue
        start, stop = item.get("tu"), item.get("den")
        if type(start) is int and type(stop) is int and end <= start < stop <= len(message["answer"]):
            refs.append({"source": item, "excerpt": True, "start": start, "stop": stop})
            end = stop
        elif not citations:
            # Nguồn robot cũ có thể có nguyên văn nhưng không lưu vị trí trong lời đáp.
            refs.append({"source": item, "excerpt": True})
    return refs
