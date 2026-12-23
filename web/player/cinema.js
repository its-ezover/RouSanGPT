// Real full screen: only the picture, and nothing else. A tap or a move of the mouse brings the buttons, and after
// a moment they go away again. A phone held upright gets the picture sideways, over the whole screen. (So the page asks
// for full screen, not the player: a browser doesn't let the element that fills the screen lie on its side.) It also works
// where a page may not ask for it (an iPhone, a page inside another page): then it fills all the room it has.
"use strict";

class Cinema {
  constructor(player) {
    this.p = player; this.on = false; this.turned = false; this.touch = false; const self = this;
    this.left = function () { if (self.whole && !Cinema.full()) self.leave(); };
    this.moved = function (e) { if (e.pointerType === "mouse") self.awake(); };
    this.down = function (e) { self.touch = e.pointerType !== "mouse"; if (e.target !== self.p.canvas) self.awake(); };
  }
  static full() { return document.fullscreenElement || document.webkitFullscreenElement || null; }
  toggle() { if (this.on) this.leave(); else this.enter(); }
  enter() {
    if (this.on) return; const self = this, p = this.p, root = p.root, page = document.documentElement, ask = page.requestFullscreen || page.webkitRequestFullscreen; this.on = true; this.whole = false; root.classList.add("cinema");
    ["fullscreenchange", "webkitfullscreenchange"].forEach(function (n) { document.addEventListener(n, self.left); }); root.addEventListener("pointermove", this.moved); root.addEventListener("pointerdown", this.down);
    p.fullBtn.innerHTML = LP_ICON.small; p.fullBtn.title = "Leave full screen"; p.fullBtn.setAttribute("aria-label", p.fullBtn.title); this.fit();
    Promise.resolve().then(function () { return ask ? ask.call(page, { navigationUI: "hide" }) : null; }).then(function () { self.whole = !!Cinema.full(); const o = screen.orientation; return self.whole && o && o.lock && Cinema.phone() ? o.lock("landscape") : null; })
      .catch(function () { /* not allowed here: the picture still fills the page */ }).then(function () { setTimeout(function () { self.fit(); }, 260); });
    if (p.startBox.style.display !== "none") p.play(); this.awake();
  }
  leave() {
    if (!this.on) return; const self = this, p = this.p, root = p.root, end = document.exitFullscreen || document.webkitExitFullscreen; this.on = this.turned = false; clearTimeout(this.timer);
    root.classList.remove("cinema", "idle", "resting", "asking"); root.style.cssText = ""; p.canvas.style.width = p.canvas.style.height = "";
    ["fullscreenchange", "webkitfullscreenchange"].forEach(function (n) { document.removeEventListener(n, self.left); }); root.removeEventListener("pointermove", this.moved); root.removeEventListener("pointerdown", this.down);
    p.fullBtn.innerHTML = LP_ICON.full; p.fullBtn.title = "Full screen"; p.fullBtn.setAttribute("aria-label", "Full screen"); try { screen.orientation.unlock(); } catch (e) { /* it was not locked */ }
    if (Cinema.full() && end) end.call(document); p.resize();
  }
  static phone() { return matchMedia("(pointer: coarse)").matches; }
  // the picture as large as the screen allows, sideways on a phone that is held upright
  fit() {
    if (!this.on) return; const root = this.p.root, w = window.innerWidth, h = window.innerHeight; this.turned = Cinema.phone() && h > w * 1.1;
    root.style.cssText = this.turned ? "inset:auto;top:0;left:0;width:" + h + "px;height:" + w + "px;transform-origin:0 0;transform:translateX(" + w + "px) rotate(90deg)" : "";
    const a = this.turned ? h : w, b = this.turned ? w : h, wide = Math.min(a, b * 16 / 9); this.p.canvas.style.width = Math.round(wide) + "px"; this.p.canvas.style.height = Math.round(wide * 9 / 16) + "px"; this.p.resize();
  }
  // the buttons are there, and go away when the lesson plays on
  awake() {
    if (!this.on) return; const self = this, root = this.p.root; root.classList.remove("idle"); root.classList.toggle("resting", !this.p.playing && !this.p.card); root.classList.toggle("asking", !!this.p.card); clearTimeout(this.timer);
    this.timer = setTimeout(function () { if (self.on && self.p.playing) root.classList.add("idle"); }, 2600);
  }
  // A tap on the picture: is it only for the buttons? (With a mouse, a click is always play or pause.)
  tapped() {
    if (!this.on || !this.touch) return false; const root = this.p.root;
    if (root.classList.contains("idle")) { this.awake(); return true; }
    if (this.p.playing) { clearTimeout(this.timer); root.classList.add("idle"); return true; }
    return false;
  }
}

// The screen of a phone goes dark after half a minute without a touch. Not while a lesson plays.
const awakeScreen = {
  lock: null, wanted: false,
  set: function (on) {
    this.wanted = on; const self = this; if (!on) { if (this.lock) { this.lock.release().catch(function () {}); this.lock = null; } return; }
    if (this.lock || !navigator.wakeLock || document.hidden) return; navigator.wakeLock.request("screen").then(function (l) { self.lock = l; l.addEventListener("release", function () { if (self.lock === l) self.lock = null; }); if (!self.wanted) self.set(false); }).catch(function () { /* not allowed here */ });
  }
};
document.addEventListener("visibilitychange", function () { if (!document.hidden && awakeScreen.wanted) awakeScreen.set(true); });
