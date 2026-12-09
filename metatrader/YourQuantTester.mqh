// SPDX-License-Identifier: MIT
#ifndef YOURQUANT_TESTER_MQH
#define YOURQUANT_TESTER_MQH
#include <Trade/Trade.mqh>

input group "Simulation and risk controls"
input ENUM_TIMEFRAMES SignalFrame = PERIOD_M15;
input int RiskATRLength = 14;
input double StopATR = 2.0;
input double TargetR = 1.6;
input double RiskPercent = 0.5;
input double MaxLots = 1.0;
input double MaxFreeMarginPercent = 35.0;
input int MaxSpreadPoints = 50;          // 0 disables the spread guard
input int ExtraRiskPoints = 5;           // Additional adverse exit friction for sizing
input int MaxEntriesPerDay = 3;
input double DailyLossPercent = 2.0;     // Blocks new entries. It does not flatten positions.
input int CooldownBars = 2;
input int MaxHoldingBars = 32;           // 0 disables the time exit
input ulong Magic = 840620;

enum SignalResult
{
   SIGNAL_WAIT = -2,
   SIGNAL_SHORT = -1,
   SIGNAL_NONE = 0,
   SIGNAL_LONG = 1
};

bool ConfigureSignal();
void ReleaseSignal();
SignalResult EvaluateSignal(const MqlRates &closed, const double atr);

class TesterRisk
{
private:
   CTrade trade;
   int atr_handle;
   datetime evaluated_bar;
   datetime accepted_bar;
   int day_key;
   int entries;
   double opening_equity;
   bool day_locked;
   int evaluated_count;
   int signal_count;
   int accepted_count;
   int skipped_count;
   int rejected_count;
   int time_exit_count;

   int DayKey(const datetime when)
   {
      MqlDateTime fields;
      if(!TimeToStruct(when, fields))
         return -1;
      return fields.year * 10000 + fields.mon * 100 + fields.day;
   }

   void RefreshDay()
   {
      const int key = DayKey(TimeCurrent());
      if(key < 0)
         return;
      const double equity = AccountInfoDouble(ACCOUNT_EQUITY);
      if(key != day_key)
      {
         day_key = key;
         opening_equity = equity;
         entries = 0;
         day_locked = false;
      }
      if(!day_locked && opening_equity > 0 && equity <= opening_equity * (1 - DailyLossPercent / 100))
      {
         day_locked = true;
         PrintFormat("YQ daily entry gate: starting equity %.2f, current %.2f", opening_equity, equity);
      }
   }

   void Skip(const string detail)
   {
      skipped_count++;
      Print("YQ entry skipped: ", detail);
   }

   bool HasExposure()
   {
      if(PositionSelect(_Symbol))
         return true;
      for(int i = 0; i < OrdersTotal(); i++)
      {
         if(OrderGetTicket(i) != 0 && OrderGetString(ORDER_SYMBOL) == _Symbol)
            return true;
      }
      return false;
   }

   bool AcceptedRetcode(const uint code)
   {
      return code == TRADE_RETCODE_DONE || code == TRADE_RETCODE_DONE_PARTIAL || code == TRADE_RETCODE_PLACED;
   }

   double SnapPrice(const double raw, const double tick_size, const bool round_up)
   {
      if(raw <= 0 || tick_size <= 0)
         return 0;
      const double ticks = raw / tick_size;
      const double aligned = round_up ? MathCeil(ticks) : MathFloor(ticks);
      return NormalizeDouble(aligned * tick_size, _Digits);
   }

