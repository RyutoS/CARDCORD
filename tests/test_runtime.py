"""Runtime and deployment tests. Browser lifecycle is exercised with fakes."""
import argparse
import asyncio
import io
import os
import socket
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from aiohttp import ClientSession, CookieJar
from cardcord import runtime
from cardcord.demo import Demo
from cardcord.device import prepare_keys
from cardcord.instance import state_lock


class RuntimeTests(unittest.IsolatedAsyncioTestCase):
    def test_private_bind_and_port_validation(self):
        self.assertEqual(runtime.private_bind("192.168.1.9"), "192.168.1.9")
        self.assertEqual(runtime.private_bind("100.99.8.7"), "100.99.8.7")
        with self.assertRaises(argparse.ArgumentTypeError):
            runtime.private_bind("8.8.8.8")
        with self.assertRaises(argparse.ArgumentTypeError):
            runtime.private_bind("::")
        args = runtime.parse_args(["serve"])
        self.assertEqual(args.mode, "demo")
        self.assertEqual(args.card_host, "127.0.0.1")

    def test_state_lock_stops_second_instance(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            with state_lock(path):
                with self.assertRaises(RuntimeError):
                    with state_lock(path):
                        self.fail("Second instance acquired the lock")
            with state_lock(path):
                pass

    def test_existing_keys_survive_migration(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = Path(tmp) / "old"
            old.mkdir()
            old_key = prepare_keys(old).read_bytes()
            state = old / "state"
            self.assertEqual(runtime.export_key(state).read_bytes(), old_key)
            self.assertEqual(runtime.export_key(state).read_bytes(), old_key)
            if os.name == "posix":
                self.assertEqual((state / "CARDCORD.KEY").stat().st_mode & 0o777, 0o600)

    async def test_loopback_server_and_ephemeral_pin(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            args = runtime.parse_args(["--data-dir", tmp, "serve", "--web-only", "--web-port", str(port)])

            async def inspect_service():
                pin = (state / "pairing-pin.txt").read_text().strip()
                self.assertEqual(len(pin), 6)
                async with ClientSession(cookie_jar=CookieJar(unsafe=True)) as client:
                    base = f"http://127.0.0.1:{port}"
                    async with client.get(base + "/") as response:
                        self.assertEqual(response.status, 200)
                        self.assertIn("CardCord", await response.text())
                    async with client.post(base + "/api/pair", json={"pin": pin, "remember": True}) as response:
                        self.assertEqual(response.status, 200)
                    async with client.post(base + "/api/state", json={}) as response:
                        self.assertEqual(response.status, 200)
                        self.assertEqual((await response.json())["mode"], "DEMO")

            with redirect_stdout(io.StringIO()) as log:
                await runtime.serve_app(Demo(), args, shutdown=inspect_service)
            self.assertFalse((state / "pairing-pin.txt").exists())
            self.assertIn("Web:", log.getvalue())

    async def test_manual_login_and_headless_reuse_same_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            page = SimpleNamespace(
                url=runtime.DISCORD_HOME,
                is_closed=lambda: False,
                goto=AsyncMock(),
                locator=lambda _: SimpleNamespace(count=AsyncMock(return_value=1)),
            )
            context = SimpleNamespace(pages=[page], close=AsyncMock())
            launch = AsyncMock(return_value=context)
            playwright = SimpleNamespace(chromium=SimpleNamespace(launch_persistent_context=launch))

            class FakeFactory:
                async def __aenter__(self):
                    return playwright
                async def __aexit__(self, *args):
                    return False

            login = runtime.parse_args(["--data-dir", tmp, "login"])
            with patch("builtins.input", return_value=""), redirect_stdout(io.StringIO()):
                await runtime.use_browser(login, playwright_factory=FakeFactory)
            self.assertFalse(launch.call_args.kwargs["headless"])
            self.assertEqual(context.close.await_count, 1)
            profile = launch.call_args.args[0]
            self.assertEqual(Path(profile), Path(tmp) / "discord_profile")

            headless = runtime.parse_args(["--data-dir", tmp, "serve", "--mode", "discord", "--headless"])
            with patch("cardcord.runtime.serve_app", new=AsyncMock()) as serve:
                await runtime.use_browser(headless, playwright_factory=FakeFactory)
                serve.assert_awaited_once()
            self.assertTrue(launch.call_args.kwargs["headless"])
            self.assertEqual(launch.call_args.args[0], profile)
            self.assertEqual(context.close.await_count, 2)

    async def test_expired_session_does_not_start_service(self):
        with tempfile.TemporaryDirectory() as tmp:
            page = SimpleNamespace(url="https://discord.com/login", is_closed=lambda: False, goto=AsyncMock())
            context = SimpleNamespace(pages=[page], close=AsyncMock())
            playwright = SimpleNamespace(chromium=SimpleNamespace(launch_persistent_context=AsyncMock(return_value=context)))

            class FakeFactory:
                async def __aenter__(self):
                    return playwright
                async def __aexit__(self, *args):
                    return False

            args = runtime.parse_args(["--data-dir", tmp, "serve", "--mode", "discord", "--headless"])
            with patch("cardcord.runtime.session_ready", new=AsyncMock(return_value=False)), patch("cardcord.runtime.serve_app", new=AsyncMock()) as serve:
                with self.assertRaisesRegex(RuntimeError, "LOGIN"):
                    await runtime.use_browser(args, playwright_factory=FakeFactory)
                serve.assert_not_awaited()
            context.close.assert_awaited_once()

    async def test_session_detection(self):
        page = SimpleNamespace(url="https://discord.com/login", is_closed=lambda: False)
        self.assertFalse(await runtime.session_ready(page, timeout=0.01))
        page.url = runtime.DISCORD_HOME
        page.locator = lambda _: SimpleNamespace(count=AsyncMock(return_value=1))
        self.assertTrue(await runtime.session_ready(page, timeout=0.1))
