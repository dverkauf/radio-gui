# Standalone music-reactive light qualification

Verified wiring: conventional common-ANODE RGB LED, common leg to Pi 3.3 V
(physical pin 1), separate 470-ohm resistors for R/G/B, GPIO17/27/22 (physical
11/13/15). active_high=False is required. Do not use the earlier common-cathode
breadboard diagram, and do not connect the common anode to 5 V with this circuit.
Power off before changing any wiring. This program is not for NeoPixels.

Install and test on the Pi:

```sh
sudo apt-get install python3-numpy python3-gpiozero python3-lgpio
/usr/bin/python3 -m unittest -v test_music_led
```

Start music in the existing GUI, then from SSH as dverkauf (without sudo):

```sh
/usr/bin/python3 music_led.py --seconds 120 --brightness 0.35
```

The first run ends after two minutes. Ctrl+C stops it sooner. Longer manual use:

```sh
/usr/bin/python3 music_led.py --seconds 0 --brightness 0.35 --gain 6
```

`--brightness` is a maximum PWM duty, 0..1. `--gain` affects only visual sensitivity
and never changes playback volume. Increase gain to 12 if quiet audio barely
lights the LED; decrease to 3 if it remains too energetic. Physical channel
brightness and headroom differ, especially green/blue at 3.3 V. Colour balance
can be tuned after observing it behind the magic eye.

The program reads radio_mono's output monitor at 24 kHz mono float32 using
pw-record. It creates no playback stream, does not alter audio volume/defaults,
and does not record audio to disk or use the microphone. All sources actually
routed through radio_mono can drive it, including Bluetooth/browser audio if
routed there. An absent radio_mono causes an error; fallback and reconnection to
other audio targets are disabled. Re-run manually after recovering the sink.

Visual analysis uses RMS energy, bass/treble balance and positive spectral flux.
Quiet passages tend towards cool blue, more energetic passages towards green,
amber and red; colours ease over several seconds. Musical onsets briefly raise
brightness and then decay (roughly 160 ms) with a 180 ms minimum onset spacing.
This is not exact tempo tracking, emotion recognition or a calibrated mood model.
Silence turns the LED off. No samples for half a second turns it off; a ten-second
capture stall ends the process. Output is numeric diagnostics every two seconds.
`--dry-run` prints diagnostics without opening GPIO.

The process owns a user-runtime lock to prevent duplicate music-light instances.
Do not run the earlier colour test or another GPIO program concurrently. On
Ctrl+C, SIGTERM, capture failure or the duration deadline, it switches the LED
off, releases GPIO and terminates/reaps only its pw-record child. SIGKILL/power
loss cannot execute software cleanup.

Files are additive; existing GUI/backend files are unchanged. This first step
has no service/autostart/GUI control and does not change radio playback. Native
PipeWire capture and GPIO/music effects require acceptance on the Pi. After
qualification, integrate off/steady/music and brightness into GUI/CLI, including
standby/shutdown ownership.
