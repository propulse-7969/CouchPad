import {Connection} from './connection.js';
import {settings,initSettings,isDark,setTheme} from './settings.js';
import {buttons} from './input/button.js';
import {joystick} from './input/joystick.js';
import {trigger} from './input/trigger.js';
import {dpad} from './input/dpad.js';
import {touchpad} from './input/touchpad.js';
import {press,pattern,rumble} from './feedback/haptics.js';
import {unlockAudio,tick} from './feedback/audio.js';
import {initMedia} from './media.js';
import {initKeyboard} from './input/keyboard.js';
import {updateOrientation} from './orientation.js';
import {initLayout} from './layout.js';
const query=new URLSearchParams(location.search),debug=query.get('debug')==='1';
// The pairing code arrives in the QR link (?t=), typed into the address (/ABC234), or from an earlier visit.
const normalizeCode=value=>value.replace(/[\s-]/g,'').toUpperCase();
const codeInPath=location.pathname.match(/^\/([A-Za-z0-9]{6})$/)?.[1];
let token=normalizeCode(query.get('t')||codeInPath||'');try{token||=localStorage.getItem('couchpad-code')||''}catch{}
if(query.has('t')||codeInPath){query.delete('t');history.replaceState(null,'','/'+(query.size?'?'+query:''))}
const codeInput=document.querySelector('#pair-code'),pairWarning=document.querySelector('#pair-warning'),debugLink=document.querySelector('#debug-link');
codeInput.value=token.slice(0,6);
function setToken(code){token=code;connection.token=code;try{if(code)localStorage.setItem('couchpad-code',code);else localStorage.removeItem('couchpad-code')}catch{}debugLink.href='/debug'+(code?'?t='+encodeURIComponent(code):'')}
debugLink.href='/debug'+(token?'?t='+encodeURIComponent(token):'');
let state={buttons:new Set(),L:[0,0],R:[0,0],LT:0,RT:0},started=false,connected=false,wake=null;
const resets=[],repeats=new Set();
function snapshot(){return{t:'state',...state,buttons:[...state.buttons]}}
const status=document.querySelector('#status'),overlay=document.querySelector('#reconnecting');
const latency=document.querySelector('#latency'),mediaError=document.querySelector('#media-feedback');let errorTimer;
const connection=new Connection({token,snapshot,onStatus(ok,detail){connected=ok;status.textContent=status.title=ok?(detail==='mock'?'Preview mode':'Connected'):'Offline';status.classList.toggle('online',ok);document.body.classList.toggle('online',ok);if(!ok)latency.textContent='';overlay.hidden=ok||!started;document.querySelector('#reconnect-message').textContent=detail;if(ok)pattern([30,50,30]);else if(started)pattern([80])},onMessage(m){if(m.t==='pong')latency.textContent=Math.round(performance.now()-m.ts)+' ms';if(m.t==='rumble')rumble(m.l,m.s);if(m.t==='error'){if(!document.querySelector('#media').hidden){mediaError.textContent=m.msg;clearTimeout(errorTimer);errorTimer=setTimeout(()=>mediaError.textContent='',4000)}document.querySelector('#reconnect-message').textContent=m.msg;if(debug)console.debug(m.msg)}},onDisconnect(){release(false);rumble()},
 // Wrong or changed code (the laptop app restarted), or locked out: back to the code screen.
 onUnauthorized(code){release(false);started=false;document.body.dataset.started='false';overlay.hidden=true;if(code===4401){setToken('');codeInput.value=''}pairWarning.textContent=code===4401?'Code changed. Enter the new one.':'Too many wrong codes. Wait a minute.';document.querySelector('#splash').hidden=false}});
