// SPDX-License-Identifier: MIT
#property strict
#property version "1.00"
#property description "CCI threshold recovery followed by separate price confirmation"
#include "..\YourQuantTester.mqh"

input group "CCI confirmation"
input int CCILength = 34;
input double CCIThreshold = 120.0;
input double MinConfirmBodyATR = 0.15;
input bool RequireBreakOfTriggerExtreme = false;
int cci_handle = INVALID_HANDLE;

bool ConfigureSignal()
{
   if(CCILength < 5 || CCIThreshold <= 0 || MinConfirmBodyATR < 0)
      return false;
   cci_handle = iCCI(_Symbol, SignalFrame, CCILength, PRICE_TYPICAL);
   return cci_handle != INVALID_HANDLE;
}
void ReleaseSignal() { ReleaseLine(cci_handle); }

SignalResult EvaluateSignal(const MqlRates &closed, const double atr)
{
   double before, trigger, confirm;
   MqlRates setup[1];
   if(BarsCalculated(cci_handle) < CCILength + 4 ||
      !ReadLine(cci_handle, 0, 3, before) || !ReadLine(cci_handle, 0, 2, trigger) ||
      !ReadLine(cci_handle, 0, 1, confirm) || CopyRates(_Symbol, SignalFrame, 2, 1, setup) != 1)
      return SIGNAL_WAIT;

   const bool lift = before <= -CCIThreshold && trigger > -CCIThreshold && confirm > -CCIThreshold;
   const bool fall = before >= CCIThreshold && trigger < CCIThreshold && confirm < CCIThreshold;
   const double above = RequireBreakOfTriggerExtreme ? setup[0].high : setup[0].close;
   const double below = RequireBreakOfTriggerExtreme ? setup[0].low : setup[0].close;
   const double body = closed.close - closed.open;
   if(lift && closed.close > above && body > MinConfirmBodyATR * atr)
      return SIGNAL_LONG;
   if(fall && closed.close < below && -body > MinConfirmBodyATR * atr)
      return SIGNAL_SHORT;
   return SIGNAL_NONE;
}
