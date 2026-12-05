"""Explicit installation plan; no broad autoremove, shell interpolation or secrets."""
from dataclasses import dataclass
import argparse
import grp
import json
import os
from pathlib import Path
import platform
import pwd
import re
import shlex
import shutil
import subprocess
import tempfile

GUI_REF = 'd3b847a67fb7250625791e69b6f10ce2d3ea4916'
CLI_REF = '9f39cc35fdad9c58f8f55f5341a347a87eb0fb3f'
LIB_REF = '15d41d64b7a916efa958027939985cde297d7b90'
REDSEA_REF = 'b16943e17f6b954c87a70a35307691fc1bf5b735'
AUDIO_TARGET = 'alsa_output.usb-C-Media_Electronics_Inc._USB_Audio_Device-00.analog-stereo'
PACKAGES = '''git ca-certificates curl sudo openssh-server avahi-daemon dbus-user-session
network-manager wpasupplicant rfkill bluez bluez-firmware firmware-brcm80211 firmware-realtek
pipewire pipewire-bin pipewire-pulse wireplumber libspa-0.2-bluetooth rtkit alsa-utils
php8.4-cli php8.4-curl php8.4-mbstring php8.4-xml composer
python3 python3-gi python3-numpy python3-gpiozero python3-lgpio
python3-pyside6.qtcore python3-pyside6.qtgui python3-pyside6.qtqml
python3-pyside6.qtquick python3-pyside6.qtquickcontrols2
qml6-module-qtqml-workerscript qml6-module-qtquick qml6-module-qtquick-controls
qml6-module-qtquick-layouts qml6-module-qtquick-templates qml6-module-qtquick-window
qt6-svg-plugins qt6-wayland libqt6opengl6 libegl1 libgles2 libgbm1 libgl1-mesa-dri
fonts-dejavu-core fonts-noto-core fonts-noto-color-emoji
rtl-sdr welle.io ffmpeg sox usbutils
build-essential meson ninja-build pkg-config libliquid-dev libsndfile1-dev nlohmann-json3-dev
lightdm labwc pcmanfm-pi lxsession lxterminal pi-greeter wf-panel-pi kanshi
swaybg swayidle swaylock wlopm wlr-randr xwayland xauth xsettingsd
lxpolkit mate-polkit-bin polkitd pkexec gnome-keyring libpam-gnome-keyring
wfplug-menu wfplug-netman wfplug-bluetooth wfplug-volumepulse wfplug-clock wfplug-power
rpi-gui-nop brightnessctl gldriver-test autotouch desktop-file-utils
openbox chromium rpi-chromium-mods tigervnc-standalone-server tigervnc-tools xfonts-base
plymouth plymouth-themes'''.split()
# Removal is opt-in and limited to the applications reviewed on the working Pi.
REMOVE = '''firefox vlc vlc-bin vlc-l10n realvnc-vnc-server rpi-connect rpi-connect-lite
rpi-imager rpi-userguide rpd-wallpaper rpd-wallpaper-trixie
cups cups-browsed cups-client cups-core-drivers cups-daemon cups-filters
cups-filters-core-drivers cups-ipp-utils cups-pk-helper cups-ppdc cups-server-common
pi-printer-support printer-driver-escpr printer-driver-hpcups printer-driver-postscript-hp
python3-cups python3-cupshelpers system-config-printer-common system-config-printer-udev
nfs-common rpcbind flatpak cloud-init rpi-cloud-init-mods'''.split()
MARKER = '# Managed by La Calma installer v1\n'

