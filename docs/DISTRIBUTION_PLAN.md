# CouchPad — Distribution Plan (v2: open source, zero cost)

**Status:** Draft for review · **Current version:** 1.0.0 · **Revised:** 2026-12-05

**Ground rules:** MIT-licensed and fully public · **$0** to run, forever · no code signing,
no domain, no paid hosting · as few moving parts as possible.

---

## What changed from v1

| v1 | v2 | Why |
|---|---|---|
| S3 + CloudFront for release files | **GitHub Releases** | Free, unlimited for public repos, permanent download links |
| Custom domain | **GitHub Pages** (`propulse-7969.github.io/CouchPad`) | Free HTTPS, deploys from the repo |
| Code signing (paid or SignPath) | **None** | Pet project; documented "Run anyway" step instead |
| Ed25519-signed update manifest | **SHA-256 over HTTPS from GitHub** | Simpler; GitHub already serves it securely |
| `CHANGELOG.md` maintained by hand | **GitHub's auto-generated release notes** | Zero effort |
| Optional paid analytics | **GitHub's per-file download counts** | Built in |

---

## Architecture

```
 Developer ── git tag v1.3.0 ──► GitHub repo (public, MIT)
                                   │
                                   ▼
                          GitHub Actions (free for public repos)
                          test → build exe → build setup → SHA-256 → latest.json
                                   │
               ┌───────────────────┴────────────────────┐
               ▼                                        ▼
       GitHub Release v1.3.0                    GitHub Pages site
       ├─ CouchPadSetup.exe               propulse-7969.github.io/CouchPad
       ├─ CouchPadSetup.exe.sha256          "Download" → latest release
       └─ latest.json                                  │
               ▲                                        │ people download
               │ update check every 6 h                 ▼
       CouchPad on users' PCs  ◄──────────────── CouchPadSetup.exe
         (also serves the phone UI)
```

No servers, no databases, no accounts beyond your GitHub account.

---

## 1. Licensing (MIT)

- **`LICENSE`** — standard MIT text with a copyright line (name to confirm, see Open questions).
- **`THIRD_PARTY_NOTICES.md`** — the licenses of what the exe bundles. MIT still requires
  keeping other projects' notices, and it's a short, one-time file:

  | Component | License | Note |
  |---|---|---|
  | ViGEmBus driver (Nefarius) | BSD-3-Clause | Redistribution allowed with notice |
  | vgamepad | MIT | |
  | pynput | **LGPL-3.0** | Satisfied: CouchPad's full source is public, so anyone can rebuild with a modified pynput |
  | FastAPI, Pydantic | MIT | |
  | Uvicorn, Starlette, websockets, qrcode | BSD | |
  | cryptography | Apache-2.0 / BSD | |
  | Python | PSF License | |

- The installer shows `LICENSE` on a wizard page; notices ship next to the exe.

---

## 2. Versioning

> **Status (2026-12-06): done.** `server/version.py`, `tools/bump.py`, and the version is
> embedded in `CouchPad.exe` (Properties → Details) by `tools/version_info.py`.
> Every release uses the same asset name, `CouchPadSetup.exe`, so the permanent link
> `releases/latest/download/CouchPadSetup.exe` always points at the newest version.

- **Single source of truth:** `server/__init__.py` → `__version__` (major.minor.patch).
- **Release flow:** `python tools/bump.py patch|minor|major` → commit → `git tag v1.3.0` → `git push --tags`.
- **CI guard:** the release fails if the tag doesn't match `__version__`.
- **Release notes:** GitHub generates them from merged PRs / commits; edit on the release page if needed.
- **Pre-releases:** tag `v1.3.0-beta.1` → marked "pre-release" on GitHub, ignored by normal update checks.

---

## 3. Installer

**Done today:** `installer/CouchPad.iss` + `build_setup.ps1` → `dist/CouchPadSetup.exe`, with
ViGEmBus 1.22.0 (installed only if missing), firewall rule, uninstaller, restart prompt and a
themed dark wizard. Inno Setup is free.

