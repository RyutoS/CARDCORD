import asyncio,io,sys,unittest,shutil,tempfile,time,subprocess,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from aiohttp.test_utils import TestClient,TestServer
from aiohttp import CookieJar
from PIL import Image
from cardcord.demo import Demo
from cardcord.relay import Relay, READ_JS
from cardcord.web_api import make_app, Sessions
from cardcord.common import discord_route, image_url_ok
from cardcord.relay_ui.images import convert_image
from cardcord.relay_ui.errors import Problem
from playwright.async_api import async_playwright

class Api(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.sessions=Sessions(':memory:','DEMO','123456');self.client=TestClient(TestServer(make_app(Demo(),self.sessions,'DEMO')),cookie_jar=CookieJar(unsafe=True));await self.client.start_server();r=await self.client.post('/api/pair',json={'pin':'123456','remember':True});self.assertEqual(r.status,200);self.auth={}
    async def asyncTearDown(self):await self.client.close();self.sessions.close()
    async def req(self,op,data=None):
        r=await self.client.post('/api/'+op,json=data or {},headers=self.auth);return r.status,await r.json()
    async def test_history_send(self):
        _,s=await self.req('state');self.assertEqual(len(s['messages']),20);first=s['messages'][0]['id'];room=s['room']
        _,older=await self.req('older',{'room':room});self.assertLess(older['messages'][0]['id'],first)
        _,new=await self.req('send',{'room':room,'text':'Olá!'});self.assertEqual(new['state']['messages'][-1]['text'],'Olá!')
        self.assertEqual((await self.req('send',{'room':'other','text':'Não'}))[0],409)
    async def test_auth(self):
        self.client.session.cookie_jar.clear();self.assertEqual((await self.client.post('/api/state',json={})).status,401);self.assertEqual((await self.client.get('/api/image/demo-image')).status,401)
    async def test_remember_and_logout(self):
        r=await self.client.get('/api/session');self.assertEqual(r.status,200)
        cookie=self.client.session.cookie_jar.filter_cookies(self.client.make_url('/'))['cardcord_demo'].value
        r=await self.client.post('/api/logout',json={});self.assertEqual(r.status,200);self.assertFalse(self.sessions.valid(cookie));self.assertEqual((await self.client.get('/api/session')).status,401)
    async def test_cross_origin(self):
        r=await self.client.post('/api/state',json={},headers={'Origin':'https://evil.example','Sec-Fetch-Site':'cross-site'});self.assertEqual(r.status,403)
    async def test_cookie_flags(self):
        r=await self.client.post('/api/pair',json={'pin':'123456','remember':True});c=r.cookies['cardcord_demo'];self.assertTrue(c['httponly']);self.assertEqual(c['samesite'],'Strict');self.assertEqual(int(c['max-age']),2592000);self.assertNotIn(c.value,await r.text())
    def test_persistent_sessions(self):
        with tempfile.TemporaryDirectory() as directory:
            db=Path(directory)/'s.sqlite3';s=Sessions(db,'DEMO','000001');token,_=s.issue('000001',True);s.close();s=Sessions(db,'DEMO','999999');self.assertTrue(s.valid(token));self.assertNotEqual(s.pin,'000001');s.revoke(token);self.assertFalse(s.valid(token));s.close()
    def test_pin_lockout(self):
        a=Sessions(':memory:','DEMO','123456')
        try:
            for _ in range(4):
                with self.assertRaises(Problem) as e:a.issue('000000',True)
                self.assertEqual(e.exception.status,401)
            with self.assertRaises(Problem) as e:a.issue('000000',True)
            self.assertEqual(e.exception.status,429)
            with self.assertRaises(Problem) as e:a.issue('123456',True)
            self.assertEqual(e.exception.status,429)
        finally:a.close()
    async def test_image_only_on_demand(self):
        _,state=await self.req('state');self.assertTrue(any(m['attachments'] for m in state['messages']));self.assertNotIn('data:image',str(state));r=await self.client.get('/api/image/demo-image?size=card',headers=self.auth);self.assertEqual(r.status,200);self.assertTrue(Image.open(io.BytesIO(await r.read())).width<=240)
        self.assertEqual((await self.client.get('/api/image/nope',headers=self.auth)).status,404)
    async def test_switch_session(self):
        _,s=await self.req('state');_,n=await self.req('open',{'path':s['links'][1]['path']});self.assertNotEqual(s['room'],n['room']);self.assertEqual((await self.req('open',{'path':'https://evil.example'}))[0],400)
    def test_reply_regression(self):
        if not shutil.which('node'):self.skipTest('Node.js não instalado')
        result=subprocess.run(['node',str(Path(__file__).with_name('test_reader.js'))],input=READ_JS,text=True,capture_output=True,timeout=10)
        self.assertEqual(result.returncode,0,result.stderr)
    def test_urls(self):
        self.assertTrue(discord_route('https://discord.com/channels/@me/123456789012345678'));self.assertFalse(discord_route('https://discord.com.evil.test/channels/@me'));self.assertFalse(discord_route('https://discord.com/login'));self.assertTrue(image_url_ok('https://cdn.discordapp.com/attachments/123/456/a.png?x=1'));self.assertFalse(image_url_ok('https://cdn.discordapp.com.evil.test/attachments/123/a.png'));self.assertFalse(image_url_ok('https://cdn.discordapp.com/attachments/123/a.exe'))

class Browser(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.p=await async_playwright().start()
        try:
            self.browser=await self.p.chromium.launch(headless=True,executable_path=None if os.environ.get('CARDCORD_REQUIRE_BROWSER_TESTS') else (shutil.which('chromium') or None))
        except Exception as e:
            await self.p.stop()
            if os.environ.get('CARDCORD_REQUIRE_BROWSER_TESTS'):raise
            self.skipTest('Chromium indisponível: '+str(e).splitlines()[0])
        self.sessions=Sessions(':memory:','DEMO','123456');self.client=TestClient(TestServer(make_app(Demo(),self.sessions,'DEMO')));await self.client.start_server()
    async def asyncTearDown(self):await self.client.close();self.sessions.close();await self.browser.close();await self.p.stop()
    async def test_web_mobile(self):
        p=await self.browser.new_page(viewport={'width':390,'height':740},is_mobile=True,has_touch=True);await p.goto(str(self.client.make_url('/')));await p.locator('#key').fill('123456');await p.locator('#auth button').click();await p.locator('#app').wait_for(state='visible');await p.locator('.msg').first.wait_for();await p.reload();await p.locator('.msg').first.wait_for();await p.locator('.reply-preview').first.wait_for();before=await p.locator('.msg').count();await p.locator('#old').click();await p.wait_for_function('document.querySelectorAll(".msg").length > 20');self.assertGreater(await p.locator('.msg').count(),before);await p.locator('#bottom').click();await p.locator('#send').wait_for();await p.locator('#draft').fill('Teste real da interface');await p.locator('#send').click();await p.get_by_text('Teste real da interface',exact=True).wait_for();await p.locator('.attachment').first.click();await p.wait_for_function('document.getElementById("image").naturalWidth>0');self.assertTrue(await p.locator('#viewer').is_visible());await p.locator('#closeImage').click();await p.locator('#menu').click();await p.get_by_role('button',name='Gabriel [demo]',exact=True).click();await p.get_by_role('heading',name='Gabriel [demo]',exact=True).wait_for();await p.close()
    async def test_relay_dom(self):
        p=await self.browser.new_page();await p.route('https://discord.com/channels/@me/123456789012345678',lambda route:route.fulfill(content_type='text/html',body='''<html><body><a href="/channels/@me/123456789012345678">Alice</a><main><h1>Alice</h1><li id="chat-messages-123456789012345678-123456789012345679"><div id="message-reply-context-123456789012345679"><span class="username_abc">Bob</span><span class="repliedTextContent_abc">Texto citado</span></div><h3 id="message-username-123456789012345679">Alice</h3><div id="message-content-123456789012345679">Olá de teste</div><time datetime="2026-12-06T12:00:00Z"></time><a href="https://cdn.discordapp.com/attachments/123/456/test.png?x=1">imagem</a></li></main></body></html>'''));await p.goto('https://discord.com/channels/@me/123456789012345678');r=Relay(p);s=await r.call('state',{});self.assertEqual(s['messages'][0]['text'],'Olá de teste');self.assertEqual(s['messages'][0]['author'],'Alice');self.assertEqual(s['messages'][0]['reply']['author'],'Bob');self.assertEqual(s['messages'][0]['reply']['text'],'Texto citado');self.assertEqual(len(s['messages'][0]['attachments']),1);self.assertNotIn('cdn.discordapp.com',str(s));await p.close()
if __name__=='__main__':unittest.main(verbosity=2)
