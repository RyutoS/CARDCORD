"""Alpha 0.5 regressions, with no live Discord account or hardware required."""
import asyncio
import io
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PIL import Image
from cardcord.demo import Demo
from cardcord.relay import Relay, READ_JS
from cardcord.relay_ui.errors import Problem
from cardcord.relay_ui.friends import FRIEND_READ_JS, HOME, friend_key
from cardcord.relay_ui.images import convert_image
from cardcord.device import Bridge, author_label


def encoded(im):
    out=io.BytesIO()
    im.save(out, format='PNG')
    return out.getvalue()


class Alpha05(unittest.IsolatedAsyncioTestCase):
    def test_portrait_rotates_clockwise_and_fills_card(self):
        im=Image.new('RGB',(135,240),'blue')
        im.paste((255,0,0),(0,0,135,120))
        raw=encoded(im)
        with Image.open(io.BytesIO(convert_image(raw,True))) as result:
            self.assertEqual(result.size,(240,135))
            self.assertGreater(result.getpixel((220,60))[0],230)
            self.assertGreater(result.getpixel((20,60))[2],230)
        with Image.open(io.BytesIO(convert_image(raw,False))) as result:
            self.assertEqual(result.size,(135,240))
            self.assertGreater(result.getpixel((30,15))[0],230)

    def test_landscape_preserves_orientation_and_centers(self):
        im=Image.new('RGB',(100,100),'white')
        raw=encoded(im)
        with Image.open(io.BytesIO(convert_image(raw,True))) as result:
            self.assertEqual(result.size,(240,135))
            self.assertGreater(result.getpixel((120,60))[0],240)
            self.assertLess(result.getpixel((5,60))[0],30)
        noise=Image.effect_noise((240,135),100).convert('RGB')
        self.assertLessEqual(len(convert_image(encoded(noise),True)),32767)

    def test_server_tag_preserved_when_name_is_long(self):
        label=author_label({'author_name':'A'*100,'tag':'RYUT'},28)
        self.assertEqual(len(label),28)
        self.assertTrue(label.endswith(', T:RYUT'))
        self.assertEqual(author_label({'author':'Alice'},28),'Alice')

    async def test_one_rpc_image_and_membership(self):
        provider=Demo();bridge=Bridge(provider,'DEMO')
        state=provider.state()
        room=state['room']
        target=next(m for m in state['messages'] if m['attachments'])
        result=await bridge.call({'op':'image','room':room,'id':target['id']})
        self.assertEqual(result[0],2)
        with Image.open(io.BytesIO(result[1:])) as im:self.assertEqual(im.size,(240,135))
        with self.assertRaisesRegex(Exception,'Anexo'):
            await bridge.call({'op':'image','room':room,'id':state['messages'][-1]['id']})
        with self.assertRaisesRegex(Exception,'Anexo'):
            target['attachments'].append({'id':'extra','name':'segunda.png'})
            await bridge.call({'op':'image','room':room,'id':target['id']})

    async def test_home_demo_and_open_friend(self):
        demo=Demo()
        bridge=Bridge(demo,'DEMO')
        state=await demo.call('open',{'path':HOME})
        self.assertEqual(state['friends_count'],2)
        self.assertFalse(state['messages'])
        self.assertEqual(bridge.compact(state)['friends_count'],2)
        with self.assertRaises(Problem):
            await demo.call('send',{'room':HOME,'text':'oops'})
        await demo.call('open',{'path':state['links'][1]['path']})
        self.assertNotEqual(demo.room,HOME)

    async def test_friend_entries_are_current_and_not_ambiguous(self):
        from types import SimpleNamespace
        row={'name':'Alice','handle':'alice','status':'online','index':0,'canMessage':True}
        dup={'name':'Bob','handle':'bob','status':'idle','index':1,'canMessage':True}
        page=SimpleNamespace(url='https://discord.com'+HOME,is_closed=lambda:False,
            evaluate=AsyncMock(return_value={'onlineTab':True,'rows':[row,dup,{**dup,'index':2}]}))
        relay=Relay(page);relay.room=HOME
        raw={'links':[{'path':HOME,'label':'Amigos online'}],'messages':[]}
        await relay.read_friends(raw)
        self.assertEqual(raw['friends_count'],1)
        self.assertEqual(raw['links'][1]['label'],'[+] Alice')
        self.assertEqual(raw['links'][1]['path'],friend_key(row))
        page.evaluate.return_value={'onlineTab':True,'rows':[]}
        with self.assertRaisesRegex(Problem,'não está mais'):
            await relay.open_friend(friend_key(row))
        with self.assertRaises(Problem):
            await relay.open_friend('friend:invented')

    def test_reader_and_presence_dom(self):
        if not shutil.which('node'):self.skipTest('Node.js indisponível')
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'friends.js';f.write_text(FRIEND_READ_JS)
            result=subprocess.run(['node',str(Path(__file__).with_name('test_reader.js')),str(f)],input=READ_JS,text=True,capture_output=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stderr)
