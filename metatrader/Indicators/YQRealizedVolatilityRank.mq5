// SPDX-License-Identifier: MIT
#property strict
#property version "1.00"
#property indicator_separate_window
#property indicator_buffers 4
#property indicator_plots 3
#property indicator_type1 DRAW_COLOR_LINE
#property indicator_label1 "Prior-window volatility percentile"
#property indicator_width1 2
#property indicator_color1 clrSlateGray,clrSteelBlue,clrIndianRed
#property indicator_type2 DRAW_NONE
#property indicator_label2 "Volatility per bar (%)"
#property indicator_type3 DRAW_NONE
#property indicator_label3 "Average log return per bar (%)"
#property indicator_minimum 0
#property indicator_maximum 100
#property indicator_level1 20
#property indicator_level2 80
#property indicator_levelcolor clrSlateGray

input int VolatilityBars = 24;
input int RankBars = 100;
input double CompressionPercentile = 20;
input double ExpansionPercentile = 80;
double Rank[], Colors[], Volatility[], MeanReturn[];

int OnInit()
{
   if(VolatilityBars < 3 || VolatilityBars > 500 || RankBars < 10 || RankBars > 1000 ||
      CompressionPercentile < 0 || ExpansionPercentile > 100 || CompressionPercentile >= ExpansionPercentile)
      return INIT_PARAMETERS_INCORRECT;
   SetIndexBuffer(0, Rank, INDICATOR_DATA);
   SetIndexBuffer(1, Colors, INDICATOR_COLOR_INDEX);
   SetIndexBuffer(2, Volatility, INDICATOR_DATA);
   SetIndexBuffer(3, MeanReturn, INDICATOR_DATA);
   PlotIndexSetInteger(0, PLOT_DRAW_BEGIN, VolatilityBars + RankBars);
   IndicatorSetDouble(INDICATOR_LEVELVALUE, 0, CompressionPercentile);
   IndicatorSetDouble(INDICATOR_LEVELVALUE, 1, ExpansionPercentile);
   IndicatorSetString(INDICATOR_SHORTNAME, "YQ realized volatility rank");
   return INIT_SUCCEEDED;
}

bool Estimate(const double &prices[], const int end, double &average, double &sigma)
{
   double mean = 0, m2 = 0;
   int n = 0;
   for(int i = end - VolatilityBars + 1; i <= end; i++)
   {
      if(prices[i] <= 0 || prices[i-1] <= 0)
         return false;
      const double ret = MathLog(prices[i] / prices[i-1]);
      n++;
      const double delta = ret - mean;
      mean += delta / n;
      m2 += delta * (ret - mean);
   }
   average = 100 * mean;
   sigma = 100 * MathSqrt(MathMax(0, m2 / (n - 1)));
   return true;
}

int OnCalculate(const int total, const int previous, const datetime &time[],
                const double &open[], const double &high[], const double &low[], const double &close[],
                const long &ticks[], const long &volume[], const int &spread[])
{
   if(total <= VolatilityBars)
      return 0;
   ArraySetAsSeries(close, false);
   const int first = previous > 0 && previous <= total ? previous - 1 : 0;
   for(int i = first; i < total; i++)
   {
      Rank[i] = EMPTY_VALUE;
      Colors[i] = 0;
      Volatility[i] = EMPTY_VALUE;
      MeanReturn[i] = EMPTY_VALUE;
      if(i < VolatilityBars || i == total - 1)
         continue;
      if(!Estimate(close, i, MeanReturn[i], Volatility[i]))
         continue;
      if(i < VolatilityBars + RankBars)
         continue;
      int below = 0, tied = 0, valid = 0;
      for(int j = i - RankBars; j < i; j++)
      {
         if(Volatility[j] == EMPTY_VALUE)
            continue;
         valid++;
         if(MathAbs(Volatility[j] - Volatility[i]) <= 1e-12)
            tied++;
         else if(Volatility[j] < Volatility[i])
            below++;
      }
      if(valid != RankBars)
         continue;
      Rank[i] = 100.0 * (below + 0.5 * tied) / valid;
      Colors[i] = Rank[i] <= CompressionPercentile ? 1 : Rank[i] >= ExpansionPercentile ? 2 : 0;
   }
   return total;
}
