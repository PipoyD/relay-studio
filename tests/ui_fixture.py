"""Generate an isolated browser smoke-test page with fictitious API responses.

Run from repository root after scripts/prepare.ps1:
    python tests/ui_fixture.py --out path/to/fixture.html
Open the resulting page in a browser. The in-page result is independent of
Claude Code, real credentials, local history, and paid API requests.
"""
import argparse
from pathlib import Path

STUB = """<script>
window.fetch=async (url, opts)=>{
 const u=String(url);
 let v=u.includes('/api/sessions')?(window.fixtureSessions||[]):u.includes('/api/jobs')||u.includes('/api/mailbox')||u.includes('/api/outbox')?[]:
 u.includes('/api/preferences')?{contextWindows:{__default__:400000}}:
 u.includes('/api/instance')?{pid:1,product:'Relay Studio',prereqs:{checked:true,ok:false,python:{ok:true,url:'https://www.python.org/downloads/windows/'},git:{ok:false,url:'https://git-scm.com/downloads/win'}}}:
 u.includes('/api/resources')?{active:0,max_parallel:20,cpu_percent:0,ram_mb:65,agent_cpu_percent:0,agent_ram_mb:0,agent_processes:0}:{ok:true};
 return {ok:true,json:async()=>v};
};
window.addEventListener('error',e=>{document.body.dataset.testError=e.message});
window.addEventListener('unhandledrejection',e=>{document.body.dataset.testError=String(e.reason)});
</script>"""

