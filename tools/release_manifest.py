"""Write the files a GitHub release needs for auto-update, next to the setup:

    latest.json                 what the in-app updater reads (via releases/latest/download/latest.json)
    CouchPadSetup.exe.sha256    checksum for people verifying the download by hand

    python tools/release_manifest.py [--installer dist/CouchPadSetup.exe] [--repo owner/name]
"""
import argparse
import datetime
import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from server import __version__  # noqa: E402
from server.version import MIN_SUPPORTED, parse, sort_key  # noqa: E402

SCHEMA = 1


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def manifest(version: str, repo: str, installer: Path, released: str, min_supported: str = MIN_SUPPORTED) -> dict:
    """The update manifest for one release. Asset URLs are versioned, so they never change after publishing."""
    pre = parse(version)[3]
    if sort_key(min_supported) > sort_key(version):
        raise ValueError(f'min_supported {min_supported} is newer than the release {version}')
    tag = f'v{version}'
    return {
        'schema': SCHEMA,
        'version': version,
        'prerelease': pre is not None,
        'released': released,
        'notes': f'https://github.com/{repo}/releases/tag/{tag}',
        'min_supported': min_supported,
        'installer': {
            'name': installer.name,
            'url': f'https://github.com/{repo}/releases/download/{tag}/{installer.name}',
            'sha256': sha256(installer),
            'size': installer.stat().st_size,
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--installer', type=Path, default=ROOT / 'dist' / 'CouchPadSetup.exe')
    parser.add_argument('--repo', default=os.environ.get('GITHUB_REPOSITORY', 'propulse-7969/CouchPad'))
    parser.add_argument('--released', default=datetime.date.today().isoformat())
    args = parser.parse_args(argv)
    if not args.installer.is_file():
        print(f'No installer at {args.installer}; run build_setup.ps1 first.')
        return 1
    data = manifest(__version__, args.repo, args.installer, args.released)
    out = args.installer.parent
    (out / 'latest.json').write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
    (out / f'{args.installer.name}.sha256').write_text(f"{data['installer']['sha256']}  {args.installer.name}\n",
                                                       encoding='utf-8')
    print(f"latest.json for {data['version']} ({data['installer']['size']:,} bytes, sha256 {data['installer']['sha256'][:12]}…)")
    return 0


if __name__ == '__main__':
    sys.exit(main())
