"""Normal-user EGLFS supervisor for the boot-selected touchscreen."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile


def main():
    data=json.loads(Path('/run/la-calma-touchscreen.json').read_text())
    device=data['device']
    if not device.startswith('/dev/dri/card') or not Path(device).is_char_device():
        raise RuntimeError('Boot-selected DRM device unavailable.')
    base=Path(__file__).resolve().parent
    child=None
    def stop(*_):raise KeyboardInterrupt
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
    try:
        with tempfile.NamedTemporaryFile(mode='w',prefix='radio-native-',suffix='.json') as config:
            json.dump({'device':device,'hwcursor':False},config);config.flush()
            env=os.environ.copy()
            for key in ('DISPLAY','WAYLAND_DISPLAY','QT_QUICK_BACKEND','QT_QPA_EGLFS_ROTATION'):env.pop(key,None)
            env.update(QT_QPA_EGLFS_INTEGRATION='eglfs_kms',QT_QPA_EGLFS_KMS_CONFIG=config.name,QSG_RHI_BACKEND='opengl',PYTHONFAULTHANDLER='1')
            child=subprocess.Popen(['/usr/bin/python3',str(base/'main.py'),'--platform','eglfs','--radio','--rotation','90','--timeout','0'],env=env)
            return child.wait()
    except KeyboardInterrupt:return 0
    finally:
        signal.signal(signal.SIGTERM,signal.SIG_IGN)
        if child and child.poll() is None:
            child.terminate()
            try:child.wait(timeout=30)
            except subprocess.TimeoutExpired:child.kill();child.wait()

if __name__=='__main__':raise SystemExit(main())
