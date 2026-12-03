<script>
  let {
    title = 'Metric Chart',
    subtitle = '1-Min Resolution Time Series',
    timeSeries = [],
    fallbackHistory = [],
    currentValue = 0,
    unit = '%',
    metricType = 'cpu', // 'cpu' | 'memory' | 'sessions'
    isDark = false,
    fwId = 'default',
    maxThreshold = 100
  } = $props();

  const width = 320;
  const height = 80;

  let cursorX = $state(null);
  let cursorY = $state(null);
  let hoveredPoint = $state(null);

  // Normalize points into a unified array of { timestamp, time_str, value }
  const dataPoints = $derived.by(() => {
    let raw = [];
    if (Array.isArray(timeSeries) && timeSeries.length > 0 && typeof timeSeries[0] === 'object' && timeSeries[0] !== null) {
      raw = timeSeries;
    } else if (Array.isArray(fallbackHistory) && fallbackHistory.length > 0) {
      const now = Math.floor(Date.now() / 1000);
      const step = 3;
      raw = fallbackHistory.map((val, idx) => {
        const offsetSec = (fallbackHistory.length - 1 - idx) * step;
        const ts = now - offsetSec;
        const d = new Date(ts * 1000);
        return {
          timestamp: ts,
          time_str: d.toTimeString().split(' ')[0],
          value: typeof val === 'number' ? val : (parseFloat(val) || 0)
        };
      });
    } else {
      const now = Math.floor(Date.now() / 1000);
      const val = typeof currentValue === 'number' ? currentValue : (parseFloat(currentValue) || 0);
      raw = Array.from({ length: 10 }, (_, idx) => {
        const ts = now - (9 - idx) * 3;
        const d = new Date(ts * 1000);
        return {
          timestamp: ts,
          time_str: d.toTimeString().split(' ')[0],
          value: val
        };
      });
    }

    return raw.map(p => ({
      timestamp: p.timestamp || 0,
      time_str: p.time_str || (p.timestamp ? new Date(p.timestamp * 1000).toTimeString().split(' ')[0] : '--:--:--'),
      value: typeof p.value === 'number' ? p.value : (parseFloat(p.value) || 0)
    }));
  });

  // Calculate statistics (Min, Max, Avg)
  const stats = $derived.by(() => {
    if (dataPoints.length === 0) return { min: 0, max: 0, avg: 0 };
    const vals = dataPoints.map(p => p.value);
    const min = Math.min(...vals);
    const max = Math.max(...vals);
    const avg = Math.round(vals.reduce((a, b) => a + b, 0) / vals.length);
    return { min, max, avg };
  });

  // Dynamic Y-axis upper limit
  const maxVal = $derived.by(() => {
    if (metricType === 'sessions') {
      return Math.max(10, Math.ceil(stats.max * 1.3));
    }
    return Math.max(maxThreshold, stats.max, 1);
  });

  // SVG coordinate mapped points
  const mappedPoints = $derived.by(() => {
    if (dataPoints.length === 0) return [];
    const len = dataPoints.length;
    return dataPoints.map((p, idx) => {
      const x = len > 1 ? (idx / (len - 1)) * width : width / 2;
      const normalizedY = Math.min(maxVal, Math.max(0, p.value)) / maxVal;
      // Keep a small buffer at top (7px) and bottom (7px)
      const y = height - normalizedY * (height - 14) - 7;
      return {
        ...p,
        x: Number(x.toFixed(1)),
        y: Number(y.toFixed(1))
      };
    });
  });

  // SVG line path
  const svgLine = $derived.by(() => {
    if (mappedPoints.length === 0) return '';
    return 'M ' + mappedPoints.map(p => `${p.x},${p.y}`).join(' L ');
  });

  // SVG area path
  const svgArea = $derived.by(() => {
    if (!svgLine) return '';
    return `${svgLine} L ${width},${height} L 0,${height} Z`;
  });

  // Color theme per metric type & severity
  const theme = $derived.by(() => {
    const val = hoveredPoint ? hoveredPoint.value : currentValue;
    if (metricType === 'cpu') {
      if (val >= 76) return { stroke: '#f43f5e', fillStop: '#f43f5e', textClass: 'text-rose-400' };
      if (val >= 66) return { stroke: '#f59e0b', fillStop: '#f59e0b', textClass: 'text-amber-400' };
      return { stroke: '#10b981', fillStop: '#10b981', textClass: 'text-emerald-400' };
    }
    if (metricType === 'memory') {
      if (val >= 76) return { stroke: '#f43f5e', fillStop: '#f43f5e', textClass: 'text-rose-400' };
      if (val >= 66) return { stroke: '#f59e0b', fillStop: '#f59e0b', textClass: 'text-amber-400' };
      return { stroke: '#10b981', fillStop: '#10b981', textClass: 'text-emerald-400' };
    }
    // Sessions
    return { stroke: '#06b6d4', fillStop: '#06b6d4', textClass: isDark ? 'text-cyan-300' : 'text-cyan-700' };
  });

  // Visible time range below the chart
  const timeLabels = $derived.by(() => {
    if (dataPoints.length === 0) {
      return { start: '--:--', mid: '--:--', end: '--:--' };
    }
    const start = dataPoints[0].time_str;
    const midIdx = Math.floor(dataPoints.length / 2);
    const mid = dataPoints[midIdx].time_str;
    const end = dataPoints[dataPoints.length - 1].time_str;
    return { start, mid, end };
  });

  // Smooth, fluid mouse tracking across the graph
  function handleMouseMove(e) {
    if (mappedPoints.length === 0) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const clientX = e.clientX - rect.left;
    const ratio = Math.max(0, Math.min(1, clientX / rect.width));
    const curX = ratio * width;
    cursorX = Number(curX.toFixed(1));

    // Find nearest point for exact value and timestamp
    let closestIdx = 0;
    let minDistance = Infinity;
    for (let i = 0; i < mappedPoints.length; i++) {
      const d = Math.abs(mappedPoints[i].x - curX);
      if (d < minDistance) {
        minDistance = d;
        closestIdx = i;
      }
    }
    hoveredPoint = mappedPoints[closestIdx];

    // Smoothly interpolate Y position along the curve segments
    let p0 = mappedPoints[0];
    let p1 = mappedPoints[mappedPoints.length - 1];
    for (let i = 0; i < mappedPoints.length - 1; i++) {
      if (curX >= mappedPoints[i].x && curX <= mappedPoints[i + 1].x) {
        p0 = mappedPoints[i];
        p1 = mappedPoints[i + 1];
        break;
      }
    }

    if (p1.x > p0.x) {
      const frac = (curX - p0.x) / (p1.x - p0.x);
      cursorY = Number((p0.y + frac * (p1.y - p0.y)).toFixed(1));
    } else {
      cursorY = p0.y;
    }
  }

  function handleMouseLeave() {
    cursorX = null;
    cursorY = null;
    hoveredPoint = null;
  }
