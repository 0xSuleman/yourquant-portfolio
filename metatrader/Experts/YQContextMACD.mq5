// SPDX-License-Identifier: MIT
#property strict
#property version "1.00"
#property description "Closed MACD cross filtered by the last fully completed higher timeframe"
#include "..\YourQuantTester.mqh"

input group "Momentum and regime"
input ENUM_TIMEFRAMES ContextFrame = PERIOD_H1;
input int FastEMA = 20;
input int SlowEMA = 55;
input int MACDFast = 12;
input int MACDSlow = 26;
input int MACDSignal = 9;
input double MinHistogramATR = 0.025;
int fast = INVALID_HANDLE;
int slow = INVALID_HANDLE;
int macd = INVALID_HANDLE;

bool ConfigureSignal()
{
   if(PeriodSeconds(ContextFrame) <= PeriodSeconds(SignalFrame) || FastEMA < 2 || FastEMA >= SlowEMA ||
      MACDFast < 2 || MACDFast >= MACDSlow || MACDSignal < 2 || MinHistogramATR < 0)
      return false;
   fast = iMA(_Symbol, ContextFrame, FastEMA, 0, MODE_EMA, PRICE_CLOSE);
   slow = iMA(_Symbol, ContextFrame, SlowEMA, 0, MODE_EMA, PRICE_CLOSE);
   macd = iMACD(_Symbol, SignalFrame, MACDFast, MACDSlow, MACDSignal, PRICE_CLOSE);
   return fast != INVALID_HANDLE && slow != INVALID_HANDLE && macd != INVALID_HANDLE;
}
void ReleaseSignal()
{
   ReleaseLine(fast);
   ReleaseLine(slow);
   ReleaseLine(macd);
}

SignalResult EvaluateSignal(const MqlRates &closed, const double atr)
{
   const datetime boundary = closed.time + PeriodSeconds(SignalFrame);
   const int context_length = PeriodSeconds(ContextFrame);
   int context_shift = iBarShift(_Symbol, ContextFrame, boundary, false);
   if(context_shift < 0)
      return SIGNAL_WAIT;
   datetime context_time = iTime(_Symbol, ContextFrame, context_shift);
   if(context_time <= 0)
      return SIGNAL_WAIT;
   if(context_time + context_length > boundary)
   {
      context_shift++;
      context_time = iTime(_Symbol, ContextFrame, context_shift);
   }
   if(context_time <= 0)
      return SIGNAL_WAIT;
   if(boundary - context_time > 2 * context_length)
      return SIGNAL_NONE;

   double trend_fast, trend_prior, trend_slow, main_now, main_prior, signal_now, signal_prior;
   if(BarsCalculated(slow) < SlowEMA + context_shift + 1 ||
      BarsCalculated(macd) < MACDSlow + MACDSignal + 3 ||
      !ReadLine(fast, 0, context_shift, trend_fast) || !ReadLine(fast, 0, context_shift + 1, trend_prior) ||
      !ReadLine(slow, 0, context_shift, trend_slow) || !ReadLine(macd, 0, 1, main_now) ||
      !ReadLine(macd, 0, 2, main_prior) || !ReadLine(macd, 1, 1, signal_now) || !ReadLine(macd, 1, 2, signal_prior))
      return SIGNAL_WAIT;

   const double previous = main_prior - signal_prior;
   const double current = main_now - signal_now;
   if(trend_fast > trend_slow && trend_fast > trend_prior && previous <= 0 && current > MinHistogramATR * atr)
      return SIGNAL_LONG;
   if(trend_fast < trend_slow && trend_fast < trend_prior && previous >= 0 && current < -MinHistogramATR * atr)
      return SIGNAL_SHORT;
   return SIGNAL_NONE;
}
