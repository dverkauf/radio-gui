# Settings and WLAN / Wi-Fi

Tap the La Calma logo → Settings. The first settings pane manages Wi-Fi through
NetworkManager, the same system service used by Raspberry Pi OS. It is independent
of the PHP audio worker and does not read or change ~/.radio.

## Connect

1. Choose a Wi-Fi adapter if more than one is present; wlan0 is preferred initially.
2. Tap Scan networks. Signal, security type and access-point address are shown.
3. Select a network. For a new personal network, enter its password with the existing
   EN/DE/ES/Hebrew/Greek keyboard. Password is masked unless Show password is checked.
4. Tap Done on the keyboard, then Connect. Review the network name and confirm.
5. The status shows association, IPv4 address, and NetworkManager's system-wide
   Internet assessment. This last value can describe another active interface,
   such as Ethernet; it is not a dedicated Internet test of the selected Wi-Fi.

Leave the password blank to reuse a matching saved NetworkManager profile. A new
password creates a separate, initially memory-only profile; existing profiles are
not overwritten. On successful activation, the new profile is saved through
NetworkManager with autoconnect enabled and restricted to the normal radio user.
The user's session must be available for such a profile to autoconnect. Saved
connections may already have custom settings; reuse leaves those intact.

If activation fails, the worker attempts to delete only the new profile it created.
It does not promise automatic return to the old network. On save failure it reports
that the connection works but was not saved. Repeated successful password-based
connections can create extra profiles; this pane does not remove older profiles.

## Remote use

Switching Wi-Fi can disconnect SSH/VNC and interrupt Internet radio/podcasts. The
confirmation explains this before activation. For the first test, use the physical
touchscreen or keep Ethernet connected. Managed start_gui/start_gui_vnc survives an
SSH disconnect, so the local GUI remains available. FM/DAB playback is not stopped
by opening, scanning or connecting in Settings, though Wi-Fi traffic may affect RF
reception on some physical setups. No new receiver or audio process is started.

Standby/shutdown is blocked while the Wi-Fi worker is busy. The pane prevents a
new connection on an adapter currently acting as a hotspot. It has no disconnect,
radio-off, forget-network or global-network-disable control. Enable Wi-Fi is an
explicit action and applies to NetworkManager's Wi-Fi radio setting globally.

## Dependencies and permissions

Use /usr/bin/python3, python3-gi (Gio/GLib), the system D-Bus and NetworkManager.
No libnm Python binding, new daemon, root helper or new sudo rule is installed.
Existing NetworkManager/polkit policy decides whether the normal radio user can
scan, enable Wi-Fi, create/save profiles or activate connections. The worker does
not request interactive administrative authentication. If access is denied, keep
using the existing connection and inspect permissions from SSH:

```sh
nmcli general permissions
id
/usr/bin/python3 -c 'from gi.repository import Gio, GLib; print("GIO ready")'
```

If python3-gi is absent, install that package with apt. Permission changes should
be based on the actual Pi policy; no broad policy grant is bundled here.

## Scope and lifecycle

Visible infrastructure networks using open, WPA/WPA2 personal or WPA3 personal are
supported. Mixed WPA2/WPA3 networks use their WPA-PSK compatibility mode. Enterprise
802.1X, WEP, OWE/enhanced-open, hidden SSID entry, captive-portal sign-in and static
IP editing are not supported by this first pane. Unsupported networks are labelled
and cannot be connected here. SSIDs are compared as original bytes; UTF-8 names
are displayed without reversal. Non-UTF-8/control-character names are not actionable.

Opening the pane reads cached status. Scan explicitly asks NetworkManager to scan.
At most 128 cached APs plus the active AP and 32 devices are inspected; the list
sorts connected first, then signal. Read-only status refreshes every 15 seconds
while the pane is open and idle, except during typing or confirmation. There is no
continuously running Wi-Fi worker after closing the pane.

A single owned QProcess runs bounded one-job workers. Requests use a private stdin
pipe; passwords never enter argv, shell commands, GUI settings files or application
logs. Python/Qt transient memory is not guaranteed to be securely erased. System
credential storage is NetworkManager's responsibility. Raw daemon errors and worker
stderr are not forwarded to gui.log. The password field is cleared on submission,
selection changes and leaving Settings. All network names are rendered as plain text.

The worker has a 60-second D-Bus budget; calls are bounded, and activation waits at
most 35 seconds. A GUI timeout/exit reaps its worker, but NetworkManager can finish
an already-issued activation independently. Refresh to inspect the actual outcome.
The worker is not a transactional network checkpoint/rollback service.

## Validation

```sh
/usr/bin/python3 -X faulthandler -m unittest -v \
  test_wifi_backend test_wifi_bridge test_wifi_qml
/usr/bin/python3 -X faulthandler -m unittest discover -v
```

Automated tests use a fake NetworkManager bus and fake workers. A GLib variant test
checks the real D-Bus wire signatures without opening the host bus. Native QML tests
check logo-menu access, masked password editing and clearing. The production scene
smoke test also loads Settings. Real Wi-Fi operations are disabled in offscreen mode.

On the Pi, first verify read-only status and scanning. Then test a known network,
a mobile hotspot, wrong-password failure/retry, saved-profile reuse, normal GUI
restart and reconnection after boot. Check both EGLFS and VNC. Hardware association,
DHCP, polkit permissions and reconnect behaviour require these native checks.

API references:
https://networkmanager.dev/docs/api/latest/gdbus-org.freedesktop.NetworkManager.html
https://networkmanager.dev/docs/api/latest/gdbus-org.freedesktop.NetworkManager.Settings.Connection.html
