import { BAR_COUNT, COSTS, pricePath, simulate } from './replay-engine.mjs?v=3'

const money = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' })
const percent = new Intl.NumberFormat('en-US', { style: 'percent', maximumFractionDigits: 2, signDisplay: 'exceptZero' })
const points = new Intl.NumberFormat('en-US', { maximumFractionDigits: 2, signDisplay: 'exceptZero' })
const costLabels = { none: 'Zero cost', base: 'Base', stress: 'Stress' }

function renderCostStudy(table, results, selected) {
  const reference = results.none.equityChange
  const rows = Object.entries(costLabels).map(([key, label]) => {
    const row = document.createElement('tr')
    const title = document.createElement('th')
    title.scope = 'row'
    title.textContent = key === selected ? label + ' (shown)' : label
    row.toggleAttribute('data-selected', key === selected)
    row.append(title)
    const run = results[key]
    const impact = 100 * (run.equityChange - reference)
    const values = [
      percent.format(run.equityChange),
      key === 'none' ? '—' : points.format(impact) + ' pp',
      percent.format(run.drawdown).replace(/^\+/, ''),
    ]
    for (const value of values) {
      const cell = document.createElement('td')
      cell.textContent = value
      row.append(cell)
    }
    return row
  })
  table.replaceChildren(...rows)
}

function paintChart(canvas, rows, options = {}) {
  const { width, height } = canvas.getBoundingClientRect()
  if (!width || !height || !rows.length) return
  const ratio = Math.min(2, window.devicePixelRatio || 1)
  canvas.width = Math.round(width * ratio)
  canvas.height = Math.round(height * ratio)
  const ctx = canvas.getContext('2d')
  if (!ctx) return
  ctx.scale(ratio, ratio)
  const style = getComputedStyle(canvas)
  const color = token => style.getPropertyValue(token).trim()
  const palette = {
    background: color('--surface'),
    text: color('--text'),
    grid: color('--chart-grid'),
    axis: color('--muted'),
    channel: color('--chart-channel'),
    rising: color('--chart-up'),
    falling: color('--chart-down'),
    signal: color('--gold'),
  }
  ctx.fillStyle = palette.background
  ctx.fillRect(0, 0, width, height)

  const left = 14
  const top = 18
  const right = width - 53
  const bottom = height - 31
  const barWidth = (right - left) / rows.length
  const floor = Math.min(...rows.map(row => Math.min(row.low, row.lower ?? row.low)))
  const ceiling = Math.max(...rows.map(row => Math.max(row.high, row.upper ?? row.high)))
  const pad = (ceiling - floor) * .10 || 1
  const low = floor - pad
  const high = ceiling + pad
  const y = price => top + (high - price) / (high - low) * (bottom - top)
  const x = index => left + barWidth * (index + .5)
  ctx.font = '11px ui-monospace, Menlo, monospace'
  ctx.strokeStyle = palette.grid
  ctx.fillStyle = palette.axis
  ctx.textBaseline = 'middle'

  for (let i = 0; i <= 4; i += 1) {
    const value = high - (high - low) * i / 4
    const line = y(value)
    ctx.beginPath()
    ctx.moveTo(left, line)
    ctx.lineTo(right, line)
    ctx.stroke()
    ctx.fillText(value.toFixed(1), right + 7, line)
  }

  ctx.textAlign = 'center'
  for (const part of [.08, .34, .60, .86]) {
    const index = Math.min(rows.length - 1, Math.floor(rows.length * part))
    const line = x(index)
    ctx.beginPath()
    ctx.moveTo(line, top)
    ctx.lineTo(line, bottom)
    ctx.stroke()
    ctx.fillText('Bar ' + (options.start + index + 1), line, bottom + 16)
  }

  const first = rows.findIndex(row => row.upper != null)
  if (first >= 0) {
    const channelRows = rows.slice(first)
    ctx.beginPath()
    channelRows.forEach((row, index) => ctx.lineTo(x(first + index), y(row.upper)))
    for (let i = rows.length - 1; i >= first; i -= 1) ctx.lineTo(x(i), y(rows[i].lower))
    ctx.closePath()
    ctx.fillStyle = palette.channel
    ctx.globalAlpha = 0.08
    ctx.fill()
    ctx.globalAlpha = 1
    ctx.strokeStyle = palette.channel
    ctx.lineWidth = 1
    ctx.setLineDash([4, 4])
    ctx.stroke()
    ctx.setLineDash([])
  }

  rows.forEach((row, index) => {
    const at = x(index)
    const rising = row.close >= row.open
    ctx.strokeStyle = rising ? palette.rising : palette.falling
    ctx.fillStyle = rising ? palette.background : palette.falling
    ctx.beginPath()
    ctx.moveTo(at, y(row.high))
    ctx.lineTo(at, y(row.low))
    ctx.stroke()
    const candleWidth = Math.max(2, barWidth * .54)
    const bodyY = Math.min(y(row.open), y(row.close))
    const bodyHeight = Math.max(1.25, Math.abs(y(row.open) - y(row.close)))
    ctx.fillRect(at - candleWidth / 2, bodyY, candleWidth, bodyHeight)
    if (rising) ctx.strokeRect(at - candleWidth / 2, bodyY, candleWidth, bodyHeight)
    if (row.signal) {
      const marker = row.signal === 1 ? y(row.low) + 6 : y(row.high) - 6
      ctx.fillStyle = palette.signal
      ctx.beginPath()
      ctx.moveTo(at, marker)
      ctx.lineTo(at - 4, marker + 6 * row.signal)
      ctx.lineTo(at + 4, marker + 6 * row.signal)
      ctx.closePath()
      ctx.fill()
    }
  })

  const drawFill = (barNumber, price, isEntry) => {
    const index = barNumber - options.start - 1
    if (index < 0 || index >= rows.length) return
    const at = x(index)
    const level = y(price)
    ctx.beginPath()
    ctx.lineWidth = 1.6
    ctx.strokeStyle = palette.text
    if (isEntry) {
      ctx.arc(at, level, 4, 0, 2 * Math.PI)
    } else {
      ctx.moveTo(at - 3, level - 3)
      ctx.lineTo(at + 3, level + 3)
      ctx.moveTo(at - 3, level + 3)
      ctx.lineTo(at + 3, level - 3)
    }
    ctx.stroke()
  }
  for (const trade of options.trades ?? []) {
    drawFill(trade.entryBar, trade.fill, true)
    if (trade.exitBar) drawFill(trade.exitBar, trade.exitPrice, false)
  }
}

