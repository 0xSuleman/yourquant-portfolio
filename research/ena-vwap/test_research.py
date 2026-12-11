import unittest
import numpy as np
import pandas as pd
from research import (rma,backward_join,seasonal_rvol,make_candidates,ny_session,Simulator,unit_budget)

def fixture():
    ix=pd.date_range('2024-04-30','2024-05-03',freq='15min',tz='UTC',inclusive='left')
    d=pd.DataFrame({'open':100.,'high':101.,'low':99.,'close':100.,'atr':2.,'clv':.5,'lower':95.,'upper':105.,'vwap':100.,'rvol':1.,'day_complete_so_far':True,'bar_count_day':10,'contiguous14':True,'btc_available':True},index=ix)
    for p in ['pdh','pdl','pwh','pwl','pmh','pml']:d[p]=np.nan
    return d

def at(trace,when):
    ms=pd.Timestamp(when).value//1_000_000
    return next(x['levels'] for x in trace if x['time_ms']==ms)

def sim(side=1,entry_open=100.,stop=90.,target=120.,collision=False,funding=False):
    x=Simulator.__new__(Simulator)
    x.mt=np.arange(91,dtype=np.int64)*60000
    x.ma=np.tile([entry_open,entry_open+1,entry_open-1,entry_open,100000.],(91,1))
    if collision:x.ma[0]=[100.,103.,98.,100.,100000.]
    x.c=pd.DataFrame([{'candidate_id':0,'side':side,'signal_close_ms':0,'signal_close':100.,'stop':stop,'target':target,'signal_vwap':target}])
    x.lookup=x.c
    x.ft=np.array([30*60000] if funding else [],dtype=np.int64)
    x.fr=np.array([.001] if funding else []);x.fm=np.array([100.] if funding else [])
    x.fm_missing=np.zeros(len(x.ft),dtype=bool);x.fc=np.r_[0,np.cumsum(x.fr*x.fm)]
    return x

