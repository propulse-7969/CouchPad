"""Bump CouchPad's version (the single source of truth is server/__init__.py).

    python tools/bump.py patch          1.0.0 -> 1.0.1
    python tools/bump.py minor          1.0.1 -> 1.1.0
    python tools/bump.py major          1.1.0 -> 2.0.0
    python tools/bump.py 1.2.0-beta.1   explicit (pre-releases are skipped by normal update checks)

Only edits the file and prints the git commands to publish; it never commits, tags or pushes.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from server.version import bumped  # noqa: E402

INIT = ROOT / 'server' / '__init__.py'
LINE = re.compile(r"^__version__ = '([^']+)'$", re.M)


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    source = INIT.read_text(encoding='utf-8')
    match = LINE.search(source)
    if not match:
        print(f"No __version__ = '…' line in {INIT}")
        return 1
    current = match.group(1)
    try:
        new = bumped(current, argv[0])
    except ValueError as error:
        print(error)
        return 1
    INIT.write_text(LINE.sub(f"__version__ = '{new}'", source, count=1), encoding='utf-8', newline='\n')
    print(f'{current} -> {new}\n\nTo publish:\n'
          f'  git commit -am "Release v{new}"\n'
          f'  git tag v{new}\n'
          f'  git push origin main v{new}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
