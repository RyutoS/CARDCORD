# CardCord — Created by Ryuto.
"""Offline demonstration provider. All sample conversations are fictional. Author: Ryuto."""
import asyncio
from .common import PACKAGE
from .relay_ui.errors import Problem
from .relay_ui.images import convert_image
from .relay_ui.friends import HOME

class Demo:
    """In-memory sample conversations for testing without a Discord account."""

    def __init__(self):
        self.room = '/channels/@me/100000000000000001'
        self.links = [{'path': '/channels/@me/100000000000000001', 'label': 'Lucas [demo]'}, {'path': '/channels/@me/100000000000000002', 'label': 'Gabriel [demo]'}]
        self.data = {}
        for i, l in enumerate(self.links):
            self.data[l['path']] = [{'id': str(100000000000000000 + j), 'author': 'Você' if j % 3 == 0 else l['label'].split()[0], 'time': f'2026-12-06T{8 + j // 20:02}:{j % 60:02}:00', 'text': f'Mensagem de teste {j + 1}. ' + ['Oi!', 'Vamos testar o histórico?', 'Agora o texto é nativo.'][j % 3], 'attachments': [{'id': 'demo-image', 'name': 'paisagem.jpg'}] if j == 89 else []} for j in range(95)]
        for history in self.data.values():
            history[94]['reply'] = {'author': 'Você', 'text': 'Vamos testar o histórico?'}
        self.links.append({'path': HOME, 'label': 'Amigos online', 'kind': 'friends'})
        self.offset = 0
        self.lock = asyncio.Lock()

    def state(self):
        """Return a bounded page of sample history or the simulated friends view."""
        if self.room == HOME:
            friends = [{**c, 'label': '[+] ' + c['label'], 'kind': 'friend'} for c in self.links if c['path'] in self.data]
            return {'room': HOME, 'title': 'Amigos online', 'links': [self.links[-1], *friends], 'messages': [], 'friends_count': len(friends), 'note': 'Amigos ativos (DEMO): ' + str(len(friends))}
        messages = self.data[self.room]
        end = max(0, len(messages) - self.offset)
        start = max(0, end - 20)
        return {'room': self.room, 'title': next((x['label'] for x in self.links if x['path'] == self.room)), 'links': self.links, 'messages': messages[start:end]}

    async def call(self, op, body):
        """Implement the same provider interface using only synthetic content."""
        async with self.lock:
            if op == 'open':
                path = body.get('path')
                if path not in self.data and path != HOME:
                    raise Problem('Conversa não encontrada.')
                self.room = path
                self.offset = 0
            elif op in ('older', 'bottom', 'send'):
                if body.get('room') != self.room:
                    raise Problem('Conversa mudou.', 409)
                if self.room == HOME:
                    raise Problem('Abra uma conversa antes.', 409)
                if op == 'older':
                    self.offset = min(len(self.data[self.room]) - 1, self.offset + 15)
                elif op == 'bottom':
                    self.offset = 0
                else:
                    s = body.get('text')
                    if not isinstance(s, str) or not s.strip() or len(s) > 1800 or any((ord(c) < 32 for c in s)):
                        raise Problem('Mensagem inválida.')
                    self.data[self.room].append({'id': str(200000000000000000 + len(self.data[self.room])), 'author': 'Você', 'time': '', 'text': s, 'attachments': []})
                    self.offset = 0
                    return {'state': self.state(), 'note': 'Mensagem enviada na demonstração local.'}
            elif op != 'state':
                raise Problem('Operação desconhecida.')
            return self.state()

    async def image(self, key, small):
        if key != 'demo-image':
            raise Problem('Imagem inexistente.', 404)
        return convert_image((PACKAGE / 'data' / 'sample.png').read_bytes(), small)
