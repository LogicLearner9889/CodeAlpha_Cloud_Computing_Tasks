(() => {
  const base = new URL(document.currentScript.src).origin;
  const root = document.body.appendChild(document.createElement("div")).attachShadow({mode: "open"});
  root.innerHTML = `<style>
    *{box-sizing:border-box;font:15px/1.4 "Segoe UI",sans-serif}
    .open{position:fixed;right:16px;bottom:16px;z-index:9999}
    section{position:fixed;right:16px;bottom:70px;width:min(340px,calc(100vw - 32px));height:min(460px,75vh);
      display:flex;flex-direction:column;background:#fff;color:#172a2e;border:2px solid #0f5c63;border-radius:10px;z-index:9999}
    section[hidden]{display:none}
    header{background:#0f5c63;color:#fff;padding:10px}
    .log{flex:1;overflow-y:auto;padding:10px}
    p{margin:6px 0;padding:8px 10px;border-radius:8px;background:#e8f1f2;overflow-wrap:anywhere}
    p.me{background:#0f5c63;color:#fff;margin-left:40px}
    button{background:#0f5c63;color:#fff;border:0;border-radius:6px;padding:8px 12px;margin:2px;cursor:pointer}
    form{display:flex;padding:8px;gap:6px}
    input{flex:1;min-width:0;padding:8px;border:1px solid #777;border-radius:6px}
  </style>
  <section hidden aria-label="Chat"><header>Store assistant</header>
    <div class="log" aria-live="polite"></div>
    <form><input maxlength="500" placeholder="Type your question" aria-label="Your question"><button>Send</button></form>
  </section><button class="open">Chat with us</button>`;
  const $ = s => root.querySelector(s);
  const log = $(".log"), input = $("input"), panel = $("section");
  const add = (tag, text, cls) => {
    const el = log.appendChild(document.createElement(tag));
    el.textContent = text;
    if (cls) el.className = cls;
    log.scrollTop = log.scrollHeight;
    return el;
  };
  async function post(path, data) {
    const res = await fetch(base + path, {method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify(data), signal: AbortSignal.timeout(8000)});
    const out = await res.json();
    if (!res.ok) throw new Error(out.error);
    return out;
  }
  async function send(message) {
    add("p", message, "me");
    try {
      const out = await post("/api/chat", {message});
      add("p", out.answer);
      for (const s of out.suggestions) add("button", s).onclick = () => send(s);
      if (out.intent && !["greeting", "thanks", "bye"].includes(out.intent)) {
        const choices = [["Helpful", true], ["Not helpful", false]].map(([label, helpful]) => {
          const b = add("button", label);
          b.onclick = () => {
            post("/api/feedback", {intent: out.intent, helpful}).catch(() => {});
            choices.forEach(c => c.remove());
          };
          return b;
        });
      }
    } catch (e) {
      add("p", e instanceof TypeError || e.name === "TimeoutError" ? "Cannot connect. Please try again." : e.message);
    }
  }
  $(".open").onclick = () => {
    panel.hidden = !panel.hidden;
    if (!log.children.length) add("p", "Hello. Ask me about delivery, returns or payment.");
    if (!panel.hidden) input.focus();
  };
  $("form").onsubmit = e => {
    e.preventDefault();
    const message = input.value.trim();
    input.value = "";
    if (message) send(message);
  };
})();
