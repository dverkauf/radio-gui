"""Validated, atomic LED preferences, separate from shared radio configuration."""
import json
import math
import os
from pathlib import Path
import re
import tempfile

DEFAULTS = dict(mode='off', brightness=.35, gain=6., colour='#00ff80')

def validate(value):
    if not isinstance(value, dict) or set(value) != set(DEFAULTS):
        raise ValueError('Invalid LED settings')
    if value['mode'] not in ('off', 'steady', 'music'):
        raise ValueError('Invalid LED mode')
    for key, low, high in [('brightness', 0, 1), ('gain', 0, 100)]:
        number = value[key]
        if isinstance(number, bool) or not isinstance(number, (int, float)) or not math.isfinite(number) or not low <= number <= high or (key == 'gain' and number == 0):
            raise ValueError('Invalid LED limit')
    if not isinstance(value['colour'], str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', value['colour']):
        raise ValueError('Invalid LED colour')
    return dict(value, colour=value['colour'].lower())

def read(path):
    try:
        with Path(path).open() as stream:
            text = stream.read(4097)
        if len(text) > 4096:
            raise ValueError('LED settings too large')
        return validate(json.loads(text))
    except FileNotFoundError:
        return dict(DEFAULTS)

def write(path, value):
    value = validate(value)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.led-settings-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(value, stream, allow_nan=False)
            stream.write('\n');stream.flush();os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):os.unlink(temporary)
