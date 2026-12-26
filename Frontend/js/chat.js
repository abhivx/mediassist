// Chat widget: a floating button + chat window for logged-in patients.
// Uses helpers from app.js (getUser, api, escapeHtml), so app.js must load first.

(function () {
  // Only patients get the assistant. Visitors and admins see nothing.
  const user = getUser();
  if (!user || user.role !== "patient") return;

  const WELCOME =
    "Hello " + user.full_name.split(" ")[0] + "! I can help you book, check, " +
    "reschedule or cancel appointments. I can't give medical advice.";

  // ---------- 1. Build the widget (static markup, no user data in it) ----------
  const root = document.createElement("div");
  root.id = "chat-widget";
  root.innerHTML =
    '<button id="chat-toggle" type="button" aria-label="Open assistant">Chat</button>' +
    '<section id="chat-window" hidden>' +
    '  <header class="chat-header">' +
    "    <strong>MediAssist assistant</strong>" +
    '    <span>' +
    '      <button id="chat-clear" type="button" title="Clear chat history">Clear</button>' +
    '      <button id="chat-close" type="button" aria-label="Close">&times;</button>' +
    "    </span>" +
    "  </header>" +
    '  <div id="chat-messages" aria-live="polite"></div>' +
    '  <form id="chat-form">' +
    '    <input id="chat-input" type="text" maxlength="1000" autocomplete="off" ' +
    '           placeholder="Type your message...">' +
    '    <button id="chat-send" type="submit">Send</button>' +
    "  </form>" +
    "</section>";
  document.body.appendChild(root);

  const toggle = document.getElementById("chat-toggle");
  const windowEl = document.getElementById("chat-window");
  const messagesEl = document.getElementById("chat-messages");
  const form = document.getElementById("chat-form");
  const input = document.getElementById("chat-input");
  const sendBtn = document.getElementById("chat-send");

  let historyLoaded = false;
  let busy = false;

  // ---------- 2. Safe rendering of the assistant's text ----------
  // Escape FIRST (so any <script> becomes harmless text), then add our own
  // formatting: **bold**, "- item" lists, and line breaks.
  function renderReply(text) {
    const safe = escapeHtml(text).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
    const lines = safe.split("\n");
    let html = "";
    let inList = false;
    lines.forEach(function (line) {
      const item = line.match(/^\s*(?:[-*]|\d+\.)\s+(.*)$/);
      if (item) {
        if (!inList) { html += "<ul>"; inList = true; }
        html += "<li>" + item[1] + "</li>";
      } else {
        if (inList) { html += "</ul>"; inList = false; }
        if (line.trim() !== "") html += "<p>" + line + "</p>";
      }
    });
    if (inList) html += "</ul>";
    return html;
  }

  // ---------- 3. Showing messages ----------
  function scrollToBottom() {
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  function addMessage(role, text, extraClass) {
    const bubble = document.createElement("div");
    bubble.className = "chat-bubble " + (role === "patient" ? "chat-me" : "chat-bot");
    if (extraClass) bubble.classList.add(extraClass);
    if (role === "patient") {
      bubble.textContent = text;          // the patient's own text: plain text only
    } else {
      bubble.innerHTML = renderReply(text); // assistant text: escaped, then formatted
    }
    messagesEl.appendChild(bubble);
    scrollToBottom();
    return bubble;
  }

  function showTyping() {
    const bubble = document.createElement("div");
    bubble.className = "chat-bubble chat-bot chat-typing";
    bubble.textContent = "Typing...";
    messagesEl.appendChild(bubble);
    scrollToBottom();
    return bubble;
  }

  // ---------- 4. History ----------
  async function loadHistory() {
    messagesEl.innerHTML = "";
    addMessage("assistant", WELCOME);
    try {
      const rows = await api("/api/chat/history");
      rows.forEach(function (row) { addMessage(row.role, row.message); });
    } catch (error) {
      addMessage("assistant", "Could not load your earlier messages.", "chat-error");
    }
    historyLoaded = true;
  }

  async function clearHistory() {
    if (!confirm("Delete your saved chat history?")) return;
    try {
      await api("/api/chat/history", { method: "DELETE" });
      messagesEl.innerHTML = "";
      addMessage("assistant", "Chat history cleared. " + WELCOME);
    } catch (error) {
      addMessage("assistant", error.message, "chat-error");
    }
  }

  // ---------- 5. Sending ----------
  async function sendMessage(text) {
    busy = true;
    sendBtn.disabled = true;
    input.disabled = true;

    addMessage("patient", text);
    const typing = showTyping();

    try {
      const data = await api("/api/chat", { method: "POST", body: { message: text } });
      typing.remove();
      addMessage("assistant", data.reply);
      document.dispatchEvent(new CustomEvent("chat-reply"));
    } catch (error) {
      typing.remove();
      addMessage("assistant", error.message, "chat-error");
    }

    busy = false;
    sendBtn.disabled = false;
    input.disabled = false;
    input.focus();
  }

  form.addEventListener("submit", function (event) {
    event.preventDefault();
    const text = input.value.trim();
    if (!text || busy) return;
    input.value = "";
    sendMessage(text);
  });

  // ---------- 6. Open / close ----------
  function openChat() {
    windowEl.hidden = false;
    toggle.hidden = true;
    if (!historyLoaded) loadHistory();
    input.focus();
  }

  function closeChat() {
    windowEl.hidden = true;
    toggle.hidden = false;
  }

  toggle.addEventListener("click", openChat);
  document.getElementById("chat-close").addEventListener("click", closeChat);
  document.getElementById("chat-clear").addEventListener("click", clearHistory);
})();
