"""Semantic versions: parsing, ordering (for update checks) and bumping (for releases)."""
import re

from . import __version__

# Installs older than this must update (no "Later"). Raise it for security or protocol-breaking fixes.
MIN_SUPPORTED = '1.0.0'

PATTERN = re.compile(r'^v?(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?$')


def parse(text: str) -> tuple[int, int, int, str | None]:
    """'1.3.0' or 'v1.3.0-beta.1' -> (1, 3, 0, 'beta.1'). Raises ValueError for anything else."""
    match = PATTERN.match(text.strip())
    if not match:
        raise ValueError(f'Not a version: {text!r} (expected e.g. 1.3.0 or 1.3.0-beta.1)')
    major, minor, patch, pre = match.groups()
    return int(major), int(minor), int(patch), pre


def sort_key(text: str) -> tuple:
    """Order by semantic-versioning rules: 1.3.0-beta.2 < 1.3.0-rc.1 < 1.3.0 < 1.3.1."""
    major, minor, patch, pre = parse(text)
    if pre is None:
        return major, minor, patch, 1, ()
    parts = tuple((0, int(p), '') if p.isdigit() else (1, 0, p) for p in pre.split('.'))
    return major, minor, patch, 0, parts


def is_newer(candidate: str, current: str = __version__) -> bool:
    return sort_key(candidate) > sort_key(current)


def bumped(current: str, part: str) -> str:
    """Next version for 'major' / 'minor' / 'patch', or an explicit version such as '2.0.0-beta.1'."""
    major, minor, patch, pre = parse(current)
    if part == 'major': return f'{major + 1}.0.0'
    if part == 'minor': return f'{major}.{minor + 1}.0'
    if part == 'patch': return f'{major}.{minor}.{patch}' if pre else f'{major}.{minor}.{patch + 1}'
    parse(part)  # validate an explicit version
    explicit = part.lstrip('v')
    if not is_newer(explicit, current):
        raise ValueError(f'{explicit} is not newer than {current}')
    return explicit


def windows_tuple(text: str) -> tuple[int, int, int, int]:
    """The 4-number form Windows file properties need (pre-release labels can't be expressed)."""
    major, minor, patch, _ = parse(text)
    return major, minor, patch, 0