function send(m){if(started&&!document.hidden)connection.send(m)}
function button(id,d){if(d)state.buttons.add(id);else state.buttons.delete(id);send({t:'btn',id,d})}
function feedback(id){press();tick(['LB','RB'].includes(id)?'bumper':'face')}
function analog(id,...values){if(id.length===1){state[id]=values;connection.analog({t:'stick',id,x:values[0],y:values[1]})}else{state[id]=values[0];connection.analog({t:'trig',id,v:values[0]})}}
function release(notify=true){if(notify)connection.send({t:'blur'});for(const reset of resets)reset();for(const timer of repeats)clearInterval(timer);repeats.clear();connection.clear();state={buttons:new Set(),L:[0,0],R:[0,0],LT:0,RT:0};rumble();document.querySelectorAll('.touch-dot').forEach(e=>e.remove())}
resets.push(buttons(document.querySelector('#gamepad'),button,feedback));
for(const zone of document.querySelectorAll('[data-stick]'))resets.push(joystick(zone,analog,id=>{button(id,1);setTimeout(()=>button(id,0),60)},press));
for(const zone of document.querySelectorAll('[data-trigger]'))resets.push(trigger(zone,analog,press));
resets.push(dpad(document.querySelector('#dpad'),button,()=>{press();tick('dpad')}));
resets.push(initMedia(send,feedback,()=>connected&&started));
resets.push(touchpad(document.querySelector('#trackpad'),send,press));
initKeyboard(send,()=>connected&&started);
for(const control of document.querySelectorAll('[data-media]')){let timer;control.addEventListener('pointerdown',e=>{control.setPointerCapture(e.pointerId);const a=control.dataset.media;send({t:'media',a});feedback(a);if(a.startsWith('vol_')){timer=setInterval(()=>send({t:'media',a}),120);repeats.add(timer)}});for(const type of ['pointerup','pointercancel','lostpointercapture'])control.addEventListener(type,()=>{clearInterval(timer);repeats.delete(timer)})}
// Zoom buttons: Ctrl + wheel on the laptop; hold to keep zooming.
for(const control of document.querySelectorAll('[data-zoom]')){let timer;const zoom=()=>send({t:'zoom',steps:Number(control.dataset.zoom)});control.addEventListener('pointerdown',e=>{control.setPointerCapture(e.pointerId);zoom();press();clearInterval(timer);timer=setInterval(zoom,180);repeats.add(timer)});for(const type of ['pointerup','pointercancel','lostpointercapture'])control.addEventListener(type,()=>{clearInterval(timer);repeats.delete(timer)});control.addEventListener('click',e=>{if(e.detail===0)zoom()})}
for(const control of document.querySelectorAll('nav [data-mode]'))control.onclick=()=>{release();document.querySelector('#keyboard-text').blur();document.body.dataset.mode=control.dataset.mode;updateOrientation(control.dataset.mode,started);document.querySelectorAll('.mode').forEach(el=>el.hidden=el.id!==control.dataset.mode);document.querySelectorAll('nav [data-mode]').forEach(el=>el.classList.toggle('selected',el===control))};
async function keepAwake(){if(navigator.wakeLock&&!document.hidden){try{wake=await navigator.wakeLock.request('screen')}catch{}}}
codeInput.addEventListener('input',()=>{codeInput.value=normalizeCode(codeInput.value).slice(0,6);pairWarning.textContent=''});
document.querySelector('#pair-form').onsubmit=async e=>{
 e.preventDefault();
 const code=normalizeCode(codeInput.value);
 if(code.length!==6){pairWarning.textContent='Enter the 6-character code from your laptop.';codeInput.focus();return}
 unlockAudio();
 const fullscreen=enterFullscreen(); // request while the tap still counts as a user gesture
 let reply;
 try{reply=await fetch('/api/pair',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({code})})}
 catch{pairWarning.textContent="Can't reach your laptop. Check the Wi-Fi.";return}
 if(!reply.ok){const body=await reply.json().catch(()=>({}));pairWarning.textContent=body.error||"That code doesn't match.";codeInput.select();return}
 setToken(code);codeInput.blur();
 started=true;document.body.dataset.started='true';document.querySelector('#splash').hidden=true;pairWarning.textContent='';
 connection.connect();keepAwake();
 await fullscreen;updateOrientation(document.body.dataset.mode,started)};
document.querySelector('#retry').onclick=()=>{if(connection.ws?.readyState===1)return;connection.connect()};
document.addEventListener('visibilitychange',()=>{if(document.hidden){release();wake?.release().catch(()=>{})}else if(started){release();keepAwake();if(connected)connection.send(snapshot())}});
window.matchMedia('(orientation: portrait)').addEventListener('change',()=>{if(started&&document.body.dataset.mode==='gamepad')release()});
window.addEventListener('pagehide',()=>release());window.addEventListener('blur',()=>release());
initSettings(()=>release());
document.querySelector('#theme-toggle').onclick=()=>setTheme(isDark()?'light':'dark');initLayout(()=>release());

// Fullscreen toggle. iPhone Safari has no Fullscreen API (Add to Home Screen instead), so the button hides there.
const fsButton=document.querySelector('#fullscreen-toggle'),fsIcon=fsButton.querySelector('use'),root=document.documentElement;
const fsElement=()=>document.fullscreenElement??document.webkitFullscreenElement;
fsButton.hidden=!(document.fullscreenEnabled??document.webkitFullscreenEnabled)||!(root.requestFullscreen??root.webkitRequestFullscreen);
async function enterFullscreen(){try{await (root.requestFullscreen??root.webkitRequestFullscreen)?.call(root)}catch{}}
fsButton.onclick=async()=>{if(!fsElement())return enterFullscreen();try{await (document.exitFullscreen??document.webkitExitFullscreen)?.call(document)}catch{}};
function syncFullscreen(){
 const on=!!fsElement();
 fsButton.classList.toggle('fullscreen-on',on);
 fsButton.setAttribute('aria-label',on?'Exit fullscreen':'Enter fullscreen');fsButton.title=on?'Exit fullscreen':'Fullscreen';
 fsIcon.setAttribute('href',on?'#i-fullscreen-exit':'#i-fullscreen');
 scrollTo(0,0);release(); // drop any scroll offset and touches that straddled the resize
 if(on)updateOrientation(document.body.dataset.mode,started); // Android only honours the landscape lock while fullscreen
}
for(const type of ['fullscreenchange','webkitfullscreenchange'])document.addEventListener(type,syncFullscreen);

document.addEventListener('pointerdown',e=>{if(!settings.debug)return;const dot=document.createElement('i');dot.className='touch-dot';dot.id='touch-'+e.pointerId;document.body.append(dot);dot.style.left=e.clientX-11+'px';dot.style.top=e.clientY-11+'px'});
document.addEventListener('pointermove',e=>{const dot=document.getElementById('touch-'+e.pointerId);if(dot){dot.style.left=e.clientX-11+'px';dot.style.top=e.clientY-11+'px'}});
for(const type of ['pointerup','pointercancel'])document.addEventListener(type,e=>document.getElementById('touch-'+e.pointerId)?.remove());