@dataclass(frozen=True)
class Settings:
    user: str
    home: Path
    uid: int
    projects: Path
    gui_ref: str = GUI_REF
    audio_target: str = AUDIO_TARGET
    usb_bluetooth: bool = False
    remove_unused: bool = False

    @property
    def gui(self):return self.projects/'radio-gui'

    def validate(self):
        if not re.fullmatch(r'[a-z_][a-z0-9_-]*', self.user) or self.user=='root' or self.uid<=0:
            raise ValueError('Run from a normal, existing radio account.')
        for path in (self.home,self.projects):
            if not path.is_absolute() or not re.fullmatch(r'/[A-Za-z0-9_./-]+',str(path)) or '..' in path.parts:
                raise ValueError('Home/project paths must be absolute, with no spaces or special characters.')
        if not re.fullmatch(r'[0-9a-f]{40}',self.gui_ref):
            raise ValueError('--gui-ref must be a full 40-character commit ID.')
        if not re.fullmatch(r'[A-Za-z0-9_.:-]+',self.audio_target):
            raise ValueError('--audio-target must be a PipeWire node name, not a numeric ID.')


def mono_unit(target):
    capture=dict(**{'node.name':'radio_mono','node.description':'Radio Mono','media.class':'Audio/Sink',
                    'audio.channels':1,'audio.position':['MONO'],'priority.session':2000})
    playback={'audio.channels':1,'audio.position':['FL'],'stream.dont-remix':True,
              'target.object':target,'node.passive':True,'node.dont-fallback':True}
    compact=lambda x:json.dumps(x,separators=(',',':'))
    return MARKER+f'''[Unit]
Description=Mono audio output for the radio speaker
Requires=pipewire.service
After=pipewire.service wireplumber.service
PartOf=pipewire.service
StartLimitIntervalSec=120
StartLimitBurst=12
[Service]
Type=simple
ExecStartPre=/usr/bin/python3 /usr/local/libexec/la-calma-wait-audio.py {target}
ExecStart=/usr/bin/pw-loopback --name=radio_mono --channels=1 --channel-map=MONO --capture-props='{compact(capture)}' --playback-props='{compact(playback)}'
Restart=always
RestartSec=5
TimeoutStartSec=70
[Install]
WantedBy=default.target pipewire.service
'''

WAIT_AUDIO = '''#!/usr/bin/python3
# Managed by La Calma installer v1
"""Wait for the selected hardware sink; never choose a fallback."""
import json,subprocess,sys,time
end=time.monotonic()+60
while time.monotonic()<end:
    try:
        result=subprocess.run(['pw-dump'],capture_output=True,timeout=3,check=True)
        nodes=json.loads(result.stdout)
        if any(n.get('info',{}).get('props',{}).get('node.name')==sys.argv[1] and
               n.get('info',{}).get('props',{}).get('media.class')=='Audio/Sink' for n in nodes):
            if len(sys.argv)>2 and sys.argv[2]=='--set-default':
                node=next(n for n in nodes if n.get('info',{}).get('props',{}).get('node.name')==sys.argv[1] and n.get('info',{}).get('props',{}).get('media.class')=='Audio/Sink')
                subprocess.run(['wpctl','set-default',str(node['id'])],check=True,timeout=3)
            raise SystemExit(0)
    except (OSError,ValueError,subprocess.SubprocessError):pass
    time.sleep(1)
print('Selected USB audio sink unavailable: '+sys.argv[1],file=sys.stderr)
raise SystemExit(1)
'''


def wifi_rule(user):
    return MARKER+'''polkit.addRule(function(action, subject) {
    if (subject.user !== '''+json.dumps(user)+''') return;
    var allowed = [
        "org.freedesktop.NetworkManager.wifi.scan",
        "org.freedesktop.NetworkManager.enable-disable-wifi",
        "org.freedesktop.NetworkManager.network-control",
        "org.freedesktop.NetworkManager.settings.modify.own"
    ];
    if (allowed.indexOf(action.id) !== -1) return polkit.Result.YES;
});
'''

BACKLIGHT = 'ACTION=="add", SUBSYSTEM=="backlight", KERNEL=="panel_backlight@1", DEVPATH=="/devices/platform/panel_backlight@1/backlight/panel_backlight@1", DRIVERS=="pwm-backlight", RUN+="/bin/chgrp video /sys%p/bl_power", RUN+="/bin/chmod 0660 /sys%p/bl_power"\n'
SDR_RULE = '''SUBSYSTEM=="usb", ATTR{idVendor}=="0bda", ATTR{idProduct}=="2838", GROUP="plugdev", MODE="0660"
SUBSYSTEM=="usb", ATTR{idVendor}=="0bda", ATTR{idProduct}=="2832", GROUP="plugdev", MODE="0660"
'''


