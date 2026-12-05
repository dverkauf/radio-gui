# Install boot selection without stopping the current session.
import os
from pathlib import Path
import pwd
import shutil
import subprocess


def main():
    if os.geteuid()!=0:raise SystemExit('Use ./setup_display_mode from SSH.')
    user=os.environ.get('SUDO_USER','')
    if not user or user=='root':raise SystemExit('Run sudo from the normal radio account.')
    account=pwd.getpwnam(user);base=Path(__file__).resolve().parent
    if any(c.isspace() or c in '%"\\' for c in str(base)+user):raise SystemExit('Unsupported installation path.')
    if not Path('/usr/lib/systemd/system/lightdm.service').exists():raise SystemExit('Expected LightDM is missing.')
    dest=Path('/usr/local/libexec/la-calma-display-mode.py')
    if dest.is_symlink():raise SystemExit('Unexpected installed selector symlink.')
    units=Path('/etc/systemd/system')
    files={
      units/'la-calma-radio.service.d/50-plymouth.conf':'''[Service]
ExecStartPre=+/bin/sh -c 'if /usr/bin/plymouth --ping; then /usr/bin/plymouth quit && /usr/bin/plymouth --wait; fi'
TimeoutStartSec=30
''',
      units/'la-calma-display-mode.service':'''[Unit]
Description=Select physical radio display mode
After=systemd-udev-trigger.service
Before=lightdm.service la-calma-radio.service
[Service]
Type=oneshot
ExecStartPre=/usr/bin/udevadm settle --timeout=10
ExecStart=/usr/bin/python3 -I /usr/local/libexec/la-calma-display-mode.py
RemainAfterExit=yes
[Install]
WantedBy=graphical.target
''',
      units/'lightdm.service.d/40-la-calma-display.conf':'''[Unit]
Wants=la-calma-display-mode.service
After=la-calma-display-mode.service
[Service]
ExecCondition=/usr/bin/test ! -f /run/la-calma-touchscreen.json
''',
      units/'la-calma-radio.service':f'''[Unit]
Description=La Calma direct touchscreen GUI
Wants=la-calma-display-mode.service
Requires=user@{account.pw_uid}.service
After=la-calma-display-mode.service user@{account.pw_uid}.service
ConditionPathExists=/run/la-calma-touchscreen.json
StartLimitIntervalSec=120
StartLimitBurst=3
[Service]
Type=simple
User={user}
WorkingDirectory={base}
Environment=HOME={account.pw_dir}
Environment=XDG_RUNTIME_DIR=/run/user/{account.pw_uid}
Environment=DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/{account.pw_uid}/bus
ExecStart=/usr/bin/python3 {base}/native_gui.py
Restart=on-failure
RestartSec=5
TimeoutStopSec=40
KillMode=mixed
[Install]
WantedBy=graphical.target
'''}
    for path in files:
        if path.is_symlink():raise SystemExit('Unexpected configuration symlink: '+str(path))
        if path.exists() and path.read_text()!=files[path]:raise SystemExit('Existing installation differs: '+str(path))
    dest.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(base/'display_mode.py',dest);dest.chmod(0o644);os.chown(dest,0,0)
    for path,content in files.items():
        path.parent.mkdir(parents=True,exist_ok=True);path.write_text(content);path.chmod(0o644)
    subprocess.run(['systemctl','daemon-reload'],check=True)
    subprocess.run(['systemctl','enable','la-calma-display-mode.service','la-calma-radio.service'],check=True)
    print('Installed. Current desktop unchanged. Reboot to test automatic display selection.')

if __name__=='__main__':main()
