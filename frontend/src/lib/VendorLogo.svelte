<script>
  let { vendor = 'fortinet', size = 32, rounded = 'rounded-lg', class: customClass = '' } = $props();

  const vKey = $derived(String(vendor || 'fortinet').toLowerCase());
</script>

{#if vKey === 'paloalto'}
  <!-- PALO ALTO NETWORKS OFFICIAL LOGO EMBLEM -->
  <div 
    class="relative inline-flex items-center justify-center shrink-0 overflow-hidden shadow-xs {rounded} {customClass}" 
    style="width: {size}px; height: {size}px; background: linear-gradient(135deg, #FA582D 0%, #D83B0E 100%);"
    title="Palo Alto Networks PAN-OS"
  >
    <svg viewBox="0 0 100 100" class="w-full h-full p-[18%]">
      <!-- Palo Alto Networks Interconnected Cyber Cross Nexus -->
      <path d="M 28 18 L 44 18 L 72 82 L 56 82 Z" fill="#FFFFFF" opacity="0.95" />
      <path d="M 72 18 L 56 18 L 28 82 L 44 82 Z" fill="#FFFFFF" opacity="0.75" />
      <!-- Central Nexus Node -->
      <circle cx="50" cy="50" r="8" fill="#FFFFFF" />
      <!-- Corner Terminal Connection Points -->
      <circle cx="36" cy="22" r="5" fill="#FFFFFF" />
      <circle cx="64" cy="22" r="5" fill="#FFFFFF" />
      <circle cx="36" cy="78" r="5" fill="#FFFFFF" />
      <circle cx="64" cy="78" r="5" fill="#FFFFFF" />
    </svg>
  </div>

{:else if vKey === 'checkpoint'}
  <!-- CHECK POINT SOFTWARE OFFICIAL LOGO EMBLEM -->
  <div 
    class="relative inline-flex items-center justify-center shrink-0 overflow-hidden shadow-xs {rounded} {customClass}" 
    style="width: {size}px; height: {size}px; background: linear-gradient(135deg, #E20074 0%, #B00058 100%);"
    title="Check Point Quantum / Gaia"
  >
    <svg viewBox="0 0 100 100" class="w-full h-full p-[16%]">
      <!-- Check Point Radar Shield & Aperture Crosshairs -->
      <circle cx="50" cy="50" r="30" fill="none" stroke="#FFFFFF" stroke-width="6.5" opacity="0.95" />
      <circle cx="50" cy="50" r="17" fill="none" stroke="#FFFFFF" stroke-width="5.5" opacity="0.9" />
      <circle cx="50" cy="50" r="6.5" fill="#FFFFFF" />
      <line x1="50" y1="11" x2="50" y2="26" stroke="#FFFFFF" stroke-width="4.5" stroke-linecap="round" />
      <line x1="50" y1="74" x2="50" y2="89" stroke="#FFFFFF" stroke-width="4.5" stroke-linecap="round" />
      <line x1="11" y1="50" x2="26" y2="50" stroke="#FFFFFF" stroke-width="4.5" stroke-linecap="round" />
      <line x1="74" y1="50" x2="89" y2="50" stroke="#FFFFFF" stroke-width="4.5" stroke-linecap="round" />
    </svg>
  </div>

{:else}
  <!-- FORTINET OFFICIAL FORTIGATE RED BRICK WALL EMBLEM -->
  <div 
    class="relative inline-flex items-center justify-center shrink-0 overflow-hidden shadow-xs {rounded} {customClass}" 
    style="width: {size}px; height: {size}px; background: linear-gradient(135deg, #EE3124 0%, #BA1D12 100%);"
    title="Fortinet FortiGate FortiOS"
  >
    <svg viewBox="0 0 100 100" class="w-full h-full p-[16%]">
      <!-- Fortinet Iconic 7-Segment Fortress Firewall Pattern -->
      <!-- Row 1 -->
      <rect x="22" y="24" width="24" height="13" rx="2.5" fill="#FFFFFF" />
      <rect x="54" y="24" width="24" height="13" rx="2.5" fill="#FFFFFF" />
      <!-- Row 2 -->
      <rect x="17" y="43.5" width="16" height="13" rx="2.5" fill="#FFFFFF" />
      <rect x="38" y="43.5" width="24" height="13" rx="2.5" fill="#FFFFFF" />
      <rect x="67" y="43.5" width="16" height="13" rx="2.5" fill="#FFFFFF" />
      <!-- Row 3 -->
      <rect x="22" y="63" width="24" height="13" rx="2.5" fill="#FFFFFF" />
      <rect x="54" y="63" width="24" height="13" rx="2.5" fill="#FFFFFF" />
    </svg>
  </div>
{/if}
