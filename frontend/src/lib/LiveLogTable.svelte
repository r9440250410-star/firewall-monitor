<script>
  import { ShieldAlert, Pause, Play, Search, Filter, Download, ExternalLink, ShieldBan, Info } from 'lucide-svelte';

  let {
    logs = [],
    onQuarantineIp = () => {}
  } = $props();

  let searchTerm = $state('');
  let actionFilter = $state('ALL');
  let severityFilter = $state('ALL');
  let isPaused = $state(false);
  let pausedLogs = $state([]);
  let selectedLog = $state(null);

  // When paused, freeze the display to let analyst inspect
  $effect(() => {
    if (!isPaused) {
      pausedLogs = [...logs];
    }
  });

  function togglePause() {
    isPaused = !isPaused;
    if (isPaused) {
      pausedLogs = [...logs];
    }
  }

  // Filtered logs
  let displayLogs = $derived.by(() => {
    const sourceList = isPaused ? pausedLogs : logs;
    return sourceList.filter(log => {
      // Action filter
      if (actionFilter !== 'ALL' && log.action.toUpperCase() !== actionFilter.toUpperCase()) {
        return false;
      }
      // Severity filter
      if (severityFilter !== 'ALL' && log.severity.toUpperCase() !== severityFilter.toUpperCase()) {
        return false;
      }
      // Search term
      if (searchTerm.trim() !== '') {
        const query = searchTerm.toLowerCase();
        const match = 
          log.src_ip.toLowerCase().includes(query) ||
          log.dst_ip.toLowerCase().includes(query) ||
          (log.threat_name && log.threat_name.toLowerCase().includes(query)) ||
          (log.dst_service && log.dst_service.toLowerCase().includes(query)) ||
          (log.src_country && log.src_country.toLowerCase().includes(query)) ||
          (log.policy_id && log.policy_id.toString().includes(query));
        if (!match) return false;
      }
      return true;
    });
  });

  function exportCSV() {
    if (!displayLogs.length) return;
    const headers = ['Timestamp', 'Action', 'Severity', 'Source IP', 'Source Port', 'Country', 'Dest IP', 'Dest Port', 'Service', 'Threat / Rule', 'Policy ID'];
    const rows = displayLogs.map(l => [
      l.timestamp,
      l.action,
      l.severity,
      l.src_ip,
      l.src_port,
      l.src_country,
      l.dst_ip,
      l.dst_port,
      l.dst_service,
      `"${(l.threat_name || '').replace(/"/g, '""')}"`,
      l.policy_id
    ]);
    const csvContent = 'data:text/csv;charset=utf-8,' + [headers.join(','), ...rows.map(e => e.join(','))].join('\n');
    const encodedUri = encodeURI(csvContent);
    const link = document.createElement('a');
    link.setAttribute('href', encodedUri);
    link.setAttribute('download', `fortigate-live-logs-${Date.now()}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  }

  function getActionBadge(action) {
    switch (action?.toUpperCase()) {
      case 'DROP':
        return 'bg-red-500/20 text-red-400 border-red-500/40';
      case 'DENY':
        return 'bg-amber-500/20 text-amber-400 border-amber-500/40';
      case 'BLOCK':
      case 'REJECT':
        return 'bg-rose-600/25 text-rose-300 border-rose-500/50';
      case 'ACCEPT':
        return 'bg-emerald-500/20 text-emerald-400 border-emerald-500/40';
      default:
        return 'bg-slate-700 text-slate-300 border-slate-600';
    }
  }

  function getSeverityBadge(severity) {
    switch (severity?.toUpperCase()) {
      case 'CRITICAL':
        return 'bg-rose-950/80 text-rose-300 border-rose-600';
      case 'HIGH':
        return 'bg-orange-950/80 text-orange-300 border-orange-600';
      case 'MEDIUM':
        return 'bg-yellow-950/80 text-yellow-300 border-yellow-600';
      case 'LOW':
        return 'bg-blue-950/80 text-blue-300 border-blue-600';
      default:
        return 'bg-slate-800 text-slate-400 border-slate-700';
    }
  }
</script>

<div class="rounded-xl bg-slate-900/80 border border-slate-800 p-4 shadow-xl flex flex-col h-full">
  <!-- Table Header Controls -->
  <div class="flex flex-wrap items-center justify-between gap-3 mb-3 border-b border-slate-800/80 pb-3">
    <div class="flex items-center gap-2">
      <div class="p-1.5 rounded-lg bg-rose-500/10 text-rose-400 border border-rose-500/20">
        <ShieldAlert size={18} />
      </div>
      <div>
        <h3 class="text-sm font-bold text-slate-100 flex items-center gap-2">
          Active Security & Drop Log Stream
          {#if isPaused}
            <span class="px-2 py-0.5 text-[10px] font-semibold bg-amber-500/20 text-amber-300 rounded border border-amber-500/40 animate-pulse">
              STREAM PAUSED
            </span>
          {:else}
            <span class="px-2 py-0.5 text-[10px] font-semibold bg-emerald-500/20 text-emerald-300 rounded border border-emerald-500/40 flex items-center gap-1">
              <span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-ping"></span>
              REAL-TIME SYSLOG
            </span>
          {/if}
        </h3>
        <p class="text-xs text-slate-400">Captures drop, deny, and threat telemetry directly from FortiOS UDP 514</p>
      </div>
    </div>

    <!-- Filters and Action bar -->
    <div class="flex flex-wrap items-center gap-2">
      <!-- Search Input -->
      <div class="relative">
        <Search size={14} class="absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-400" />
        <input 
          type="text" 
          bind:value={searchTerm}
          placeholder="Filter IP, service, rule..." 
          class="pl-8 pr-3 py-1.5 text-xs bg-slate-800/90 border border-slate-700 rounded-lg text-slate-200 placeholder-slate-500 focus:outline-none focus:border-cyan-500 w-44 md:w-56"
        />
      </div>

      <!-- Action Select Filter -->
      <select 
        bind:value={actionFilter} 
        class="text-xs bg-slate-800/90 border border-slate-700 rounded-lg px-2.5 py-1.5 text-slate-200 focus:outline-none focus:border-cyan-500"
      >
        <option value="ALL">All Actions</option>
        <option value="DROP">Drop</option>
        <option value="DENY">Deny</option>
        <option value="BLOCK">Block</option>
        <option value="ACCEPT">Accept</option>
      </select>

      <!-- Severity Filter -->
      <select 
        bind:value={severityFilter} 
        class="text-xs bg-slate-800/90 border border-slate-700 rounded-lg px-2.5 py-1.5 text-slate-200 focus:outline-none focus:border-cyan-500"
      >
        <option value="ALL">All Severities</option>
        <option value="CRITICAL">Critical</option>
        <option value="HIGH">High</option>
        <option value="MEDIUM">Medium</option>
        <option value="INFO">Info</option>
      </select>

      <!-- Pause/Resume Button -->
      <button 
        onclick={togglePause}
        class="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg transition-colors border {isPaused ? 'bg-amber-600/20 text-amber-300 border-amber-500/40 hover:bg-amber-600/30' : 'bg-slate-800 text-slate-300 border-slate-700 hover:bg-slate-700'}"
        title={isPaused ? "Resume live log feed" : "Pause feed to analyze details"}
      >
        {#if isPaused}
          <Play size={13} /> Resume
        {:else}
          <Pause size={13} /> Pause
        {/if}
      </button>

      <!-- Export CSV Button -->
      <button 
        onclick={exportCSV}
        disabled={displayLogs.length === 0}
        class="flex items-center gap-1.5 px-2.5 py-1.5 text-xs font-medium rounded-lg bg-slate-800 text-slate-300 border border-slate-700 hover:bg-slate-700 transition-colors disabled:opacity-40"
        title="Export visible logs as CSV"
      >
        <Download size={13} /> CSV
      </button>
    </div>
  </div>

  <!-- Virtualized Scrollable Table Body -->
  <div class="flex-1 overflow-x-auto overflow-y-auto max-h-[380px] rounded-lg border border-slate-800 bg-slate-950/70">
    <table class="w-full text-left border-collapse text-xs">
      <thead class="sticky top-0 bg-slate-900 border-b border-slate-800 text-slate-400 font-mono text-[11px] uppercase tracking-wider z-10">
        <tr>
          <th class="py-2.5 px-3">Time</th>
          <th class="py-2.5 px-3">Action</th>
          <th class="py-2.5 px-3">Severity</th>
          <th class="py-2.5 px-3">Source (IP:Port)</th>
          <th class="py-2.5 px-3">Destination</th>
          <th class="py-2.5 px-3">Threat Reason / Rule</th>
          <th class="py-2.5 px-3">Policy</th>
          <th class="py-2.5 px-3 text-right">Quick Action</th>
        </tr>
      </thead>
      <tbody class="divide-y divide-slate-800/60 font-mono">
        {#if displayLogs.length === 0}
          <tr>
            <td colspan="8" class="text-center py-12 text-slate-500 italic">
              <div class="flex flex-col items-center justify-center gap-1">
                <span class="text-sm font-semibold text-slate-400">No live logs received yet</span>
                <span class="text-xs text-slate-500 max-w-md">
                  Listening for live FortiOS Syslog messages on UDP port 514. 
                  In FortiOS CLI, configure: 
                  <code class="text-cyan-400">config log syslogd setting set server &lt;this_server_ip&gt; set status enable end</code>
                </span>
              </div>
            </td>
          </tr>
        {:else}
          {#each displayLogs as log (log.id)}
            <tr 
              onclick={() => selectedLog = log}
              class="hover:bg-slate-800/50 cursor-pointer transition-colors duration-100 {selectedLog?.id === log.id ? 'bg-cyan-950/30 border-l-2 border-cyan-500' : ''}"
            >
              <td class="py-2 px-3 text-slate-400 whitespace-nowrap">
                {new Date(log.timestamp).toLocaleTimeString()}
              </td>
              <td class="py-2 px-3 whitespace-nowrap">
                <span class="px-2 py-0.5 rounded text-[10px] font-bold border {getActionBadge(log.action)}">
                  {log.action}
                </span>
              </td>
              <td class="py-2 px-3 whitespace-nowrap">
                <span class="px-1.5 py-0.5 rounded text-[10px] font-semibold border {getSeverityBadge(log.severity)}">
                  {log.severity}
                </span>
              </td>
              <td class="py-2 px-3 text-slate-200 whitespace-nowrap">
                <div class="flex items-center gap-1.5">
                  <span class="px-1 py-0.2 rounded bg-slate-800 text-slate-400 text-[10px]">{log.src_country}</span>
                  <span class="text-amber-300 font-semibold">{log.src_ip}</span>
                  <span class="text-slate-500 text-[11px]">:{log.src_port}</span>
                </div>
              </td>
              <td class="py-2 px-3 text-slate-300 whitespace-nowrap">
                <span class="text-cyan-400">{log.dst_ip}</span>
                <span class="text-slate-500">:{log.dst_port}</span>
                <span class="text-[10px] text-slate-400 ml-1">({log.dst_service})</span>
              </td>
              <td class="py-2 px-3 text-slate-300 max-w-[280px] truncate" title={log.threat_name}>
                <span class="text-rose-300 font-medium">{log.threat_name}</span>
              </td>
              <td class="py-2 px-3 text-slate-400 whitespace-nowrap">
                <span class="bg-slate-800/80 px-1.5 py-0.5 rounded text-[11px] border border-slate-700">Pol #{log.policy_id}</span>
              </td>
              <td class="py-2 px-3 text-right whitespace-nowrap">
                <div class="flex items-center justify-end gap-1.5">
                  <button 
                    onclick={(e) => {
                      e.stopPropagation();
                      onQuarantineIp(log.src_ip);
                    }}
                    class="px-2 py-1 bg-red-600/20 hover:bg-red-600/40 text-red-300 border border-red-500/40 rounded text-[10px] font-sans font-semibold flex items-center gap-1"
                    title="Send quarantine request to FortiGate for this IP"
                  >
                    <ShieldBan size={11} /> Block IP
                  </button>
                  <button 
                    onclick={(e) => {
                      e.stopPropagation();
                      selectedLog = log;
                    }}
                    class="p-1 hover:bg-slate-700 text-slate-400 hover:text-slate-200 rounded"
                    title="View raw attributes"
                  >
                    <Info size={13} />
                  </button>
                </div>
              </td>
            </tr>
          {/each}
        {/if}
      </tbody>
    </table>
  </div>

  <!-- Active Log Count & Status Bar -->
  <div class="mt-2.5 flex items-center justify-between text-[11px] text-slate-400 font-mono px-1">
    <div>
      Showing <span class="text-slate-200 font-semibold">{displayLogs.length}</span> of {logs.length} indexed event buffers
    </div>
    <div class="flex items-center gap-3">
      <span>Auto-prune buffer: &gt;500 entries</span>
    </div>
  </div>

  <!-- Detail Modal / Inspector Drawer for Selected Log -->
  {#if selectedLog}
    <div class="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4">
      <div class="bg-slate-900 border border-slate-700 rounded-xl max-w-xl w-full p-5 shadow-2xl relative">
        <button 
          onclick={() => selectedLog = null}
          class="absolute top-4 right-4 text-slate-400 hover:text-slate-100 text-lg font-bold"
        >
          ✕
        </button>
        <div class="flex items-center gap-2 mb-4">
          <div class="p-2 rounded-lg bg-rose-500/10 text-rose-400 border border-rose-500/30">
            <ShieldAlert size={20} />
          </div>
          <div>
            <h4 class="text-base font-bold text-slate-100">FortiOS Real Log Inspection</h4>
            <p class="text-xs text-slate-400 font-mono">{selectedLog.id} • {selectedLog.timestamp}</p>
          </div>
        </div>

        <div class="grid grid-cols-2 gap-3 bg-slate-950 p-4 rounded-lg border border-slate-800 text-xs font-mono mb-4">
          <div>
            <span class="text-slate-500 block text-[10px] uppercase">Action</span>
            <span class="px-2 py-0.5 rounded text-[11px] font-bold border {getActionBadge(selectedLog.action)} inline-block mt-0.5">
              {selectedLog.action}
            </span>
          </div>
          <div>
            <span class="text-slate-500 block text-[10px] uppercase">Severity</span>
            <span class="px-2 py-0.5 rounded text-[11px] font-semibold border {getSeverityBadge(selectedLog.severity)} inline-block mt-0.5">
              {selectedLog.severity}
            </span>
          </div>
          <div>
            <span class="text-slate-500 block text-[10px] uppercase">Source Address</span>
            <span class="text-amber-300 font-semibold">{selectedLog.src_ip}</span> : {selectedLog.src_port} ({selectedLog.src_country})
          </div>
          <div>
            <span class="text-slate-500 block text-[10px] uppercase">Destination Address</span>
            <span class="text-cyan-400 font-semibold">{selectedLog.dst_ip}</span> : {selectedLog.dst_port}
          </div>
          <div>
            <span class="text-slate-500 block text-[10px] uppercase">Protocol & Service</span>
            <span class="text-slate-200">{selectedLog.proto} / {selectedLog.dst_service}</span>
          </div>
          <div>
            <span class="text-slate-500 block text-[10px] uppercase">Firewall Policy ID</span>
            <span class="text-slate-200">Policy {selectedLog.policy_id}</span>
          </div>
          <div class="col-span-2">
            <span class="text-slate-500 block text-[10px] uppercase">Threat Name / Message</span>
            <span class="text-rose-400 font-semibold">{selectedLog.threat_name}</span>
          </div>
          {#if selectedLog.raw}
            <div class="col-span-2 bg-slate-900 p-2 rounded border border-slate-800 text-[10px] text-slate-400 break-all font-mono">
              <span class="text-slate-500 block mb-0.5 uppercase">Raw Syslog:</span>
              {selectedLog.raw}
            </div>
          {/if}
        </div>

        <div class="flex items-center justify-between">
          <button 
            onclick={() => {
              onQuarantineIp(selectedLog.src_ip);
              selectedLog = null;
            }}
            class="px-4 py-2 bg-red-600 hover:bg-red-500 text-white rounded-lg text-xs font-semibold flex items-center gap-2 shadow-lg"
          >
            <ShieldBan size={14} /> Quarantine Source IP ({selectedLog.src_ip})
          </button>
          <button 
            onclick={() => selectedLog = null}
            class="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-lg text-xs font-semibold"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  {/if}
</div>
