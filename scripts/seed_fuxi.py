#!/usr/bin/env python3
"""Create a blank APFS Data seed for fuxi (iPhone17,1 / d93ap) on a macOS host.

The iPadOS 27 APFS kext rejects a Linux mkapfs container ("unexpected checkpoint
map entry address"), so the volume must come from Apple's own formatter
(hdiutil). The volume is deliberately empty: the iPadOS kernel builds the
/private/var skeleton and the first-install preferences itself.

Outputs next to --output:
  <name>            packed DBRDISK1 seed for `unixnu build payload --data-ramdisk`
  <name>.uuid.txt   the volume UUID the kernel config must match
"""
import argparse
import plistlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import packed_ramdisk  # noqa: E402


def run(*cmd):
    print('+', ' '.join(str(c) for c in cmd), flush=True)
    return subprocess.run([str(c) for c in cmd], check=True, capture_output=True, text=True)


def volume_uuid(mount):
    info = run('diskutil', 'info', '-plist', str(mount)).stdout
    data = plistlib.loads(info.encode())
    for key in ('VolumeUUID', 'DiskUUID'):
        value = data.get(key)
        if value:
            return str(value)
    raise SystemExit('diskutil reported no volume UUID')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--mib', type=int, default=512,
                    help='APFS Data container size in MiB (<= 2048 stays sparse volatile RAM)')
    ap.add_argument('--output', required=True)
    args = ap.parse_args()
    if not 64 <= args.mib <= 2048:
        ap.error('--mib must be in 64..2048 for volatile NativeRamBlock mode')

    out = Path(args.output).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='fuxi-seed-'))
    raw = work / 'data.cdr'
    mnt = work / 'mnt'
    mnt.mkdir()
    try:
        run('hdiutil', 'create', '-size', '%dm' % args.mib, '-layout', 'NONE',
            '-fs', 'APFS', '-volname', 'Data', '-type', 'UDTO', '-ov', str(raw))
        run('hdiutil', 'attach', '-nobrowse', '-readwrite', '-mountpoint', str(mnt), str(raw))
        try:
            uid = volume_uuid(mnt)
            print('volume UUID:', uid, flush=True)
        finally:
            run('hdiutil', 'detach', str(mnt), '-force')
        packed_ramdisk.pack(raw, out)
        print('logical:', args.mib, 'MiB', flush=True)
        print('seed:', out, out.stat().st_size, 'bytes', flush=True)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    (out.with_suffix(out.suffix + '.uuid.txt')).write_text(uid + '\n')
    print('uuid file:', out.with_suffix(out.suffix + '.uuid.txt'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
