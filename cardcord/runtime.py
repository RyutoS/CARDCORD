"""Application startup, browser lifecycle and private host configuration.

Created by Ryuto. No account credentials are handled by CardCord itself.
"""
from __future__ import annotations

import argparse
import asyncio
import ipaddress
import os
import signal
import sqlite3
import sys
from pathlib import Path

from aiohttp import web
from playwright.async_api import async_playwright

from . import __version__
from .common import discord_route
from .demo import Demo
from .device import native_app, prepare_keys
from .relay import Relay
from .web_api import Sessions, make_app
from .instance import state_lock

DISCORD_HOME = "https://discord.com/channels/@me"
PRIVATE_NETS = tuple(ipaddress.ip_network(x) for x in
                     ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10"))


def private_bind(value: str) -> str:
    """Do not bind the native listener to a public IPv4 address."""
    try:
        address = ipaddress.IPv4Address(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Use an IPv4 address.") from exc
    if address.is_loopback or address.is_unspecified or any(address in n for n in PRIVATE_NETS):
        return str(address)
    raise argparse.ArgumentTypeError("Only loopback/private/Tailscale IPv4 addresses are allowed.")


def parse_args(argv=None):
    parser = argparse.ArgumentParser(prog="cardcord", description="CardCord — Ryuto")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--data-dir", type=Path, default=os.environ.get("CARDCORD_DATA_DIR", "state"),
                        help="Private data directory (never commit this directory).")
    sub = parser.add_subparsers(dest="command", required=True)
    login = sub.add_parser("login", help="Open Discord for manual login, then close its window.")
    login.add_argument("--chromium", help="Optional locally installed Chromium executable.")
    serve = sub.add_parser("serve", help="Start the private relay.")
    serve.add_argument("--mode", choices=("demo", "discord"), default="demo")
    browser = serve.add_mutually_exclusive_group()
    browser.add_argument("--headless", action="store_true", help="No visible browser window; requires a saved session.")
    browser.add_argument("--headed", action="store_true", help="Visible browser for troubleshooting (default).")
    serve.add_argument("--chromium", help="Optional locally installed Chromium executable.")
    serve.add_argument("--web-only", action="store_true", help="Disable native Cardputer port.")
    serve.add_argument("--card-host", type=private_bind, default=os.environ.get("CARDCORD_CARD_HOST", "127.0.0.1"),
                       help="Native bind address; 0.0.0.0 requires a trusted-network firewall.")
    serve.add_argument("--web-port", type=int, default=8770)
    sub.add_parser("key", help="Create or export the persistent Cardputer key.")
    sub.add_parser("reset-access", help="Revoke CardCord keys and web sessions, not Discord login.")
    args = parser.parse_args(argv)
    args.data_dir = args.data_dir.expanduser().resolve()
    if args.command == "serve":
        if not 1 <= args.web_port <= 65535 or (args.web_port == 8771 and not args.web_only):
            parser.error("Invalid web port.")
    return args


def export_key(state):
    return prepare_keys(state.parent, state_dir=state, output=state / "CARDCORD.KEY")


def reset_access(state):
    """Explicit reset: preserve the browser profile but revoke CardCord access."""
    for mode in ("demo", "discord"):
        path = state / f"sessions-{mode}.sqlite3"
        if path.exists():
            with sqlite3.connect(path) as db:
                db.execute("DELETE FROM sessions")
        (state / f"card-{mode}.key").unlink(missing_ok=True)
    (state / "CARDCORD.KEY").unlink(missing_ok=True)
    print("Acessos do CardCord redefinidos. O login do Discord foi preservado.")


def write_pin(path, pin):
    # Local file is intentionally private; no PIN in routine service logs.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="ascii") as stream:
        stream.write(pin + "\n")
    if os.name == "posix":
        path.chmod(0o600)


async def wait_for_shutdown():
    """Graceful SIGTERM shutdown on Linux; Ctrl+C is supported on Windows."""
    stopped = asyncio.Event()
    loop = asyncio.get_running_loop()
    installed = []
    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            loop.add_signal_handler(sig, stopped.set)
            installed.append(sig)
        except (NotImplementedError, RuntimeError):
            pass
    try:
        await stopped.wait()
    finally:
        for sig in installed:
            loop.remove_signal_handler(sig)


async def serve_app(provider, args, *, shutdown=None):
    mode = args.mode.upper()
    state = args.data_dir
    sessions = Sessions(state / f"sessions-{args.mode}.sqlite3", mode)
    runner = web.AppRunner(make_app(provider, sessions, mode), access_log=None)
    native = None
    pin_file = state / "pairing-pin.txt"
    pin_written = False
    try:
        await runner.setup()
        await web.TCPSite(runner, "127.0.0.1", args.web_port).start()
        if not args.web_only:
            export_key(state)
            key = bytes.fromhex((state / f"card-{args.mode}.key").read_text().strip())
            native = web.AppRunner(native_app(provider, key, mode), access_log=None)
            await native.setup()
            await web.TCPSite(native, args.card_host, 8771).start()
            print(f"Cardputer: {args.card_host}:8771 ({mode})", flush=True)
            if args.card_host == "0.0.0.0":
                print("Restrinja a porta 8771 à rede privada no firewall.", flush=True)
        write_pin(pin_file, sessions.pin)
        pin_written = True
        print(f"CardCord {__version__} | {mode}", flush=True)
        print(f"Web: http://127.0.0.1:{args.web_port}", flush=True)
        print(f"PIN para novo navegador: {pin_file}", flush=True)
        print("Ctrl+C para encerrar.", flush=True)
        await (shutdown() if shutdown else wait_for_shutdown())
    finally:
        if pin_written:
            pin_file.unlink(missing_ok=True)
        if native:
            await native.cleanup()
        await runner.cleanup()
        sessions.close()


def browser_options(args, *, headless):
    options = {"headless": headless, "viewport": {"width": 1100, "height": 760},
               "accept_downloads": False}
    if args.chromium:
        options["executable_path"] = args.chromium
    elif headless:
        # Use Chromium's normal headless mode, not a separate login/profile.
        options["channel"] = "chromium"
    return options


async def session_ready(page, *, timeout=25):
    """Observe the rendered navigation UI; never inspect tokens or cookies."""
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while loop.time() < deadline:
        if page.is_closed():
            return False
        if discord_route(page.url):
            try:
                if await page.locator('a[href^="/channels/"]:visible').count():
                    return True
            except Exception:
                pass
        await asyncio.sleep(.5)
    return False


async def use_browser(args, *, playwright_factory=async_playwright):
    login = args.command == "login"
    headless = not login and args.headless
    profile = args.data_dir / "discord_profile"
    profile.mkdir(mode=0o700, parents=True, exist_ok=True)
    async with playwright_factory() as playwright:
        context = await playwright.chromium.launch_persistent_context(
            str(profile), **browser_options(args, headless=headless))
        try:
            page = context.pages[0] if context.pages else await context.new_page()
            for other in context.pages[1:]:
                await other.close()
            await page.goto(DISCORD_HOME, wait_until="domcontentloaded", timeout=25000)
            if login:
                print("Entre manualmente no Discord. Quando abrir a lista de conversas, volte aqui.")
                await asyncio.to_thread(input, "Pressione Enter para salvar e fechar a janela...")
                if not await session_ready(page, timeout=5):
                    raise RuntimeError("Login ainda não confirmado. Execute LOGIN novamente.")
                print("Sessão salva. Agora execute START.bat / serve --headless.")
                return
            if headless and not await session_ready(page):
                raise RuntimeError("Sessão indisponível. Execute LOGIN no mesmo computador; não há login automático.")
            if not headless:
                print("Entre manualmente no Discord se necessário. O modo com janela permite diagnóstico.")
            await serve_app(Relay(page), args)
        finally:
            # The browser fully closes and writes its session data on clean shutdown.
            await context.close()


async def execute(args):
    args.data_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    if args.command == "key":
        print(f"Copie {export_key(args.data_dir)} para a raiz do microSD. Não compartilhe.")
    elif args.command == "reset-access":
        reset_access(args.data_dir)
    elif args.command == "serve" and args.mode == "demo":
        await serve_app(Demo(), args)
    else:
        await use_browser(args)


def main(argv=None):
    args = parse_args(argv)
    # Private credentials and database files default to owner-only on POSIX.
    if os.name == "posix":
        os.umask(0o077)
    try:
        args.data_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        with state_lock(args.data_dir):
            asyncio.run(execute(args))
        return 0
    except KeyboardInterrupt:
        return 0
    except (RuntimeError, OSError, ValueError) as exc:
        print("CardCord:", str(exc), file=sys.stderr)
        return 1
    except Exception as exc:
        # Browser errors can contain private URLs. Don't dump them to service logs.
        print(f"CardCord: {type(exc).__name__}. Confira a instalação, a porta e a sessão; use o modo com janela.", file=sys.stderr)
        return 1
