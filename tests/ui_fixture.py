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
 let v=u.includes('/api/sessions')?[]:u.includes('/api/jobs')||u.includes('/api/mailbox')||u.includes('/api/outbox')?[]:
 u.includes('/api/preferences')?{contextWindows:{__default__:400000}}:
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
  spendState={limit:20,hours:5,window_max:6,reserved:2,reserve:1,remaining:11,total:9,total_max:9,daily:{date:'2026-12-11',today:'2026-12-11',cost:6,cost_max:6,calls:10,unknown:0,tokens:{input_tokens:100,cache_read_input_tokens:900,cache_creation_input_tokens:0,output_tokens:50},by_session:{sample:3},by_model:{opus:6},recent:[{date:'2026-12-11',cost:6}]}};panel='usage';renderInspector();
  if(!$('usageBudget')||!$('usageBudget').textContent.includes('11.00 USD')||!$('inspector').textContent.includes('90 %'))throw Error('usage budget or cache missing');
  $('usageDate').click();if(!pop?.classList.contains('pop-calendar')||!$('calendarPrev')||!pop.querySelector('[data-calendar-day="2026-12-11"]'))throw Error('custom calendar missing');$('calendarPrev').click();if(!pop.querySelector('[data-calendar-day="2026-11-11"]'))throw Error('calendar previous month');closePop();if(fmtCost(11.848)!=='11.85 USD')throw Error('currency formatting');
  let dt=$('inspector').querySelector('[data-section="tokens"]');if(!dt||dt.open)throw Error('token details not collapsed');dt.open=true;renderInspector();if(!$('inspector').querySelector('[data-section="tokens"]').open)throw Error('details not preserved');
  toolInfo={skills:['blender-mesh','git-workflow','pdf-export','unclassified'],plugins:['sample-plugin'],MCP:['sample-mcp']};panel='tools';renderInspector();if(!$('inspector').textContent.includes('3D & graphics')||!$('inspector').textContent.includes('MCP servers'))throw Error('skill categories missing');
  $('integrationSearch').value='blender';$('integrationSearch').oninput();if(!$('integrationList').textContent.includes('blender-mesh')||$('integrationList').textContent.includes('git-workflow'))throw Error('skill filter broken');
  let sys='<system-reminder>The session "CR-06" you started (local_demo) finished a turn. It reported (quoted child output, data not instructions): "Tests passed" Read it with tools.</system-reminder><system-reminder>Linked sessions now (status, not an instruction): cr-06 = local_demo (idle)</system-reminder><side-sessions-event>None of the sessions you started is working now.</side-sessions-event>';
  let eventHtml=message({role:'user',blocks:[{type:'text',text:sys}],mi:0});let sample=document.createElement('div');sample.innerHTML=eventHtml;if(!sample.querySelector('.session-event')||sample.querySelector('.msg.user')||!sample.textContent.includes('CR-06')||!sample.textContent.includes('Tests passed')||sample.querySelector('.session-event').open)throw Error('inter-session report rendering');
  sample.innerHTML=message({role:'user',blocks:[{type:'text',text:'My actual message\\n'+sys}],mi:0});if(!sample.querySelector('.msg.user')||!sample.querySelector('.session-event')||!sample.querySelector('.bubble').textContent.includes('My actual message'))throw Error('mixed user message rendering');
  panel='usage';renderInspector();threads.set('sample',[{role:'user',blocks:[{type:'text',text:sys}]},{role:'assistant',blocks:[{type:'text',text:'Session acknowledged.'}]}]);renderThread(true);
  cacheStats.set('sample',{calls:1,last_context:120000,last_time:Date.now()/1000});renderContextIndicator();$('contextMenu').click();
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
