import PhoneDemo from './components/PhoneDemo.jsx';
import {Arrow, Bolt, Check, Code, Couch, Cross, Download, GitHub, Hotspot, LinkedIn, Lock, Mail, Moon, Refresh, Sun, Vibrate} from './components/Icons.jsx';
import {useLatestRelease, useTheme} from './hooks.js';
import {CHECKSUM, DOWNLOAD, EMAIL, GITHUB_PROFILE, ISSUES, LATEST, LICENSE, LINKEDIN, RELEASES, REPO} from './links.js';

const TICKER = ['No app to install', 'No account', 'No internet needed', 'Under 10 ms', 'Haptic feedback',
                'Open source', 'Free forever'];

const SPECS = [
  {figure: '<10', unit: 'ms', title: 'Latency', text: "Average round trip in our tests over your PC's own hotspot. The live number sits on screen while you play."},
  {figure: '0', unit: 'apps', title: 'To install on the phone', text: 'It runs in the browser: Android, iPhone or tablet. No account, no sign-up.'},
  {figure: '$0', unit: '', title: 'Price', text: 'Free forever, MIT licensed. Every line is on GitHub.'},
  {figure: '3', unit: 'modes', title: 'In one phone', text: 'Gamepad, media remote, and touchpad with a keyboard.'},
];

const MODES = [
  {title: 'Gamepad', text: 'A virtual Xbox controller your games see as the real thing. Nothing to set up in the game.',
   points: ['Analog sticks and triggers', 'Multi-touch, slide between buttons', "Your game's rumble on your phone", 'Left-handed layout']},
  {title: 'Media remote', text: "Play, pause, skip and turn it up for whatever's playing, without leaving the couch.",
   points: ['Play, pause and seek', 'Volume, mute and tracks', 'A swipe pad for lazy nights', 'Hold to repeat']},
  {title: 'Touchpad & keyboard', text: 'Moves like a laptop touchpad. Type on your phone and it appears on your PC as you type.',
   points: ['Tap, drag, two-finger scroll', 'Three- and four-finger swipes', 'Zoom, Task View, desktops', 'Live typing with autocorrect']},
];

const REASONS = [
  {icon: <Bolt />, title: 'Under 10 ms', text: "Your phone talks straight to your PC over Windows' built-in Mobile hotspot. No internet round trip, no relay server, nothing in between."},
  {icon: <Vibrate />, title: 'Haptic feedback', text: 'A crisp tick on every press, and the rumble from your game, felt right in your hands.'},
  {icon: <Code />, title: 'Completely open source', text: 'MIT licensed and built in the open. Read it, fork it, or build it yourself.'},
  {icon: <Hotspot />, title: 'Works offline', text: "No internet needed. The only thing CouchPad ever asks the internet is whether there's an update."},
  {icon: <Lock />, title: 'Yours alone', text: 'A fresh pairing code every session, lock-out for wrong guesses, and one phone at a time.'},
  {icon: <Refresh />, title: 'Updates itself', text: "New versions download in the background and install when you're not playing."},
];

const STEPS = [
  {title: 'Install CouchPad on your PC', text: 'Run the setup. It brings the controller driver along and lets your phone through the firewall.'},
  {title: 'Join its hotspot from your phone', text: "CouchPad's window opens Mobile hotspot for you and shows the Wi-Fi name to join."},
  {title: 'Scan the QR code', text: 'Tap Start and play. Your phone remembers the code, so next time it is one tap.'},
];

const COMPARISON = [
  ['Price', 'Often paid or a subscription', 'Free and open source'],
  ['Phone app', 'Required', 'None, just the browser'],
  ['Connection', 'Internet or a relay server', "Direct, over your PC's own hotspot"],
  ['Works without internet', 'Usually not', 'Yes'],
  ['Latency', 'Depends on your internet', 'Under 10 ms average in our tests'],
];

const size = bytes => (bytes ? `${(bytes / 1048576).toFixed(0)} MB` : null);
const day = iso => (iso ? new Date(iso).toLocaleDateString(undefined, {day: 'numeric', month: 'short', year: 'numeric'}) : null);

