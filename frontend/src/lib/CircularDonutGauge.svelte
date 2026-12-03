<script>
  let { 
    title = "Resource Usage", 
    percent = 0, 
    isOnline = true, 
    size = 110, 
    strokeWidth = 11, 
    unit = "%",
    subtitle = "", 
    displayValue = "",
    legendItems = [], 
    isDark = false 
  } = $props();

  const radius = $derived((size - strokeWidth) / 2);
  const circumference = $derived(2 * Math.PI * radius);
  const validPercent = $derived(isOnline ? Math.max(0, Math.min(100, Number(percent) || 0)) : 0);
  const strokeDashoffset = $derived(circumference - (validPercent / 100) * circumference);

  // Dynamic severity gradient matching Snap 2
  const strokeColor = $derived.by(() => {
    if (!isOnline) return isDark ? '#334155' : '#cbd5e1';
    if (validPercent >= 85) return '#ef4444'; // Red
    if (validPercent >= 70) return '#f97316'; // Orange
    if (validPercent >= 50) return '#eab308'; // Amber/Yellow
    return '#06b6d4'; // Cyan/Blue
  });

  const trackColor = $derived(isDark ? '#1e293b' : '#f1f5f9');
</script>

<div class="flex items-center gap-4 p-4 rounded-2xl border transition-all duration-300 shadow-md {isDark ? 'bg-gradient-to-br from-slate-900/90 via-[#0d1424]/90 to-[#090e1a]/90 border-slate-800/80 hover:border-slate-700/80 hover:shadow-cyan-950/20' : 'bg-white border-slate-200/90 shadow-sm hover:border-slate-300'}">
  <!-- CIRCULAR DONUT SVG GAUGE (Snap 2) -->
  <div class="relative flex items-center justify-center shrink-0" style="width: {size}px; height: {size}px;">
    <svg width={size} height={size} class="rotate-[-90deg]">
      <!-- Background Track Ring -->
      <circle
        cx={size / 2}
        cy={size / 2}
        r={radius}
        fill="transparent"
        stroke={trackColor}
        stroke-width={strokeWidth}
      />

      <!-- Colored Active Segment Arc -->
      {#if isOnline}
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="transparent"
          stroke={strokeColor}
          stroke-width={strokeWidth}
          stroke-linecap="round"
          stroke-dasharray={circumference}
          stroke-dashoffset={strokeDashoffset}
          class="transition-all duration-700 ease-out"
        />
      {:else}
        <!-- Offline Dashed Ring (Strictly No Mock Data) -->
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="transparent"
          stroke={strokeColor}
          stroke-width={strokeWidth}
          stroke-dasharray="4 6"
        />
      {/if}
    </svg>

    <!-- Center Metric Text -->
    <div class="absolute inset-0 flex flex-col items-center justify-center text-center select-none pointer-events-none">
      {#if isOnline}
        <span class="text-base font-bold tracking-tight {isDark ? 'text-slate-100' : 'text-slate-800'}">
          {displayValue !== "" ? displayValue : Math.round(validPercent)}<span class="text-[10px] text-slate-400 font-normal ml-0.5">{unit}</span>
        </span>
        {#if subtitle}
          <span class="text-[9px] uppercase tracking-wider text-slate-400 block -mt-0.5 max-w-[65px] truncate">
            {subtitle}
          </span>
        {/if}
      {:else}
        <span class="text-xs font-normal {isDark ? 'text-slate-400' : 'text-slate-500'}">
          Offline
        </span>
        <span class="text-[9px] text-slate-400">N/A</span>
      {/if}
    </div>
  </div>

  <!-- RIGHT SIDE LEGEND & BREAKDOWN METRICS (Snap 2) -->
  <div class="flex-1 min-w-[120px] space-y-1">
    <div class="text-xs font-normal {isDark ? 'text-slate-200' : 'text-slate-800'} mb-1.5 flex items-center justify-between">
      <span>{title}</span>
      {#if isOnline}
        <span class="text-[10px] px-1.5 py-0.2 rounded border {validPercent >= 75 ? (isDark ? 'bg-rose-950/60 text-rose-300 border-rose-800/60' : 'bg-rose-50 text-rose-700 border-rose-200') : (isDark ? 'bg-slate-800 text-slate-300 border-slate-700' : 'bg-slate-100 text-slate-700 border-slate-200')}">
          {validPercent >= 75 ? 'Critical' : (validPercent >= 60 ? 'Warning' : 'Normal')}
        </span>
      {:else}
        <span class="text-[10px] px-1.5 py-0.2 rounded border {isDark ? 'bg-rose-950/30 text-rose-400 border-rose-900/50' : 'bg-rose-50 text-rose-700 border-rose-200'}">
          Disconnected
        </span>
      {/if}
    </div>

    {#if isOnline && legendItems && legendItems.length > 0}
      <div class="space-y-1">
        {#each legendItems as item}
          <div class="flex items-center justify-between text-[11px] gap-2">
            <span class="flex items-center gap-1.5 truncate text-slate-400 font-normal">
              <span class="w-1.5 h-1.5 rounded-full shrink-0" style="background-color: {item.color || '#06b6d4'};"></span>
              <span class="truncate">{item.label}</span>
            </span>
            <span class="font-mono text-[11px] shrink-0 font-normal {isDark ? 'text-slate-200' : 'text-slate-700'}">
              {item.value}
            </span>
          </div>
        {/each}
      </div>
    {:else if !isOnline}
      <div class="text-[11px] text-slate-400 italic">
        Appliance offline. Telemetry unavailable until reconnected.
      </div>
    {/if}
  </div>
</div>
