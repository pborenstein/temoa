# launchd Service

Runs the Temoa server as a per-user launchd agent, so it is up whenever the machine is and `temoa search` stays fast. Setup, restarts and troubleshooting are in [docs/DEPLOYMENT.md](../docs/DEPLOYMENT.md).

## Files

| File | Purpose |
|:-----|:--------|
| `install.sh` | Checks `.venv`, writes the plist from the template, loads it, and reports whether it started |
| `uninstall.sh` | Unloads the service and removes the plist |
| `temoa.plist.template` | Service definition; `{{PROJECT_DIR}}`, `{{VENV_BIN}}` and `{{HOME}}` are filled in by `install.sh` |

## Service

| Setting | Value |
|:--------|:------|
| Label | `dev.pborenstein.temoa` |
| Plist | `~/Library/LaunchAgents/dev.pborenstein.temoa.plist` |
| Command | `.venv/bin/temoa server --host 0.0.0.0 --port 8080 --log-level info` |
| Working directory | The checkout |
| Starts | At login (`RunAtLoad`), and again whenever it exits (`KeepAlive`) |
| Logs | `~/Library/Logs/temoa.log`, `~/Library/Logs/temoa.error.log` |

The command-line host and port override `server.host` and `server.port` in the config. To serve only this machine, change `0.0.0.0` to `127.0.0.1` in the template and run `./install.sh` again.

`./install.sh` is safe to rerun: it unloads any existing service before loading the new plist.
