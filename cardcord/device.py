# CardCord — Created by Ryuto.
"""Cardputer protocol v4; compatible with firmware Alpha 0.4 and 0.5."""
from __future__ import annotations
import os
import asyncio
import hashlib
import hmac
import ipaddress
import json
import secrets
import time
import unicodedata
from collections import OrderedDict
from pathlib import Path
from aiohttp import web
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag
VERSION = 4
MAX_PACKET = 4096
MAX_REPLY = 32768
HEADERS = {'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff'}

def packed(obj):
    return json.dumps(obj, ensure_ascii=True, separators=(',', ':')).encode()

def ascii_text(value, limit):
    """Transliterate Portuguese accents for the device pixel font; replace unsupported glyphs."""
    s = unicodedata.normalize('NFKD', str(value or ''))
    s = ''.join((c for c in s if not unicodedata.combining(c)))
    s = ''.join((c if c == '\n' or ' ' <= c <= '~' else ' ' if c in '\t\r' else '?' for c in s))
    return s if len(s) <= limit else s[:max(0, limit - 3)] + '...'

def author_label(message, limit):
    """Keep the explicit server tag visible even when author name is clipped."""
    tag = ascii_text(message.get('tag'), 12).replace('\n', ' ')
    if not tag:
        return ascii_text(message.get('author'), limit)
    suffix = ', T:' + tag
    return ascii_text(message.get('author_name') or message.get('author'), limit - len(suffix)) + suffix

def prepare_keys(root, rotate=False, *, state_dir=None, output=None):
    """Generate separate stable DEMO and DISCORD keys and export the SD-card configuration."""
    state = state_dir or root / 'state'
    state.mkdir(parents=True, exist_ok=True, mode=448)
    keys = {}
    for mode in ('DEMO', 'DISCORD'):
        path = state / ('card-' + mode.lower() + '.key')
        if rotate or not path.exists():
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 384)
            with os.fdopen(fd, 'w', encoding='ascii') as stream:
                stream.write(secrets.token_hex(32) + '\n')
        value = path.read_text(encoding='ascii').strip()
        if len(bytes.fromhex(value)) != 32:
            raise ValueError('Chave local invalida')
        keys[mode.lower()] = value
    out = output or root / 'CARDCORD.KEY'
    fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 384)
    with os.fdopen(fd, 'w', encoding='ascii') as stream:
        stream.write(json.dumps({'version': VERSION, **keys}, separators=(',', ':')))
    return out

class Crypto:
    """Authenticate protocol v4 packets using directional AES-GCM keys and a per-boot challenge."""

    def __init__(self, key, mode):
        if len(key) != 32:
            raise ValueError('Bad key')
        self.mode = mode
        self.req = AESGCM(hmac.digest(key, b'cardcord-v4-request', 'sha256'))
        self.res = AESGCM(hmac.digest(key, b'cardcord-v4-response', 'sha256'))
        self.boot = secrets.token_bytes(16)
        self.aad = b'CARDCORD4:' + self.boot
        self.wall = int(time.time())
        self.start = time.monotonic()
        self.seen = {}
        self.prune = 0

    def now(self):
        return self.wall + int(time.monotonic() - self.start)

    def challenge(self):
        return {'version': VERSION, 'mode': self.mode, 'boot': self.boot.hex(), 'time': self.now()}

    def decode(self, packet):
        """Authenticate requests, reject expired timestamps, and prevent nonce replay."""
        if not 29 <= len(packet) <= MAX_PACKET:
            raise ValueError('Packet')
        nonce = packet[:12]
        if nonce in self.seen:
            raise ValueError('Replay')
        obj = json.loads(self.req.decrypt(nonce, packet[12:], self.aad))
        now = self.now()
        if not isinstance(obj, dict) or type(obj.get('ts')) is not int or abs(obj['ts'] - now) > 90:
            raise ValueError('Timestamp')
        if now - self.prune > 10:
            self.seen = {n: t for n, t in self.seen.items() if t + 91 >= now}
            self.prune = now
        if len(self.seen) >= 10000:
            raise ValueError('Replay cache full')
        self.seen[nonce] = obj['ts']
        return (nonce, obj)

    def encode(self, nonce, body):
        """Encrypt the response using the independent response key."""
        return self.res.encrypt(nonce, body, self.aad)

class DeviceProblem(Exception):
    pass

