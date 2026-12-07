# CardCord — Created by Ryuto.
"""Local web interface, pairing sessions, and origin checks. Author: Ryuto."""
import hashlib
import hmac
import re
import secrets
import sqlite3
import time
from urllib.parse import urlsplit
from aiohttp import web
from .common import PACKAGE, HEADERS, respond
from .relay_ui.errors import Problem

class Sessions:
    """Only hashed random session secrets are persisted. PIN is ephemeral and rate-limited."""

    def __init__(self, path, mode, pin=None):
        self.mode = mode
        self.pin = pin or f'{secrets.randbelow(1000000):06d}'
        self.cookie = 'cardcord_demo' if mode == 'DEMO' else 'cardcord_discord'
        self.db = sqlite3.connect(str(path))
        self.db.execute('CREATE TABLE IF NOT EXISTS sessions (digest TEXT PRIMARY KEY, expires INTEGER NOT NULL)')
        self.db.commit()
        self.failures = 0
        self.block_until = 0

    def digest(self, token):
        return hashlib.sha256(token.encode()).hexdigest()

    def issue(self, pin, remember):
        """Validate the temporary PIN and store a hash of the issued session secret."""
        now = time.monotonic()
        if now < self.block_until:
            raise Problem('Muitas tentativas. Aguarde 5 minutos.', 429)
        if not isinstance(pin, str) or not re.fullmatch('[0-9]{6}', pin) or (not hmac.compare_digest(pin, self.pin)):
            self.failures += 1
            if self.failures >= 5:
                self.block_until = now + 300
                self.failures = 0
                raise Problem('Muitas tentativas. Aguarde 5 minutos.', 429)
            raise Problem('Código incorreto. Confira o terminal do PC.', 401)
        self.failures = 0
        token = secrets.token_urlsafe(32)
        ttl = 30 * 24 * 3600 if remember else 12 * 3600
        self.db.execute('DELETE FROM sessions WHERE expires<=?', (int(time.time()),))
        self.db.execute('DELETE FROM sessions WHERE digest IN (SELECT digest FROM sessions ORDER BY expires DESC LIMIT -1 OFFSET 99)')
        self.db.execute('INSERT INTO sessions VALUES (?,?)', (self.digest(token), int(time.time()) + ttl))
        self.db.commit()
        return (token, ttl)

    def valid(self, token):
        if not isinstance(token, str) or not re.fullmatch('[A-Za-z0-9_-]{43}', token):
            return False
        row = self.db.execute('SELECT expires FROM sessions WHERE digest=?', (self.digest(token),)).fetchone()
        return bool(row and row[0] > int(time.time()))

    def revoke(self, token):
        if isinstance(token, str) and len(token) < 100:
            self.db.execute('DELETE FROM sessions WHERE digest=?', (self.digest(token),))
            self.db.commit()

    def close(self):
        self.db.close()

def make_app(provider, sessions, mode):
    """Expose static web assets and cookie-authenticated, same-origin local API routes."""
    app = web.Application(client_max_size=8192)
    last = {}

    def same_origin(req):
        """Reject cross-site and other untrusted request origins."""
        site = req.headers.get('Sec-Fetch-Site')
        if site in ('cross-site', 'same-site'):
            raise Problem('Origem não permitida.', 403)
        if site == 'same-origin':
            return
        origin = req.headers.get('Origin')
        if origin:
            u = urlsplit(origin)
            if u.scheme not in ('http', 'https') or u.netloc.lower() != req.host.lower():
                raise Problem('Origem não permitida.', 403)

    def auth(req):
        """Validate the browser session and apply a per-session request budget."""
        token = req.cookies.get(sessions.cookie, '')
        if not sessions.valid(token):
            raise Problem('Sessão expirada. Digite o código atual.', 401)
        if req.method == 'POST':
            same_origin(req)
        ident = sessions.digest(token)
        now = time.monotonic()
        tokens, stamp = last.get(ident, (15, now))
        tokens = min(15, tokens + (now - stamp) * 5)
        if tokens < 1:
            raise Problem('Aguarde um instante.', 429)
        if len(last) > 200:
            last.clear()
        last[ident] = (tokens - 1, now)
        return token

    @web.middleware
    async def errors(req, handler):
        try:
            return await handler(req)
        except Problem as e:
            return respond({'error': str(e)}, e.status)
        except (ValueError, TypeError, KeyError):
            return respond({'error': 'Pedido inválido.'}, 400)
        except Exception:
            return respond({'error': 'Conexão ou interface do Discord indisponível. Confira o PC.'}, 503)
    app.middlewares.append(errors)

    async def asset(req):
        f = {'/': 'index.html', '/app.js': 'app.js', '/style.css': 'style.css'}[req.path]
        return web.Response(body=(PACKAGE / 'web' / f).read_bytes(), content_type={'index.html': 'text/html', 'app.js': 'application/javascript', 'style.css': 'text/css'}[f], headers=HEADERS)

    async def pair(req):
        same_origin(req)
        body = await req.json()
        if not isinstance(body, dict):
            raise Problem('Pedido inválido.')
        remember = body.get('remember') is True
        token, ttl = sessions.issue(body.get('pin'), remember)
        res = respond({'mode': mode, 'authenticated': True})
        secure = req.secure or req.headers.get('X-Forwarded-Proto', '').lower() == 'https' or req.host.split(':')[0].lower().endswith('.ts.net')
        res.set_cookie(sessions.cookie, token, httponly=True, secure=secure, samesite='Strict', path='/', max_age=ttl if remember else None)
        return res

    async def session(req):
        auth(req)
        return respond({'mode': mode, 'authenticated': True})

    async def logout(req):
        same_origin(req)
        sessions.revoke(req.cookies.get(sessions.cookie, ''))
        res = respond({'ok': True})
        res.del_cookie(sessions.cookie, path='/')
        return res

    async def cmd(req):
        auth(req)
        body = await req.json()
        if not isinstance(body, dict):
            raise Problem('Pedido inválido.')
        data = await provider.call(req.match_info['op'], body)
        return respond({'mode': mode, **data})

    async def img(req):
        auth(req)
        data = await provider.image(req.match_info['key'], req.query.get('size') == 'card')
        return web.Response(body=data, content_type='image/jpeg', headers=HEADERS)
    for p in ('/', '/app.js', '/style.css'):
        app.router.add_get(p, asset)
    app.router.add_post('/api/pair', pair)
    app.router.add_get('/api/session', session)
    app.router.add_post('/api/logout', logout)
    app.router.add_post('/api/{op:state|open|older|bottom|send}', cmd)
    app.router.add_get('/api/image/{key}', img)
    return app
