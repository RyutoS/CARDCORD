import sys,time,unittest,contextlib,io
from pathlib import Path
from unittest.mock import AsyncMock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from cardcord.relay import Relay, Problem, COMPOSER_SELECTORS, COMPOSER_SAFE_JS, COMPOSER_TEXT_JS, _new_rendered_message

ROOM='/channels/@me/123456789012345678'
def snowflake(t):return str((int(t)-1420070400000)<<22)
class Editor:
    def __init__(self,page,safe=True):self.page=page;self.safe=safe;self.text='';self.focused=False;self.rich=False
    async def evaluate(self,script,**kw):
        if script==COMPOSER_SAFE_JS:return self.safe
        assert script==COMPOSER_TEXT_JS
        return {'text':self.text,'rich':self.rich,'focused':self.focused}
    async def click(self,**kw):self.focused=True
class Locator:
    def __init__(self,items):self.items=items
    async def count(self):return len(self.items)
    def nth(self,i):return self.items[i]
class Keyboard:
    def __init__(self,page):self.page=page;self.enters=0;self.inserts=0
    async def insert_text(self,text):
        self.inserts+=1
        if self.page.accept_text:self.page.editor.text=text
    async def press(self,key):
        assert key=='Enter';self.enters+=1
        if self.page.confirm:
            self.page.sent=self.page.editor.text
            self.page.editor.text=''
class Page:
    def __init__(self):
        self.url='https://discord.com'+ROOM;self.editor=Editor(self);self.search=Editor(self,False)
        self.keyboard=Keyboard(self);self.accept_text=True;self.confirm=True;self.sent=''
        self.candidates={COMPOSER_SELECTORS[0]:[self.editor],COMPOSER_SELECTORS[3]:[self.editor,self.search]}
    def is_closed(self):return False
    def locator(self,selector):return Locator(self.candidates.get(selector,[]))
class SendRegression(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.p=Page();self.r=Relay(self.p)
        self.oldid=snowflake(time.time()*1000-60000)
        self.r.snapshot=AsyncMock(side_effect=self.snapshot)
    def snapshot(self):
        msgs=[{'id':self.oldid,'text':'teste'}]
        if self.p.sent:msgs.append({'id':snowflake(time.time()*1000),'text':self.p.sent})
        return {'room':ROOM,'messages':msgs}
    async def send(self,text='teste'):
        with patch('cardcord.relay.asyncio.sleep',new=AsyncMock()),contextlib.redirect_stdout(io.StringIO()):
            return await self.r.call('send',{'room':ROOM,'text':text})
    async def test_selects_composer_and_confirms_visible_message(self):
        result=await self.send('mn to testando um projeto novo')
        self.assertIn('apareceu',result['note'])
        self.assertEqual(self.p.keyboard.enters,1)
    async def test_existing_draft_preserved(self):
        self.p.editor.text='rascunho anterior'
        with self.assertRaisesRegex(Problem,'rascunho'):
            await self.send()
        self.assertEqual(self.p.keyboard.enters,0)
        self.assertEqual(self.p.editor.text,'rascunho anterior')
    async def test_ambiguous_composer_aborts(self):
        self.p.candidates[COMPOSER_SELECTORS[0]].append(Editor(self.p))
        with self.assertRaisesRegex(Problem,'Mais de um'):
            await self.send()
        self.assertEqual(self.p.keyboard.inserts,0)
    async def test_typing_failure_never_presses_enter(self):
        self.p.accept_text=False
        with self.assertRaisesRegex(Problem,'Texto não confirmado'):
            await self.send()
        self.assertEqual(self.p.keyboard.enters,0)
    async def test_old_matching_message_not_confirmation_and_no_retry(self):
        self.p.confirm=False
        with self.assertRaisesRegex(Problem,'não apareceu'):
            await self.send('teste')
        self.assertEqual(self.p.keyboard.enters,1)
    def test_old_snowflake_rejected(self):
        self.assertFalse(_new_rendered_message(self.snapshot(),set(),'teste',int(time.time()*1000)))

if __name__=='__main__':unittest.main()
