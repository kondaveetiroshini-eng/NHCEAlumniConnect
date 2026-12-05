// Live updates over a WebSocket: notification bell, pop-up toasts and real-time chat messages.
(() => {
  if (!document.body.dataset.live || !("WebSocket" in window)) return;
  const bell = document.querySelector(".bell");
  const count = bell && bell.querySelector(".bell-count");
  const chat = document.getElementById("chat-log");
  let retry = 1000;

  function setUnread(n) {
    if (!count) return;
    count.textContent = n > 99 ? "99+" : String(n);
    count.hidden = n === 0;
    bell.setAttribute("aria-label", `Notifications: ${n} unread`);
    if (n > 0) { bell.classList.remove("ring"); void bell.offsetWidth; bell.classList.add("ring"); }
  }

  let toasts = document.querySelector(".toasts");
  function toast(text, url) {
    if (!toasts) {
      toasts = document.createElement("div");
      toasts.className = "toasts";
      toasts.setAttribute("role", "status");
      document.body.append(toasts);
    }
    const item = document.createElement("a");
    item.className = "toast";
    item.href = url;
    item.textContent = text;
    toasts.append(item);
    setTimeout(() => item.classList.add("is-leaving"), 6000);
    setTimeout(() => item.remove(), 6600);
  }

  function addMessage(event) {
    if (!chat || String(event.connection_id) !== chat.dataset.connectionId) return false;
    if (chat.querySelector(`[data-message-id="${event.id}"]`)) return true;
    chat.querySelector("[data-chat-empty]")?.remove();
    const mine = String(event.sender_id) === chat.dataset.me;
    const article = document.createElement("article");
    article.className = `record message${mine ? " message-mine" : ""} is-new`;
    article.dataset.messageId = event.id;
    const meta = document.createElement("p");
    meta.className = "record-meta";
    meta.textContent = `${mine ? "You" : event.sender} \u00b7 ${event.time}`;
    const body = document.createElement("p");
    body.className = "post-body";
    body.textContent = event.body;
    article.append(meta, body);
    chat.querySelector("#latest")?.removeAttribute("id");
    article.id = "latest";
    chat.append(article);
    article.scrollIntoView({ behavior: "smooth", block: "nearest" });
    return true;
  }

  function connect() {
    const ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws`);
    ws.addEventListener("open", () => { retry = 1000; });
    ws.addEventListener("message", (e) => {
      let event;
      try { event = JSON.parse(e.data); } catch { return; }
      if (event.type === "notification") {
        setUnread(event.unread);
        const onThisChat = chat && event.url && location.pathname.startsWith("/connections/");
        if (!onThisChat) toast(event.text, event.url);
      } else if (event.type === "notification-count") {
        setUnread(event.unread);
      } else if (event.type === "message") {
        addMessage(event);
      }
    });
    ws.addEventListener("close", () => {
      setTimeout(connect, retry);
      retry = Math.min(retry * 2, 30000);
    });
  }
  connect();

  // Send chat messages without reloading; the WebSocket echo adds them to the log.
  const form = document.querySelector("[data-chat-form] form");
  if (form && chat) {
    const box = form.querySelector("textarea");
    box?.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); form.requestSubmit(); }
    });
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!box || !box.value.trim()) return;
      const button = form.querySelector("button[type=submit]");
      button.disabled = true;
      try {
        const response = await fetch(form.action, {
          method: "POST", body: new FormData(form), headers: { "X-Requested-With": "fetch" },
        });
        if (response.ok) {
          box.value = "";
          const { id } = await response.json();
          // If the live connection is down, reload so the message still shows.
          setTimeout(() => { if (!chat.querySelector(`[data-message-id="${id}"]`)) location.reload(); }, 2500);
        } else { form.submit(); }
      } catch {
        form.submit();
      } finally {
        button.disabled = false;
        box.focus();
      }
    });
  }
})();
