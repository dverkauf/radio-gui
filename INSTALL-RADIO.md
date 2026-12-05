# Install the Radio on a replacement SD card

Target: Raspberry Pi 5, Touch Display 2, Raspberry Pi OS Lite 64-bit Trixie,
USB RTL-SDR receiver, USB audio adapter and optional USB Bluetooth adapter.
This is a candidate installer: its logic is tested offline, but a full fresh-card
installation and the physical HDMI desktop still require qualification.
Keep the working SD card intact until those checks pass.

## Prepare the OS

Flash Raspberry Pi OS Lite 64-bit Trixie with Raspberry Pi Imager. Set the normal
user, hostname, locale/keyboard, Wi-Fi country/connection and SSH in Imager.
Boot and verify SSH/network access before installation. The installer does not
write network credentials or change your hostname or keyboard layout.
Log in by SSH as that ordinary account. Do not run the installer itself as root.

The official Raspberry Pi and Debian package repositories must be enabled.
If the GitHub repositories are private, configure your account's Git access
first. No token is collected or embedded by the installer.

## Get and inspect the source

Once this installer is committed and pushed to radio-gui:

```sh
sudo apt-get update
sudo apt-get install git sudo
git clone https://github.com/dverkauf/radio-gui.git ~/projects/radio-gui
cd ~/projects/radio-gui
gui_ref=$(git rev-parse HEAD)
/usr/bin/python3 install_radio.py --gui-ref "$gui_ref" > /tmp/radio-install-plan.txt
cat /tmp/radio-install-plan.txt
/usr/bin/python3 install_radio.py --check-packages
```

Plan mode changes no files/packages and opens no network connection. The separate
check-packages command simulates APT using the existing package index. It must not
propose removing any packages or installing excluded desktop/printing/cloud
metapackages. A failed check is a reason to revise the package list, not to bypass it.
Apply also updates the APT index and repeats the dependency simulation.

## Install

For the original C-Media/Unitek USB adapter, the default hardware sink name is:

```
alsa_output.usb-C-Media_Electronics_Inc._USB_Audio_Device-00.analog-stereo
```

For another adapter, pass its stable PipeWire Audio/Sink node.name using
`--audio-target`. Numeric PipeWire IDs are not stable. The route is intentionally
mono to the physical left channel (FL), matching the radio's single speaker.

```sh
/usr/bin/python3 install_radio.py --gui-ref "$gui_ref" --usb-bluetooth --remove-unused --apply
```

Use --usb-bluetooth only when using an external adapter: it appends disable-bt
for the onboard Bluetooth controller. Without it, onboard Bluetooth is preserved.
The installer unblocks Bluetooth at boot and powers the adapter on; it does not
make it discoverable or silently approve new devices. Pair trusted devices
interactively using bluetoothctl after installation.

`--remove-unused` opts into the reviewed application purge list. On Lite most
are absent. The installer simulates removal and aborts if APT adds any package
outside that list. It never uses autoremove. Software needed by the minimal
physical desktop is explicitly installed, so it remains manually marked.

APT/dpkg package scripts can start their services during installation. The
installer does not explicitly restart networking, start the radio GUI, or reboot.
It enables the new services for the next boot. It refuses --apply while a working
la-calma-radio service is active. Use this installer on the replacement card;
use only plan/check/test modes on the existing radio.

Existing Git checkouts must already match the selected revisions and have no
tracked changes. They are never reset or pulled over local edits. Existing
unrelated configuration is preserved: a conflict stops installation and must be
reviewed manually. The installation is not an all-or-nothing transaction; an
error may leave packages installed. Correct the reported problem before rerunning.