> **Status (2026-12-06): done.** Per-user install with a single elevated step (old all-users
> install removal, driver, firewall) that runs only when needed. Tested: fresh install (one
> prompt), silent update with app closed (no prompt, ~2 s, relaunch with `--updated`), silent
> update with app running (waits 30 s, aborts untouched).

**Decided: per-user install** to `%LOCALAPPDATA%\Programs\CouchPad`, so updates never need
admin rights and can be silent. To change in Phase 1:

- `PrivilegesRequired=lowest` and `DefaultDirName={localappdata}\Programs\CouchPad`.
- The driver and firewall step becomes a **separate elevated helper** (one UAC prompt),
  run only when the driver is missing or the firewall rule doesn't exist yet — so the first
  install shows one prompt, and updates show none.
- Shortcuts move to the per-user Start menu; uninstall stays in Apps & features.

---

## 4. Auto-update ("the exe replaces itself")

> **Status (2026-12-06): built.** `server/updater.py` (check, download + verify, idle timer,
> silent install), tray notifications, window banner, tray **Check for updates**, `auto_update`
> setting. Downloads are only trusted from this repo's releases.

**Where the client looks** — a permanent GitHub link that always points at the newest release:

```
https://github.com/propulse-7969/CouchPad/releases/latest/download/latest.json
```

(Normal file download, not the GitHub API, so there are no rate limits to worry about.)

```json
{
  "version": "1.3.0",
  "released": "2026-12-20",
  "notes": "https://github.com/propulse-7969/CouchPad/releases/tag/v1.3.0",
  "installer": {
    "url": "https://github.com/propulse-7969/CouchPad/releases/download/v1.3.0/CouchPadSetup.exe",
    "sha256": "…",
    "size": 31457280
  },
  "min_supported": "1.0.0"
}
```

**Flow**

1. **Check** at launch and every 6 hours (setting: on by default; tray item **Check for updates**).
2. **Notify:** tray notification + banner in the CouchPad window — **Update now · What's new**.
   **Decided:** it then installs by itself the next time no phone is connected (setting
   "Install updates automatically" — on by default; off means it waits for **Update now**).
