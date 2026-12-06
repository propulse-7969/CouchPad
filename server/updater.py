"""Auto-update: check GitHub for a newer CouchPad, download and verify its setup, hand over to it.

The check runs on a background thread and never touches Tk. The desktop app reads `snapshot()`
and `events` from its own loop and decides when to install (after `IdleTimer` says no phone has
been connected for a while). Installing means: start the setup silently, then exit; the setup
waits for CouchPad to close, replaces it, and relaunches it with --updated.
"""
import hashlib
import json
import logging
import os
import queue
import re
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from . import __version__
from .version import is_newer, parse, sort_key

REPO = 'propulse-7969/CouchPad'
MANIFEST_URL = f'https://github.com/{REPO}/releases/latest/download/latest.json'
RELEASE_PREFIX = f'https://github.com/{REPO}/releases/'
FIRST_CHECK_DELAY = 10            # seconds after launch, so startup isn't competing with it
CHECK_INTERVAL = 6 * 60 * 60
RETRY_INTERVAL = 30 * 60          # after a failed check, e.g. while offline
IDLE_BEFORE_INSTALL = 60          # no phone connected and the window closed, this long
TIMEOUT = 20
MAX_MANIFEST = 64 * 1024
MAX_INSTALLER = 300 * 1024 * 1024
SETUP_ARGS = ('/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART')
SHA256 = re.compile(r'[0-9a-f]{64}')
log = logging.getLogger(__name__)


class UpdateError(Exception):
    """A check or download that failed; the message is shown to the user as-is."""


@dataclass(frozen=True)
class Update:
    version: str
    notes: str
    url: str
    sha256: str
    size: int
    required: bool


def release_notes_url(version: str) -> str:
    return f'{RELEASE_PREFIX}tag/v{version}'


def allowed_prefix_for(manifest_url: str) -> str:
    """Downloads must come from CouchPad's own releases (or, for a test server, the manifest's origin)."""
    if manifest_url == MANIFEST_URL:
        return RELEASE_PREFIX
    parts = urlsplit(manifest_url)
    return f'{parts.scheme}://{parts.netloc}/'


def parse_manifest(data, current: str = __version__, allowed_prefix: str = RELEASE_PREFIX) -> Update | None:
    """The update to offer, or None when this copy is already current. Raises UpdateError if malformed."""
    try:
        if data.get('schema') != 1:
            raise UpdateError('This update needs a newer updater; download CouchPad again from GitHub.')
        version = str(data['version'])
        pre = parse(version)[3]
        installer = data['installer']
        url, sha256, size = str(installer['url']), str(installer['sha256']).lower(), int(installer['size'])
        min_supported = str(data.get('min_supported', '0.0.0'))
        parse(min_supported)
        notes = str(data.get('notes', ''))
    except UpdateError:
        raise
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        raise UpdateError(f'The update information is unreadable ({error}).') from error
    if pre is not None or data.get('prerelease') or not is_newer(version, current):
        return None  # pre-releases are never offered through "latest"
    if not url.startswith(allowed_prefix):
        raise UpdateError("The update download doesn't point at CouchPad's releases, so it was ignored.")
    if not SHA256.fullmatch(sha256) or not 0 < size <= MAX_INSTALLER:
        raise UpdateError('The update information has an invalid checksum or size.')
    if not notes.startswith(allowed_prefix):
        notes = release_notes_url(version)
    return Update(version, notes, url, sha256, size, required=sort_key(current) < sort_key(min_supported))


def _open(url: str, opener):
    request = Request(url, headers={'User-Agent': f'CouchPad/{__version__} (update check)'})
    return opener(request, timeout=TIMEOUT)