   double RiskVolume(const ENUM_ORDER_TYPE side, const double entry, const double worst_stop,
                     double &risk_cash, double &margin_cash)
   {
      const double minimum = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
      const double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
      const double maximum = MathMin(MaxLots, SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX));
      const double directional_limit = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_LIMIT);
      const double cap = directional_limit > 0 ? MathMin(maximum, directional_limit) : maximum;
      if(minimum <= 0 || step <= 0 || cap < minimum || worst_stop <= 0)
         return 0;

      double loss_at_min, margin_at_min;
      if(!OrderCalcProfit(side, _Symbol, minimum, entry, worst_stop, loss_at_min) || loss_at_min >= 0 ||
         !OrderCalcMargin(side, _Symbol, minimum, entry, margin_at_min) || margin_at_min < 0)
         return 0;

      const double budget = AccountInfoDouble(ACCOUNT_EQUITY) * RiskPercent / 100;
      const double free_margin = AccountInfoDouble(ACCOUNT_MARGIN_FREE);
      const double margin_budget = free_margin * MaxFreeMarginPercent / 100;
      if(budget < -loss_at_min || margin_budget < margin_at_min)
         return 0;

      const double by_risk = minimum * budget / -loss_at_min;
      const double by_margin = margin_at_min > 0 ? minimum * margin_budget / margin_at_min : cap;
      const double requested = MathMin(cap, MathMin(by_risk, by_margin));
      if(requested < minimum)
         return 0;
      const double steps = MathFloor((requested - minimum) / step);
      double lots = NormalizeDouble(minimum + step * steps, 8);
      if(lots > requested + 1e-10)
         lots = NormalizeDouble(lots - step, 8);
      if(lots < minimum)
         return 0;

      double signed_loss;
      if(!OrderCalcProfit(side, _Symbol, lots, entry, worst_stop, signed_loss) || signed_loss >= 0 ||
         !OrderCalcMargin(side, _Symbol, lots, entry, margin_cash) || margin_cash < 0)
         return 0;
      risk_cash = -signed_loss;
      if(risk_cash > budget + 1e-8 || margin_cash > margin_budget + 1e-8)
         return 0;
      return lots;
   }

   void CheckHoldingTime()
   {
      if(MaxHoldingBars <= 0 || !PositionSelect(_Symbol))
         return;
      if((ulong)PositionGetInteger(POSITION_MAGIC) != Magic)
         return;
      const datetime opened = (datetime)PositionGetInteger(POSITION_TIME);
      const int held = iBarShift(_Symbol, SignalFrame, opened, false);
      if(held < MaxHoldingBars)
         return;
      const ulong ticket = (ulong)PositionGetInteger(POSITION_TICKET);
      const bool sent = trade.PositionClose(ticket);
      const uint code = trade.ResultRetcode();
      if(sent && AcceptedRetcode(code))
         time_exit_count++;
      PrintFormat("YQ time exit: held %d bars, retcode %u (%s)", held, code, trade.ResultRetcodeDescription());
   }

   void Submit(const SignalResult signal, const double atr, const datetime bar)
   {
      if(day_locked || entries >= MaxEntriesPerDay)
      {
         Skip("daily entry or equity limit");
         return;
      }
      if(accepted_bar > 0 && CooldownBars > 0)
      {
         const int since = iBarShift(_Symbol, SignalFrame, accepted_bar, true);
         if(since < CooldownBars)
         {
            Skip("entry cooldown or history unavailable");
            return;
         }
      }
      if(HasExposure())
      {
         Skip("symbol already has a position or order");
         return;
      }

      MqlTick quote;
      const double tick_size = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
      if(!SymbolInfoTick(_Symbol, quote) || quote.bid <= 0 || quote.ask < quote.bid || tick_size <= 0)
      {
         Skip("bad quote or tick size");
         return;
      }
      const double spread = quote.ask - quote.bid;
      if(MaxSpreadPoints > 0 && spread > MaxSpreadPoints * _Point + tick_size * 1e-8)
      {
         Skip("spread exceeds limit");
         return;
      }

      const bool buy = signal == SIGNAL_LONG;
      const ENUM_ORDER_TYPE side = buy ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
      const double direction = buy ? 1.0 : -1.0;
      const double entry = buy ? quote.ask : quote.bid;
      const double broker_minimum = MathMax(0, SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL)) * _Point;
      const double minimum_distance = broker_minimum + spread + tick_size;
      const double initial_distance = MathMax(StopATR * atr, minimum_distance);
      const double stop = SnapPrice(entry - direction * initial_distance, tick_size, !buy);
      const double distance = MathAbs(entry - stop);
      const double target = SnapPrice(entry + direction * MathMax(distance * TargetR, minimum_distance), tick_size, buy);
      if(stop <= 0 || target <= 0)
      {
         Skip("invalid price bracket");
         return;
      }

      const double worst_stop = stop - direction * ExtraRiskPoints * _Point;
      double risk_cash = 0, margin_cash = 0;
      const double lots = RiskVolume(side, entry, worst_stop, risk_cash, margin_cash);
      if(lots <= 0)
      {
         Skip("broker minimum lot or margin exceeds budget");
         return;
      }

      const bool sent = buy ? trade.Buy(lots, _Symbol, entry, stop, target, "YQ tester")
                            : trade.Sell(lots, _Symbol, entry, stop, target, "YQ tester");
      const uint code = trade.ResultRetcode();
      const bool accepted = sent && AcceptedRetcode(code);
      if(accepted)
      {
         entries++;
         accepted_count++;
         accepted_bar = bar;
      }
      else
         rejected_count++;

      PrintFormat("YQ %s %s %s volume=%.8f entry=%.*f SL=%.*f TP=%.*f spread=%.1fpt planned_cost_risk=%.2f margin=%.2f retcode=%u (%s)",
                  TimeToString(bar, TIME_DATE | TIME_MINUTES), accepted ? "accepted" : "rejected",
                  buy ? "buy" : "sell", lots, _Digits, entry, _Digits, stop, _Digits, target,
                  spread / _Point, risk_cash, margin_cash, code, trade.ResultRetcodeDescription());
   }

