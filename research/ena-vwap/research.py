"""ENA sweep research. Native exchange flow; backward-only features; minute fills."""
from __future__ import annotations
import json, math, hashlib, warnings
from dataclasses import dataclass, asdict, replace
from pathlib import Path
from functools import lru_cache
import numpy as np
import pandas as pd

from paths import CACHE, OUT
STEP=900_000
TICK=0.00001
FEE=.0005
SLIP=.0002
END=pd.Timestamp('2026-10-31',tz='UTC')

def rma(a,n):
    a=np.asarray(a,float); out=np.full(len(a),np.nan); seed=[]; last=np.nan
    for i,v in enumerate(a):
        if not np.isfinite(v):continue
        if np.isnan(last):
            seed.append(v)
            if len(seed)==n:last=float(np.mean(seed));out[i]=last
        else:last=(last*(n-1)+v)/n;out[i]=last
    return out

def technical(d):
    p=d.close.shift(1)
    tr=pd.concat([d.high-d.low,(d.high-p).abs(),(d.low-p).abs()],axis=1).max(axis=1)
    a=rma(tr,14);up=d.high.diff();dn=-d.low.diff()
    plus=np.where((up>dn)&(up>0),up,0.0);minus=np.where((dn>up)&(dn>0),dn,0.0)
    pdm=rma(plus,14);mdm=rma(minus,14)
    den=pdm+mdm;dx=np.divide(100*np.abs(pdm-mdm),den,out=np.full(len(d),np.nan),where=den>0)
    x=pd.DataFrame({'atr':a,'adx':rma(dx,14),'ema50':d.close.ewm(span=50,adjust=False).mean(),'ema200':d.close.ewm(span=200,adjust=False).mean()},index=d.index)
    x['regime']=np.select([x.adx<20,(x.adx>=25)&(x.ema50>x.ema200)&(d.close>x.ema50),(x.adx>=25)&(x.ema50<x.ema200)&(d.close<x.ema50)],['range','uptrend','downtrend'],default='transition')
    return x

def previous_levels(d,freq):
    grouper=pd.Grouper(freq=freq,closed='left',label='left')
    a=d.groupby(grouper).agg(high=('high','max'),low=('low','min'),count=('close','count'))
    # Calendar completeness, including the first partial listing month/week.
    starts=a.index
    ends=starts.to_series().shift(-1)
    if len(ends):
        ends.iloc[-1]=starts[-1]+pd.tseries.frequencies.to_offset(freq)
    expected=(ends.values.astype('datetime64[ns]')-starts.values)/np.timedelta64(15,'m')
    a.loc[a['count'].to_numpy()!=expected,['high','low']]=np.nan
    a[['high','low']]=a[['high','low']].shift(1)
    pos=np.searchsorted(a.index.asi8,d.index.asi8,side='right')-1
    return a[['high','low']].iloc[np.maximum(pos,0)].set_axis(d.index)

def backward_join(signal_times,source,target_col,lag_minutes=0,tolerance_minutes=5):
    targets=signal_times-pd.Timedelta(minutes=lag_minutes)
    pos=np.searchsorted(source.index.asi8,targets.asi8,side='right')-1
    valid=pos>=0; safe=np.maximum(pos,0)
    age=(targets.asi8-source.index.asi8[safe])/60e9
    valid &= (age>=0)&(age<=tolerance_minutes)
    values=source[target_col].to_numpy(float)[safe].copy();values[~valid]=np.nan
    stamp=source.index.asi8[safe].copy();stamp[~valid]=np.iinfo(np.int64).min
    return values,stamp

def seasonal_rvol(d):
    slot=d.index.hour*4+d.index.minute//15
    normal=d.volume.groupby(slot).transform(lambda s:s.shift(1).rolling(20,min_periods=10).median())
    return d.volume/normal.replace(0,np.nan)

