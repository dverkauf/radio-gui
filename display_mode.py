"""Fail-safe boot detection: one DSI panel plus a direct touch input, no other display."""
import json
from pathlib import Path
import time

MARKER=Path('/run/la-calma-touchscreen.json')

def detect(drm=Path('/sys/class/drm'), inputs=Path('/sys/class/input')):
    connected=[]
    for path in sorted(drm.glob('card*-*/status')):
        name=path.parent.name
        if '-Writeback-' in name:continue
        status=path.read_text().strip()
        if status not in ('connected','disconnected'):return None
        if status=='connected':connected.append(name)
    if len(connected)!=1 or '-DSI-' not in connected[0]:return None
    direct=False
    for event in inputs.glob('event*/device'):
        try:
            # INPUT_PROP_DIRECT; ABS_X/Y or ABS_MT_POSITION_X/Y.
            props=int(event.joinpath('properties').read_text().replace(' ',''),16)
            axes=int(event.joinpath('capabilities/abs').read_text().replace(' ',''),16)
            if props & 2 and (axes & 3 == 3 or axes & (3<<53) == 3<<53):direct=True
        except (OSError,ValueError):continue
    if not direct:return None
    return {'device':'/dev/dri/'+connected[0].split('-')[0], 'connector':connected[0]}

def main():
    MARKER.unlink(missing_ok=True)
    previous=None;matches=0
    # Wait for DRM/input enumeration; fail back to desktop on ambiguity.
    for _ in range(16):
        try:current=detect()
        except (OSError,ValueError):current=None
        matches=matches+1 if current and current==previous else 0
        if matches>=3:
            temporary=MARKER.with_suffix('.tmp')
            temporary.write_text(json.dumps(current));temporary.chmod(0o644);temporary.replace(MARKER)
            print('Touchscreen-only mode:',current['connector'],flush=True)
            return
        previous=current;time.sleep(.5)
    print('Desktop mode: touchscreen-only configuration not confirmed.',flush=True)

if __name__=='__main__':main()