def fetch_manifest(url: str = MANIFEST_URL, opener=urlopen) -> dict:
    try:
        with _open(url, opener) as response:
            raw = response.read(MAX_MANIFEST + 1)
    except OSError as error:  # includes HTTPError (e.g. 404 before the first release) and timeouts
        reason = getattr(error, 'reason', None) or error
        raise UpdateError(f"Couldn't check for updates: {reason}.") from error
    if len(raw) > MAX_MANIFEST:
        raise UpdateError('The update information is too large.')
    try:
        return json.loads(raw)
    except ValueError as error:
        raise UpdateError('The update information is unreadable.') from error


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def download(update: Update, folder: Path, progress=None, opener=urlopen) -> Path:
    """Download the setup and verify size and SHA-256; anything that doesn't match is deleted."""
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f'CouchPadSetup-{update.version}.exe'
    if target.is_file() and target.stat().st_size == update.size and file_sha256(target) == update.sha256:
        return target  # already downloaded and verified on an earlier check
    partial = target.with_name(target.name + '.partial')
    digest, received = hashlib.sha256(), 0
    try:
        with _open(update.url, opener) as response, partial.open('wb') as out:
            while chunk := response.read(256 * 1024):
                received += len(chunk)
                if received > update.size:
                    raise UpdateError("The update download is larger than expected, so it was deleted.")
                digest.update(chunk)
                out.write(chunk)
                if progress: progress(received / update.size)
    except OSError as error:
        partial.unlink(missing_ok=True)
        raise UpdateError(f'The update download failed: {getattr(error, "reason", None) or error}.') from error
    except UpdateError:
        partial.unlink(missing_ok=True)
        raise
    if received != update.size or digest.hexdigest() != update.sha256:
        partial.unlink(missing_ok=True)
        raise UpdateError("The update download didn't match its checksum, so it was deleted.")
    os.replace(partial, target)
    return target


def remove_stale(folder: Path, current: str = __version__) -> None:
    """Delete partial downloads and setups for this version or older (e.g. right after updating)."""
    if not folder.is_dir():
        return
    for path in folder.iterdir():
        match = re.fullmatch(r'CouchPadSetup-(.+)\.exe', path.name)
        try:
            if path.name.endswith('.partial') or (match and not is_newer(match.group(1), current)):
                path.unlink()
        except (OSError, ValueError):
            pass


def clean_environment(environ=None) -> dict:
    """Our environment minus PyInstaller's bookkeeping, for programs that may start CouchPad again.

    A packaged CouchPad finds its unpacked files through _PYI_* variables. The setup inherits them
    and passes them to the CouchPad it relaunches, which then looks for Python in the old copy's
    (already deleted) temp folder: "Failed to load Python DLL". Dropping them, plus PyInstaller's
    own reset switch, makes the relaunched copy start fresh.
    """
    env = {key: value for key, value in (os.environ if environ is None else environ).items()
           if not key.upper().startswith('_PYI_') and key.upper() != '_MEIPASS2'}
    env['PYINSTALLER_RESET_ENVIRONMENT'] = '1'
    return env


def launch_installer(path: Path, log: Path) -> None:
    """Start the setup so it outlives CouchPad; it waits for CouchPad to exit before replacing it."""
    args = [str(path), *SETUP_ARGS, f'/LOG={log}']
    detached = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    env = clean_environment()
    try:
        subprocess.Popen(args, creationflags=detached | 0x01000000, close_fds=True, env=env)  # | CREATE_BREAKAWAY_FROM_JOB
    except OSError:  # not allowed to leave a job object: still fine, setup runs detached
        subprocess.Popen(args, creationflags=detached, close_fds=True, env=env)


class IdleTimer:
    """True once `idle` has held without interruption for `seconds`."""

    def __init__(self, seconds: float = IDLE_BEFORE_INSTALL, clock=time.monotonic) -> None:
        self.seconds, self.clock, self.since = seconds, clock, None

    def tick(self, idle: bool) -> bool:
        if not idle:
            self.since = None
            return False
        if self.since is None:
            self.since = self.clock()
        return self.clock() - self.since >= self.seconds


