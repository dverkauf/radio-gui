"""On-demand independent TigerVNC desktop. Loopback only, use an SSH tunnel."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import time

UNIT='la-calma-remote-desktop.service'

def command(base,password):
    return ['tigervncserver',':2','-fg','-localhost','no','-SecurityTypes','VncAuth',
            '-PasswordFile',str(password),'-geometry','1680x1050','-depth','24',
            '-desktop','La Calma Remote Desktop','-xstartup',str(base/'remote_desktop_session')]

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('action',choices=['start','stop']);args=parser.parse_args()
    if os.geteuid()==0:raise SystemExit('Run as your normal user, without sudo.')
    if args.action=='stop':return subprocess.run(['systemctl','--user','stop',UNIT]).returncode
    if subprocess.run(['systemctl','--user','is-active','--quiet',UNIT]).returncode==0:
        print('Remote desktop already running on localhost:5902.');return 0
    for tool in ('tigervncserver','tigervncpasswd','openbox','chromium'):
        if not shutil.which(tool):raise SystemExit('Missing '+tool+'. Install tigervnc-standalone-server tigervnc-tools first.')
    import socket
    try:
        with socket.create_connection(('127.0.0.1',5902),timeout=.2):
            raise SystemExit('Port 5902 is already occupied; no desktop was started.')
    except OSError:pass
    config=Path.home()/'.config/radio-gui';config.mkdir(mode=0o700,parents=True,exist_ok=True)
    password=config/'vnc.passwd'
    if password.is_symlink():raise SystemExit('Unexpected VNC password symlink.')
    if not password.exists():subprocess.run(['tigervncpasswd',str(password)],check=True)
    password.chmod(0o600)
    base=Path(__file__).resolve().parent
    env={'XDG_RUNTIME_DIR':f'/run/user/{os.getuid()}', 'DBUS_SESSION_BUS_ADDRESS':f'unix:path=/run/user/{os.getuid()}/bus', 'HOME':str(Path.home())}
    launch=['systemd-run','--user','--collect','--unit='+UNIT,'--service-type=exec','--property=TimeoutStopSec=20']
    for key,value in env.items():launch+=['--setenv='+key+'='+value]
    subprocess.run(launch+command(base,password),check=True)
    for _ in range(40):
        result=subprocess.run(['systemctl','--user','show',UNIT,'-p','ActiveState','--value'],capture_output=True,text=True)
        if result.stdout.strip()=='failed':raise SystemExit('Remote desktop failed. Run: journalctl --user -u '+UNIT)
        import socket
        try:
            with socket.create_connection(('127.0.0.1',5902),timeout=.2) as sock:
                if sock.recv(12).startswith(b'RFB '):
                    print('Remote desktop listening on localhost:5902 at 1680x1050.\nFrom your laptop: ssh -N -L 5902:localhost:5902 dverkauf@radio\nConnect VNC to localhost:5902. The touchscreen is separate.');return 0
        except OSError:pass
        time.sleep(.25)
    raise SystemExit('VNC not ready. Inspect: journalctl --user -u '+UNIT)

if __name__=='__main__':raise SystemExit(main())
