import {settings} from '../settings.js';

const MAX_TEXT = 512;               // protocol limit for one text message
const CONTROL = /[\x00-\x1f\x7f]/g; // the server rejects control characters
// Android keyboards compose every Latin word, so those compositions are mirrored live.
// Other IMEs (kana, hangul…) are sent once the user commits the candidate.
const LIVE_COMPOSITION = /^[\p{Script=Latin}\p{N}\p{P}\p{S}\s]*$/u;
const KEYS = {Enter:'enter', Tab:'tab', Escape:'escape', ArrowLeft:'left', ArrowUp:'up', ArrowRight:'right', ArrowDown:'down'};

/** Keystrokes that turn `before` into `after` at the end of a line: some backspaces, then new text. */
export function planEdit(before, after) {
 const a = Array.from(before), b = Array.from(after);
 let same = 0;
 while (same < a.length && same < b.length && a[same] === b[same]) same++;
 return {backspaces: a.length - same, text: b.slice(same).join('')};
}

export function chunks(text, size = MAX_TEXT) {
 const chars = Array.from(text), out = [];
 for (let i = 0; i < chars.length; i += size) out.push(chars.slice(i, i + size).join(''));
 return out;
}

export function initKeyboard(send, ready) {
 const form = document.querySelector('#keyboard-form');
 const input = document.querySelector('#keyboard-text');
 const clearButton = document.querySelector('#keyboard-clear');
 const sendButton = document.querySelector('#keyboard-send');
 const status = document.querySelector('#keyboard-status');
 let mirror = '';      // what the laptop has already received from the field
 let composing = false;

 const live = () => settings.liveKeyboard;
 const say = text => { if (status.textContent !== text) status.textContent = text; };
 const clean = () => input.value.replace(CONTROL, ' ');
 function online() {
  if (ready()) return true;
  say('Not connected');
  return false;
 }

 // Live mode: make the laptop match the field. If offline, the mirror stays put and catches up later.
 function sync() {
  if (!live() || !online()) return;
  const value = clean(), {backspaces, text} = planEdit(mirror, value);
  if (!backspaces && !text) return;
  for (let i = 0; i < backspaces; i++) send({t:'key', key:'backspace'});
  for (const part of chunks(text)) send({t:'text', text:part});
  mirror = value;
  say('');
  // Keep the field short so a select-all + delete never floods the connection.
  const chars = Array.from(mirror);
  if (!composing && chars.length > 200) mirror = input.value = chars.slice(-100).join('');
 }

 function reset() { input.value = ''; mirror = ''; }

 function special(key) {
  sync();
  if (!online()) return;
  send({t:'key', key});
  // The laptop caret moved or the line was committed: start the phone field fresh.
  if (live()) reset();
  say('');
 }

 function sendDraft() {
  const value = clean();
  if (!value.trim()) return;
  if (!online()) return;
  for (const part of chunks(value)) send({t:'text', text:part});
  reset();
  say('');
 }

 function applyMode() {
  clearButton.hidden = !live();
  sendButton.hidden = live();
  input.enterKeyHint = live() ? 'enter' : 'send';
  reset(); // the field and the laptop start in step in either mode
  say('');
 }

 input.addEventListener('compositionstart', () => { composing = true; });
 input.addEventListener('compositionend', () => { composing = false; sync(); });
 input.addEventListener('input', e => {
  if ((composing || e.isComposing) && !LIVE_COMPOSITION.test(e.data ?? '')) return;
  sync();
 });

 // The field is a formless type=search: Chrome on Android reserves room above the keyboard for its
 // autofill bar on a plain text field, which is left blank in fullscreen. So Enter is handled here
 // instead of by submitting a form, even mid-composition (special() syncs first).
 input.addEventListener('keydown', e => {
  if (e.key === 'Enter') {
   e.preventDefault();
   if (live()) special('enter'); else sendDraft();
   return;
  }
  if (!live() || e.isComposing || e.keyCode === 229) return;
  const key = KEYS[e.key] ?? (e.key === 'Backspace' && !input.value ? 'backspace' : null);
  if (!key) return; // letters, space and in-field Backspace arrive through the input event
  e.preventDefault();
  special(key);
 });

 sendButton.addEventListener('click', sendDraft);

 // On-screen keys must not take focus, or the phone keyboard closes on every tap.
 let refocus = false;
 for (const control of form.querySelectorAll('button')) {
  control.addEventListener('pointerdown', () => { refocus = document.activeElement === input; });
  control.addEventListener('mousedown', e => e.preventDefault());
  control.addEventListener('click', () => { if (refocus) input.focus({preventScroll:true}); refocus = false; });
 }

 clearButton.addEventListener('click', () => {
  reset();
  say('');
 });

 for (const button of form.querySelectorAll('[data-key]')) {
  button.addEventListener('click', () => {
   const key = button.dataset.key;
   // In live mode Backspace and Space edit the field, so field and laptop stay in step.
   if (live() && key === 'backspace' && input.value) { input.value = Array.from(input.value).slice(0, -1).join(''); sync(); }
   else if (live() && key === 'space') { input.value += ' '; sync(); }
   else special(key);
  });
 }

 document.addEventListener('couchpad:settings', e => { if (e.detail.key === 'liveKeyboard') applyMode(); });
 applyMode();
}
