"use strict";

document.addEventListener("click", (event) => {
    const link = event.target.closest('a[aria-haspopup="dialog"]');
    if (!link) return;
    const dialog = document.getElementById(link.hash.slice(1));
    if (dialog) {
        event.preventDefault();
        dialog.showModal();
    }
});

const form = document.getElementById("chat-form");
if (form) {
    const input = form.elements.question;
    const send = form.querySelector("button");
    const status = document.getElementById("chat-status");
    const error = document.getElementById("chat-error");

    // Tải lại trang thì trình duyệt giữ chỗ cuộn cũ, người hỏi không thấy lời đáp mới ở dưới.
    window.history.scrollRestoration = "manual";
    if (window.location.hash) document.getElementById(window.location.hash.slice(1))?.scrollIntoView();
    input.focus({preventScroll: true});

    input.addEventListener("keydown", (event) => {
        if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
            event.preventDefault();
            if (!send.disabled) form.requestSubmit();
        }
    });

    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        if (send.disabled) return;
        send.disabled = true;
        input.readOnly = true;
        error.hidden = true;
        status.textContent = "Emily đang trả lời…";
        try {
            const response = await fetch(form.action, {
                method: "POST",
                headers: {"Content-Type": "application/json", "X-CSRF-Token": form.elements.csrf_token.value},
                body: JSON.stringify({question: input.value, conversation_id: Number(form.dataset.conversation) || null}),
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.error || "Emily chưa trả lời được. Bạn hãy thử lại.");
            if (form.dataset.conversation) {
                // Đổi riêng phần # không tải lại các lượt vừa lưu.
                window.history.replaceState(null, "", data.url);
                window.location.reload();
            } else {
                window.location.assign(data.url);
            }
        } catch (failure) {
            error.textContent = failure instanceof TypeError || failure instanceof SyntaxError
                ? "Không kết nối được với Emily. Bạn hãy thử gửi lại."
                : failure.message;
            error.hidden = false;
            status.textContent = "";
            send.disabled = false;
            input.readOnly = false;
            input.focus();
        }
    });
}
