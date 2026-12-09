import {useEffect, useRef, useState} from 'react';
import {Back, Chevron, Couch, Forward, Minus, Moon, Mute, Next, Play, Plus, Prev, ZoomIn, ZoomOut} from './Icons.jsx';
import {buzz, reducedMotion} from '../hooks.js';

const MODES = ['Gamepad', 'Media', 'Touchpad'];
const clamp = (value, low, high) => Math.min(high, Math.max(low, value));

/** A key that inverts the instant it's pressed, like the app's: no transition, a buzz on Android. */
function Key({className = '', label, onPress, children, style}) {
  const [down, setDown] = useState(false);
  const press = () => { setDown(true); buzz(); onPress?.(); };
  const release = () => setDown(false);
  return (
    <button type="button" className={`dk ${className}${down ? ' down' : ''}`} aria-label={label} style={style}
            onPointerDown={event => { event.preventDefault(); press(); }}
            onPointerUp={release} onPointerLeave={release} onPointerCancel={release}
            onKeyDown={event => { if ((event.key === ' ' || event.key === 'Enter') && !down) press(); }}
            onKeyUp={release} onBlur={release}>
      {children}
    </button>
  );
}

/** A thumbstick: drag the knob, let go and it springs back to the centre. */
function Stick({side, label}) {
  const base = useRef(null);
  const [offset, setOffset] = useState([0, 0]);
  const [held, setHeld] = useState(false);
  const follow = event => {
    const box = base.current.getBoundingClientRect();
    const radius = box.width / 2;
    let x = (event.clientX - box.left - radius) / radius, y = (event.clientY - box.top - radius) / radius;
    const length = Math.hypot(x, y);
    if (length > 1) { x /= length; y /= length; }
    setOffset([x, y]);
  };
  const letGo = () => { setHeld(false); setOffset([0, 0]); };
  return (
    <div className={`stick ${side}`} ref={base} role="img" aria-label={`${label} thumbstick`}
         onPointerDown={event => { event.currentTarget.setPointerCapture(event.pointerId); setHeld(true); buzz(); follow(event); }}
         onPointerMove={event => held && follow(event)}
         onPointerUp={letGo} onPointerCancel={letGo}>
      <div className={`knob${held ? ' held' : ''}`} style={{translate: `${offset[0] * 50}% ${offset[1] * 50}%`}}>
        <b>{label}</b>
      </div>
    </div>
  );
}

/** An analog trigger: the further down you press, the harder it pulls (filled with amber). */
function Trigger({name, side}) {
  const [level, setLevel] = useState(0);
  const [held, setHeld] = useState(false);
  const follow = event => {
    const box = event.currentTarget.getBoundingClientRect();
    setLevel(clamp((event.clientY - box.top) / box.height, .3, 1));
  };
  const letGo = () => { setHeld(false); setLevel(0); };
  return (
    <div className={`trigger ${side}`} role="img" aria-label={`${name} trigger`}
         onPointerDown={event => { event.currentTarget.setPointerCapture(event.pointerId); setHeld(true); buzz(); follow(event); }}
         onPointerMove={event => held && follow(event)}
         onPointerUp={letGo} onPointerCancel={letGo}>
      <i style={{height: `${level * 100}%`}} />
      <span>{name}</span>
    </div>
  );
}

function Gamepad() {
  return (
    <div className="view gamepad">
      <Trigger name="LT" side="left" />
      <Key className="bumper left">LB</Key>
      <div className="center-keys">
        <Key className="pill">View</Key>
        <Key className="guide" label="Guide"><Couch className="mark" /></Key>
        <Key className="pill">Menu</Key>
      </div>
      <Key className="bumper right">RB</Key>
      <Trigger name="RT" side="right" />
      <Stick side="left" label="L" />
      <div className="dpad" role="group" aria-label="D-pad">
        <Key className="d-up" label="Up"><Chevron /></Key>
        <Key className="d-left" label="Left"><Chevron /></Key>
        <Key className="d-right" label="Right"><Chevron /></Key>
        <Key className="d-down" label="Down"><Chevron /></Key>
      </div>
      <Stick side="right" label="R" />
      <div className="face" role="group" aria-label="Face buttons">
        <Key className="y">Y</Key><Key className="x">X</Key><Key className="b">B</Key><Key className="a">A</Key>
      </div>
    </div>
  );
}