</script>

<div class="p-4 rounded-2xl border flex flex-col justify-between transition-all duration-300 shadow-md {isDark ? 'bg-gradient-to-br from-slate-900/90 via-[#0d1424]/90 to-[#090e1a]/90 border-slate-800/80 hover:border-slate-700/80 hover:shadow-cyan-950/20' : 'bg-white border-slate-200/90 shadow-sm hover:border-slate-300'}">
  <div>
    <!-- HEADER: CLEAN & ELEGANT (Title & Single Current Live Value) -->
    <div class="flex items-center justify-between mb-2">
      <div>
        <h4 class="text-xs font-normal {isDark ? 'text-slate-200' : 'text-slate-800'}">{title}</h4>
        <span class="text-[10px] text-slate-400">{subtitle}</span>
      </div>
      
      <div class="text-right">
        <span class="text-sm font-semibold font-mono {theme.textClass}">
          {hoveredPoint ? hoveredPoint.value : currentValue}{unit}
        </span>
      </div>
    </div>

    <!-- INTERACTIVE SVG CANVAS WITH CONTINUOUS SILKY CROSSHAIR -->
    <div 
      class="relative w-full h-22 mt-1 cursor-crosshair select-none"
      role="region"
      aria-label="{title} interactive graph"
      onmousemove={handleMouseMove}
      onmouseleave={handleMouseLeave}
    >
      <svg viewBox="0 0 {width} {height}" class="w-full h-full overflow-visible" preserveAspectRatio="none">
        <defs>
          <linearGradient id={`chart-grad-${metricType}-${fwId}`} x1="0%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stop-color={theme.fillStop} stop-opacity="0.18" />
            <stop offset="100%" stop-color={theme.fillStop} stop-opacity="0.0" />
          </linearGradient>
        </defs>

        <!-- Horizontal Threshold Lines for CPU / Memory (66% Warning, 76% Critical) -->
        {#if metricType === 'cpu' || metricType === 'memory'}
          <line x1="0" y1="28" x2={width} y2="28" stroke="#f59e0b" stroke-dasharray="2 2" stroke-opacity="0.25" stroke-width="0.6" />
          <line x1="0" y1="19" x2={width} y2="19" stroke="#f43f5e" stroke-dasharray="2 2" stroke-opacity="0.25" stroke-width="0.6" />
        {/if}

        <!-- Gradient Area Fill -->
        {#if svgArea}
          <path d={svgArea} fill={`url(#chart-grad-${metricType}-${fwId})`} />
        {/if}

        <!-- Trend Line -->
        {#if svgLine}
          <path d={svgLine} fill="none" stroke={theme.stroke} stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" />
        {/if}

        <!-- ACTIVE CONTINUOUS CROSSHAIR & SMOOTH GLIDING HIGHLIGHT POINT -->
        {#if cursorX !== null && cursorY !== null}
          <!-- Vertical Dotted Time Guide Line (Follows Mouse Smoothly) -->
          <line 
            x1={cursorX} 
            y1="0" 
            x2={cursorX} 
            y2={height} 
            stroke={isDark ? '#38bdf8' : '#0284c7'} 
            stroke-dasharray="2 2" 
            stroke-width="1" 
            opacity="0.75"
          />

          <!-- Outer Glow Ring (Glides smoothly along the line) -->
          <circle 
            cx={cursorX} 
            cy={cursorY} 
            r="6" 
            fill={theme.stroke} 
            opacity="0.35" 
          />

          <!-- Center Highlight Point -->
          <circle 
            cx={cursorX} 
            cy={cursorY} 
            r="3.5" 
            fill={theme.stroke} 
            stroke={isDark ? '#0f172a' : '#ffffff'} 
            stroke-width="2" 
          />
        {/if}
      </svg>

      <!-- SINGLE MODERN GLASSMORPHIC FLOATING TOOLTIP BADGE (Clean, Non-Jittery) -->
      {#if cursorX !== null && cursorY !== null && hoveredPoint}
        <div 
          class="absolute pointer-events-none z-30 px-2 py-1 rounded-lg shadow-xl border text-[11px] font-mono whitespace-nowrap transition-transform duration-75 {isDark ? 'bg-slate-900/95 border-cyan-500/40 text-slate-100 shadow-slate-950/80 backdrop-blur-md' : 'bg-white/95 border-cyan-500/50 text-slate-800 shadow-slate-300 backdrop-blur-md'}"
          style="left: {Math.max(14, Math.min(86, (cursorX / width) * 100))}%; top: {Math.max(4, Math.min(42, (cursorY / height) * 100 - 28))}%; transform: translate(-50%, -100%);"
        >
          <div class="flex items-center gap-1.5">
            <span class="text-[10px] text-slate-400 font-sans">🕒 {hoveredPoint.time_str}</span>
            <span class="font-bold font-mono" style="color: {theme.stroke};">{hoveredPoint.value}{unit}</span>
          </div>
        </div>
      {/if}
    </div>

    <!-- DEDICATED VISIBLE TIME AXIS WITH ACTIVE CURSOR TIME INDICATOR -->
    <div class="relative flex items-center justify-between text-[10px] font-mono pt-1.5 pb-0.5 border-t {isDark ? 'border-slate-800 text-slate-400' : 'border-slate-100 text-slate-500'}">
      <div class="flex flex-col items-start leading-tight">
        <span class="w-0.5 h-1 {isDark ? 'bg-slate-700' : 'bg-slate-300'} mb-0.5"></span>
        <span title="Start time: {timeLabels.start}">{timeLabels.start}</span>
      </div>
      <div class="flex flex-col items-center leading-tight">
        <span class="w-0.5 h-1 {isDark ? 'bg-slate-700' : 'bg-slate-300'} mb-0.5"></span>
        <span title="Midpoint: {timeLabels.mid}">{timeLabels.mid}</span>
      </div>
      <div class="flex flex-col items-end leading-tight">
        <span class="w-0.5 h-1 {isDark ? 'bg-slate-700' : 'bg-slate-300'} mb-0.5"></span>
        <span title="Latest time: {timeLabels.end}">{timeLabels.end}</span>
      </div>

      <!-- ACTIVE HOVER TIME PILL ON THE TIMELINE BELOW (Shows exact time of cursor) -->
      {#if cursorX !== null && hoveredPoint}
        <div 
          class="absolute bottom-0 -translate-x-1/2 px-1.5 py-0.5 rounded text-[10px] font-mono font-semibold tracking-tight shadow-md transition-all duration-75 z-20 pointer-events-none {isDark ? 'bg-cyan-500 text-slate-950 shadow-cyan-900/40' : 'bg-cyan-600 text-white shadow-cyan-300'}"
          style="left: {(cursorX / width) * 100}%;"
        >
          {hoveredPoint.time_str}
        </div>
      {/if}
    </div>
  </div>

  <!-- SUMMARY STATS FOOTER: MIN / AVG / MAX -->
  <div class="flex items-center justify-between pt-2 border-t mt-1.5 text-[11px] text-slate-400 {isDark ? 'border-slate-800' : 'border-slate-100'}">
    <span>Min: <strong class="{isDark ? 'text-slate-200' : 'text-slate-700'} font-mono">{stats.min}{unit}</strong></span>
    <span>Avg: <strong class="{isDark ? 'text-slate-200' : 'text-slate-700'} font-mono">{stats.avg}{unit}</strong></span>
    <span>Max: <strong class="{isDark ? 'text-slate-200' : 'text-slate-700'} font-mono">{stats.max}{unit}</strong></span>
  </div>
</div>
