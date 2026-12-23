// The colours of the lesson player in each look of the app (Settings > Look), light and dark.
// The same looks as looks.py and the page's own styles, for a canvas: numbers and colours only.
"use strict";

const LESSON_LOOKS = {
  minimal: {
    light: { bg: ["#faf9f6", "#f3f1ea"], text: "#1f1e1c", muted: "#6b6862", line: "#d5d1c6", panel: "#ffffff", panelLine: "#e2dfd6", soft: "#eceefb",
      accent: "#4f5bd5", second: "#0f8b8d", good: "#2f855a", bad: "#c53030", warn: "#b7791f", violet: "#8250c4", on: "#ffffff" },
    dark: { bg: ["#1f1e1c", "#181715"], text: "#ece9e2", muted: "#a9a69f", line: "#4a4843", panel: "#282724", panelLine: "#3d3c38", soft: "#2b2c45",
      accent: "#8c95f0", second: "#5fd3c9", good: "#68d391", bad: "#fc8181", warn: "#f6c164", violet: "#c4a5f5", on: "#14152b" },
    font: "Inter, 'Segoe UI', 'Noto Sans', system-ui, sans-serif", radius: 16, finish: "flat"
  },
  classic: {
    light: { bg: ["#ffffff", "#f1f6fb"], text: "#0f172a", muted: "#5b6b82", line: "#cbd5e1", panel: "#ffffff", panelLine: "#d9e2ec", soft: "#e0f2fe",
      accent: "#0284c7", second: "#7c3aed", good: "#15803d", bad: "#b91c1c", warn: "#c2410c", violet: "#7c3aed", on: "#ffffff" },
    dark: { bg: ["#0f172a", "#0b1120"], text: "#e2e8f0", muted: "#94a3b8", line: "#3b4a63", panel: "#162036", panelLine: "#2a3a55", soft: "#12304a",
      accent: "#38bdf8", second: "#a78bfa", good: "#4ade80", bad: "#f87171", warn: "#fb923c", violet: "#a78bfa", on: "#062030" },
    font: "'Segoe UI', Inter, 'Noto Sans', system-ui, sans-serif", radius: 10, finish: "flat"
  },
  aero: {
    light: { bg: ["#dff5ff", "#9fdcf8"], text: "#0b3a57", muted: "#3f6f8c", line: "#8cc9e6", panel: "rgba(255,255,255,.72)", panelLine: "rgba(255,255,255,.95)",
      soft: "rgba(255,255,255,.55)", accent: "#0a84c6", second: "#3c9a2f", good: "#1f8a3a", bad: "#c22f2f", warn: "#c46a00", violet: "#6d4fd6", on: "#ffffff" },
    dark: { bg: ["#0c4a6e", "#052338"], text: "#e8f8ff", muted: "#9fd0e8", line: "#2f7ba1", panel: "rgba(255,255,255,.12)", panelLine: "rgba(255,255,255,.28)",
      soft: "rgba(120,210,255,.18)", accent: "#5cc8ff", second: "#9be36b", good: "#7ee08a", bad: "#ff8f8f", warn: "#ffc46b", violet: "#b8a5ff", on: "#04263b" },
    font: "'Segoe UI', 'Frutiger', 'Noto Sans', system-ui, sans-serif", radius: 20, finish: "glass"
  },
  cybercore: {
    light: { bg: ["#f4f2ff", "#e3dcff"], text: "#14082b", muted: "#5a4f7a", line: "#b9adea", panel: "#ffffff", panelLine: "#c9b8ff", soft: "#ebe3ff",
      accent: "#a100e0", second: "#0088a8", good: "#008a43", bad: "#d6004f", warn: "#c25400", violet: "#7a2bff", on: "#ffffff" },
    dark: { bg: ["#07021a", "#020008"], text: "#e8f7ff", muted: "#8aa5c8", line: "#3a2a72", panel: "#0c0722", panelLine: "#33246b", soft: "#160736",
      accent: "#00f0ff", second: "#ff3df0", good: "#39ff14", bad: "#ff2a6d", warn: "#ffb300", violet: "#b388ff", on: "#05010d" },
    font: "'Share Tech Mono', 'JetBrains Mono', Consolas, 'DejaVu Sans Mono', monospace", radius: 3, finish: "neon"
  },
  y2k: {
    light: { bg: ["#fff0fb", "#e6e0ff"], text: "#3a1450", muted: "#80609a", line: "#dcb4ec", panel: "rgba(255,255,255,.8)", panelLine: "#ffffff", soft: "#ffe0f7",
      accent: "#d92ba0", second: "#6a53ea", good: "#168a70", bad: "#e8235f", warn: "#c46d00", violet: "#6a53ea", on: "#ffffff" },
    dark: { bg: ["#2a1046", "#12051f"], text: "#fbe9ff", muted: "#c7a6dc", line: "#63388a", panel: "rgba(255,255,255,.09)", panelLine: "rgba(255,190,245,.35)",
      soft: "#3a1a5c", accent: "#ff7ad9", second: "#a99bff", good: "#5ef0c8", bad: "#ff7096", warn: "#ffc46b", violet: "#a99bff", on: "#2a0d3a" },
    font: "'Trebuchet MS', 'Comic Neue', 'Noto Sans', system-ui, sans-serif", radius: 26, finish: "chrome"
  }
};

function lookOf(name, dark) {
  const l = LESSON_LOOKS[name] || LESSON_LOOKS.minimal, colors = dark ? l.dark : l.light;
  return Object.assign({ bg0: colors.bg[0], name: LESSON_LOOKS[name] ? name : "minimal", dark: !!dark, font: l.font, radius: l.radius, finish: l.finish }, colors);
}

// "#rrggbb" + amount -> a colour between two others, or the same colour see-through
function mix(a, b, q) {
  const p = function (c) { const v = parseInt(c.slice(1), 16); return [v >> 16, (v >> 8) & 255, v & 255]; };
  const x = p(a), y = p(b);
  return "#" + [0, 1, 2].map(function (i) { return Math.round(x[i] + (y[i] - x[i]) * q).toString(16).padStart(2, "0"); }).join("");
}
function fade(color, alpha) {
  if (color[0] !== "#") return color;
  const v = parseInt(color.slice(1), 16);
  return "rgba(" + (v >> 16) + "," + ((v >> 8) & 255) + "," + (v & 255) + "," + alpha + ")";
}
