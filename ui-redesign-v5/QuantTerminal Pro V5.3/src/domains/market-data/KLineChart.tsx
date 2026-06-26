import React, { useEffect, useRef } from 'react'
import { createChart, ColorType, CrosshairMode, CandlestickSeries } from 'lightweight-charts'
import type { IChartApi } from 'lightweight-charts'
import './KLineChart.css'

/**
 * K线图表组件 (lightweight-charts v5 正确用法)
 *
 * v5 API: chart.addSeries(CandlestickSeries, options)
 *
 * @api POST /api/v1/market/kline      — K线数据
 * @api POST /api/v1/market/indicators — 技术指标(MA/MACD/RSI...)
 * @api WS    kline_update             — 实时K线推送
 */

export const KLineChart: React.FC = () => {
  const chartContainerRef = useRef<HTMLDivElement>(null)
  const chartRef = useRef<IChartApi | null>(null)

  useEffect(() => {
    if (!chartContainerRef.current) return

    const container = chartContainerRef.current
    const { width, height } = container.getBoundingClientRect()

    if (width === 0 || height === 0) {
      console.warn('KLineChart: container has no dimensions')
      return
    }

    // 创建图表
    const chart = createChart(container, {
      width,
      height,
      layout: {
        background: { type: ColorType.Solid, color: 'transparent' },
        textColor: '#d1d4dc',
      },
      grid: {
        vertLines: { color: 'rgba(42, 46, 57, 0.5)' },
        horzLines: { color: 'rgba(42, 46, 57, 0.5)' },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
      },
    })

    // v5 正确 API: addSeries(CandlestickSeries, options)
    const candlestick = chart.addSeries(CandlestickSeries, {
      upColor: '#26a69a',
      downColor: '#ef5350',
      borderVisible: false,
      wickUpColor: '#26a69a',
      wickDownColor: '#ef5350',
    })

    // Mock 数据
    const mockData: Array<{ time: string; open: number; high: number; low: number; close: number }> = []
    let time = new Date('2025-01-01')
    let close = 300

    for (let i = 0; i < 100; i++) {
      const volatility = 5 + Math.random() * 10
      const change = (Math.random() - 0.48) * volatility
      const open = close
      const high = Math.max(open, open + change) + Math.random() * volatility * 0.5
      const low = Math.min(open, open + change) - Math.random() * volatility * 0.5
      close = open + change

      const day = time.getDay()
      if (day !== 0 && day !== 6) {
        mockData.push({
          time: time.toISOString().split('T')[0],
          open: Math.round(open * 100) / 100,
          high: Math.round(high * 100) / 100,
          low: Math.round(low * 100) / 100,
          close: Math.round(close * 100) / 100,
        })
      }
      time = new Date(time.getTime() + 24 * 60 * 60 * 1000)
    }

    candlestick.setData(mockData)
    chart.timeScale().fitContent()

    chartRef.current = chart

    // 响应式 resize
    const handleResize = () => {
      const { width, height } = container.getBoundingClientRect()
      if (width > 0 && height > 0) {
        chart.applyOptions({ width, height })
      }
    }
    const resizeObserver = new ResizeObserver(handleResize)
    resizeObserver.observe(container)

    return () => {
      resizeObserver.disconnect()
      chart.remove()
    }
  }, [])

  return (
    <div className="kline-chart-wrap">
      <div className="chart-header">
        <span className="chart-title">K线图表</span>
        <div className="chart-toolbar">
          <button className="chart-tool-btn active">日K</button>
          <button className="chart-tool-btn">周K</button>
          <button className="chart-tool-btn">月K</button>
          <span className="chart-separator" />
          <button className="chart-tool-btn">MA</button>
          <button className="chart-tool-btn">MACD</button>
          <button className="chart-tool-btn">RSI</button>
        </div>
      </div>
      <div
        ref={chartContainerRef}
        className="chart-container"
        style={{ width: '100%', height: '400px' }}
      />
    </div>
  )
}
