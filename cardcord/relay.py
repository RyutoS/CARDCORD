# CardCord — Created by Ryuto.
"""Human-directed browser relay. Created by Ryuto.

Only rendered UI is read. No private account API, token extraction or evasion.
"""
from __future__ import annotations
import asyncio
import hashlib
import re
import time
from urllib.parse import urlsplit
from aiohttp import ClientSession, ClientTimeout
from .common import route_ok, discord_route, image_url_ok, MAX_IMAGE, ID
from .relay_ui.errors import Problem
from .relay_ui.images import convert_image
from .relay_ui.friends import HOME, FRIEND_READ_JS, FRIEND_ROW_JS, FRIEND_ROWS, MESSAGE_BUTTONS, ONLINE_TAB_JS, friend_key, read_script
READ_JS = read_script('read.js')
SCROLL_JS = read_script('scroll.js')
_COMPOSER = '[role="textbox"][contenteditable="true"][data-slate-editor="true"]'
COMPOSER_SELECTORS = ('form ' + _COMPOSER + ':visible', 'form [contenteditable="true"][data-slate-editor="true"]:visible', 'main ' + _COMPOSER + ':visible, [role="main"] ' + _COMPOSER + ':visible', _COMPOSER + ':visible', 'form [role="textbox"][contenteditable="true"]:not([data-slate-editor="false"]):visible')
COMPOSER_SAFE_JS = read_script('composer_safe.js')
COMPOSER_TEXT_JS = read_script('composer_text.js')

def send_log(stage, message):
    """Log operation stages without recording message contents."""
    print('[ENVIO][' + stage + '] ' + message, flush=True)

def _new_rendered_message(state, previous, text, started):
    """Reject old matching text by checking both the observed message IDs and snowflake timestamps."""
    for item in state.get('messages', []):
        mid = item.get('id', '')
        if not isinstance(mid, str) or not ID.fullmatch(mid) or mid in previous:
            continue
        stamp = (int(mid) >> 22) + 1420070400000
        if stamp >= started - 5000 and stamp <= int(time.time() * 1000) + 10000 and (item.get('text', '').strip() == text.strip()):
            return True
    return False

