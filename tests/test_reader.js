// Minimal synthetic DOM with selector semantics for the reader regression.
// Run via test_alpha.py. No external accounts, network or browser needed.
const fs=require('fs'),vm=require('vm'),assert=require('assert/strict');
class El {
 constructor(tag,attrs={},text='',children=[]){this.tagName=tag.toUpperCase();this.attrs=attrs;this.id=attrs.id||'';this.className=attrs.class||'';this.textContent=this.innerText=text;this.children=children;for(const x of children)x.parentElement=this;}
 getAttribute(k){return this.attrs[k]??null;}
 getClientRects(){return this.attrs.hidden?[ ]:[1];}
 matches(selector){return selector.split(',').some(part=>this.matchOne(part.trim()));}
 matchOne(s){const parts=s.split(/\s+(?![^\[]*\])/);if(parts.length>1){const last=parts.pop();if(!this.matchOne(last))return false;let p=this.parentElement;const prev=parts.join(' ');while(p){if(p.matchOne(prev))return true;p=p.parentElement;}return false;}const tag=s.match(/^[a-z][a-z0-9]*/i);if(tag&&this.tagName!==tag[0].toUpperCase())return false;const attrs=[...s.matchAll(/\[([\w-]+)(?:([\^*]?=)"([^"]*)")?\]/g)];for(const [,name,op,value] of attrs){const a=this.getAttribute(name);if(a===null)return false;if(op==='='&&a!==value)return false;if(op==='^='&&!a.startsWith(value))return false;if(op==='*='&&!a.includes(value))return false;}return true;}
 closest(s){let e=this;while(e){if(e.matches(s))return e;e=e.parentElement;}return null;}
 querySelectorAll(s){const result=[];const visit=e=>{for(const child of e.children){if(child.matches(s))result.push(child);visit(child);}};visit(this);return result;}
 querySelector(s){return this.querySelectorAll(s)[0]||null;}
}
const id=n=>String(100000000000000000n+BigInt(n));
const name=(n,who)=>new El('h3',{id:'message-username-'+id(n),class:'username_real'},who);
const content=(n,message)=>new El('div',{id:'message-content-'+id(n)},message);
const quote=(n,who,text)=>new El('div',{id:'message-reply-context-'+id(n),class:'repliedMessage_abc'},'',[new El('span',{class:'username_quote'},who),new El('div',{class:'repliedTextContent_abc'},text),new El('time',{datetime:'2000-01-01'})]);
const row=(n,children,labels='')=>new El('li',{id:'chat-messages-'+id(99)+'-'+id(n),'aria-labelledby':labels},'',children);
const doc=new El('html',{},'',[
 row(1,[name(1,'Alice'),content(1,'Mensagem original')]),
 row(2,[quote(2,'Alice','Mensagem original'),name(2,'Bob'),content(2,'Resposta de Bob'),new El('time',{datetime:'2026-12-07'})]),
 row(3,[content(3,'Segunda mensagem de Bob')],'message-username-'+id(2)+' message-content-'+id(3)),
 row(4,[quote(4,'Bob','Segunda mensagem'),content(4,'Resposta sem autor disponível')]),
 row(5,[new El('div',{class:'cozyMessage_abc message_abc','aria-labelledby':'message-username-'+id(2)},'',[content(5,'Continuação com referência')])]),
 row(6,[new El('div',{class:'cozyMessage_abc message_abc'},'',[content(6,'Continuação agrupada')])]),
 row(7,[new El('div',{class:'cozyMessage_abc groupStart_abc message_abc'},'',[content(7,'Novo grupo sem cabeçalho')])]),
 row(8,[new El('h3',{},'',[
  new El('span',{id:'message-username-'+id(8),class:'username_x'},'Carol'),
  new El('span',{class:'clanTag_x'},'RYUT')
 ]),content(8,'Com tag')]),
 row(9,[new El('div',{class:'cozyMessage_x message_x'},'',[content(9,'Continuação com tag')])])
]);
doc.getElementById=x=>doc.querySelector('[id="'+x+'"]');
const script=fs.readFileSync(0,'utf8');const read=vm.runInNewContext(script,{document:doc,location:{pathname:'/channels/@me/'+id(99)},getComputedStyle:()=>({visibility:'visible'}),URL});const messages=read().messages;
assert.equal(messages.length,9);
assert.equal(messages[0].author,'Alice');assert.equal(messages[1].author,'Bob');assert.equal(messages[1].reply.author,'Alice');assert.equal(messages[1].reply.text,'Mensagem original');assert.equal(messages[1].time,'2026-12-07');assert.equal(messages[2].author,'Bob');assert.equal(messages[3].author,'Autor não identificado');assert.equal(messages[4].author,'Bob');assert.equal(messages[5].author,'Bob');assert.equal(messages[6].author,'Autor não identificado');
assert.equal(messages[7].author,'Carol, T:RYUT');
assert.equal(messages[7].author_name,'Carol');
assert.equal(messages[7].tag,'RYUT');
assert.equal(messages[8].author,'Carol, T:RYUT');
console.log('Regressão aprovada: autor real, citação, horário, agrupamento e autoria ambígua.');

if(process.argv[2]){
 const item=(name,status,hidden=false)=>new El('div',{class:'peopleListItem_abc',...(hidden?{hidden:'yes'}:{})},'',[
  new El('span',{class:'username_abc'},name),
  new El('span',{'aria-label':status},''),
  new El('button',{'aria-label':'Message'},'Mensagem')]);
 const online=new El('div',{role:'tab','aria-selected':'true'},'Online — 3');
 const friends=new El('html',{},'',[
  online,item('Alice','Online'),item('Bob','Ausente'),item('Carol','Do Not Disturb'),
  item('Daniel','Offline'),item('Eve','Online',true),item('Frank','')]);
 const data=fs.readFileSync(process.argv[2],'utf8');
 const readFriends=vm.runInNewContext(data,{document:friends,getComputedStyle:()=>({visibility:'visible'})});
 let active=readFriends();
 assert.equal(active.onlineTab,true);
 assert.equal(JSON.stringify(active.rows.map(r=>[r.name,r.status])),JSON.stringify([['Alice','online'],['Bob','idle'],['Carol','dnd'],['Frank','']]));
 assert.ok(active.rows.every(r=>r.canMessage));
 online.attrs['aria-selected']='false';
 active=readFriends();
 assert.equal(active.onlineTab,false);assert.equal(active.rows.length,3);
 console.log('Regressão de amigos: apenas ativos, ocultos/offline excluídos, estado desconhecido exige aba Online.');
}
