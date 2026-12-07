// CardCord — Created by Ryuto.
'use strict';
const $=id=>document.getElementById(id);
let room='',busy=false,connected=false,lastOlder=0,viewerUrl='',linksHash='',seen=new Map(),timer=null;
const list=$('messages'),history=$('history');
function isHome() {
  return room==='/channels/@me'||room==='/channels/@me/';
}
function syncControls() {
  for(const id of ['old','bottom','send','draft'])$(id).disabled=busy||isHome();
  $('refresh').disabled=busy;
}
function status(s) {
  $('status').textContent=s;
}
// Authenticated local API requests.
async function call(op,body= {},method='POST') {
  const options= {
    method,credentials:'same-origin',cache:'no-store'
  };
  if(method==='POST') {
    options.headers= {
      'Content-Type':'application/json'
    };
    options.body=JSON.stringify(body);
  }
const res=await fetch('/api/'+op,options);
  const data=await res.json();
  if(!res.ok) {
    if(res.status===401&&op!=='pair'&&op!=='session')disconnect();
    throw new Error(data.error||'Falha na conexão');
  }
return data;
}
// Local session state and polling.
function disconnect() {
  connected=false;
  clearInterval(timer);
  timer=null;
  room='';
  linksHash='';
  seen.clear();
  list.replaceChildren();
  $('links').replaceChildren();
  $('draft').value='';
  $('key').value='';
  $('title').textContent='Conversa';
  $('status').textContent='';
  $('app').hidden=true;
  $('login').hidden=false;
  if($('viewer').open)$('viewer').close();
}
async function connectedUI(data) {
  connected=true;
  $('login').hidden=true;
  $('app').hidden=false;
  $('key').value='';
  $('mode').textContent=data.mode==='DEMO'?'DEMO':'DISCORD';
  status('Aguardando conversa…');
  clearInterval(timer);
  timer=setInterval(()=> {
    if(connected&&!document.hidden&&!busy&&!$('viewer').open)run('state');
  },3500);
  await run('state', {}, {
    forceBottom:true
  });
}
async function autoConnect() {
  try {
    const data=await call('session', {},'GET');
    await connectedUI(data);
  }catch(e) {
    $('login').hidden=false;
  }
}
// Render messages as text, never inject untrusted HTML.
function node(m) {
  const e=document.createElement('article');
  e.className='msg';
  e.dataset.id=m.id;
  const meta=document.createElement('div');
  meta.className='meta';
  const name=document.createElement('strong');
  name.textContent=m.author;
  const time=document.createElement('time');
  if(m.time) {
    const d=new Date(m.time);
    time.textContent=Number.isNaN(d.getTime())?'':d.toLocaleString('pt-BR', {
      day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'
    });
  }meta.append(name,time);
  e.append(meta);
  if(m.reply) {
    const quote=document.createElement('div');
    quote.className='reply-preview';
    const label=document.createElement('strong');
    label.textContent='↳ Em resposta a '+(m.reply.author||'mensagem anterior');
    quote.append(label);
    if(m.reply.text) {
      const text=document.createElement('div');
      text.textContent=m.reply.text;
      quote.append(text);
    }e.append(quote);
  }
if(m.text) {
    const p=document.createElement('div');
    p.textContent=m.text;
    e.append(p);
  }
for(const a of m.attachments||[]) {
    const b=document.createElement('button');
    b.className='attachment';
    b.textContent='[IMG] '+a.name+' · abrir';
    b.onclick=()=>openImage(a);
    e.append(b);
  }
return e;
}
// Preserve the scroll anchor when older messages arrive.
function draw(s, {
  forceBottom=false,older=false
}= {}) {
  if(!s||!Array.isArray(s.messages))return;
  const switched=room!==s.room;
  const atBottom=history.scrollHeight-history.scrollTop-history.clientHeight<45;
  let anchor=null,offset=0;
  if(!switched&&!forceBottom&&!atBottom) {
    for(const child of list.children) {
      if(child.getBoundingClientRect().bottom>=history.getBoundingClientRect().top) {
        anchor=child.dataset.id;
        offset=child.getBoundingClientRect().top-history.getBoundingClientRect().top;
        break;
      }
    }
  }
if(switched) {
    room=s.room;
    seen.clear();
    list.replaceChildren();
    $('draft').value='';
  }
const signature=JSON.stringify(s.links)+room;
  if(signature!==linksHash) {
    linksHash=signature;
    $('links').replaceChildren();
    for(const c of s.links||[]) {
      const b=document.createElement('button');
      b.textContent=c.label;
      b.classList.toggle('selected',c.path===room);
      b.onclick=()=>run('open', {
        path:c.path
      }, {
        forceBottom:true
      });
      $('links').append(b);
    }
  }$('title').textContent=s.title||'Conversa';
  const oldCount=seen.size;
  for(const m of s.messages) {
    const previous=seen.get(m.id);
    if(!previous||JSON.stringify(previous)!==JSON.stringify(m)) {
      seen.set(m.id,m);
      const old=[...list.children].find(x=>x.dataset.id===m.id);
      const n=node(m);
      if(old) {
        old.replaceWith(n);
      }else {
        const next=[...list.children].find(x=>x.dataset.id.length>m.id.length||(x.dataset.id.length===m.id.length&&x.dataset.id>m.id));
        if(next)list.insertBefore(n,next);
        else list.append(n);
      }
    }
  }
if(seen.size>400) {
    const children=[...list.children];
    const remove=older?children.slice(400):children.slice(0,children.length-400);
    for(const e of remove) {
      seen.delete(e.dataset.id);
      e.remove();
    }
  }
if(switched||forceBottom||(atBottom&&!older)) {
    history.scrollTop=history.scrollHeight;
  }else if(anchor) {
    const el=[...list.children].find(x=>x.dataset.id===anchor);
    if(el)history.scrollTop+=el.getBoundingClientRect().top-history.getBoundingClientRect().top-offset;
  }
return seen.size-oldCount;
}
// One user action at a time; never automatically re-send.
async function run(op,body= {},options= {}) {
  if(busy||!connected)return false;
  busy=true;
  for(const id of ['old','bottom','send','refresh'])$(id).disabled=true;
  try {
    const data=await call(op, {
      room,...body
    });
    $('mode').textContent=data.mode==='DEMO'?'DEMO':'DISCORD';
    const count=draw(data.state||data,options);
    if(op==='open'&&isHome())$('side').classList.add('open');
    else if(op==='open')$('side').classList.remove('open');
    if(op==='older') {
      lastOlder=Date.now();
      status(count>0?'Histórico carregado.':'Nenhuma mensagem nova nesta rolagem.');
    }else status(data.note||(data.state||data).note||'ONLINE · ALT+↑ histórico · / escrever');
    return true;
  }catch(e) {
    status(e.message);
    return false;
  }finally {
    busy=false;
    syncControls();
  }
}
$('auth').onsubmit=async e=> {
  e.preventDefault();
  $('loginError').textContent='Conectando…';
  $('pairButton').disabled=true;
  try {
    const data=await call('pair', {
      pin:$('key').value.trim(),remember:$('remember').checked
    });
    $('loginError').textContent='';
    await connectedUI(data);
  }catch(e) {
    $('loginError').textContent=e.message;
  }finally {
    $('pairButton').disabled=false;
  }
};
$('refresh').onclick=()=>run('state');
$('logout').onclick=async()=> {
  try {
    await call('logout');
    disconnect();
    $('loginError').textContent='Dispositivo desconectado.';
  }catch(e) {
    status('Não foi possível encerrar a sessão. Tente novamente.');
  }
};
$('menu').onclick=()=>$('side').classList.toggle('open');
$('old').onclick=()=>run('older', {}, {
  older:true
});
$('bottom').onclick=()=>run('bottom', {}, {
  forceBottom:true
});
history.addEventListener('scroll',()=> {
  if(!isHome()&&history.scrollTop<15&&history.scrollHeight>history.clientHeight+30&&Date.now()-lastOlder>1500&&!busy&&connected) {
    lastOlder=Date.now();run('older', {}, {
      older:true
    });
  }
}, {
  passive:true
});
$('composer').onsubmit=async e=> {
  e.preventDefault();
  const text=$('draft').value.trim();
  if(!text||busy||isHome())return;
  const ok=await run('send', {
    text
  }, {
    forceBottom:true
  });
  if(ok)$('draft').value='';
  else if(connected)status($('status').textContent+' · Confira antes de repetir o envio.');
};
// Attachments are fetched only when explicitly opened.
async function openImage(a) {
  $('imageName').textContent=a.name;
  $('imageStatus').textContent='Carregando…';
  $('image').removeAttribute('src');
  $('viewer').showModal();
  try {
    const r=await fetch('/api/image/'+encodeURIComponent(a.id), {
      credentials:'same-origin',cache:'no-store'
    });
    if(!r.ok) {
      const data=await r.json();
      throw new Error(data.error||'Imagem indisponível');
    }
const blob=await r.blob();
    if(!$('viewer').open)return;
    if(viewerUrl)URL.revokeObjectURL(viewerUrl);
    viewerUrl=URL.createObjectURL(blob);
    $('image').src=viewerUrl;
    $('imageStatus').textContent='';
  }catch(e) {
    $('imageStatus').textContent=e.message;
  }
}$('closeImage').onclick=()=>$('viewer').close();
$('viewer').onclose=()=> {
  if(viewerUrl) {
    URL.revokeObjectURL(viewerUrl);
    viewerUrl='';
  }$('image').removeAttribute('src');
};
document.addEventListener('keydown',e=> {
  if(!connected||$('viewer').open)return;
  if(e.key==='Escape') {
    $('side').classList.remove('open');$('draft').blur();return;
  }
  if(!isHome()&&e.altKey&&e.key==='ArrowUp') {
    e.preventDefault();run('older', {}, {
      older:true
    });return;
  }
  if(!isHome()&&e.altKey&&e.key==='ArrowDown') {
    e.preventDefault();run('bottom', {}, {
      forceBottom:true
    });return;
  }
  if(e.key==='/'&&!e.ctrlKey&&!e.metaKey&&!e.altKey&&!['INPUT','TEXTAREA'].includes(document.activeElement?.tagName)) {
    e.preventDefault();$('draft').focus();
  }
});
autoConnect();
