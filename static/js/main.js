import {Connection} from './connection.js';
import {settings,initSettings} from './settings.js';
import {buttons} from './input/button.js';
import {joystick} from './input/joystick.js';
import {trigger} from './input/trigger.js';
import {dpad} from './input/dpad.js';
import {touchpad} from './input/touchpad.js';
import {press,pattern,rumble} from './feedback/haptics.js';
import {unlockAudio,tick} from './feedback/audio.js';
import {initLayout} from './layout.js';
const query=new URLSearchParams(location.search),debug=query.get('debug')==='1';
let token=query.get('t');try{token ||= sessionStorage.getItem('couchpad-token');if(token)sessionStorage.setItem('couchpad-token',token)}catch{}
if(query.has('t')){query.delete('t');history.replaceState(null,'',location.pathname+(query.size?'?'+query:''))}
document.querySelector('#debug-link').href='/debug'+(token?'?t='+encodeURIComponent(token):'');
let state={buttons:new Set(),L:[0,0],R:[0,0],LT:0,RT:0},started=false,connected=false,wake=null;
const resets=[],repeats=new Set();
function snapshot(){return{t:'state',...state,buttons:[...state.buttons]}}
const status=document.querySelector('#status'),overlay=document.querySelector('#reconnecting');
const connection=new Connection({token,snapshot,onStatus(ok,detail){connected=ok;status.textContent=ok?`● ${detail==='mock'?'Mock / preview':'Connected'}`:'● Offline';status.classList.toggle('online',ok);overlay.hidden=ok||!started;document.querySelector('#reconnect-message').textContent=detail;if(ok)pattern([30,50,30]);else if(started)pattern([80])},onMessage(m){if(m.t==='pong')document.querySelector('#latency').textContent=Math.round(performance.now()-m.ts)+' ms';if(m.t==='rumble')rumble(m.l,m.s);if(m.t==='error'){document.querySelector('#reconnect-message').textContent=m.msg;if(debug)console.debug(m.msg)}},onDisconnect(){release(false);rumble()}});
function send(m){if(started&&!document.hidden)connection.send(m)}
function button(id,d){if(d)state.buttons.add(id);else state.buttons.delete(id);send({t:'btn',id,d})}
function feedback(id){press();tick(['LB','RB'].includes(id)?'bumper':'face')}
function analog(id,...values){if(id.length===1){state[id]=values;connection.analog({t:'stick',id,x:values[0],y:values[1]})}else{state[id]=values[0];connection.analog({t:'trig',id,v:values[0]})}}
function release(notify=true){if(notify)connection.send({t:'blur'});for(const reset of resets)reset();for(const timer of repeats)clearInterval(timer);repeats.clear();connection.clear();state={buttons:new Set(),L:[0,0],R:[0,0],LT:0,RT:0};rumble();document.querySelectorAll('.touch-dot').forEach(e=>e.remove())}
resets.push(buttons(document.querySelector('#gamepad'),button,feedback));
for(const zone of document.querySelectorAll('[data-stick]'))resets.push(joystick(zone,analog,id=>{button(id,1);setTimeout(()=>button(id,0),60)},press));
for(const zone of document.querySelectorAll('[data-trigger]'))resets.push(trigger(zone,analog,press));
resets.push(dpad(document.querySelector('#dpad'),button,()=>{press();tick('dpad')}));
resets.push(touchpad(document.querySelector('#trackpad'),send));
for(const control of document.querySelectorAll('[data-media]')){let timer;control.addEventListener('pointerdown',e=>{control.setPointerCapture(e.pointerId);const a=control.dataset.media;send({t:'media',a});feedback(a);if(a.startsWith('vol_')){timer=setInterval(()=>send({t:'media',a}),120);repeats.add(timer)}});for(const type of ['pointerup','pointercancel','lostpointercapture'])control.addEventListener(type,()=>{clearInterval(timer);repeats.delete(timer)})}
for(const control of document.querySelectorAll('[data-mode]'))control.onclick=()=>{release();document.querySelectorAll('.mode').forEach(el=>el.hidden=el.id!==control.dataset.mode);document.querySelectorAll('[data-mode]').forEach(el=>el.classList.toggle('selected',el===control))};
async function keepAwake(){if(navigator.wakeLock&&!document.hidden){try{wake=await navigator.wakeLock.request('screen')}catch{}}}
document.querySelector('#start').onclick=async()=>{if(!token){document.querySelector('#pair-warning').textContent='Scan the QR code shown on your laptop first.';return}unlockAudio();started=true;document.querySelector('#splash').hidden=true;try{await document.documentElement.requestFullscreen?.();await screen.orientation.lock?.('landscape')}catch{}keepAwake();connection.connect()};
document.querySelector('#retry').onclick=()=>{if(connection.ws?.readyState===1)return;connection.connect()};
document.addEventListener('visibilitychange',()=>{if(document.hidden){release();wake?.release().catch(()=>{})}else if(started){release();keepAwake();if(connected)connection.send(snapshot())}});
window.addEventListener('pagehide',()=>release());window.addEventListener('blur',()=>release());
initSettings(()=>release());initLayout(()=>release());
document.addEventListener('pointerdown',e=>{if(!settings.debug)return;const dot=document.createElement('i');dot.className='touch-dot';dot.id='touch-'+e.pointerId;document.body.append(dot);dot.style.left=e.clientX-11+'px';dot.style.top=e.clientY-11+'px'});
document.addEventListener('pointermove',e=>{const dot=document.getElementById('touch-'+e.pointerId);if(dot){dot.style.left=e.clientX-11+'px';dot.style.top=e.clientY-11+'px'}});
for(const type of ['pointerup','pointercancel'])document.addEventListener(type,e=>document.getElementById('touch-'+e.pointerId)?.remove());
