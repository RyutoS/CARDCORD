<div align="center">
  <img src="assets/cardcord-banner.png" alt="CardCord — Small screen. Big conversations. A retro pocket terminal by Ryuto." width="100%">

  <p><sub>Original project artwork · illustrative device, not a screenshot</sub></p>
  <p><strong>Small screen. Big conversations.</strong></p>
  <p>A pocket-sized messaging terminal for the M5Stack Cardputer ADV.</p>

  <img alt="Version: Alpha 0.6" src="https://img.shields.io/badge/version-0.6.0--alpha-9DE6A7?style=flat-square&labelColor=1D2925">
  <img alt="Hardware: ESP32-S3" src="https://img.shields.io/badge/hardware-ESP32--S3-9DE6A7?style=flat-square&labelColor=1D2925">
  <img alt="Python 3.11+" src="https://img.shields.io/badge/Python-3.11%2B-BCCFEA?style=flat-square&labelColor=1D2925">
  <img alt="Build: PlatformIO" src="https://img.shields.io/badge/build-PlatformIO-BCCFEA?style=flat-square&labelColor=1D2925">

  <p>
    <a href="#what-is-cardcord">Overview</a> ·
    <a href="#quick-start">Quick start</a> ·
    <a href="#controls">Controls</a> ·
    <a href="#development">Development</a> ·
    <a href="README.pt-BR.md">Português</a>
  </p>
  <sub>Designed and created by <strong>Ryuto</strong>.</sub>
</div>

---

## What is CardCord?

What if a tiny computer could be just enough to keep a conversation going?

CardCord started as an experiment in making the Cardputer feel like a real pocket computer instead of a miniature remote desktop. It brings messages, friends and images to a keyboard-first interface built for a 240 × 135 display. Rather than streaming an entire desktop, a Python bridge sends compact data that the device renders locally.

The result is a small, independent project that combines embedded development, networking and a little retro-computing nostalgia.

