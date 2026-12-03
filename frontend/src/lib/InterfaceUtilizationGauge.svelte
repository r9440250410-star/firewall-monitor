<script>
  let { 
    interfaces = [], 
    isOnline = true, 
    size = 112, 
    strokeWidth = 10, 
    isDark = false 
  } = $props();

  // Distinct, elegant palette for individual interfaces
  const PALETTE = [
    '#10b981', // Emerald (port1)
    '#06b6d4', // Cyan
    '#8b5cf6', // Violet
    '#f59e0b', // Amber
    '#ec4899', // Pink
    '#3b82f6', // Blue
    '#14b8a6', // Teal
    '#f97316'  // Orange
  ];

  let hoveredIndex = $state(null);

  // Filter valid interfaces and calculate bandwidth
  const interfaceList = $derived.by(() => {
    if (!interfaces || interfaces.length === 0) return [];
    return interfaces.map((iface, idx) => {
      const rx = Number(iface.rx_mbps) || 0;
      const tx = Number(iface.tx_mbps) || 0;
      const total = Number((rx + tx).toFixed(2));
      return {
        ...iface,
        rx_mbps: rx,
        tx_mbps: tx,
        total_mbps: total,
        color: PALETTE[idx % PALETTE.length]
      };
    });
  });

  const totalBandwidth = $derived.by(() => {
    return interfaceList.reduce((acc, it) => acc + it.total_mbps, 0);
  });

  const upCount = $derived.by(() => {
    return interfaceList.filter(i => i.status === 'UP' || i.link).length;
  });

  // Center coordinate and radii for donut slices (Fixed geometry prevents hover-boundary oscillation)
  const cx = $derived(size / 2);
  const cy = $derived(size / 2);
  const outerR = $derived((size - 4) / 2);
  const innerR = $derived(outerR - strokeWidth);

  // Polar to Cartesian conversion helper
  function polarToCartesian(centerX, centerY, radius, angleRad) {
    return {
      x: centerX + radius * Math.cos(angleRad),
      y: centerY + radius * Math.sin(angleRad)
    };
  }

  // Generate SVG path for a discrete donut wedge (annular sector)
  function describeDonutSlice(centerX, centerY, rIn, rOut, startAngle, endAngle) {
    const p1Out = polarToCartesian(centerX, centerY, rOut, startAngle);
    const p2Out = polarToCartesian(centerX, centerY, rOut, endAngle);
    const p1In = polarToCartesian(centerX, centerY, rIn, endAngle);
    const p2In = polarToCartesian(centerX, centerY, rIn, startAngle);
    const largeArc = (endAngle - startAngle) > Math.PI ? 1 : 0;

    return `M ${p1Out.x.toFixed(2)} ${p1Out.y.toFixed(2)} A ${rOut.toFixed(2)} ${rOut.toFixed(2)} 0 ${largeArc} 1 ${p2Out.x.toFixed(2)} ${p2Out.y.toFixed(2)} L ${p1In.x.toFixed(2)} ${p1In.y.toFixed(2)} A ${rIn.toFixed(2)} ${rIn.toFixed(2)} 0 ${largeArc} 0 ${p2In.x.toFixed(2)} ${p2In.y.toFixed(2)} Z`;
  }

  // Calculate discrete non-overlapping SVG arc slices for each interface with FIXED geometry
  const slices = $derived.by(() => {
    if (!isOnline || interfaceList.length === 0) return [];

    const n = interfaceList.length;
    // Base weight ensures disabled or idle ports still have a clear, easily hoverable slice
    const baseWeights = interfaceList.map(it => Math.max(it.total_mbps, 0.15));
    const sumWeights = baseWeights.reduce((a, b) => a + b, 0);

    // Gap angle between slices in radians (approx 2 degrees)
    const gapAngle = n > 1 ? 0.045 : 0;
    const availableAngle = (2 * Math.PI) - (n * gapAngle);

    let currentAngle = -Math.PI / 2; // Start at 12 o'clock

    return interfaceList.map((iface, idx) => {
      const share = sumWeights > 0 ? baseWeights[idx] / sumWeights : 1 / n;
      const sliceAngle = Math.max(0.12, share * availableAngle);
      const startAngle = currentAngle;
      const endAngle = startAngle + sliceAngle;

      // FIXED GEOMETRY: Never change path coordinates on hover to eliminate jitter loops!
      const pathData = describeDonutSlice(cx, cy, innerR, outerR, startAngle, endAngle);

      currentAngle = endAngle + gapAngle;

      return {
        index: idx,
        iface,
        color: iface.color,
        pathData,
        share: Math.round(share * 100)
      };
    });
  });

  const activeIface = $derived(hoveredIndex !== null ? interfaceList[hoveredIndex] : null);
