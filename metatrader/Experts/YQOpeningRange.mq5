// SPDX-License-Identifier: MIT
#property strict
#property version "1.00"
#property description "Broker-time opening range with complete-bar validation and a daily signal latch"
#include "..\YourQuantTester.mqh"

input group "Opening range in broker server time"
input int StartHour = 8;
input int StartMinute = 0;
input int RangeMinutes = 30;
input int EntryCutoffHour = 12;
input double MinimumRangeATR = 0.4;
input double MaximumRangeATR = 4;
input bool EnableShort = true;
int duration_seconds = 0;
datetime cached_day = 0;
datetime emitted_day = 0;
double range_high = 0;
double range_low = 0;
bool complete_range = false;

bool ConfigureSignal()
{
   duration_seconds = PeriodSeconds(SignalFrame);
   const int opening = StartHour * 60 + StartMinute;
   return duration_seconds >= 60 && duration_seconds < 3600 &&
          StartHour >= 0 && StartHour <= 23 && StartMinute >= 0 && StartMinute <= 59 &&
          RangeMinutes > 0 && EntryCutoffHour <= 23 && opening + RangeMinutes < EntryCutoffHour * 60 &&
          opening * 60 % duration_seconds == 0 && RangeMinutes * 60 % duration_seconds == 0 &&
          MinimumRangeATR >= 0 && MaximumRangeATR > MinimumRangeATR;
}
void ReleaseSignal() {}

bool LoadRange(const datetime first, const datetime end)
{
   MqlRates bars[];
   ArraySetAsSeries(bars, false);
   const int count = CopyRates(_Symbol, SignalFrame, first, end - 1, bars);
   if(count <= 0)
      return false;
   const int expected = RangeMinutes * 60 / duration_seconds;
   if(count != expected)
      return false;
   double high = bars[0].high;
   double low = bars[0].low;
   for(int i = 0; i < expected; i++)
   {
      if(bars[i].time != first + i * duration_seconds)
         return false;
      high = MathMax(high, bars[i].high);
      low = MathMin(low, bars[i].low);
   }
   range_high = high;
   range_low = low;
   return high > low;
}

SignalResult EvaluateSignal(const MqlRates &closed, const double atr)
{
   MqlDateTime t;
   if(!TimeToStruct(closed.time, t))
      return SIGNAL_WAIT;
   t.hour = 0;
   t.min = 0;
   t.sec = 0;
   const datetime midnight = StructToTime(t);
   const datetime first = midnight + (StartHour * 60 + StartMinute) * 60;
   const datetime finish = first + RangeMinutes * 60;
   const datetime cutoff = midnight + EntryCutoffHour * 3600;
   if(closed.time < finish || closed.time + duration_seconds >= cutoff || emitted_day == midnight)
      return SIGNAL_NONE;

   if(cached_day != midnight)
   {
      // A symbol with missing bars cannot supply the intended continuous range.
      complete_range = LoadRange(first, finish);
      cached_day = midnight;
      if(!complete_range)
         Print("YQ opening range omitted: incomplete broker-time range.");
   }
   if(!complete_range || (range_high - range_low) / atr < MinimumRangeATR ||
      (range_high - range_low) / atr > MaximumRangeATR)
      return SIGNAL_NONE;

   MqlRates previous[1];
   if(CopyRates(_Symbol, SignalFrame, 2, 1, previous) != 1)
      return SIGNAL_WAIT;
   if(previous[0].time + duration_seconds != closed.time)
      return SIGNAL_NONE;
   if(closed.close > range_high && previous[0].close <= range_high)
   {
      emitted_day = midnight;
      PrintFormat("YQ range breakout: high %.*f low %.*f", _Digits, range_high, _Digits, range_low);
      return SIGNAL_LONG;
   }
   if(EnableShort && closed.close < range_low && previous[0].close >= range_low)
   {
      emitted_day = midnight;
      PrintFormat("YQ range breakdown: high %.*f low %.*f", _Digits, range_high, _Digits, range_low);
      return SIGNAL_SHORT;
   }
   return SIGNAL_NONE;
}
