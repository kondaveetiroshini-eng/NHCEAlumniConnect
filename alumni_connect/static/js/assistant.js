// Buddy chat widget: keeps the conversation in sessionStorage and renders replies as plain text.
(() => {
  const root = document.querySelector(".buddy");
  if (!root) return;
  const toggle = root.querySelector(".buddy-toggle");
  const panel = root.querySelector(".buddy-panel");
  const log = root.querySelector(".buddy-log");
  const form = root.querySelector(".buddy-form");
  const input = root.querySelector("#buddy-input");
  const send = root.querySelector(".buddy-send");
  const chips = root.querySelector(".buddy-chips");
  const csrfMeta = document.querySelector('meta[name="csrf-token"]');
  let csrf = csrfMeta?.content || "";
  const storeKey = `buddy:${root.dataset.user}`;
  const greeting = log.innerHTML;
  let history = [];
  let busy = false;

  try { history = JSON.parse(sessionStorage.getItem(storeKey) || "[]"); } catch { history = []; }

  // Same-site paths such as /profile become links; everything else stays plain text.
  function addText(el, text) {
    text.split(/(\s\/[a-z0-9\-/]*[a-z0-9\-/])/i).forEach((part) => {
      const match = part.match(/^(\s)(\/[a-z0-9\-/]*)$/i);
      if (match && !match[2].startsWith("//")) {
        el.append(match[1]);
        const a = document.createElement("a");
        a.href = match[2];
        a.textContent = match[2];
        el.append(a);
      } else {
        el.append(part);
      }
    });
  }

  function bubble(role, text, extraClass = "") {
    const p = document.createElement("p");
    p.className = `buddy-msg buddy-msg-${role === "user" ? "me" : "bot"} ${extraClass}`.trim();
    addText(p, ` ${text}`);
    log.append(p);
    log.scrollTop = log.scrollHeight;
    return p;
  }

  function render() {
    log.innerHTML = greeting;
    history.forEach((m) => bubble(m.role, m.content));
    chips.hidden = history.length > 0;
  }

  function save() { sessionStorage.setItem(storeKey, JSON.stringify(history.slice(-12))); }

  function open(state) {
    panel.hidden = !state;
    toggle.setAttribute("aria-expanded", String(state));
    root.classList.toggle("is-open", state);
    if (state) { log.scrollTop = log.scrollHeight; input.focus(); } else { toggle.focus(); }
  }

  async function ask(text) {
    text = text.trim();
    if (!text || busy) return;
    busy = true;
    send.disabled = true;
    chips.hidden = true;
    history.push({ role: "user", content: text });
    save();
    bubble("user", text);
    input.value = "";
    const typing = document.createElement("p");
    typing.className = "buddy-msg buddy-msg-bot buddy-typing";
    typing.setAttribute("aria-label", "Buddy is typing");
    typing.innerHTML = "<span></span><span></span><span></span>";
    log.append(typing);
    log.scrollTop = log.scrollHeight;
    const slowHint = setTimeout(() => {
      const hint = document.createElement("em");
      hint.className = "buddy-typing-hint";
      hint.textContent = "Sniffing out a good answer - this can take up to a minute...";
      typing.append(hint);
      log.scrollTop = log.scrollHeight;
    }, 5000);
    try {
      const send = () => fetch(root.dataset.chatUrl, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRFToken": csrf },
        body: JSON.stringify({ messages: history }),
      });
      let response = await send();
      // A tab left open past the security token's lifetime gets a non-JSON 400; refresh the token once.
      if (response.status === 400 && !(response.headers.get("Content-Type") || "").includes("json")) {
        const fresh = await fetch(root.dataset.chatUrl.replace(/chat$/, "token")).then((r) => r.json());
        csrf = fresh.token;
        if (csrfMeta) csrfMeta.content = csrf;
        response = await send();
      }
      const data = await response.json().catch(() => ({}));
      typing.remove();
      if (response.ok && data.reply) {
        history.push({ role: "assistant", content: data.reply });
        save();
        bubble("assistant", data.reply);
      } else {
        history.pop();
        save();
        bubble("assistant", data.error || "Something went wrong. Please try again.", "buddy-msg-error");
      }
    } catch {
      typing.remove();
      history.pop();
      save();
      bubble("assistant", "I couldn't reach the server. Check your connection and try again.", "buddy-msg-error");
    } finally {
      clearTimeout(slowHint);
      busy = false;
      send.disabled = false;
      input.focus();
    }
  }

  toggle.addEventListener("click", () => open(panel.hidden));
  root.querySelector("[data-buddy-close]").addEventListener("click", () => open(false));
  root.querySelector("[data-buddy-clear]").addEventListener("click", () => {
    history = [];
    save();
    render();
    input.focus();
  });
  panel.addEventListener("keydown", (e) => { if (e.key === "Escape") open(false); });
  chips.addEventListener("click", (e) => { if (e.target.matches(".buddy-chip")) ask(e.target.textContent); });
  form.addEventListener("submit", (e) => { e.preventDefault(); ask(input.value); });
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); ask(input.value); }
  });
  input.addEventListener("input", () => {
    input.style.height = "auto";
    input.style.height = `${Math.min(input.scrollHeight, 120)}px`;
    input.style.overflowY = input.scrollHeight > 120 ? "auto" : "hidden";
  });
  render();
})();
