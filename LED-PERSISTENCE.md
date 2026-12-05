# Remembered LED settings

Logo → Settings → LED light → Apply saves mode, colour, brightness and gain
in ~/.radio/led-settings.json (or the chosen --config-dir).
Off saves Off. GUI exit, shutdown and standby stop the worker without changing
saved preferences. Wake leaves the light off until Apply; GUI restart restores
the saved effect. A startup retry window of30 seconds accommodates audio startup.
A missing preferences file defaults to Off. Invalid settings are preserved and
reported; Apply explicitly replaces them. Offscreen tests never read or write
real preferences. The standalone music_led.py command does not save settings.

This supersedes the session-only/default-Off startup descriptions in
LED-CONTROLS.md and MUSIC-LED.md. After installation, Apply the desired effect
once, then restart the GUI and verify restoration. Test standby, wake and Off.