BLUETOOTH_ON = """#!/usr/bin/python3
# Managed by La Calma installer v1
import shutil,subprocess,time
rfkill=shutil.which('rfkill')
if not rfkill:raise SystemExit('rfkill unavailable')
subprocess.run([rfkill,'unblock','bluetooth'],check=True,timeout=5)
for _ in range(20):
    p=subprocess.run(['/usr/bin/bluetoothctl','power','on'],capture_output=True,timeout=5)
    if p.returncode==0:raise SystemExit(0)
    time.sleep(1)
raise SystemExit('Bluetooth did not become ready; inspect rfkill list and bluetooth.service')
"""


def boot_config(text,usb_bluetooth=False):
    """Append overrides under [all]; do not modify Wi-Fi, SSH or unrelated overlays."""
    if MARKER in text:
        saved=text.split(MARKER,1)[1]
        if ('dtoverlay=disable-bt' in saved) != usb_bluetooth:
            raise ValueError('Installer Bluetooth boot setting differs; review manually.')
        if 'display_auto_detect=1' not in saved or 'disable_fw_kms_setup=1' not in saved:
            raise ValueError('Installer boot block differs; review manually.')
        return text
    additions=[]
    if not re.search(r'^\s*dtoverlay=vc4-kms-v3d(?:,.*)?\s*$',text,re.M):
        if re.search(r'^\s*dtoverlay=vc4-fkms',text,re.M):
            raise ValueError('Conflicting fake-KMS overlay; review boot configuration manually.')
        additions.append('dtoverlay=vc4-kms-v3d')
    # Deliberately append global settings to avoid matching a conditional section.
    block='[all]\n'+MARKER+'display_auto_detect=1\ndisable_fw_kms_setup=1\n'
    if additions:block+='\n'.join(additions)+'\n'
    if usb_bluetooth:block+='dtoverlay=disable-bt\n'
    if block in text:return text
    if MARKER in text:raise ValueError('Installer boot settings differ; review manually before changing options.')
    return text.rstrip()+'\n\n'+block


def removal_candidates(installed):
    return sorted(set(REMOVE)&set(installed))


def check_install_simulation(output):
    forbidden=set(REMOVE)|{'rpd-common','rpd-wayland-core','rpd-x-core'}
    added={line.split()[1].split(':')[0] for line in output.splitlines() if line.startswith('Inst ')}
    if added & forbidden:
        raise RuntimeError('Dependency plan would reinstall excluded packages: '+', '.join(sorted(added & forbidden)))
    if any(line.startswith(('Remv ','Purg ')) for line in output.splitlines()):
        raise RuntimeError('Package installation would remove existing packages; inspect the plan manually.')


def check_removal_simulation(output,allowed):
    """Abort if APT would remove any package beyond the explicit reviewed list."""
    removed={line.split()[1].split(':')[0] for line in output.splitlines()
             if line.startswith(('Remv ','Purg ')) and len(line.split())>=2}
    extra=removed-set(allowed)
    if extra:raise RuntimeError('APT proposed additional removals; nothing purged: '+', '.join(sorted(extra)))


