# Running market-watch as a background service

This sets up `app.py` as a systemd user service that runs in the background and automatically restarts (after a 60-second delay) if it crashes.

## Installation

**1. Create the service file:**

```bash
mkdir -p ~/.config/systemd/user
cat > ~/.config/systemd/user/market-watch.service << 'EOF'
[Unit]
Description=Market Watch Flask App
After=network.target

[Service]
WorkingDirectory=/home/<your-username>/Documents/market-tracking/market-watch
ExecStart=/usr/bin/python3 app.py
Restart=always
RestartSec=60

[Install]
WantedBy=default.target
EOF
```

> Replace `<your-username>` with your actual Linux username.

**2. Enable and start the service:**

```bash
systemctl --user daemon-reload
systemctl --user enable market-watch
systemctl --user start market-watch
```

The service will now start automatically on login.

## Common commands

| Command | Description |
|---|---|
| `systemctl --user status market-watch` | Check if the service is running |
| `systemctl --user stop market-watch` | Stop the service |
| `systemctl --user start market-watch` | Start the service |
| `systemctl --user restart market-watch` | Restart manually |
| `systemctl --user disable market-watch` | Disable autostart on login |
| `journalctl --user -u market-watch -f` | Tail live logs |
| `journalctl --user -u market-watch --since today` | View today's logs |

## Notes

- The service runs under your user account (not root).
- On a crash or kill, systemd waits **60 seconds** before restarting.
- Logs are managed by journald — no separate log file needed.
