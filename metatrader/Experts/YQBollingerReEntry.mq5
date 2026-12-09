// SPDX-License-Identifier: MIT
#property strict
#property version "1.00"
#property description "Bollinger band re-entry under an ADX range filter"
#include "..\YourQuantTester.mqh"

input group "Bollinger re-entry"
input int BandLength = 24;
input double Deviations = 2.2;
input int ADXLength = 14;
input double ADXCeiling = 22;
input double MinBandWidthATR = 1.4;
input double MaxBodyATR = 1.5;
int bands = INVALID_HANDLE;
int adx = INVALID_HANDLE;

bool ConfigureSignal()
{
   if(BandLength < 5 || Deviations <= 0 || ADXLength < 3 || ADXCeiling <= 0 ||
      ADXCeiling > 100 || MinBandWidthATR <= 0 || MaxBodyATR <= 0)
      return false;
   bands = iBands(_Symbol, SignalFrame, BandLength, 0, Deviations, PRICE_CLOSE);
   adx = iADX(_Symbol, SignalFrame, ADXLength);
   return bands != INVALID_HANDLE && adx != INVALID_HANDLE;
}
void ReleaseSignal()
{
   ReleaseLine(bands);
   ReleaseLine(adx);
}

SignalResult EvaluateSignal(const MqlRates &closed, const double atr)
{
   double center, upper, lower, prior_upper, prior_lower, regime;
   MqlRates prior[1];
   if(BarsCalculated(bands) <= BandLength + 2 || BarsCalculated(adx) <= 2 * ADXLength ||
      !ReadLine(bands, 0, 1, center) || !ReadLine(bands, 1, 1, upper) || !ReadLine(bands, 2, 1, lower) ||
      !ReadLine(bands, 1, 2, prior_upper) || !ReadLine(bands, 2, 2, prior_lower) ||
      !ReadLine(adx, 0, 1, regime) || CopyRates(_Symbol, SignalFrame, 2, 1, prior) != 1)
      return SIGNAL_WAIT;

   if(regime > ADXCeiling || upper - lower < MinBandWidthATR * atr || MathAbs(closed.close - closed.open) > MaxBodyATR * atr)
      return SIGNAL_NONE;

   if(prior[0].close < prior_lower && closed.close > lower && closed.close < center)
      return SIGNAL_LONG;
   if(prior[0].close > prior_upper && closed.close < upper && closed.close > center)
      return SIGNAL_SHORT;
   return SIGNAL_NONE;
}