/** The media remote; the big pad names what a swipe or tap would do on the PC. */
function Media() {
  const [said, setSaid] = useState('');
  const timer = useRef(0);
  const start = useRef(null);
  const say = text => {
    setSaid(text);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setSaid(''), 1100);
  };
  useEffect(() => () => clearTimeout(timer.current), []);
  const finish = event => {
    if (!start.current) return;
    const dx = event.clientX - start.current[0], dy = event.clientY - start.current[1];
    start.current = null;
    buzz();
    if (Math.hypot(dx, dy) < 12) say('Play / pause');
    else if (Math.abs(dx) > Math.abs(dy)) say(dx > 0 ? 'Skip forward' : 'Skip back');
    else say(dy < 0 ? 'Volume up' : 'Volume down');
  };
  return (
    <div className="view media">
      <div className="remote">
        <Key className="primary play" label="Play or pause" onPress={() => say('Play / pause')}><Play /></Key>
        <div className="row">
          <Key label="Seek back" onPress={() => say('Skip back')}><Back /></Key>
          <Key label="Seek forward" onPress={() => say('Skip forward')}><Forward /></Key>
        </div>
        <div className="row joined">
          <Key label="Volume down" onPress={() => say('Volume down')}><Minus /></Key>
          <Key label="Mute" onPress={() => say('Mute')}><Mute /></Key>
          <Key label="Volume up" onPress={() => say('Volume up')}><Plus /></Key>
        </div>
        <div className="row">
          <Key label="Previous track" onPress={() => say('Previous track')}><Prev /></Key>
          <Key label="Next track" onPress={() => say('Next track')}><Next /></Key>
        </div>
      </div>
      <div className="well swipe" role="img" aria-label="Swipe pad: tap to play or pause, swipe sideways to skip, up or down for volume"
           onPointerDown={event => { event.currentTarget.setPointerCapture(event.pointerId); start.current = [event.clientX, event.clientY]; }}
           onPointerUp={finish} onPointerCancel={() => { start.current = null; }}>
        <span className="edge top"><Plus /></span><span className="edge bottom"><Minus /></span>
        <span className="edge left"><Chevron /></span><span className="edge right"><Chevron /></span>
        {said ? <strong className="said">{said}</strong> : <span className="hint"><Play /></span>}
      </div>
    </div>
  );
}

/** The touchpad: a dot follows the finger, as on the phone. */
function Touchpad() {
  const [dot, setDot] = useState(null);
  const place = event => {
    const box = event.currentTarget.getBoundingClientRect();
    setDot([event.clientX - box.left, event.clientY - box.top]);
  };
  return (
    <div className="view touchpad">
      <div className="well pad" role="img" aria-label="Touchpad"
           onPointerDown={event => { event.currentTarget.setPointerCapture(event.pointerId); buzz(); place(event); }}
           onPointerMove={event => dot && place(event)}
           onPointerUp={() => setDot(null)} onPointerCancel={() => setDot(null)}>
        <p className="pad-hint"><strong>Start here</strong><span>Your whole screen is the trackpad!</span></p>
        {dot && <i className="touch-dot" style={{left: dot[0], top: dot[1]}} />}
      </div>
      <div className="zoom">
        <Key label="Zoom out"><ZoomOut /></Key>
        <Key label="Zoom in"><ZoomIn /></Key>
      </div>
    </div>
  );
}

/** A landscape phone running CouchPad, tilting gently toward the pointer. */
export default function PhoneDemo() {
  const [mode, setMode] = useState('Gamepad');
  const [latency, setLatency] = useState(7);
  const phone = useRef(null);
  const tilt = useRef(false);

  useEffect(() => {
    tilt.current = matchMedia('(hover: hover) and (pointer: fine)').matches && !reducedMotion();
    // The readout drifts like the app's live latency (it pings every couple of seconds).
    const timer = setInterval(() => setLatency(5 + Math.floor(Math.random() * 5)), 2200);
    return () => clearInterval(timer);
  }, []);

  const lean = event => {
    if (!tilt.current || event.buttons) return; // hold still while a stick or trigger is in use
    const box = event.currentTarget.getBoundingClientRect();
    const x = (event.clientX - box.left) / box.width - .5, y = (event.clientY - box.top) / box.height - .5;
    phone.current.style.setProperty('--ry', `${(x * 10).toFixed(2)}deg`);
    phone.current.style.setProperty('--rx', `${(-y * 8).toFixed(2)}deg`);
  };
  const settle = () => {
    phone.current?.style.setProperty('--ry', '-7deg');
    phone.current?.style.setProperty('--rx', '3deg');
  };

  return (
    <div className="demo" onPointerMove={lean} onPointerLeave={settle}>
      <div className="phone" ref={phone}>
        <div className="screen">
          <header className="app-head">
            <Couch className="mark" />
            <span className="latency"><i />{latency} ms</span>
            <nav className="tabs" aria-label="Demo mode">
              {MODES.map(name => (
                <button key={name} type="button" className={name === mode ? 'selected' : ''}
                        aria-pressed={name === mode} onClick={() => { setMode(name); buzz(8); }}>{name}</button>
              ))}
            </nav>
            <span className="head-icon" aria-hidden="true"><Moon /></span>
          </header>
          <div className="band" aria-hidden="true"><i /><i /><i /><i /><i /></div>
          {mode === 'Gamepad' && <Gamepad />}
          {mode === 'Media' && <Media />}
          {mode === 'Touchpad' && <Touchpad />}
        </div>
      </div>
    </div>
  );
}
