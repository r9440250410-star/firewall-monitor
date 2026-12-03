<script>
  import { onMount, onDestroy } from 'svelte';
  import uPlot from 'uplot';

  let {
    title = 'Live Telemetry',
    series = [
      { label: 'Value', stroke: '#38bdf8', fill: 'rgba(56, 189, 248, 0.15)' }
    ],
    data = [[], []], // [timestamps[], series1[], series2[]...]
    height = 140,
    unit = '%',
    yRange = [0, 100]
  } = $props();

  let chartContainer = $state(null);
  let chartInstance = null;
  let resizeObserver = null;

  function initChart() {
    if (!chartContainer) return;
    
    // Destroy previous if any
    if (chartInstance) {
      chartInstance.destroy();
      chartInstance = null;
    }

    const width = chartContainer.clientWidth || 320;

    const uplotSeries = [
      {}, // time series definition
      ...series.map(s => ({
        label: s.label,
        stroke: s.stroke || '#38bdf8',
        width: 1.5,
        fill: s.fill || 'transparent',
        points: { show: false },
        value: (u, v) => (v == null ? '-' : `${v.toFixed(1)}${unit}`)
      }))
    ];

    const opts = {
      width: width,
      height: height,
      padding: [8, 12, 4, 0],
      cursor: {
        drag: { setScale: false },
        points: { size: 6 }
      },
      legend: {
        show: true
      },
      scales: {
        x: { time: true },
        y: {
          auto: yRange ? false : true,
          range: yRange || undefined
        }
      },
      axes: [
        {
          stroke: '#64748b',
          grid: { stroke: 'rgba(51, 65, 85, 0.4)', width: 1 },
          font: '10px ui-monospace, monospace',
          ticks: { stroke: '#334155' }
        },
        {
          stroke: '#64748b',
          grid: { stroke: 'rgba(51, 65, 85, 0.4)', width: 1 },
          font: '10px ui-monospace, monospace',
          ticks: { stroke: '#334155' },
          values: (u, vals) => vals.map(v => `${v}${unit}`)
        }
      ],
      series: uplotSeries
    };

    // Ensure valid fallback data shape
    const safeData = (data && data[0] && data[0].length > 0) 
      ? data 
      : [[Date.now() / 1000], ...series.map(() => [0])];

    try {
      chartInstance = new uPlot(opts, safeData, chartContainer);
    } catch (e) {
      console.warn('uPlot init warning:', e);
    }
  }

  onMount(() => {
    initChart();

    // Auto-resize on window / panel change
    if (chartContainer) {
      resizeObserver = new ResizeObserver((entries) => {
        for (let entry of entries) {
          if (chartInstance && entry.contentRect.width > 50) {
            chartInstance.setSize({
              width: entry.contentRect.width,
              height: height
            });
          }
        }
      });
      resizeObserver.observe(chartContainer);
    }
  });

  onDestroy(() => {
    if (resizeObserver) resizeObserver.disconnect();
    if (chartInstance) {
      chartInstance.destroy();
      chartInstance = null;
    }
  });

  // Reactive update when data changes
  $effect(() => {
    if (chartInstance && data && data[0] && data[0].length > 0) {
      chartInstance.setData(data);
    }
  });
</script>

<div class="w-full flex flex-col">
  {#if title}
    <div class="flex items-center justify-between mb-1.5 px-1">
      <span class="text-xs font-semibold tracking-wider uppercase text-slate-400">{title}</span>
      <span class="text-[11px] font-mono text-emerald-400 flex items-center gap-1">
        <span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
        60 FPS Live
      </span>
    </div>
  {/if}
  <div bind:this={chartContainer} class="w-full overflow-hidden rounded-lg bg-slate-900/60 p-2 border border-slate-800/80"></div>
</div>
