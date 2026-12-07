// CardCord — Created by Ryuto.
() => {
 const tab = tabInfo();
 const rows = [...document.querySelectorAll('[class*="peopleListItem_"]')].map((row,index)=> {
  const item=rowInfo(row);
  return item?{...item,index}:null;
 }).filter(Boolean);
 // Never mark offline or unverified entries as active on an unfiltered page.
 return {onlineTab:tab.selected,rows:rows.filter(r=>r.status==='online'||r.status==='idle'||r.status==='dnd'||(tab.selected&&!r.status))};
}
