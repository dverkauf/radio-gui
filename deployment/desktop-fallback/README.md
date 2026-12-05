# Physical desktop fallback

Recovered after removing rpd-common and rpd-wayland-core version 1.39
from Raspberry Pi OS Trixie, arm64.

Package source: http://archive.raspberrypi.com/debian/
Copyright and licensing notices are in licenses/.

The etc/ and usr/ trees preserve the installed fallback configuration
and shell helpers. They are not a complete desktop installation.
The future installer must install their runtime dependencies and restore
these files with root ownership, executable permissions for usr/bin helpers,
and ordinary read permissions for configuration files.

The touchscreen EGLFS GUI and independent TigerVNC desktop use separate
launch paths. The recovered physical desktop fallback still needs testing.
