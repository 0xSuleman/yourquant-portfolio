// SPDX-License-Identifier: MIT
#property strict
#property version "1.00"
#property indicator_chart_window
#property indicator_buffers 9
#property indicator_plots 3
#property indicator_label1 "VWAP"
#property indicator_type1 DRAW_LINE
#property indicator_width1 2
#property indicator_color1 clrDarkGoldenrod
#property indicator_label2 "Upper deviation"
#property indicator_type2 DRAW_LINE
#property indicator_color2 clrIndianRed
#property indicator_label3 "Lower deviation"
#property indicator_type3 DRAW_LINE
#property indicator_color3 clrSeaGreen

enum ResetPeriod { BROKER_DAY, BROKER_WEEK, BROKER_MONTH, FIXED_TIME };
enum SourceVolume { TICK_COUNT, REAL_VOLUME };
input ResetPeriod Reset = BROKER_DAY;
input SourceVolume Weight = TICK_COUNT;
input datetime AnchorTime = D'2026.01.01 00:00';
input double Deviations = 2.0;
input int MinWeightedBars = 4;
input bool RequireObservedReset = true;

double Mid[], Top[], Bottom[];
double TotalWeight[], Mean[], M2[], Count[], Key[], Ready[];

long Bucket(const datetime stamp)
{
   if(Reset == FIXED_TIME)
      return stamp >= AnchorTime ? 1 : 0;
   MqlDateTime t;
   if(!TimeToStruct(stamp, t))
      return -1;
   if(Reset == BROKER_MONTH)
      return t.year * 100 + t.mon;
   if(Reset == BROKER_DAY)
      return t.year * 10000 + t.mon * 100 + t.day;
   const int since_monday = (t.day_of_week + 6) % 7;
   t.hour = 0;
   t.min = 0;
   t.sec = 0;
   return (long)StructToTime(t) - (long)since_monday * 86400;
}

int OnInit()
{
   if(Deviations <= 0 || MinWeightedBars < 1 || (Reset != FIXED_TIME && PeriodSeconds(_Period) >= 86400))
      return INIT_PARAMETERS_INCORRECT;
   SetIndexBuffer(0, Mid, INDICATOR_DATA);
   SetIndexBuffer(1, Top, INDICATOR_DATA);
   SetIndexBuffer(2, Bottom, INDICATOR_DATA);
   SetIndexBuffer(3, TotalWeight, INDICATOR_CALCULATIONS);
   SetIndexBuffer(4, Mean, INDICATOR_CALCULATIONS);
   SetIndexBuffer(5, M2, INDICATOR_CALCULATIONS);
   SetIndexBuffer(6, Count, INDICATOR_CALCULATIONS);
   SetIndexBuffer(7, Key, INDICATOR_CALCULATIONS);
   SetIndexBuffer(8, Ready, INDICATOR_CALCULATIONS);
   IndicatorSetString(INDICATOR_SHORTNAME, "YQ anchored VWAP");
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
   ArraySetAsSeries(close, false);
   ArraySetAsSeries(ticks, false);
   ArraySetAsSeries(volume, false);
   const int first = previous > 0 && previous <= total ? previous - 1 : 0;
   for(int i = first; i < total; i++)
   {
      const long bucket = Bucket(time[i]);
      const bool same = i > 0 && Key[i-1] == (double)bucket;
      Key[i] = (double)bucket;
      TotalWeight[i] = same ? TotalWeight[i-1] : 0;
      Mean[i] = same ? Mean[i-1] : 0;
      M2[i] = same ? M2[i-1] : 0;
      Count[i] = same ? Count[i-1] : 0;
      const bool active = bucket >= 0 && (Reset != FIXED_TIME || bucket == 1);
      const bool observed = i > 0 || (Reset == FIXED_TIME && time[i] == AnchorTime);
      Ready[i] = same ? Ready[i-1] : active && (!RequireObservedReset || observed) ? 1 : 0;
      Mid[i] = EMPTY_VALUE;
      Top[i] = EMPTY_VALUE;
      Bottom[i] = EMPTY_VALUE;
      if(!active || i == total - 1)
         continue;

      const double weight = (double)(Weight == REAL_VOLUME ? volume[i] : ticks[i]);
      if(weight > 0)
      {
         const double price = (high[i] + low[i] + close[i]) / 3;
         const double total_weight = TotalWeight[i] + weight;
         const double delta = price - Mean[i];
         Mean[i] += weight * delta / total_weight;
         M2[i] += weight * delta * (price - Mean[i]);
         TotalWeight[i] = total_weight;
         Count[i]++;
      }
      if(Ready[i] > 0 && Count[i] >= MinWeightedBars && TotalWeight[i] > 0)
      {
         const double width = Deviations * MathSqrt(MathMax(0, M2[i] / TotalWeight[i]));
         Mid[i] = Mean[i];
         Top[i] = Mean[i] + width;
         Bottom[i] = Mean[i] - width;
      }
   }
   return total;
}