class Relay:
    """Maintain a single rendered Discord conversation and a bounded attachment cache."""

    def __init__(self, page, demo=False):
        self.page = page
        self.demo = demo
        self.lock = asyncio.Lock()
        self.attachments = {}
        self.linkset = set()
        self.room = ''
        self.last_poll = 0
        self.cached = None
        self.friends = {}

    def check(self):
        """Reject closed browsers, login screens and navigation away from Discord."""
        if self.page.is_closed() or (not self.demo and (not discord_route(self.page.url))):
            raise Problem('Discord indisponível. Abra LOGIN ou o modo com janela.', 503)

    async def snapshot(self):
        """Read a fresh snapshot, validate its route and replace image URLs with local identifiers."""
        self.check()
        raw = await self.page.evaluate(READ_JS)
        self.check()
        room = raw['room']
        if room != urlsplit(self.page.url).path:
            raise Problem('A conversa mudou. Atualize.', 409)
        if not route_ok(room):
            raise Problem('Conversa não disponível.', 503)
        if self.room != room:
            self.attachments.clear()
            self.room = room
        raw['links'] = [{'path': HOME, 'label': 'Amigos online', 'kind': 'friends'}] + [x for x in raw['links'] if x['path'] != HOME and route_ok(x['path'])]
        self.friends = {}
        if room.rstrip('/') == HOME:
            await self.read_friends(raw)
        self.linkset = {x['path'] for x in raw['links']}
        for m in raw['messages']:
            valid = []
            for a in m['attachments']:
                if not image_url_ok(a['url']):
                    continue
                key = hashlib.sha256((room + '|' + m['id'] + '|' + a['url']).encode()).hexdigest()[:32]
                self.attachments[key] = a['url']
                valid.append({'id': key, 'name': a['name']})
            m['attachments'] = valid
        for key in list(self.attachments)[:-250]:
            self.attachments.pop(key, None)
        self.cached = raw
        self.last_poll = time.monotonic()
        return raw

    async def read_friends(self, raw):
        """Represent only presence exposed by the visible Friends page; skip ambiguous names."""
        data = await self.page.evaluate(FRIEND_READ_JS)
        self.check()
        if urlsplit(self.page.url).path.rstrip('/') != HOME:
            raise Problem('A página de amigos mudou. Atualize.', 409)
        entries = {}
        for row in data['rows']:
            key = friend_key(row)
            entries.setdefault(key, []).append(row)
        active = []
        badges = {'online': '[+]', 'idle': '[~]', 'dnd': '[-]', '': '[*]'}
        for key, rows in entries.items():
            if len(rows) != 1:
                continue
            row = rows[0]
            self.friends[key] = row
            label = badges.get(row['status'], '[*]') + ' ' + row['name']
            active.append({'path': key, 'label': label, 'kind': 'friend'})
        active.sort(key=lambda x: x['label'].casefold())
        raw['links'][1:1] = active
        raw['title'] = 'Amigos online'
        raw['friends_count'] = len(active)
        raw['note'] = 'Amigos ativos: ' + str(len(active)) if active else 'Nenhum amigo na lista visivel.' if data['onlineTab'] else 'Selecione Online no Discord e atualize.'
        raw['messages'] = []

    async def open_friends(self):
        """Open the actual Friends page and select the existing Online tab."""
        if urlsplit(self.page.url).path.rstrip('/') != HOME:
            home = self.page.locator('a[href="/channels/@me"]:visible').first
            if await home.count():
                await home.click(timeout=2500)
                await self.page.wait_for_url('**/channels/@me', timeout=3000)
            else:
                await self.page.goto('https://discord.com' + HOME, wait_until='domcontentloaded', timeout=4500)
        self.check()
        for _ in range(8):
            tab = await self.page.evaluate(ONLINE_TAB_JS)
            if tab['selected']:
                break
            if tab['found']:
                await self.page.locator('[role="tab"], button, [role="button"]').nth(tab['index']).click(timeout=1800)
                await asyncio.sleep(0.4)
                break
            await asyncio.sleep(0.2)
        return await self.snapshot()

    async def open_friend(self, key):
        """Revalidate the selected person and click their visible message action."""
        if key not in self.friends or self.room.rstrip('/') != HOME or urlsplit(self.page.url).path.rstrip('/') != HOME:
            raise Problem('Atualize a lista de amigos primeiro.', 409)
        data = await self.page.evaluate(FRIEND_READ_JS)
        matches = [r for r in data['rows'] if friend_key(r) == key]
        if len(matches) != 1:
            raise Problem('Amigo não está mais na lista online. Atualize.', 409)
        row = matches[0]
        if not row['canMessage']:
            raise Problem('Botão de mensagem indisponível no Discord do PC.', 409)
        loc = self.page.locator(FRIEND_ROWS).nth(row['index'])
        verified = await loc.evaluate(FRIEND_ROW_JS, timeout=1500)
        if not verified or friend_key(verified) != key:
            raise Problem('A lista mudou. Atualize.', 409)
        buttons = loc.locator(MESSAGE_BUTTONS)
        safe = []
        for i in range(await buttons.count()):
            b = buttons.nth(i)
            if await b.is_visible() and await b.is_enabled():
                safe.append(b)
        if len(safe) != 1:
            raise Problem('Ação de mensagem ambígua. Abra a DM no PC.', 409)
        await safe[0].click(timeout=2000)
        for _ in range(10):
            await asyncio.sleep(0.2)
            self.check()
            if urlsplit(self.page.url).path.rstrip('/') != HOME:
                return await self.snapshot()
        raise Problem('O Discord não abriu a conversa. Atualize.', 503)

    async def composer(self):
        """Prefer the chat form; reject ambiguous or unsafe editable fields."""
        for selector in COMPOSER_SELECTORS:
            loc = self.page.locator(selector)
            count = await loc.count()
            if count > 12:
                raise Problem('Muitos campos editáveis. Feche sobreposições no Discord.', 409)
            safe = []
            for i in range(count):
                el = loc.nth(i)
                if await el.evaluate(COMPOSER_SAFE_JS, timeout=1200):
                    safe.append(el)
            if len(safe) == 1:
                return safe[0]
            if len(safe) > 1:
                raise Problem('Mais de um campo de mensagem. Feche buscas/edições no Discord.', 409)
        raise Problem('Campo de mensagem não localizado. Abra a conversa no Discord do PC.', 409)

    async def send_message(self, body):
        """Verify the draft and focus before one Enter, then confirm a newly rendered message; never retry."""
        stage = 'VALIDACAO'
        enter_requested = False
        try:
            text = body.get('text')
            if not isinstance(text, str) or not 1 <= len(text.strip()) <= 1800 or any((ord(c) < 32 for c in text)):
                raise Problem('Mensagem inválida (uma linha, até 1800 caracteres).')
            self.check()

            def same_room():
                self.check()
                if body.get('room') != urlsplit(self.page.url).path:
                    raise Problem('A conversa mudou. Confira o PC.', 409)
            same_room()
            before = await self.snapshot()
            previous = {m['id'] for m in before['messages']}
            stage = 'CAMPO'
            editor = await self.composer()
            draft = await editor.evaluate(COMPOSER_TEXT_JS, timeout=1500)
            if draft['text'].strip() or draft['rich']:
                raise Problem('Existe rascunho no Discord. Confira o campo de texto no PC.', 409)
            await editor.click(timeout=2200)
            same_room()
            check = await editor.evaluate(COMPOSER_TEXT_JS, timeout=1200)
            if not check['focused'] or check['text'].strip() or check['rich']:
                raise Problem('Campo sem foco ou ocupado. Nada enviado.', 409)
            stage = 'DIGITACAO'
            await self.page.keyboard.insert_text(text)
            verified = False
            for _ in range(5):
                await asyncio.sleep(0.1)
                same_room()
                check = await editor.evaluate(COMPOSER_TEXT_JS, timeout=1200)
                if check['focused'] and check['text'].strip() == text.strip() and (not check['rich']):
                    verified = True
                    break
            if not verified:
                raise Problem('Texto não confirmado no campo do Discord. Confira o rascunho do PC.', 409)
            stage = 'ENTER'
            same_room()
            started = int(time.time() * 1000)
            enter_requested = True
            await self.page.keyboard.press('Enter')
            stage = 'CONFIRMACAO'
            for wait in (0.25, 0.4, 0.6, 0.85):
                await asyncio.sleep(wait)
                same_room()
                state = await self.snapshot()
                if _new_rendered_message(state, previous, text, started):
                    send_log('OK', 'Nova mensagem visível na conversa.')
                    return {'state': state, 'note': 'Mensagem apareceu na conversa do Discord.'}
            raise Problem('Enter foi solicitado, mas a mensagem não apareceu. Confira o PC antes de repetir.', 502)
        except Problem as e:
            send_log(stage, str(e))
            raise
        except Exception as e:
            send_log(stage, 'Falha do navegador (' + type(e).__name__ + '). ' + ('Confira antes de repetir.' if enter_requested else 'Enter não foi solicitado.'))
            raise Problem('Falha na etapa ' + stage + '. Confira o terminal do PC e o rascunho.', 502) from None

    async def call(self, op, body):
        """Serialize user-directed UI operations and preserve the selected conversation."""
        async with self.lock:
            try:
                self.check()
            except Problem as e:
                if op == 'send':
                    send_log('VALIDACAO', str(e))
                raise
            if op == 'state':
                if self.cached and time.monotonic() - self.last_poll < 0.5 and (self.cached['room'] == urlsplit(self.page.url).path):
                    return self.cached
                return await self.snapshot()
            if op == 'open':
                path = body.get('path')
                if not isinstance(path, str) or path not in self.linkset:
                    raise Problem('Abra uma conversa da lista.')
                if path == HOME:
                    return await self.open_friends()
                if path.startswith('friend:'):
                    return await self.open_friend(path)
                if not route_ok(path):
                    raise Problem('Conversa inválida.')
                else:
                    loc = self.page.locator(f'a[href="{path}"]:visible').first
                    if not await loc.count():
                        raise Problem('Conversa não está mais na lista. Atualize.')
                    await loc.click(timeout=4000)
                await asyncio.sleep(0.65)
                return await self.snapshot()
            if body.get('room') != urlsplit(self.page.url).path:
                if op == 'send':
                    send_log('VALIDACAO', 'A conversa mudou; atualize antes de enviar.')
                raise Problem('A conversa mudou. Atualize antes de continuar.', 409)
            if op in ('older', 'bottom'):
                pos = await self.page.evaluate(SCROLL_JS)
                if pos:
                    await self.page.mouse.move(pos['x'], pos['y'])
                    await self.page.mouse.wheel(0, -1800 if op == 'older' else 100000)
                    await asyncio.sleep(0.45)
                    state = await self.snapshot()
                    if op == 'older':
                        await asyncio.sleep(0.45)
                        state = await self.snapshot()
                    return state
                return await self.snapshot()
            if op == 'send':
                if self.room.rstrip('/') == HOME:
                    raise Problem('Abra uma conversa antes de escrever.', 409)
                return await self.send_message(body)
            raise Problem('Operação desconhecida.')

    async def image(self, key, small=False):
        """Fetch only validated attachment URLs on demand, with size and time limits."""
        async with self.lock:
            self.check()
            if self.room != urlsplit(self.page.url).path:
                raise Problem('A conversa mudou.', 409)
            url = self.attachments.get(key)
            if not url or not image_url_ok(url):
                raise Problem('Imagem não disponível nesta conversa.', 404)
        async with ClientSession(timeout=ClientTimeout(total=6.5)) as s:
            async with s.get(url, allow_redirects=False) as res:
                if res.status != 200 or not res.headers.get('Content-Type', '').startswith('image/') or (res.content_length or 0) > MAX_IMAGE:
                    raise Problem('Não foi possível abrir a imagem.', 502)
                b = bytearray()
                async for chunk in res.content.iter_chunked(65536):
                    b.extend(chunk)
                    if len(b) > MAX_IMAGE:
                        raise Problem('Imagem muito grande.', 413)
        return await asyncio.to_thread(convert_image, bytes(b), small)
