import re

import pytest
from pydantic import ValidationError

from server.config import Settings
from server.pairing import ALPHABET, LockedOut, PairingGuard, display, new_code, normalize


def test_codes_are_six_uppercase_letters_or_digits_without_lookalikes():
    codes = {new_code() for _ in range(500)}
    assert len(codes) > 490  # random, not repeating
    for code in codes:
        assert re.fullmatch(r'[A-Z0-9]{6}', code)
        assert not set(code) & set('0O1I')
    assert set(''.join(codes)) <= set(ALPHABET)


def test_typed_codes_are_forgiving():
    assert normalize(' abc-234 ') == 'ABC234'
    assert normalize('abc 234') == 'ABC234'
    assert display('ABC234') == 'ABC 234'


class Clock:
    def __init__(self): self.now = 0.
    def __call__(self): return self.now


def test_right_code_in_any_case_is_accepted():
    guard = PairingGuard('ABC234', clock=Clock())
    assert guard.check('phone', 'abc234')
    assert guard.check('phone', 'ABC 234')
    assert not guard.check('phone', 'ABC235')
    assert not guard.check('phone', 'ÄBC234')  # non-ASCII never crashes the comparison


def test_five_wrong_codes_lock_out_that_device_only_with_doubling_lockouts():
    clock = Clock()
    guard = PairingGuard('ABC234', clock=clock)
    for _ in range(5): assert not guard.check('attacker', 'ZZZZZZ')
    with pytest.raises(LockedOut) as locked:
        guard.check('attacker', 'ABC234')  # even the right code waits out the lockout
    assert 29 < locked.value.retry <= 30
    assert guard.check('phone', 'ABC234')  # other devices are unaffected
    clock.now += 31
    for _ in range(5): assert not guard.check('attacker', 'ZZZZZZ')
    with pytest.raises(LockedOut) as locked:
        guard.check('attacker', 'ZZZZZZ')
    assert 59 < locked.value.retry <= 60  # second round doubles
    clock.now += 10_000
    for _ in range(100):
        try: guard.check('attacker', 'ZZZZZZ')
        except LockedOut as error: assert error.retry <= 900; clock.now += error.retry + 1


def test_success_clears_earlier_mistakes():
    guard = PairingGuard('ABC234', clock=Clock())
    for _ in range(4): guard.check('phone', 'WRONG1')
    assert guard.check('phone', 'ABC234')
    for _ in range(4): assert not guard.check('phone', 'WRONG1')
    assert guard.check('phone', 'ABC234')  # not locked: the count restarted


@pytest.mark.parametrize('token', ['ABC23', 'ABC2345', 'ABC-23', 'a-long-private-random-value'])
def test_configured_code_must_be_six_letters_or_digits(token):
    with pytest.raises(ValidationError):
        Settings(token=token)


def test_configured_code_is_accepted():
    assert Settings(token='HOME42').token == 'HOME42'


@pytest.mark.parametrize('agent,name', [
    ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) Safari/604.1', 'iPhone'),
    ('Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 Chrome/120 Mobile', 'Pixel 7'),
    ('Mozilla/5.0 (Linux; Android 13; SM-S918B Build/TP1A) SamsungBrowser/23.0', 'SM-S918B'),
    ('Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 Chrome/131 Mobile', 'Android phone'),
    ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131', 'Browser'),
])
def test_connected_device_gets_a_friendly_name(agent, name):
    from server.app import device_name
    assert device_name(agent) == name