TEST = """setTimeout(async()=>{
 let report=document.createElement('div');
 report.style.cssText='position:fixed;z-index:9999;top:10px;left:45%;background:#21392f;color:#fff;padding:12px;border-radius:8px';
 document.body.append(report);
 try {
  if($('contextMenu').nextElementSibling!==$('send')||!$('contextMenu').closest('.composebar'))throw Error('context not beside send');
  if(!$('contextMenu').textContent.includes('400k'))throw Error('default context missing');
  sessionList=[{id:'sample',title:'Fixture one',cwd:'C:/fixture',project:'C:/fixture',projectName:'Fixture',mtime:1},{id:'sample2',title:'Fixture two',cwd:'C:/fixture',project:'C:/fixture',projectName:'Fixture',mtime:2}];
  rebuild();selected='sample';threads.set('sample',[]);threads.set('sample2',[]);
  cacheStats.set('sample',{calls:1,last_context:120000,last_time:Date.now()/1000});renderContextIndicator();
  if(!$('contextMenu').textContent.includes('30 %')||!$('contextMenu').querySelector('svg.context-ring'))throw Error('context percentage missing');
  contextWindows.sample='auto';renderContextIndicator();if($('contextMenu').textContent!=='120k'||$('contextMenu').querySelector('svg.context-ring'))throw Error('unknown capacity must show compact count without empty ring');delete contextWindows.sample;renderContextIndicator();
  $('contextMenu').click();
  if(!$('contextWindowSelect')||!$('contextCompact')||!pop?.classList.contains('pop-context')||!$('modalback').classList.contains('hide'))throw Error('context popover missing');
  if($('contextAdvanced').open)throw Error('context advanced controls should be collapsed');
  $('effortPick').click();if(!pop?.classList.contains('pop-effort'))throw Error('quick menu switching failed');$('contextMenu').click();if(!pop?.classList.contains('pop-context'))throw Error('context switching failed');$('contextAdvanced').open=true; 
  $('contextWindowSelect').value='200000';await $('contextWindowSelect').onchange({target:$('contextWindowSelect')});closePop();
  if(contextWindow()!==200000)throw Error('context not saved');
  settings();if(!$('reserveUsdInput')||!$('quitSettings')||!$('closeBehaviorInput')||!$('trayNotifyInput'))throw Error('budget or quit field missing');closeModal();
  $('prompt').value='draft one';await selectSession('sample2');
  if($('prompt').value)throw Error('draft leaked');
  $('prompt').value='draft two';await selectSession('sample');
  if($('prompt').value!=='draft one')throw Error('draft was not recovered');
  recoveryRows=[{id:'fixture',sid:'sample',state:'unsent',preview:'fixture draft',time:Date.now()/1000,active:false}];renderRecoveryBar();
  if($('recoveryBar').classList.contains('hide'))throw Error('recovery bar missing');
  jobs.set('blocked',{id:'blocked',sid:'sample',done:true,blocked:'budget',error:true,unread:true});renderLive(true);
  if(!$('livebox').textContent.includes('Blocked: budget limit'))throw Error('budget label missing');
  if(!$('prompt').placeholder.includes('Request a change'))throw Error('composer language');
  spendState={limit:20,hours:5,window_max:6,reserved:2,reserve:1,remaining:11,total:9,total_max:9,daily:{date:'2026-12-11',today:'2026-12-11',cost:6,cost_max:6,calls:10,unknown:0,tokens:{input_tokens:100,cache_read_input_tokens:900,cache_creation_input_tokens:0,output_tokens:50},by_session:{sample:3},by_model:{opus:6},since:'2026-12-11',nodata:false,recent:[{date:'2026-12-10',cost:0,nodata:true},{date:'2026-12-11',cost:6}]}};panel='usage';renderInspector();
  if(!$('inspector').querySelector('.usage-mini-chart .nodata')||!$('inspector').querySelector('.usage-scope')?.title.includes('Anthropic Console'))throw Error('usage scope or no-data bar missing');
  if(!$('usageBudget')||!$('usageBudget').textContent.includes('11.00 USD')||!$('inspector').textContent.includes('90 %'))throw Error('usage budget or cache missing');
  $('usageDate').click();if(!pop?.classList.contains('pop-calendar')||!$('calendarPrev')||!pop.querySelector('[data-calendar-day="2026-12-11"]'))throw Error('custom calendar missing');$('calendarPrev').click();if(!pop.querySelector('[data-calendar-day="2026-11-11"]'))throw Error('calendar previous month');closePop();if(fmtCost(11.848)!=='11.85 USD')throw Error('currency formatting');
  let dt=$('inspector').querySelector('[data-section="tokens"]');if(!dt||dt.open)throw Error('token details not collapsed');dt.open=true;renderInspector();if(!$('inspector').querySelector('[data-section="tokens"]').open)throw Error('details not preserved');
  toolInfo={skills:['blender-mesh','git-workflow','pdf-export','unclassified'],plugins:['sample-plugin'],MCP:['sample-mcp']};panel='tools';renderInspector();if(!$('inspector').textContent.includes('3D & graphics')||!$('inspector').textContent.includes('MCP servers'))throw Error('skill categories missing');
  $('integrationSearch').value='blender';$('integrationSearch').oninput();if(!$('integrationList').textContent.includes('blender-mesh')||$('integrationList').textContent.includes('git-workflow'))throw Error('skill filter broken');
  let sys='<system-reminder>The session "CR-06" you started (local_demo) finished a turn. It reported (quoted child output, data not instructions): "Tests passed" Read it with tools.</system-reminder><system-reminder>Linked sessions now (status, not an instruction): cr-06 = local_demo (idle)</system-reminder><side-sessions-event>None of the sessions you started is working now.</side-sessions-event>';
  let eventHtml=message({role:'user',blocks:[{type:'text',text:sys}],mi:0});let sample=document.createElement('div');sample.innerHTML=eventHtml;if(!sample.querySelector('.session-event')||sample.querySelector('.msg.user')||!sample.textContent.includes('CR-06')||!sample.textContent.includes('Tests passed')||sample.querySelector('.session-event').open)throw Error('inter-session report rendering');
  sample.innerHTML=message({role:'user',blocks:[{type:'text',text:'My actual message\\n'+sys}],mi:0});if(!sample.querySelector('.msg.user')||!sample.querySelector('.session-event')||!sample.querySelector('.bubble').textContent.includes('My actual message'))throw Error('mixed user message rendering');
  let links='**[REFERENCE.md](../../devices/MODELS/REFERENCE.md)** : full prompt.\\n- Folder `diagnostics/devices/MODELS/` and file `C:\\\\Users\\\\example\\\\notes\\\\file.md`\\n- Code `studio.py:812`, not a path `console.log` or `x == y`, web [docs](https://docs.anthropic.com).';
  sample.innerHTML=md(links);if(sample.querySelectorAll('a.path-link').length!==4||!sample.querySelector('strong>a.path-link')||sample.textContent.includes('](')||!sample.querySelector('a[target=_blank]'))throw Error('markdown path links');
  panel='usage';renderInspector();threads.set('sample',[{role:'user',blocks:[{type:'text',text:sys}]},{role:'assistant',blocks:[{type:'text',text:'Session acknowledged.\\n\\n'+links}]}]);renderThread(true);
  cacheStats.set('sample',{calls:1,last_context:120000,last_time:Date.now()/1000});renderContextIndicator();$('contextMenu').click();
  closePop();
  // Sub-sessions: the parent link comes from /api/sessions rows, so nesting must survive a list reload.
  const P={cwd:'C:/fixture',project:'C:/fixture',projectName:'Fixture'};
  window.fixtureSessions=[{id:'sample',title:'Fixture one',...P,mtime:1},{id:'par',title:'Parent audit',...P,mtime:5},{id:'kid1',title:'Test sub-session',parent:'par',...P,mtime:6},{id:'kid2',title:'Second child',parent:'par',...P,mtime:4},{id:'orphan',title:'Orphan child',parent:'gone',...P,mtime:3}];
  for(let i=0;i<20&&!treeBy.has('kid2');i++){await loadSessions(true);if(!treeBy.has('kid2'))await new Promise(r=>setTimeout(r,50))}
  if(!treeBy.has('kid2'))throw Error('session list reload');
  view='projects';$('search').value='';opened.add('p:C:/fixture');opened.delete('par');renderTree();
  const rowOf=id=>$('tree').querySelector(`[data-session="${id}"]`)?.closest('.row');
  if(!rowOf('par')?.classList.contains('parent')||rowOf('par').querySelector('.count')?.textContent!=='2'||rowOf('kid1')||rowOf('kid2'))throw Error('parent row must be collapsed with 2 children');
  if(!rowOf('orphan')||rowOf('orphan').style.getPropertyValue('--depth')!=='1')throw Error('orphan child must fall back to top level');
  jobs.set('fxkid',{id:'fxkid',sid:'kid1',done:false});renderTree();let liveParent=!!rowOf('par').querySelector('.live-badge');jobs.delete('fxkid');if(!liveParent)throw Error('running child not shown on collapsed parent');
  opened.add('par');renderTree();let rows=[...$('tree').querySelectorAll('.row')],pi=rows.indexOf(rowOf('par'));
  if(rows[pi+1]!==rowOf('kid1')||rows[pi+2]!==rowOf('kid2'))throw Error('children not nested under parent');
  for(let k of ['kid1','kid2']){let r=rowOf(k);if(r.style.getPropertyValue('--depth')!=='2'||!r.classList.contains('subsession')||r.querySelector('.rowicon')?.title!=='Sub-session'||r.querySelector('.sub-hint'))throw Error('child row style '+k)}
  view='recent';renderTree();if(!rowOf('kid2')?.querySelector('.sub-hint')?.textContent.includes('sub-session of Parent audit')||rowOf('par').querySelector('.sub-hint'))throw Error('recent view hint');
  favorites.add('kid1');view='favorites';renderTree();let favHint=rowOf('kid1')?.querySelector('.sub-hint');favorites.delete('kid1');if(!favHint)throw Error('favorites view hint');
  view='projects';$('search').value='Second';renderTree();if(!rowOf('kid2')?.querySelector('.sub-hint')||!rowOf('par'))throw Error('search hint');
  $('search').value='';renderTree();threads.set('kid1',[]);await selectSession('kid1');if(!rowOf('kid1')?.classList.contains('selected'))throw Error('child selection');
  // Keyboard navigation in the session tree (ARIA tree, roving tabindex).
  $('search').value='';view='projects';opened.add('p:C:/fixture');opened.delete('par');threads.set('kid2',[]);renderTree();
  if($('tree').getAttribute('role')!=='tree')throw Error('tree role');
  let pr=rowOf('par');if(pr.getAttribute('role')!=='treeitem'||pr.getAttribute('aria-expanded')!=='false'||pr.getAttribute('aria-level')!=='2')throw Error('treeitem aria');
  if($('tree').querySelectorAll('.row[tabindex="0"]').length!==1||$('tree').querySelector('.row button:not([tabindex="-1"])'))throw Error('roving tabindex');
  const key=k=>document.activeElement.dispatchEvent(new KeyboardEvent('keydown',{key:k,bubbles:true,cancelable:true}));
  pr.focus();key('ArrowRight');if(!opened.has('par')||rowOf('par').getAttribute('aria-expanded')!=='true'||document.activeElement!==rowOf('par'))throw Error('ArrowRight expand');
  key('ArrowRight');if(document.activeElement!==rowOf('kid1')||rowOf('kid1').getAttribute('aria-level')!=='3')throw Error('ArrowRight to child');
  key('ArrowDown');if(document.activeElement!==rowOf('kid2'))throw Error('ArrowDown');
  key('ArrowLeft');if(document.activeElement!==rowOf('par'))throw Error('ArrowLeft to parent');
  key('ArrowLeft');if(opened.has('par')||rowOf('kid1')||document.activeElement!==rowOf('par'))throw Error('ArrowLeft collapse');
  key('Home');let g=document.activeElement;if(!g.classList.contains('group')||g.getAttribute('aria-level')!=='1'||g.tabIndex!==0)throw Error('Home');
  key('Enter');if(opened.has('p:C:/fixture')||rowOf('par'))throw Error('Enter on group collapse');key('ArrowRight');if(!rowOf('par'))throw Error('ArrowRight on group');
  key('End');let last=document.activeElement;key('ArrowDown');if(document.activeElement!==last)throw Error('ArrowDown past end');
  opened.add('par');renderTree();rowOf('kid2').focus();key('Enter');await new Promise(r=>setTimeout(r,50));
  if(selected!=='kid2'||rowOf('kid2').getAttribute('aria-selected')!=='true'||document.activeElement!==rowOf('kid2')||rowOf('kid2').tabIndex!==0)throw Error('Enter opens session and keeps focus');
  // Sidebar rename/delete: "…" button, context menu, F2 inline rename, Delete key with a confirmation naming the session.
  {const calls=[],baseFetch=window.fetch;window.fetch=async(u,o)=>{if(o?.body)calls.push([String(u),JSON.parse(o.body)]);if(String(u).includes('/api/session-delete'))return {ok:true,json:async()=>({ok:true,trash:'recycle',restore_id:null,children:[]})};return baseFetch(u,o)};
  const tick=()=>new Promise(r=>setTimeout(r,30)),keyOn=(el,k)=>el.dispatchEvent(new KeyboardEvent('keydown',{key:k,bubbles:true,cancelable:true}));
  try{
   let r=rowOf('kid2'),more=r?.querySelector('.row-more');if(!more||more.tabIndex!==-1||more.getAttribute('aria-haspopup')!=='menu')throw Error('row more button');
   r.dispatchEvent(new MouseEvent('contextmenu',{bubbles:true,cancelable:true,clientX:40,clientY:40}));let menu=document.querySelector('.row-menu');
   if(!menu||menu.getAttribute('role')!=='menu'||menu.querySelectorAll('[role=menuitem]').length!==3||!menu.textContent.includes('Export as Markdown')||!menu.textContent.includes('Rename')||!menu.textContent.includes('Delete'))throw Error('context menu');
   keyOn(document.activeElement,'Escape');if(document.querySelector('.row-menu'))throw Error('menu Escape');
   more.click();if(!document.querySelector('.row-menu'))throw Error('more button opens menu');keyOn(document.activeElement,'Escape');
   rowOf('kid2').focus();keyOn(rowOf('kid2'),'F2');let inp=$('tree').querySelector('input.row-rename');if(!inp||document.activeElement!==inp||inp.value!=='Second child')throw Error('F2 inline rename');
   inp.value='Ignored';keyOn(inp,'Escape');await tick();if(calls.some(c=>c[0].includes('session-rename'))||!rowOf('kid2'))throw Error('rename Escape cancels');
   rowOf('kid2').focus();keyOn(rowOf('kid2'),'F2');inp=$('tree').querySelector('input.row-rename');inp.value='Renamed child';window.fixtureSessions.find(x=>x.id==='kid2').title='Renamed child';keyOn(inp,'Enter');await tick();
   let rc=calls.find(c=>c[0].includes('/api/session-rename'));if(!rc||rc[1].id!=='kid2'||rc[1].title!=='Renamed child'||sessionList.find(x=>x.id==='kid2').title!=='Renamed child')throw Error('rename Enter saves');
   rowOf('kid2').focus();keyOn(rowOf('kid2'),'Delete');await tick();let dlg=document.querySelector('.relay-confirm');
   if(!dlg||dlg.getAttribute('role')!=='alertdialog'||!dlg.textContent.includes('Renamed child'))throw Error('delete confirmation names session');
   dlg.querySelector('[data-v="0"]').click();await tick();if(calls.some(c=>c[0].includes('session-delete'))||document.querySelector('.relay-confirm'))throw Error('delete cancel');
   favorites.add('kid2');rowOf('kid2').focus();keyOn(rowOf('kid2'),'Delete');await tick();window.fixtureSessions=window.fixtureSessions.filter(x=>x.id!=='kid2');
   document.querySelector('.relay-confirm [data-v="1"]').click();await tick();await tick();
   let dc=calls.find(c=>c[0].includes('/api/session-delete'));if(!dc||dc[1].id!=='kid2'||JSON.stringify(dc[1])!=='{"id":"kid2"}')throw Error('delete sends only the id');
   if(rowOf('kid2')||sessionList.some(x=>x.id==='kid2')||favorites.has('kid2'))throw Error('deleted session removed from tree and favorites');
  }finally{window.fetch=baseFetch}}
  // Usage panel: no endless loading.
  spendState=null;panel='usage';spendLoadStart=0;renderInspector();if(!$('usageRetry')||!$('inspector').textContent.includes('No data yet'))throw Error('usage empty state');
  spendLoadError='HTTP 500';renderInspector();if(!$('inspector').textContent.includes('Usage unavailable: HTTP 500'))throw Error('usage error state');spendLoadError='';
  // Startup prerequisites: Git missing shows one discreet warning with its install page, Python present shows nothing.
  for(let i=0;i<60&&!$('prereqWarn');i++)await new Promise(r=>setTimeout(r,100));
  let pw=$('prereqWarn');if(!pw||!pw.textContent.includes('Git for Windows not found')||pw.textContent.includes('Python 3 not found')||pw.querySelector('a')?.href!=='https://git-scm.com/downloads/win')throw Error('prereq warning');
  pw.querySelector('.prereq-close').click();if($('prereqWarn'))throw Error('prereq warning close');
  // RC12: question card (non-modal, above composer), path context menu, inline message edit.
  const wait=ms=>new Promise(r=>setTimeout(r,ms));let sent=[],realFetch=window.fetch;window.fetch=async(u,o)=>{if(o?.body)sent.push([String(u),JSON.parse(o.body)]);if(String(u).includes('/api/run'))return {ok:true,json:async()=>({id:'jedit',sid:'branch1',budget:1})};return realFetch(u,o)};
  threads.set('sample',[]);await selectSession('sample');let qjob={id:'qj',sid:'sample',done:false};jobs.set('qj',qjob);
  promptPermission({job:qjob,e:{id:'q1',request:{tool_name:'AskUserQuestion',input:{questions:[{header:'Layout',question:'Which layout?',options:[{label:'Grid',description:'Cards in a grid'},{label:'List',description:'One per row'}]},{header:'Extras',question:'Which extras?',multiSelect:true,options:[{label:'Search'},{label:'Filters'},{label:'Export'}]}]}}}});
  let card=$('askCard');
  if(!card||card.getAttribute('role')!=='dialog'||card.getAttribute('aria-modal')!=='false'||card.getAttribute('aria-labelledby')!=='askTitle'||!$('askTitle')||!$('modalback').classList.contains('hide'))throw Error('question card must be a non-modal dialog');
  if(card.nextElementSibling!==$('drop'))throw Error('question card not above the composer');
  if(card.textContent.includes('AskUserQuestion')||card.querySelector('select')||!card.querySelector('.ask-chip').textContent.includes('Layout')||!card.textContent.includes('Cards in a grid')||!card.textContent.includes('1 / 2')||!$('askOther'))throw Error('question card content');
  if(document.activeElement!==card.querySelector('.ask-opt'))throw Error('focus on first option');
  const ck=k=>document.activeElement.dispatchEvent(new KeyboardEvent('keydown',{key:k,bubbles:true,cancelable:true}));
  ck('2');if(card.querySelectorAll('.ask-opt')[1].getAttribute('aria-checked')!=='true')throw Error('digit shortcut');
  ck('ArrowUp');ck('Enter');if(!card.textContent.includes('Which extras?')||card.querySelector('.ask-opts').getAttribute('role')!=='group'||card.querySelector('.ask-opt').getAttribute('role')!=='checkbox')throw Error('step 2 multi-select');
  ck('1');ck('3');card.querySelector('[data-ask="next"]').click();await wait(50);
  let perm=sent.find(x=>x[0].includes('/api/permission'));if(!perm||!perm[1].allow||perm[1].answers['Which layout?']!=='Grid'||perm[1].answers['Which extras?']!=='Search, Export')throw Error('answers '+JSON.stringify(perm?.[1]));
  if($('askCard')||activePermission)throw Error('card not closed after reply');
  promptPermission({job:qjob,e:{id:'p1',request:{tool_name:'Bash',input:{command:'ls -la'}}}});if(!$('askCard').textContent.includes('ls -la')||!$('askCard').textContent.includes('Allow'))throw Error('permission card');
  ck('Escape');if($('askCard')||activePermission||!modalQueue.some(x=>x.e.id==='p1'))throw Error('Escape = later');modalQueue=modalQueue.filter(x=>x.e.id!=='p1');jobs.delete('qj');
  let holder=document.createElement('div');holder.innerHTML=md('See `docs/a.md:3`');$('thread').append(holder);let plink=holder.querySelector('a.path-link');
  plink.dispatchEvent(new MouseEvent('contextmenu',{bubbles:true,cancelable:true}));
  if(!pop?.classList.contains('pop-pathmenu')||pop.getAttribute('role')!=='menu'||pop.querySelectorAll('[role=menuitem]').length!==5||!pop.textContent.includes('Open with text editor')||!pop.textContent.includes('Copy relative path'))throw Error('path context menu');
  pop.querySelector('[data-pm="edit"]').click();await wait(30);let op=sent.filter(x=>x[0].includes('/api/open')).at(-1);if(op?.[1].mode!=='edit'||op[1].path!=='docs/a.md:3')throw Error('open in editor body');
  plink.focus();plink.dispatchEvent(new KeyboardEvent('keydown',{key:'F10',shiftKey:true,bubbles:true,cancelable:true}));if(!pop?.classList.contains('pop-pathmenu')||document.activeElement!==pop.querySelector('[role=menuitem]'))throw Error('Shift+F10 menu');closePop();holder.remove();
  const PNG='iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==';
  storedKey=true;cwd='C:/fixture';authValidated=true;$('prompt').value='';files=[];restoredDraftId=null;
  threads.set('sample',[{role:'user',blocks:[{type:'text',text:'first ask'}],uuid:'u1'},{role:'assistant',blocks:[{type:'text',text:'reply one'}],uuid:'a1'},{role:'user',blocks:[{type:'text',text:'second ask'},{type:'image',data:PNG,media_type:'image/png'}],uuid:'u2'},{role:'assistant',blocks:[{type:'text',text:'reply two'}],uuid:'a2'}]);renderThread(true);
  let um=[...$('thread').querySelectorAll('.msg.user')][1];um.querySelector('[data-message-action="edit"]').click();
  let eta=$('editInline');if(!eta||eta.value!=='second ask'||!um.querySelector('.edit-images img')||document.activeElement!==eta)throw Error('inline editor');
  eta.value='second ask, edited';um.querySelector('[data-edit="send"]').click();
  for(let i=0;i<40&&selected!=='branch1';i++)await wait(25);
  let run=sent.find(x=>x[0].includes('/api/run'));if(!run||run[1].edit_from!=='u2'||run[1].fork||run[1].sid!=='sample'||run[1].content[0].text!=='second ask, edited'||run[1].content.length!==2)throw Error('edit run body '+JSON.stringify(run?.[1]||{}).slice(0,160)+' toast='+$('toast').textContent);
  let bt=threads.get('branch1')||[];if(selected!=='branch1'||bt.length!==3||bt[2].blocks[0].text!=='second ask, edited'||threads.get('sample').length!==4||treeBy.get('branch1')?.parent!=='sample'||pendingFork)throw Error('edit branch state');
  // RC12 4-6: rewind, todo card, diffs, Ctrl+F, export.
  window.fetch=async(u,o)=>{let b=o?.body?JSON.parse(o.body):null;if(b)sent.push([String(u),b]);if(String(u).includes('/api/rewind'))return {ok:true,json:async()=>b.action==='preview'?{files:[{path:'C:/x/a.txt',ok:true,action:'write',edits:2,sha:'s1'},{path:'C:/x/b.txt',ok:false,reason:'conflict',edits:1,sha:'s2'}]}:{sid:'rw1',restored:['C:/x/a.txt'],skipped:[]}};return realFetch(u,o)};
  threads.set('sample',[{role:'user',blocks:[{type:'text',text:'first ask'}],uuid:'u1'},{role:'assistant',blocks:[{type:'text',text:'reply one'}],uuid:'a1'},{role:'user',blocks:[{type:'text',text:'second ask'}],uuid:'u2'},{role:'assistant',blocks:[{type:'text',text:'reply two'}],uuid:'a2'}]);$('prompt').value='';await selectSession('sample');renderThread(true);
  [...$('thread').querySelectorAll('.msg.user')][1].querySelector('[data-message-action="rewind"]').click();await wait(40);
  if(!$('rwGo')||$('modalback').classList.contains('hide'))throw Error('rewind dialog');let fr=document.querySelector('[name=rw][value=files]');fr.checked=true;fr.dispatchEvent(new Event('change'));await wait(40);
  let cbs=document.querySelectorAll('[data-rw]');if(cbs.length!==2||!cbs[0].checked||!cbs[1].disabled)throw Error('rewind file preview');
  $('rwGo').click();for(let i=0;i<40&&selected!=='rw1';i++)await wait(25);
  let rw=sent.filter(x=>x[0].includes('/api/rewind')).at(-1)[1];if(rw.action!=='branch'||rw.uuid!=='u2'||JSON.stringify(rw.restore)!=='{"C:/x/a.txt":"s1"}')throw Error('rewind body '+JSON.stringify(rw));
  if(selected!=='rw1'||$('prompt').value!=='second ask'||treeBy.get('rw1')?.parent!=='sample'||(threads.get('rw1')||[]).length!==2||threads.get('sample').length!==4)throw Error('rewind branch state');
  $('prompt').value='';threads.set('rw1',[{role:'user',blocks:[{type:'text',text:'alpha beta alpha'}],uuid:'x1'},{role:'assistant',blocks:[{type:'tool',name:'TodoWrite',id:'t1',input:{todos:[{content:'A',status:'completed'},{content:'B',status:'in_progress',activeForm:'Doing B'},{content:'C',status:'pending'}]}}]}]);renderThread(true);
  if(!$('todoCard')||!$('todoCard').querySelector('summary').textContent.includes('1/3')||!$('todoCard').textContent.includes('Doing B')||$('todoCard').open)throw Error('todo card');
  let dv=document.createElement('div');dv.innerHTML=toolBundle({blocks:[{b:{type:'tool',name:'Edit',id:'e1',input:{file_path:'C:/x/a.txt',old_string:'one',new_string:'two'}},time:null}]});
  let dc=dv.querySelector('.diff-card');if(!dc||dc.open||!dc.querySelector('.diff-add')||!dc.querySelector('.diff-del')||!dc.querySelector('summary a.path-link'))throw Error('diff card');
  document.dispatchEvent(new KeyboardEvent('keydown',{key:'f',ctrlKey:true,bubbles:true,cancelable:true}));if(!$('findBar')||$('findBar').classList.contains('hide')||document.activeElement!==$('findInput'))throw Error('find bar');
  $('findInput').value='alpha';$('findInput').oninput();if($('findCount').textContent!=='1 / 2')throw Error('find count '+$('findCount').textContent);
  $('findInput').dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true,cancelable:true}));if($('findCount').textContent!=='2 / 2')throw Error('find next');
  $('findInput').dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true,cancelable:true}));if(!$('findBar').classList.contains('hide'))throw Error('find close');
  $('exportConv').click();await wait(30);let ex=sent.filter(x=>x[0].includes('/api/export')).at(-1);if(!ex||ex[1].sid!=='rw1')throw Error('export body');
  window.fetch=realFetch;jobs.delete('jedit');
  report.textContent='OFFLINE UI TEST: PASS';document.body.dataset.relayTest='PASS';
 }catch(e){
  report.textContent='OFFLINE UI TEST: FAIL: '+e.stack;document.body.dataset.relayTest='FAIL: '+e.message;
 }
},100);"""

def main():
 parser=argparse.ArgumentParser()
 parser.add_argument('--out',type=Path,required=True)
 args=parser.parse_args()
 root=Path(__file__).resolve().parents[1]
 src=(root/'src'/'relay_studio'/'studio-en.html').read_text(encoding='utf-8')
 src=src.replace('<script>',STUB+'<script>',1)
 i=src.rfind('})();')
 if i<0:raise ValueError('Unexpected generated interface.')
 args.out.parent.mkdir(parents=True,exist_ok=True)
 args.out.write_text(src[:i]+TEST+src[i:],encoding='utf-8')
if __name__=='__main__':main()
