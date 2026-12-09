// SPDX-License-Identifier: MIT
#property strict
#property version "1.00"
#property indicator_separate_window
#property indicator_buffers 3
#property indicator_plots 2
#property indicator_type1 DRAW_COLOR_HISTOGRAM
#property indicator_label1 "Trend score"
#property indicator_color1 clrSlateGray,clrSeaGreen,clrIndianRed
#property indicator_width1 3
#property indicator_type2 DRAW_NONE
#property indicator_label2 "ADX"
#property indicator_minimum -100
#property indicator_maximum 100
#property indicator_level1 0
#property indicator_levelcolor clrSlateGray

input int FastEMA = 20;
input int SlowEMA = 55;
input int ATRLength = 14;
input int ADXLength = 14;
input double MinimumADX = 20;
input double SlopeWeight = 2.0;
double Score[], ColorIndex[], ADXReadout[];
int fast = INVALID_HANDLE, slow = INVALID_HANDLE, atr = INVALID_HANDLE, adx = INVALID_HANDLE;

int OnInit()
{
   if(FastEMA < 2 || SlowEMA <= FastEMA || ATRLength < 2 || ADXLength < 2 ||
      MinimumADX < 0 || MinimumADX > 100 || SlopeWeight < 0 || SlopeWeight > 10)
      return INIT_PARAMETERS_INCORRECT;
   SetIndexBuffer(0, Score, INDICATOR_DATA);
   SetIndexBuffer(1, ColorIndex, INDICATOR_COLOR_INDEX);
   SetIndexBuffer(2, ADXReadout, INDICATOR_DATA);
   fast = iMA(_Symbol, _Period, FastEMA, 0, MODE_EMA, PRICE_CLOSE);
   slow = iMA(_Symbol, _Period, SlowEMA, 0, MODE_EMA, PRICE_CLOSE);
   atr = iATR(_Symbol, _Period, ATRLength);
   adx = iADX(_Symbol, _Period, ADXLength);
   IndicatorSetString(INDICATOR_SHORTNAME, "YQ trend and ADX regime");
   return fast != INVALID_HANDLE && slow != INVALID_HANDLE && atr != INVALID_HANDLE && adx != INVALID_HANDLE ?
      INIT_SUCCEEDED : INIT_FAILED;
}

void OnDeinit(const int reason)
{
   if(fast != INVALID_HANDLE) IndicatorRelease(fast);
   if(slow != INVALID_HANDLE) IndicatorRelease(slow);
   if(atr != INVALID_HANDLE) IndicatorRelease(atr);
   if(adx != INVALID_HANDLE) IndicatorRelease(adx);
}

int OnCalculate(const int total, const int previous, const datetime &time[],
                const double &open[], const double &high[], const double &low[], const double &close[],
                const long &ticks[], const long &volume[], const int &spread[])
{
   const int warmup = (int)MathMax(SlowEMA, MathMax(2 * ADXLength, ATRLength)) + 1;
   if(total <= warmup || BarsCalculated(fast) < total || BarsCalculated(slow) < total ||
      BarsCalculated(atr) < total || BarsCalculated(adx) < total)
      return previous;

   const int start = previous > 1 && previous <= total ? previous - 1 : 0;
   const int base = (int)MathMax(0, start - 1);
   const int count = total - base;
   double f[], s[], a[], d[], plus[], minus[];
   if(CopyBuffer(fast, 0, 0, count, f) != count || CopyBuffer(slow, 0, 0, count, s) != count ||
      CopyBuffer(atr, 0, 0, count, a) != count || CopyBuffer(adx, 0, 0, count, d) != count ||
      CopyBuffer(adx, 1, 0, count, plus) != count || CopyBuffer(adx, 2, 0, count, minus) != count)
      return previous;

   for(int i = start; i < total; i++)
   {
      Score[i] = EMPTY_VALUE;
      ColorIndex[i] = 0;
      ADXReadout[i] = EMPTY_VALUE;
      const int j = i - base;
      if(i < warmup || i == total - 1 || j == 0 || a[j] <= 0 || a[j] == EMPTY_VALUE ||
         d[j] == EMPTY_VALUE || f[j] == EMPTY_VALUE || f[j-1] == EMPTY_VALUE || s[j] == EMPTY_VALUE ||
         plus[j] == EMPTY_VALUE || minus[j] == EMPTY_VALUE)
         continue;

      const double spread_atr = (f[j] - s[j]) / a[j];
      const double slope_atr = (f[j] - f[j-1]) / a[j];
      const double di_balance = (plus[j] - minus[j]) / 100;
      const double raw = (spread_atr + slope_atr * SlopeWeight + di_balance) * 45;
      Score[i] = MathMax(-100, MathMin(100, raw));
      ADXReadout[i] = d[j];
      if(d[j] >= MinimumADX && spread_atr > 0 && slope_atr > 0 && di_balance > 0)
         ColorIndex[i] = 1;
      if(d[j] >= MinimumADX && spread_atr < 0 && slope_atr < 0 && di_balance < 0)
         ColorIndex[i] = 2;
   }
   return total;
}
