import hashlib
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from server import updater as up
from server.updater import (IdleTimer, Update, UpdateError, Updater, allowed_prefix_for, download,
                            fetch_manifest, launch_installer, parse_manifest, remove_stale)

SETUP = b'MZ' + b'\x90' * 5000  # stands in for CouchPadSetup.exe
SHA = hashlib.sha256(SETUP).hexdigest()
PREFIX = up.RELEASE_PREFIX


def manifest(version='1.0.1', url=None, sha256=SHA, size=len(SETUP), **extra):
    data = {'schema': 1, 'version': version, 'prerelease': False, 'released': '2026-12-06',
            'notes': f'{PREFIX}tag/v{version}', 'min_supported': '1.0.0',
            'installer': {'name': 'CouchPadSetup.exe', 'url': url or f'{PREFIX}download/v{version}/CouchPadSetup.exe',
                          'sha256': sha256, 'size': size}}
    data.update(extra)
    return data


# ---------- deciding what to offer ----------

def test_newer_release_is_offered():
    update = parse_manifest(manifest('1.0.1'), current='1.0.0')
    assert update == Update('1.0.1', f'{PREFIX}tag/v1.0.1', f'{PREFIX}download/v1.0.1/CouchPadSetup.exe',
                            SHA, len(SETUP), required=False)


@pytest.mark.parametrize('version', ['1.0.0', '0.9.9'])
def test_same_or_older_release_is_not_offered(version):
    assert parse_manifest(manifest(version), current='1.0.0') is None


def test_prereleases_are_never_offered():
    assert parse_manifest(manifest('1.1.0-beta.1'), current='1.0.0') is None
    assert parse_manifest(manifest('1.1.0', prerelease=True), current='1.0.0') is None


def test_installs_below_min_supported_must_update():
    assert parse_manifest(manifest('1.2.0', min_supported='1.1.0'), current='1.0.0').required is True
    assert parse_manifest(manifest('1.2.0', min_supported='1.0.0'), current='1.0.0').required is False


@pytest.mark.parametrize('bad', [
    {'schema': 2}, {'version': 'soon'}, {'installer': None}, {'installer': {'url': 'x'}},
    {'min_supported': 'old'},
])
def test_malformed_manifests_are_rejected(bad):
    with pytest.raises(UpdateError):
        parse_manifest(manifest() | bad, current='1.0.0')


@pytest.mark.parametrize('installer', [
    {'url': 'https://example.com/CouchPadSetup.exe'},           # not CouchPad's releases
    {'url': 'https://github.com/someone-else/CouchPad/releases/download/v1.0.1/x.exe'},
    {'sha256': 'abc'}, {'size': 0}, {'size': up.MAX_INSTALLER + 1},
])
def test_untrusted_or_invalid_downloads_are_rejected(installer):
    data = manifest()
    data['installer'] |= installer
    with pytest.raises(UpdateError):
        parse_manifest(data, current='1.0.0')


def test_release_notes_link_must_stay_on_github():
    update = parse_manifest(manifest(notes='https://evil.example/notes'), current='1.0.0')
    assert update.notes == f'{PREFIX}tag/v1.0.1'


def test_test_servers_are_trusted_only_for_their_own_origin():
    assert allowed_prefix_for(up.MANIFEST_URL) == PREFIX
    assert allowed_prefix_for('http://127.0.0.1:9999/latest.json') == 'http://127.0.0.1:9999/'


# ---------- a stand-in for GitHub ----------

