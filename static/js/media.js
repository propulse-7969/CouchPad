export function initMedia(send, feedback, ready) {
 const pad = document.querySelector('#media-pad');
 let start = null;

 function command(a) {
  if (!ready()) return;
  send({ t: 'media', a });
  feedback(a);
 }

 pad.addEventListener('pointerdown', e => {
  if (!e.isPrimary || e.button !== 0) return;
  start = { id: e.pointerId, x: e.clientX, y: e.clientY };
  pad.setPointerCapture(e.pointerId);
 });

 pad.addEventListener('pointerup', e => {
  if (!start || start.id !== e.pointerId) return;
  const dx = e.clientX - start.x;
  const dy = e.clientY - start.y;
  start = null;
  command(Math.max(Math.abs(dx), Math.abs(dy)) < 25 ? 'play_pause' :
   Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? 'seek_forward' : 'seek_back') :
   (dy < 0 ? 'vol_up' : 'vol_down'));
 });

 for (const event of ['pointercancel', 'lostpointercapture']) {
  pad.addEventListener(event, () => start = null);
 }

 pad.addEventListener('keydown', e => {
  const a = { ' ': 'play_pause', Enter: 'play_pause', ArrowLeft: 'seek_back', ArrowRight: 'seek_forward', ArrowUp: 'vol_up', ArrowDown: 'vol_down' }[e.key];
  if (a) { e.preventDefault(); command(a); }
 });

 return () => { start = null; };
}