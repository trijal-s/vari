/*
 * Vari chat widget: one script tag adds a floating GST helper to any page.
 *
 *   <script src="vari-widget.js" data-api="/ask"></script>
 *
 * Optional attributes: data-title, data-color.
 */
(function () {
  "use strict";

  const script = document.currentScript;
  const API = (script && script.dataset.api) || "/ask";
  const TITLE = (script && script.dataset.title) || "Vari";
  const COLOR = (script && script.dataset.color) || "#0F766E";
  const TIMEOUT_MS = 60000;

  const EXAMPLES = [
    "Can I use the composition scheme if I also do small repairs?",
    "Do composition dealers file returns every month?",
    "Can a composition dealer claim back GST paid to suppliers?",
  ];

  const css = `
  .vari-root, .vari-root * { box-sizing: border-box; font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
  .vari-launch { position: fixed; right: 20px; bottom: 20px; z-index: 2147483000; display: flex; align-items: center; gap: 10px;
    background: ${COLOR}; color: #fff; border: 0; border-radius: 999px; padding: 12px 18px 12px 14px; cursor: pointer;
    font-size: 15px; font-weight: 600; box-shadow: 0 10px 30px rgba(15, 23, 42, .25); transition: transform .15s ease; }
  .vari-launch:hover { transform: translateY(-2px); }
  .vari-launch:focus-visible, .vari-panel button:focus-visible { outline: 3px solid #FBBF24; outline-offset: 2px; }
  .vari-input:focus { outline: none; border-color: ${COLOR}; box-shadow: 0 0 0 3px rgba(15, 118, 110, .15); }
  .vari-launch svg { width: 22px; height: 22px; }
  .vari-panel { position: fixed; right: 20px; bottom: 20px; z-index: 2147483001; width: 390px; height: min(640px, calc(100vh - 40px));
    display: none; flex-direction: column; background: #fff; border-radius: 18px; overflow: hidden;
    box-shadow: 0 24px 60px rgba(15, 23, 42, .28); border: 1px solid #E5E7EB; }
  .vari-panel.open { display: flex; animation: vari-in .18s ease-out; }
  @keyframes vari-in { from { opacity: 0; transform: translateY(12px); } to { opacity: 1; transform: none; } }
  .vari-head { background: ${COLOR}; color: #fff; padding: 14px 16px; display: flex; align-items: center; gap: 12px; }
  .vari-logo { width: 38px; height: 38px; border-radius: 50%; background: rgba(255,255,255,.18); display: grid; place-items: center;
    font-weight: 700; font-size: 17px; flex: none; }
  .vari-head-text { flex: 1; min-width: 0; }
  .vari-head-title { font-weight: 700; font-size: 16px; line-height: 1.2; }
  .vari-head-sub { font-size: 12.5px; opacity: .85; margin-top: 2px; }
  .vari-close { background: transparent; border: 0; color: #fff; cursor: pointer; width: 34px; height: 34px; border-radius: 8px;
    display: grid; place-items: center; }
  .vari-close:hover { background: rgba(255,255,255,.15); }
  .vari-body { flex: 1; overflow-y: auto; padding: 16px; background: #F7F9F9; display: flex; flex-direction: column; gap: 12px; }
  .vari-msg { max-width: 86%; padding: 10px 13px; border-radius: 14px; font-size: 14.5px; line-height: 1.5; color: #1F2937;
    word-wrap: break-word; }
  .vari-bot { background: #fff; border: 1px solid #E5E7EB; border-top-left-radius: 4px; align-self: flex-start; }
  .vari-user { background: ${COLOR}; color: #fff; border-top-right-radius: 4px; align-self: flex-end; }
  .vari-refused { background: #FFFBEB; border-color: #FDE68A; }
  .vari-cite { display: inline-block; min-width: 18px; padding: 0 5px; margin: 0 1px; border-radius: 6px; background: #E6F4F1;
    color: ${COLOR}; font-size: 11.5px; font-weight: 700; line-height: 18px; text-align: center; vertical-align: 1px; }
  .vari-disclaimer { margin-top: 8px; font-size: 12px; color: #6B7280; }
  .vari-sources { margin-top: 8px; border-top: 1px solid #F0F1F3; padding-top: 6px; }
  .vari-sources summary { cursor: pointer; font-size: 12.5px; font-weight: 600; color: ${COLOR}; list-style: none; }
  .vari-sources summary::-webkit-details-marker { display: none; }
  .vari-sources summary::before { content: "▸ "; }
  .vari-sources[open] summary::before { content: "▾ "; }
  .vari-source { margin-top: 8px; padding: 8px 10px; background: #F7F9F9; border-radius: 10px; font-size: 12.5px; }
  .vari-source-name { font-weight: 700; color: #374151; }
  .vari-source-q { font-style: italic; color: #374151; margin-top: 2px; }
  .vari-source-a { color: #6B7280; margin-top: 4px; }
  .vari-chips { display: flex; flex-direction: column; gap: 8px; align-self: stretch; }
  .vari-chip { text-align: left; background: #fff; border: 1px solid #CDE7E2; color: #134E4A; border-radius: 12px;
    padding: 9px 12px; font-size: 13.5px; cursor: pointer; }
  .vari-chip:hover { background: #E6F4F1; }
  .vari-typing { display: inline-flex; gap: 4px; padding: 4px 2px; }
  .vari-typing span { width: 7px; height: 7px; border-radius: 50%; background: #9CA3AF; animation: vari-dot 1.2s infinite; }
  .vari-typing span:nth-child(2) { animation-delay: .15s; } .vari-typing span:nth-child(3) { animation-delay: .3s; }
  @keyframes vari-dot { 0%, 60%, 100% { opacity: .3; transform: translateY(0); } 30% { opacity: 1; transform: translateY(-3px); } }
  .vari-foot { border-top: 1px solid #E5E7EB; padding: 10px 12px 8px; background: #fff; }
  .vari-form { display: flex; gap: 8px; align-items: flex-end; }
  .vari-input { flex: 1; resize: none; border: 1px solid #D1D5DB; border-radius: 12px; padding: 10px 12px; font-size: 14.5px;
    max-height: 110px; line-height: 1.4; color: #1F2937; }
  .vari-send { flex: none; width: 42px; height: 42px; border-radius: 12px; border: 0; background: ${COLOR}; color: #fff;
    cursor: pointer; display: grid; place-items: center; }
  .vari-send:disabled { opacity: .45; cursor: not-allowed; }
  .vari-note { font-size: 11px; color: #9CA3AF; text-align: center; margin-top: 6px; }
  @media (max-width: 480px) {
    .vari-panel { right: 0; bottom: 0; width: 100vw; height: 100vh; border-radius: 0; border: 0; }
    .vari-launch { right: 14px; bottom: 14px; }
  }`;

  const ICON_CHAT = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z"/></svg>';
  const ICON_CLOSE = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>';
  const ICON_SEND = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg>';

  function esc(text) {
    return String(text).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  // Escape first, then turn [2] into a citation chip and line breaks into <br>.
  function formatAnswer(text) {
    return esc(text)
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/\[(\d+)\]/g, '<span class="vari-cite" title="Source $1">$1</span>')
      .replace(/\n/g, "<br>");
  }

  const style = document.createElement("style");
  style.textContent = css;
  document.head.appendChild(style);

  const root = document.createElement("div");
  root.className = "vari-root";
  root.innerHTML = `
    <button class="vari-launch" type="button" aria-label="Open GST helper">${ICON_CHAT}<span>Ask a GST question</span></button>
    <section class="vari-panel" role="dialog" aria-label="${esc(TITLE)} GST helper">
      <header class="vari-head">
        <div class="vari-logo" aria-hidden="true">₹</div>
        <div class="vari-head-text">
          <div class="vari-head-title">${esc(TITLE)}</div>
          <div class="vari-head-sub">Official GST FAQs · cited answers</div>
        </div>
        <button class="vari-close" type="button" aria-label="Close">${ICON_CLOSE}</button>
      </header>
      <div class="vari-body" aria-live="polite"></div>
      <footer class="vari-foot">
        <form class="vari-form">
          <textarea class="vari-input" rows="1" maxlength="500" placeholder="Type your GST question…" aria-label="Your question"></textarea>
          <button class="vari-send" type="submit" aria-label="Send">${ICON_SEND}</button>
        </form>
        <div class="vari-note">Not tax advice. Confirm with a GST practitioner.</div>
      </footer>
    </section>`;
  document.body.appendChild(root);

  const launch = root.querySelector(".vari-launch");
  const panel = root.querySelector(".vari-panel");
  const body = root.querySelector(".vari-body");
  const form = root.querySelector(".vari-form");
  const input = root.querySelector(".vari-input");
  const send = root.querySelector(".vari-send");
  let busy = false;
  let greeted = false;

  function scrollDown() {
    body.scrollTop = body.scrollHeight;
  }

  function addMessage(html, who, extraClass) {
    const div = document.createElement("div");
    div.className = `vari-msg vari-${who}` + (extraClass ? " " + extraClass : "");
    div.innerHTML = html;
    body.appendChild(div);
    scrollDown();
    return div;
  }

  function greet() {
    if (greeted) return;
    greeted = true;
    addMessage(
      "Hi! I answer GST questions for small shop owners using official GST FAQs, and I show you where each answer comes from. What would you like to know?",
      "bot"
    );
    const chips = document.createElement("div");
    chips.className = "vari-chips";
    EXAMPLES.forEach((q) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "vari-chip";
      b.textContent = q;
      b.addEventListener("click", () => {
        chips.remove();
        ask(q);
      });
      chips.appendChild(b);
    });
    body.appendChild(chips);
  }

  function open() {
    panel.classList.add("open");
    launch.style.display = "none";
    greet();
    input.focus();
  }

  function close() {
    panel.classList.remove("open");
    launch.style.display = "";
    launch.focus();
  }

  function renderAnswer(data) {
    let html = formatAnswer(data.answer || "");
    if (data.disclaimer) html += `<div class="vari-disclaimer">${esc(data.disclaimer)}</div>`;
    const sources = data.sources || [];
    if (sources.length) {
      html += `<details class="vari-sources"><summary>Sources (${sources.length})</summary>`;
      sources.forEach((s) => {
        html += `<div class="vari-source">
          <div class="vari-source-name"><span class="vari-cite">${esc(s.n)}</span> ${esc(s.name)}</div>
          <div class="vari-source-q">${esc(s.question)}</div>
          <div class="vari-source-a">${esc(s.snippet)}…</div>
        </div>`;
      });
      html += "</details>";
    }
    addMessage(html, "bot", data.refused ? "vari-refused" : "");
  }

  async function ask(question) {
    question = question.trim();
    if (!question || busy) return;
    busy = true;
    send.disabled = true;
    const chips = body.querySelector(".vari-chips");
    if (chips) chips.remove();

    addMessage(esc(question), "user");
    const typing = addMessage('<span class="vari-typing" aria-label="Vari is typing"><span></span><span></span><span></span></span>', "bot");

    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
    try {
      const res = await fetch(API, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question }),
        signal: controller.signal,
      });
      if (!res.ok) throw new Error("HTTP " + res.status);
      const data = await res.json();
      typing.remove();
      renderAnswer(data);
    } catch (err) {
      typing.remove();
      addMessage("Sorry, I couldn't reach the server just now. Please try again in a moment.", "bot", "vari-refused");
    } finally {
      clearTimeout(timer);
      busy = false;
      send.disabled = false;
      input.focus();
    }
  }

  launch.addEventListener("click", open);
  root.querySelector(".vari-close").addEventListener("click", close);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && panel.classList.contains("open")) close();
  });

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const q = input.value;
    input.value = "";
    input.style.height = "";
    ask(q);
  });
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      form.requestSubmit();
    }
  });
  input.addEventListener("input", () => {
    input.style.height = "auto";
    input.style.height = Math.min(input.scrollHeight, 110) + "px";
  });

  window.VariWidget = { open, close, ask };
})();