class Updater:
    """Background checks and downloads. Thread-safe to read from the UI via snapshot() and events."""

    def __init__(self, folder: Path, *, current: str = __version__, manifest_url: str | None = None,
                 opener=urlopen) -> None:
        self.folder, self.current, self.opener = folder, current, opener
        self.manifest_url = manifest_url or MANIFEST_URL
        self.allowed_prefix = allowed_prefix_for(self.manifest_url)
        self.events: queue.SimpleQueue = queue.SimpleQueue()  # ('available'|'up_to_date'|'error', detail)
        self._lock = threading.Lock()
        self._state, self._update, self._path, self._progress, self._error = 'idle', None, None, 0., None
        self._manual = False            # "Check for updates" was clicked and that check hasn't started
        self._manual_running = False    # ...or it is running now
        # The outcome of the last manual check that found nothing to install, numbered so the window
        # can tell a new result from one it has already shown: (number, 'up_to_date'|'error', detail).
        self._result, self._checks = None, 0
        self._wake = threading.Event()
        self._stopped = False
        self._thread = None
        # Set from the UI thread: "Update now" was clicked / the setup has been started.
        self.install_requested = False
        self.installing = False

    # ---- reading (any thread) ----
    def snapshot(self) -> dict:
        with self._lock:
            update = self._update
            return {'state': self._state, 'version': update.version if update else None,
                    'notes': update.notes if update else None, 'required': bool(update and update.required),
                    'path': self._path, 'progress': self._progress, 'error': self._error,
                    'manual': self._manual or self._manual_running, 'result': self._result}

    # ---- control ----
    def start(self, first_delay: float = FIRST_CHECK_DELAY) -> None:
        self._thread = threading.Thread(target=self._loop, args=(first_delay,), name='CouchPad-updater', daemon=True)
        self._thread.start()

    def check_now(self) -> None:
        self._manual = True
        self._wake.set()

    def close(self) -> None:
        self._stopped = True
        self._wake.set()

    # ---- work (background thread) ----
    def _set(self, **values) -> None:
        with self._lock:
            for key, value in values.items():
                setattr(self, '_' + key, value)

    def _report(self, manual: bool, kind: str, detail) -> None:
        """Tell the UI how a manual check ended; automatic checks stay quiet."""
        if not manual: return
        if kind != 'available':
            with self._lock:
                self._checks += 1
                self._result = (self._checks, kind, detail)
        self.events.put((kind, detail))

    def run_once(self, manual: bool = False) -> None:
        """One check: fetch latest.json, and download + verify a newer setup if there is one."""
        log.info('Checking for updates (%s)', 'requested' if manual else 'automatic')
        # Right after an update, the setup that installed us may still have been running (and its
        # file locked) when CouchPad started; by the first check it has exited.
        remove_stale(self.folder, self.current)
        with self._lock:
            before = {'state': self._state, 'update': self._update, 'path': self._path}
        if before['state'] != 'ready':
            self._set(state='checking', error=None)
        try:
            update = parse_manifest(fetch_manifest(self.manifest_url, self.opener), self.current, self.allowed_prefix)
            if update is None:
                log.info('CouchPad %s is up to date', self.current)
                self._set(state='up_to_date', update=None, path=None)
                self._report(manual, 'up_to_date', self.current)
                return
            if before['state'] == 'ready' and before['update'].version == update.version:
                log.info('CouchPad %s is already downloaded and ready', update.version)
                self._report(manual, 'available', update)
                return
            log.info('Downloading CouchPad %s', update.version)
            self._set(state='downloading', update=update, progress=0.)
            path = download(update, self.folder, lambda done: self._set(progress=done), self.opener)
            log.info('CouchPad %s is downloaded and verified', update.version)
            self._set(state='ready', path=path, progress=1.)
            self.events.put(('available', update))
        except UpdateError as error:
            log.warning('Update check failed: %s', error)
            if before['state'] == 'ready':  # keep offering the verified download we already have
                self._set(state='ready', update=before['update'], path=before['path'], progress=1., error=str(error))
            else:
                self._set(state='error', error=str(error))
            self._report(manual, 'error', str(error))

    def _loop(self, first_delay: float) -> None:
        self._wake.wait(first_delay)
        while not self._stopped:
            self._wake.clear()
            manual = self._manual_running = self._manual  # set before clearing, so 'manual' never blinks off
            self._manual = False
            try:
                self.run_once(manual)
            finally:  # after run_once has stored the result, so the window never sees neither
                self._manual_running = False
            self._wake.wait(RETRY_INTERVAL if self.snapshot()['state'] == 'error' else CHECK_INTERVAL)
