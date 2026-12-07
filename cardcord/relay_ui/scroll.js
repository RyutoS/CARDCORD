// CardCord - Created by Ryuto.
() => {const item=[...document.querySelectorAll('[id^="chat-messages-"]')].find(e=>/^chat-messages-(?:\d+-)?\d+$/.test(e.id));if(!item)return null;
 for(let e=item.parentElement;e;e=e.parentElement){const s=getComputedStyle(e);if(/auto|scroll/.test(s.overflowY)&&e.clientHeight>60&&e.scrollHeight>e.clientHeight+2){const r=e.getBoundingClientRect();return {x:Math.max(1,Math.min(innerWidth-2,r.left+r.width/2)),y:Math.max(1,Math.min(innerHeight-2,r.top+r.height/2))};}}return null;}
