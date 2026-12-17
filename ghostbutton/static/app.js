const $=id=>document.getElementById(id);let report=null,session=null;function node(tag,cls='',text=''){const e=document.createElement(tag);e.className=cls;e.textContent=text;return e}async function getSession(){if(!session){const r=await fetch('/api/session');if(!r.ok)throw Error('Session unavailable');session=await r.json()}return session}
function renderIssues(){const f=$('filter').value;$('issues').replaceChildren();const items=report.issues.filter(i=>f==='all'||i.severity===f);if(!items.length)$('issues').append(node('p','','No matching findings.'));for(const i of items){const e=node('div','finding '+i.severity);e.append(node('span','tag',i.severity),node('strong','',i.title),node('small','',i.evidence),node('small','',i.selector||i.url));$('issues').append(e)}}
function render(r){report=r;$('results').hidden=false;$('target').textContent=r.url;$('score').textContent=r.score??'—';$('ring').style.setProperty('--value',(r.score??0)+'%');$('ring').style.setProperty('--ringcolor',r.score===null?'#949cad':r.score>=85?'#64e8ad':r.score>=60?'#f6bf75':'#ff7e8a');$('verdict').textContent=r.score===null?'Scan incomplete':r.counts.error?'Observed failures':r.issues.length?'Review recommended':'No issues observed';$('scoredetail').textContent='Heuristic only, not release certification.';for(const [id,key] of [['errors','error'],['warnings','warning'],['reviews','review']])$(id).textContent=r.counts[key];$('filter').value='all';renderIssues();renderObservations(r);$('checks').replaceChildren();for(const c of r.checks){const el=node('div','check '+c.status);const text=node('div');text.append(node('strong','',c.name),node('small','',c.detail));el.append(node('span','',c.status==='passed'?'✓':c.status==='failed'?'×':'–'),text);$('checks').append(el)}$('limits').replaceChildren(...r.limitations.map(x=>node('li','',x)));$('capture').hidden=!r.screenshot;$('nocapture').hidden=!!r.screenshot;if(r.screenshot)$('capture').src=r.screenshot;else $('capture').removeAttribute('src');$('results').scrollIntoView({behavior:'smooth',block:'start'})}
$('scanform').addEventListener('submit',async e=>{e.preventDefault();$('run').disabled=true;$('demo').disabled=true;$('playground').disabled=true;$('status').textContent='Scanning in a real browser…';try{const s=await getSession();const res=await fetch('/api/scan',{method:'POST',headers:{'Content-Type':'application/json','X-Ghost-Token':s.token},body:JSON.stringify({url:$('url').value,probe:$('probe').checked,authorized:$('auth').checked})});const r=await res.json();if(!res.ok)throw Error(r.error);render(r);$('status').textContent='Scan complete'}catch(err){$('status').textContent=err.message}finally{$('run').disabled=false;$('demo').disabled=false;$('playground').disabled=false}});
$('demo').addEventListener('click',async()=>{try{const s=await getSession();$('url').value=s.demo_url;$('auth').checked=true;$('probe').checked=true;$('scanform').requestSubmit()}catch(e){$('status').textContent=e.message}});
$('filter').addEventListener('change',renderIssues);
$('export').addEventListener('click',()=>{const {screenshot,...r}=report;const url=URL.createObjectURL(new Blob([JSON.stringify(r,null,2)],{type:'application/json'}));const a=node('a');a.href=url;a.download='ghostbutton-report.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)});
$('copy').addEventListener('click',async()=>{const brief=['Audit '+report.url,'Review the following evidence. Verify suspected issues before fixing.',...report.issues.map(i=>'- ['+i.severity+'] '+i.title+'\n  '+i.evidence+'\n  URL: '+i.url+(i.selector?'\n  Selector: '+i.selector:''))].join('\n');try{await navigator.clipboard.writeText(brief);$('copymsg').textContent=' Copied.'}catch(e){$('copymsg').textContent=' Clipboard unavailable; export JSON instead.'}});

$('playground').addEventListener('click',async()=>{try{const s=await getSession();$('url').value=s.playground_url;$('auth').checked=true;$('probe').checked=true;$('scanform').requestSubmit()}catch(e){$('status').textContent=e.message}});
function renderObservations(r){
  const items=r.observations||[], visuals=r.visuals||{}, target=$('observation-list');
  target.replaceChildren();$('observation-empty').hidden=items.length>0;
  for(const o of items){
    const card=node('details','observation '+o.status);
    const summary=node('summary');
    summary.append(node('span','observation-status',o.status.toUpperCase()),node('strong','',o.label),node('small','',o.viewport+' · '+o.classification.replaceAll('_',' ')));
    card.append(summary);
    for(const [label,value] of [['Expected',o.expected],['Actual',o.actual],['Investigation',o.recommendation],['Selector',o.selector||'Page']]){
      const p=node('p','observation-line');p.append(node('strong','',label+': '),document.createTextNode(value));card.append(p);
    }
    const network=o.network||[],errors=[...(o.runtime_errors||[]),...(o.console_errors||[])];
    card.append(node('h3','','Network activity'));
    if(!network.length)card.append(node('p','','No relevant requests observed.'));
    for(const n of network)card.append(node('small','observation-log',n.method+' '+n.url+' — '+(n.status??n.state)+(n.failure?' ('+n.failure+')':'')));
    card.append(node('h3','','Console and runtime errors'));
    if(!errors.length)card.append(node('p','','None observed.'));
    for(const e of [...new Set(errors)])card.append(node('small','observation-log',e));
    const images=node('div','observation-images');
    for(const [label,id] of [['Before',o.before_evidence],['After / observed',o.visual_evidence]]){
      const src=visuals[id];
      if(typeof src==='string'&&src.startsWith('data:image/jpeg;base64,')){
        const fig=node('figure');const img=node('img');img.src=src;img.alt=label+' browser screenshot';img.loading='lazy';fig.append(img,node('figcaption','',label));images.append(fig);
      }
    }
    if(images.childElementCount)card.append(images);else card.append(node('p','','Screenshot unavailable.'));
    target.append(card);
  }
}
