# Radio appliance configuration

These files preserve the working Raspberry Pi configuration for version 1.0.
They are installation references, not a complete system backup.

## Installation

Install the dependencies described in the project documentation.
Run setup_power_controls and setup_display_mode from the normal radio account.
The display installer includes the Plymouth quit step required before EGLFS
can take control of the touchscreen.

The installed-config directory also preserves:
- radio-mono.service and its restart policy and failure limits;
- the NetworkManager Wi-Fi permission rule;
- display selection, LightDM and touchscreen GUI service configuration.

Before restoring snapshots, review usernames, UID, home/project paths and the
USB audio sink name. System files belong under /etc with root ownership.
Files under user-systemd belong under ~/.config/systemd/user.
Reload the corresponding system or user systemd manager after restoring units.
Do not blindly overwrite configuration on another machine.

## External tools

sources/REVISIONS.txt records upstream repositories and source revisions.
radio-dab-r1.patch includes both tracked changes and radio-metadata.h.
Apply that patch to its recorded dab-cmdline revision.

Current DAB playback/scanning uses the packaged /usr/bin/welle-cli from
welle.io; no custom DAB executable override was configured during the audit.
Installed redsea reports 1.4.0-SNAPSHOT. The recorded older redsea checkout
is retained as historical source provenance.

Passwords, Wi-Fi secrets, Bluetooth pairing keys, VNC credentials and personal
radio data are deliberately excluded. Back these up separately if required.

The preserved configuration and patch have not been qualified by rebuilding
the entire appliance on a fresh OS installation.
