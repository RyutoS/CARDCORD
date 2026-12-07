// CardCord - Created by Ryuto.
el => {
 const copy=el.cloneNode(true);
 for(const n of copy.querySelectorAll('[data-slate-placeholder], [data-slate-zero-width]'))n.remove();
 return {text:(copy.textContent||'').replace(/[\u200b\ufeff]/g,''),
 rich:!!copy.querySelector('[data-slate-void="true"]'),
 focused:el===document.activeElement||el.contains(document.activeElement)};
}
