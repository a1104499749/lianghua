import React, { useEffect, useRef } from 'react'
import { createChart } from 'lightweight-charts'
import './KLineChart.css'

/**
 * K线图表组件 - 简化测试版
 *
 * 这个版本使用最简单的配置，避免任何可能的 API 使用错误
 */

export const KLineChart: React.FC = () => {
  const chartContainerRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!chartContainerRef.current) return

    const container = chartContainerRef.current

    // 确保容器有尺寸
    if (container.clientWidth === 0 || container.clientHeight === 0) {
      console.error('KLineChart: Container has no dimensions')
      return
    }

    try {
      // 最简单的图表配置
      const chart = createChart(container, {
        width: container.clientWidth,
        height: container.clientHeight,
      })

      // 添加 K 线系列 - 使用最简单的配置
      const candlestick = chart.addSeries('Candlestick', {
        upColor: '#26a69a',
        downColor: '#ef5350',
      })

      // 最小数据集（只有 2 根 K 线）
      candlestick.setData([
        { time: '2025-01-01', open: 100, high: 110, low: 90, close: 105 },
        { time: '2025-01-02', open: 105, high: 115, low: 95, close: 110 },
      ])

      // 适应内容
      chart.timeScale().fitContent()

      console.log('KLineChart: Chart initialized successfully')

      return () => {
        chart.remove()
      }
    } catch (error) {
      console.error('KLineChart: Error initializing chart', error)
    }
  }, [])

  return (
    <div className="kline-chart-wrap">
      <div className="chart-header">
        <span>K线图表 (测试模式)</span>
      </div>
      <div
        ref={chartContainerRef}
        className="chart-container"
        style={{ minHeight: '400px', width: '100%' }}
      />
    </div>
  )
}
