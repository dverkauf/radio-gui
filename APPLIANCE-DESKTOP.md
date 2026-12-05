# Touchscreen boot, independent VNC desktop and command terminal

## Install and qualify

Keep an SSH session open. Run the tests before enabling boot selection:

```sh
/usr/bin/python3 -X faulthandler -m unittest -v test_display_mode test_terminal_shell test_terminal_bridge
/usr/bin/python3 -X faulthandler -m unittest discover -v
git diff --check
sudo apt-get install tigervnc-standalone-server tigervnc-tools
./setup_display_mode
```

The installer leaves the current desktop running. It adds two system services
and one LightDM drop-in, and installs a root-owned copy of the display detector.
The GUI and shells always run as the installing normal user. No new sudoers rule
is installed. `start_gui` and `stop_gui` use sudo systemctl for the installed native
service while in touchscreen mode; they may ask for the user's password.

At the next boot, a stable inventory with exactly one connected DSI panel and
a direct touchscreen input selects EGLFS on that panel's DRM card. HDMI displays
on other DRM cards are considered. Writeback connectors are ignored. An unknown
physical connector, multiple displays, no panel, or missing touch input chooses
the normal LightDM desktop. Detection waits up to eight seconds for enumeration.
This is a boot decision, not a hotplug switch. Reboot after changing displays.

The direct GUI rotates 90 degrees for this radio's mounted display, has no timeout,
and is supervised by `la-calma-radio.service`. It requires the normal user manager
so PipeWire, WirePlumber and radio-mono can start without a desktop login. It does
not modify their routing or restart policies. GUI failures have bounded retries;
use SSH for diagnostics and recovery rather than assuming a desktop appeared.

```sh
sudo reboot
# Reconnect through SSH:
systemctl status la-calma-display-mode.service la-calma-radio.service lightdm.service --no-pager -l
cat /run/la-calma-touchscreen.json
journalctl -b -u la-calma-radio.service --no-pager -n 80
```

Expected with only the touchscreen: native radio active, LightDM skipped. Test
playback and standby/wake; then test a boot with HDMI attached (desktop mode).
Physical acceptance is required; local simulated detection is not hardware proof.

To restore desktop boot and the current physical desktop:

```sh
./restore_desktop_boot
```

This stops/disables the two new services and removes only our LightDM drop-in
and runtime marker. Existing desktop and boot target settings remain in place.
The root-owned detector and disabled unit files remain for inspection/reinstall.

## Independent remote desktop

```sh
./start_desktop_vnc
./stop_desktop_vnc
```

First startup asks for a VNC password. TigerVNC's VncAuth uses only the first eight
characters; this server listens on loopback and requires an SSH tunnel. From the
laptop, leave this running:

```sh
ssh -N -L 5902:localhost:5902 dverkauf@radio
```

Connect TigerVNC Viewer to `localhost:5902` (or `localhost::5902` for explicit-port
syntax). This is display :2, initially 1680x1050 at 24-bit colour. It does not mirror
the touchscreen, start LightDM, stop the radio or own the physical display.
It starts Openbox and Chromium with a dedicated profile under
`~/.local/share/radio-gui/remote-browser`. Browser settings and logins persist.
The desktop runs only on demand as a transient user service, survives closing
SSH/VNC, and ends with stop_desktop_vnc or reboot. Stop the radio playback before
playing browser audio to avoid mixing sources. Audio plays on the Pi; VNC does
not stream audio to the laptop. Protected media availability is unqualified.
The old start_gui_vnc still means radio GUI on the physical Wayland desktop and
is only usable when that desktop is running.

Diagnostics: `journalctl --user -u la-calma-remote-desktop.service --no-pager -n 80`.
No desktop file manager/panel is automatically started; Chromium provides the
browser use case, and Openbox's right-click menu exposes its normal commands.

## Touch terminal

Logo menu -> Terminal opens a new normal-user Bash shell on a private PTY.
Use the existing multilingual keyboard, Enter/Done, Tab, arrows, Ctrl+C and Ctrl+D.
The command field is sent to the PTY on Enter or a control-key action. Output is a
plain-text transcript capped at 64 KiB. No shell is started by merely loading the
GUI or in normal offscreen mode. Terminal text is not written to GUI logs, and
this shell's history file is disabled. Password prompts that disable PTY echo
switch the input field to masked mode. Closing the pane clears input and ends
the shell; ordinary child jobs are signalled with its process group. The terminal
has the normal account's permissions and can run sudo through its PTY.

This is a command-oriented terminal, not a full VT100 screen emulator: use SSH
for vim, top, ncurses applications and precise cursor/colour rendering. Ctrl+C
cancels a partial command already submitted with Tab as well as running commands.