> [!IMPORTANT]
> CardCord is an independent research project, not an official Discord or M5Stack product. Discord forbids automation of normal user accounts outside its approved APIs; the experimental live-account relay may violate its rules and risk account termination. See [Discord's account automation policy](https://support.discord.com/hc/en-us/articles/115002192352-Automated-User-Accounts-Self-Bots). Use the fictional demo for public showcases and development.

## Built for a tiny screen

<table>
  <tr>
    <td width="50%"><strong>01 / Native messaging</strong><br><br>Read conversations, navigate recent and older messages, and write with the physical keyboard. Replies keep the quoted author separate from the sender.</td>
    <td width="50%"><strong>02 / Friends and identity</strong><br><br>Browse visible online friends. Compact server tags use a simple <code>Name, T:TAG</code> format.</td>
  </tr>
  <tr>
    <td><strong>03 / Pictures on demand</strong><br><br>Load images only when requested. Portrait images are rotated for better use of the landscape display.</td>
    <td><strong>04 / Less desktop, more terminal</strong><br><br>Native rendering instead of remote desktop streaming. A lightweight companion web client is available for larger screens.</td>
  </tr>
  <tr>
    <td><strong>05 / Private pairing</strong><br><br>Persistent device keys, a compact encrypted device protocol, and paired web sessions. Keep all runtime data private.</td>
    <td><strong>06 / A bridge that fits your setup</strong><br><br>Windows launchers, a Linux command-line interface, an optional headless browser, and a private-server service example.</td>
  </tr>
</table>

## How it works

```mermaid
flowchart LR
    A["Cardputer ADV<br/>Native firmware"] <-->|"Private device connection"| B["Python bridge"]
    C["Companion web client"] <-->|"Paired local web session"| B
    B <-->|"Demo mode"| D["Fictional messages"]
    B <-->|"Experimental live mode"| E["Browser session on host"]
```

The Cardputer renders messages directly. The bridge handles conversation data and converts requested images into a size suitable for the display. The web client and firmware share one active conversation, so use one controller at a time.

| Component | Technology |
| :--- | :--- |
| Pocket terminal | M5Stack Cardputer ADV / ESP32-S3 / C++ |
| Bridge | Python / aiohttp |
| Experimental browser relay | Playwright |
| Image processing | Pillow |
| Native firmware build | PlatformIO |

For implementation details, read the [architecture guide](docs/ARCHITECTURE.md).

## Quick start

### 01 — Get ready

- M5Stack Cardputer ADV and a microSD card
- Python 3.11 or newer on a Windows or Linux host
- A trusted local network with 2.4 GHz Wi-Fi available for the Cardputer
- Compatible CardCord firmware, or a new firmware build from source

### 02 — Try the demo on Windows

1. Download and extract this repository.
2. Double-click [`SETUP.bat`](SETUP.bat).
3. Copy `state/CARDCORD.KEY` to the root of the microSD card. Keep the key private.
4. Double-click [`DEMO.bat`](DEMO.bat).
5. On the Cardputer, choose DEMO mode, configure Wi-Fi and enter the host's private IPv4 address. Press **Fn + 5** to refresh.

Prefer to try it on your computer first? Open [http://127.0.0.1:8770](http://127.0.0.1:8770) on the host. Find the temporary web pairing PIN in `state/pairing-pin.txt`.

> [!TIP]
> The demo uses fictional messages and does not contact Discord. It is the easiest way to check text, history, navigation, image loading and pairing without signing in.

<details>
<summary><strong>Installing the firmware</strong></summary>

If you already have CardCord firmware 0.4 or 0.5, you can use it for the first bridge test. Otherwise, run `BUILD.bat` after setup. It generates:

```text
dist/CARDCORD_ADV.bin
```

Back up your existing firmware. Copy the app image to the microSD card and install it through M5Launcher's SD menu. Use only the app image; do not overwrite the bootloader or partition table.

Alpha 0.6 is a source-only package: a newly verified firmware binary is not bundled.

</details>

<details>
<summary><strong>Linux and private remote access</strong></summary>

```bash
sh scripts/setup.sh
.venv/bin/python -m cardcord serve --mode demo --card-host 192.168.1.50
```

Replace the example IP with the host's actual private IPv4 address. The companion web interface listens on loopback (port 8770); native connections use port 8771.

Keep the bridge reachable only through a trusted network. For access away from home, consult [REMOTE.md](docs/REMOTE.md) for private VPN/SSH options and the user-service template. The host running the bridge still needs to be online. Do not expose the device or web ports directly to the public internet.

</details>

<details>
<summary><strong>Experimental live-account relay — limitations</strong></summary>

This mode is not an approved Discord integration. It relies on the rendered browser interface and a manually established session, so account compatibility is not guaranteed and Discord's UI changes can break it. Normal account automation is prohibited under Discord policy. The project neither requires a Discord password on the device nor extracts account tokens.

There is a separate manual login launcher, an optional windowless browser launcher and a visible diagnostic launcher in the source. Headless operation is experimental and still needs an online host. The supported public demonstration is the offline demo.

</details>

## Controls

Designed to be used with the Cardputer's keyboard.

| Key | Action |
| :--- | :--- |
| <kbd>Tab</kbd> / <kbd>Fn</kbd> + <kbd>1</kbd> | Conversations and friends |
| <kbd>J</kbd> / <kbd>K</kbd> | Navigate |
| <kbd>Enter</kbd> | Open, read or confirm |
| <kbd>N</kbd> / <kbd>Fn</kbd> + <kbd>2</kbd> | Write a message |
| <kbd>I</kbd> | Open image (firmware 0.5+) |
| <kbd>Fn</kbd> + <kbd>3</kbd> / <kbd>4</kbd> | Older / latest messages |
| <kbd>Fn</kbd> + <kbd>5</kbd> | Refresh |
| <kbd>Fn</kbd> + <kbd>6</kbd> | Settings |
| <kbd>Fn</kbd> + <kbd>7</kbd> | Turn off the LCD backlight |
| <kbd>Fn</kbd> + <kbd>Esc</kbd> | Go back |

The source documentation is in English; the current device interface includes Portuguese labels.

## Development

```text
CardCord/
├── cardcord/      # Python bridge and web client
├── firmware/      # Native ESP32-S3 application
├── scripts/       # Setup and private-server utilities
├── assets/        # Project branding
├── docs/          # Guides and architecture
├── tests/         # Offline regression tests
└── .github/       # Continuous integration workflow
```

<details>
<summary><strong>Run the tests and build from source</strong></summary>

```bash
python -m pip install -r requirements.txt
python -m playwright install chromium
python -m unittest discover -s tests -v
python -m pip install platformio==6.2.0
python -m platformio run -d firmware -e cardputer_adv
```

The tests use synthetic conversations and local browser fixtures, not a real account. GitHub Actions is configured to check the server and compile the firmware. A passing GitHub build is not yet claimed.

</details>

### Project status

| Area | Current state |
| :--- | :--- |
| Native messaging and bridge | Implemented; earlier hardware build tested |
| Friends, history and on-demand images | Implemented; continued validation planned |
| Headless operation | Experimental; live validation pending |
| Latest firmware build | Source provided; hardware validation pending |
| Private Linux deployment | Guide and service example provided |

### Next on the roadmap

- [ ] Validate the latest firmware build on physical hardware.
- [ ] Improve history navigation and image loading.
- [ ] Refine reconnect behavior and low-power operation.
- [ ] Improve private remote deployment and diagnostics.
- [ ] Explore integrations using officially supported APIs.

Roadmap items are goals, not promised release dates.

See [CHANGELOG.md](CHANGELOG.md) for changes and [CONTRIBUTING.md](CONTRIBUTING.md) for development guidelines.

## Security and privacy

Never commit the `state/` directory, `CARDCORD.KEY`, pairing codes, browser profiles, session databases or private configuration. This repository distributes source, not a signed-in browser session. Pairing does not make a public internet deployment safe.

Read [SECURITY.md](SECURITY.md) before running or sharing the bridge. Use fictional messages in issue reports and screenshots.

## Credits

**CardCord** is created by **Ryuto**, with a soft spot for tiny computers, physical keyboards and old-school terminals.

Built with Python, aiohttp, Playwright, Pillow, cryptography, PlatformIO, ArduinoJson and M5Stack libraries. See [AUTHORS.md](AUTHORS.md) for attribution.

**License:** A project license has not yet been selected. Third-party components retain their respective licenses. No general permission to reuse or redistribute CardCord is implied by public repository visibility.

---

<div align="center">
  <img src="assets/cardcord-footer.png" alt="CardCord — End of transmission. Created by Ryuto." width="100%">
  <br>
  <sub>If you enjoy experimenting with pocket computers, consider leaving a star. Thanks for stopping by.</sub>
</div>
