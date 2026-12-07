# Architecture

Created by Ryuto. CardCord Alpha 0.6 preserves the v4 native wire protocol for firmware 0.4/0.5.

```text
CardCord/
  cardcord/
    runtime.py        CLI, browser lifecycle, host binding and graceful shutdown
    instance.py       Private state-directory lock
    common.py         Shared paths, route validation and safe HTTP helpers
    relay.py          User-directed browser operations and bounded cache
    demo.py           Synthetic data provider; never contacts Discord
    device.py         Stable keys, AES-GCM protocol, native API and compact views
    web_api.py        Pairing, web sessions, same-origin routes
    relay_ui/         Rendered-UI selectors, presence reader, JPEG conversion
    web/              Lightweight HTML/CSS/JavaScript interface
    data/             Fictional demo assets
  firmware/           ESP32-S3 native app
  scripts/            Linux install, user service and optional Android gateway
  tests/              Offline regressions and local browser fixtures
  docs/               Deployment and architecture documentation
  .github/workflows/  Automated source checks and firmware build
  SETUP.bat           One-time Windows setup
  DEMO.bat            Demo server
  LOGIN.bat           Manual sign-in and close browser
  START.bat           Explicit headless operation in minimized console
  DEBUG.bat           Visible browser diagnostics
  BUILD.bat           Compile firmware locally
```

Both web and native endpoints share one provider and active conversation. Browser operations are serialized. Native messages and image bytes are bounded; image URLs never appear in native payloads. The server performs JPEG resize and portrait rotation on demand. The device keeps a limited message cache and reduces refresh frequency while dimmed.

## State

`state/` is created only on setup/runtime. It contains two distinct device keys, the exported SD key, a Chromium profile, hashed web-session secrets, a temporary pairing PIN, and an advisory instance lock. These are not source files. On Unix new files default to owner-only; on Windows restrict access using the account's filesystem permissions. Wi-Fi configuration is persisted by the firmware in NVS (not encrypted by this app).

The old 0.4/0.5 browser and device session layout is preserved when reusing the private state folder on its original host. `--data-dir` changes that location. The project author can rotate the local CardCord keys and revoke web sessions via `reset-access`; Discord sessions are independently managed by Discord.

## Release checks

Source tests include message attribution, draft safety, send confirmation, rate limits, native encryption and replay rejection, online-friend filtering, image membership and orientation, state locking, persistent key migration and browser startup decisions. No real Discord account is used in automated tests. CI is configured but must run after publishing.

The v0.6 firmware source is functionally based on v0.5, with formatting and version label changes. It has not been compiled in this environment. Use the known v0.4 firmware to test the bridge first, or compile a new app image and test it on hardware.
