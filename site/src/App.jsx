import PhoneDemo from './components/PhoneDemo.jsx';
import {Arrow, Bolt, Code, Couch, Download, GitHub, LinkedIn, Lock, Mail, Moon, Sun, Vibrate} from './components/Icons.jsx';
import {useLatestRelease, useTheme} from './hooks.js';
import {CHECKSUM, DOWNLOAD, EMAIL, GITHUB_PROFILE, ISSUES, LATEST, LICENSE, LINKEDIN, RELEASES, REPO} from './links.js';

// Each fact appears once: the hero says what it is, the sections below say what's different.
const MODES = [
  {title: 'Gamepad', text: 'A virtual Xbox controller your games see as the real thing, with analog sticks and triggers.'},
  {title: 'Media remote', text: "Play, pause, skip and volume for whatever's playing, plus a swipe pad for lazy nights."},
  {title: 'Touchpad & keyboard', text: 'Gestures like a laptop touchpad, and typing that appears on your PC as you type.'},
];

const REASONS = [
  {icon: <Bolt />, title: 'Under 10 ms', note: true, text: "Your phone talks straight to your PC over Windows' own Mobile hotspot, with no server in between."},
  {icon: <Vibrate />, title: 'Haptic feedback', text: "A tick on every press, and your game's rumble in your hands."},
  {icon: <Code />, title: 'Open source', text: 'Free and MIT licensed. Read it, fork it, build it yourself.'},
  {icon: <Lock />, title: 'Private', text: 'Nothing leaves the room. A fresh pairing code each session, one phone at a time.'},
];

const STEPS = [
  {title: 'Install CouchPad', text: 'It sets up the controller driver for you.'},
  {title: 'Join its hotspot', text: 'The window opens Mobile hotspot and shows the Wi-Fi name.'},
  {title: 'Scan the QR code', text: 'Tap Start. Next time it remembers you.'},
];

const size = bytes => (bytes ? `${(bytes / 1048576).toFixed(0)} MB` : null);
const day = iso => (iso ? new Date(iso).toLocaleDateString(undefined, {day: 'numeric', month: 'short', year: 'numeric'}) : null);

function DownloadButton({big = false}) {
  return (
    <a className={`key primary${big ? ' big' : ''}`} href={DOWNLOAD}>
      <Download /><span>Download for Windows</span>
    </a>
  );
}

export default function App() {
  const [theme, toggleTheme] = useTheme();
  const release = useLatestRelease();
  const facts = [release?.version && `v${release.version}`, size(release?.size), day(release?.date)].filter(Boolean);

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
          <h1 className="hero-title">Your phone is <span className="striped">the controller.</span></h1>
          <div className="hero-copy">
            <p className="lead">
              CouchPad turns any phone into a game controller, media remote and touchpad for your Windows PC.
              Nothing to install on the phone, just a browser.
            </p>
            <div className="actions">
              <DownloadButton />
              <a className="key" href={REPO}><GitHub /><span>View on GitHub</span></a>
            </div>
            {facts.length > 0 && <p className="facts">{facts.join('  ·  ')}</p>}
          </div>
          <figure className="hero-demo">
            <PhoneDemo />
            <figcaption><span className="tag">Try it</span> Press the buttons, drag the sticks, switch modes.</figcaption>
          </figure>
        </section>

        <section className="section" id="modes" aria-labelledby="modes-title">
          <h2 id="modes-title">One phone, three modes.</h2>
          <div className="modes">
            {MODES.map((mode, i) => (
              <article className="mode-card" key={mode.title}>
                <i className={`swatch s${i}`} />
                <h3>{mode.title}</h3>
                <p>{mode.text}</p>
              </article>
            ))}
          </div>
        </section>

        <section className="section" id="why" aria-labelledby="why-title">
          <h2 id="why-title">Built for the couch.</h2>
          <div className="reasons">
            {REASONS.map(reason => (
              <article className="reason" key={reason.title}>
                <span className="reason-icon">{reason.icon}</span>
                <h3>{reason.title}{reason.note && <sup aria-label="see note">*</sup>}</h3>
                <p>{reason.text}</p>
              </article>
            ))}
          </div>
          <p className="footnote">* Latency may vary slightly depending on system resources and network hardware.</p>
        </section>

        <section className="section" id="setup" aria-labelledby="setup-title">
          <h2 id="setup-title">Set up in a minute.</h2>
          <ol className="steps">
            {STEPS.map((step, i) => (
              <li className="step" key={step.title}>
                <span className={`number s${i}`}>{i + 1}</span>
                <div><h3>{step.title}</h3><p>{step.text}</p></div>
              </li>
            ))}
          </ol>
        </section>

        <section className="section" id="download" aria-labelledby="download-title">
          <div className="download-card">
            <div>
              <h2 id="download-title">Get on the couch.</h2>
              <p className="requires">For 64-bit Windows 10 and 11 with Wi-Fi that can run Mobile hotspot.</p>
              <div className="actions"><DownloadButton big /></div>
              <p className="links">
                <a href={release?.notes ?? LATEST}>What&apos;s new<Arrow /></a>
                <a href={RELEASES}>All releases<Arrow /></a>
                <a href={CHECKSUM}>SHA-256<Arrow /></a>
              </p>
            </div>
            <div className="note">
              <h3>&ldquo;Windows protected your PC&rdquo;?</h3>
              <p>
                CouchPad isn&apos;t code-signed (that costs money), so Windows may warn you once.
                Click <strong>More info</strong>, then <strong>Run anyway</strong>.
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
