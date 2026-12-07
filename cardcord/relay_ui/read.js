// CardCord — Created by Ryuto.
() => {
 const clean=s=>(s||'').replace(/\s+/g,' ').trim();
 const visible=e=>!!(e&&e.getClientRects().length&&getComputedStyle(e).visibility!=='hidden');
 const anchors=[...document.querySelectorAll('a[href^="/channels/"]')];
 const links=[];const seen=new Set();
 for(const a of anchors){const path=a.getAttribute('href');if(!/^\/channels\/(?:@me|\d{15,22})(?:\/\d{15,22})?\/?$/.test(path)||seen.has(path)||!visible(a))continue;
  // Ignore message content links and collect navigation links only.
  if(a.closest('[id^="chat-messages-"], [id^="message-content-"]')) continue;
  const label=clean(a.getAttribute('aria-label')||a.innerText||a.getAttribute('title')||a.querySelector('[aria-label]')?.getAttribute('aria-label')||a.querySelector('img')?.alt||'');
  if(!label)continue;seen.add(path);links.push({path,label:label.slice(0,100)});if(links.length>=120)break;
 }
 const messages=[];let previousName='',previousTag='';
 const replySelector='[id^="message-reply-context-"], [class*="repliedMessage_"], [class*="repliedTextPreview_"], [class*="replyContext_"]';
 const inReply=el=>!!el?.closest(replySelector);
 const tagSelector='[class*="clanTag_"], [class*="guildTag_"], [class*="serverTag_"], [class*="chipletContainer_"]';
 const nameOf=el=>clean(el?.innerText||el?.textContent||'').slice(0,100);
 // Prefer explicit tag elements in the author's own heading, never a reply or
 // an arbitrary adjacent icon/role. Read the visible text only.
 const tagOf=el=>{
  if(!el)return '';
  const heading=el.closest('h3')||el;
  const tag=[...heading.querySelectorAll(tagSelector)].find(t=>visible(t)&&!inReply(t)&&clean(t.innerText||t.textContent));
  return clean(tag?.innerText||tag?.textContent).slice(0,12);
 };
 const plainName=el=>{
  if(!el)return '';
  const tag=tagOf(el),name=nameOf(el);
  // If the username wrapper includes the tag, remove only an explicitly
  // identified trailing tag; do not guess based on words in a username.
  const own=el.querySelector(tagSelector);
  return tag&&own&&name.endsWith(tag)?name.slice(0,-tag.length).trim():name;
 };
 const els=[...document.querySelectorAll('[id^="chat-messages-"]')].filter(e=>/^chat-messages-(?:\d+-)?\d+$/.test(e.id)&&visible(e));
 for(const e of els.slice(-80)){
  const id=e.id.split('-').pop();
  const c=e.querySelector('[id="message-content-'+id+'"]');
  // A reply preview can contain its own username before the actual message header.
  // Resolve only the exact ID or semantic reference to the message's real header.
  let author=e.querySelector('[id="message-username-'+id+'"]');
  if(inReply(author))author=null;
  if(!author){
   const refs=new Set();
   for(const label of [e,...e.querySelectorAll('[aria-labelledby]')]){
    if(inReply(label))continue;
    for(const ref of (label.getAttribute('aria-labelledby')||'').split(/\s+/)){
     if(!/^message-username-\d+$/.test(ref))continue;
     const candidate=document.getElementById(ref);
     if(candidate&&!inReply(candidate)&&visible(candidate))refs.add(candidate);
    }
   }
   if(refs.size===1)author=[...refs][0];
  }
  if(!author){
   // Some versions omit IDs on the actual h3. Never fall back to a quoted username.
   const candidates=[...e.querySelectorAll('h3 [class*="username_"], h3[id^="message-username-"]')].filter(x=>!inReply(x));
   if(candidates.length===1)author=candidates[0];
  }
  const time=[...e.querySelectorAll('time')].find(t=>!inReply(t));const stamp=time?.getAttribute('datetime')||'';
  const content=(!inReply(c)?c?.innerText||'':'').slice(0,4000); const attachments=[];const urls=new Set();
  const reply=e.querySelector('[id^="message-reply-context-"], [class*="repliedMessage_"], [class*="replyContext_"]');
  let actual=plainName(author), tag=tagOf(author);
  if(!actual&&!reply&&!e.querySelector('h3')){
   const row=e.matches('[class*="message_"]')?e:e.querySelector('[class*="message_"][aria-labelledby], [class*="cozyMessage_"], [class*="compactMessage_"]');
   // Inherit only an explicitly grouped continuation, never an ambiguous reply.
   const classes=row?.className||'';
   if(typeof classes==='string'&&/cozyMessage_|compactMessage_/.test(classes)&&!/groupStart_/.test(classes)){actual=previousName;tag=previousTag;}
  }
  previousName=actual;previousTag=tag;
  let quote=null;
  if(reply){
   const who=reply.querySelector('[class*="username_"], [id^="message-username-"]');
   const preview=reply.querySelector('[class*="repliedTextContent_"], [class*="repliedTextPreview_"], [class*="repliedText_"], [id^="message-content-"]');
   const quotedName=nameOf(who),quotedText=clean(preview?.innerText||preview?.textContent||'').slice(0,280);
   quote={author:quotedName||'Mensagem anterior',text:quotedText};
  }
  for(const a of e.querySelectorAll('a[href], img[src]')){
   if(inReply(a))continue;
   const url=(a.tagName==='IMG'?a.currentSrc||a.src:a.href)||'';
   if(!/^https:\/\/(?:cdn\.discordapp\.com|media\.discordapp\.net)\/attachments\//.test(url)||urls.has(url.split('?')[0]))continue;
   urls.add(url.split('?')[0]);let name='Anexo';try{name=decodeURIComponent(new URL(url).pathname.split('/').pop())}catch{}
   attachments.push({url,name:name.slice(0,120)});if(attachments.length>=5)break;
  }
  if(content||attachments.length)messages.push({id,author:(actual||'Autor não identificado')+(tag?', T:'+tag:''),author_name:actual||'Autor não identificado',tag,time:stamp,text:content,attachments,reply:quote});
 }
 const header=document.querySelector('main h1, main h2, [role="main"] h1, [role="main"] h2');
 const title=clean(header?.innerText)||links.find(x=>x.path===location.pathname)?.label||'Conversa atual';
 return {room:location.pathname,title:title.slice(0,100),links,messages};
}
