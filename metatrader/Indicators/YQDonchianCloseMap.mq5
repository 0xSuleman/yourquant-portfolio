// SPDX-License-Identifier: MIT
#property strict
#property version "1.00"
#property indicator_chart_window
#property indicator_buffers 5
#property indicator_plots 5
#property indicator_label1 "Prior high"
#property indicator_type1 DRAW_LINE
#property indicator_color1 clrSeaGreen
#property indicator_label2 "Prior low"
#property indicator_type2 DRAW_LINE
#property indicator_color2 clrIndianRed
#property indicator_label3 "Prior midpoint"
#property indicator_type3 DRAW_LINE
#property indicator_color3 clrSlateGray
#property indicator_style3 STYLE_DOT
#property indicator_label4 "Long close"
#property indicator_type4 DRAW_ARROW
#property indicator_color4 clrSeaGreen
#property indicator_label5 "Short close"
#property indicator_type5 DRAW_ARROW
#property indicator_color5 clrIndianRed

input int Lookback = 20;
input double CloseBufferFraction = 0.03; // Extra distance beyond the prior range edge
input bool NotifyOnNewSignal = false;
double Top[], Bottom[], Mid[], Buy[], Sell[];
datetime last_alarm_bar = 0;

int OnInit()
{
   if(Lookback < 2 || Lookback > 2000 || CloseBufferFraction < 0 || CloseBufferFraction > 1)
      return INIT_PARAMETERS_INCORRECT;
   SetIndexBuffer(0, Top, INDICATOR_DATA);
   SetIndexBuffer(1, Bottom, INDICATOR_DATA);
   SetIndexBuffer(2, Mid, INDICATOR_DATA);
   SetIndexBuffer(3, Buy, INDICATOR_DATA);
   SetIndexBuffer(4, Sell, INDICATOR_DATA);
   PlotIndexSetInteger(3, PLOT_ARROW, 233);
   PlotIndexSetInteger(4, PLOT_ARROW, 234);
   PlotIndexSetInteger(3, PLOT_ARROW_SHIFT, 7);
   PlotIndexSetInteger(4, PLOT_ARROW_SHIFT, -7);
   for(int i = 0; i < 5; i++)
      PlotIndexSetInteger(i, PLOT_DRAW_BEGIN, Lookback);
   IndicatorSetString(INDICATOR_SHORTNAME, "YQ Donchian close map");
   return INIT_SUCCEEDED;
}

int OnCalculate(const int total, const int previous, const datetime &time[],
                const double &open[], const double &high[], const double &low[], const double &close[],
                const long &ticks[], const long &volume[], const int &spread[])
{
   if(total <= Lookback)
      return 0;
   ArraySetAsSeries(time, false);
   ArraySetAsSeries(high, false);
   ArraySetAsSeries(low, false);
   ArraySetAsSeries(close, false);
   const bool rebuild = previous == 0 || previous > total;
   const int start = rebuild ? 0 : previous - 1;
   for(int i = start; i < total; i++)
   {
      Top[i] = EMPTY_VALUE;
      Bottom[i] = EMPTY_VALUE;
      Mid[i] = EMPTY_VALUE;
      Buy[i] = EMPTY_VALUE;
      Sell[i] = EMPTY_VALUE;
      if(i < Lookback)
         continue;

      double hi = high[i-1];
      double lo = low[i-1];
      for(int k = i - Lookback; k < i - 1; k++)
      {
         hi = MathMax(hi, high[k]);
         lo = MathMin(lo, low[k]);
      }
      Top[i] = hi;
      Bottom[i] = lo;
      Mid[i] = (hi + lo) / 2;
      if(i <= Lookback || i == total - 1)
         continue;

      const double current_buffer = (hi - lo) * CloseBufferFraction;
      const double prior_buffer = (Top[i-1] - Bottom[i-1]) * CloseBufferFraction;
      if(close[i] > hi + current_buffer && close[i-1] <= Top[i-1] + prior_buffer)
         Buy[i] = low[i];
      if(close[i] < lo - current_buffer && close[i-1] >= Bottom[i-1] - prior_buffer)
         Sell[i] = high[i];
   }

   const int last_closed = total - 2;
   if(last_closed >= Lookback && time[last_closed] != last_alarm_bar)
   {
      last_alarm_bar = time[last_closed];
      if(!rebuild && NotifyOnNewSignal && !MQLInfoInteger(MQL_TESTER))
      {
         if(Buy[last_closed] != EMPTY_VALUE)
            Alert("YQ Donchian close above channel: ", _Symbol, " ", EnumToString(_Period));
         if(Sell[last_closed] != EMPTY_VALUE)
            Alert("YQ Donchian close below channel: ", _Symbol, " ", EnumToString(_Period));
      }
   }
   return total;
}
