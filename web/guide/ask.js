// Mark any words in an answer (or in the course guide), and ask about exactly these words. A small bar appears beside them:
// explain, simpler, an example, more, or a question of your own. The words go in front of the message as a quotation
// (marked.py reads it again), and stand above your question in the chat.
"use strict";

const ASK = {
  en: [["Explain", "Explain this."], ["Simpler", "Say this more simply."], ["Example", "Give me an example for this."], ["More", "Tell me more about this."], ["Ask…", null]],
  ar: [["اشرح", "اشرح هاد."], ["أبسط", "احكيها بشكل أبسط."], ["مثال", "اعطيني مثال على هاد."], ["أكثر", "احكيلي أكثر عن هاد."], ["اسأل…", null]]
};
const isArabic = function (text) { return (String(text).match(/[\u0600-\u06ff]/g) || []).length > String(text).length * .3; };
// "> the marked words" and the question. source: the page of the course guide
function quoted(words, wish, source) { return "> " + words + (source ? "\n> — " + source : "") + "\n\n" + wish; }
// A message that begins with a quotation: { words, source, rest }, or null
function readQuote(text) {
  const lines = String(text || "").split("\n"); let k = 0; while (k < lines.length && lines[k][0] === ">") k++; if (!k) return null;
  const q = lines.slice(0, k).map(function (l) { return l.slice(1).trim(); }), source = q.length > 1 && q[q.length - 1][0] === "—" ? q.pop().slice(1).trim() : ""; return { words: q.join(" "), source: source, rest: lines.slice(k).join("\n").trim() };
}

const Marks = {
  bar: null, held: null,                                   // held: the words that wait above the message box
  // the marked words, when they are the tutor's: { words, rect, source }
  now: function () {
    const s = window.getSelection(); if (!s || s.isCollapsed || !s.rangeCount) return null; const words = this.whole(s.getRangeAt(0), s.toString()).replace(/\s+/g, " ").trim(); if (words.length < 2 || !/[\p{L}\p{N}]/u.test(words)) return null;
    const up = function (n) { return n && (n.nodeType === 1 ? n : n.parentElement); }, a = up(s.anchorNode), b = up(s.focusNode); if (!a || !b) return null; const box = a.closest(".bot .msg, .gd-topic"); if (!box || !box.contains(b) || a.closest("input, textarea, button, .lab, .ask-bar")) return null;
    const rects = s.getRangeAt(0).getClientRects(), rect = rects.length ? [rects[0], rects[rects.length - 1]] : [s.getRangeAt(0).getBoundingClientRect()]; const page = box.closest(".gd-topic"); return { words: words.length > 700 ? words.slice(0, 700).replace(/\s\S*$/, "") + " …" : words, first: rect[0], last: rect[rect.length - 1], source: page ? page.dataset.title || "" : "" };
  },
  // "e Internet, really? The" -> "the Internet, really? There": a mouse often stops inside a word
  whole: function (r, text) {
    const word = /[\p{L}\p{N}\u064b-\u0652’'-]/u, a = r.startContainer, b = r.endContainer; let i = r.startOffset, k = r.endOffset, before = "", after = "";
    if (a.nodeType === 3 && word.test(a.data[i] || "")) while (i && before.length < 30 && word.test(a.data[i - 1])) before = a.data[--i] + before;
    if (b.nodeType === 3 && word.test(b.data[k - 1] || "")) while (k < b.data.length && after.length < 30 && word.test(b.data[k])) after += b.data[k++];
    return before + text + after;
  },
  look: function () { const m = Marks.now(); if (!m) { Marks.hide(); return; } Marks.show(m); },
  show: function (m) {
    this.hide(); const self = this, ar = isArabic(m.words), bar = this.bar = el("div", "ask-bar"); bar.setAttribute("role", "toolbar"); bar.setAttribute("aria-label", "Ask about the marked words"); if (ar) bar.dir = "rtl";
    ASK[ar ? "ar" : "en"].forEach(function (a, k) { const b = el("button", k === 4 ? "own" : null, a[0]); b.type = "button"; b.onpointerdown = function (e) { e.preventDefault(); }; b.onclick = function () { self.take(m, a[1]); }; bar.appendChild(b); });
    document.body.appendChild(bar); const w = bar.offsetWidth, h = bar.offsetHeight, touch = matchMedia("(pointer: coarse)").matches, below = touch || m.first.top < h + 64, y = below ? m.last.bottom + (touch ? 26 : 10) : m.first.top - h - 10, x = below ? m.last.left + m.last.width / 2 : m.first.left + m.first.width / 2;
    bar.style.left = Math.max(8, Math.min(window.innerWidth - w - 8, x - w / 2)) + "px"; bar.style.top = Math.max(60, Math.min(window.innerHeight - h - 8, y)) + "px";
  },
  hide: function () { if (this.bar) { this.bar.remove(); this.bar = null; } },
  take: function (m, wish) {
    this.hide(); const s = window.getSelection(); if (wish && busy) { setStatus("Wait for the current answer to finish first.", 4000); return; } if (s) s.removeAllRanges();
    if (m.source && Guide.open) Guide.hide(); if (wish) { send(quoted(m.words, wish, m.source)); return; } this.hold(m); input.focus();
  },
  hold: function (m) {                                      // "Ask…": the words wait above the box until the question is written
    this.held = m; const old = document.getElementById("marked"); if (old) old.remove(); if (!m) return; const self = this, c = quoteView(m); c.id = "marked"; const x = el("button", "ico", "×"); x.type = "button"; x.title = "Don't ask about these words"; x.setAttribute("aria-label", x.title); x.onclick = function () { self.hold(null); input.focus(); }; c.appendChild(x);
    const bar = document.getElementById("bar"); bar.insertBefore(c, bar.firstChild);
  },
  // the question from the box, together with the words that wait
  with: function (text) { const m = this.held; if (!m) return text; this.hold(null); return quoted(m.words, text, m.source); }
};
function quoteView(q) { const c = el("blockquote", "quote"); c.dir = "auto"; c.appendChild(el("span", null, q.words)); if (q.source) c.appendChild(el("small", null, q.source)); return c; }

(function () {
  if (SITE) return;                                         // the web version of the guide has no tutor
  let timer = null; const soon = function (ms) { clearTimeout(timer); timer = setTimeout(Marks.look, ms); };
  document.addEventListener("selectionchange", function () { const s = window.getSelection(); if (!s || s.isCollapsed) { clearTimeout(timer); Marks.hide(); } else soon(matchMedia("(pointer: coarse)").matches ? 420 : 260); });
  document.addEventListener("scroll", function () { if (Marks.bar) { Marks.hide(); soon(260); } }, true); window.addEventListener("resize", function () { Marks.hide(); });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && Marks.bar) { e.stopPropagation(); Marks.hide(); const s = window.getSelection(); if (s) s.removeAllRanges(); } }, true);
})();
