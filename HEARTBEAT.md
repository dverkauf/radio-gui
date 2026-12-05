# Playback heartbeat watchdog

The GUI sends a ping every two seconds. The PHP backend retains its existing
15-second no-contact timeout and closes its playback session when it expires.
The timeout now uses PHP hrtime (monotonic elapsed time), not wall-clock time.
Podcast timeline cadence and final output flushing also use monotonic intervals.
No automatic restart, replay, timeout extension or watchdog disablement is added.

The GUI logs RADIO_HEARTBEAT when a heartbeat callback interval exceeds five
seconds. Fields report elapsed GUI callback time and queued QProcess stdin bytes.
When the backend times out, it includes bounded numeric diagnostics in its error
message; the GUI forwards those fields to stderr and therefore the native GUI
service journal. Fields are last-contact age, wall-clock drift relative to that
age, received valid command count, backend PID, and elapsed time in the current
backend loop (to expose a blocking backend operation). No station URLs, credentials,
request contents or terminal text are logged. The existing screen error remains.

This fixes susceptibility to wall-clock adjustments; no evidence currently proves
that a clock correction caused the observed incidents. GUI event-loop stalls,
process scheduling and IPC delays remain possible. A GUI that never resumes may
not log its callback delay; the backend may still log only into the GUI-owned
stderr pipe. After an incident preserve the journal before restarting:

```sh
sudo journalctl -b -u la-calma-radio.service --no-pager -n 150
```

Validation:

```sh
php -l backend/GuiHeartbeat.php
php -l backend/radio.php
/usr/bin/python3 -X faulthandler -m unittest -v test_heartbeat_clock test_heartbeat_bridge
/usr/bin/python3 -X faulthandler -m unittest discover -v
git diff --check
```

Clock tests simulate forward/backward wall jumps and exact timeout boundaries
without waiting or touching audio hardware. Qt tests check delayed ping logging
and receipt of timeout diagnostics from a disposable child. Native PHP/Qt tests
must pass on the Pi before restarting the deployed GUI.
