# LED controls

Touch the La Calma logo → Settings → LED light.

Select Steady colour or Music reactive, adjust brightness and sensitivity, then
press Apply. Off stops the current effect immediately. Back to Radio leaves the
light running. Settings are kept only for this GUI session; every GUI startup
begins with the LED off. Standby and shutdown stop the light and wait for its
worker to confirm GPIO cleanup. Waking does not resume the light.

Music uses the existing radio_mono output monitor, with no microphone fallback.
Sensitivity 6 matches the tested standalone defaults; try 12 for quieter music.
It estimates energy, spectral character and attacks; it does not classify emotion.
No audio is saved. Changing GUI controls does not change speaker volume.

Hardware: common-anode RGB LED, common lead to 3.3 V, each colour through its own
470-ohm resistor: red BCM17 (physical11), green BCM27 (13), blue BCM22 (15).
The worker uses active_high=False. Do not connect this circuit to 5 V.

Requires the already tested music_led.py and music_led_effect.py, numpy,
gpiozero/lgpio and pw-record. The worker runs as the ordinary radio user.
No new root helper or system service is installed.

The GUI owns a private LED worker. Mode changes close its stdin and wait for an
'off' acknowledgement and exit before starting another. GUI exit closes stdin
and waits for cleanup. If cleanup cannot be confirmed, standby/shutdown are
blocked with a message. The ownership lock also prevents concurrent standalone
music tests. Select GUI Off before running music_led.py from SSH; stop that test
with Ctrl+C before using GUI Apply again.

## Pi validation

Run test_music_led, test_led_worker, test_led_bridge, test_led_power and the full
unittest suite. Fake-worker tests never operate GPIO or system power controls.
Then restart la-calma-radio.service and check:

1. LED is initially off; menu opens the LED pane.
2. During playback, Music reactive at35% matches the standalone effect.
3. Sensitivity12 reacts more strongly; Apply changes the effect.
4. Steady colour, colour choices and brightness work; Off goes dark.
5. Back leaves the effect running; standby stops it; waking leaves it off.
6. GUI restart stops the old worker and starts with the LED off.

Qt and physical checks must run on the Pi; development-machine tests cover the
effect and worker cleanup with fake GPIO.
