import { useEffect, useRef } from 'react';
import * as echarts from 'echarts';

interface EChartsPanelProps {
  option: echarts.EChartsOption;
  height?: number;
}

export function EChartsPanel({ option, height = 290 }: EChartsPanelProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const instanceRef = useRef<echarts.ECharts | null>(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const chart = echarts.init(el);
    instanceRef.current = chart;
    chart.setOption(option);

    const observer = new ResizeObserver(() => {
      chart.resize();
    });
    observer.observe(el);

    return () => {
      observer.disconnect();
      chart.dispose();
      instanceRef.current = null;
    };
  }, []);

  useEffect(() => {
    if (instanceRef.current) {
      instanceRef.current.setOption(option, true);
    }
  }, [option]);

  return <div ref={containerRef} className="chart-box" style={{ height }} />;
}
