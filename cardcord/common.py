# CardCord — Created by Ryuto.
"""Shared paths, URL validation, and HTTP response helpers. Author: Ryuto."""
from __future__ import annotations
import json
import re
from pathlib import Path
from urllib.parse import urlsplit
from aiohttp import web
PACKAGE = Path(__file__).resolve().parent
ROOT = PACKAGE.parent
HEADERS = {'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'no-referrer', 'X-Frame-Options': 'DENY', 'Content-Security-Policy': "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' blob:; connect-src 'self'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'"}
ROUTE = re.compile('^/channels/(?:@me|\\d{15,22})(?:/\\d{15,22})?/?$')
ID = re.compile('^\\d{15,22}$')
MAX_IMAGE = 8 * 1024 * 1024

def route_ok(path):
    """Accept only the recognized Discord channel route format."""
    return isinstance(path, str) and bool(ROUTE.fullmatch(path))

def discord_route(url):
    p = urlsplit(url)
    return p.scheme == 'https' and p.netloc == 'discord.com' and route_ok(p.path)

def image_url_ok(url):
    """Restrict downloads to supported images on Discord attachment CDN hosts."""
    try:
        u = urlsplit(url)
        return u.scheme == 'https' and u.netloc in ('cdn.discordapp.com', 'media.discordapp.net') and u.path.startswith('/attachments/') and bool(re.search('\\.(?:png|jpe?g|webp|gif|avif)$', u.path, re.I))
    except ValueError:
        return False

def respond(data, status=200):
    return web.json_response(data, status=status, headers=HEADERS, dumps=lambda x: json.dumps(x, ensure_ascii=False, separators=(',', ':')))
