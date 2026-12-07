# Private hosting

CardCord can run on a Windows desktop, Linux machine or personal Linux VPS with Python and Chromium support. A host must stay powered on and connected. Prefer a private VPN such as Tailscale; never expose either port directly to the public internet.

The Cardputer firmware speaks IPv4 and uses TCP/HTTP port 8771 with an encrypted application protocol. The optional web client listens only on 127.0.0.1:8770. Use a private, trusted network and firewall. CardCord is an experimental **single-user** service, not a hardened public multi-tenant host.

## Linux

Install Python 3.11+ with venv support, then:

```sh
./scripts/setup.sh
.venv/bin/python -m playwright install --with-deps chromium
.venv/bin/python -m cardcord --data-dir "$HOME/.local/share/cardcord" serve --mode demo
```

Installing system browser dependencies may require administrator approval; run the actual service as a normal user. Use a private data directory outside the source repository. Export the SD key for the same directory with:

```sh
.venv/bin/python -m cardcord --data-dir "$HOME/.local/share/cardcord" key
```

To reach the native listener from the LAN, select your actual private IPv4 with `--card-host`. Default is loopback. The Windows quick-start scripts explicitly allow private network clients via 0.0.0.0 (all interfaces); restrict TCP 8771 to your trusted subnet using your system firewall. Never forward this port at your router.

## Optional service

For a user-owned Linux host where CardCord is installed in ~/CardCord:

```sh
mkdir -p ~/.config/systemd/user
cp scripts/cardcord.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now cardcord.service
journalctl --user -u cardcord.service -f
```

The template runs **demo** by default. Change the working directory and ExecStart if needed. Use `systemctl --user stop cardcord.service` to stop. Some hosts need a login session for user services; persistent service policy is configured by the owner. The service is not automatically installed by CardCord.

The temporary web pairing PIN is saved in the private state directory. No PIN or message text is written to normal service logs. Do not share logs or browser data.

## Live browser session

Discord's user-account automation restrictions apply. If you choose to evaluate the experimental relay, manual login needs a graphical desktop **on that same host and OS account**. Stop the service, use `python -m cardcord --data-dir PATH login`, and interact only with the official login page. Then run `serve --mode discord --headless` with the same data directory. A headless browser can fail if the session expires, a challenge appears, the account is restricted, or the DOM changes. Do not attempt to bypass platform controls. Stop, use headed diagnostics or manual login, or return to demo.

Do not upload or copy your Chromium profile to a VPS: session data is sensitive and can be encrypted to its original OS account. Some free hosting platforms have no desktop, no persistent filesystem, sleep after inactivity, or disallow long-running browser processes. Such platforms are not plug-and-play live hosts.

## Remote web access (private)

An SSH tunnel can forward the loopback web port to your own authorized remote machine:

```sh
ssh -N -L 8770:127.0.0.1:8770 YOUR_USER@YOUR_PRIVATE_HOST
```

Open http://127.0.0.1:8770 in the client browser. Keep SSH bound to the private network and authorized access only. Alternatively use HTTPS with [Tailscale Serve](https://tailscale.com/docs/reference/tailscale-cli/serve), with private tailnet access rules, never Funnel.

## Cardputer outside the home

The native firmware does not include Tailscale. Use a compatible private network gateway (e.g. your Android phone with a private VPN connection and a 2.4 GHz hotspot). `scripts/android_bridge.py` is an experimental, limited TCP forwarding helper. Run it in Termux using the host's Tailscale IPv4 and the phone's actual hotspot gateway IP:

```sh
python android_bridge.py HOST_TAILSCALE_IPV4 --bind HOTSPOT_GATEWAY_IPV4
```

Connect the Cardputer to that hotspot and use the gateway IPv4 as its server. The host must listen on its private VPN interface at port 8771, permitted by the host firewall and tailnet access rules. The Android bridge forwards only to a configured Tailscale IPv4 on port 8771; it does not decrypt CardCord packets. Android hotspot/VPN routing differs by device and is not verified here.

## Limitations

No claimed production-ready security audit, multiuser isolation, permanent free hosting, unattended account login, mobile data provider, or official Discord SDK support. Never place credentials or persistent session data in a Git repository or a container image. A full unattended official personal-DM integration is not provided.