3. **Download** to `%LOCALAPPDATA%\CouchPad\updates\` and **verify the SHA-256**. Anything that
   doesn't match is deleted, never run.
4. **Apply** — never while a phone is connected. Release the controller, run the new setup with
   `/VERYSILENT /SUPPRESSMSGBOXES /CLOSEAPPLICATIONS`, exit. Setup swaps the files and starts the
   new version, which shows "Updated to 1.3.0". (Windows won't let a running exe overwrite
   itself; handing off to the installer is the standard way around that.)
5. **Forced updates:** below `min_supported`, "Later" is hidden.
6. **Rollback:** clients never downgrade; to undo a bad release, publish the old code as a new
   patch version. All old releases stay on GitHub.

**Bonus of an unsigned project:** Windows' SmartScreen warning only appears for files downloaded
by a *browser* (they carry a "from the internet" mark). Updates downloaded by CouchPad itself
don't, so **only the first install** shows the warning.

---

## 5. CI/CD (GitHub Actions — free for public repos, including Windows runners)

> **Status (2026-12-06): built.** `.github/workflows/ci.yml` and `release.yml`, plus
> `tools/release_manifest.py` (writes `latest.json` + `.sha256`). Third-party downloads are pinned
> by SHA-256; `workflow_dispatch` gives a no-publish dry run.

| Workflow | Trigger | Steps |
|---|---|---|
| `ci.yml` | Every push / pull request | Windows runner → `pytest` → smoke test → build exe → `--self-test` |
| `release.yml` | Tag `v*` | Check tag = `__version__` → build exe → self-test → download ViGEmBus 1.22.0 from its GitHub release and verify its SHA-256 (`89220A78…4C6A`) → install Inno Setup → build setup → SHA-256 → write `latest.json` → create GitHub Release with setup, `.sha256`, `latest.json` and auto-generated notes → redeploy the website |

No secrets needed: the built-in `GITHUB_TOKEN` can create releases and deploy Pages.

---

## 6. Website (GitHub Pages)

- **Address:** `https://propulse-7969.github.io/CouchPad/` — free, HTTPS, deployed by Actions.
- **Free alternatives for a nicer address** (all $0):
  - `couchpad.is-a.dev` — free developer subdomains, requested by pull request ([is-a.dev](https://is-a.dev)).
  - `couchpad.pages.dev` — Cloudflare Pages (free tier).
  - `couchpad.netlify.app` / `couchpad.vercel.app` — free tiers.
- **Build:** plain HTML + CSS in `site/`, styled like the app (no framework, no build step).
- **Pages (one page is enough to start):**
  - Hero: what it does + phone/laptop screenshots.
  - **Download for Windows** button → `…/releases/latest/download/CouchPadSetup.exe`, with the
    version read from GitHub's public API (falls back to "latest" if unavailable).
  - Setup in 3 steps (hotspot → join → scan), and the **"Windows protected your PC → More info →
    Run anyway"** explanation with a screenshot.
  - FAQ / troubleshooting, links to the source, `LICENSE` and notices.
- **Stats:** download counts per release from GitHub (no tracking on the site).

---

## 7. Running without code signing

What users see on first install: **"Windows protected your PC"** → *More info* → *Run anyway*.
Some antivirus tools may flag unsigned PyInstaller apps.

Free mitigations:

- Explain it on the site and in the release notes, with the SHA-256 to compare.
- Link each release to its **VirusTotal** scan.
- Builds come only from public GitHub Actions logs, so anyone can see exactly how the exe was made.
- If it ever matters: **SignPath Foundation** signs open-source projects for free (application required).

---

## 8. Costs

| Item | Service | Cost |
|---|---|---|
| Source code, issues | GitHub (public repo) | $0 |
| Builds and releases | GitHub Actions + Releases | $0 |
| Download hosting | GitHub Releases | $0 |
| Website | GitHub Pages | $0 |
| Installer tool | Inno Setup | $0 |
| Driver | ViGEmBus (BSD-3) | $0 |
| **Total** | | **$0** |

---

## 9. Order of work

| Phase | Work | Outcome |
|---|---|---|
| 0 | Fix git folder ownership; ~~add `LICENSE`~~ (done) + `THIRD_PARTY_NOTICES.md`; commit everything; create the public GitHub repo and push | Open-source repo online |
| 1 | `tools/bump.py`; version info in the exe; per-user installer with the elevated driver/firewall helper; license page in the installer | Release-ready installer |
| 2 | `ci.yml` + `release.yml` | Push a tag → GitHub Release with setup + `latest.json` |
| 3 | Updater in the app (check, notify, download, verify, silent install, relaunch) | Users get updates automatically |
| 4 | `site/` + Pages deployment | Public download page |
| 5 | Test on a fresh Windows VM (free Microsoft dev VM images), then publish 1.0.0 | First public release |

---

## 10. Decisions

| Question | Decision |
|---|---|
| License | **MIT**, `Copyright (c) 2026 Om Utkarsh` — `LICENSE` added |
| Install scope | **Per-user** (`%LOCALAPPDATA%\Programs\CouchPad`): admin prompt only once, for the driver; updates are silent |
| Update behaviour | **Install automatically when idle** (no phone connected); **Update now** available anytime |
| Website | **GitHub Pages**: `https://propulse-7969.github.io/CouchPad/` |
| Signing / domain / paid hosting | **None** — $0 total |

### Still open

- **GitHub username and repo name** — needed for every `propulse-7969/CouchPad` URL above
  
