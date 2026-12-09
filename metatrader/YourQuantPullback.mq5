// SPDX-License-Identifier: MIT
#property strict
#property version "1.00"
#property description "YourQuant EMA/RSI pullback strategy for MT5 Strategy Tester"
#include <Trade/Trade.mqh>

input ENUM_TIMEFRAMES SignalFrame = PERIOD_M15;
input int FastEMA = 20;
input int SlowEMA = 50;
input int RSILength = 14;
input int ATRLength = 14;
input double StopATR = 2.0;
input double TargetR = 1.5;
input double RiskPercent = 0.5;
input double MaxLots = 1.0;
input int MaxSpreadPoints = 50; // 0 disables this filter
input ulong Magic = 840521;

CTrade trade;
int fast = INVALID_HANDLE;
int slow = INVALID_HANDLE;
int rsi = INVALID_HANDLE;
int atr = INVALID_HANDLE;
datetime lastBar = 0;

int OnInit()
{
   if(!MQLInfoInteger(MQL_TESTER))
   {
      Print("Run this EA inside MT5 Strategy Tester.");
      return INIT_FAILED;
   }
   if(FastEMA < 2 || SlowEMA <= FastEMA || RSILength < 2 || ATRLength < 2 ||
      StopATR <= 0 || TargetR <= 0 || RiskPercent <= 0 || RiskPercent > 5 ||
      MaxLots <= 0 || MaxSpreadPoints < 0)
      return INIT_PARAMETERS_INCORRECT;

   fast = iMA(_Symbol, SignalFrame, FastEMA, 0, MODE_EMA, PRICE_CLOSE);
   slow = iMA(_Symbol, SignalFrame, SlowEMA, 0, MODE_EMA, PRICE_CLOSE);
   rsi = iRSI(_Symbol, SignalFrame, RSILength, PRICE_CLOSE);
   atr = iATR(_Symbol, SignalFrame, ATRLength);
   if(fast == INVALID_HANDLE || slow == INVALID_HANDLE ||
      rsi == INVALID_HANDLE || atr == INVALID_HANDLE)
      return INIT_FAILED;

   trade.SetExpertMagicNumber(Magic);
   trade.SetDeviationInPoints(10);
   if(!trade.SetTypeFillingBySymbol(_Symbol))
      return INIT_FAILED;
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   if(fast != INVALID_HANDLE) IndicatorRelease(fast);
   if(slow != INVALID_HANDLE) IndicatorRelease(slow);
   if(rsi != INVALID_HANDLE) IndicatorRelease(rsi);
   if(atr != INVALID_HANDLE) IndicatorRelease(atr);
}

double VolumeForStop(const ENUM_ORDER_TYPE side, const double entry, const double stop)
{
   double profitAtStop;
   if(!OrderCalcProfit(side, _Symbol, 1.0, entry, stop, profitAtStop) || profitAtStop >= 0)
      return 0.0;
   const double budget = AccountInfoDouble(ACCOUNT_EQUITY) * RiskPercent / 100.0;
   const double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   const double minLots = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   const double cap = MathMin(MaxLots, SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX));
   if(step <= 0 || minLots <= 0 || cap < minLots)
      return 0.0;
   const double requested = MathMin(cap, budget / -profitAtStop);
   if(requested < minLots)
      return 0.0;
   double volume = NormalizeDouble(minLots + MathFloor((requested - minLots) / step) * step, 8);
   if(volume > requested + 1e-10)
      volume = NormalizeDouble(volume - step, 8);
   return volume >= minLots ? volume : 0.0;
}

void OnTick()
{
   const datetime bar = iTime(_Symbol, SignalFrame, 0);
   if(bar <= 0 || bar == lastBar)
      return;

   double fastClose[1], slowClose[1], atrClose[1], rsiClose[2];
   if(BarsCalculated(slow) <= SlowEMA + 1 ||
      CopyBuffer(fast, 0, 1, 1, fastClose) != 1 ||
      CopyBuffer(slow, 0, 1, 1, slowClose) != 1 ||
      CopyBuffer(atr, 0, 1, 1, atrClose) != 1 ||
      CopyBuffer(rsi, 0, 1, 2, rsiClose) != 2 ||
      atrClose[0] <= 0 || atrClose[0] == EMPTY_VALUE ||
      fastClose[0] == EMPTY_VALUE || slowClose[0] == EMPTY_VALUE ||
      rsiClose[0] == EMPTY_VALUE || rsiClose[1] == EMPTY_VALUE)
      return;
   lastBar = bar;

   // CopyBuffer writes the older value into index 0.
   const bool buy = fastClose[0] > slowClose[0] && rsiClose[0] <= 45 && rsiClose[1] > 45;
   const bool sell = fastClose[0] < slowClose[0] && rsiClose[0] >= 55 && rsiClose[1] < 55;
   if(!buy && !sell)
      return;
   if(PositionSelect(_Symbol))
   {
      Print("Signal skipped: symbol already has an open position");
      return;
   }

   MqlTick quote;
   const double tickSize = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   if(!SymbolInfoTick(_Symbol, quote) || quote.bid <= 0 || quote.ask < quote.bid || tickSize <= 0)
   {
      Print("Signal skipped: invalid quote or tick size");
      return;
   }
   const double spread = quote.ask - quote.bid;
   if(MaxSpreadPoints > 0 && spread > MaxSpreadPoints * _Point + tickSize * 1e-8)
   {
      Print("Signal skipped: spread exceeds configured cap");
      return;
   }

   const ENUM_ORDER_TYPE side = buy ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
   const double entry = buy ? quote.ask : quote.bid;
   const double minimum = SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL) * _Point + spread + tickSize;
   const double distance = MathMax(minimum, atrClose[0] * StopATR);
   const double stop = NormalizeDouble((buy ? MathFloor((entry - distance) / tickSize)
                                            : MathCeil((entry + distance) / tickSize)) * tickSize, _Digits);
   const double targetDistance = MathMax(minimum, MathAbs(entry - stop) * TargetR);
   const double target = NormalizeDouble((buy ? MathCeil((entry + targetDistance) / tickSize)
                                              : MathFloor((entry - targetDistance) / tickSize)) * tickSize, _Digits);
   const double volume = VolumeForStop(side, entry, stop);
   if(stop <= 0 || target <= 0 || volume <= 0)
   {
      Print("Signal skipped: broker volume floor or invalid bracket");
      return;
   }

   const bool sent = buy ? trade.Buy(volume, _Symbol, entry, stop, target, "YourQuant RSI")
                         : trade.Sell(volume, _Symbol, entry, stop, target, "YourQuant RSI");
   const uint code = trade.ResultRetcode();
   const bool accepted = code == TRADE_RETCODE_DONE || code == TRADE_RETCODE_DONE_PARTIAL ||
                         code == TRADE_RETCODE_PLACED;
   PrintFormat("%s %s %.8f lots, stop %.*f, target %.*f, retcode %u (%s)",
               sent && accepted ? "Accepted" : "Rejected",
               buy ? "BUY" : "SELL", volume, _Digits, stop, _Digits, target,
               code, trade.ResultRetcodeDescription());
}
