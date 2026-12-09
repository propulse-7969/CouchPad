"""Which update banner the pairing window shows, without opening a window."""
from types import SimpleNamespace

from server import __version__
from server import pair_window as pw
from server.pair_window import PairingWindow


class FakeUpdater:
    def __init__(self, **snap):
        self.snap = {'state': 'up_to_date', 'version': None, 'notes': None, 'required': False, 'path': None,
                     'progress': 0., 'error': None, 'manual': False, 'result': None} | snap
        self.installing = False
        self.checks = 0

    def snapshot(self):
        return dict(self.snap)

    def check_now(self):
        self.checks += 1
        self.snap['manual'] = True


def window(updater, just_updated=False, result_seen=None):
    """Just enough of a PairingWindow for its banner logic; dismissing calls back like the real one."""
    w = SimpleNamespace(updater=updater, auto_update=True, just_updated=just_updated, result_seen=result_seen,
                        on_updated_dismissed=None, dismissed=[], _show_banner=lambda spec: None)
    w.on_updated_dismissed = lambda: w.dismissed.append(True)
    for name in ('_banner_spec', '_update_now', '_dismiss_updated', '_dismiss_result', '_check_again'):
        method = getattr(PairingWindow, name)
        setattr(w, name, lambda *args, m=method: m(w, *args))
    return w


def spec(w):
    return PairingWindow._banner_spec(w)


def test_updated_banner_links_release_notes_and_stays_dismissed(monkeypatch):
    opened = []
    monkeypatch.setattr(pw.webbrowser, 'open', opened.append)
    w = window(FakeUpdater(), just_updated=True)
    banner = spec(w)
    assert banner['title'] == f'Updated to CouchPad {__version__}' and banner['secondary'][0] == "What's new"
    banner['secondary'][1]()
    assert opened == [f'https://github.com/propulse-7969/CouchPad/releases/tag/v{__version__}']
    banner['primary'][1]()
    assert spec(w) is None and w.dismissed == [True]  # the app passes just_updated=False to later windows


def test_a_new_update_wins_over_the_updated_banner_and_keeps_whats_new():
    w = window(FakeUpdater(state='ready', version='9.0.0', notes='https://github.com/x'), just_updated=True)
    banner = spec(w)
    assert banner['title'] == 'CouchPad 9.0.0 is ready'
    assert banner['secondary'][0] == "What's new" and banner['primary'][0] == 'Update now'


def test_check_for_updates_shows_progress_then_the_result_until_ok():
    updater = FakeUpdater(manual=True)
    w = window(updater)
    assert spec(w)['title'] == 'Checking for updates…'
    updater.snap.update(manual=False, result=(1, 'up_to_date', '1.0.2'))
    banner = spec(w)
    assert banner['title'] == 'CouchPad is up to date' and '1.0.2' in banner['sub']
    banner['primary'][1]()
    assert spec(w) is None


def test_failed_check_offers_try_again_and_trims_the_reason():
    updater = FakeUpdater(result=(3, 'error', "Couldn't check for updates: " + 'x' * 200 + '.'))
    w = window(updater)
    banner = spec(w)
    assert banner['title'] == "Couldn't check for updates" and len(banner['sub']) == 64
    banner['secondary'][1]()
    assert updater.checks == 1 and spec(w)['title'] == 'Checking for updates…'


def test_results_from_before_the_window_opened_are_not_repeated():
    assert spec(window(FakeUpdater(result=(4, 'up_to_date', '1.0.2')), result_seen=4)) is None


def test_long_text_is_cut_to_the_room_beside_the_buttons():
    font = SimpleNamespace(measure=lambda text: 7 * len(text))  # 7 px a character
    assert pw.fit(font, 'Connected · Pixel 8', 200) == 'Connected · Pixel 8'
    cut = pw.fit(font, 'Connected · SAMSUNG SM-S928B Galaxy S24 Ultra', 140)
    assert cut.endswith('…') and font.measure(cut) <= 140
    assert pw.fit(font, 'Connected · Pixel', 13 * 7) == 'Connected…'  # no dangling separator