function chartSlice(series, limit, end = series.length) {
  const start = Math.max(0, end - limit)
  return [series.slice(start, end), { start }]
}

const preview = document.querySelector('#preview-chart')
if (preview) {
  const { series } = simulate(pricePath('trend'))
  const firstLong = series.findIndex((row, index) => row.signal === 1 && index >= 56 && index < 105)
  const end = firstLong === -1 ? 84 : firstLong + 12
  const draw = () => paintChart(preview, ...chartSlice(series, preview.clientWidth < 420 ? 36 : 55, end))
  new ResizeObserver(draw).observe(preview)
  draw()
}

const lab = document.querySelector('[data-lab]')
if (lab) {
  const byId = id => lab.querySelector('#' + id)
  const scenario = byId('scenario')
  const lookback = byId('lookback')
  const friction = byId('friction')
  const bar = byId('bar')
  const chart = byId('lab-chart')
  const exportButton = byId('export')
  const ledgerBody = byId('ledger-body')
  let result

  bar.max = BAR_COUNT
  const draw = () => {
    if (!result) return
    const [rows, options] = chartSlice(result.series, chart.clientWidth < 420 ? 36 : 64)
    const trades = result.openPosition ? [...result.trades, result.openPosition] : result.trades
    paintChart(chart, rows, { ...options, trades })
  }

  function update(announce = true) {
    const count = Number(bar.value)
    const bars = pricePath(scenario.value).slice(0, count)
    const window = Number(lookback.value)
    const results = Object.fromEntries(
      Object.entries(COSTS).map(([key, costs]) => [key, simulate(bars, window, costs)])
    )
    result = results[friction.value]
    renderCostStudy(byId('cost-comparison'), results, friction.value)
    byId('bar-count').value = count + ' / ' + BAR_COUNT
    byId('net').textContent = percent.format(result.equityChange)
    byId('drawdown').textContent = percent.format(result.drawdown).replace(/^\+/, '')
    byId('trades').textContent = result.trades.length
    byId('fees').textContent = money.format(result.fees)
    const close = result.series.at(-1).close.toFixed(2)
    chart.setAttribute('aria-label', 'Synthetic Donchian replay through bar ' + count + ', last close ' + close + ' price units. Hollow candles rise, filled candles fall.')
    const status = result.openPosition ? 'An open position is marked to the close.' :
      result.pendingSignal ? 'A signal is waiting for the next bar.' : 'No open position or pending signal.'
    byId('ledger-note').textContent = 'Closed trades through bar ' + count + '. ' + status
    if (announce) {
      byId('run-summary').textContent = 'Bar ' + count + '. ' + result.trades.length + ' closed trades. Net equity change ' + percent.format(result.equityChange) + '.'
    }

    const rows = result.trades.map(trade => {
      const row = document.createElement('tr')
      for (const value of [
        trade.direction === 1 ? 'Long' : 'Short',
        [trade.signalBar, trade.entryBar, trade.exitBar].join(' → '), trade.reason, money.format(trade.net),
      ]) {
        const cell = document.createElement('td')
        cell.textContent = value
        row.append(cell)
      }
      return row
    })
    if (!rows.length) {
      const row = document.createElement('tr')
      const cell = document.createElement('td')
      cell.colSpan = 4
      cell.textContent = 'No trades have closed at this replay position.'
      row.append(cell)
      rows.push(row)
    }
    ledgerBody.replaceChildren(...rows)
    exportButton.disabled = !result.trades.length
    draw()
  }

  for (const control of [scenario, lookback, friction]) control.addEventListener('change', () => update())
  bar.addEventListener('input', () => update(false))
  bar.addEventListener('change', () => update())
  new ResizeObserver(draw).observe(chart)
  exportButton.addEventListener('click', () => {
    const header = 'side,signal_bar,entry_bar,exit_bar,entry_price,stop,target,exit_price,exit_reason,quantity,gross_usd,fees_usd,net_usd'
    const rows = result.trades.map(t => [
      t.direction === 1 ? 'long' : 'short', t.signalBar, t.entryBar, t.exitBar, t.fill.toFixed(6),
      t.stop.toFixed(6), t.target.toFixed(6), t.exitPrice.toFixed(6), t.reason, t.quantity.toFixed(8),
      t.gross.toFixed(6), t.fees.toFixed(6), t.net.toFixed(6),
    ].join(','))
    const file = new Blob([[header, ...rows].join('\r\n') + '\r\n'], { type: 'text/csv;charset=utf-8' })
    const url = URL.createObjectURL(file)
    const link = document.createElement('a')
    link.href = url
    link.download = 'yourquant-' + scenario.value + '-' + lookback.value + '-' + friction.value + '-bar-' + bar.value + '.csv'
    document.body.append(link)
    link.click()
    link.remove()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  })
  update()
}
