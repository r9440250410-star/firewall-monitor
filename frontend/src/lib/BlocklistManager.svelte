<script>
  import { ShieldBan, Plus, Trash2, Globe, Search, AlertTriangle, ShieldCheck } from 'lucide-svelte';

  let {
    blocklist = [],
    onAddBlock = () => {},
    onRemoveBlock = () => {}
  } = $props();

  let searchTerm = $state('');
  let showAddModal = $state(false);
  let newIp = $state('');
  let newCategory = $state('Admin Quarantine');

  let filteredBlocklist = $derived.by(() => {
    if (!searchTerm.trim()) return blocklist;
    const q = searchTerm.toLowerCase();
    return blocklist.filter(item => 
      item.ip.toLowerCase().includes(q) ||
      (item.country && item.country.toLowerCase().includes(q)) ||
      (item.country_name && item.country_name.toLowerCase().includes(q)) ||
      (item.category && item.category.toLowerCase().includes(q)) ||
      (item.asn && item.asn.toLowerCase().includes(q))
    );
  });

  function handleAdd() {
    if (!newIp.trim()) return;
    onAddBlock({
      ip: newIp.trim(),
      category: newCategory
    });
    newIp = '';
    showAddModal = false;
  }
</script>

<div class="rounded-xl bg-slate-900/80 border border-slate-800 p-4 shadow-xl flex flex-col h-full">
  <!-- Header -->
  <div class="flex items-center justify-between mb-3 border-b border-slate-800/80 pb-3">
    <div class="flex items-center gap-2">
      <div class="p-1.5 rounded-lg bg-red-500/10 text-red-400 border border-red-500/20">
        <ShieldBan size={18} />
      </div>
      <div>
        <h3 class="text-sm font-bold text-slate-100 flex items-center gap-2">
          Active FortiGate Quarantine & Blocklist
          <span class="px-2 py-0.5 text-[11px] font-mono font-bold {blocklist.length ? 'bg-red-500/20 text-red-300 border border-red-500/40' : 'bg-slate-800 text-slate-400'}">
            {blocklist.length} BLOCKED
          </span>
        </h3>
        <p class="text-xs text-slate-400">Polled directly from FortiGate Quarantine Monitor API</p>
      </div>
    </div>

    <div class="flex items-center gap-2">
      <div class="relative">
        <Search size={14} class="absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-400" />
        <input 
          type="text" 
          bind:value={searchTerm}
          placeholder="Search quarantined IP..." 
          class="pl-8 pr-3 py-1.5 text-xs bg-slate-800/90 border border-slate-700 rounded-lg text-slate-200 placeholder-slate-500 focus:outline-none focus:border-red-500 w-44"
        />
      </div>
      <button 
        onclick={() => showAddModal = true}
        class="px-2.5 py-1.5 bg-red-600 hover:bg-red-500 text-white rounded-lg text-xs font-semibold flex items-center gap-1 shadow-md transition-colors"
      >
        <Plus size={14} /> Quarantine IP
      </button>
    </div>
  </div>

  <!-- Blocklist Table -->
  <div class="flex-1 overflow-x-auto overflow-y-auto max-h-[300px] rounded-lg border border-slate-800 bg-slate-950/70">
    <table class="w-full text-left border-collapse text-xs">
      <thead class="sticky top-0 bg-slate-900 border-b border-slate-800 text-slate-400 font-mono text-[11px] uppercase tracking-wider z-10">
        <tr>
          <th class="py-2 px-3">Quarantined IP</th>
          <th class="py-2 px-3">Origin / Geo</th>
          <th class="py-2 px-3">Quarantine Cause</th>
          <th class="py-2 px-3">Drop Hits</th>
          <th class="py-2 px-3">Expiry</th>
          <th class="py-2 px-3 text-right">Action</th>
        </tr>
      </thead>
      <tbody class="divide-y divide-slate-800/60 font-mono">
        {#if filteredBlocklist.length === 0}
          <tr>
            <td colspan="6" class="text-center py-8 text-slate-500 italic">
              No quarantined IPs on FortiGate.
            </td>
          </tr>
        {:else}
          {#each filteredBlocklist as item (item.ip)}
            <tr class="hover:bg-slate-800/40 transition-colors">
              <td class="py-2 px-3 font-semibold text-red-400 whitespace-nowrap">
                {item.ip}
              </td>
              <td class="py-2 px-3 text-slate-300 whitespace-nowrap">
                <span class="px-1.5 py-0.5 rounded bg-slate-800 text-[10px] text-slate-300 mr-1.5 font-bold">{item.country || 'N/A'}</span>
                <span class="text-slate-400 text-[11px]">{item.country_name || ''}</span>
              </td>
              <td class="py-2 px-3 text-amber-300 whitespace-nowrap max-w-[200px] truncate" title={item.category}>
                {item.category}
              </td>
              <td class="py-2 px-3 text-slate-300 whitespace-nowrap">
                <span class="px-2 py-0.5 rounded bg-red-950/60 text-red-300 border border-red-800/60 font-bold text-[10px]">
                  {item.hits_today || 1} hits
                </span>
              </td>
              <td class="py-2 px-3 text-slate-400 whitespace-nowrap text-[11px]">
                <div>{item.expires || 'Permanent'}</div>
              </td>
              <td class="py-2 px-3 text-right whitespace-nowrap">
                <button 
                  onclick={() => onRemoveBlock(item.ip)}
                  class="px-2 py-1 bg-slate-800 hover:bg-emerald-600/20 hover:text-emerald-400 hover:border-emerald-500/40 text-slate-400 border border-slate-700 rounded text-[11px] font-sans font-medium transition-colors"
                  title="Unblock and remove from FortiGate quarantine"
                >
                  Unblock
                </button>
              </td>
            </tr>
          {/each}
        {/if}
      </tbody>
    </table>
  </div>

  <!-- Add Quarantine Modal -->
  {#if showAddModal}
    <div class="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4">
      <div class="bg-slate-900 border border-slate-700 rounded-xl max-w-md w-full p-5 shadow-2xl relative">
        <h4 class="text-base font-bold text-slate-100 mb-1 flex items-center gap-2">
          <ShieldBan size={18} class="text-red-400" />
          Add IP to FortiGate Quarantine
        </h4>
        <p class="text-xs text-slate-400 mb-4">
          Calls FortiOS API (/monitor/firewall/quarantine/quarantined-ip) to immediately drop traffic from this IP.
        </p>

        <div class="space-y-3 text-xs">
          <div>
            <label for="quarantine-ip" class="block text-slate-400 font-semibold mb-1">Target IPv4 Address *</label>
            <input 
              id="quarantine-ip"
              type="text" 
              bind:value={newIp} 
              placeholder="e.g. 198.51.100.22"
              class="w-full px-3 py-2 bg-slate-950 border border-slate-700 rounded-lg text-slate-100 font-mono focus:outline-none focus:border-red-500"
            />
          </div>

          <div>
            <label for="quarantine-reason" class="block text-slate-400 font-semibold mb-1">Quarantine Cause / Note</label>
            <input 
              id="quarantine-reason"
              type="text" 
              bind:value={newCategory} 
              class="w-full px-3 py-2 bg-slate-950 border border-slate-700 rounded-lg text-slate-100 font-mono focus:outline-none focus:border-red-500"
            />
          </div>
        </div>

        <div class="flex items-center justify-end gap-2 mt-5">
          <button 
            onclick={() => showAddModal = false}
            class="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-lg text-xs font-semibold"
          >
            Cancel
          </button>
          <button 
            onclick={handleAdd}
            class="px-4 py-2 bg-red-600 hover:bg-red-500 text-white rounded-lg text-xs font-semibold shadow-lg"
          >
            Quarantine on Firewall
          </button>
        </div>
      </div>
    </div>
  {/if}
</div>