def features():
    d=pd.read_pickle(CACHE/'ENAUSDT_15m.pkl').copy()
    b=pd.read_pickle(CACHE/'BTCUSDT_15m.pkl').reindex(d.index)
    t=technical(d);d=d.join(t)
    day=d.index.floor('D');v=d.volume;p=(d.high+d.low)/2
    cv=v.groupby(day).cumsum();d['vwap']=(v*p).groupby(day).cumsum()/cv
    d['sd']=np.sqrt(((v*p*p).groupby(day).cumsum()/cv-d.vwap*d.vwap).clip(lower=0))
    d['lower']=d.vwap-1.28*d.sd;d['upper']=d.vwap+1.28*d.sd
    d['lower2']=d.vwap-2.01*d.sd;d['upper2']=d.vwap+2.01*d.sd
    d['imbalance']=(2*d.taker_buy-d.volume)/d.volume.replace(0,np.nan)
    slot=d.index.hour*4+d.index.minute//15
    d['rvol']=seasonal_rvol(d)
    d['avg_trade_quote']=d.quote_volume/d.trades.replace(0,np.nan)
    d['clv']=(d.close-d.low)/(d.high-d.low).replace(0,np.nan)
    d['btc_break_down']=b.close<b.low.shift(1).rolling(16,min_periods=16).min()
    d['btc_break_up']=b.close>b.high.shift(1).rolling(16,min_periods=16).max()
    d['long_veto']=(d.close<d.lower2)&(d.close.shift(1)<d.lower2.shift(1))&d.btc_break_down
    d['short_veto']=(d.close>d.upper2)&(d.close.shift(1)>d.upper2.shift(1))&d.btc_break_up
    d['btc_return_1h']=b.close.pct_change(4,fill_method=None)
    d['btc_return_4h']=b.close.pct_change(16,fill_method=None)
    d['btc_available']=b.close.notna()&b.low.shift(16).notna()
    for name,freq in [('pd','1D'),('pw','W-MON'),('pm','MS')]:
        z=previous_levels(d,freq);d[name+'h']=z.high;d[name+'l']=z.low
    for prefix,x in [('ena',d),('btc',b)]:
        h=x.resample('4h',closed='left',label='right').agg(open=('open','first'),high=('high','max'),low=('low','min'),close=('close','last'),volume=('volume','sum'),count=('close','count'))
        h=h[h['count']==16];ht=technical(h)
        pos=np.searchsorted(ht.index.asi8,(d.index+pd.Timedelta(minutes=15)).asi8,side='right')-1
        valid=pos>=0;safe=np.maximum(pos,0)
        d[prefix+'_4h_regime']=np.where(valid,ht.regime.to_numpy()[safe],'unknown')
        d[prefix+'_4h_adx']=np.where(valid,ht.adx.to_numpy()[safe],np.nan)
    if (CACHE/'metrics.pkl').exists():
        m=pd.read_pickle(CACHE/'metrics.pkl');m=m[m.sum_open_interest>0]
        signal=d.index+pd.Timedelta(minutes=15)
        for lag in (15,30,60):
            a,stamp=backward_join(signal,m,'sum_open_interest',lag)
            old,_=backward_join(signal,m,'sum_open_interest',lag+15)
            change=a/old-1
            d[f'oi_{lag}']=a;d[f'oi_change_{lag}']=change
            d[f'oi_group_{lag}']=np.select([~np.isfinite(change),change<-.0025,change>.0025],['unknown','falling','rising'],default='flat')
            # These receipt timestamps are ASSUMED, not original exchange publication times.
            d[f'oi_source_ns_{lag}']=stamp
        for col in ['count_toptrader_long_short_ratio','sum_toptrader_long_short_ratio','count_long_short_ratio']:
            d[col]=backward_join(signal,m,col,15)[0]
    else:
        for lag in (15,30,60):d[f'oi_{lag}']=np.nan;d[f'oi_change_{lag}']=np.nan;d[f'oi_group_{lag}']='unknown'
    prem=pd.read_pickle(CACHE/'ENA_premium.pkl')
    d['premium']=prem.close.reindex(d.index)
    fund=pd.DataFrame(json.loads((CACHE/'funding.json').read_text()))
    fund.index=pd.to_datetime(fund.fundingTime.astype('int64'),unit='ms',utc=True)
    fund=fund.sort_index();fund['fundingRate']=fund.fundingRate.astype(float)
    d['last_settled_funding']=backward_join(d.index+pd.Timedelta(minutes=15),fund,'fundingRate',0,24*60)[0]
    d['bar_count_day']=d.groupby(day).cumcount()+1
    d['day_complete_so_far']=d.bar_count_day.to_numpy()==slot+1
    gap=(d.index.to_series().diff()!=pd.Timedelta(minutes=15)).cumsum()
    d['contiguous14']=d.groupby(gap).cumcount()>=14
    d.to_pickle(CACHE/'features.pkl')
    return d,fund