function Label({index = 0, children}) {
  return <p className="label"><i className={`swatch s${index % 5}`} />{children}</p>;
}

function DownloadButton({release, big = false}) {
  return (
    <a className={`key primary${big ? ' big' : ''}`} href={DOWNLOAD}>
      <Download />
      <span>Download for Windows</span>
      {release?.version && <small>v{release.version}</small>}
    </a>
  );
}

export default function App() {
  const [theme, toggleTheme] = useTheme();
  const release = useLatestRelease();
  const facts = [release?.version && `v${release.version}`, '64-bit Windows 10 & 11', size(release?.size)].filter(Boolean);

  return (
    <>
      <a className="skip" href="#main">Skip to content</a>
      <header className="site-head">
        <div className="head-inner">
        <a className="brand" href="#top" aria-label="CouchPad, back to top"><Couch /><span>CouchPad</span></a>
        <nav className="site-nav" aria-label="Sections">
          <a href="#modes">Modes</a><a href="#why">Why</a><a href="#setup">Setup</a><a href={REPO}>GitHub</a>
        </nav>
        <div className="head-actions">
          <button type="button" className="key square" onClick={toggleTheme}
                  aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`} title="Theme">
            {theme === 'dark' ? <Sun /> : <Moon />}
          </button>
          <a className="key primary compact" href="#download"><Download /><span>Download</span></a>
        </div>
        </div>
        <div className="band" aria-hidden="true"><i /><i /><i /><i /><i /></div>
      </header>

      <main id="main">
        <section className="hero" id="top">
          <div className="hero-title">
            <Label index={0}>Free · Open source · For Windows PCs</Label>
            <h1>Your phone is <span className="striped">the controller.</span></h1>
          </div>
          <div className="hero-copy">
            <p className="lead">
              CouchPad turns any phone into a game controller, media remote and touchpad for your PC.
              No app, no account, no internet: just your PC&apos;s own hotspot and a browser.
            </p>
            <div className="actions">
              <DownloadButton release={release} />
              <a className="key" href={REPO}><GitHub /><span>View on GitHub</span></a>
            </div>
            <p className="facts">{facts.join('  ·  ')}</p>
          </div>
          <figure className="hero-demo">
            <PhoneDemo />
            <figcaption>
              <span className="tag">Live demo</span> Press the buttons, drag the sticks, switch modes.
              On Android it buzzes, like the real thing.
            </figcaption>
          </figure>
        </section>

        <div className="ticker" aria-label={TICKER.join(', ')}>
          <div className="ticker-track" aria-hidden="true">
            {[0, 1].map(copy => (
              <span key={copy}>
                {TICKER.map((item, i) => <span key={item}>{item}<i className={`swatch s${i % 5}`} /></span>)}
              </span>
            ))}
          </div>
        </div>

        <section className="section specs" aria-labelledby="specs-title">
          <Label index={1}>Spec sheet</Label>
          <h2 id="specs-title">Small numbers, big couch.</h2>
          <dl className="spec-grid">
            {SPECS.map(spec => (
              <div className="spec" key={spec.title}>
                <dt><span className="figure">{spec.figure}</span>{spec.unit && <span className="unit">{spec.unit}</span>}</dt>
                <dd><strong>{spec.title}</strong>{spec.text}</dd>
              </div>
            ))}
          </dl>
        </section>

        <section className="section" id="modes" aria-labelledby="modes-title">
          <Label index={2}>Three modes</Label>
          <h2 id="modes-title">One phone. Everything the couch needs.</h2>
          <div className="chapters">
            {MODES.map((mode, i) => (
              <article className="chapter" key={mode.title}>
                <span className={`number s${i}`}>{i + 1}</span>
                <h3>{mode.title}</h3>
                <p>{mode.text}</p>
                <ul>{mode.points.map(point => <li key={point}><Check />{point}</li>)}</ul>
              </article>
            ))}
          </div>
        </section>

        <section className="section" id="why" aria-labelledby="why-title">
          <Label index={3}>Why CouchPad</Label>
          <h2 id="why-title">Built for the couch, not the cloud.</h2>
          <div className="reasons">
            {REASONS.map(reason => (
              <article className="reason" key={reason.title}>
                <span className="reason-icon">{reason.icon}</span>
                <h3>{reason.title}</h3>
                <p>{reason.text}</p>
              </article>
            ))}
          </div>
          <table className="compare">
            <caption className="visually-hidden">CouchPad compared with typical PC remote apps</caption>
            <thead><tr><th scope="col" /><th scope="col">Typical remote apps</th><th scope="col"><Couch />CouchPad</th></tr></thead>
            <tbody>
              {COMPARISON.map(([row, others, ours]) => (
                <tr key={row}>
                  <th scope="row">{row}</th>
                  <td><Cross />{others}</td>
                  <td><Check />{ours}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>

        <section className="section" id="setup" aria-labelledby="setup-title">
          <Label index={4}>Setup</Label>
          <h2 id="setup-title">Three steps. About a minute.</h2>
          <ol className="steps">
            {STEPS.map((step, i) => (
              <li className="step" key={step.title}>
                <span className={`number s${i}`}>{i + 1}</span>
                <div><h3>{step.title}</h3><p>{step.text}</p></div>
              </li>
            ))}
          </ol>
          <p className="aside">
            No camera? Open <code>http://192.168.137.1:8765</code> on your phone and type the code shown on your PC.
          </p>
        </section>

        <section className="section download" id="download" aria-labelledby="download-title">
          <div className="download-card">
            <div>
              <Label index={0}>Download</Label>
              <h2 id="download-title">Get on the couch.</h2>
              <p className="lead">
                {release?.version ? <>CouchPad {release.version}, released {day(release.date)}.</> : 'The latest version of CouchPad.'}{' '}
                For 64-bit Windows 10 and 11, with a Wi-Fi adapter that can run Mobile hotspot.
              </p>
              <div className="actions">
                <DownloadButton release={release} big />
              </div>
              <p className="links">
                <a href={release?.notes ?? LATEST}>What&apos;s new<Arrow /></a>
                <a href={RELEASES}>All releases<Arrow /></a>
                <a href={CHECKSUM}>SHA-256 checksum<Arrow /></a>
              </p>
            </div>
            <div className="note">
              <h3>&ldquo;Windows protected your PC&rdquo;?</h3>
              <p>
                CouchPad is a free project without a paid code-signing certificate, so Windows may warn you the
                first time. Click <strong>More info</strong>, then <strong>Run anyway</strong>. The source and
                the build are public, so you can check exactly what you&apos;re running.
              </p>
            </div>
          </div>
        </section>
      </main>

      <footer className="site-foot">
        <div className="foot-inner">
          <div className="foot-brand">
            <a className="brand" href="#top"><Couch /><span>CouchPad</span></a>
            <p>Made by <strong>Om Utkarsh</strong>, for everyone on the couch.</p>
            <p className="contact"><a href={`mailto:${EMAIL}`}>{EMAIL}</a></p>
            <p className="social">
              <a className="key square" href={LINKEDIN} aria-label="Om Utkarsh on LinkedIn" title="LinkedIn"><LinkedIn /></a>
              <a className="key square" href={GITHUB_PROFILE} aria-label="Om Utkarsh on GitHub" title="GitHub"><GitHub /></a>
              <a className="key square" href={`mailto:${EMAIL}`} aria-label={`Email Om Utkarsh at ${EMAIL}`} title="Email"><Mail /></a>
            </p>
          </div>
          <nav className="foot-links" aria-label="Project">
            <a href={REPO}>Source code</a>
            <a href={RELEASES}>Releases</a>
            <a href={ISSUES}>Report an issue</a>
            <a href={LICENSE}>MIT license</a>
          </nav>
        </div>
        <div className="band" aria-hidden="true"><i /><i /><i /><i /><i /></div>
      </footer>
    </>
  );
}
