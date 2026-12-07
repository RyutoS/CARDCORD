// CardCord — Created by Ryuto.
() => {
 const normalize = s => (s || '').trim().toLowerCase().replace(/\s*[-—:(]?\s*\d+\)?\s*$/,'').trim();
 const labels = new Set(['online','disponíveis','disponiveis','on-line']);
 const all = [...document.querySelectorAll('[role="tab"], button, [role="button"]')];
 const tabs = all.filter(e=>e.getClientRects().length&&labels.has(normalize(e.getAttribute('aria-label') || e.innerText)));
 const selected = e => e.getAttribute('aria-selected')==='true'||e.getAttribute('aria-pressed')==='true'||/(?:^|\s)selected[_\s]/.test(typeof e.className==='string'?e.className:'');
 return {found:tabs.length===1,selected:tabs.length===1&&selected(tabs[0]),index:tabs.length===1?all.indexOf(tabs[0]):-1};
}
