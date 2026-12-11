from research import *
from itertools import product

d=pd.read_pickle(CACHE/'features.pkl');m=pd.read_pickle(CACHE/'ENAUSDT_1m.pkl')
# Every feature aggregates only the 15 completed constituent minutes.
mm=m.assign(bucket=m.index.floor('15min'),slot=m.index.minute%15)
flow={}
for name,mask in [('early',mm.slot<10),('late',mm.slot>=10)]:
 g=mm[mask].groupby('bucket').agg(vol=('volume','sum'),buy=('taker_buy','sum'),op=('open','first'),cl=('close','last'),n=('close','count'))
 flow[name]=(2*g.buy-g.vol)/g.vol.replace(0,np.nan)
 if name=='late':flow['late_price']=g.cl-g.op
for k,v in flow.items():d['micro_'+k]=v.reindex(d.index)
d['flat_vwap']=(d.vwap-d.vwap.shift(4)).abs()<=.25*d.atr
ready=d.day_complete_so_far&(d.bar_count_day>=4)&d.contiguous14&d.btc_available&d.rvol.notna()
rows=[]
def add(i,side,family,level=np.nan,levtype='none'):
 s=d.iloc[i]
 if side*(s.vwap-s.close)<=0:return
 r=s.to_dict();r.update(signal_open_ms=int(d.index[i].value//1000000),signal_close_ms=int(d.index[i].value//1000000+STEP),side=side,family=family,stop=0,target=float(s.vwap),target_type='VWAP',signal_close=float(s.close),signal_vwap=float(s.vwap),level=level,level_type=levtype)
 r['flow_flip']=side*s.micro_early<=-.10 and side*s.micro_late>=.10 and side*s.micro_late_price>0
 r['absorb_then_reclaim']=side*s.imbalance<=-.15 and side*s.micro_late_price>0
 rows.append(r)
lo=d.lower2;hi=d.upper2
for side,mask in [(1,(d.close.shift(1)<lo.shift(1))&(d.close>=lo)&(d.close<d.vwap)),(-1,(d.close.shift(1)>hi.shift(1))&(d.close<=hi)&(d.close>d.vwap))]:
 for i in np.flatnonzero(ready&mask):add(i,side,'outer201')
class Collector:
 def append(self,event):
  tm=event['time_ms'];i=d.index.get_loc(pd.Timestamp(tm,unit='ms',tz='UTC'))
  if not ready.iloc[i]:return
  s=d.iloc[i]
  for side in [1,-1]:
   choices=[(k,v) for k,v in event['levels'].items() if not k.startswith(('pw','pm')) and k.endswith('l' if side==1 else 'h') and (s.low<v['price'] if side==1 else s.high>v['price']) and side*(s.close-v['price'])>0]
   if choices:
    k,v=min(choices,key=lambda kv:abs(s.close-kv[1]['price']));add(i,side,'sessions4',v['price'],k)
make_candidates(d,persist=False,trace=Collector(),session_windows={'Asia':(1200,0),'London':(120,300),'NYAM':(570,660),'NYPM':(810,960)})
base=pd.DataFrame(rows).sort_values(['signal_close_ms','family','side']).reset_index(drop=True)
# Separate stable IDs for each target/stop geometry, enabling faithful cached minute execution.
expanded=[]
for target,stop in product(['full','half'],['ATR','extreme']):
 c=base.copy();c['target_mode']=target;c['stop_mode']=stop
 c['target']=c.signal_close+(c.signal_vwap-c.signal_close)*(1 if target=='full' else .5)
 c['stop']=c.signal_close-c.side*c.atr if stop=='ATR' else np.where(c.side==1,c.low-.1*c.atr,c.high+.1*c.atr)
 c['stop']=np.where(c.side==1,np.floor(c.stop/TICK)*TICK,np.ceil(c.stop/TICK)*TICK)
 c['target']=np.where(c.side==1,np.floor(c.target/TICK)*TICK,np.ceil(c.target/TICK)*TICK)
 c=c[c.side*(c.signal_close-c.stop)<=3*c.atr];expanded.append(c)
c=pd.concat(expanded).sort_values(['signal_close_ms','family','target_mode','stop_mode']).reset_index(drop=True);c['candidate_id']=np.arange(len(c));c.to_pickle(CACHE/'flow-sequence-candidates.pkl');c.to_csv(OUT/'flow-sequence-candidates.csv',index=False)
f=pd.DataFrame(json.loads((CACHE/'funding.json').read_text()));f.index=pd.to_datetime(f.fundingTime.astype('int64'),unit='ms',utc=True);f=f.sort_index();f['fundingRate']=f.fundingRate.astype(float);sim=Simulator(d,c,f)
specs=[dict(family=fam,target=targ,stop=stop,context=ctx,hold=hold,name=f'{fam}_{targ}_{stop}_{ctx}_{hold}') for fam,targ,stop,ctx,hold in product(['outer201','sessions4'],['full','half'],['ATR','extreme'],['none','flip','absorb','flat'],[6,12])]
(OUT/'flow-sequence-variants.json').write_text(json.dumps(specs,indent=2));windows={'train':('2024-05-01','2026-01-01'),'validation':('2026-01-01','2026-07-01'),'later':('2026-07-01','2026-10-31')};summary=[];runs={}
def run(s,phase,fee=FEE,slippage=SLIP,save=True):
 mask=(c.family==s['family'])&(c.target_mode==s['target'])&(c.stop_mode==s['stop'])
 if s['context']=='flip':mask&=c.flow_flip
 if s['context']=='absorb':mask&=c.absorb_then_reclaim
 if s['context']=='flat':mask&=c.flat_vwap
 sim.c=c[mask];v=Variant(s['name'],hold=s['hold'],min_rr=.5,veto=False)
 t=sim.run(v,*windows[phase],fee=fee,slippage=slippage)
 if save:
  summary.append({'phase':phase,**s,**stats(t)});runs[(phase,s['name'])]=t;t.to_csv(OUT/f'flow-trades-{phase}-{s["name"]}.csv',index=False)
 return t
for phase in ['train','validation']:
 for s in specs:run(s,phase)
 print(phase,'done',flush=True)
r=pd.DataFrame(summary);eligible=[]
for s in specs:
 a=r[(r.phase=='train')&(r.name==s['name'])].iloc[0];b=r[(r.phase=='validation')&(r.name==s['name'])].iloc[0]
 if a.trades>=100 and b.trades>=50 and a.mean_net_R>0 and b.mean_net_R>0 and b.profit_factor>=1.15:eligible.append((float(b.mean_net_R),s['name']))
eligible.sort(reverse=True);selected=eligible[0][1] if eligible else None
(OUT/'flow-selection-before-later.json').write_text(json.dumps({'selected':selected,'eligible':eligible,'number_variants':len(specs),'protocol_sha256':hashlib.sha256((OUT/'flow-sequence-protocol.json').read_bytes()).hexdigest(),'warning':'Reused temporal windows; new forward validation required.'},indent=2));print('SELECTION FROZEN',selected,flush=True)
for s in specs:run(s,'later')
pd.DataFrame(summary).to_csv(OUT/'flow-sequence-results.csv',index=False)
