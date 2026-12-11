"""Per-request Claude API list-price estimation. No historical CLI cost is trusted."""
import re,math
COUNTERS=('input_tokens','output_tokens','cache_read_input_tokens','cache_creation_input_tokens')
# Standard direct API USD / million tokens, official Anthropic pricing, 2026-12-11.
RATES={
 'claude-fable-5-2':(8,40,.20),'claude-mythos-5-2':(8,40,.20),
 'claude-fable-5-1':(10,50,.25),'claude-mythos-5-1':(10,50,.25),
 'claude-fable-5':(10,50,1),'claude-mythos-5':(10,50,1),
 'claude-opus-5-5':(4,20,.20),'claude-sonnet-5-5':(2,10,.10),
 'claude-opus-5':(5,25,.5),'claude-opus-4-8':(5,25,.5),'claude-opus-4-7':(5,25,.5),'claude-opus-4-6':(5,25,.5),'claude-opus-4-5':(5,25,.5),
 'claude-opus-4-1':(15,75,1.5),'claude-opus-4':(15,75,1.5),
 'claude-sonnet-5':(2,10,.2),'claude-sonnet-4-6':(3,15,.3),'claude-sonnet-4-5':(3,15,.3),'claude-sonnet-4':(3,15,.3),'claude-haiku-4-5':(1,5,.1),
 'claude-haiku-5-5':(.10,.50,.01)}
def n(x):
 return x if isinstance(x,(int,float)) and math.isfinite(x) and x>=0 else 0
def model_id(model):
 model=str(model or '').lower()
 return re.sub(r'-\d{8}$','',model)
def counts(u):return {k:n(u.get(k)) for k in COUNTERS}
def sum_counts(rows):return {k:sum(n(u.get(k)) for _,u in rows) for k in COUNTERS}
def price(model,u,aggregate=False):
 model=model_id(model);rate=RATES.get(model)
 if rate is None:return None
 i,o,r,c=(n(u.get(k)) for k in COUNTERS);base,out,read=rate
 if model=='claude-haiku-5-5':
  if aggregate:return None # Per-call threshold cannot be inferred from aggregated input.
  if i+r+c>100000:base,out,read=.5,2.5,.05
 multiplier=1.1 if u.get('inference_geo')=='us' else 1
 if u.get('speed')=='fast' and model in ('claude-fable-5-2','claude-mythos-5-2','claude-opus-5-5','claude-opus-5'):multiplier*=2
 ttl=u.get('cache_creation') or {};five=min(c,n(ttl.get('ephemeral_5m_input_tokens')));hour=min(c-five,n(ttl.get('ephemeral_1h_input_tokens')));unknown=max(0,c-five-hour)
 v={'input':i*base*multiplier/1e6,'output':o*out*multiplier/1e6,'read':r*read*multiplier/1e6,'write':(five*1.25+hour*2+unknown*1.25)*base*multiplier/1e6,'tools':n((u.get('server_tool_use') or {}).get('web_search_requests'))*.01}
 lo=sum(v.values());hi=lo+unknown*.75*base*multiplier/1e6
 return lo,hi,v
class TurnUsage:
 def __init__(self):self.rows={};self.active={}
 def add(self,msg):
  mid=msg.get('id');model=msg.get('model');u=msg.get('usage')
  if not mid or not isinstance(u,dict):return
  oldmodel,old=self.rows.get(mid,(model,{}));new=dict(old)
  for k,v in u.items():
   if k in COUNTERS:new[k]=max(n(old.get(k)),n(v))
   elif isinstance(v,dict) and isinstance(old.get(k),dict):new[k]={**old[k],**v}
   elif v is not None:new[k]=v
  self.rows[mid]=(model or oldmodel,new)
 def stream(self,event,parent=None):
  kind=event.get('type')
  if kind=='message_start':
   msg=event.get('message') or {};self.active[parent]=(msg.get('id'),msg.get('model'));self.add(msg)
  elif kind=='message_delta' and parent in self.active:
   mid,model=self.active[parent];self.add({'id':mid,'model':model,'usage':event.get('usage') or {}})
  elif kind=='message_stop':self.active.pop(parent,None)
 def estimate(self,reported,model,allow_fallback=True):
  rows=list(self.rows.values());obs=sum_counts(rows);reported=reported or {};report=counts(reported)
  # Actual per-call metadata dominates. Aggregate totals reconcile only this result, never historical total_cost_usd.
  totals={k:max(obs[k],report[k]) for k in COUNTERS} if allow_fallback else obs
  if not sum(totals.values()):return {'cost':None,'cost_max':None,'cost_status':'unverified','usage':totals,'cost_details':{},'calls':0}
  lo=hi=0.;details={};partial=False;known=0
  for m,u in rows:
   if not sum(counts(u).values()):continue
   p=price(m,u)
   if p is None:partial=True;continue
   a,b,d=p;lo+=a;hi+=b;known+=1
   for k,v in d.items():details[k]=details.get(k,0)+v
  missing={k:max(0,totals[k]-obs[k]) for k in COUNTERS}
  if sum(missing.values()):
   models={model_id(m) for m,u in rows if sum(counts(u).values())};matched=model_id(model)
   # Use aggregate estimate only if there are no observed conflicting models; clearly marked approximate.
   if (not models or models=={matched}) and matched in RATES:
    if not rows:missing={**reported,**missing}
    p=price(model,missing,aggregate=True)
    if p is not None:
     a,b,d=p;lo+=a;hi+=b;known+=1
     for k,v in d.items():details[k]=details.get(k,0)+v
     partial=True # Missing per-call speed/geo/model detail cannot be guaranteed.
    else:partial=True
   else:partial=True
  return {'cost':lo if known else None,'cost_max':hi if known else None,'cost_status':('partial' if partial else 'estimated') if known else 'unverified','usage':totals,'cost_details':details,'calls':len(rows),'cache_peak':max((sum(n(u.get(k)) for k in ('input_tokens','cache_read_input_tokens','cache_creation_input_tokens')) for _,u in rows),default=0),'cache_largest_write':max((n(u.get('cache_creation_input_tokens')) for _,u in rows),default=0),'cache_5m':sum(n((u.get('cache_creation') or {}).get('ephemeral_5m_input_tokens')) for _,u in rows),'cache_1h':sum(n((u.get('cache_creation') or {}).get('ephemeral_1h_input_tokens')) for _,u in rows)}
