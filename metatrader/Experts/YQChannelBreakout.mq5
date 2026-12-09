// SPDX-License-Identifier: MIT
#property strict
#property version "1.00"
#property description "Donchian close breakout with volatility and optional tick-volume gates"
#include "..\YourQuantTester.mqh"

input group "Channel signal"
input int ChannelBars = 24;
input double MinWidthATR = 1.0;
input double MaxWidthATR = 8.0;
input bool GateTickVolume = false;
input double RelativeVolume = 1.25;

bool ConfigureSignal()
{
   return ChannelBars >= 6 && ChannelBars <= 2000 && MinWidthATR >= 0 &&
          MaxWidthATR > MinWidthATR && RelativeVolume > 0;
}
void ReleaseSignal() {}

SignalResult EvaluateSignal(const MqlRates &closed, const double atr)
{
   MqlRates bars[];
   ArraySetAsSeries(bars, true);
   const int required = ChannelBars + 2;
   if(CopyRates(_Symbol, SignalFrame, 1, required, bars) != required || bars[0].time != closed.time)
      return SIGNAL_WAIT;

   double top = bars[1].high, bottom = bars[1].low;
   double old_top = bars[2].high, old_bottom = bars[2].low;
   double volume_total = 0;
   for(int i = 1; i <= ChannelBars; i++)
   {
      top = MathMax(top, bars[i].high);
      bottom = MathMin(bottom, bars[i].low);
      old_top = MathMax(old_top, bars[i+1].high);
      old_bottom = MathMin(old_bottom, bars[i+1].low);
      volume_total += (double)bars[i].tick_volume;
   }

   const double width = (top - bottom) / atr;
   if(width < MinWidthATR || width > MaxWidthATR)
      return SIGNAL_NONE;
   if(GateTickVolume && (volume_total <= 0 || (double)closed.tick_volume < volume_total / ChannelBars * RelativeVolume))
      return SIGNAL_NONE;

   if(closed.close > top && bars[1].close <= old_top)
      return SIGNAL_LONG;
   if(closed.close < bottom && bars[1].close >= old_bottom)
      return SIGNAL_SHORT;
   return SIGNAL_NONE;
}
