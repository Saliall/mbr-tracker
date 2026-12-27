"""Permanent test channel profile selection; never copy or merge archives."""
import os
from pathlib import Path
import tempfile

INTEGRATED = 'MBRTrackerRangeLab'
USABILITY = 'MBRTrackerUsability'
CHOICES = (INTEGRATED, USABILITY)
PIN = 'MBRTrackerTestChannel.profile'
INHERITED = 'MBR_TEST_CHANNEL_SELECTED_ROOT'


def has_data(root):
    folder = root / 'MBRTracker'
    return any((folder / name).exists() for name in (
        'catalog.sqlite3', 'tracker.sqlite3', 'range-library.sqlite3',
        'strategy-library.sqlite3', 'qt-ui/storage', 'databases'))


def choose(base):
    """Reuse the actual old path (catalogue and Chromium storage are path-sensitive)."""
    pin = base / PIN
    if pin.exists():
        name = pin.read_text(encoding='ascii').strip()
        if name not in CHOICES:
            raise RuntimeError(f'Invalid test channel profile selection: {pin}')
        return base / name
    # Prefer the requested prior integrated edition. No silent merging.
    name = USABILITY if has_data(base / USABILITY) and not has_data(base / INTEGRATED) else INTEGRATED
    base.mkdir(parents=True, exist_ok=True)
    # Durable publication: a partial write never replaces the pin. Multiple
    # simultaneous identical choices are harmless; existing data is untouched.
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(dir=base, delete=False) as f:
            tmp = Path(f.name)
            f.write((name + '\n').encode('ascii'))
            f.flush()
            os.fsync(f.fileno())
        try:
            os.link(tmp, pin)
        except FileExistsError:
            pass
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)
    return choose(base)


def configure(environ=os.environ):
    current = Path(environ['LOCALAPPDATA']).absolute()
    # The update helper and new EXE inherit the already-scoped environment.
    # Do not append a second directory to the path.
    if current.name in CHOICES and environ.get(INHERITED) == str(current):
        return current
    root = choose(current)
    environ['LOCALAPPDATA'] = str(root)
    environ[INHERITED] = str(root)
    return root