@pytest.fixture
def github():
    """Serve {path: (status, bytes)} on localhost and count requests per path."""
    routes, hits = {}, {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            hits[self.path] = hits.get(self.path, 0) + 1
            status, body = routes.get(self.path, (404, b'Not Found'))
            assert self.headers['User-Agent'].startswith('CouchPad/')
            self.send_response(status)
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{server.server_port}'
    yield type('GitHub', (), {'base': base, 'routes': routes, 'hits': hits,
                              'publish': lambda self, data: routes.update({'/latest.json': (200, json.dumps(data).encode())})})()
    server.shutdown()


def local_update(github, version='1.0.1', body=SETUP, sha256=SHA, size=len(SETUP)):
    path = f'/download/v{version}/CouchPadSetup.exe'
    github.routes[path] = (200, body)
    return Update(version, '', github.base + path, sha256, size, required=False)


def test_fetch_reports_missing_release_and_garbage(github):
    with pytest.raises(UpdateError, match="Couldn't check"):
        fetch_manifest(github.base + '/latest.json')  # 404: nothing published yet
    github.routes['/latest.json'] = (200, b'{not json')
    with pytest.raises(UpdateError, match='unreadable'):
        fetch_manifest(github.base + '/latest.json')
    github.routes['/latest.json'] = (200, b' ' * (up.MAX_MANIFEST + 1))
    with pytest.raises(UpdateError, match='too large'):
        fetch_manifest(github.base + '/latest.json')


def test_fetch_reports_being_offline():
    with pytest.raises(UpdateError, match="Couldn't check"):
        fetch_manifest('http://127.0.0.1:9/latest.json')  # nothing listens on the discard port


# ---------- downloading ----------

def test_download_verifies_and_reuses_the_file(github, tmp_path):
    update = local_update(github)
    progress = []
    path = download(update, tmp_path, progress.append)
    assert path.name == 'CouchPadSetup-1.0.1.exe' and path.read_bytes() == SETUP
    assert progress[-1] == 1.0
    assert download(update, tmp_path) == path
    assert github.hits['/download/v1.0.1/CouchPadSetup.exe'] == 1  # second call reused the verified file


@pytest.mark.parametrize('body,size,message', [
    (SETUP[:-1] + b'X', len(SETUP), 'checksum'),   # tampered
    (SETUP + b'more', len(SETUP), 'larger'),       # longer than declared
    (SETUP[:100], len(SETUP), 'checksum'),         # truncated
])
def test_bad_downloads_are_deleted(github, tmp_path, body, size, message):
    with pytest.raises(UpdateError, match=message):
        download(local_update(github, body=body, size=size), tmp_path)
    assert list(tmp_path.iterdir()) == []  # nothing left that could be run


def test_stale_setups_are_cleaned_up(tmp_path):
    for name in ('CouchPadSetup-0.9.0.exe', 'CouchPadSetup-1.0.0.exe', 'CouchPadSetup-1.0.1.exe',
                 'CouchPadSetup-1.0.1.exe.partial', 'update-1.0.0.log'):
        (tmp_path / name).write_bytes(b'x')
    remove_stale(tmp_path, current='1.0.0')
    assert sorted(p.name for p in tmp_path.iterdir()) == ['CouchPadSetup-1.0.1.exe', 'update-1.0.0.log']


# ---------- the background updater ----------

def make_updater(github, tmp_path, current='1.0.0'):
    return Updater(tmp_path / 'updates', current=current, manifest_url=github.base + '/latest.json')


def test_updater_downloads_a_newer_release_and_announces_it(github, tmp_path):
    update = local_update(github)
    github.publish(manifest('1.0.1', url=update.url))
    updater = make_updater(github, tmp_path)
    updater.run_once()
    snap = updater.snapshot()
    assert snap['state'] == 'ready' and snap['version'] == '1.0.1' and snap['path'].read_bytes() == SETUP
    assert updater.events.get_nowait()[0] == 'available'


def test_updater_reports_up_to_date_only_when_asked(github, tmp_path):
    github.publish(manifest('1.0.0', url=github.base + '/x'))
    updater = make_updater(github, tmp_path)
    updater.run_once()
    assert updater.snapshot()['state'] == 'up_to_date' and updater.events.empty()  # quiet on automatic checks
    updater.run_once(manual=True)
    assert updater.events.get_nowait() == ('up_to_date', '1.0.0')


def test_updater_errors_are_quiet_unless_asked_and_keep_a_ready_update(github, tmp_path):
    updater = make_updater(github, tmp_path)
    updater.run_once()  # nothing published yet
    assert updater.snapshot()['state'] == 'error' and updater.events.empty()
    updater.run_once(manual=True)
    assert updater.events.get_nowait()[0] == 'error'

    update = local_update(github)
    github.publish(manifest('1.0.1', url=update.url))
    updater.run_once()
    updater.events.get_nowait()
    github.routes['/latest.json'] = (500, b'down')  # GitHub hiccup later on
    updater.run_once()
    snap = updater.snapshot()
    assert snap['state'] == 'ready' and snap['version'] == '1.0.1' and snap['path'].is_file()


def test_failed_download_of_a_newer_version_keeps_the_ready_one(github, tmp_path):
    first = local_update(github, '1.0.1')
    github.publish(manifest('1.0.1', url=first.url))
    updater = make_updater(github, tmp_path)
    updater.run_once()
    github.publish(manifest('1.0.2', url=github.base + '/download/v1.0.2/missing.exe'))
    updater.run_once()
    snap = updater.snapshot()
    assert snap['state'] == 'ready' and snap['version'] == '1.0.1' and snap['path'].name == 'CouchPadSetup-1.0.1.exe'


# ---------- installing ----------

def test_idle_timer_needs_uninterrupted_idle_time():
    now = [0.]
    timer = IdleTimer(60, clock=lambda: now[0])
    assert not timer.tick(True)
    now[0] = 59; assert not timer.tick(True)
    now[0] = 60; assert timer.tick(True)
    assert not timer.tick(False)         # a phone connected: start over
    now[0] = 100; assert not timer.tick(True)
    now[0] = 160; assert timer.tick(True)


def test_installer_is_started_detached_and_silent(monkeypatch, tmp_path):
    calls = []

    def popen(args, creationflags, close_fds, env):
        calls.append((args, creationflags, env))
        if creationflags & 0x01000000:
            raise PermissionError('breakaway not allowed')

    monkeypatch.setattr(up.subprocess, 'Popen', popen)
    monkeypatch.setenv('_PYI_APPLICATION_HOME_DIR', r'C:\Temp\_MEI12345')  # as inside a packaged CouchPad
    monkeypatch.setenv('_PYI_PARENT_PROCESS_LEVEL', '1')
    launch_installer(tmp_path / 'CouchPadSetup-1.0.1.exe', tmp_path / 'update.log')
    (args, first, env), (_, second, _) = calls
    assert args[1:] == ['/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', f'/LOG={tmp_path / "update.log"}']
    assert first & 0x01000000 and not second & 0x01000000 and second & 0x00000008  # retried without breakaway
    # The relaunched CouchPad must not inherit the old copy's unpack folder ("Failed to load Python DLL").
    assert not any(key.upper().startswith('_PYI_') for key in env)
    assert env['PYINSTALLER_RESET_ENVIRONMENT'] == '1' and env.get('PATH')


def test_clean_environment_keeps_everything_else():
    env = up.clean_environment({'PATH': 'x', 'TEMP': 'y', '_PYI_ARCHIVE_FILE': 'z', '_MEIPASS2': 'w', '_pyi_lower': 'v'})
    assert env == {'PATH': 'x', 'TEMP': 'y', 'PYINSTALLER_RESET_ENVIRONMENT': '1'}


def test_each_check_cleans_up_the_setup_that_installed_this_version(github, tmp_path):
    folder = tmp_path / 'updates'
    folder.mkdir()
    (folder / 'CouchPadSetup-1.0.0.exe').write_bytes(b'locked at startup, free by now')
    github.publish(manifest('1.0.0', url=github.base + '/x'))
    make_updater(github, tmp_path).run_once()
    assert not (folder / 'CouchPadSetup-1.0.0.exe').exists()


# ---------- "Check for updates" ----------

def test_manual_checks_are_visible_while_pending_and_leave_a_numbered_result(github, tmp_path):
    github.publish(manifest('1.0.0', url=github.base + '/x'))
    updater = make_updater(github, tmp_path)
    updater.run_once()
    assert updater.snapshot()['result'] is None  # automatic checks leave nothing for the window
    updater.check_now()
    assert updater.snapshot()['manual'] is True   # the window can say "Checking…" straight away
    updater.start(first_delay=60)                 # the click wakes it long before that
    deadline = time.monotonic() + 10
    while updater.snapshot()['manual'] and time.monotonic() < deadline:
        time.sleep(.02)
    updater.close()
    snap = updater.snapshot()
    assert not snap['manual'] and snap['result'] == (1, 'up_to_date', '1.0.0')
    del github.routes['/latest.json']
    updater.run_once(manual=True)
    number, kind, detail = updater.snapshot()['result']
    assert (number, kind) == (2, 'error') and "Couldn't check" in detail


def test_manual_check_finding_an_update_offers_it_rather_than_a_result(github, tmp_path):
    update = local_update(github)
    github.publish(manifest('1.0.1', url=update.url))
    updater = make_updater(github, tmp_path)
    updater.run_once(manual=True)
    snap = updater.snapshot()
    assert snap['state'] == 'ready' and snap['result'] is None
    assert updater.events.get_nowait()[0] == 'available'
