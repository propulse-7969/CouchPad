"""Short per-session pairing codes, and a per-device limit on wrong guesses."""
import re
import secrets
import time

# Uppercase letters and digits, minus 0/O and 1/I so a code read off the screen can't be mistyped.
ALPHABET = '23456789ABCDEFGHJKLMNPQRSTUVWXYZ'
LENGTH = 6
CODE_PATTERN = r'^[A-Za-z0-9]{6}$'


def new_code() -> str:
    """A fresh random code for this session (32^6, about one billion possibilities)."""
    return ''.join(secrets.choice(ALPHABET) for _ in range(LENGTH))


def normalize(code: str) -> str:
    """Accept what people type: any case, with spaces or dashes."""
    return re.sub(r'[\s-]', '', code).upper()


def display(code: str) -> str:
    """ABC234 → 'ABC 234', easier to read across a room."""
    return f'{code[:3]} {code[3:]}' if len(code) == LENGTH else code


class LockedOut(Exception):
    def __init__(self, retry: float) -> None:
        super().__init__(f'Too many wrong codes. Try again in {int(retry) + 1} s.')
        self.retry = retry


class PairingGuard:
    """Check codes. Every 5 wrong tries from one address locks it out for 30 s, doubling up to 15 min,
    which makes guessing a 6-character code over the network impractical."""

    def __init__(self, token: str, clock=time.monotonic, allowed: int = 5,
                 lockout: float = 30., max_lockout: float = 900.) -> None:
        self.token = normalize(token).encode()
        self.clock, self.allowed, self.lockout, self.max_lockout = clock, allowed, lockout, max_lockout
        self.failures: dict[str, int] = {}
        self.locked_until: dict[str, float] = {}

    def check(self, client: str, given: str) -> bool:
        """True when the code matches; raises LockedOut while this address is locked out."""
        wait = self.locked_until.get(client, 0.) - self.clock()
        if wait > 0:
            raise LockedOut(wait)
        if secrets.compare_digest(normalize(given).encode(), self.token):
            self.failures.pop(client, None)
            return True
        count = self.failures[client] = self.failures.get(client, 0) + 1
        if count % self.allowed == 0:
            rounds = count // self.allowed
            self.locked_until[client] = self.clock() + min(self.max_lockout, self.lockout * 2 ** (rounds - 1))
        return False
