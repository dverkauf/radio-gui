#!/usr/bin/python3
"""Install the radio on Raspberry Pi OS Lite 64-bit Trixie. Default: print plan."""
from deployment.radio_installer import main

if __name__ == '__main__':
    raise SystemExit(main())
