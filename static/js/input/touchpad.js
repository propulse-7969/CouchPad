import {settings} from '../settings.js';

const TAP_MS = 300;         // longer than this is a press, not a tap
const TAP_SLOP = 10;        // px a finger may wander and still count as a tap
const DRAG_WINDOW = 220;    // ms after a tap in which touching again starts tap-and-drag
const SCROLL_PX = 10;       // two-finger movement before a scroll starts (keeps two-finger taps clean)
const SWIPE_PX = 50;        // three/four-finger travel that triggers a swipe
const PX_PER_NOTCH = 22;    // two-finger travel per wheel notch at 1× scroll speed
const clamp = (value, limit) => Math.max(-limit, Math.min(limit, value));
const round = value => Math.round(value * 1000) / 1000;

/** Windows precision-touchpad gestures: move, tap/drag, two-finger scroll, 3/4-finger swipes and taps. */
export function touchpad(zone, send, haptic = () => {}) {
 const points = new Map(); // pointerId -> {x, y, travel}
 let g = null;             // the gesture in progress, from first finger down to last finger up
 let pendingTap = null;    // a single tap held back briefly so a second touch can turn it into a drag
 let wheel = {x: 0, y: 0};

 const click = b => { send({t: 'click', b, d: 1}); send({t: 'click', b, d: 0}); };
 function centroid() {
  let x = 0, y = 0;
  for (const p of points.values()) { x += p.x; y += p.y; }
  return {x: x / points.size, y: y / points.size};
 }
 // Re-measure from the current fingers, so adding or lifting one never makes anything jump.
 function baseline() {
  g.origin = g.last = centroid();
  wheel = {x: 0, y: 0};
 }

 function decide(count, moved) {
  if (count === 1) {
   return g.fingers > 1 ? null : 'move';           // null: leftover finger of a multi-finger gesture
  }
  if (count === 2) return moved >= SCROLL_PX ? 'scroll' : null; // zoom has its own buttons
  return 'swipe';
 }

 function scroll(dx, dy) {
  // Natural scrolling: content follows the fingers. Wheel dy > 0 scrolls up, dx > 0 scrolls right.
  const k = settings.scrollSpeed / PX_PER_NOTCH * (settings.naturalScroll ? 1 : -1);
  wheel.y += dy * k;
  wheel.x -= dx * k;
  if (Math.max(Math.abs(wheel.x), Math.abs(wheel.y)) < .1) return; // batch tiny movements
  // Rails: a mostly vertical or horizontal scroll stays on that axis.
  if (Math.abs(wheel.y) > 2 * Math.abs(wheel.x)) wheel.x = 0;
  else if (Math.abs(wheel.x) > 2 * Math.abs(wheel.y)) wheel.y = 0;
  send({t: 'scroll', dx: clamp(round(wheel.x), 100), dy: clamp(round(wheel.y), 100)});
  wheel = {x: 0, y: 0};
 }

 function swipe(count, c) {
  const style = count >= 4 ? settings.fourSwipe : settings.threeSwipe;
  if (g.fired || style === 'off') return;
  const dx = c.x - g.origin.x, dy = c.y - g.origin.y;
  if (Math.max(Math.abs(dx), Math.abs(dy)) < SWIPE_PX) return;
  g.fired = true;
  const action = Math.abs(dy) > Math.abs(dx)
   ? (dy < 0 ? 'task_view' : 'show_desktop')
   : (style === 'desktops' ? 'desktop_' : 'app_') + (dx < 0 ? 'next' : 'prev');
  send({t: 'gesture', g: action});
  haptic(20);
 }

 function tap(fingers) {
  if (fingers === 1) {
   if (!settings.tapClick) return;
   if (settings.tapDrag) pendingTap = setTimeout(() => { pendingTap = null; click('left'); }, DRAG_WINDOW);
   else click('left');
  } else if (fingers === 2) {
   if (settings.tapClick) click('right');
  } else if (fingers === 3) {
   if (settings.threeTap === 'search') send({t: 'gesture', g: 'search'});
   else if (settings.threeTap === 'middle') click('middle');
  }
 }

 // A tap must not take focus from the text field, or the phone keyboard closes while typing.
 zone.addEventListener('mousedown', e => e.preventDefault());
 zone.addEventListener('pointerdown', e => {
  zone.setPointerCapture(e.pointerId);
  points.set(e.pointerId, {x: e.clientX, y: e.clientY, travel: 0});
  if (!g) {
   g = {start: performance.now(), fingers: 1, travel: 0, mode: null, drag: false, armed: false, fired: false};
   // Touching again right after a tap grabs at once, so the drag follows from the first pixel.
   // (The first tap is never clicked separately; that would make Windows see a double-click.)
   if (pendingTap) {
    clearTimeout(pendingTap);
    pendingTap = null;
    Object.assign(g, {armed: true, drag: true, mode: 'drag'});
    send({t: 'click', b: 'left', d: 1});
    haptic(15);
   }
  } else {
   g.fingers = Math.max(g.fingers, points.size);
   // A second finger before the drag moved: it was a tap followed by a two-finger gesture, not a drag.
   if (g.armed && [...points.values()].every(p => p.travel < TAP_SLOP)) {
    send({t: 'click', b: 'left', d: 0});
    Object.assign(g, {armed: false, drag: false, mode: null});
   }
   // More fingers: decide again (move → scroll, or → swipe). A scroll, swipe or drag
   // already under way stays what it is, so a stray extra finger can't fire Task View mid-scroll.
   // Fingers that land within 150 ms of each other still count as one gesture starting together.
   if (g.mode !== 'drag' && (!g.mode || g.mode === 'move' || performance.now() - g.start < 150)) g.mode = null;
  }
  baseline();
 });

 zone.addEventListener('pointermove', e => {
  const p = points.get(e.pointerId);
  if (!p || !g) return;
  p.travel += Math.hypot(e.clientX - p.x, e.clientY - p.y);
  p.x = e.clientX;
  p.y = e.clientY;
  const c = centroid(), dx = c.x - g.last.x, dy = c.y - g.last.y;
  g.last = c;
  const count = points.size;
  if (!g.mode) {
   g.mode = decide(count, Math.hypot(c.x - g.origin.x, c.y - g.origin.y));
   // Scroll from where the fingers started, so the movement spent deciding isn't lost.
   if (g.mode === 'scroll') { scroll(c.x - g.origin.x, c.y - g.origin.y); return; }
  }
  if (g.mode === 'move' || g.mode === 'drag') {
   send({t: 'mouse', dx: clamp(dx * settings.sensitivity, 1000), dy: clamp(dy * settings.sensitivity, 1000)});
  } else if (g.mode === 'scroll') scroll(dx, dy);
  else if (g.mode === 'swipe') swipe(count, c);
 });

 function end(e, cancelled) {
  const p = points.get(e.pointerId);
  if (!p || !g) return;
  points.delete(e.pointerId);
  g.travel = Math.max(g.travel, p.travel);
  if (points.size && !cancelled) { baseline(); return; }
  points.clear();
  const quick = performance.now() - g.start < TAP_MS && g.travel < TAP_SLOP && !g.fired;
  if (g.drag) {
   send({t: 'click', b: 'left', d: 0});
   if (!cancelled && quick && g.fingers === 1) click('left'); // a quick second tap: complete the double-click
  } else if (!cancelled && quick) tap(g.fingers);
  g = null;
 }
 zone.addEventListener('pointerup', e => end(e, false));
 zone.addEventListener('pointercancel', e => end(e, true));
 zone.addEventListener('lostpointercapture', e => end(e, true));

 // Called when everything is released (mode switch, blur, disconnect); the server lets go of buttons itself.
 return () => {
  points.clear();
  g = null;
  clearTimeout(pendingTap);
  pendingTap = null;
  wheel = {x: 0, y: 0};
 };
}