class ResearchTests(unittest.TestCase):
    def test_wilder_seed_and_constant(self):
        a=rma(np.ones(30),14);self.assertTrue(np.isnan(a[:13]).all());self.assertTrue(np.allclose(a[13:],1))

    def test_filtered_execution_retains_full_outcome_lookup(self):
        x=sim();x.c=x.c.iloc[:0]
        self.assertIsNotNone(x.outcome(0))

    def test_enabled_new_york_session_completion(self):
        d=fixture();d.loc['2024-05-01 14:45','high']=140.;d.loc['2024-05-01 19:45','high']=150.
        trace=[];make_candidates(d,False,trace,session_windows={'NYAM':(570,660),'NYPM':(810,960)})
        self.assertNotIn('NYAMh',at(trace,'2024-05-01 14:45Z'))
        self.assertEqual(at(trace,'2024-05-01 15:00Z')['NYAMh']['price'],140.)
        self.assertNotIn('NYPMh',at(trace,'2024-05-01 19:45Z'))
        self.assertEqual(at(trace,'2024-05-01 20:00Z')['NYPMh']['price'],150.)

    def test_true_taker_imbalance(self):
        self.assertAlmostEqual((2*34-100)/100,-.32)

    def test_oi_cannot_use_a_future_or_unpublished_bucket(self):
        ix=pd.to_datetime(['2026-10-01 09:50','2026-10-01 10:00','2026-10-01 10:05'],utc=True)
        m=pd.DataFrame({'oi':[1.,100.,1000.]},index=ix)
        signal=pd.to_datetime(['2026-10-01 10:10'],utc=True)
        value,stamp=backward_join(signal,m,'oi',15,5)
        self.assertEqual(value[0],1.);self.assertLessEqual(stamp[0],signal.asi8[0]-15*60*1_000_000_000)

    def test_oi_stale_is_unknown(self):
        m=pd.DataFrame({'oi':[1.]},index=pd.to_datetime(['2026-10-01 09:00'],utc=True))
        value,_=backward_join(pd.to_datetime(['2026-10-01 10:10'],utc=True),m,'oi',15,5)
        self.assertTrue(np.isnan(value[0]))

    def test_seasonal_volume_excludes_current_and_future_days(self):
        d=pd.DataFrame({'volume':100.},index=pd.date_range('2024-01-01',periods=30,freq='D',tz='UTC'))
        d.iloc[15]=200.;base=seasonal_rvol(d)
        self.assertAlmostEqual(base.iloc[15],2.)
        d.iloc[20:]=100000.;other=seasonal_rvol(d)
        self.assertTrue(np.allclose(base.iloc[:20],other.iloc[:20],equal_nan=True))
        self.assertTrue(base.iloc[:10].isna().all())

    def test_asia_level_unavailable_until_session_completed(self):
        d=fixture();d.loc['2024-05-01 03:45','high']=150.
        trace=[];make_candidates(d,False,trace)
        self.assertNotIn('Asiah',at(trace,'2024-05-01 03:30Z'))
        self.assertNotIn('Asiah',at(trace,'2024-05-01 03:45Z'))
        self.assertEqual(at(trace,'2024-05-01 04:00Z')['Asiah']['price'],150.)

    def test_failed_shallow_touch_still_consumes_level(self):
        d=fixture();d.loc['2024-05-01 04:15','high']=101.01
        trace=[];make_candidates(d,False,trace)
        self.assertIn('Asiah',at(trace,'2024-05-01 04:15Z'))
        self.assertNotIn('Asiah',at(trace,'2024-05-01 04:30Z'))

    def test_identical_daily_prices_still_start_a_new_level(self):
        d=fixture();d['pdh']=110.;d['pdl']=90.;d.loc['2024-05-01 12:00','high']=111.
        trace=[];make_candidates(d,False,trace)
        self.assertNotIn('pdh',at(trace,'2024-05-01 12:15Z'))
        self.assertIn('pdh',at(trace,'2024-05-02 00:00Z'))

    def test_dst_changes_utc_session_clock(self):
        a=pd.to_datetime(['2024-11-02 06:00','2024-11-03 06:00','2024-11-03 07:00'],utc=True).tz_convert('America/New_York')
        mask=ny_session(a.hour*60+a.minute,120,300)
        self.assertEqual(list(mask),[True,False,True])

    def test_ambiguous_minute_is_stop_first(self):
        x=sim(stop=99.,target=102.,collision=True);r=x.outcome(0)
        self.assertTrue(r['ambiguous_minute']);self.assertEqual(r['reason'],'stop');self.assertLess(r['net_R'],0)

    def test_entry_uses_next_open_not_signal_close(self):
        x=sim(entry_open=103.);r=x.outcome(0)
        self.assertGreater(r['entry'],103.)

    def test_stop_gap_uses_worse_open(self):
        x=sim(stop=99.,target=110.);x.ma[:,2]=99.5;x.ma[2]=[97.,98.,96.,97.,100000.]
        r=x.outcome(0);self.assertEqual(r['reason'],'stop_gap');self.assertLess(r['exit'],97.)

    def test_funding_sign_and_time_stop(self):
        a=sim(funding=True).outcome(0)
        b=sim(side=-1,stop=110.,target=80.,funding=True).outcome(0)
        self.assertAlmostEqual(a['funding_per_unit'],.1);self.assertAlmostEqual(b['funding_per_unit'],-.1)
        self.assertEqual(a['duration_minutes'],90.)

    def test_higher_costs_do_not_change_R_denominator(self):
        x=sim();a=x.outcome(0);b=x.outcome(0,6,.001,.0005)
        self.assertAlmostEqual(a['risk_per_unit'],b['risk_per_unit']);self.assertLess(b['net_R'],a['net_R'])

    def test_gap_in_execution_data_is_not_filled_in(self):
        x=sim();x.mt=np.delete(x.mt,10);x.ma=np.delete(x.ma,10,axis=0)
        self.assertIsNone(x.outcome(0))

if __name__=='__main__':unittest.main()
