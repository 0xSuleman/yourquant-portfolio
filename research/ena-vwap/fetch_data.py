"""Download official public Binance archives; no keys, orders or paid services."""
from __future__ import annotations
import concurrent.futures as cf
import hashlib, io, json, time, zipfile
from pathlib import Path
from datetime import datetime, timezone
import numpy as np
import pandas as pd
import requests

from paths import CACHE, ROOT
BASE = 'https://data.binance.vision/data/futures/um/'
START = pd.Timestamp('2024-04-02', tz='UTC')
END = pd.Timestamp('2026-10-31', tz='UTC')  # Only completed UTC days.
COLS = ['time','open','high','low','close','volume','close_time','quote_volume','trades','taker_buy','taker_buy_quote','ignore']

def get(url, params=None):
    for attempt in range(4):
        try:
            r = requests.get(url, params=params, timeout=30)
            if r.status_code in (418,429,500,502,503):
                time.sleep(min(2**attempt,8)); continue
            return r
        except requests.RequestException:
            if attempt == 3: raise
            time.sleep(min(2**attempt,8))
    raise RuntimeError('HTTP retries exhausted: '+url)


def parse_zip(p, metrics=False):
    with zipfile.ZipFile(p) as z:
        with z.open(z.namelist()[0]) as f:
            raw=pd.read_csv(f,header=None,low_memory=False)
    if metrics:
        names=raw.iloc[0].tolist(); raw=raw.iloc[1:].copy(); raw.columns=names
        raw['time']=pd.to_datetime(raw['create_time'],utc=True)
        for c in raw.columns:
            if c not in ['create_time','symbol','time']:raw[c]=pd.to_numeric(raw[c],errors='coerce')
        return raw.set_index('time').drop(columns=['create_time','symbol'])
    raw=raw[pd.to_numeric(raw[0],errors='coerce').notna()].copy()
    raw.columns=COLS
    for c in COLS:raw[c]=pd.to_numeric(raw[c],errors='coerce')
    unit='us' if raw['time'].median()>1e14 else 'ms'
    raw['time']=pd.to_datetime(raw['time'],unit=unit,utc=True)
    return raw.set_index('time')

def audit(df, freq, name):
    issues={
        'name':name,'bars':len(df),'first':str(df.index.min()),'last':str(df.index.max()),
        'duplicates':int(df.index.duplicated().sum()),
        'nan_ohlcv':int(df[['open','high','low','close','volume']].isna().sum().sum()),
        'impossible_candles':int(((df.high<df.low)|(df.high<df.open)|(df.high<df.close)|(df.low>df.open)|(df.low>df.close)).sum()),
        'negative_volume':int((df.volume<0).sum()),'zero_volume':int((df.volume==0).sum()),
    }
    expected=pd.date_range(df.index.min(),df.index.max(),freq=freq)
    missing=expected.difference(df.index)
    issues['missing_bars']=len(missing);issues['missing_examples']=[str(x) for x in missing[:20]]
    if 'taker_buy' in df and name!='ENA_premium':
        issues['invalid_taker_volume']=int(((df.taker_buy<0)|(df.taker_buy>df.volume+1e-6)).sum())
    if any(issues[x] for x in ['duplicates','nan_ohlcv','impossible_candles','negative_volume']):
        raise ValueError(json.dumps(issues))
    return issues

def recover_gaps(df, kind, symbol, interval, name):
    freq='1min' if interval=='1m' else '15min'
    missing=pd.date_range(df.index.min(),df.index.max(),freq=freq).difference(df.index)
    if not len(missing):return df,{'name':name,'recovered':0}
    p=CACHE/(name+'-rest-gap.json')
    rows=json.loads(p.read_text()) if p.exists() else []
    endpoint='klines' if kind=='klines' else 'premiumIndexKlines'
    if not rows:
        cursor=int(missing.min().timestamp()*1000)
        end=int((missing.max()+pd.Timedelta(minutes=1 if interval=='1m' else 15)).timestamp()*1000)
        while cursor<end:
            r=get('https://fapi.binance.com/fapi/v1/'+endpoint,{'symbol':symbol,'interval':interval,'startTime':cursor,'endTime':end-1,'limit':1500})
            r.raise_for_status();block=r.json()
            if not block:break
            rows+=block;cursor=int(block[-1][0])+(60000 if interval=='1m' else 900000)
        p.write_text(json.dumps(rows))
    q=pd.DataFrame(rows,columns=COLS)
    for col in COLS:q[col]=pd.to_numeric(q[col],errors='coerce')
    q['time']=pd.to_datetime(q.time,unit='ms',utc=True);q=q.set_index('time');q=q[q.index.isin(missing)]
    merged=pd.concat([df,q]).sort_index()
    return merged,{'name':name,'recovered':len(q),'requested_missing':len(missing),'audit':audit(merged,freq,name),'endpoint':'https://fapi.binance.com/fapi/v1/'+endpoint,'raw_path':str(p.relative_to(ROOT)),'raw_sha256':hashlib.sha256(p.read_bytes()).hexdigest()}

def funding():
    p=CACHE/'funding.json'
    if p.exists():return json.loads(p.read_text())
    rows=[]; cursor=int(START.timestamp()*1000); end=int(END.timestamp()*1000)
    while cursor<end:
        r=get('https://fapi.binance.com/fapi/v1/fundingRate',{'symbol':'ENAUSDT','startTime':cursor,'endTime':end-1,'limit':1000})
        r.raise_for_status(); block=r.json()
        if not block:break
        rows.extend(block); cursor=int(block[-1]['fundingTime'])+1
        time.sleep(.15)
    p.write_text(json.dumps(rows));return rows
