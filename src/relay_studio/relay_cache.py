from datetime import datetime
from collections import OrderedDict
from relay_cost import counts,model_id
import json
from pathlib import Path

def read_calls(path,limit=40):
 """Read recent distinct real model requests; never export prompt content."""
 try:
  with open(path,'rb') as f:
   size=Path(path).stat().st_size;start=max(0,size-32*1024*1024);f.seek(start)
   if start:f.readline()
   rows=OrderedDict()
   for line in f:
    try:
     r=json.loads(line)
     if r.get('type')!='assistant' or r.get('isSidechain') or r.get('isMeta'):continue
     m=r.get('message') or {};u=m.get('usage') or {};mid=m.get('id');model=model_id(m.get('model'))
     c=counts(u)
     if not mid or not model.startswith('claude-') or not sum(c.values()):continue
     ts=datetime.fromisoformat(r['timestamp'].replace('Z','+00:00')).timestamp()
     old=rows.get(mid);ttl=u.get('cache_creation') or {}
     row={'model':model,'time':ts,**c,'five':ttl.get('ephemeral_5m_input_tokens',0) or 0,'hour':ttl.get('ephemeral_1h_input_tokens',0) or 0}
     if old:
      row['time']=min(old['time'],ts)
      for k in (*c,'five','hour'):row[k]=max(old[k],row[k])
     rows[mid]=row
     if len(rows)>limit:rows.popitem(last=False)
    except (ValueError,TypeError,KeyError,AttributeError):continue
  return list(rows.values())
 except OSError:return []

def summarize(rows,model=None):
 if model:rows=[r for r in rows if r['model']==model_id(model)]
 def context(r):return sum(r[k] for k in ('input_tokens','cache_read_input_tokens','cache_creation_input_tokens'))
 total=sum(context(r) for r in rows);reads=sum(r['cache_read_input_tokens'] for r in rows);writes=sum(r['cache_creation_input_tokens'] for r in rows)
 # Conservative counterfactual: only count an eligible idle gap if there was
 # substantial cached context before and demonstrable read or cold reconstruction.
 # Recorded response timestamps approximate request cadence, not exact expiration.
 sim5=sim1=0.;gaps=0;recoverable=0;prev=None
 for r in rows:
  size=context(r);read=r['cache_read_input_tokens'];write=r['cache_creation_input_tokens']
  if not prev or prev['model']!=r['model']:
   sim5+=size;sim1+=size
  else:
   gap=r['time']-prev['time'];before=context(prev)
   if gap<0 or gap>=3600:
    sim5+=size;sim1+=size
   elif gap>=330 and before>=4096 and size>=4096 and size>=before*.5:
    if read>=size*.5 or (write>=size*.5 and prev['five']>0 and prev['hour']==0):
     suffix=max(0,size-min(size,before)) if read<size*.5 else max(write,size-read)
     sim5+=size;sim1+=suffix;gaps+=1;recoverable+=max(0,size-suffix)
    else:sim5+=size;sim1+=size
   else:
    # Preserve real observed invalidations and avoid treating unrelated writes as recoverable.
    fresh=max(write,size-read);sim5+=fresh;sim1+=fresh
  prev=r
 # Require multiple observations and at least a 15% modeled write-cost margin.
 recommendation='1h' if len(rows)>=6 and gaps>=2 and sim1*2<sim5*1.25*.85 else '5m' if len(rows)>=6 else 'native'
 return {'calls':len(rows),'input':total,'read':reads,'write':writes,'hit_pct':round(100*reads/total,1) if total else 0,'max_context':max((context(r) for r in rows),default=0),'last_context':context(rows[-1]) if rows else 0,'last_model':rows[-1]['model'] if rows else None,'largest_write':max((r['cache_creation_input_tokens'] for r in rows),default=0),'five':sum(r['five'] for r in rows),'hour':sum(r['hour'] for r in rows),'gaps':gaps,'recommendation':recommendation,'last_time':rows[-1]['time'] if rows else None,'recoverable':recoverable}

def configure(env,policy,stats):
 """Use documented scoped SDK settings, leaving global Claude settings untouched."""
 chosen=stats.get('recommendation','native') if policy=='auto' else policy
 if chosen in ('5m','1h'):
  env['CLAUDE_CODE_PROMPT_CACHE_TTL']=chosen
  # Parallel subagents are left at their native settings; their cadence differs.
 return chosen
