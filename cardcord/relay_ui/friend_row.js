// CardCord — Created by Ryuto.
row => {
 const shown = e => !!(e && e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden');
 const clean = s => (s || '').replace(/\s+/g, ' ').trim();
 const first = selector => [...row.querySelectorAll(selector)].find(shown);
 if (!shown(row)) return null;
 const name = clean(first('[class*="username_"], [class*="displayName_"]')?.innerText);
 if (!name) return null;
 const handle = clean(first('[class*="discriminator_"], [class*="userTag_"]')?.innerText);
 const statuses = new Map([
  ['online','online'],['available','online'],['disponível','online'],['disponivel','online'],
  ['idle','idle'],['ausente','idle'],['do not disturb','dnd'],['não perturbe','dnd'],['nao perturbe','dnd'],
  ['offline','offline'],['invisible','offline'],['invisível','offline']
 ]);
 let status = '';
 for (const node of [row, ...row.querySelectorAll('[aria-label], [title], [class*="status_"], [class*="subtext_"]')]) {
  if (!shown(node)) continue;
  for (const raw of [node.getAttribute('aria-label'),node.getAttribute('title'),node.matches('[class*="status_"], [class*="subtext_"]')?node.innerText:'']) {
   const label = clean(raw).toLowerCase();
   if (statuses.has(label)) { status = statuses.get(label); break; }
  }
  if (status) break;
 }
 const button = [...row.querySelectorAll('[aria-label], [title]')].find(e=>shown(e)&&!e.disabled&&e.getAttribute('aria-disabled')!=='true'&&['message','send message','mensagem','enviar mensagem'].some(v=>[e.getAttribute('aria-label'),e.getAttribute('title')].some(t=>clean(t).toLowerCase()===v)));
 return {name:name.slice(0,100),handle:handle.slice(0,100),status,canMessage:!!button};
}