</script>

<div class="flex items-center gap-4 p-4 rounded-2xl border transition-all duration-300 shadow-md {isDark ? 'bg-gradient-to-br from-slate-900/90 via-[#0d1424]/90 to-[#090e1a]/90 border-slate-800/80 hover:border-slate-700/80 hover:shadow-cyan-950/20' : 'bg-white border-slate-200/90 shadow-sm hover:border-slate-300'}">
  <!-- CIRCULAR MULTI-SEGMENT ROTATOR SVG -->
  <div class="relative flex items-center justify-center shrink-0" style="width: {size}px; height: {size}px;">
    <svg width={size} height={size} viewBox="0 0 {size} {size}" class="overflow-visible select-none">
      <!-- Background Track Ring -->
      <circle
        cx={cx}
        cy={cy}
        r={(outerR + innerR) / 2}
        fill="none"
        stroke={isDark ? '#1e293b' : '#f1f5f9'}
        stroke-width={strokeWidth}
      />

      <!-- Colored Discrete Non-Overlapping Interface Wedges with Smooth Hover Highlighting -->
      {#if isOnline && slices.length > 0}
        {#each slices as slice (slice.index)}
          <path
            d={slice.pathData}
            fill={slice.color}
            stroke={hoveredIndex === slice.index ? (isDark ? '#38bdf8' : '#0284c7') : 'transparent'}
            stroke-width={hoveredIndex === slice.index ? "1.5" : "0"}
            class="cursor-pointer transition-all duration-200 ease-out"
            opacity={hoveredIndex === null || hoveredIndex === slice.index ? 1 : 0.3}
            filter={hoveredIndex === slice.index ? `drop-shadow(0 0 6px ${slice.color}99)` : 'none'}
            role="button"
            tabindex="0"
            aria-label="{slice.iface.name} utilization slice"
            onmouseenter={() => hoveredIndex = slice.index}
            onmouseleave={() => hoveredIndex = null}
          />
        {/each}
      {:else}
        <!-- Offline State -->
        <circle
          cx={cx}
          cy={cy}
          r={(outerR + innerR) / 2}
          fill="none"
          stroke={isDark ? '#334155' : '#cbd5e1'}
          stroke-width={strokeWidth}
          stroke-dasharray="4 6"
        />
      {/if}
    </svg>

    <!-- Center Interactive Readout: Perfectly Centered, Spacious & Free of Clipping -->
    <div 
      class="absolute flex flex-col items-center justify-center text-center select-none pointer-events-none z-10"
      style="width: {(innerR * 2) - 4}px; height: {(innerR * 2) - 4}px;"
    >
      {#if isOnline}
        {#if activeIface}
          <!-- Hovered Interface Metrics (Unclipped, Crisp Typography) -->
          <span 
            class="text-[11px] font-bold tracking-tight truncate max-w-[68px] leading-tight" 
            style="color: {activeIface.color}"
            title={activeIface.name}
          >
            {activeIface.name}
          </span>
          <span class="text-[11px] font-mono font-semibold leading-tight {isDark ? 'text-slate-100' : 'text-slate-800'} mt-0.5">
            {activeIface.total_mbps} <span class="text-[9px] text-slate-400 font-sans font-normal">Mbps</span>
          </span>
          <span class="text-[8px] uppercase tracking-wider font-semibold leading-tight px-1 py-0.2 rounded mt-0.5 {activeIface.status === 'UP' || activeIface.link ? (isDark ? 'bg-emerald-950/60 text-emerald-400 border border-emerald-800/40' : 'bg-emerald-50 text-emerald-700 border border-emerald-200') : (activeIface.status === 'ADMIN DOWN' ? (isDark ? 'bg-slate-800 text-slate-400 border border-slate-700' : 'bg-slate-100 text-slate-600 border border-slate-200') : (isDark ? 'bg-rose-950/60 text-rose-400 border border-rose-800/40' : 'bg-rose-50 text-rose-700 border border-rose-200'))}">
            {activeIface.status === 'ADMIN DOWN' ? 'Disabled' : (activeIface.status || 'Active')}
          </span>
        {:else}
          <!-- Default Aggregate Summary -->
          <span class="text-sm font-bold tracking-tight leading-tight {isDark ? 'text-slate-100' : 'text-slate-800'}">
            {totalBandwidth > 0 ? totalBandwidth.toFixed(2) : '0.00'}
            <span class="text-[9px] text-slate-400 font-normal">Mbps</span>
          </span>
          <span class="text-[8.5px] uppercase tracking-wider text-slate-400 leading-tight block mt-0.5 font-medium">
            Traffic ({upCount}/{interfaceList.length})
          </span>
        {/if}
      {:else}
        <span class="text-xs font-normal {isDark ? 'text-slate-400' : 'text-slate-500'}">Offline</span>
        <span class="text-[9px] text-slate-400">N/A</span>
      {/if}
    </div>
  </div>

  <!-- RIGHT SIDE LEGEND & PER-INTERFACE BANDWIDTH -->
  <div class="flex-1 min-w-[125px] space-y-1">
    <div class="text-xs font-normal {isDark ? 'text-slate-200' : 'text-slate-800'} mb-1 flex items-center justify-between">
      <span>Interface Utilization</span>
      {#if isOnline}
        <span class="text-[10px] px-1.5 py-0.2 rounded border {upCount === interfaceList.length ? (isDark ? 'bg-emerald-950/40 text-emerald-300 border-emerald-800/40' : 'bg-emerald-50 text-emerald-700 border-emerald-200') : (isDark ? 'bg-slate-800 text-slate-300 border-slate-700' : 'bg-slate-100 text-slate-700 border-slate-200')}">
          {upCount}/{interfaceList.length} UP
        </span>
      {:else}
        <span class="text-[10px] px-1.5 py-0.2 rounded border {isDark ? 'bg-rose-950/30 text-rose-400 border-rose-900/50' : 'bg-rose-50 text-rose-700 border-rose-200'}">
          Offline
        </span>
      {/if}
    </div>

    {#if isOnline && interfaceList.length > 0}
      <div class="space-y-1">
        {#each interfaceList.slice(0, 4) as iface, idx}
          <div 
            class="flex items-center justify-between text-[11px] gap-2 p-1 px-1.5 rounded-lg cursor-pointer transition-all duration-150 {hoveredIndex === idx ? (isDark ? 'bg-slate-800/90 text-white ring-1 ring-cyan-500/50 shadow-sm' : 'bg-slate-100 text-slate-900 ring-1 ring-cyan-500/40 shadow-xs') : 'hover:bg-slate-800/30'}"
            role="button"
            tabindex="0"
            aria-label="{iface.name} bandwidth item"
            onmouseenter={() => hoveredIndex = idx}
            onmouseleave={() => hoveredIndex = null}
            title="{iface.name} ({iface.ip || 'No IP'}) - {iface.status}: RX {iface.rx_mbps} Mbps | TX {iface.tx_mbps} Mbps"
          >
            <span class="flex items-center gap-1.5 truncate text-slate-400 font-normal">
              <span class="w-2 h-2 rounded-full shrink-0 transition-transform duration-150 {hoveredIndex === idx ? 'scale-125' : ''}" style="background-color: {iface.color};"></span>
              <span class="truncate font-medium {hoveredIndex === idx ? (isDark ? 'text-cyan-300' : 'text-cyan-800') : (isDark ? 'text-slate-300' : 'text-slate-600')}">
                {iface.name}
              </span>
              {#if iface.is_admin_down || iface.status === 'ADMIN DOWN'}
                <span class="text-[9px] px-1 py-0.1 rounded border {isDark ? 'bg-slate-800 text-slate-400 border-slate-700' : 'bg-slate-100 text-slate-500 border-slate-300'}">Down</span>
              {/if}
            </span>
            <span class="font-mono text-[11px] shrink-0 font-normal {hoveredIndex === idx ? (isDark ? 'text-white' : 'text-slate-900 font-medium') : (isDark ? 'text-slate-200' : 'text-slate-700')}">
              {iface.total_mbps > 0 ? `${iface.total_mbps}M` : '0 Mbps'}
            </span>
          </div>
        {/each}

        {#if interfaceList.length > 4}
          <div class="text-[10px] text-slate-400 pt-0.5 text-right font-mono">
            +{interfaceList.length - 4} more ports
          </div>
        {/if}
      </div>
    {:else if !isOnline}
      <div class="text-[11px] text-slate-400 italic">
        Appliance offline. Telemetry unavailable.
      </div>
    {:else}
      <div class="text-[11px] text-slate-400 italic">
        No active interfaces reported.
      </div>
    {/if}
  </div>
</div>