class Installer:
    def __init__(self,settings,source,apply=False):
        self.s=settings;self.source=Path(source);self.apply=apply
        self.s.validate()

    def run(self,args,*,cwd=None,capture=False):
        args=[str(a) for a in args]
        print(('$ '+('cd '+shlex.quote(str(cwd))+' && ' if cwd else '')+shlex.join(args)),flush=True)
        if self.apply:
            return subprocess.run(args,cwd=cwd,check=True,text=True,capture_output=capture)
        return None

    def write(self,path,content,*,root=False,mode=0o644,create_only=False):
        path=Path(path)
        if not self.apply:
            print(f'WRITE {path} (mode {mode:04o}, '+('create only' if create_only else 'preserve conflicts')+')')
            return
        if root:
            # Refuse symlink components, including dangling links, before privileged install.
            for ancestor in (path,*path.parents):
                if subprocess.run(['sudo','test','-L',str(ancestor)]).returncode==0:
                    raise RuntimeError('Refusing configuration symlink: '+str(ancestor))
            exists=subprocess.run(['sudo','test','-e',str(path)]).returncode==0
        else:
            if path.is_symlink():raise RuntimeError('Refusing configuration symlink: '+str(path))
            exists=path.exists()
        if exists:
            if create_only:return
            old=self.run(['sudo','cat',path],capture=True).stdout if root else path.read_text()
            if old==content:return
            if not old.startswith(MARKER):raise RuntimeError('Existing configuration differs; review manually: '+str(path))
        if root:
            with tempfile.TemporaryDirectory(prefix='radio-install-') as d:
                candidate=Path(d)/'content';candidate.write_text(content)
                self.run(['sudo','install','-D','-o','root','-g','root','-m',f'{mode:04o}',candidate,path])
        else:
            path.parent.mkdir(parents=True,exist_ok=True)
            fd,tmp=tempfile.mkstemp(prefix='.radio-install-',dir=path.parent)
            try:
                with os.fdopen(fd,'w') as stream:stream.write(content)
                os.chmod(tmp,mode);os.replace(tmp,path)
            finally:
                if os.path.exists(tmp):os.unlink(tmp)

    def preflight(self):
        if not self.apply:return
        if os.getuid()==0 or pwd.getpwuid(os.getuid()).pw_name!=self.s.user:
            raise RuntimeError('Run as the selected normal user, without sudo; installer uses sudo where needed.')
        osrelease=Path('/etc/os-release').read_text()
        if 'VERSION_CODENAME=trixie' not in osrelease or platform.machine() not in ('aarch64','arm64'):
            raise RuntimeError('Requires Raspberry Pi OS 64-bit Trixie.')
        model=Path('/proc/device-tree/model')
        if not model.exists() or 'Raspberry Pi 5' not in model.read_text():
            raise RuntimeError('This installer targets Raspberry Pi 5 with Touch Display 2.')
        if not Path('/boot/firmware/config.txt').is_file():raise RuntimeError('Raspberry Pi boot configuration missing.')
        for name in ('sudo','git'):
            if not shutil.which(name):raise RuntimeError('Install prerequisites first: sudo apt-get install git sudo')
        if subprocess.run(['systemctl','is-active','--quiet','la-calma-radio.service']).returncode==0:
            raise RuntimeError('A working radio service is running. Use plan mode here; apply on a fresh SD card.')
        self.run(['sudo','-v'])

    def packages(self):
        self.run(['sudo','apt-get','update'])
        if self.apply:
            for package in PACKAGES:
                subprocess.run(['apt-cache','show',package],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        if self.apply:
            simulated=self.run(['apt-get','--simulate','install','--no-install-recommends',*PACKAGES],capture=True)
            check_install_simulation(simulated.stdout)
        self.run(['sudo','apt-get','install','--no-install-recommends',*PACKAGES])
        # Explicit installs mark dynamically loaded desktop components as manual.
        if self.s.remove_unused:
            if self.apply:
                result=subprocess.run(['dpkg-query','-W','-f=${db:Status-Abbrev}\t${binary:Package}\n'],check=True,capture_output=True,text=True)
                installed=[line.split('\t')[1].split(':')[0] for line in result.stdout.splitlines() if line.startswith('ii ')]
                allowed=removal_candidates(installed)
                if allowed:
                    simulation=self.run(['apt-get','--simulate','purge','--no-auto-remove',*allowed],capture=True)
                    check_removal_simulation(simulation.stdout,allowed)
                    self.run(['sudo','apt-get','purge','--no-auto-remove',*allowed])
            else:
                print('OPTIONAL PURGE: installed members of '+', '.join(REMOVE))
                print('APT simulation must contain no additional removals. Never run autoremove.')

    def checkout(self,url,path,revision):
        path=Path(path)
        if self.apply:
            if path.exists():
                if not (path/'.git').is_dir():raise RuntimeError('Existing non-Git directory: '+str(path))
                head=subprocess.check_output(['git','-C',str(path),'rev-parse','HEAD'],text=True).strip()
                dirty=subprocess.check_output(['git','-C',str(path),'status','--porcelain','--untracked-files=no'],text=True)
                if head!=revision or dirty:raise RuntimeError('Existing checkout differs; no reset performed: '+str(path))
                return
            path.parent.mkdir(parents=True,exist_ok=True)
        self.run(['git','clone','--no-checkout',url,path])
        self.run(['git','checkout','--detach',revision],cwd=path)
        if self.apply:
            actual=subprocess.check_output(['git','-C',str(path),'rev-parse','HEAD'],text=True).strip()
            if actual!=revision:raise RuntimeError('Checkout revision mismatch.')

    def sources(self):
        for name,revision in [('radio-gui',self.s.gui_ref),('radio-cli',CLI_REF),('radio-lib',LIB_REF)]:
            self.checkout('https://github.com/dverkauf/'+name+'.git',self.s.projects/name,revision)
        for name in ('radio-lib','radio-cli','radio-gui'):
            path=self.s.projects/name
            if self.apply and not (path/'composer.lock').is_file():raise RuntimeError('Composer lock missing: '+str(path))
            self.run(['composer','install','--no-dev','--prefer-dist','--no-interaction','--no-scripts','--no-plugins'],cwd=path)
            self.run(['composer','check-platform-reqs','--no-dev'],cwd=path)
        redsea=self.s.projects/'tools/redsea-radio'
        self.checkout('https://github.com/windytan/redsea.git',redsea,REDSEA_REF)
        build=redsea/'build-radio-install'
        if not self.apply or not (build/'build.ninja').exists():
            self.run(['meson','setup',build,'--buildtype=release','--prefix=/usr/local','-Dbuild_tests=false'],cwd=redsea)
        self.run(['meson','compile','-C',build,'-j','2'])
        # Install only the built executable; no root execution of build-system scripts.
        self.run(['sudo','install','-m','0755',build/'redsea','/usr/local/bin/redsea'])

    def desktop(self):
        # Private config paths avoid replacing distribution-owned labwc files or
        # depending on the removed Raspberry Pi desktop metapackages/wrappers.
        self.write('/usr/share/wayland-sessions/la-calma.desktop',MARKER+"""[Desktop Entry]
Name=La Calma Desktop
Comment=Physical desktop when an external display is connected
Exec=/usr/bin/labwc -C /etc/la-calma/labwc
Type=Application
DesktopNames=labwc;wlroots
""",root=True)
        self.write('/etc/la-calma/labwc/autostart',MARKER+"""/usr/bin/pcmanfm --desktop &
/usr/bin/wf-panel-pi &
/usr/bin/kanshi &
/usr/bin/lxsession-xdg-autostart
""",root=True)
        rc='<?xml version="1.0"?>\n<openbox_config>\n  <keyboard>\n    <keybind key="W-Return"><action name="Execute" command="lxterminal" /></keybind>\n    <keybind key="W-e"><action name="Execute" command="pcmanfm" /></keybind>\n    <keybind key="A-F4"><action name="Close" /></keybind>\n    <keybind key="A-Tab"><action name="NextWindow" /></keybind>\n  </keyboard>\n  <mouse><context name="Root"><mousebind button="Right" action="Press"><action name="ShowMenu" menu="root-menu" /></mousebind></context></mouse>\n</openbox_config>\n'
        self.write('/etc/la-calma/labwc/rc.xml',rc,root=True)
        self.write('/etc/la-calma/labwc/menu.xml',"""<openbox_menu>
  <menu id="root-menu">
    <item label="Terminal"><action name="Execute" command="lxterminal" /></item>
    <item label="Browser"><action name="Execute" command="chromium" /></item>
    <item label="Files"><action name="Execute" command="pcmanfm" /></item>
    <item label="Log out"><action name="Exit" /></item>
  </menu>
</openbox_menu>
""",root=True)
        self.write('/etc/la-calma/greeter/rc.xml',rc,root=True)
        self.write('/etc/la-calma/greeter/autostart',MARKER+'/usr/sbin/pi-greeter &\n',root=True)
        self.write('/usr/share/xgreeters/la-calma.desktop',MARKER+"""[Desktop Entry]
Name=La Calma Wayland greeter
Exec=/usr/bin/labwc -C /etc/la-calma/greeter
Type=Application
X-LightDM-Session-Type=wayland
""",root=True)
        self.write('/etc/lightdm/lightdm.conf.d/60-la-calma-session.conf',MARKER+f"""[Seat:*]
user-session=la-calma
autologin-user={self.s.user}
autologin-session=la-calma
greeter-session=la-calma
""",root=True)

    def configure(self):
        for group in ('audio','video','render','input','gpio','plugdev','netdev'):
            if self.apply:
                try:grp.getgrnam(group)
                except KeyError:self.run(['sudo','groupadd','--system',group])
            self.run(['sudo','usermod','-aG',group,self.s.user])
        self.run(['sudo','loginctl','enable-linger',self.s.user])
        self.desktop()
        self.run(['sudo','/usr/bin/python3',self.s.gui/'install_power_controls.py',self.s.user])
        self.run(['sudo','env','SUDO_USER='+self.s.user,'/usr/bin/python3',self.s.gui/'install_display_mode.py'])
        self.write('/usr/local/libexec/la-calma-bluetooth-on.py',BLUETOOTH_ON,root=True)
        self.write('/etc/systemd/system/la-calma-bluetooth.service',MARKER+"""[Unit]
Description=Power on the radio Bluetooth adapter
Wants=bluetooth.service
After=bluetooth.service systemd-rfkill.service
[Service]
Type=oneshot
ExecStart=/usr/bin/python3 /usr/local/libexec/la-calma-bluetooth-on.py
TimeoutStartSec=130
RemainAfterExit=yes
[Install]
WantedBy=multi-user.target
""",root=True)
        self.write('/etc/polkit-1/rules.d/49-la-calma-wifi.rules' ,wifi_rule(self.s.user),root=True)
        self.write('/etc/udev/rules.d/99-la-calma-pwm-backlight.rules',MARKER+BACKLIGHT,root=True)
        self.write('/etc/udev/rules.d/99-la-calma-rtl-sdr.rules',MARKER+SDR_RULE,root=True)
        self.write('/etc/modprobe.d/la-calma-sdr.conf',MARKER+'blacklist dvb_usb_rtl28xxu\n',root=True)
        self.write('/usr/local/libexec/la-calma-wait-audio.py',WAIT_AUDIO,root=True)
        unit=self.s.home/'.config/systemd/user/radio-mono.service'
        self.write(unit,mono_unit(self.s.audio_target))
        # Do not overwrite any existing presets, locations, secrets or LED preferences.
        config=dict(playback=dict(target='radio_mono',volume=.1,sample_rate=48000),
                    tools=dict(rtl_power='rtl_power',rtl_fm='rtl_fm',redsea='redsea'))
        self.write(self.s.home/'.radio/config.json',json.dumps(config,indent=2)+'\n',mode=0o600,create_only=True)
        self.write(self.s.home/'.config/wireplumber/wireplumber.conf.d/90-la-calma-seat.conf',MARKER+'''wireplumber.profiles = {
  main = {
    monitor.bluez.seat-monitoring = disabled
  }
}
''')
        # Mono output is also the default for browser and incoming Bluetooth audio.
        self.write(self.s.home/'.config/systemd/user/la-calma-audio-default.service',MARKER+"""[Unit]
Description=Select Radio Mono as default audio output
Requires=radio-mono.service
After=radio-mono.service wireplumber.service
PartOf=radio-mono.service
[Service]
Type=oneshot
ExecStart=/usr/bin/python3 /usr/local/libexec/la-calma-wait-audio.py radio_mono --set-default
TimeoutStartSec=70
[Install]
WantedBy=radio-mono.service
""")
        boot=Path('/boot/firmware/config.txt')
        if self.apply:
            old=boot.read_text();new=boot_config(old,self.s.usb_bluetooth)
            if new!=old:
                # Preserve the original boot config once, including all existing overlays.
                backup=boot.with_name('config.txt.before-la-calma')
                if not backup.exists():self.run(['sudo','cp','--no-clobber',boot,backup])
                with tempfile.TemporaryDirectory() as d:
                    p=Path(d)/'config';p.write_text(new)
                    self.run(['sudo','install','-m','0644',p,boot])
        else:print('BOOT: ensure full KMS and DSI autodetection; '+('disable onboard Bluetooth' if self.s.usb_bluetooth else 'preserve onboard Bluetooth'))
        self.run(['sudo','systemctl','daemon-reload'])
        for unit in ('ssh.service','avahi-daemon.service','NetworkManager.service','bluetooth.service','la-calma-bluetooth.service','lightdm.service'):
            self.run(['sudo','systemctl','enable',unit])
        self.run(['sudo','systemctl','set-default','graphical.target'])
        # Offline enablement avoids starting audio/GUI on stale group memberships before reboot.
        self.run(['systemctl','--user','daemon-reload'])
        self.run(['systemctl','--user','enable','pipewire.socket','pipewire-pulse.socket','wireplumber.service','radio-mono.service','la-calma-audio-default.service'])
        self.run(['systemctl','--user','mask','filter-chain.service'])
        self.run(['sudo','systemctl','mask','serial-getty@ttyAMA10.service'])
        for unit in ('wayvnc-control.service','wayvnc.service'):
            if not self.apply or subprocess.run(['systemctl','cat',unit],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0:
                self.run(['sudo','systemctl','disable',unit])
        self.run(['sudo','udevadm','control','--reload-rules'])
        self.run(['sudo','apt-get','check'])

    def install(self):
        self.preflight();self.packages();self.sources();self.configure()
        print('\nInstallation staged. Reboot manually when ready. No GUI/network restart was requested.')
        print('After reboot: test FM/DAB/Internet, Wi-Fi, mono audio, standby/wake and LED.')
        print('VNC is on demand: '+str(self.s.gui/'start_desktop_vnc')+' (set its password interactively).')
        print('The installer does not restore presets, passwords or Bluetooth pairings.')


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--check-packages',action='store_true',help='Only simulate dependency installation with the local APT index')
    p.add_argument('--apply',action='store_true',help='Execute; otherwise print the plan without changing files or packages')
    p.add_argument('--gui-ref',default=GUI_REF,help='Exact full radio-gui commit (default: audited source checkpoint)')
    p.add_argument('--projects-dir',type=Path)
    p.add_argument('--audio-target',default=AUDIO_TARGET,help='Stable hardware Audio/Sink node.name for mono FL output')
    p.add_argument('--usb-bluetooth',action='store_true',help='Disable onboard Bluetooth; retain external USB adapter')
    p.add_argument('--remove-unused',action='store_true',help='Opt-in reviewed package purge; abort on extra dependency removals')
    args=p.parse_args(argv)
    if args.check_packages:
        result=subprocess.run(['apt-get','--simulate','install','--no-install-recommends',*PACKAGES],capture_output=True,text=True)
        print(result.stdout);print(result.stderr)
        if result.returncode:return result.returncode
        try:check_install_simulation(result.stdout)
        except RuntimeError as error:print(error);return 1
        return 0
    account=pwd.getpwuid(os.getuid())
    settings=Settings(account.pw_name,Path(account.pw_dir),account.pw_uid,
                      args.projects_dir or Path(account.pw_dir)/'projects',args.gui_ref,args.audio_target,
                      args.usb_bluetooth,args.remove_unused)
    try:
        Installer(settings,Path(__file__).resolve().parents[1],args.apply).install()
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as error:
        print('INSTALLATION STOPPED: '+str(error));return 1
    return 0
