/**
 * AI Career Counsellor chat client with memory (server session),
 * suggested question buttons, typing indicator, clear chat, and clear errors.
 */
document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("chat-form");
  if (!form) return;

  const input = document.getElementById("chat-input");
  const sendBtn = document.getElementById("chat-send-btn");
  const messagesEl = document.getElementById("chat-messages");
  const typingEl = document.getElementById("typing-indicator");
  const errorBox = document.getElementById("chat-error");
  const errorTitle = document.getElementById("chat-error-title");
  const errorMessage = document.getElementById("chat-error-message");
  const clearBtn = document.getElementById("clear-chat-btn");
  const suggestedContainer = document.getElementById("suggested-questions");

  const escapeHtml = (str) =>
    String(str ?? "").replace(/[&<>"']/g, (ch) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch])
    );

  // Safe lightweight formatter for assistant responses (bold + bullet lists + paragraphs)
  const formatMessage = (text) => {
    const safe = escapeHtml(text);
    const lines = safe.split(/\n+/);
    let html = "";
    let inList = false;

    const inlineBold = (s) => s.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");

    for (const rawLine of lines) {
      const line = rawLine.trim();
      if (!line) continue;
      if (/^[-*•]\s+/.test(line)) {
        if (!inList) {
          html += "<ul>";
          inList = true;
        }
        html += `<li>${inlineBold(line.replace(/^[-*•]\s+/, ""))}</li>`;
      } else {
        if (inList) {
          html += "</ul>";
          inList = false;
        }
        html += `<p>${inlineBold(line)}</p>`;
      }
    }
    if (inList) html += "</ul>";
    return html || `<p>${safe}</p>`;
  };

  // Format any history bubbles rendered server-side
  document.querySelectorAll(".chat-bubble[data-raw-text]").forEach((bubble) => {
    bubble.innerHTML = formatMessage(bubble.dataset.rawText || "");
  });

  const scrollToBottom = () => {
    messagesEl.scrollTop = messagesEl.scrollHeight;
  };
  scrollToBottom();

  const appendBubble = (role, text) => {
    const row = document.createElement("div");
    row.className = `chat-bubble-row ${role}`;

    if (role === "assistant") {
      const avatar = document.createElement("div");
      avatar.className = "chat-avatar";
      avatar.setAttribute("aria-hidden", "true");
      avatar.textContent = "AI";
      row.appendChild(avatar);
    }

    const bubble = document.createElement("div");
    bubble.className = "chat-bubble";
    bubble.innerHTML = role === "assistant" ? formatMessage(text) : `<p>${escapeHtml(text)}</p>`;
    row.appendChild(bubble);

    messagesEl.appendChild(row);
    scrollToBottom();
  };

  const showError = (title, msg) => {
    errorTitle.textContent = title || "Could not send message";
    errorMessage.textContent = msg || "Please try again in a moment.";
    errorBox.hidden = false;
  };

  const clearError = () => {
    errorBox.hidden = true;
  };

  const setBusy = (busy) => {
    sendBtn.disabled = busy;
    input.disabled = busy;
    typingEl.hidden = !busy;
    if (busy) scrollToBottom();
  };

  const sendMessage = async (text) => {
    const message = text.trim();
    if (!message) return;

    clearError();
    appendBubble("user", message);
    input.value = "";
    input.style.height = "auto";
    setBusy(true);

    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message }),
      });
      const data = await response.json().catch(() => ({}));
      setBusy(false);

      if (!response.ok || !data.ok) {
        showError(data.title || "AI service unavailable", data.message || "Please try again.");
        return;
      }

      appendBubble("assistant", data.reply);
    } catch {
      setBusy(false);
      showError(
        "Connection lost",
        "CareerAI could not reach the server or Google Gemini. Check your connection and try again."
      );
    } finally {
      input.focus();
    }
  };

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    sendMessage(input.value);
  });

  // Submit on Enter (Shift+Enter inserts newline)
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      sendMessage(input.value);
    }
  });

  // Auto-grow textarea softly
  input.addEventListener("input", () => {
    input.style.height = "auto";
    input.style.height = `${Math.min(input.scrollHeight, 130)}px`;
  });

  if (suggestedContainer) {
    suggestedContainer.addEventListener("click", (event) => {
      const btn = event.target.closest("[data-question]");
      if (!btn || sendBtn.disabled) return;
      sendMessage(btn.dataset.question);
    });
  }

  clearBtn.addEventListener("click", async () => {
    clearError();
    try {
      await fetch("/api/chat/clear", { method: "POST" });
    } catch {
      // Even if offline, clear visible bubbles gracefully
    }
    messagesEl.innerHTML = `
      <div class="chat-bubble-row assistant">
        <div class="chat-avatar" aria-hidden="true">AI</div>
        <div class="chat-bubble">
          <p>Chat cleared! Whenever you're ready, ask me anything about careers, subjects, or next steps.</p>
        </div>
      </div>
    `;
  });
});