class Bridge:
    """Translate provider snapshots to bounded native Cardputer RPC replies."""

    def __init__(self, provider, mode):
        self.provider = provider
        self.mode = mode
        self.lock = asyncio.Lock()
        self.room = ''
        self.cache = OrderedDict()

    def remember(self, s):
        """Keep only a bounded recent message cache for the current room."""
        if self.room != s['room']:
            self.room = s['room']
            self.cache.clear()
        for m in s['messages']:
            self.cache[m['id']] = m
        while len(self.cache) > 360:
            self.cache.popitem(last=False)

    def compact(self, s):
        """Fit message and navigation previews within the native packet budget."""
        self.remember(s)
        return {'mode': self.mode, 'room': s['room'], 'title': ascii_text(s['title'], 70), 'links': [{'p': c['path'], 'n': ascii_text(c['label'], 30)} for c in s['links'][:120]], **({'note': ascii_text(s['note'], 100)} if s.get('note') else {}), **({'friends_count': s['friends_count']} if 'friends_count' in s else {}), 'messages': [{'i': m['id'], 'a': author_label(m, 28), 't': ascii_text(m['text'].replace('\n', ' '), 38), 'f': len(m.get('attachments', []))} for m in s['messages'][:80]]}

    async def call(self, cmd):
        """Validate current-room membership before exposing message details or attachments."""
        async with self.lock:
            op = cmd.get('op')
            if op in ('state', 'open', 'older', 'bottom', 'send'):
                data = await self.provider.call(op, cmd)
                result = self.compact(data.get('state', data))
                if data.get('note'):
                    result['note'] = ascii_text(data['note'], 100)
                return b'\x00' + packed(result)
            if op not in ('detail', 'image'):
                raise DeviceProblem('Operacao desconhecida')
            current = await self.provider.call('state', {})
            self.remember(current)
            if cmd.get('room') != current['room']:
                raise DeviceProblem('Conversa mudou. Atualize.')
            m = self.cache.get(cmd.get('id', ''))
            if not m:
                raise DeviceProblem('Mensagem saiu do cache. Atualize.')
            if op == 'detail':
                reply = m.get('reply') or {}
                detail = {'a': author_label(m, 80), 't': ascii_text(m['text'], 4000), 'time': ascii_text(m.get('time', ''), 30), 'reply': {'a': ascii_text(reply.get('author'), 80), 't': ascii_text(reply.get('text'), 280)} if reply else None, 'files': [{'i': a['id'], 'n': ascii_text(a['name'], 60)} for a in m.get('attachments', [])[:5]]}
                return b'\x00' + packed(detail)
            attachments = m.get('attachments', [])
            key = cmd.get('file')
            if key is None and len(attachments) == 1:
                key = attachments[0]['id']
            if not any((a['id'] == key for a in attachments)):
                raise DeviceProblem('Anexo nao pertence a mensagem.')
            data = await self.provider.image(key, True)
            if len(data) > MAX_REPLY - 1:
                raise DeviceProblem('Imagem grande demais.')
            return b'\x02' + data

def native_app(provider, key, mode):
    """Create the local encrypted endpoint with private-network filtering and rate limiting."""
    crypto = Crypto(key, mode)
    bridge = Bridge(provider, mode)
    app = web.Application(client_max_size=MAX_PACKET)
    budget = 20.0
    at = time.monotonic()

    def private(req):
        try:
            a = ipaddress.ip_address(req.remote or '')
            return a.version == 4 and (a.is_loopback or any((a in ipaddress.ip_network(n) for n in ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16', '100.64.0.0/10'))))
        except ValueError:
            return False

    async def challenge(req):
        if not private(req):
            return web.Response(status=403)
        return web.json_response(crypto.challenge(), headers=HEADERS)

    async def rpc(req):
        nonlocal budget, at
        if not private(req):
            return web.Response(status=403)
        if req.content_type != 'application/octet-stream':
            return web.Response(status=415)
        now = time.monotonic()
        budget = min(20, budget + (now - at) * 5)
        at = now
        if budget < 1:
            return web.Response(status=429)
        budget -= 1
        try:
            nonce, cmd = crypto.decode(await req.read())
        except (ValueError, InvalidTag, UnicodeError, web.HTTPException):
            return web.Response(status=401)
        sending = cmd.get('op') == 'send'
        if sending:
            print('[CARDPUTER][ENVIO] Pedido recebido. Processando no PC.', flush=True)
        try:
            payload = await bridge.call(cmd)
            if len(payload) > MAX_REPLY:
                raise DeviceProblem('Resposta grande demais. Atualize.')
            if sending:
                print('[CARDPUTER][ENVIO] Resposta preparada.', flush=True)
        except Exception as e:
            message = str(e) if isinstance(e, DeviceProblem) or hasattr(e, 'status') else 'Confira a janela Discord no PC.'
            if sending:
                print('[CARDPUTER][ENVIO] ' + message, flush=True)
            payload = b'\x01' + ascii_text(message, 200).encode()
        return web.Response(body=crypto.encode(nonce, payload), content_type='application/octet-stream', headers=HEADERS)
    app.router.add_get('/device/challenge', challenge)
    app.router.add_post('/device', rpc)
    return app
