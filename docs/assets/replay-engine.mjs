// SPDX-License-Identifier: MIT
// Independent execution model for the portfolio's synthetic replay.
export const BAR_COUNT = 240
const INITIAL_EQUITY = 10_000
const ATR_LENGTH = 14
const NOTIONAL_FRACTION = 0.1

export const COSTS = Object.freeze({
  base: Object.freeze({ fee: 0.0005, slip: 0.0002 }),
  stress: Object.freeze({ fee: 0.0012, slip: 0.0008 }),
  none: Object.freeze({ fee: 0, slip: 0 }),
})

export function pricePath(scenario) {
  const seeds = { trend: 4289, range: 1578, gaps: 5941 }
  if (!Object.hasOwn(seeds, scenario)) throw new RangeError('Unknown price path')
  let state = seeds[scenario]
  const random = () => {
    state = (Math.imul(1664525, state) + 1013904223) >>> 0
    return state / 2 ** 32
  }
  const bars = []
  let previous = 100
  for (let i = 0; i < BAR_COUNT; i += 1) {
    const rangeDrift = (100 - previous) * 0.13
    const trendDrift = i < 48 ? -0.08 : i < 140 ? 0.27 : -0.24
    const gap = scenario === 'gaps' && i > 30 && i % 27 === 0
      ? (i % 2 === 0 ? -1 : 1) * (3.5 + random() * 3)
      : 0
    const open = previous + gap + (random() - 0.5) * 0.23
    const drift = scenario === 'range' ? rangeDrift : trendDrift
    const noise = (random() - 0.5) * (scenario === 'gaps' ? 2.65 : 1.57)
    const close = open + drift + noise
    const high = Math.max(open, close) + 0.11 + random() * 0.53
    const low = Math.min(open, close) - 0.11 - random() * 0.53
    bars.push({ open, high, low, close })
    previous = close
  }
  return bars
}

function exitAt(bar, position, slippage) {
  const { direction, stop, target } = position
  const stopFill = (price, reason) => ({ price: price * (1 - direction * slippage), reason })
  if (direction * (bar.open - stop) <= 0) return stopFill(bar.open, 'Stop at open')
  if (direction * (bar.open - target) >= 0) return { price: target, reason: 'Target at open' }
  const stopTouched = direction === 1 ? bar.low <= stop : bar.high >= stop
  const targetTouched = direction === 1 ? bar.high >= target : bar.low <= target
  if (stopTouched) return stopFill(stop, targetTouched ? 'Both touched · stop first' : 'Stop')
  return targetTouched ? { price: target, reason: 'Target' } : null
}

export function simulate(bars, lookback = 20, costs = COSTS.base) {
  if (!Number.isInteger(lookback) || lookback < 2) throw new RangeError('Invalid lookback')

  const series = []
  const trades = []
  let cash = INITIAL_EQUITY
  let equity = cash
  let peak = equity
  let drawdown = 0
  let fees = 0
  let position = null
  let pending = null
  let atr = 0

  for (const [i, bar] of bars.entries()) {
    const previous = bars[i - 1]
    // A pending order contains only information known at the previous close.
    if (pending) {
      const { direction, stopDistance, signalBar } = pending
      const fill = bar.open * (1 + direction * costs.slip)
      const quantity = cash * NOTIONAL_FRACTION / fill
      const entryFee = fill * quantity * costs.fee
      position = {
        direction, signalBar, entryBar: i + 1, fill, quantity, entryFee, stopDistance,
        stop: fill - direction * stopDistance,
        target: fill + direction * stopDistance * 2,
      }
      cash -= entryFee
      fees += entryFee
      pending = null
    }

    if (position) {
      const exit = exitAt(bar, position, costs.slip)
      if (exit) {
        const gross = (exit.price - position.fill) * position.quantity * position.direction
        const exitFee = exit.price * position.quantity * costs.fee
        cash += gross - exitFee
        fees += exitFee
        trades.push({
          ...position, exitBar: i + 1, exitPrice: exit.price, reason: exit.reason,
          gross, fees: position.entryFee + exitFee, net: gross - position.entryFee - exitFee,
        })
        position = null
      }
    }

    equity = cash + (position ? (bar.close - position.fill) * position.quantity * position.direction : 0)
    peak = Math.max(peak, equity)
    drawdown = Math.max(drawdown, (peak - equity) / peak)

    const trueRange = previous
      ? Math.max(bar.high - bar.low, Math.abs(bar.high - previous.close), Math.abs(bar.low - previous.close))
      : bar.high - bar.low
    atr += (trueRange - atr) / Math.min(i + 1, ATR_LENGTH)
    const history = i >= lookback ? bars.slice(i - lookback, i) : []
    const upper = history.length ? Math.max(...history.map(item => item.high)) : null
    const lower = history.length ? Math.min(...history.map(item => item.low)) : null
    const prior = series.at(-1)
    let signal = 0
    if (prior?.upper != null && i >= ATR_LENGTH - 1) {
      if (bar.close > upper && previous.close <= prior.upper) signal = 1
      if (bar.close < lower && previous.close >= prior.lower) signal = -1
    }
    if (signal && !position && atr > 0) pending = { direction: signal, signalBar: i + 1, stopDistance: 2 * atr }
    series.push({ ...bar, upper, lower, signal })
  }
  return {
    series, trades, fees, drawdown, openPosition: Boolean(position), pendingSignal: Boolean(pending),
    equityChange: (equity - INITIAL_EQUITY) / INITIAL_EQUITY,
  }
}