def ny_session(hourminute,start,end):
    return ((hourminute>=start)&(hourminute<end)) if start<end else ((hourminute>=start)|(hourminute<end))

def make_candidates(d,persist=True,trace=None,session_windows=None):
    local=d.index.tz_convert('America/New_York');hm=local.hour*60+local.minute
    windows=session_windows or {'Asia':(1200,0),'London':(120,300)}
    masks={name:np.asarray(ny_session(hm,*window)) for name,window in windows.items()}
    arrays={c:d[c].to_numpy() for c in d.columns}; times=d.index.asi8//1_000_000
    pool={};cur={}; prevmask={k:False for k in masks};candidates=[]
    funnel={'bars':len(d),'fresh_low_touches':0,'fresh_high_touches':0,'same_bar_reclaims':0,'full_price_quality':0,'positive_target':0,'common_feature_ready':0}
    def put(key,price,identifier):
        if np.isfinite(price):pool[key]={'price':float(price),'id':identifier,'fresh':True}
        elif key in pool:del pool[key]
    last_period={}
    for i,tm in enumerate(times):
        h,l,o,c,atr=[arrays[x][i] for x in ['high','low','open','close','atr']]
        if not np.isfinite(atr) or atr<=0:continue
        stamp=d.index[i]
        period_id={'pd':int(tm//86_400_000),'pw':int((tm-345_600_000)//604_800_000),'pm':stamp.year*12+stamp.month}
        for p in ['pd','pw','pm']:
            key=(arrays[p+'h'][i],arrays[p+'l'][i])
            if p not in last_period or period_id[p]!=last_period[p]:
                put(p+'h',key[0],f'{p}H-{tm}');put(p+'l',key[1],f'{p}L-{tm}');last_period[p]=period_id[p]
        for fam,mask in masks.items():
            inside=bool(mask[i]);prev=prevmask[fam]
            if inside and not prev:
                pool.pop(fam+'h',None);pool.pop(fam+'l',None)
                cur[fam]={'h':h,'l':l,'start':int(tm),'complete':i>0 and times[i]-times[i-1]==STEP}
            if not inside and prev and fam in cur:
                q=cur[fam]
                if q['complete']:
                    put(fam+'h',q['h'],f'{fam}H-{q["start"]}');put(fam+'l',q['l'],f'{fam}L-{q["start"]}')
            if inside:
                q=cur[fam];q['h']=max(q['h'],h);q['l']=min(q['l'],l)
                if i>0 and times[i]-times[i-1]!=STEP:q['complete']=False
            prevmask[fam]=inside
        before={k:dict(v) for k,v in pool.items() if v['fresh']}
        if trace is not None:trace.append({'time_ms':int(tm),'levels':before})
        # Mitigation is observed only after this bar; previous weeks/months are obstacles only.
        for k,v in pool.items():
            if (k.endswith('l') and l<v['price']) or (k.endswith('h') and h>v['price']):v['fresh']=False
        ready=(arrays['day_complete_so_far'][i] and arrays['bar_count_day'][i]>=4 and arrays['contiguous14'][i] and arrays['btc_available'][i] and np.isfinite(arrays['rvol'][i]))
        for side in [1,-1]:
            suffix='l' if side==1 else 'h'; choices=[]
            for k,q in before.items():
                if k.startswith(('pw','pm')) or not k.endswith(suffix):continue
                level=q['price'];touched=(l<level if side==1 else h>level)
                if not touched:continue
                funnel['fresh_low_touches' if side==1 else 'fresh_high_touches']+=1
                reclaimed=(c>level if side==1 else c<level)
                if not reclaimed:continue
                funnel['same_bar_reclaims']+=1
                depth=(level-l)/atr if side==1 else (h-level)/atr
                reclaim=side*(c-level)/atr
                quality=(arrays['clv'][i]>=.65 and c>o) if side==1 else (arrays['clv'][i]<=.35 and c<o)
                band=(l<=arrays['lower'][i]) if side==1 else (h>=arrays['upper'][i])
                if depth>=.15 and reclaim>=.10 and quality and band:choices.append((k,q,depth,reclaim))
            if not choices:continue
            funnel['full_price_quality']+=1
            # Closest reclaimed level to the close, rather than counting confluence as extra trades.
            choices.sort(key=lambda z:abs(c-z[1]['price']));k,q,depth,reclaim=choices[0]
            stop=math.floor((l-.15*atr)/TICK)*TICK if side==1 else math.ceil((h+.15*atr)/TICK)*TICK
            vw=float(arrays['vwap'][i]); target=vw;obstacle='VWAP'
            for kk,v in pool.items():
                if not v['fresh'] or not kk.endswith('h' if side==1 else 'l'):continue
                p=v['price']
                if side*(p-c)>0 and side*(target-p)>0:target=p;obstacle=kk
            target=math.floor(target/TICK)*TICK if side==1 else math.ceil(target/TICK)*TICK
            if side*(target-c)<=0 or side*(c-stop)>3*atr:continue
            funnel['positive_target']+=1
            if not ready:continue
            funnel['common_feature_ready']+=1
            row={col:arrays[col][i].item() if isinstance(arrays[col][i],np.generic) else arrays[col][i] for col in d.columns if col not in ['ignore']}
            row.update(candidate_id=len(candidates),bar_index=i,signal_open_ms=int(tm),signal_close_ms=int(tm+STEP),side=side,level_type=k,level=q['price'],level_id=q['id'],confluence=len(choices),depth_atr=depth,reclaim_atr=reclaim,stop=stop,target=target,target_type=obstacle,signal_vwap=vw,signal_close=c,ny_hour=float(hm[i]/60),ny_weekday=int(local[i].dayofweek))
            candidates.append(row)
    c=pd.DataFrame(candidates)
    if c.empty and persist:raise RuntimeError('No geometric candidates; inspect data/features before drawing conclusions.')
    if persist:
        c.to_pickle(CACHE/'candidates.pkl');c.to_csv(OUT/'price-candidates.csv',index=False)
        (OUT/'signal-funnel.json').write_text(json.dumps(funnel,indent=2))
    return c

def slip(price,bps):return max(price*bps,TICK)
def adverse(price,direction,bps):
    p=price+direction*slip(price,bps)
    return math.ceil(p/TICK-1e-9)*TICK if direction>0 else math.floor(p/TICK+1e-9)*TICK

def unit_budget(s,fee=FEE,slippage=SLIP):
    side=int(s.side);entry=adverse(s.signal_close,side,slippage);sx=adverse(s.stop,-side,slippage)
    loss=side*(entry-sx)+fee*(entry+sx);reward=side*(s.target-entry)-fee*(entry+s.target)
    return entry,loss,reward/loss if loss>0 else -np.inf

@dataclass(frozen=True)
class Variant:
    name:str
    flow:str='off'
    imbalance:float=.15
    rvol:float=0
    hold:int=6
    min_rr:float=1.8
    veto:bool=True


class Simulator:
    def __init__(self,d,c,fund):
        self.d=d;self.c=c;self.lookup=c
        m=pd.read_pickle(CACHE/'ENAUSDT_1m.pkl')
        self.mt=m.index.asi8//1_000_000
        self.ma=m[['open','high','low','close','volume']].to_numpy(float)
        self.ft=fund.index.asi8//1_000_000
        self.fr=fund.fundingRate.astype(float).to_numpy()
        self.fm=pd.to_numeric(fund.get('markPrice',pd.Series(np.nan,index=fund.index)),errors='coerce').to_numpy()
        self.fm_missing=~np.isfinite(self.fm)
        if self.fm_missing.any():
            fp=np.searchsorted(self.mt,self.ft[self.fm_missing],side='right')-1
            self.fm[self.fm_missing]=self.ma[np.maximum(fp,0),3]
        self.fc=np.r_[0.,np.cumsum(self.fr*self.fm)]

    @lru_cache(maxsize=100000)
    def outcome(self,cid,hold=6,fee=FEE,slippage=SLIP):
        s=self.lookup.iloc[cid];side=int(s.side);entry_ms=int(s.signal_close_ms);deadline=entry_ms+hold*STEP
        a=np.searchsorted(self.mt,entry_ms);end=np.searchsorted(self.mt,deadline)
        if a>=len(self.mt) or end>=len(self.mt) or self.mt[a]!=entry_ms or self.mt[end]!=deadline:return None
        if end-a!=hold*15 or np.any(np.diff(self.mt[a:end+1])!=60000):return None
        entry=adverse(self.ma[a,0],side,slippage);stop=float(s.stop);target=float(s.target)
        _,risk,_=unit_budget(s)  # Ex-ante R denominator stays fixed under cost stress.
        if risk<=0:return None
        reason='time';exit_ms=int(deadline);xp=adverse(self.ma[end,0],-side,slippage);amb=False
        mae=0.;mfe=0.;exitj=end
        for j in range(a,end):
            o,h,l,c,v=self.ma[j]
            mae=max(mae,side*(entry-o));mfe=max(mfe,side*(o-entry))
            if side*(o-stop)<=0:
                xp=adverse(o,-side,slippage);reason='stop_gap';exit_ms=int(self.mt[j]);exitj=j;break
            if side*(o-target)>=TICK*.999:
                xp=o;reason='target_gap';exit_ms=int(self.mt[j]);exitj=j;break
            sh=(l<=stop if side==1 else h>=stop)
            th=(h>=target+TICK*.999 if side==1 else l<=target-TICK*.999)
            adverse_extreme=l if side==1 else h;favorable_extreme=h if side==1 else l
            mae=max(mae,side*(entry-adverse_extreme));mfe=max(mfe,side*(favorable_extreme-entry))
            if sh:
                xp=adverse(stop,-side,slippage);reason='stop';exit_ms=int(self.mt[j]+59999);exitj=j;amb=bool(th);break
            if th:
                xp=target;reason='target';exit_ms=int(self.mt[j]+59999);exitj=j;break
        fi=(self.ft>=entry_ms)&(self.ft<=exit_ms)
        fm=self.fm[fi];missing=self.fm_missing[fi]
        funding=side*float(np.sum(self.fr[fi]*fm))
        commission=fee*(entry+xp)
        net=side*(xp-entry)-commission-funding
        d90=np.searchsorted(self.mt,entry_ms+6*STEP)
        complete90=d90-a==90 and d90<=len(self.mt)
        hit90=bool(np.any(self.ma[a:d90,1]>=s.signal_vwap)) if side==1 and complete90 else (bool(np.any(self.ma[a:d90,2]<=s.signal_vwap)) if complete90 else None)
        return {'entry_ms':entry_ms,'exit_ms':exit_ms,'entry':entry,'exit':xp,'risk_per_unit':risk,'net_per_unit':net,'net_R':net/risk,'fee_per_unit':commission,'funding_per_unit':funding,'funding_mark_fallback':int(missing.sum()),'reason':reason,'ambiguous_minute':amb,'mae_R_estimate':mae/risk,'mfe_R_estimate':mfe/risk,'vwap_hit_90m':hit90,'entry_minute_volume':float(self.ma[a,4]),'duration_minutes':(exit_ms-entry_ms)/60000,'actual_entry_net_RR':(side*(target-entry)-fee*(entry+target))/(side*(entry-adverse(stop,-side,slippage))+fee*(entry+adverse(stop,-side,slippage))) if side*(entry-stop)>0 else np.nan}

    def run(self,v,start,end,fee=FEE,slippage=SLIP):
        lo=pd.Timestamp(start,tz='UTC').value//1_000_000+12*STEP
        hi=pd.Timestamp(end,tz='UTC').value//1_000_000-12*STEP
        equity=10000.;busy=-1;trades=[];peak=equity;max_mtm_dd=0.
        for s in self.c.itertuples():
            if s.signal_close_ms<lo or s.signal_close_ms>=hi or s.signal_close_ms<busy:continue
            if v.veto and (s.long_veto if s.side==1 else s.short_veto):continue
            if v.flow!='off' and not np.isfinite(s.imbalance):continue
            if v.flow=='absorption' and s.side*s.imbalance > -v.imbalance:continue
            if v.flow=='directional' and s.side*s.imbalance < v.imbalance:continue
            if v.rvol and (not np.isfinite(s.rvol) or s.rvol<v.rvol):continue
            # Ex-ante cost gate uses the SAME rule under execution-only cost stress.
            est,risk,rr=unit_budget(s)
            if rr<v.min_rr:continue
            o=self.outcome(s.candidate_id,v.hold,fee,slippage)
            if o is None:continue
            qty=math.floor(min(equity*.005/risk,equity/est))
            if qty<1 or qty*est<5 or equity<=0:continue
            row=s._asdict();row.update(o,variant=v.name,quantity=qty,net_pnl=qty*o['net_per_unit'],equity_before=equity,planned_risk=qty*risk,entry_participation=qty/max(o['entry_minute_volume'],1))
            # Minute-close equity, excluding closes after an intra-minute exit.
            ia=np.searchsorted(self.mt,o['entry_ms']);ib=np.searchsorted(self.mt,o['exit_ms']-59999,side='left')
            if ib>ia:
                closes=self.ma[ia:ib,3];clt=self.mt[ia:ib]+59999
                f0=np.searchsorted(self.ft,o['entry_ms'],side='left')
                funded=s.side*(self.fc[np.searchsorted(self.ft,clt,side='right')]-self.fc[f0])
                path=equity+qty*(s.side*(closes-o['entry'])-fee*o['entry']-funded)
                peaks=np.maximum.accumulate(np.r_[peak,path])[1:]
                max_mtm_dd=max(max_mtm_dd,float(np.max(1-path/peaks)));peak=max(peak,float(np.max(path)))
            equity+=row['net_pnl'];row['equity_after']=equity
            peak=max(peak,equity);max_mtm_dd=max(max_mtm_dd,1-equity/peak)
            trades.append(row);busy=o['exit_ms']
        result=pd.DataFrame(trades);result.attrs['max_minute_close_drawdown_pct']=100*max_mtm_dd
        return result

def stats(t):
    if len(t)==0:return {'trades':0,'return_pct':0.,'mean_net_R':None,'win_pct':None,'profit_factor':None,'max_closed_trade_drawdown_pct':0.}
    wins=t.net_pnl[t.net_pnl>0].sum();loss=-t.net_pnl[t.net_pnl<0].sum()
    e=np.r_[10000,t.equity_after.to_numpy()];dd=1-e/np.maximum.accumulate(e)
    return {'trades':len(t),'return_pct':(e[-1]/10000-1)*100,'mean_net_R':float(t.net_R.mean()),'win_pct':float((t.net_pnl>0).mean()*100),'profit_factor':float(wins/loss) if loss>0 else None,'max_closed_trade_drawdown_pct':float(dd.max()*100),'max_minute_close_drawdown_pct':t.attrs.get('max_minute_close_drawdown_pct'),'avg_winner_R':float(t.loc[t.net_R>0,'net_R'].mean()) if (t.net_R>0).any() else None,'avg_loser_R':float(t.loc[t.net_R<0,'net_R'].mean()) if (t.net_R<0).any() else None,'vwap_touch_90m_pct':float(t.vwap_hit_90m.mean()*100),'target_exit_pct':float(t.reason.str.startswith('target').mean()*100),'mean_mae_R_estimate':float(t.mae_R_estimate.mean()),'mean_holding_minutes':float(t.duration_minutes.mean()),'ambiguous_minutes':int(t.ambiguous_minute.sum()),'funding_pnl':float(-(t.funding_per_unit*t.quantity).sum()),'fees_paid':float((t.fee_per_unit*t.quantity).sum()),'entry_participation_p95':float(t.entry_participation.quantile(.95)),'actual_fill_below_1_8R_pct':float((t.actual_entry_net_RR<1.8).mean()*100)}

def clean_json(obj):
    if isinstance(obj,dict):return {k:clean_json(v) for k,v in obj.items()}
    if isinstance(obj,list):return [clean_json(v) for v in obj]
    if isinstance(obj,np.generic):obj=obj.item()
    if isinstance(obj,float) and not np.isfinite(obj):return None
    return obj

def block_bootstrap(t,seed=714,draws=10000):
    if len(t)<5:return {'trades':len(t),'status':'insufficient'}
    ts=pd.to_datetime(t.entry_ms,unit='ms',utc=True)
    wk=(ts.dt.floor('D')-pd.to_timedelta(ts.dt.weekday,unit='D')).astype(str)
    a=t.assign(week=wk).groupby('week').net_R.agg(['sum','count'])
    rng=np.random.default_rng(seed);idx=rng.integers(0,len(a),size=(draws,len(a)))
    z=a['sum'].to_numpy()[idx].sum(axis=1)/a['count'].to_numpy()[idx].sum(axis=1)
    return {'trades':len(t),'week_blocks':len(a),'mean_R':float(t.net_R.mean()),'ci95':np.quantile(z,[.025,.975]).tolist(),'fraction_bootstrap_mean_nonpositive':float((z<=0).mean()),'note':'Resamples observed trading-week blocks; small samples and multiple comparisons remain limitations.'}
