// SPDX-License-Identifier: MIT
#property strict
#property version "1.00"
#property indicator_chart_window
#property indicator_buffers 8
#property indicator_plots 3
#property indicator_label1 "Locked high"
#property indicator_type1 DRAW_LINE
#property indicator_color1 clrSeaGreen
#property indicator_label2 "Locked low"
#property indicator_type2 DRAW_LINE
#property indicator_color2 clrIndianRed
#property indicator_label3 "Locked midpoint"
#property indicator_type3 DRAW_LINE
#property indicator_color3 clrSlateGray
#property indicator_style3 STYLE_DOT

input int StartHour = 8;
input int StartMinute = 0;
input int RangeMinutes = 30;
input int DisplayUntilHour = 17;

double HighPlot[], LowPlot[], MidPlot[];
double HighState[], LowState[], CountState[], VerifiedState[], DayState[];
int seconds_per_bar;
int start_second;
int end_second;
int count_expected;

int OnInit()
{
   seconds_per_bar = PeriodSeconds(_Period);
   start_second = (StartHour * 60 + StartMinute) * 60;
   end_second = start_second + RangeMinutes * 60;
   if(StartHour < 0 || StartHour > 23 || StartMinute < 0 || StartMinute > 59 ||
      DisplayUntilHour < 1 || DisplayUntilHour > 23 || end_second >= DisplayUntilHour * 3600 ||
      seconds_per_bar < 60 || seconds_per_bar >= 3600 || RangeMinutes <= 0 ||
      start_second % seconds_per_bar != 0 || RangeMinutes * 60 % seconds_per_bar != 0)
      return INIT_PARAMETERS_INCORRECT;
   count_expected = RangeMinutes * 60 / seconds_per_bar;

   SetIndexBuffer(0, HighPlot, INDICATOR_DATA);
   SetIndexBuffer(1, LowPlot, INDICATOR_DATA);
   SetIndexBuffer(2, MidPlot, INDICATOR_DATA);
   SetIndexBuffer(3, HighState, INDICATOR_CALCULATIONS);
   SetIndexBuffer(4, LowState, INDICATOR_CALCULATIONS);
   SetIndexBuffer(5, CountState, INDICATOR_CALCULATIONS);
   SetIndexBuffer(6, VerifiedState, INDICATOR_CALCULATIONS);
   SetIndexBuffer(7, DayState, INDICATOR_CALCULATIONS);
   IndicatorSetString(INDICATOR_SHORTNAME, "YQ broker session range");
   return INIT_SUCCEEDED;
}

int OnCalculate(const int total, const int previous, const datetime &time[],
                const double &open[], const double &high[], const double &low[], const double &close[],
                const long &ticks[], const long &volume[], const int &spread[])
{
   if(total <= 0)
      return 0;
   ArraySetAsSeries(time, false);
   ArraySetAsSeries(high, false);
   ArraySetAsSeries(low, false);
   const int start = previous > 0 && previous <= total ? previous - 1 : 0;
   for(int i = start; i < total; i++)
   {
      MqlDateTime t;
      if(!TimeToStruct(time[i], t))
         return 0;
      const double day = t.year * 10000 + t.mon * 100 + t.day;
      const int second = t.hour * 3600 + t.min * 60 + t.sec;
      const bool same_day = i > 0 && DayState[i-1] == day;
      DayState[i] = day;
      HighState[i] = same_day ? HighState[i-1] : 0;
      LowState[i] = same_day ? LowState[i-1] : 0;
      CountState[i] = same_day ? CountState[i-1] : 0;
      VerifiedState[i] = same_day ? VerifiedState[i-1] : 0;
      HighPlot[i] = EMPTY_VALUE;
      LowPlot[i] = EMPTY_VALUE;
      MidPlot[i] = EMPTY_VALUE;

      if(i == total - 1)
         continue; // Never use unfinished candles in the opening range.
      if(second >= start_second && second < end_second)
      {
         if(second == start_second)
         {
            VerifiedState[i] = 1;
            HighState[i] = high[i];
            LowState[i] = low[i];
         }
         const int expected_second = start_second + (int)CountState[i] * seconds_per_bar;
         if(second != expected_second)
            VerifiedState[i] = 0;
         if(VerifiedState[i] > 0)
         {
            HighState[i] = MathMax(HighState[i], high[i]);
            LowState[i] = MathMin(LowState[i], low[i]);
         }
         CountState[i]++;
      }
      if(second >= end_second && second < DisplayUntilHour * 3600 &&
         VerifiedState[i] > 0 && (int)CountState[i] == count_expected)
      {
         HighPlot[i] = HighState[i];
         LowPlot[i] = LowState[i];
         MidPlot[i] = (HighState[i] + LowState[i]) / 2;
      }
   }
   return total;
}
