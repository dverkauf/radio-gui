# Version 1.0 appliance cleanup

Applied on the radio Pi:
- Disabled wayvnc.service and wayvnc-control.service.
- Retained separate, on-demand TigerVNC desktop on port 5902.
- Masked filter-chain.service for the radio user.
- Retained PipeWire, WirePlumber, radio-mono and mpris-proxy.
- Masked serial-getty@ttyAMA10.service.
- Cleared the APT download cache.
- Previously disabled rpcbind.socket, rpcbind.service and nfs-blkmap.service.

Legacy archives and tool source checkouts remain preserved.
Legacy archive contents have not been fully compared against GitHub.
No presets, podcast progress or network credentials were removed.

The independent TigerVNC desktop must be started again after reboot:
    cd ~/projects/radio-gui
    ./start_desktop_vnc
