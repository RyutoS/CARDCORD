import hashlib,hmac,io,json,secrets,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from aiohttp.test_utils import TestClient,TestServer
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from PIL import Image
from cardcord.demo import Demo
from cardcord.device import Crypto,Bridge,MAX_REPLY,ascii_text,prepare_keys,native_app,packed

class DeviceProtocol(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.key=bytes(range(32));self.provider=Demo()
        self.client=TestClient(TestServer(native_app(self.provider,self.key,'DEMO')))
        await self.client.start_server()
        self.challenge=await (await self.client.get('/device/challenge')).json()
        self.aad=b'CARDCORD4:'+bytes.fromhex(self.challenge['boot'])
        self.enc=AESGCM(hmac.digest(self.key,b'cardcord-v4-request','sha256'))
        self.dec=AESGCM(hmac.digest(self.key,b'cardcord-v4-response','sha256'))
    async def asyncTearDown(self):await self.client.close()
    def packet(self,op,**kw):
        nonce=secrets.token_bytes(12)
        return nonce+self.enc.encrypt(nonce,packed({'op':op,'ts':self.challenge['time'],**kw}),self.aad)
    async def raw(self,p):
        res=await self.client.post('/device',data=p,headers={'Content-Type':'application/octet-stream'})
        body=await res.read()
        if res.status==200:body=self.dec.decrypt(p[:12],body,self.aad)
        return res.status,body
    async def cmd(self,op,**kw):
        status,body=await self.raw(self.packet(op,**kw))
        self.assertEqual(status,200);self.assertEqual(body[0],0,body);return json.loads(body[1:])
    async def test_encrypted_state_history_detail_send(self):
        s=await self.cmd('state');room=s['room'];self.assertEqual(len(s['messages']),20)
        self.assertEqual(s['mode'],'DEMO');self.assertNotIn('cdn.discordapp',str(s))
        newest=s['messages'][-1];detail=await self.cmd('detail',room=room,id=newest['i'])
        self.assertEqual(detail['a'],newest['a']);self.assertEqual(detail['reply']['a'],'Voce')
        older=await self.cmd('older',room=room);self.assertLess(older['messages'][0]['i'],s['messages'][0]['i'])
        # Details of cached messages remain available after scrolling.
        self.assertEqual((await self.cmd('detail',room=room,id=newest['i']))['a'],newest['a'])
        latest=await self.cmd('bottom',room=room);self.assertEqual(latest['messages'][-1]['i'],newest['i'])
        sent=await self.cmd('send',room=room,text='Teste nativo')
        self.assertEqual(sent['messages'][-1]['t'],'Teste nativo')
        other=await self.cmd('open',path=s['links'][1]['p']);self.assertNotEqual(other['room'],room)
        status,err=await self.raw(self.packet('detail',room=room,id=newest['i']));self.assertEqual(status,200);self.assertEqual(err[0],1)
    async def test_image_on_demand_and_membership(self):
        s=await self.cmd('state');m=next(x for x in s['messages'] if x['f']);room=s['room']
        d=await self.cmd('detail',room=room,id=m['i']);self.assertEqual(d['files'][0]['i'],'demo-image')
        status,img=await self.raw(self.packet('image',room=room,id=m['i'],file=d['files'][0]['i']))
        self.assertEqual(status,200);self.assertEqual(img[0],2)
        im=Image.open(io.BytesIO(img[1:]));self.assertLessEqual(im.width,240);self.assertLessEqual(im.height,135)
        _,err=await self.raw(self.packet('image',room=room,id=s['messages'][-1]['i'],file='demo-image'));self.assertEqual(err[0],1)
    async def test_replay_and_tampering(self):
        p=self.packet('state')
        self.assertEqual((await self.raw(p))[0],200)
        self.assertEqual((await self.raw(p))[0],401)
        corrupt=bytearray(self.packet('state'));corrupt[-1]^=1
        self.assertEqual((await self.raw(bytes(corrupt)))[0],401)
        stale=self.packet('state',ts=1)
        self.assertEqual((await self.raw(stale))[0],401)
        wrong=Crypto(bytes(reversed(self.key)),'DISCORD')
        self.assertNotEqual(wrong.aad,self.aad)
        self.assertEqual((await self.raw(b'plain text'))[0],401)
    def test_key_persistence_and_rotation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);a=prepare_keys(root).read_text();v=json.loads(a)
            self.assertNotEqual(v['demo'],v['discord']);self.assertEqual(len(v['discord']),64)
            self.assertEqual(a,prepare_keys(root).read_text())
            self.assertNotEqual(a,prepare_keys(root,True).read_text())
    def test_size_and_ascii_bounds(self):
        self.assertEqual(ascii_text('Olá, João! 😀',80),'Ola, Joao! ?')
        bad='\\'*4000
        data={'room':'/channels/@me/'+'1'*22,'title':bad,
              'links':[{'path':'/channels/'+'1'*22+'/'+'2'*22,'label':bad} for _ in range(120)],
              'messages':[{'id':str(10**21+i),'author':bad,'text':bad,'attachments':[]} for i in range(80)]}
        result=Bridge(self.provider,'DEMO').compact(data)
        self.assertEqual(len(result['messages']),80)
        self.assertEqual(len(result['links']),120)
        self.assertLess(len(packed(result))+1,MAX_REPLY)
    def test_replay_across_restart(self):
        c=Crypto(self.key,'DEMO');packet=self.packet('state')
        with self.assertRaises(Exception):c.decode(packet)

if __name__=='__main__':unittest.main()