The default GUI revision is the audited d3b847a checkpoint. Pass --gui-ref with
the checkout's full commit as shown above to install a later committed installer
release. CLI is pinned to 9f39cc35fdad9c58f8f55f5341a347a87eb0fb3f, radio-lib to
15d41d64b7a916efa958027939985cde297d7b90, and redsea to
b16943e17f6b954c87a70a35307691fc1bf5b735. Composer installs each repository's
lock file with no dev packages; there is no composer update. The separate library
checkout preserves source provenance; the GUI/CLI load their own vendor trees.
The packaged welle-cli is used for DAB, not the historical patched DAB build.

## Configuration and services

- Root-owned power helper and restricted per-user sudo commands.
- DSI/touch-only detection selects EGLFS, rotation90; otherwise LightDM starts.
- Plymouth releases DRM before the native GUI starts.
- A small physical labwc desktop uses private /etc/la-calma configuration paths,
  file manager, panel, terminal and browser. It does not depend on rpd-common,
  rpd-wayland-core or the previously repaired wrapper scripts.
- Physical desktop autologin is configured for the chosen account. Win+Return
  opens its terminal; Win+E opens the file manager; right-click opens its menu.
- Independent TigerVNC remains on demand at1680x1050, port5902. It requires its own
  password on first start. It uses direct VncAuth access, matching the current Pi;
  use on a trusted LAN or through your VPN/tunnel, not a public forwarded port.
- The user lingers, runs PipeWire/WirePlumber, and owns the virtual radio_mono sink.
  A bounded startup wait handles USB enumeration; an extra user unit selects
  radio_mono as the default output for the VNC browser and Bluetooth audio.
- USB RTL-SDR permissions are scoped to Realtek2832/2838 vendor/product IDs.
  The DVB driver is blacklisted for this dedicated SDR receiver; reboot applies it.
- GPIO17/27/22 use the common-anode RGB LED wiring and separate470-ohm resistors.
- Wi-Fi policy grants only the same four NetworkManager actions to the radio user.
- Filter-chain is user-masked; WayVNC and debug-UART login are disabled/masked.
- RTKit is installed for audio scheduling. No rfkill default_state=0 is copied.

A minimal ~/.radio/config.json is created only when absent. Existing presets,
feeds, progress, reception locations, LED settings and credentials are not changed.
A fresh card starts without those personal data. Restore a separately retained
~/.radio directory if wanted, with ownership belonging to the normal user. Wi-Fi,
Bluetooth pairings and VNC credentials need separate setup; they are not in GitHub.
No automatic station playback occurs. LED mode restores only if preferences exist.

The custom La Calma boot splash graphic is not reproduced by this version;
standard Plymouth is installed. Other hardware/OS versions are outside this scope.

## Qualification after installation

Reboot manually, then check:

```sh
systemctl status la-calma-radio.service --no-pager -l
systemctl --user status radio-mono.service la-calma-audio-default.service --no-pager -l
wpctl status
nmcli -f DEVICE,TYPE,STATE device status
cd ~/projects/radio-gui
/usr/bin/python3 main.py --diagnose
./start_desktop_vnc
```

Verify native touch and rotation, mono sound on FL, FM scan/RDS/save/playback,
DAB location/scan/save/playback, Internet titles, podcasts, Wi-Fi scan/connect,
terminal input, LED Apply/Off/restart restore, standby/wake and shutdown.
Verify that VNC on hostname::5902 opens an independent browser desktop while
native touch continues working. Verify Bluetooth music routing after pairing.
Boot with HDMI attached to test the physical desktop fallback and greeter.
Use a temporary data directory for automated playback tests; never scan hardware
or change networking as part of the installer test suite.

Installer unit tests on the existing Pi are read-only with respect to the OS:

```sh
/usr/bin/python3 -m unittest -v test_radio_installer
```

## Technical references

WirePlumber's dedicated/headless audio account configuration is documented at:
https://pipewire.pages.freedesktop.org/wireplumber/daemon/configuration/bluetooth.html
The installer uses its monitor.bluez.seat-monitoring setting for the lingering
radio account. This has not yet been physically qualified on a fresh card.
