"""Predefined discovery comparison; hypotheses frozen in discovery-protocol.json."""
from research import *
from pathlib import Path
import time

d=pd.read_pickle(CACHE/'features.pkl');f=pd.DataFrame(json.loads((CACHE/'funding.json').read_text()));f.index=pd.to_datetime(f.fundingTime.astype('int64'),unit='ms',utc=True);f=f.sort_index();f['fundingRate']=f.fundingRate.astype(float)
ready=d.day_complete_so_far&(d.bar_count_day>=4)&d.contiguous14&d.btc_available&d.rvol.notna()
rows=[]
def add(i,side,family,target,level=np.nan,levtype='none'):
 s=d.iloc[i];stop=s.close-side*s.atr
 stop=(math.floor(stop/TICK) if side==1 else math.ceil(stop/TICK))*TICK
 target=(math.floor(target/TICK) if side==1 else math.ceil(target/TICK))*TICK
 if side*(target-s.close)<=0:return
 r=s.to_dict();r.update(signal_open_ms=int(d.index[i].value//1000000),signal_close_ms=int(d.index[i].value//1000000+STEP),side=side,family=family,stop=stop,target=target,target_type='VWAP' if family in ['band128','band201','session_reclaim'] else '2.01sigma' if family=='vwap_recapture' else '2ATR',signal_close=s.close,signal_vwap=s.vwap,level=level,level_type=levtype)
 rows.append(r)
for family,mult in [('band128',1.28),('band201',2.01)]:
 lo=d.vwap-mult*d.sd;hi=d.vwap+mult*d.sd
 for side,mask in [(1,(d.close.shift(1)<lo.shift(1))&(d.close>=lo)&(d.close<d.vwap)),(-1,(d.close.shift(1)>hi.shift(1))&(d.close<=hi)&(d.close>d.vwap))]:
  for i in np.flatnonzero(ready&mask):add(i,side,family,d.vwap.iloc[i])
for side,mask in [(1,(d.close.shift(1)<=d.vwap.shift(1))&(d.close>d.vwap)),(-1,(d.close.shift(1)>=d.vwap.shift(1))&(d.close<d.vwap))]:
 for i in np.flatnonzero(ready&mask):add(i,side,'vwap_recapture',d.vwap.iloc[i]+side*2.01*d.sd.iloc[i])
# Session behaviour records first strict trade-through, before outcomes are examined.
class Collector:
 def __init__(self):self.i=-1
 def append(self,event):
  # make_candidates emits one trace per valid ATR bar (warmup starts at index13).
  tm=event['time_ms'];i=d.index.get_loc(pd.Timestamp(tm,unit='ms',tz='UTC'))
  if not ready.iloc[i]:return
  s=d.iloc[i];pool=event['levels']
  for side in [1,-1]:
   # Reversal: sweep opposite-side liquidity and finish back through it.
   choices=[(k,v) for k,v in pool.items() if not k.startswith(('pw','pm')) and k.endswith('l' if side==1 else 'h') and (s.low<v['price'] if side==1 else s.high>v['price']) and side*(s.close-v['price'])>0]
   if choices:
    k,q=min(choices,key=lambda kv:abs(s.close-kv[1]['price']));add(i,side,'session_reclaim',s.vwap,q['price'],k)
   # Continuation: first trade-through CLOSES beyond the upper/lower completed level.
   choices=[(k,v) for k,v in pool.items() if not k.startswith(('pw','pm')) and k.endswith('h' if side==1 else 'l') and side*(s.close-v['price'])>0]
   if choices and side*(s.close-s.vwap)>0:
    k,q=min(choices,key=lambda kv:abs(s.close-kv[1]['price']));add(i,side,'session_breakout',s.close+side*2*s.atr,q['price'],k)
make_candidates(d,persist=False,trace=Collector())
c=pd.DataFrame(rows).sort_values(['signal_close_ms','family','side']).reset_index(drop=True);c['candidate_id']=np.arange(len(c));c.to_pickle(CACHE/'discovery-candidates.pkl');c.to_csv(OUT/'discovery-candidates.csv',index=False)
sim=Simulator(d,c,f)
contexts=['none','adverse','directional','regime','OI_falling','OI_rising'];families=sorted(c.family.unique());holds=[6,12,24]
specs=[]
for fam in families:
 for hold in holds:
  for context in contexts:specs.append({'name':f'{fam}_{hold}_{context}','family':fam,'hold':hold,'context':context})
(OUT/'discovery-variants.json').write_text(json.dumps(specs,indent=2))
windows={'train':('2024-05-01','2026-01-01'),'validation':('2026-01-01','2026-07-01'),'later':('2026-07-01','2026-10-31')}
summary=[];results={}
def execute(spec,phase):
 fam=spec['family'];ctx=spec['context'];mask=c.family==fam
 if ctx=='OI_falling':mask&=c.oi_change_15<=-.0025
 if ctx=='OI_rising':mask&=c.oi_change_15>=.0025
 if ctx=='regime':
  withtrend=((c.side==1)&(c.ena_4h_regime=='uptrend'))|((c.side==-1)&(c.ena_4h_regime=='downtrend'))
  against=((c.side==1)&(c.ena_4h_regime=='downtrend'))|((c.side==-1)&(c.ena_4h_regime=='uptrend'))
  mask&=withtrend if fam in ['session_breakout','vwap_recapture'] else ~against
 # Full six-hour right embargo for max holding interval, common to all comparisons.
 endms=pd.Timestamp(windows[phase][1],tz='UTC').value//1000000
 mask&=c.signal_close_ms<endms-24*STEP
 sim.c=c[mask]
 v=Variant(spec['name'],flow='absorption' if ctx=='adverse' else 'directional' if ctx=='directional' else 'off',hold=spec['hold'],min_rr=1,veto=False)
 t=sim.run(v,*windows[phase]);results[(phase,spec['name'])]=t
 summary.append({'phase':phase,**spec,**stats(t)})
 # Store every trade for exact review, not just a winning subset.
 t.to_csv(OUT/f'discovery-trades-{phase}-{spec["name"]}.csv',index=False)
for phase in ['train','validation']:
 for n,spec in enumerate(specs):
  execute(spec,phase)
  if n%18==0:print(phase,n,'/',len(specs),flush=True)
 print(phase,'done',flush=True)
r=pd.DataFrame(summary);eligible=[]
for spec in specs:
 a=r[(r.phase=='train')&(r.name==spec['name'])].iloc[0];b=r[(r.phase=='validation')&(r.name==spec['name'])].iloc[0]
 if a.trades>=100 and b.trades>=50 and a.mean_net_R>0 and b.mean_net_R>0 and b.profit_factor>=1.1:eligible.append((float(b.mean_net_R),spec['name']))
eligible.sort(reverse=True);selection={'selected':eligible[0][1] if eligible else None,'eligible':eligible,'number_variants':len(specs),'protocol_sha256':hashlib.sha256((OUT/'discovery-protocol.json').read_bytes()).hexdigest(),'warning':'Prior distinct v1 results were viewed. This is hypothesis discovery with temporal checks, not a pristine global holdout.'}
(OUT/'discovery-selection-before-later.json').write_text(json.dumps(selection,indent=2));print('FROZEN SELECTION',selection,flush=True)
for n,spec in enumerate(specs):
 execute(spec,'later')
 if n%18==0:print('later',n,'/',len(specs),flush=True)
pd.DataFrame(summary).to_csv(OUT/'discovery-results.csv',index=False);(OUT/'discovery-results.json').write_text(json.dumps(clean_json(summary),indent=2))