public:
   TesterRisk()
   {
      atr_handle = INVALID_HANDLE;
      evaluated_bar = 0;
      accepted_bar = 0;
      day_key = -1;
      entries = 0;
      opening_equity = 0;
      day_locked = false;
      evaluated_count = 0;
      signal_count = 0;
      accepted_count = 0;
      skipped_count = 0;
      rejected_count = 0;
      time_exit_count = 0;
   }

   int Start()
   {
      if(!MQLInfoInteger(MQL_TESTER))
      {
         Print("YourQuant examples initialize only inside MT5 Strategy Tester.");
         return INIT_FAILED;
      }
      if(RiskATRLength < 2 || StopATR <= 0 || TargetR <= 0 || Magic == 0 ||
         RiskPercent <= 0 || RiskPercent > 5 || MaxLots <= 0 ||
         MaxFreeMarginPercent <= 0 || MaxFreeMarginPercent > 100 ||
         MaxSpreadPoints < 0 || ExtraRiskPoints < 0 || MaxEntriesPerDay < 1 ||
         DailyLossPercent <= 0 || DailyLossPercent > 100 || CooldownBars < 0 || MaxHoldingBars < 0)
         return INIT_PARAMETERS_INCORRECT;

      atr_handle = iATR(_Symbol, SignalFrame, RiskATRLength);
      if(atr_handle == INVALID_HANDLE || !ConfigureSignal())
         return INIT_FAILED;
      trade.SetExpertMagicNumber(Magic);
      trade.SetAsyncMode(false);
      trade.SetDeviationInPoints(10);
      if(!trade.SetTypeFillingBySymbol(_Symbol))
         return INIT_FAILED;
      return INIT_SUCCEEDED;
   }

   void Stop()
   {
      if(atr_handle != INVALID_HANDLE)
         IndicatorRelease(atr_handle);
      ReleaseSignal();
      if(MQLInfoInteger(MQL_TESTER))
         PrintFormat("YQ simulation tally: evaluated=%d signals=%d accepted=%d skipped=%d rejected=%d timed_exits=%d",
                     evaluated_count, signal_count, accepted_count, skipped_count, rejected_count, time_exit_count);
   }

   void Tick()
   {
      RefreshDay();
      const datetime bar = iTime(_Symbol, SignalFrame, 0);
      if(bar <= 0 || bar == evaluated_bar)
         return;

      double values[1];
      MqlRates candles[1];
      if(BarsCalculated(atr_handle) < RiskATRLength + 2 ||
         CopyBuffer(atr_handle, 0, 1, 1, values) != 1 ||
         CopyRates(_Symbol, SignalFrame, 1, 1, candles) != 1 ||
         values[0] == EMPTY_VALUE || values[0] <= 0)
         return;
      const SignalResult signal = EvaluateSignal(candles[0], values[0]);
      if(signal == SIGNAL_WAIT)
         return;

      evaluated_bar = bar;
      evaluated_count++;
      const bool exposure_before = HasExposure();
      CheckHoldingTime();
      if(signal == SIGNAL_LONG || signal == SIGNAL_SHORT)
      {
         signal_count++;
         if(exposure_before)
            Skip("position or order existed before this bar's time-exit check");
         else
            Submit(signal, values[0], bar);
      }
   }
};

TesterRisk RiskModel;
int OnInit() { return RiskModel.Start(); }
void OnTick() { RiskModel.Tick(); }
void OnDeinit(const int reason) { RiskModel.Stop(); }

bool ReadLine(const int handle, const int buffer, const int shift, double &out)
{
   double values[1];
   if(handle == INVALID_HANDLE || BarsCalculated(handle) <= shift || CopyBuffer(handle, buffer, shift, 1, values) != 1 ||
      values[0] == EMPTY_VALUE || !MathIsValidNumber(values[0]))
      return false;
   out = values[0];
   return true;
}

void ReleaseLine(int &handle)
{
   if(handle != INVALID_HANDLE)
      IndicatorRelease(handle);
   handle = INVALID_HANDLE;
}
#endif
