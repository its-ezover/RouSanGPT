// The phone app (android/) shows this same page. The server then writes data-phone="1" on it, and this file does what is
// different on a phone: the back button, the colour behind the clock, a screen that stays on. In a browser it does nothing.
"use strict";

const PHONE = document.documentElement.dataset.phone === "1";
const DEVICE = PHONE ? "phone" : "computer";                       // for sentences like "It is saved only on this computer."
const APP = window.AndroidApp || null;                             // MainActivity.java, Bridge

// The back button closes the topmost thing that is open. Returns false when nothing is: then the app goes to the background.
function phoneBack() {
  const covers = document.querySelector("#lightbox, .ask-bar, .lp, .lab, .pr");
  if (covers) { document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true })); return true; }
  if (!modalEl.classList.contains("hidden")) { hideModal(); return true; }
  if (sideEl.classList.contains("open")) { closeSide(); return true; }
  if (document.querySelector(".setup")) return false;
  if (Guide.open) {                                                // a topic, then the list of the topics, then the chat
    if (Guide.now) Guide.show(); else if (currentChat) openChat(currentChat); else newChat();
    return true;
  }
  return false;
}

if (PHONE) {
  // behind the clock and the battery: the colour of the page, in every look
  const paint = function () {
    if (!APP || !APP.look || !document.body) return;
    const c = getComputedStyle(document.body).getPropertyValue("--bg").trim() || "#ffffff", d = document.createElement("canvas").getContext("2d");
    d.fillStyle = c; const hex = d.fillStyle; if (hex[0] !== "#") return;
    const n = parseInt(hex.slice(1), 16); APP.look(hex, (n >> 16) * .3 + (n >> 8 & 255) * .59 + (n & 255) * .11 < 128);
  };
  new MutationObserver(paint).observe(document.documentElement, { attributes: true, attributeFilter: ["data-look", "data-theme"] });
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", paint);
  document.addEventListener("DOMContentLoaded", function () { paint(); input.placeholder = "Ask about networks or security..."; });

  // the screen stays on while a lesson plays (web/player/cinema.js): a page inside an app has to ask the app for that
  if (APP && APP.awake) {
    Object.defineProperty(navigator, "wakeLock", { configurable: true, value: { request: function () {
      APP.awake(true); return Promise.resolve({ addEventListener: function () {}, release: function () { APP.awake(false); return Promise.resolve(); } });
    } } });
  }

  // the student goes to another app: the lesson waits for him
  document.addEventListener("visibilitychange", function () { if (document.hidden && lessonNow && !lessonNow.closed && lessonNow.playing) lessonNow.pause(); });
}
