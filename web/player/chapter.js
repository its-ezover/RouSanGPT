// Several recordings as one lesson: a topic in full, or a whole chapter. The app sends the pieces
// (chapter_lessons.py): { id, title, first, items: [{ topic, title, lesson, more }], last }. "more" is what Packo
// tells about the sections that have no animation; "first" and "last" open and close a chapter.
//
//   together(data)  -> a lesson for LessonPlayer. Its voice has parts: which file belongs to which time.
"use strict";

function together(data) {
  const scenes = [], said = [], parts = [], topics = [], heard = data.items.every(function (i) { return i.lesson.voice; }), usable = function (l) { return l && (!heard || l.voice) ? l : null; }; let t = 0;
  const add = function (from, k, topic, name, alone) {        // one scene, with its piece of the recording
    const s = from.scenes[k], v = from.voice; scenes.push(Object.assign({}, s, { topic: topic, lesson: name }, alone ? { stage: "board", setup: {}, continues: false } : null)); if (!heard) return;
    const at = v.scenes[k].at + (v.shift || 0), long = (v.scenes[k + 1] ? v.scenes[k + 1].at : v.seconds) - v.scenes[k].at, p = parts[parts.length - 1]; said.push(Object.assign({}, v.scenes[k], { at: t }));
    if (p && p.file === v.file && Math.abs(p.shift + p.to - at) < .02) p.to = t + long; else parts.push({ from: t, to: t + long, file: v.file, shift: at - t }); t += long;
  };
  if (usable(data.first)) data.first.scenes.forEach(function (s, k) { add(data.first, k, null, data.title); });
  data.items.forEach(function (item) {
    const main = item.lesson, rest = usable(item.more), last = main.scenes.length - 1, short = main.scenes.some(function (s) { return s.section !== undefined; }); let order = [], before = null;
    main.scenes.forEach(function (s, k) { order.push([main, k, k === last && last ? 1e9 : s.section === undefined ? k ? 1e7 : -1 : s.section]); });      // hello, then the sections in their order, then what to remember
    if (rest) rest.scenes.forEach(function (s, k) { order.push([rest, k, short ? s.section : 1e8]); });
    order = order.map(function (o, i) { return o.concat(i); }).sort(function (a, b) { return a[2] - b[2] || a[3] - b[3]; }); topics.push({ topic: item.topic, title: item.title, scene: scenes.length });
    order.forEach(function (o) { add(o[0], o[1], item.topic, item.title, o[0].scenes[o[1]].continues && !(before && before[0] === o[0] && before[1] === o[1] - 1)); before = o; });
  });
  if (usable(data.last)) data.last.scenes.forEach(function (s, k) { add(data.last, k, null, data.title); });
  const one = data.items.length === 1 ? data.items[0].lesson : null;
  return { topic: data.id, title: data.title, source: one ? one.source : data.items.length + " topics", scenes: scenes, topics: topics, voice: heard ? { seconds: t, scenes: said, parts: parts } : null, remember: one ? one.remember : [], check: one ? one.check : null, long: true, of: one ? one.topic : null };
}
