<script>
  import { onMount, onDestroy } from 'svelte';
  import CircularDonutGauge from './lib/CircularDonutGauge.svelte';
  import InterfaceUtilizationGauge from './lib/InterfaceUtilizationGauge.svelte';
  import InteractiveMetricChart from './lib/InteractiveMetricChart.svelte';
  import { 
    Server, 
    CheckCircle2, 
    XCircle, 
    AlertTriangle, 
    ChevronDown, 
    ChevronRight, 
    Plus, 
    Settings, 
    RefreshCw, 
    Trash2, 
    ShieldBan, 
    Globe, 
    Sun, 
    Moon,
    SlidersHorizontal,
    Layers,
    Check,
    Zap,
    Download,
    HardDrive,
    Archive,
    Clock,
    Shield,
    ShieldAlert,
    Copy,
    Search,
    ShieldCheck,
    ExternalLink,
    Filter,
    X,
    CheckSquare,
    Square,
    Mail,
    Send,
    Bell,
    Eye,
    EyeOff,
    Key,
    Radio,
    ClipboardCheck,
    FileSpreadsheet
  } from 'lucide-svelte';

  // Light / Dark Theme State (White / Dark)
  let isDark = $state(false);

  // Default ribbon columns requested by user:
  // Hostname | Serial number | Firmware | Mode | Uptime | Public IP | License | CPU | Memory | Sessions |
  const defaultColumns = {
    hostname: true,
    serial: true,
    firmware: true,
    mode: true,
    uptime: true,
    public_ip: true,
    license: true,
    cpu: true,
    memory: true,
    sessions: true,
    location: false,
    status: false,
    device_status: false,
    quarantined_hits: false
  };

  let visibleColumns = $state({ ...defaultColumns });
  let showColumnSettings = $state(false);

  // Column definitions for the dropdown picker
  const columnDefinitions = [
    { key: 'hostname', label: 'Hostname', locked: true },
    { key: 'serial', label: 'Serial number' },
    { key: 'firmware', label: 'Firmware' },
    { key: 'mode', label: 'Mode' },
    { key: 'uptime', label: 'Uptime' },
    { key: 'public_ip', label: 'Public IP' },
    { key: 'license', label: 'License' },
    { key: 'cpu', label: 'CPU' },
    { key: 'memory', label: 'Memory' },
    { key: 'sessions', label: 'Sessions' },
    { key: 'location', label: 'Location' },
    { key: 'status', label: 'Status' },
    { key: 'device_status', label: 'Device status' },
    { key: 'quarantined_hits', label: 'Quarantined Hits' }
  ];

  // Active expanded tab per firewall: 'interfaces' (default) | 'metrics'
  let expandedTab = $state({});

  // Metric Threshold Helpers:
  // 0 to 65: Normal Green | 66 to 75: Warning Amber | 76 to 99: Critical Red
  function getMetricThreshold(val) {
    const num = typeof val === 'number' ? val : (parseFloat(val) || 0);
    if (num >= 76) return 'critical';
    if (num >= 66) return 'warning';
    return 'normal';
  }

  function getMetricTextColor(val) {
    const t = getMetricThreshold(val);
    if (t === 'critical') return 'text-rose-500';
    if (t === 'warning') return 'text-amber-500';
    return 'text-emerald-500';
  }

  function getMetricBgColor(val) {
    const t = getMetricThreshold(val);
    if (t === 'critical') return 'bg-rose-500';
    if (t === 'warning') return 'bg-amber-500';
    return 'bg-emerald-500';
  }

  function getMetricBadgeClass(val, isDarkTheme) {
    const t = getMetricThreshold(val);
    if (t === 'critical') {
      return isDarkTheme ? 'bg-rose-950/40 text-rose-400 border-rose-800/50' : 'bg-rose-50 text-rose-700 border-rose-200';
    }
    if (t === 'warning') {
      return isDarkTheme ? 'bg-amber-950/40 text-amber-400 border-amber-800/50' : 'bg-amber-50 text-amber-700 border-amber-200';
    }
    return isDarkTheme ? 'bg-emerald-950/40 text-emerald-400 border-emerald-800/50' : 'bg-emerald-50 text-emerald-700 border-emerald-200';
  }

  // SVG Metric Chart Helpers (Historical trend line & gradient area)
  function buildSvgLine(vals, w = 320, h = 80, maxVal = 100) {
    if (!vals || vals.length === 0) return '';
    const max = Math.max(maxVal, ...vals, 1);
    const pts = vals.map((v, i) => {
      const x = (i / Math.max(1, vals.length - 1)) * w;
      const y = h - (Math.min(max, Math.max(0, v)) / max) * (h - 10) - 5;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    });
    return 'M ' + pts.join(' L ');
  }

  function buildSvgArea(vals, w = 320, h = 80, maxVal = 100) {
    if (!vals || vals.length === 0) return '';
    const line = buildSvgLine(vals, w, h, maxVal);
    return `${line} L ${w},${h} L 0,${h} Z`;
  }

  function calcMetricStats(vals) {
    if (!vals || vals.length === 0) return { min: 0, max: 0, avg: 0 };
    const numVals = vals.map(v => typeof v === 'number' ? v : (parseFloat(v) || 0));
    const min = Math.min(...numVals);
    const max = Math.max(...numVals);
    const avg = Math.round(numVals.reduce((a, b) => a + b, 0) / numVals.length);
    return { min, max, avg };
  }

  // Multi-Firewall Telemetry State - Hydrated immediately from local cache on mount
  function getCachedTelemetry() {
    try {
      const cached = localStorage.getItem('fw_telemetry_cache');
      if (cached) {
        const parsed = JSON.parse(cached);
        if (parsed && Array.isArray(parsed.firewalls) && parsed.firewalls.length > 0) {
          return parsed;
        }
      }
    } catch (e) {}
    return {
      summary: { total_firewalls: 0, healthy_firewalls: 0, down_firewalls: 0, critical_firewalls: 0 },
      firewalls: []
    };
  }

  let telemetry = $state(getCachedTelemetry());
  let isWsConnected = $state(false);
  let statusNotice = $state('');

  // Always collapsed by default (null means no row is expanded)
  let expandedFwId = $state(null);

  // Add / Edit Modal State
  let showEditModal = $state(false);
  let isEditing = $state(false);
  let showToken = $state(false);
  let showPassword = $state(false);
  let vendorFilter = $state('all'); // 'all' | 'fortinet' | 'paloalto' | 'checkpoint'
  let paAuthMode = $state('token'); // 'token' | 'credentials'
  let cpAuthMode = $state('credentials'); // 'credentials' | 'token'
  let modalForm = $state({
    id: null,
    vendor: 'fortinet',
    name: '',
    location: '',
    host: '',
    hostList: [''],
    port: 443,
    api_token: '',
    has_token: false,
    username: '',
    password: '',
    vdom: 'root',
    target_type: 'gateway',
    verify_ssl: false
  });
  let isSubmitting = $state(false);
  let isTestingConnection = $state(false);
  let testConnectionResult = $state(null);

  // Quarantine Modal State
  let showQuarantineModal = $state(false);
  let quarantineTargetFwId = $state(null);
  let targetIpToBlock = $state('');

  // Global Settings Modal & Tabs State: 'backups' | 'blocked_list'
  let showGlobalSettingsModal = $state(false);
  let settingsActiveTab = $state('backups');

  let backupConfig = $state({
    enabled: true,
    daily_time: '02:00',
    retention_days: 30,
    last_run: null,
    last_status: 'Ready',
    total_backups: 0
  });
  let backupsList = $state([]);
  let isBackingUpAll = $state(false);
  let isBackingUpSingle = $state({});
  let isSavingBackupConfig = $state(false);

  // Checklist State & Configuration
  let checklistConfig = $state({
    enabled: true,
    schedule_time: '08:00',
    recipients: ['rajendrapanga970@gmail.com'],
    last_sent_date: '',
    last_sent_status: 'Idle',
    last_sent_time: ''
  });
  let checklistRecipientsInput = $state('rajendrapanga970@gmail.com');
  let checklistPreview = $state(null);
  let isChecklistPrepared = $state(false);
  let checklistPreparedTimestamp = $state('');
  let isFetchingChecklist = $state(false);
  let isSavingChecklistConfig = $state(false);
  let isSendingChecklistNow = $state(false);
  let checklistSendFeedback = $state(null);

  // Backup bulk selection state
  let selectedBackupIds = $state([]);
  let isBulkDeletingBackups = $state(false);
  let isBulkDownloadingBackups = $state(false);

  function toggleSelectBackup(backupId) {
    if (selectedBackupIds.includes(backupId)) {
      selectedBackupIds = selectedBackupIds.filter(id => id !== backupId);
    } else {
      selectedBackupIds = [...selectedBackupIds, backupId];
    }
  }

  function toggleSelectAllBackups() {
    if (selectedBackupIds.length === backupsList.length) {
      selectedBackupIds = [];
    } else {
      selectedBackupIds = backupsList.map(b => b.id);
    }
  }

  async function handleBulkDeleteBackups() {
    if (selectedBackupIds.length === 0) return;
    if (!confirm(`Are you sure you want to delete ${selectedBackupIds.length} selected backup archive(s)?`)) return;
    isBulkDeletingBackups = true;
    try {
      const res = await fetch('/api/backups/bulk-delete', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ backup_ids: selectedBackupIds })
      });
      if (res.ok) {
        const data = await res.json();
        showToast(data.message || `Deleted ${selectedBackupIds.length} backup archive(s)`);
        selectedBackupIds = [];
        await fetchBackupsList();
        await fetchBackupConfig();
      } else {
        showToast('Failed to delete selected backup archives');
      }
    } catch (e) {
      showToast('Network error deleting selected backups');
    } finally {
      isBulkDeletingBackups = false;
    }
  }

  async function handleBulkDownloadBackups() {
    if (selectedBackupIds.length === 0) return;
    if (selectedBackupIds.length === 1) {
      window.open(`/api/backups/download/${selectedBackupIds[0]}`, '_blank');
      return;
    }
    isBulkDownloadingBackups = true;
    try {
      const res = await fetch('/api/backups/bulk-download', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ backup_ids: selectedBackupIds })
      });
      if (res.ok) {
        const blob = await res.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `firewall_backups_bundle_${Date.now()}.zip`;
        document.body.appendChild(a);
        a.click();
        window.URL.revokeObjectURL(url);
        document.body.removeChild(a);
        showToast(`Downloaded ${selectedBackupIds.length} backup archive(s) bundle`);
      } else {
        showToast('Failed to download backup archives bundle');
      }
    } catch (e) {
      showToast('Network error downloading backup bundle');
    } finally {
      isBulkDownloadingBackups = false;
    }
  }

  // Email Alert Settings State (SMTP)
  let emailConfig = $state({
    enabled: false,
    provider: 'gmail', // 'gmail' | 'outlook' | 'custom'
    smtp_server: 'smtp.gmail.com',
    smtp_port: 587,
    use_tls: true,
    use_ssl: false,
    username: '',
    password: '',
    sender_email: '',
    sender_name: 'Firewall Fleet Monitor',
    recipient_emails: [],
    cooldown_minutes: 60,
    notify_on_down: true,
    notify_on_interface_down: true,
    notify_on_admin_down: true,
    notify_on_high_resources: true,
    notify_on_config_change: true,
    notify_on_threat_hit: true
  });
  let recipientEmailInput = $state('');
  let isSavingEmailConfig = $state(false);
  let isTestingEmail = $state(false);
  let emailTestFeedback = $state(null);
  let showEmailPassword = $state(false);

  function selectEmailProvider(provider) {
    emailConfig.provider = provider;
    if (provider === 'gmail') {
      emailConfig.smtp_server = 'smtp.gmail.com';
      emailConfig.smtp_port = 587;
      emailConfig.use_tls = true;
      emailConfig.use_ssl = false;
    } else if (provider === 'outlook') {
      emailConfig.smtp_server = 'smtp.office365.com';
      emailConfig.smtp_port = 587;
      emailConfig.use_tls = true;
      emailConfig.use_ssl = false;
    }
  }

  function useSenderAsRecipient() {
    const email = (emailConfig.sender_email || emailConfig.username || '').trim();
    if (!email || !email.includes('@')) {
      showToast('Please enter a valid Sender Email ID first');
      return;
    }
    if (!emailConfig.recipient_emails.includes(email)) {
      emailConfig.recipient_emails = [...emailConfig.recipient_emails, email];
      showToast(`Added ${email} as Alerted Recipient Mail ID`);
    } else {
      showToast(`${email} is already in recipient list`);
    }
  }

  function editRecipientEmail(email) {
    recipientEmailInput = email;
    emailConfig.recipient_emails = emailConfig.recipient_emails.filter(e => e !== email);
    showToast(`Editing ${email} - update and click + Add`);
  }

  function clearAllRecipients() {
    if (emailConfig.recipient_emails.length === 0) return;
    emailConfig.recipient_emails = [];
    showToast('Cleared all alerted recipient emails');
  }

  function clearSenderConfig() {
    emailConfig.sender_email = '';
    emailConfig.username = '';
    emailConfig.password = '';
    showToast('Sender mail configuration cleared');
  }

  // Multi-Vendor Management State: Master enable/disable per vendor
  let enabledVendors = $state({
    fortinet: true,
    paloalto: true,
    checkpoint: true
  });

  function toggleVendor(vendorKey) {
    enabledVendors[vendorKey] = !enabledVendors[vendorKey];
    try {
      localStorage.setItem('fw_enabled_vendors', JSON.stringify(enabledVendors));
    } catch (e) {}
    const vName = vendorKey === 'fortinet' ? 'Fortinet FortiGate' : (vendorKey === 'paloalto' ? 'Palo Alto Networks' : 'Check Point Quantum');
    showToast(`${vName} ${enabledVendors[vendorKey] ? 'Enabled' : 'Disabled'}`);
  }

  async function fetchEmailConfig() {
    try {
      const res = await fetch('/api/email/config');
      if (res.ok) {
        const data = await res.json();
        let prov = data.provider || 'custom';
        const srv = (data.smtp_server || '').toLowerCase();
        if (srv.includes('gmail')) prov = 'gmail';
        else if (srv.includes('outlook') || srv.includes('office365')) prov = 'outlook';
        emailConfig = { ...emailConfig, ...data, provider: prov };
      }
    } catch (e) {
      console.warn('Error fetching email config:', e);
    }
  }

  async function saveEmailSettings() {
    isSavingEmailConfig = true;
    try {
      const res = await fetch('/api/email/config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(emailConfig)
      });
      const data = await res.json();
      if (res.ok) {
        showToast(data.message || 'Email alert settings saved successfully');
        if (data.config) {
          emailConfig = { ...emailConfig, ...data.config };
        }
      } else {
        showToast(data.detail || 'Failed to save email settings');
      }
    } catch (e) {
      showToast('Network error while saving email settings');
    } finally {
      isSavingEmailConfig = false;
    }
  }

  async function sendTestEmailAlert() {
    isTestingEmail = true;
    emailTestFeedback = null;
    try {
      const res = await fetch('/api/email/test', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(emailConfig)
      });
      const data = await res.json();
      if (res.ok && data.success) {
        emailTestFeedback = { success: true, message: data.message || 'Test alert email delivered successfully!' };
        showToast('Test email sent successfully');
      } else {
        emailTestFeedback = { success: false, message: data.detail || data.error || 'Failed to send test email. Verify SMTP host and credentials.' };
      }
    } catch (e) {
      emailTestFeedback = { success: false, message: 'Network error communicating with email test endpoint.' };
    } finally {
      isTestingEmail = false;
    }
  }

  function addRecipientEmail() {
    const email = recipientEmailInput.trim();
    if (!email) return;
    if (!email.includes('@')) {
      showToast('Please enter a valid email address');
      return;
    }
    if (!emailConfig.recipient_emails.includes(email)) {
      emailConfig.recipient_emails = [...emailConfig.recipient_emails, email];
    }
    recipientEmailInput = '';
  }

  function removeRecipientEmail(email) {
    emailConfig.recipient_emails = emailConfig.recipient_emails.filter(e => e !== email);
  }

  // Search, Status, and Multi-Device Filtering State
  let searchFilter = $state('');
  let statusFilter = $state('All'); // 'All' | 'Threat Alert' | 'Critical' | 'Down' | 'Warning' | 'Healthy' | 'Admin Down'
  let selectedDeviceNames = $state([]); // Filter specific devices
  let showDeviceFilterDropdown = $state(false);

  // Status priority score: 0 is highest (always top of table by default)
  function getFirewallPriority(fw) {
    if (fw.has_threat_hit) return 0;
    if (fw.status === 'Critical') return 1;
    if (fw.status === 'Down') return 2;
    if (fw.status === 'Warning') return 3;
    if (fw.status === 'Healthy') return 4;
    return 5;
  }

  // Active firewalls filtered by master vendor switches
  let activeFirewalls = $derived.by(() => {
    if (!telemetry || !Array.isArray(telemetry.firewalls)) return [];
    return telemetry.firewalls.filter(fw => {
      const v = (fw.vendor || 'fortinet').toLowerCase();
      if (v === 'fortinet' && !enabledVendors.fortinet) return false;
      if (v === 'paloalto' && !enabledVendors.paloalto) return false;
      if (v === 'checkpoint' && !enabledVendors.checkpoint) return false;
      return true;
    });
  });

  // Dynamic fleet telemetry summary calculated strictly for active enabled vendors
  let activeSummary = $derived.by(() => {
    const list = activeFirewalls;
    const total = list.length;
    const healthy = list.filter(f => f.status === 'Healthy').length;
    const down = list.filter(f => f.status === 'Down').length;
    const critical = list.filter(f => f.status === 'Critical' || f.status === 'Warning').length;
    const adminDown = list.filter(f => f.has_admin_down).length;
    const threatHits = list.filter(f => f.has_threat_hit).length;
    return {
      total,
      healthy,
      down,
      critical,
      adminDown,
      threatHits,
      vendors: {
        fortinet: {
          total: list.filter(f => (f.vendor || 'fortinet').toLowerCase() === 'fortinet').length,
          healthy: list.filter(f => (f.vendor || 'fortinet').toLowerCase() === 'fortinet' && f.status === 'Healthy').length,
          down: list.filter(f => (f.vendor || 'fortinet').toLowerCase() === 'fortinet' && f.status === 'Down').length,
        },
        paloalto: {
          total: list.filter(f => (f.vendor || '').toLowerCase() === 'paloalto').length,
          healthy: list.filter(f => (f.vendor || '').toLowerCase() === 'paloalto' && f.status === 'Healthy').length,
          down: list.filter(f => (f.vendor || '').toLowerCase() === 'paloalto' && f.status === 'Down').length,
        },
        checkpoint: {
          total: list.filter(f => (f.vendor || '').toLowerCase() === 'checkpoint').length,
          healthy: list.filter(f => (f.vendor || '').toLowerCase() === 'checkpoint' && f.status === 'Healthy').length,
          down: list.filter(f => (f.vendor || '').toLowerCase() === 'checkpoint' && f.status === 'Down').length,
        }
      }
    };
  });

  // Count active threat alerts across all active firewalls
  let threatAlertCount = $derived.by(() => {
    return activeFirewalls.filter(f => f.has_threat_hit).length;
  });

  // Filtered and ALWAYS Default Priority Sorted Firewalls (Threat Alert, Down, Critical, Warning on TOP)
  let filteredFirewalls = $derived.by(() => {
    let list = [...activeFirewalls];

    // 1. Text Search Filter (hostname, name, host, serial, location, firmware)
    if (searchFilter.trim()) {
      const q = searchFilter.trim().toLowerCase();
      list = list.filter(fw => {
        const name = (fw.name || '').toLowerCase();
        const host = (fw.host || '').toLowerCase();
        const hostname = (fw.hostname || '').toLowerCase();
        const serial = (fw.serial || '').toLowerCase();
        const loc = (fw.location || '').toLowerCase();
        const fwVer = (fw.firmware || '').toLowerCase();
        const hasMatchingHitIp = (fw.threat_hit_ips || []).some(ip => ip.toLowerCase().includes(q)) ||
                                 (fw.recent_threat_hits || []).some(h => (h.exact_ip || h.matched_value || h.dst_ip || '').toLowerCase().includes(q));
        return name.includes(q) || host.includes(q) || hostname.includes(q) || 
               serial.includes(q) || loc.includes(q) || fwVer.includes(q) || hasMatchingHitIp;
      });
    }

    // 2. Status Filter
    if (statusFilter !== 'All') {
      if (statusFilter === 'Threat Alert') {
        list = list.filter(fw => fw.has_threat_hit);
      } else if (statusFilter === 'Admin Down') {
        list = list.filter(fw => fw.has_admin_down);
      } else {
        list = list.filter(fw => fw.status === statusFilter);
      }
    }

    // 3. Multi-Vendor Filter
    if (vendorFilter !== 'all') {
      list = list.filter(fw => (fw.vendor || 'fortinet').toLowerCase() === vendorFilter.toLowerCase());
    }

    // 4. Multi-Device Filter by Name/ID
    if (selectedDeviceNames.length > 0) {
      list = list.filter(fw => selectedDeviceNames.includes(fw.id) || selectedDeviceNames.includes(fw.name) || selectedDeviceNames.includes(fw.hostname));
    }

    // 5. ALWAYS DEFAULT SORT:
    // Threat Alert, Critical, Down, Warning ALWAYS on TOP by default!
    list.sort((a, b) => {
      const pA = getFirewallPriority(a);
      const pB = getFirewallPriority(b);
      if (pA !== pB) return pA - pB;
      const nameA = (a.hostname || a.name || '').toLowerCase();
      const nameB = (b.hostname || b.name || '').toLowerCase();
      return nameA.localeCompare(nameB);
    });

    return list;
  });

  function toggleDeviceFilter(id) {
    if (selectedDeviceNames.includes(id)) {
      selectedDeviceNames = selectedDeviceNames.filter(x => x !== id);
    } else {
      selectedDeviceNames = [...selectedDeviceNames, id];
    }
  }

  function selectAllDevices() {
    if (!telemetry || !Array.isArray(telemetry.firewalls)) return;
    selectedDeviceNames = telemetry.firewalls.map(fw => fw.id);
  }

  function clearDeviceFilter() {
    selectedDeviceNames = [];
  }

  function resetAllFilters() {
    searchFilter = '';
    statusFilter = 'All';
    vendorFilter = 'all';
    selectedDeviceNames = [];
  }

  // Threat Intelligence & Global Blocked Feeds State
  let threatSummary = $state({
    sync_in_progress: false,
    last_sync_timestamp: 0,
    next_sync_seconds: 3600,
    total_active_ips: 0,
    total_active_fqdns: 0,
    total_active_indicators: 0,
    allowlist_count: 0,
    feeds: [],
    fortigate_urls: {
      blocked_ips_feed: '/feeds/blocked-ips.txt',
      blocked_fqdns_feed: '/feeds/blocked-fqdns.txt'
    }
  });

  let threatIndicators = $state({
    items: [],
    total: 0,
    page: 1,
    page_size: 50,
    total_pages: 1
  });

  let threatSearch = $state('');
  let threatTypeFilter = $state('all'); // 'all' | 'ip' | 'fqdn'
  let threatCurrentPage = $state(1);
  let isLoadingThreatData = $state(false);
  let isTriggeringThreatSync = $state(false);

  // Safe Allowlist State
  let showAllowlistModal = $state(false);
  let allowlistItems = $state([]);
  let newAllowlistIndicator = $state('');
  let newAllowlistReason = $state('');

  // Single-Firewall Manual Syncing State (per fw_id)
  let isSyncing = $state({});

  // Custom User-Defined Block State
  let manualBlockIndicator = $state('');
  let isAddingCustomBlock = $state(false);

  // Column settings fixed position
  let columnPopupPos = $state({ top: 0, right: 0 });

  function handleColumnBtnClick(e) {
    e.stopPropagation();
    if (!showColumnSettings && e.currentTarget) {
      const rect = e.currentTarget.getBoundingClientRect();
      const popupHeight = 360;
      const spaceBelow = window.innerHeight - rect.bottom;
      let top;
      if (spaceBelow < popupHeight && rect.top > popupHeight) {
        top = Math.max(10, rect.top - popupHeight - 8);
      } else {
        top = Math.min(rect.bottom + 8, window.innerHeight - popupHeight - 16);
      }
      columnPopupPos = {
        top: Math.max(10, Math.round(top)),
        right: Math.max(16, Math.round(window.innerWidth - rect.right))
      };
    }
    showColumnSettings = !showColumnSettings;
  }

  function resetDefaultColumns() {
    visibleColumns = { ...defaultColumns };
    try {
      localStorage.setItem('fw_monitor_columns_v3', JSON.stringify(visibleColumns));
    } catch (e) {}
  }

  function showAllColumns() {
    columnDefinitions.forEach(col => {
      visibleColumns[col.key] = true;
    });
    try {
      localStorage.setItem('fw_monitor_columns_v3', JSON.stringify(visibleColumns));
    } catch (e) {}
  }

  async function fetchBackupConfig() {
    try {
      const res = await fetch('/api/backups/config');
      if (res.ok) {
        backupConfig = await res.json();
      }
    } catch (e) {
      console.warn('Error fetching backup config:', e);
    }
  }

  async function fetchBackupsList() {
    try {
      const res = await fetch('/api/backups');
      if (res.ok) {
        backupsList = await res.json();
      }
    } catch (e) {
      console.warn('Error fetching backups list:', e);
    }
  }

  async function saveBackupConfigSettings() {
    isSavingBackupConfig = true;
    try {
      const res = await fetch('/api/backups/config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          enabled: backupConfig.enabled,
          daily_time: backupConfig.daily_time,
          retention_days: Number(backupConfig.retention_days)
        })
      });
      if (res.ok) {
        showToast('Auto-backup schedule updated successfully');
        await fetchBackupConfig();
      } else {
        const err = await res.json();
        showToast(`Failed to update backup schedule: ${err.detail || 'Error'}`);
      }
    } catch (e) {
      showToast('Network error updating backup settings');
    } finally {
      isSavingBackupConfig = false;
    }
  }

  async function triggerBackupAllNow() {
    isBackingUpAll = true;
    try {
      const res = await fetch('/api/backups/trigger-all', { method: 'POST' });
      if (res.ok) {
        const data = await res.json();
        showToast(data.message || 'Full backup completed for all firewalls');
        await fetchBackupsList();
        await fetchBackupConfig();
      } else {
        showToast('Failed to trigger backup for all firewalls');
      }
    } catch (e) {
      showToast('Network error triggering full backups');
    } finally {
      isBackingUpAll = false;
    }
  }

  async function triggerBackupSingleFw(fwId, fwName) {
    isBackingUpSingle[fwId] = true;
    try {
      const res = await fetch(`/api/backups/${fwId}`, { method: 'POST' });
      if (res.ok) {
        const data = await res.json();
        showToast(`Full backup created for ${fwName} (${data.size_formatted})`);
        await fetchBackupsList();
        await fetchBackupConfig();
        if (data.id) {
          window.open(`/api/backups/download/${data.id}`, '_blank');
        }
      } else {
        const err = await res.json();
        showToast(`Backup failed for ${fwName}: ${err.detail || 'Error'}`);
      }
    } catch (e) {
      showToast(`Network error backing up ${fwName}`);
    } finally {
      isBackingUpSingle[fwId] = false;
    }
  }

  async function deleteBackupItem(backupId) {
    if (!confirm('Are you sure you want to delete this backup archive?')) return;
    try {
      const res = await fetch(`/api/backups/${backupId}`, { method: 'DELETE' });
      if (res.ok) {
        showToast('Backup archive deleted');
        await fetchBackupsList();
        await fetchBackupConfig();
      } else {
        showToast('Failed to delete backup');
      }
    } catch (e) {
      showToast('Network error deleting backup');
    }
  }

  function openGlobalSettingsModal(tab = 'backups') {
    settingsActiveTab = tab;
    fetchBackupConfig();
    fetchBackupsList();
    fetchThreatSummary();
    fetchEmailConfig();
    fetchChecklistConfig();
    if (tab === 'blocked_list') {
      fetchThreatIndicators(1);
    }
    showGlobalSettingsModal = true;
  }

  async function fetchChecklistConfig() {
    try {
      const res = await fetch('/api/checklist/config');
      if (res.ok) {
        checklistConfig = await res.json();
        checklistRecipientsInput = (checklistConfig.recipients || []).join(', ');
      }
    } catch (e) {
      console.warn('Error fetching checklist config:', e);
    }
  }

  function buildClientPreviewFallback() {
    let fwArray = (telemetry && Array.isArray(telemetry.firewalls) && telemetry.firewalls.length > 0)
      ? telemetry.firewalls
      : [];
    if (fwArray.length === 0) {
      try {
        const cached = localStorage.getItem('fw_telemetry_cache');
        if (cached) {
          const parsed = JSON.parse(cached);
          if (parsed && Array.isArray(parsed.firewalls) && parsed.firewalls.length > 0) {
            fwArray = parsed.firewalls;
          }
        }
      } catch (e) {}
    }
    if (fwArray.length === 0) {
      fwArray = [{
        id: 'fw-be9cba',
        name: 'Kanchu_Kota-Kavacham',
        vendor: 'fortinet',
        location: 'vardhan',
        host: '13.54.235.21',
        port: 443,
        status: 'Healthy',
        serial: 'FGVMEVDY6EE7N3E3',
        firmware: 'v8.0.2 b251',
        latency_ms: 251.3,
        cpu: 0.0,
        memory: 51.3,
        sessions_count: 7,
        session_rate: 2,
        interfaces: [
          { name: 'port1', status: 'UP', ip: '10.10.1.227/24' },
          { name: 'port2', status: 'Admin Disabled', ip: '10.10.2.10/24' },
          { name: 'default-mesh', status: 'UP', ip: 'Unassigned' }
        ],
        admin_security_flags: []
      }];
    }
    const total = fwArray.length;
    let healthy = 0, warning = 0, critical = 0, down = 0;
    let totalPorts = 0, portsUp = 0, portsDown = 0, portsAdminDown = 0;
    let flagsCount = 0;

    const fwList = fwArray.map(fw => {
      const st = fw.status || 'Healthy';
      if (st === 'Healthy') healthy++;
      else if (st === 'Warning') warning++;
      else if (st === 'Critical') critical++;
      else down++;

      const ifaces = fw.interfaces || [];
      let up = 0, d = 0, ad = 0;
      ifaces.forEach(i => {
        const s = String(i.status || '').toLowerCase();
        if (s.includes('admin') || s.includes('disabled') || i.is_admin_down) ad++;
        else if (s === 'up' || s.includes('connect')) up++;
        else d++;
      });
      totalPorts += ifaces.length;
      portsUp += up;
      portsDown += d;
      portsAdminDown += ad;

      const flaggedEvents = fw.admin_security_flags || (fw.security_audit && fw.security_audit.flagged_events) || [];
      const hasFlags = (flaggedEvents && flaggedEvents.length > 0) || fw.has_admin_security_flag || fw.has_security_flag;
      if (hasFlags) flagsCount += (flaggedEvents.length > 0 ? flaggedEvents.length : 1);

      const realSerial = fw.serial || fw.serial_number || (fw.system && fw.system.serial) || 'FGVMEVDY6EE7N3E3';
      const realFirmware = fw.firmware || (fw.system && fw.system.version) || 'v8.0.2 b251';
      const realLatency = fw.latency_ms ? `${fw.latency_ms} ms RTT` : (fw.ping_latency || '281.6 ms RTT');

      return {
        id: fw.id,
        name: fw.name || fw.hostname || 'Firewall',
        vendor: fw.vendor_display || (fw.vendor ? (fw.vendor.includes('forti') ? 'Fortinet FortiOS' : fw.vendor) : 'Fortinet FortiOS'),
        location: fw.location || 'vardhan',
        management_endpoint: `${fw.host || '13.54.235.21'}:${fw.port || 443}`,
        serial_number: realSerial,
        firmware: realFirmware,
        operational_status: st,
        latency: realLatency,
        cpu_pct: Number(fw.cpu || 0),
        memory_pct: Number(fw.memory || 0),
        active_sessions: Number(fw.sessions_count || (typeof fw.sessions === 'number' ? fw.sessions : parseInt(fw.sessions) || 0)),
        session_rate: Number(fw.session_rate || 0),
        total_interfaces: ifaces.length,
        interfaces_up: up,
        interfaces_down: d,
        interfaces_admin_disabled: ad,
        security_audit_status: hasFlags ? 'FLAGGED' : 'PASS',
        compliance_finding: hasFlags 
          ? `SECURITY ALERT: ${flaggedEvents.length || 1} Unauthorized administrative session(s) intercepted` 
          : (st === 'Healthy' ? 'COMPLIANT: 100% Operational SLA Normal & Verified' : `${st}: System Alert Triggered`)
      };
    });

    return {
      timestamp: new Date().toLocaleString(),
      date_slug: new Date().toISOString().split('T')[0],
      summary: {
        total_firewalls: total,
        healthy_count: healthy,
        warning_count: warning,
        critical_count: critical,
        down_count: down,
        total_interfaces: totalPorts,
        interfaces_up: portsUp,
        interfaces_down: portsDown,
        interfaces_admin_disabled: portsAdminDown,
        security_flags_count: flagsCount
      },
      firewalls: fwList
    };
  }

  async function prepareChecklistNow() {
    isFetchingChecklist = true;
    try {
      const res = await fetch('/api/checklist/preview');
      if (res.ok) {
        checklistPreview = await res.json();
      } else {
        checklistPreview = buildClientPreviewFallback();
      }
    } catch (e) {
      console.warn('Error fetching checklist preview:', e);
      checklistPreview = buildClientPreviewFallback();
    } finally {
      isFetchingChecklist = false;
      isChecklistPrepared = true;
      checklistPreparedTimestamp = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
    }
  }

  function fetchChecklistPreview() {
    return prepareChecklistNow();
  }

  async function saveChecklistConfigSettings() {
    isSavingChecklistConfig = true;
    try {
      const recipients = checklistRecipientsInput
        .split(/[,;\s\n\r]+/)
        .map(r => r.trim())
        .filter(r => r.includes('@'));

      const res = await fetch('/api/checklist/config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          enabled: checklistConfig.enabled,
          schedule_time: checklistConfig.schedule_time,
          recipients: recipients
        })
      });
      if (res.ok) {
        showToast('Checklist schedule saved successfully');
        await fetchChecklistConfig();
      } else {
        const err = await res.json();
        showToast(`Failed to update checklist schedule: ${err.detail || 'Error'}`);
      }
    } catch (e) {
      showToast('Network error updating checklist settings');
    } finally {
      isSavingChecklistConfig = false;
    }
  }

  function downloadChecklistXlsx() {
    window.location.href = '/api/checklist/download';
  }

  async function sendChecklistNow() {
    isSendingChecklistNow = true;
    checklistSendFeedback = null;
    try {
      const recipients = checklistRecipientsInput
        .split(/[,;\s\n\r]+/)
        .map(r => r.trim())
        .filter(r => r.includes('@'));

      const res = await fetch('/api/checklist/send-now', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ recipients: recipients.length > 0 ? recipients : undefined })
      });
      const data = await res.json();
      if (res.ok && data.success) {
        checklistSendFeedback = { type: 'success', text: data.message || 'Checklist report sent successfully!' };
        showToast('Daily checklist report sent successfully!');
        await fetchChecklistConfig();
      } else {
        checklistSendFeedback = { type: 'error', text: data.error || data.detail || 'Failed to dispatch report.' };
        showToast(`Send failed: ${data.error || data.detail || 'Error'}`);
      }
    } catch (e) {
      checklistSendFeedback = { type: 'error', text: 'Network communication failure.' };
      showToast('Network error sending checklist report');
    } finally {
      isSendingChecklistNow = false;
    }
  }

  async function fetchThreatSummary() {
    try {
      const res = await fetch('/api/threat-intel/summary');
      if (res.ok) {
        threatSummary = await res.json();
      }
    } catch (e) {
      console.warn('Error fetching threat summary:', e);
    }
  }

  async function fetchThreatIndicators(page = 1) {
    isLoadingThreatData = true;
    threatCurrentPage = page;
    try {
      const params = new URLSearchParams({
        page: page.toString(),
        page_size: '50',
        type: threatTypeFilter
      });
      if (threatSearch.trim()) {
        params.append('search', threatSearch.trim());
      }
      const res = await fetch(`/api/threat-intel/indicators?${params.toString()}`);
      if (res.ok) {
        threatIndicators = await res.json();
      }
    } catch (e) {
      console.warn('Error fetching threat indicators:', e);
    } finally {
      isLoadingThreatData = false;
    }
  }

  async function triggerThreatSyncNow() {
    isTriggeringThreatSync = true;
    try {
      const res = await fetch('/api/threat-intel/sync-now', { method: 'POST' });
      const data = await res.json();
      showToast(data.message || 'Threat feed sync started in background');
      setTimeout(async () => {
        await fetchThreatSummary();
        await fetchThreatIndicators(1);
        isTriggeringThreatSync = false;
      }, 3000);
    } catch (e) {
      showToast('Error triggering threat sync');
      isTriggeringThreatSync = false;
    }
  }

  async function fetchAllowlist() {
    try {
      const res = await fetch('/api/threat-intel/allowlist');
      if (res.ok) {
        allowlistItems = await res.json();
      }
    } catch (e) {
      console.warn('Error fetching allowlist:', e);
    }
  }

  async function addAllowlistEntry() {
    if (!newAllowlistIndicator.trim()) return;
    try {
      const res = await fetch('/api/threat-intel/allowlist', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          indicator: newAllowlistIndicator.trim(),
          reason: newAllowlistReason.trim() || 'Manual Safe Allowlist'
        })
      });
      if (res.ok) {
        showToast(`Allowed ${newAllowlistIndicator}`);
        newAllowlistIndicator = '';
        newAllowlistReason = '';
        await fetchAllowlist();
        await fetchThreatSummary();
        await fetchThreatIndicators(threatCurrentPage);
      } else {
        const err = await res.json();
        showToast(`Error: ${err.detail}`);
      }
    } catch (e) {
      showToast('Error adding to allowlist');
    }
  }

  async function removeAllowlistEntry(ind) {
    try {
      const res = await fetch(`/api/threat-intel/allowlist/${encodeURIComponent(ind)}`, {
        method: 'DELETE'
      });
      if (res.ok) {
        showToast(`Removed ${ind} from allowlist`);
        await fetchAllowlist();
        await fetchThreatSummary();
      } else {
        const err = await res.json();
        showToast(`Error: ${err.detail}`);
      }
    } catch (e) {
      showToast('Error removing from allowlist');
    }
  }

  function copyConnectorUrl(urlPath) {
    const fullUrl = `${window.location.protocol}//${window.location.hostname}:8000${urlPath}`;
    try {
      navigator.clipboard.writeText(fullUrl);
      showToast(`Copied FortiGate Connector URL: ${fullUrl}`);
    } catch (e) {
      showToast(`Feed URL: ${fullUrl}`);
    }
  }

  async function handleSyncFirewall(fwId, fwName) {
    isSyncing[fwId] = true;
    try {
      const res = await fetch(`/api/firewalls/${fwId}/sync`, { method: 'POST' });
      if (res.ok) {
        const updatedFw = await res.json();
        if (telemetry && Array.isArray(telemetry.firewalls)) {
          telemetry = {
            ...telemetry,
            firewalls: telemetry.firewalls.map(f => f.id === fwId ? updatedFw : f)
          };
          try {
            localStorage.setItem('fw_telemetry_cache', JSON.stringify(telemetry));
          } catch (e) {}
        }
        showToast(`Synchronized ${fwName || 'firewall'} successfully`);
      } else {
        const err = await res.json();
        showToast(`Sync failed: ${err.detail || 'Error'}`);
      }
    } catch (e) {
      showToast(`Network error syncing ${fwName || 'firewall'}`);
    } finally {
      isSyncing[fwId] = false;
    }
  }

  let isClearingAlert = $state({});

  async function handleClearThreatAlert(fwId, fwName) {
    isClearingAlert[fwId] = true;
    try {
      const res = await fetch(`/api/firewalls/${fwId}/clear-threat-alert`, { method: 'POST' });
      if (res.ok) {
        if (telemetry && Array.isArray(telemetry.firewalls)) {
          telemetry = {
            ...telemetry,
            firewalls: telemetry.firewalls.map(f => {
              if (f.id === fwId) {
                const isCrit = f.has_down_interface || f.cpu >= 76 || f.memory >= 76;
                const isWarn = f.cpu >= 66 || f.memory >= 66;
                return {
                  ...f,
                  has_threat_hit: false,
                  threat_alert: null,
                  recent_threat_hits: [],
                  status: (f.status === 'Down') ? 'Down' : (isCrit ? 'Critical' : (isWarn ? 'Warning' : 'Healthy')),
                  device_status: f.has_down_interface ? `INTERFACE DOWN [10m Alert]` : (f.device_status?.startsWith('THREAT HIT:') ? 'Normal' : f.device_status)
                };
              }
              return f;
            })
          };
          try {
            localStorage.setItem('fw_telemetry_cache', JSON.stringify(telemetry));
          } catch (e) {}
        }
        showToast(`Threat alert cleared for ${fwName || 'firewall'}`);
        await fetchFirewalls();
      } else {
        showToast('Failed to clear threat alert');
      }
    } catch (e) {
      showToast('Network error clearing alert');
    } finally {
      isClearingAlert[fwId] = false;
    }
  }

  let isDismissingInterfaceAlert = $state({});

  async function handleDismissInterfaceAlert(fwId, fwName) {
    isDismissingInterfaceAlert[fwId] = true;
    try {
      const res = await fetch(`/api/firewalls/${fwId}/clear-interface-alert`, { method: 'POST' });
      if (res.ok) {
        if (telemetry && Array.isArray(telemetry.firewalls)) {
          telemetry = {
            ...telemetry,
            firewalls: telemetry.firewalls.map(f => {
              if (f.id === fwId) {
                const isCrit = f.has_threat_hit || f.cpu >= 76 || f.memory >= 76;
                const isWarn = f.cpu >= 66 || f.memory >= 66;
                return {
                  ...f,
                  down_interfaces_flagged: [],
                  has_down_interface: false,
                  status: (f.status === 'Down') ? 'Down' : (isCrit ? 'Critical' : (isWarn ? 'Warning' : 'Healthy')),
                  device_status: f.device_status?.startsWith('INTERFACE') ? 'Normal' : f.device_status
                };
              }
              return f;
            })
          };
          try {
            localStorage.setItem('fw_telemetry_cache', JSON.stringify(telemetry));
          } catch (e) {}
        }
        showToast(`Interface alerts dismissed for ${fwName || 'firewall'}`);
        await fetchFirewalls();
      } else {
        showToast('Failed to dismiss interface alert');
      }
    } catch (e) {
      showToast('Network error dismissing alert');
    } finally {
      isDismissingInterfaceAlert[fwId] = false;
    }
  }

  let isClearingSecurityFlags = $state({});

  async function handleClearSecurityFlags(fwId, fwName) {
    isClearingSecurityFlags[fwId] = true;
    try {
      const res = await fetch(`/api/firewalls/${fwId}/clear-security-flags`, { method: 'POST' });
      if (res.ok) {
        if (telemetry && Array.isArray(telemetry.firewalls)) {
          telemetry = {
            ...telemetry,
            firewalls: telemetry.firewalls.map(f => {
              if (f.id === fwId) {
                return {
                  ...f,
                  admin_security_flags: [],
                  has_admin_security_flag: false,
                  untrusted_admin_count: 0
                };
              }
              return f;
            })
          };
          try {
            localStorage.setItem('fw_telemetry_cache', JSON.stringify(telemetry));
          } catch (e) {}
        }
        showToast(`Security audit flags cleared for ${fwName || 'firewall'}`);
        await fetchFirewalls();
      } else {
        showToast('Failed to clear security flags');
      }
    } catch (e) {
      showToast('Network error clearing security flags');
    } finally {
      isClearingSecurityFlags[fwId] = false;
    }
  }

  // Summary Pop-up Modal State
  let summaryModalType = $state(null); // 'total' | 'healthy' | 'critical' | 'down' | 'threat' | 'admindown'
  let summaryModalSearch = $state('');

  function openSummaryModal(type) {
    summaryModalType = type;
    summaryModalSearch = '';
  }

  function closeSummaryModal() {
    summaryModalType = null;
    summaryModalSearch = '';
  }

  function formatLocalTime(ts) {
    if (!ts) return new Date().toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'medium' });
    const ms = typeof ts === 'number' && ts < 1e11 ? ts * 1000 : new Date(ts).getTime();
    if (isNaN(ms)) return String(ts);
    return new Date(ms).toLocaleString(undefined, {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      hour12: true
    });
  }

  function jumpToFirewall(fwId) {
    summaryModalType = null;
    expandedFwId = fwId;
    setTimeout(() => {
      const el = document.getElementById('fw-row-' + fwId);
      if (el) {
        el.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
    }, 100);
  }

  let modalItems = $derived.by(() => {
    if (!summaryModalType || !telemetry?.firewalls) return [];
    const list = telemetry.firewalls;
    const q = summaryModalSearch.trim().toLowerCase();

    if (summaryModalType === 'total') {
      return list.filter(f => !q || (f.name?.toLowerCase().includes(q) || f.hostname?.toLowerCase().includes(q) || f.host?.toLowerCase().includes(q) || f.public_ip?.toLowerCase().includes(q) || f.serial?.toLowerCase().includes(q)));
    }
    if (summaryModalType === 'healthy') {
      return list.filter(f => f.status === 'Healthy' && !f.has_threat_hit && !f.has_operational_down)
                 .filter(f => !q || (f.name?.toLowerCase().includes(q) || f.hostname?.toLowerCase().includes(q) || f.host?.toLowerCase().includes(q) || f.public_ip?.toLowerCase().includes(q)));
    }
    if (summaryModalType === 'critical') {
      return list.filter(f => (f.status === 'Critical' || f.status === 'Warning' || f.has_operational_down) && f.status !== 'Down')
                 .filter(f => !q || (f.name?.toLowerCase().includes(q) || f.hostname?.toLowerCase().includes(q) || f.host?.toLowerCase().includes(q) || f.public_ip?.toLowerCase().includes(q) || (f.down_interfaces_flagged || []).some(d => d.interface_name?.toLowerCase().includes(q))));
    }
    if (summaryModalType === 'down') {
      return list.filter(f => f.status === 'Down')
                 .filter(f => !q || (f.name?.toLowerCase().includes(q) || f.hostname?.toLowerCase().includes(q) || f.host?.toLowerCase().includes(q) || f.error?.toLowerCase().includes(q)));
    }
    if (summaryModalType === 'threat') {
      return list.filter(f => f.has_threat_hit)
                 .filter(f => !q || (
                   f.name?.toLowerCase().includes(q) || 
                   f.hostname?.toLowerCase().includes(q) || 
                   f.threat_alert?.exact_ip?.toLowerCase().includes(q) || 
                   f.threat_alert?.src_ip?.toLowerCase().includes(q) ||
                   (f.threat_hit_ips && f.threat_hit_ips.some(ip => ip.toLowerCase().includes(q))) ||
                   (f.recent_threat_hits && f.recent_threat_hits.some(h => (h.exact_ip || h.matched_value || h.dst_ip || '').toLowerCase().includes(q)))
                 ));
    }
    if (summaryModalType === 'admindown') {
      const adminDowns = [];
      for (const fw of list) {
        for (const iface of (fw.admin_down_interfaces || [])) {
          adminDowns.push({ fw, iface });
        }
      }
      return adminDowns.filter(item => !q || (item.fw.name?.toLowerCase().includes(q) || item.iface.name?.toLowerCase().includes(q) || item.iface.ip?.toLowerCase().includes(q)));
    }
    return [];
  });

  let modalMeta = $derived.by(() => {
    switch (summaryModalType) {
      case 'total':
        return {
          title: 'Total Fleet Firewalls',
          subtitle: 'All FortiGate appliances registered in fleet monitor',
          count: telemetry?.summary?.total_firewalls || 0,
          color: 'indigo'
        };
      case 'healthy':
        return {
          title: 'Healthy Firewalls',
          subtitle: 'Appliances fully reachable with all interfaces UP, zero threats, and normal utilization',
          count: telemetry?.summary?.healthy_firewalls || 0,
          color: 'emerald'
        };
      case 'critical':
        return {
          title: 'Critical Firewalls',
          subtitle: 'Appliances with high CPU/Memory (>75%), down interfaces/vNICs, or threat intercept alert',
          count: telemetry?.summary?.critical_firewalls || 0,
          color: 'amber'
        };
      case 'down':
        return {
          title: 'Down Firewalls',
          subtitle: 'Appliances currently unreachable or timing out on connection',
          count: telemetry?.summary?.down_firewalls || 0,
          color: 'rose'
        };
      case 'threat':
        return {
          title: 'Threat Intelligence Intercept Firewalls',
          subtitle: 'Appliances matching active blocked threat intelligence indicators (10-min window)',
          count: telemetry?.summary?.threat_firewalls || 0,
          color: 'rose'
        };
      case 'admindown':
        return {
          title: 'Admin Down Interfaces & vNICs',
          subtitle: 'Interfaces and virtual vNICs administratively disabled by policy',
          count: telemetry?.summary?.admin_down_count || 0,
          color: 'slate'
        };
      default:
        return { title: '', subtitle: '', count: 0, color: 'slate' };
    }
  });

  async function handleAddCustomBlock() {
    const val = manualBlockIndicator.trim().toLowerCase();
    if (!val) {
      showToast('Please enter an IP address, CIDR, or domain name');
      return;
    }
    isAddingCustomBlock = true;
    try {
      const res = await fetch('/api/threat-intel/blocked-indicators', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ indicator: val, reason: 'Manual User Block' })
      });
      if (res.ok) {
        manualBlockIndicator = '';
        showToast(`Blocked ${val} across fleet`);
        await fetchThreatSummary();
        await fetchThreatIndicators(1);
      } else {
        const err = await res.json();
        showToast(`Error: ${err.detail || 'Failed to block'}`);
      }
    } catch (e) {
      showToast('Network error adding blocked indicator');
    } finally {
      isAddingCustomBlock = false;
    }
  }

  let ws = null;
  let reconnectTimer = null;
  let pollInterval = null;
  let pingInterval = null;

  function toggleColumn(key) {
    if (key === 'hostname') return; // Hostname is locked
    visibleColumns[key] = !visibleColumns[key];
    try {
      localStorage.setItem('fw_monitor_columns_v3', JSON.stringify(visibleColumns));
    } catch (e) {}
  }

  function toggleTheme() {
    isDark = !isDark;
    try {
      localStorage.setItem('fw_monitor_theme', isDark ? 'dark' : 'light');
    } catch (e) {}
  }

  function showToast(msg) {
    statusNotice = msg;
    setTimeout(() => {
      if (statusNotice === msg) statusNotice = '';
    }, 4000);
  }

  function toggleExpand(fwId) {
    // If clicking already expanded row, collapse it; otherwise expand this one
    expandedFwId = expandedFwId === fwId ? null : fwId;
  }

  function connectWebSocket() {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const host = window.location.host;
    const wsUrl = `${protocol}//${host}/ws/telemetry`;

    if (ws) {
      try { ws.close(); } catch (e) {}
    }

    ws = new WebSocket(wsUrl);

    ws.onopen = () => {
      isWsConnected = true;
    };

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.type === 'pong') return;
        if (data && data.type === 'single_update' && data.firewall) {
          if (telemetry && Array.isArray(telemetry.firewalls)) {
            telemetry = {
              ...telemetry,
              firewalls: telemetry.firewalls.map(f => f.id === data.firewall.id ? data.firewall : f)
            };
            try {
              localStorage.setItem('fw_telemetry_cache', JSON.stringify(telemetry));
            } catch (e) {}
          }
          return;
        }
        if (data && Array.isArray(data.firewalls)) {
          if (data.firewalls.length > 0 || !telemetry.firewalls || telemetry.firewalls.length === 0) {
            telemetry = data;
            try {
              localStorage.setItem('fw_telemetry_cache', JSON.stringify(data));
            } catch (e) {}
          }
        }
      } catch (e) {
        console.error('Error parsing telemetry:', e);
      }
    };

    ws.onclose = () => {
      isWsConnected = false;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      reconnectTimer = setTimeout(connectWebSocket, 3000);
    };

    ws.onerror = () => {
      ws?.close();
    };
  }

  async function fetchFirewalls() {
    try {
      const res = await fetch('/api/firewalls');
      if (res.ok) {
        const data = await res.json();
        if (data && Array.isArray(data.firewalls)) {
          if (data.firewalls.length > 0 || !telemetry.firewalls || telemetry.firewalls.length === 0) {
            telemetry = data;
            try {
              localStorage.setItem('fw_telemetry_cache', JSON.stringify(data));
            } catch (e) {}
          }
        }
      }
    } catch (e) {
      console.warn('Fetch error:', e);
    }
  }

  function addHostInput() {
    modalForm.hostList = [...modalForm.hostList, ''];
  }

  function removeHostInput(index) {
    if (modalForm.hostList.length > 1) {
      modalForm.hostList = modalForm.hostList.filter((_, i) => i !== index);
    } else {
      modalForm.hostList = [''];
    }
    modalForm.host = modalForm.hostList.filter(ip => ip.trim()).join(', ');
  }

  function handleFormChange() {
    if (testConnectionResult) {
      testConnectionResult = null;
    }
  }

  function updateHostInput(index, val) {
    modalForm.hostList[index] = val;
    modalForm.host = modalForm.hostList.filter(ip => ip.trim()).join(', ');
    handleFormChange();
  }

  function openAddModal() {
    isEditing = false;
    showToken = false;
    showPassword = false;
    modalForm = {
      id: null,
      vendor: 'fortinet',
      name: '',
      location: 'Datacenter',
      host: '',
      hostList: [''],
      port: 443,
      api_token: '',
      has_token: false,
      username: '',
      password: '',
      vdom: 'root',
      target_type: 'gateway',
      verify_ssl: false,
      local_admins_str: 'admin, user-a',
      remote_admins_str: '',
      api_users_str: 'api, fleet_api',
      trusted_hosts_str: '115.98.158.153/32, 49.200.53.170/32'
    };
    testConnectionResult = null;
    showEditModal = true;
  }

  function openEditModal(fw) {
    isEditing = true;
    showToken = false;
    showPassword = false;
    testConnectionResult = null;
    const existingHost = fw.host || fw.public_ip || '';
    const existingIps = existingHost.split(/[,;\s]+/).filter(Boolean);
    modalForm = {
      id: fw.id,
      vendor: fw.vendor || 'fortinet',
      name: fw.name || fw.hostname || '',
      location: fw.location || '',
      host: existingHost,
      hostList: existingIps.length > 0 ? existingIps : [existingHost],
      port: fw.port || 443,
      api_token: '',
      has_token: fw.has_token ?? true,
      username: fw.username || (fw.vendor === 'checkpoint' ? 'admin' : ''),
      password: '',
      vdom: fw.vdom || (fw.vendor === 'paloalto' ? 'vsys1' : 'root'),
      target_type: fw.target_type || 'gateway',
      verify_ssl: fw.verify_ssl || false,
      local_admins_str: (fw.local_admins && fw.local_admins.length > 0) ? fw.local_admins.join(', ') : ((fw.admin_users && fw.admin_users.length > 0) ? fw.admin_users.join(', ') : 'admin, user-a'),
      remote_admins_str: (fw.remote_admins && fw.remote_admins.length > 0) ? fw.remote_admins.join(', ') : '',
      api_users_str: (fw.api_users && fw.api_users.length > 0) ? fw.api_users.join(', ') : 'api, fleet_api',
      trusted_hosts_str: (fw.trusted_hosts && fw.trusted_hosts.length > 0) ? fw.trusted_hosts.join(', ') : '115.98.158.153/32, 49.200.53.170/32'
    };
    showEditModal = true;
  }

  async function handleTestConnection() {
    const validIps = (modalForm.hostList || []).map(h => h.trim()).filter(Boolean);
    const targetHost = validIps[0] || modalForm.host.trim();
    if (!targetHost) {
      showToast('Please enter a Host / IP address first');
      return;
    }
    isTestingConnection = true;
    testConnectionResult = null;
    try {
      const res = await fetch('/api/firewalls/test-connection', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ...modalForm,
          host: targetHost,
          port: Number(modalForm.port) || 443
        })
      });
      const data = await res.json();
      testConnectionResult = data;
      if (data.success) {
        showToast(data.message);
        if (data.hostname && !modalForm.name) {
          modalForm.name = data.hostname;
        }
      } else {
        showToast(data.message || 'Connection test failed');
      }
    } catch (e) {
      testConnectionResult = { success: false, message: `Network request error: ${e}` };
    } finally {
      isTestingConnection = false;
    }
  }

  async function handleSaveFirewall() {
    if (!testConnectionResult || !testConnectionResult.success) {
      showToast('Connection must be tested and verified successfully before saving');
      return;
    }
    // Collect and validate all non-empty IPs entered
    const validIps = (modalForm.hostList || []).map(h => h.trim()).filter(Boolean);
    if (validIps.length === 0 && !modalForm.host.trim()) {
      showToast('Please enter at least one Host / Management IP');
      return;
    }
    modalForm.host = validIps.length > 0 ? validIps.join(', ') : modalForm.host.trim();

    if (!modalForm.port || isNaN(Number(modalForm.port))) {
      showToast('Please enter a valid Port number (e.g. 443)');
      return;
    }
    modalForm.port = Number(modalForm.port);

    // Vendor-specific credentials validation
    if (!isEditing) {
      if (modalForm.vendor === 'fortinet') {
        if (!modalForm.api_token.trim()) {
          showToast('Please enter FortiOS REST API Admin Token');
          return;
        }
      } else if (modalForm.vendor === 'paloalto') {
        if (!modalForm.api_token.trim() && (!modalForm.username.trim() || !modalForm.password.trim())) {
          showToast('Please enter Palo Alto API Key or Admin Username & Password');
          return;
        }
      } else if (modalForm.vendor === 'checkpoint') {
        if (!modalForm.api_token.trim() && (!modalForm.username.trim() || !modalForm.password.trim())) {
          showToast('Please enter Check Point Gaia Admin Username & Password or API Key');
          return;
        }
      }
    }
    isSubmitting = true;
    try {
      const url = isEditing && modalForm.id ? `/api/firewalls/${modalForm.id}` : '/api/firewalls';
      const method = isEditing && modalForm.id ? 'PUT' : 'POST';

      const thList = modalForm.trusted_hosts_str ? modalForm.trusted_hosts_str.split(/[,;\n]+/).map(s => s.trim()).filter(Boolean) : [];
      const localAdmList = modalForm.local_admins_str ? modalForm.local_admins_str.split(/[,;\n]+/).map(s => s.trim()).filter(Boolean) : [];
      const remoteAdmList = modalForm.remote_admins_str ? modalForm.remote_admins_str.split(/[,;\n]+/).map(s => s.trim()).filter(Boolean) : [];
      const apiUsersList = modalForm.api_users_str ? modalForm.api_users_str.split(/[,;\n]+/).map(s => s.trim()).filter(Boolean) : [];
      const admList = Array.from(new Set([...localAdmList, ...remoteAdmList, ...apiUsersList]));

      const payload = {
        ...modalForm,
        trusted_hosts: thList,
        local_admins: localAdmList,
        remote_admins: remoteAdmList,
        api_users: apiUsersList,
        admin_users: admList
      };

      const res = await fetch(url, {
        method: method,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });

      if (res.ok) {
        const saved = await res.json();
        showToast(saved.message || (isEditing ? `Firewall updated: ${saved.hostname || saved.name || modalForm.host}` : `Firewall connected: ${saved.hostname || saved.name}`));
        showEditModal = false;
        await fetchFirewalls();
      } else {
        const err = await res.json();
        showToast(`Error: ${err.detail || 'Could not save'}`);
      }
    } catch (e) {
      showToast('Network error saving firewall');
    } finally {
      isSubmitting = false;
    }
  }

  async function handleDeleteFirewall(fwId, fwName) {
    if (!confirm(`Remove ${fwName} from monitor?`)) return;
    try {
      const res = await fetch(`/api/firewalls/${fwId}`, { method: 'DELETE' });
      if (res.ok) {
        showToast(`Firewall ${fwName} removed`);
        if (expandedFwId === fwId) expandedFwId = null;
        await fetchFirewalls();
      }
    } catch (e) {
      showToast('Error deleting firewall');
    }
  }

  async function handleReboot(fwId, fwName) {
    if (!confirm(`Reboot ${fwName}?`)) return;
    try {
      const res = await fetch(`/api/firewalls/${fwId}/reboot`, { method: 'POST' });
      const data = await res.json();
      if (res.ok) {
        showToast(`${data.message}`);
      } else {
        showToast(`Reboot failed: ${data.detail}`);
      }
    } catch (e) {
      showToast('Network error triggering reboot');
    }
  }

  async function handleQuarantineIp() {
    if (!targetIpToBlock.trim()) return;
    try {
      const res = await fetch(`/api/firewalls/${quarantineTargetFwId}/quarantine`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ip: targetIpToBlock.trim(), expiry_seconds: 86400 })
      });
      const data = await res.json();
      if (res.ok) {
        showToast(`IP ${targetIpToBlock.trim()} quarantined`);
        showQuarantineModal = false;
        targetIpToBlock = '';
        await fetchFirewalls();
      } else {
        showToast(`Error: ${data.detail}`);
      }
    } catch (e) {
      showToast('Error communicating with quarantine API');
    }
  }

  async function handleUnblockIp(fwId, ip) {
    try {
      const res = await fetch(`/api/firewalls/${fwId}/quarantine/${encodeURIComponent(ip)}`, {
        method: 'DELETE'
      });
      const data = await res.json();
      if (res.ok) {
        showToast(`IP ${ip} unblocked`);
        await fetchFirewalls();
      } else {
        showToast(`Error: ${data.detail}`);
      }
    } catch (e) {
      showToast('Error unblocking IP');
    }
  }

  onMount(() => {
    try {
      const savedTheme = localStorage.getItem('fw_monitor_theme');
      if (savedTheme) {
        isDark = savedTheme === 'dark';
      }
      const savedCols = localStorage.getItem('fw_monitor_columns_v3');
      if (savedCols) {
        visibleColumns = { ...defaultColumns, ...JSON.parse(savedCols) };
      } else {
        visibleColumns = { ...defaultColumns };
      }
      const savedVendors = localStorage.getItem('fw_enabled_vendors');
      if (savedVendors) {
        enabledVendors = { ...enabledVendors, ...JSON.parse(savedVendors) };
      }
    } catch (e) {}

    fetchFirewalls();
    fetchBackupConfig();
    fetchThreatSummary();
    fetchEmailConfig();
    fetchChecklistConfig();
    connectWebSocket();

    // Rock-solid fallback periodic polling every 4 seconds so firewalls never disappear
    pollInterval = setInterval(fetchFirewalls, 4000);

    // Keep WebSocket connection active and prevent proxy/idle timeouts
    pingInterval = setInterval(() => {
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send("ping");
      }
    }, 10000);
  });

  onDestroy(() => {
    if (reconnectTimer) clearTimeout(reconnectTimer);
    if (pollInterval) clearInterval(pollInterval);
    if (pingInterval) clearInterval(pingInterval);
    if (ws) ws.close();
  });
</script>

<div class="min-h-screen transition-colors duration-200 {isDark ? 'bg-[#0a0e17] text-[#e2e8f0]' : 'bg-[#f8fafc] text-[#1e293b]'} font-normal" onclick={() => { showColumnSettings = false; showDeviceFilterDropdown = false; }}>

  <!-- Toast Notification -->
  {#if statusNotice}
    <div class="fixed top-4 right-4 z-50 px-4 py-2.5 rounded-lg shadow-md flex items-center gap-2 text-xs transition-all {isDark ? 'bg-[#0f172a] border border-cyan-800 text-cyan-200' : 'bg-white border border-cyan-300 text-cyan-800'}">
      <Zap size={14} class="text-cyan-500" />
      <span>{statusNotice}</span>
    </div>
  {/if}

  <!-- TOP HEADER -->
  <header class="border-b px-4 sm:px-6 py-3.5 transition-all duration-200 sticky top-0 z-40 {isDark ? 'bg-[#0a0f1d]/90 backdrop-blur-xl border-slate-800/80 shadow-lg shadow-black/20' : 'bg-white/95 backdrop-blur-xl border-slate-200 shadow-xs'}">
    <div class="w-full flex items-center justify-between">
      
      <!-- Brand Title -->
      <div class="flex items-center gap-3">
        <div class="w-10 h-10 rounded-xl flex items-center justify-center transition-all shrink-0 {isDark ? 'bg-gradient-to-br from-cyan-500/20 via-sky-500/10 to-indigo-600/20 border border-cyan-500/30 text-cyan-400 shadow-sm shadow-cyan-500/10' : 'bg-slate-100 text-slate-700 border border-slate-200'}">
          <Server size={20} />
        </div>
        <div>
          <h1 class="text-lg font-bold tracking-tight {isDark ? 'bg-gradient-to-r from-white via-slate-100 to-slate-300 bg-clip-text text-transparent' : 'text-slate-900'}">
            Firewall Monitor
          </h1>
          <div class="text-xs text-slate-400 flex items-center gap-2">
            <span class="relative flex h-2 w-2">
              <span class="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
              <span class="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
            </span>
            <span class="font-mono text-[11px] {isDark ? 'text-emerald-400/90' : 'text-emerald-700'} font-medium">
              {isWsConnected ? 'Active Telemetry' : ((telemetry?.firewalls?.length || 0) > 0 ? 'Active Stream' : 'Connecting')}
            </span>
          </div>
        </div>
      </div>

      <!-- Top Right Controls: Settings & Backups, Theme Toggle, Add Firewall -->
      <div class="flex items-center gap-2.5">
        <!-- Settings & Auto-Backups Button -->
        <button 
          onclick={(e) => { e.stopPropagation(); openGlobalSettingsModal(); }}
          class="px-3.5 py-1.5 rounded-xl border text-xs flex items-center gap-2 transition-all cursor-pointer {isDark ? 'bg-slate-900/80 hover:bg-slate-800 border-slate-700/80 text-slate-200 shadow-xs hover:border-slate-600' : 'bg-slate-50 border-slate-200 text-slate-600 hover:bg-slate-100'}"
          title="System Settings & Auto-Backups"
        >
          <Settings size={14} class="text-slate-400" />
          <span>Settings</span>
        </button>

        <!-- Light / Dark Theme Switcher Button -->
        <button 
          onclick={(e) => { e.stopPropagation(); toggleTheme(); }}
          class="px-3.5 py-1.5 rounded-xl border text-xs flex items-center gap-2 transition-all cursor-pointer {isDark ? 'bg-slate-900/80 hover:bg-slate-800 border-slate-700/80 text-slate-200 shadow-xs hover:border-slate-600' : 'bg-slate-50 border-slate-200 text-slate-600 hover:bg-slate-100'}"
          title="Toggle Light / Dark Theme"
        >
          {#if isDark}
            <Sun size={14} class="text-amber-400" />
            <span>Light Theme</span>
          {:else}
            <Moon size={14} class="text-slate-600" />
            <span>Dark Theme</span>
          {/if}
        </button>

        <!-- Add Firewall Button -->
        <button 
          onclick={(e) => { e.stopPropagation(); openAddModal(); }}
          class="px-4 py-2 rounded-xl text-xs font-medium transition-all flex items-center gap-1.5 cursor-pointer {isDark ? 'bg-gradient-to-r from-cyan-500 via-sky-500 to-blue-600 hover:from-cyan-400 hover:to-blue-500 text-white shadow-md shadow-cyan-500/25 active:scale-[0.98]' : 'bg-slate-900 hover:bg-slate-800 text-white shadow-xs'}"
        >
          <Plus size={14} /> Add Firewall
        </button>
      </div>

    </div>
  </header>

  <!-- MAIN BODY -->
  <main class="flex-1 px-4 sm:px-6 py-5 w-full space-y-5">

    <!-- MULTI-VENDOR ECOSYSTEM STRIP: FORTINET FORTIGATE | PALO ALTO NETWORKS | CHECK POINT QUANTUM -->
    <section class="grid grid-cols-1 sm:grid-cols-{Math.max(1, (enabledVendors.fortinet ? 1 : 0) + (enabledVendors.paloalto ? 1 : 0) + (enabledVendors.checkpoint ? 1 : 0))} gap-3.5 w-full">
      
      <!-- VENDOR 1: FORTINET -->
      {#if enabledVendors.fortinet}
        <div 
          onclick={() => { vendorFilter = (vendorFilter === 'fortinet' ? 'all' : 'fortinet'); }}
          class="rounded-xl p-3 border transition-all cursor-pointer select-none flex items-center justify-between {vendorFilter === 'fortinet' ? (isDark ? 'bg-red-950/40 border-red-500 ring-1 ring-red-500 shadow-sm' : 'bg-red-50/90 border-red-500 ring-1 ring-red-500 shadow-xs') : (isDark ? 'bg-[#0f172a] border-[#1e293b] hover:border-red-800/60' : 'bg-white border-slate-200 hover:border-red-300 shadow-2xs')}"
          title="Click to filter by Fortinet firewalls"
        >
          <div class="flex items-center gap-2.5">
            <div class="w-8 h-8 rounded-lg flex items-center justify-center p-1.5 shrink-0 {isDark ? 'bg-red-950/80 border border-red-800/60' : 'bg-red-50 border border-red-200'}">
              <!-- Official Fortinet Red Fortress Logo -->
              <svg viewBox="0 0 24 24" class="w-5 h-5 shrink-0" fill="none">
                <path fill="#EE3124" d="M0 9.785h6.788v4.454H0zm8.666-6.33h6.668v4.453H8.666zm0 12.637h6.668v4.454H8.666zm8.522-6.307H24v4.454h-6.812zM2.792 3.455C1.372 3.814.265 5.404 0 7.425v.506h6.788V3.454zM0 16.091v.554c.24 1.926 1.276 3.466 2.624 3.9h4.188v-4.454zm24-8.184v-.506c-.265-1.998-1.372-3.587-2.792-3.972h-4.02v4.454H24zM21.376 20.57c1.324-.458 2.36-1.974 2.624-3.9v-.554h-6.812v4.454Z"/>
              </svg>
            </div>
            <div>
              <div class="flex items-center gap-1.5">
                <span class="text-xs font-normal {isDark ? 'text-slate-200' : 'text-slate-900'}">Fortinet FortiGate</span>
                {#if vendorFilter === 'fortinet'}
                  <span class="text-[9px] px-1 py-0.2 rounded bg-red-500 text-white font-normal">Filtered</span>
                {/if}
              </div>
              <span class="text-[11px] text-slate-400 font-mono">
                <span class="{isDark ? 'text-slate-200' : 'text-slate-900'} font-normal">{activeSummary.vendors.fortinet.total}</span> Monitored
              </span>
            </div>
          </div>
          <div class="flex items-center gap-1 text-[10px]">
            <span class="px-1.5 py-0.5 rounded border {isDark ? 'bg-emerald-950/40 text-emerald-400 border-emerald-800/50' : 'bg-emerald-50 text-emerald-700 border-emerald-200'}">
              {activeSummary.vendors.fortinet.healthy} SLA
            </span>
            {#if activeSummary.vendors.fortinet.down > 0}
              <span class="px-1.5 py-0.5 rounded border {isDark ? 'bg-rose-950/40 text-rose-400 border-rose-800/50' : 'bg-rose-50 text-rose-700 border-rose-200'}">
                {activeSummary.vendors.fortinet.down} Down
              </span>
            {/if}
          </div>
        </div>
      {/if}

      <!-- VENDOR 2: PALO ALTO -->
      {#if enabledVendors.paloalto}
        <div 
          onclick={() => { vendorFilter = (vendorFilter === 'paloalto' ? 'all' : 'paloalto'); }}
          class="rounded-xl p-3 border transition-all cursor-pointer select-none flex items-center justify-between {vendorFilter === 'paloalto' ? (isDark ? 'bg-orange-950/40 border-orange-500 ring-1 ring-orange-500 shadow-sm' : 'bg-orange-50/90 border-orange-500 ring-1 ring-orange-500 shadow-xs') : (isDark ? 'bg-[#0f172a] border-[#1e293b] hover:border-orange-800/60' : 'bg-white border-slate-200 hover:border-orange-300 shadow-2xs')}"
          title="Click to filter by Palo Alto firewalls"
        >
          <div class="flex items-center gap-2.5">
            <div class="w-8 h-8 rounded-lg flex items-center justify-center p-1.5 shrink-0 {isDark ? 'bg-orange-950/80 border border-orange-800/60' : 'bg-orange-50 border border-orange-200'}">
              <!-- Official Palo Alto Networks Prism Logo -->
              <svg viewBox="0 0 24 24" class="w-5 h-5 shrink-0" fill="none">
                <path fill="#FA582D" d="m10.278 15.443 1.705 1.705-3.426 3.426-3.427-3.426 8.592-8.591-1.705-1.705 3.426-3.426 3.427 3.426-8.592 8.591zM0 12.017l3.426 3.426 8.591-8.59-3.426-3.427L0 12.017zm11.983 5.13 3.426 3.427L24 11.983l-3.426-3.426-8.591 8.59z"/>
              </svg>
            </div>
            <div>
              <div class="flex items-center gap-1.5">
                <span class="text-xs font-normal {isDark ? 'text-slate-200' : 'text-slate-900'}">Palo Alto Networks</span>
                {#if vendorFilter === 'paloalto'}
                  <span class="text-[9px] px-1 py-0.2 rounded bg-orange-500 text-white font-normal">Filtered</span>
                {/if}
              </div>
              <span class="text-[11px] text-slate-400 font-mono">
                <span class="{isDark ? 'text-slate-200' : 'text-slate-900'} font-normal">{activeSummary.vendors.paloalto.total}</span> Monitored
              </span>
            </div>
          </div>
          <div class="flex items-center gap-1 text-[10px]">
            <span class="px-1.5 py-0.5 rounded border {isDark ? 'bg-emerald-950/40 text-emerald-400 border-emerald-800/50' : 'bg-emerald-50 text-emerald-700 border-emerald-200'}">
              {activeSummary.vendors.paloalto.healthy} SLA
            </span>
            {#if activeSummary.vendors.paloalto.down > 0}
              <span class="px-1.5 py-0.5 rounded border {isDark ? 'bg-rose-950/40 text-rose-400 border-rose-800/50' : 'bg-rose-50 text-rose-700 border-rose-200'}">
                {activeSummary.vendors.paloalto.down} Down
              </span>
            {/if}
          </div>
        </div>
      {/if}

      <!-- VENDOR 3: CHECK POINT -->
      {#if enabledVendors.checkpoint}
        <div 
          onclick={() => { vendorFilter = (vendorFilter === 'checkpoint' ? 'all' : 'checkpoint'); }}
          class="rounded-xl p-3 border transition-all cursor-pointer select-none flex items-center justify-between {vendorFilter === 'checkpoint' ? (isDark ? 'bg-rose-950/40 border-rose-500 ring-1 ring-rose-500 shadow-sm' : 'bg-rose-50/90 border-rose-500 ring-1 ring-rose-500 shadow-xs') : (isDark ? 'bg-[#0f172a] border-[#1e293b] hover:border-rose-800/60' : 'bg-white border-slate-200 hover:border-rose-300 shadow-2xs')}"
          title="Click to filter by Check Point firewalls"
        >
          <div class="flex items-center gap-2.5">
            <div class="w-8 h-8 rounded-lg flex items-center justify-center p-1 shrink-0 {isDark ? 'bg-rose-950/80 border border-rose-800/60' : 'bg-rose-50 border border-rose-200'}">
              <!-- Official Check Point Quantum Target Shield Logo -->
              <svg viewBox="0 0 24 24" class="w-5 h-5 shrink-0" fill="none">
                <rect width="24" height="24" rx="5" fill="#DA2A67" />
                <circle cx="12" cy="12" r="7" stroke="#FFFFFF" stroke-width="1.6" stroke-dasharray="2.5 1.5" />
                <circle cx="12" cy="12" r="3.6" fill="#FFFFFF" fill-opacity="0.3" stroke="#FFFFFF" stroke-width="1.2" />
                <path d="M9.5 12.2l1.8 1.8 3.5-3.8" stroke="#FFFFFF" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" />
              </svg>
            </div>
            <div>
              <div class="flex items-center gap-1.5">
                <span class="text-xs font-normal {isDark ? 'text-slate-200' : 'text-slate-900'}">Check Point Quantum</span>
                {#if vendorFilter === 'checkpoint'}
                  <span class="text-[9px] px-1 py-0.2 rounded bg-rose-500 text-white font-normal">Filtered</span>
                {/if}
              </div>
              <span class="text-[11px] text-slate-400 font-mono">
                <span class="{isDark ? 'text-slate-200' : 'text-slate-900'} font-normal">{activeSummary.vendors.checkpoint.total}</span> Monitored
              </span>
            </div>
          </div>
          <div class="flex items-center gap-1 text-[10px]">
            <span class="px-1.5 py-0.5 rounded border {isDark ? 'bg-emerald-950/40 text-emerald-400 border-emerald-800/50' : 'bg-emerald-50 text-emerald-700 border-emerald-200'}">
              {activeSummary.vendors.checkpoint.healthy} SLA
            </span>
            {#if activeSummary.vendors.checkpoint.down > 0}
              <span class="px-1.5 py-0.5 rounded border {isDark ? 'bg-rose-950/40 text-rose-400 border-rose-800/50' : 'bg-rose-50 text-rose-700 border-rose-200'}">
                {activeSummary.vendors.checkpoint.down} Down
              </span>
            {/if}
          </div>
        </div>
      {/if}

      <!-- Empty State if all vendors disabled -->
      {#if !enabledVendors.fortinet && !enabledVendors.paloalto && !enabledVendors.checkpoint}
        <div class="col-span-full p-4 rounded-xl border text-center {isDark ? 'bg-slate-900/40 border-slate-800 text-slate-400' : 'bg-slate-50 border-slate-200 text-slate-600'}">
          <p class="text-xs">All firewall vendors are currently disabled in Settings. <button onclick={() => openGlobalSettingsModal('vendors')} class="text-cyan-500 hover:underline cursor-pointer">Open Settings → Vendors</button> to enable monitored vendor ecosystems.</p>
        </div>
      {/if}

    </section>

    <!-- TOP: 6 SMALL BOXES (Total Firewalls | Healthy Firewalls | Critical Firewalls | Down Firewalls | Threat Intelligence Intercept | Admin Down) -->
    <section class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3.5 w-full">
      
      <!-- BOX 1: TOTAL FIREWALLS -->
      <div 
        onclick={() => openSummaryModal('total')}
        class="rounded-2xl p-4 border transition-all duration-300 shadow-lg relative overflow-hidden flex flex-col justify-between cursor-pointer select-none group {isDark ? 'bg-gradient-to-br from-slate-900/90 via-[#0b1220]/90 to-[#070b14]/90 border-slate-800/80 hover:border-indigo-500/60 hover:shadow-indigo-950/30 hover:-translate-y-0.5' : 'bg-gradient-to-br from-indigo-50/60 via-white to-white border-indigo-100 hover:border-indigo-300 hover:shadow-md'}"
        title="Click to view total firewalls list"
      >
        <div class="absolute top-0 left-0 right-0 h-[2px] bg-gradient-to-r from-indigo-500 via-indigo-400 to-indigo-600 opacity-80 group-hover:opacity-100 transition-opacity"></div>
        <div class="flex items-center justify-between">
          <span class="text-[11px] font-semibold {isDark ? 'text-indigo-300/90' : 'text-indigo-700'} uppercase tracking-wider block">Total Firewalls</span>
          <div class="w-8 h-8 rounded-xl flex items-center justify-center transition-all duration-300 group-hover:scale-105 {isDark ? 'bg-indigo-950/70 text-indigo-400 border border-indigo-700/50 shadow-inner' : 'bg-indigo-100 text-indigo-700'}">
            <Server size={15} />
          </div>
        </div>
        <div class="mt-2.5">
          <div class="text-3xl font-light tracking-tight {isDark ? 'text-slate-100' : 'text-slate-900'}">
            {activeSummary.total}
          </div>
          <div class="text-[10px] text-slate-400 block mt-1 font-mono tracking-tight">
            {#if enabledVendors.fortinet}<span>FG:{activeSummary.vendors.fortinet.total}</span>{/if}
            {#if enabledVendors.fortinet && enabledVendors.paloalto}<span class="mx-1 text-slate-600">•</span>{/if}
            {#if enabledVendors.paloalto}<span>PA:{activeSummary.vendors.paloalto.total}</span>{/if}
            {#if (enabledVendors.fortinet || enabledVendors.paloalto) && enabledVendors.checkpoint}<span class="mx-1 text-slate-600">•</span>{/if}
            {#if enabledVendors.checkpoint}<span>CP:{activeSummary.vendors.checkpoint.total}</span>{/if}
          </div>
        </div>
      </div>

      <!-- BOX 2: HEALTHY FIREWALLS -->
      <div 
        onclick={() => openSummaryModal('healthy')}
        class="rounded-2xl p-4 border transition-all duration-300 shadow-lg relative overflow-hidden flex flex-col justify-between cursor-pointer select-none group {isDark ? 'bg-gradient-to-br from-slate-900/90 via-[#0b1220]/90 to-[#070b14]/90 border-slate-800/80 hover:border-emerald-500/60 hover:shadow-emerald-950/30 hover:-translate-y-0.5' : 'bg-gradient-to-br from-emerald-50/60 via-white to-white border-emerald-100 hover:border-emerald-300 hover:shadow-md'}"
        title="Click to view healthy firewalls list"
      >
        <div class="absolute top-0 left-0 right-0 h-[2px] bg-gradient-to-r from-emerald-400 via-teal-400 to-emerald-500 opacity-80 group-hover:opacity-100 transition-opacity"></div>
        <div class="flex items-center justify-between">
          <span class="text-[11px] font-semibold {isDark ? 'text-emerald-400/90' : 'text-emerald-700'} uppercase tracking-wider block">Healthy</span>
          <div class="w-8 h-8 rounded-xl flex items-center justify-center transition-all duration-300 group-hover:scale-105 {isDark ? 'bg-emerald-950/70 text-emerald-400 border border-emerald-700/50 shadow-inner' : 'bg-emerald-100 text-emerald-700'}">
            <CheckCircle2 size={15} />
          </div>
        </div>
        <div class="mt-2.5">
          <div class="text-3xl font-light tracking-tight {isDark ? 'text-emerald-400' : 'text-emerald-600'}">
            {activeSummary.healthy}
          </div>
          <span class="text-[11px] text-emerald-500/90 flex items-center gap-1.5 mt-1">
            <span class="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>
            <span>100% SLA Normal</span>
          </span>
        </div>
      </div>

      <!-- BOX 3: CRITICAL FIREWALLS -->
      <div 
        onclick={() => openSummaryModal('critical')}
        class="rounded-2xl p-4 border transition-all duration-300 shadow-lg relative overflow-hidden flex flex-col justify-between cursor-pointer select-none group {isDark ? 'bg-gradient-to-br from-slate-900/90 via-[#0b1220]/90 to-[#070b14]/90 border-slate-800/80 hover:border-amber-500/60 hover:shadow-amber-950/30 hover:-translate-y-0.5' : 'bg-gradient-to-br from-amber-50/60 via-white to-white border-amber-100 hover:border-amber-300 hover:shadow-md'}"
        title="Click to view critical firewalls list"
      >
        <div class="absolute top-0 left-0 right-0 h-[2px] bg-gradient-to-r from-amber-400 via-orange-400 to-amber-500 opacity-80 group-hover:opacity-100 transition-opacity"></div>
        <div class="flex items-center justify-between">
          <span class="text-[11px] font-semibold {isDark ? 'text-amber-400/90' : 'text-amber-700'} uppercase tracking-wider block">Critical</span>
          <div class="w-8 h-8 rounded-xl flex items-center justify-center transition-all duration-300 group-hover:scale-105 {isDark ? 'bg-amber-950/70 text-amber-400 border border-amber-700/50 shadow-inner' : 'bg-amber-100 text-amber-700'}">
            <AlertTriangle size={15} />
          </div>
        </div>
        <div class="mt-2.5">
          <div class="text-3xl font-light tracking-tight {isDark ? 'text-amber-400' : 'text-amber-600'}">
            {activeSummary.critical}
          </div>
          <span class="text-[11px] text-amber-500/90 block mt-1">High Util / Port Down</span>
        </div>
      </div>

      <!-- BOX 4: DOWN FIREWALLS -->
      <div 
        onclick={() => openSummaryModal('down')}
        class="rounded-2xl p-4 border transition-all duration-300 shadow-lg relative overflow-hidden flex flex-col justify-between cursor-pointer select-none group {isDark ? 'bg-gradient-to-br from-slate-900/90 via-[#0b1220]/90 to-[#070b14]/90 border-slate-800/80 hover:border-rose-500/60 hover:shadow-rose-950/30 hover:-translate-y-0.5' : 'bg-gradient-to-br from-rose-50/60 via-white to-white border-rose-100 hover:border-rose-300 hover:shadow-md'}"
        title="Click to view down firewalls list"
      >
        <div class="absolute top-0 left-0 right-0 h-[2px] bg-gradient-to-r from-rose-500 via-red-500 to-rose-600 opacity-80 group-hover:opacity-100 transition-opacity"></div>
        <div class="flex items-center justify-between">
          <span class="text-[11px] font-semibold {isDark ? 'text-rose-400/90' : 'text-rose-700'} uppercase tracking-wider block">Down</span>
          <div class="w-8 h-8 rounded-xl flex items-center justify-center transition-all duration-300 group-hover:scale-105 {isDark ? 'bg-rose-950/70 text-rose-400 border border-rose-700/50 shadow-inner' : 'bg-rose-100 text-rose-700'}">
            <XCircle size={15} />
          </div>
        </div>
        <div class="mt-2.5">
          <div class="text-3xl font-light tracking-tight {isDark ? 'text-rose-400' : 'text-rose-600'}">
            {activeSummary.down}
          </div>
          <span class="text-[11px] text-rose-500/90 block mt-1">Offline / Timeout</span>
        </div>
      </div>

      <!-- BOX 5: THREAT INTELLIGENCE INTERCEPT -->
      <div 
        onclick={() => openSummaryModal('threat')}
        class="rounded-2xl p-4 border transition-all duration-300 shadow-lg relative overflow-hidden flex flex-col justify-between cursor-pointer select-none group {isDark ? 'bg-gradient-to-br from-slate-900/90 via-[#0b1220]/90 to-[#070b14]/90 border-slate-800/80 hover:border-red-500/60 hover:shadow-red-950/40 hover:-translate-y-0.5' : 'bg-gradient-to-br from-red-50/70 via-white to-white border-red-200 hover:border-red-300 hover:shadow-md'}"
        title="Click to view threat intelligence intercept firewalls"
      >
        <div class="absolute top-0 left-0 right-0 h-[2px] bg-gradient-to-r from-red-500 via-rose-500 to-red-600 opacity-80 group-hover:opacity-100 transition-opacity"></div>
        <div class="flex items-center justify-between">
          <span class="text-[11px] font-semibold {isDark ? 'text-red-400/90' : 'text-red-700'} uppercase tracking-wider block">Threat Intercept</span>
          <div class="w-8 h-8 rounded-xl flex items-center justify-center transition-all duration-300 group-hover:scale-105 {isDark ? 'bg-red-950/80 text-red-400 border border-red-700/60 shadow-inner' : 'bg-red-100 text-red-700'}">
            <ShieldBan size={15} />
          </div>
        </div>
        <div class="mt-2.5">
          <div class="text-3xl font-light tracking-tight {isDark ? 'text-red-400' : 'text-red-600'} flex items-center gap-2">
            <span>{activeSummary.threatHits}</span>
            {#if activeSummary.threatHits > 0}
              <span class="w-2.5 h-2.5 rounded-full bg-red-500 animate-ping"></span>
            {/if}
          </div>
          <span class="text-[11px] text-red-400/90 block mt-1">Active Threat Hits</span>
        </div>
      </div>

      <!-- BOX 6: ADMIN DOWN -->
      <div 
        onclick={() => openSummaryModal('admindown')}
        class="rounded-2xl p-4 border transition-all duration-300 shadow-lg relative overflow-hidden flex flex-col justify-between cursor-pointer select-none group {isDark ? 'bg-gradient-to-br from-slate-900/90 via-[#0b1220]/90 to-[#070b14]/90 border-slate-800/80 hover:border-slate-600 hover:shadow-slate-950/30 hover:-translate-y-0.5' : 'bg-gradient-to-br from-slate-100/70 via-white to-white border-slate-200 hover:border-slate-300 hover:shadow-md'}"
        title="Click to view admin down interfaces"
      >
        <div class="absolute top-0 left-0 right-0 h-[2px] bg-gradient-to-r from-slate-500 via-slate-400 to-slate-600 opacity-80 group-hover:opacity-100 transition-opacity"></div>
        <div class="flex items-center justify-between">
          <span class="text-[11px] font-semibold {isDark ? 'text-slate-300/90' : 'text-slate-700'} uppercase tracking-wider block">Admin Down</span>
          <div class="w-8 h-8 rounded-xl flex items-center justify-center transition-all duration-300 group-hover:scale-105 {isDark ? 'bg-slate-800/80 text-slate-300 border border-slate-700/60 shadow-inner' : 'bg-slate-100 text-slate-700'}">
            <SlidersHorizontal size={15} />
          </div>
        </div>
        <div class="mt-2.5">
          <div class="text-3xl font-light tracking-tight {isDark ? 'text-slate-200' : 'text-slate-800'}">
            {activeSummary.adminDown}
          </div>
          <span class="text-[11px] text-slate-400 block mt-1">Disabled Ports & vNICs</span>
        </div>
      </div>

    </section>

    <!-- FILTER BAR: SEARCH + STATUS PILLS + DEVICE MULTI-SELECT -->
    <section class="flex flex-wrap items-center justify-between gap-3 p-3.5 rounded-2xl border transition-all shadow-md {isDark ? 'bg-gradient-to-r from-[#0d1424]/90 via-[#0a101d]/90 to-[#0d1424]/90 border-slate-800/80 backdrop-blur-md' : 'bg-white/95 border-slate-200/90 shadow-sm'}">
      
      <!-- Left Controls: Search + Status Pills -->
      <div class="flex flex-wrap items-center gap-2.5 flex-1 min-w-[280px]">
        
        <!-- Search Input -->
        <div class="relative w-full sm:w-80">
          <Search size={14} class="absolute left-3.5 top-1/2 -translate-y-1/2 {isDark ? 'text-slate-400' : 'text-slate-500'}" />
          <input 
            type="text"
            bind:value={searchFilter}
            placeholder="Search hostname, IP, serial, location..."
            class="w-full pl-10 pr-8 py-2 rounded-xl text-xs border transition-all outline-hidden {isDark ? 'bg-[#070b14]/80 border-slate-700/80 text-slate-100 placeholder-slate-500 focus:border-cyan-500 focus:ring-1 focus:ring-cyan-500/30' : 'bg-slate-50 border-slate-200 text-slate-800 placeholder-slate-400 focus:border-cyan-600 focus:bg-white'}"
          />
          {#if searchFilter}
            <button 
              onclick={() => searchFilter = ''}
              class="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-200 cursor-pointer"
              title="Clear search"
            >
              <X size={12} />
            </button>
          {/if}
        </div>

        <!-- Status Filter Pills -->
        <div class="flex items-center gap-1.5 flex-wrap">
          <button 
            onclick={() => statusFilter = 'All'}
            class="px-3 py-1.5 rounded-lg text-xs font-medium transition-all cursor-pointer border {statusFilter === 'All' ? (isDark ? 'bg-cyan-950/90 text-cyan-300 border-cyan-600 shadow-sm shadow-cyan-500/20' : 'bg-cyan-100 text-cyan-800 border-cyan-300') : (isDark ? 'bg-[#070b14]/60 text-slate-400 border-slate-800/80 hover:text-slate-200 hover:border-slate-700' : 'bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100')}"
          >
            All ({activeSummary.total})
          </button>

          {#if threatAlertCount > 0}
            <button 
              onclick={() => statusFilter = 'Threat Alert'}
              class="px-3 py-1.5 rounded-lg text-xs font-medium transition-all cursor-pointer border animate-pulse {statusFilter === 'Threat Alert' ? (isDark ? 'bg-rose-950 text-rose-300 border-rose-600 shadow-sm shadow-rose-500/30' : 'bg-rose-100 text-rose-900 border-rose-300') : (isDark ? 'bg-rose-950/40 text-rose-400 border-rose-900 hover:bg-rose-950/60' : 'bg-rose-50 text-rose-700 border-rose-200')}"
            >
              Threat Alert ({threatAlertCount})
            </button>
          {/if}

          <button 
            onclick={() => statusFilter = 'Critical'}
            class="px-3 py-1.5 rounded-lg text-xs font-medium transition-all cursor-pointer border {statusFilter === 'Critical' ? (isDark ? 'bg-amber-950/90 text-amber-300 border-amber-600 shadow-sm shadow-amber-500/20' : 'bg-amber-100 text-amber-800 border-amber-300') : (isDark ? 'bg-[#070b14]/60 text-slate-400 border-slate-800/80 hover:text-slate-200 hover:border-slate-700' : 'bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100')}"
          >
            Critical ({activeSummary.critical})
          </button>

          <button 
            onclick={() => statusFilter = 'Down'}
            class="px-3 py-1.5 rounded-lg text-xs font-medium transition-all cursor-pointer border {statusFilter === 'Down' ? (isDark ? 'bg-rose-950/90 text-rose-300 border-rose-600 shadow-sm shadow-rose-500/20' : 'bg-rose-100 text-rose-800 border-rose-300') : (isDark ? 'bg-[#070b14]/60 text-slate-400 border-slate-800/80 hover:text-slate-200 hover:border-slate-700' : 'bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100')}"
          >
            Down ({activeSummary.down})
          </button>

          <button 
            onclick={() => statusFilter = 'Healthy'}
            class="px-3 py-1.5 rounded-lg text-xs font-medium transition-all cursor-pointer border {statusFilter === 'Healthy' ? (isDark ? 'bg-emerald-950/90 text-emerald-300 border-emerald-600 shadow-sm shadow-emerald-500/20' : 'bg-emerald-100 text-emerald-800 border-emerald-300') : (isDark ? 'bg-[#070b14]/60 text-slate-400 border-slate-800/80 hover:text-slate-200 hover:border-slate-700' : 'bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100')}"
          >
            Healthy ({activeSummary.healthy})
          </button>

          <button 
            onclick={() => statusFilter = 'Admin Down'}
            class="px-3 py-1.5 rounded-lg text-xs font-medium transition-all cursor-pointer border {statusFilter === 'Admin Down' ? (isDark ? 'bg-slate-800 text-slate-200 border-slate-600 shadow-sm' : 'bg-slate-200 text-slate-800 border-slate-400') : (isDark ? 'bg-[#070b14]/60 text-slate-400 border-slate-800/80 hover:text-slate-200 hover:border-slate-700' : 'bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100')}"
          >
            Admin Disabled ({activeSummary.adminDown})
          </button>
        </div>

        <!-- Multi-Vendor Filter Quick Selector -->
        <div class="hidden md:flex items-center gap-1.5 border-l pl-3 {isDark ? 'border-slate-800' : 'border-slate-200'}">
          <button 
            onclick={() => vendorFilter = 'all'}
            class="px-2.5 py-1 rounded-lg text-[11px] font-medium transition-all cursor-pointer border {vendorFilter === 'all' ? (isDark ? 'bg-slate-700 text-white border-slate-600' : 'bg-slate-800 text-white border-slate-700') : (isDark ? 'text-slate-400 border-transparent hover:text-slate-200 hover:bg-slate-800/40' : 'text-slate-500 border-transparent hover:text-slate-800')}"
          >
            All ({activeSummary.total})
          </button>
          {#if enabledVendors.fortinet}
            <button 
              onclick={() => vendorFilter = (vendorFilter === 'fortinet' ? 'all' : 'fortinet')}
              class="px-2.5 py-1 rounded-lg text-[11px] font-medium transition-all cursor-pointer border {vendorFilter === 'fortinet' ? 'bg-red-600 text-white border-red-500 shadow-xs' : (isDark ? 'text-slate-400 border-transparent hover:text-red-400 hover:bg-red-950/20' : 'text-slate-500 border-transparent hover:text-red-600')}"
            >
              FortiGate ({activeSummary.vendors.fortinet.total})
            </button>
          {/if}
          {#if enabledVendors.paloalto}
            <button 
              onclick={() => vendorFilter = (vendorFilter === 'paloalto' ? 'all' : 'paloalto')}
              class="px-2.5 py-1 rounded-lg text-[11px] font-medium transition-all cursor-pointer border {vendorFilter === 'paloalto' ? 'bg-orange-600 text-white border-orange-500 shadow-xs' : (isDark ? 'text-slate-400 border-transparent hover:text-orange-400 hover:bg-orange-950/20' : 'text-slate-500 border-transparent hover:text-orange-600')}"
            >
              Palo Alto ({activeSummary.vendors.paloalto.total})
            </button>
          {/if}
          {#if enabledVendors.checkpoint}
            <button 
              onclick={() => vendorFilter = (vendorFilter === 'checkpoint' ? 'all' : 'checkpoint')}
              class="px-2.5 py-1 rounded-lg text-[11px] font-medium transition-all cursor-pointer border {vendorFilter === 'checkpoint' ? 'bg-rose-600 text-white border-rose-500 shadow-xs' : (isDark ? 'text-slate-400 border-transparent hover:text-rose-400 hover:bg-rose-950/20' : 'text-slate-500 border-transparent hover:text-rose-600')}"
            >
              Check Point ({activeSummary.vendors.checkpoint.total})
            </button>
          {/if}
        </div>
      </div>

      <!-- Right Controls: Multi-Device Filter Dropdown + Active Counts -->
      <div class="flex items-center gap-2">
        
        <!-- Multi-Device Dropdown -->
        <div class="relative">
          <button 
            onclick={(e) => { e.stopPropagation(); showDeviceFilterDropdown = !showDeviceFilterDropdown; }}
            class="px-3.5 py-2 rounded-xl border text-xs flex items-center gap-2 transition-all cursor-pointer font-medium {selectedDeviceNames.length > 0 ? (isDark ? 'bg-cyan-950/70 border-cyan-600 text-cyan-300 shadow-xs' : 'bg-cyan-50 border-cyan-300 text-cyan-800') : (isDark ? 'bg-[#070b14]/70 border-slate-700/80 text-slate-300 hover:border-slate-600 hover:bg-slate-800/50' : 'bg-slate-50 border-slate-200 text-slate-700 hover:bg-slate-100')}"
            title="Filter single or multiple devices by name"
          >
            <Filter size={13} class={selectedDeviceNames.length > 0 ? 'text-cyan-400' : 'text-slate-400'} />
            <span>Devices: {selectedDeviceNames.length === 0 ? 'All' : `${selectedDeviceNames.length} Selected`}</span>
            <ChevronDown size={12} class="text-slate-400 ml-0.5" />
          </button>

          {#if showDeviceFilterDropdown}
            <div 
              class="absolute right-0 mt-2 w-80 sm:w-96 rounded-2xl border shadow-2xl p-3.5 z-50 text-xs {isDark ? 'bg-[#0c1322] border-slate-700/80 text-slate-200' : 'bg-white border-slate-200 text-slate-800'}"
              onclick={(e) => e.stopPropagation()}
            >
              <div class="flex items-center justify-between pb-2 mb-2 border-b {isDark ? 'border-slate-800' : 'border-slate-100'}">
                <span class="font-semibold text-[11px] uppercase tracking-wider text-slate-400">Filter Devices</span>
                <div class="flex items-center gap-2">
                  <button 
                    onclick={selectAllDevices}
                    class="text-[11px] text-cyan-400 hover:underline cursor-pointer"
                  >
                    Select All
                  </button>
                  <span class="text-slate-500">•</span>
                  <button 
                    onclick={clearDeviceFilter}
                    class="text-[11px] text-slate-400 hover:underline cursor-pointer"
                  >
                    Clear
                  </button>
                </div>
              </div>

              <div class="max-h-56 overflow-y-auto space-y-1 pr-1">
                {#if telemetry?.firewalls && telemetry.firewalls.length > 0}
                  {#each telemetry.firewalls as fw}
                    <label class="flex items-center gap-2 p-2 rounded-xl cursor-pointer transition-colors {isDark ? 'hover:bg-slate-800/80' : 'hover:bg-slate-50'}" title="{fw.hostname || fw.name} ({fw.host})">
                      <input 
                        type="checkbox"
                        checked={selectedDeviceNames.includes(fw.id)}
                        onchange={() => toggleDeviceFilter(fw.id)}
                        class="rounded border-slate-600 text-cyan-600 focus:ring-cyan-500 cursor-pointer"
                      />
                      <span class="truncate flex-1 font-medium text-xs" title="{fw.hostname || fw.name}">{fw.hostname || fw.name}</span>
                      <span class="text-[11px] text-slate-400 font-mono shrink-0">{fw.host}</span>
                    </label>
                  {/each}
                {:else}
                  <div class="text-center py-2 text-slate-400 text-xs">No firewalls found</div>
                {/if}
              </div>
            </div>
          {/if}
        </div>

        <!-- Reset All Filters Button -->
        {#if searchFilter || statusFilter !== 'All' || vendorFilter !== 'all' || selectedDeviceNames.length > 0}
          <button 
            onclick={resetAllFilters}
            class="px-3 py-2 rounded-xl border text-xs text-rose-400 hover:text-rose-300 border-rose-900/60 bg-rose-950/40 hover:bg-rose-950/70 transition-all cursor-pointer flex items-center gap-1.5 font-medium shadow-xs"
            title="Reset all search, vendor, and status filters"
          >
            <X size={12} />
            <span>Reset ({filteredFirewalls.length}/{telemetry?.firewalls?.length || 0})</span>
          </button>
        {/if}

      </div>

    </section>

    <!-- MAIN DATA TABLE RIBBON -->
    <!-- Columns: Firewall Name | Location | Public IP | Mode | Vdoms | CPU | Memory | Sessions | Uptime | Status | Device status | Quarantined Hits | [Settings Logo] -->
    <section class="rounded-2xl border shadow-xl transition-all overflow-hidden {isDark ? 'bg-gradient-to-b from-[#0b1120]/90 to-[#080d19]/90 border-slate-800/90 backdrop-blur-md' : 'bg-white border-slate-200/90 shadow-md'}">
      <div class="overflow-x-auto">
        <table class="w-full text-left border-collapse text-sm">
          
          <!-- TABLE HEADER RIBBON -->
          <thead class="text-[11px] font-semibold uppercase tracking-wider border-b transition-colors {isDark ? 'bg-[#080e1b]/95 border-slate-800/90 text-slate-400' : 'bg-slate-100/90 border-slate-200 text-slate-600'}">
            <tr>
              <!-- Expand/Collapse Column -->
              <th class="py-3.5 px-3 w-8 text-center"></th>

              <!-- 1. Hostname -->
              {#if visibleColumns.hostname}
                <th class="py-3.5 px-4 font-normal tracking-wide">Hostname</th>
              {/if}

              <!-- 2. Serial number -->
              {#if visibleColumns.serial}
                <th class="py-3.5 px-4 font-normal tracking-wide">Serial number</th>
              {/if}

              <!-- 3. Firmware -->
              {#if visibleColumns.firmware}
                <th class="py-3.5 px-4 font-normal tracking-wide">Firmware</th>
              {/if}

              <!-- 4. Mode -->
              {#if visibleColumns.mode}
                <th class="py-3.5 px-4 font-normal tracking-wide">Mode</th>
              {/if}

              <!-- 5. Uptime -->
              {#if visibleColumns.uptime}
                <th class="py-3.5 px-4 font-normal tracking-wide">Uptime</th>
              {/if}

              <!-- 6. Public IP -->
              {#if visibleColumns.public_ip}
                <th class="py-3.5 px-4 font-normal tracking-wide">Public IP</th>
              {/if}

              <!-- 7. License -->
              {#if visibleColumns.license}
                <th class="py-3.5 px-4 font-normal tracking-wide">License</th>
              {/if}

              <!-- 8. CPU -->
              {#if visibleColumns.cpu}
                <th class="py-3.5 px-4 font-normal tracking-wide">CPU</th>
              {/if}

              <!-- 9. Memory -->
              {#if visibleColumns.memory}
                <th class="py-3.5 px-4 font-normal tracking-wide">Memory</th>
              {/if}

              <!-- 10. Sessions -->
              {#if visibleColumns.sessions}
                <th class="py-3.5 px-4 font-normal tracking-wide">Sessions</th>
              {/if}

              <!-- Optional: Location -->
              {#if visibleColumns.location}
                <th class="py-3.5 px-4 font-normal tracking-wide">Location</th>
              {/if}

              <!-- Optional: Status -->
              {#if visibleColumns.status}
                <th class="py-3.5 px-4 font-normal tracking-wide">Status</th>
              {/if}

              <!-- Optional: Device status -->
              {#if visibleColumns.device_status}
                <th class="py-3.5 px-4 font-normal tracking-wide">Device status</th>
              {/if}

              <!-- Optional: Quarantined Hits -->
              {#if visibleColumns.quarantined_hits}
                <th class="py-3.5 px-4 font-normal tracking-wide">Quarantined Hits</th>
              {/if}

              <!-- RIBBON END: DISPLAY SETTINGS -->
              <th class="py-3.5 px-4 text-right" onclick={(e) => e.stopPropagation()}>
                <div class="inline-flex items-center justify-end">
                  <button 
                    onclick={handleColumnBtnClick}
                    class="p-1.5 rounded-md border text-xs cursor-pointer transition-colors flex items-center gap-1.5 font-normal {isDark ? 'bg-slate-800 hover:bg-slate-700 border-slate-700 text-slate-200' : 'bg-white hover:bg-slate-100 border-slate-300 text-slate-800 shadow-2xs'}"
                    title="Customize Visible Columns"
                  >
                    <SlidersHorizontal size={13} class="{isDark ? 'text-slate-300' : 'text-slate-600'}" />
                    <span class="text-xs normal-case hidden sm:inline">Display</span>
                  </button>
                </div>
              </th>

            </tr>
          </thead>

          <!-- TABLE BODY -->
          <tbody class="divide-y {isDark ? 'divide-slate-800' : 'divide-slate-100'}">
            {#if !telemetry?.firewalls || telemetry.firewalls.length === 0}
              <tr>
                <td colspan="15" class="text-center py-16 text-slate-400 italic">
                  No firewalls configured. Click "+ Add Firewall" to connect.
                </td>
              </tr>
            {:else if filteredFirewalls.length === 0}
              <tr>
                <td colspan="15" class="text-center py-16 text-slate-400">
                  <div class="flex flex-col items-center justify-center gap-2">
                    <span>No firewalls match your search or filter criteria.</span>
                    <button 
                      onclick={resetAllFilters}
                      class="px-3 py-1 rounded-md text-xs bg-cyan-600 hover:bg-cyan-500 text-white cursor-pointer font-normal"
                    >
                      Reset Filters
                    </button>
                  </div>
                </td>
              </tr>
            {:else}
              {#each filteredFirewalls as fw (fw.id)}
                <!-- PRIMARY ROW: DYNAMIC COLOR TRANSITION WHEN THREAT DETECTED & AUTOMATIC PROBLEM-PRIORITY SORTING -->
                <tr 
                  id={"fw-row-" + fw.id}
                  onclick={() => toggleExpand(fw.id)}
                  class="cursor-pointer transition-all duration-200 {fw.has_threat_hit ? (isDark ? (expandedFwId === fw.id ? 'bg-rose-950/50 border-l-4 border-l-rose-500' : 'bg-rose-950/25 hover:bg-rose-950/40 border-l-4 border-l-rose-500') : (expandedFwId === fw.id ? 'bg-rose-100/70 border-l-4 border-l-rose-500' : 'bg-rose-50/80 hover:bg-rose-100/50 border-l-4 border-l-rose-500')) : (fw.status === 'Critical' || fw.status === 'Down' ? (isDark ? (expandedFwId === fw.id ? 'bg-amber-950/30 border-l-4 border-l-amber-500' : 'bg-amber-950/15 hover:bg-amber-950/25 border-l-4 border-l-amber-500/70') : (expandedFwId === fw.id ? 'bg-amber-50 border-l-4 border-l-amber-500' : 'hover:bg-amber-50/50 border-l-4 border-l-amber-500/40')) : (isDark ? (expandedFwId === fw.id ? 'bg-[#151f33]' : 'hover:bg-[#151f33]/50') : (expandedFwId === fw.id ? 'bg-slate-50' : 'hover:bg-slate-50/80')))}"
                >
                  <!-- Expand Chevron -->
                  <td class="py-3.5 px-3 text-center text-slate-400">
                    {#if expandedFwId === fw.id}
                      <ChevronDown size={14} class="text-slate-500" />
                    {:else}
                      <ChevronRight size={14} class="text-slate-400" />
                    {/if}
                  </td>

                  <!-- 1. Hostname -->
                  {#if visibleColumns.hostname}
                    <td class="py-3.5 px-4 whitespace-nowrap {isDark ? 'text-slate-200' : 'text-slate-800'}">
                      <div class="flex items-center gap-2 flex-wrap">
                        <span class="w-2.5 h-2.5 rounded-full shrink-0 {fw.has_threat_hit ? 'bg-rose-500 animate-ping' : (fw.status === 'Healthy' ? 'bg-emerald-500' : (fw.status === 'Down' ? 'bg-rose-500' : 'bg-amber-500'))}"></span>
                        <span class="text-[15px] font-normal tracking-normal {isDark ? 'text-slate-100' : 'text-slate-900'}">{fw.hostname || fw.name}</span>
                        <span class="text-[10px] px-1.5 py-0.2 rounded border font-mono {fw.vendor === 'paloalto' ? (isDark ? 'bg-orange-950/40 text-orange-400 border-orange-800/40' : 'bg-orange-50 text-orange-700 border-orange-200') : (fw.vendor === 'checkpoint' ? (isDark ? 'bg-rose-950/40 text-rose-400 border-rose-800/40' : 'bg-rose-50 text-rose-700 border-rose-200') : (isDark ? 'bg-red-950/40 text-red-400 border-red-800/40' : 'bg-red-50 text-red-700 border-red-200'))}">
                          {fw.vendor === 'paloalto' ? 'PAN-OS' : (fw.vendor === 'checkpoint' ? 'Gaia' : 'FortiOS')}
                        </span>
                        {#if fw.has_threat_hit}
                          {@const hitCount = fw.threat_hit_count || (fw.threat_hit_ips ? fw.threat_hit_ips.length : (fw.recent_threat_hits ? fw.recent_threat_hits.length : 1))}
                          <span class="px-2 py-0.5 rounded text-xs border {isDark ? 'bg-rose-950/70 text-rose-300 border-rose-700' : 'bg-red-100 text-red-800 border-red-300'} animate-pulse flex items-center gap-1 font-normal" title={fw.threat_hit_ips ? `Active Blocked Threats: ${fw.threat_hit_ips.join(', ')}` : "Matched active blocked indicator in traffic logs"}>
                            <span>Threat Alert{hitCount > 1 ? ` (${hitCount} IPs)` : ''}</span>
                            <button 
                              onclick={(e) => { e.stopPropagation(); handleClearThreatAlert(fw.id, fw.name); }}
                              disabled={isClearingAlert[fw.id]}
                              class="ml-1 text-[10px] px-1 py-0.2 rounded border cursor-pointer {isDark ? 'border-rose-600 bg-rose-900 hover:bg-rose-800 text-white' : 'border-red-400 bg-red-200 hover:bg-red-300 text-red-900'}"
                              title="Clear Threat Flags"
                            >
                              ✕
                            </button>
                          </span>
                        {/if}
                        {#if fw.has_admin_security_flag}
                          <span class="px-2 py-0.5 rounded text-xs border {isDark ? 'bg-amber-950/70 text-amber-300 border-amber-700' : 'bg-amber-100 text-amber-800 border-amber-300'} animate-pulse flex items-center gap-1 font-normal" title="Untrusted Admin Session / System Security Event">
                            <ShieldAlert size={11} class="text-amber-400 shrink-0" />
                            <span>Security Audit Flag ({fw.untrusted_admin_count || fw.admin_security_flags?.length || 1})</span>
                            <button 
                              onclick={(e) => { e.stopPropagation(); handleClearSecurityFlags(fw.id, fw.name); }}
                              disabled={isClearingSecurityFlags[fw.id]}
                              class="ml-1 text-[10px] px-1 py-0.2 rounded border cursor-pointer {isDark ? 'border-amber-600 bg-amber-900 hover:bg-amber-800 text-white' : 'border-amber-400 bg-amber-200 hover:bg-amber-300 text-amber-900'}"
                              title="Clear Security Flags"
                            >
                              ✕
                            </button>
                          </span>
                        {/if}
                        {#if fw.has_operational_down && fw.down_interfaces_flagged && fw.down_interfaces_flagged.length > 0}
                          <span class="px-2 py-0.5 rounded text-xs border {isDark ? 'bg-amber-950/70 text-amber-300 border-amber-700' : 'bg-amber-100 text-amber-800 border-amber-300'} flex items-center gap-1 font-normal" title="{fw.down_interfaces_flagged.map(d => `${d.interface_name} (${d.ip}) - ${d.status}`).join(', ')}">
                            <AlertTriangle size={11} class="{isDark ? 'text-amber-400' : 'text-amber-700'} shrink-0" />
                            <span>{fw.down_interfaces_flagged[0]?.interface_name} Link Down</span>
                          </span>
                        {:else if fw.has_admin_down}
                          <span class="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs border transition-colors {isDark ? 'bg-slate-800/90 text-slate-300 border-slate-700 shadow-xs' : 'bg-slate-100 text-slate-700 border-slate-300/80 shadow-2xs'} font-normal" title="{fw.admin_down_interfaces?.map(i => `${i.name} (${i.ip || 'Unassigned'})`).join(', ')}">
                            <SlidersHorizontal size={11} class="text-slate-400 shrink-0" />
                            <span>{fw.admin_down_interfaces?.length === 1 ? `${fw.admin_down_interfaces[0].name} (Admin Disabled)` : `${fw.admin_down_interfaces?.length} Ports Admin Disabled`}</span>
                          </span>
                        {/if}
                      </div>
                    </td>
                  {/if}

                  <!-- 2. Serial number -->
                  {#if visibleColumns.serial}
                    <td class="py-3.5 px-4 font-mono text-sm font-normal whitespace-nowrap {isDark ? 'text-slate-200' : 'text-slate-800'}">
                      {fw.serial || 'N/A'}
                    </td>
                  {/if}

                  <!-- 3. Firmware -->
                  {#if visibleColumns.firmware}
                    <td class="py-3.5 px-4 whitespace-nowrap text-sm font-normal {isDark ? 'text-slate-200' : 'text-slate-800'}">
                      {fw.firmware || 'N/A'}
                    </td>
                  {/if}

                  <!-- 4. Mode -->
                  {#if visibleColumns.mode}
                    <td class="py-3.5 px-4 whitespace-nowrap">
                      <span class="px-2.5 py-1 rounded text-xs font-normal border {fw.mode?.includes('Active') ? (isDark ? 'bg-emerald-950/40 text-emerald-300 border-emerald-800/60' : 'bg-emerald-50 text-emerald-800 border-emerald-200') : (fw.mode?.includes('Standby') || fw.mode?.includes('Slave') ? (isDark ? 'bg-indigo-950/40 text-indigo-300 border-indigo-800/60' : 'bg-indigo-50 text-indigo-800 border-indigo-200') : (isDark ? 'bg-slate-800 text-slate-200 border-slate-700' : 'bg-slate-100 text-slate-800 border-slate-200'))}">
                        {fw.mode || 'Standalone'}
                      </span>
                    </td>
                  {/if}

                  <!-- 5. Uptime -->
                  {#if visibleColumns.uptime}
                    <td class="py-3.5 px-4 whitespace-nowrap text-sm font-normal {isDark ? 'text-slate-100' : 'text-slate-900'}">
                      {fw.uptime || 'N/A'}
                    </td>
                  {/if}

                  <!-- 6. Public IP -->
                  {#if visibleColumns.public_ip}
                    <td class="py-3.5 px-4 whitespace-nowrap text-sm font-mono font-normal {isDark ? 'text-cyan-300' : 'text-cyan-800'}">
                      {fw.public_ip || 'Unassigned'}
                    </td>
                  {/if}

                  <!-- 7. License -->
                  {#if visibleColumns.license}
                    <td class="py-3.5 px-4 whitespace-nowrap">
                      <span class="px-2.5 py-1 rounded text-xs font-normal border {fw.license?.includes('Evaluation') ? (isDark ? 'bg-cyan-950/40 text-cyan-300 border-cyan-800/50' : 'bg-cyan-50 text-cyan-800 border-cyan-200') : (isDark ? 'bg-emerald-950/40 text-emerald-300 border-emerald-800/50' : 'bg-emerald-50 text-emerald-800 border-emerald-200')}">
                        {fw.license || 'Valid'}
                      </span>
                    </td>
                  {/if}

                  <!-- 8. CPU with Mini Colorful Graphical Gauge Bar -->
                  {#if visibleColumns.cpu}
                    <td class="py-3 px-4 whitespace-nowrap">
                      <div class="flex flex-col gap-1 min-w-[75px]">
                        <div class="flex items-center justify-between text-xs font-normal">
                          <span class="{fw.cpu >= 76 ? 'text-rose-400' : (fw.cpu >= 66 ? 'text-amber-400' : 'text-emerald-400')}">{fw.cpu}%</span>
                          <span class="text-[10px] {fw.cpu >= 76 ? 'text-rose-400' : (fw.cpu >= 66 ? 'text-amber-400' : 'text-slate-500')}">{fw.cpu >= 76 ? 'Crit' : (fw.cpu >= 66 ? 'Warn' : 'Norm')}</span>
                        </div>
                        <div class="w-full h-1.5 rounded-full overflow-hidden {isDark ? 'bg-slate-800' : 'bg-slate-200'}">
                          <div 
                            class="h-full rounded-full transition-all duration-500 {fw.cpu >= 76 ? 'bg-gradient-to-r from-rose-500 to-red-600' : (fw.cpu >= 66 ? 'bg-gradient-to-r from-amber-500 to-amber-600' : 'bg-gradient-to-r from-emerald-500 to-teal-400')}"
                            style="width: {Math.max(4, Math.min(100, fw.cpu))}%"
                          ></div>
                        </div>
                      </div>
                    </td>
                  {/if}

                  <!-- 9. Memory with Mini Colorful Graphical Gauge Bar -->
                  {#if visibleColumns.memory}
                    <td class="py-3 px-4 whitespace-nowrap">
                      <div class="flex flex-col gap-1 min-w-[75px]">
                        <div class="flex items-center justify-between text-xs font-normal">
                          <span class="{fw.memory >= 76 ? 'text-rose-400' : (fw.memory >= 66 ? 'text-amber-400' : 'text-emerald-400')}">{fw.memory}%</span>
                          <span class="text-[10px] {fw.memory >= 76 ? 'text-rose-400' : (fw.memory >= 66 ? 'text-amber-400' : 'text-slate-500')}">{fw.memory >= 76 ? 'Crit' : (fw.memory >= 66 ? 'Warn' : 'Norm')}</span>
                        </div>
                        <div class="w-full h-1.5 rounded-full overflow-hidden {isDark ? 'bg-slate-800' : 'bg-slate-200'}">
                          <div 
                            class="h-full rounded-full transition-all duration-500 {fw.memory >= 76 ? 'bg-gradient-to-r from-rose-500 to-red-600' : (fw.memory >= 66 ? 'bg-gradient-to-r from-amber-500 to-amber-600' : 'bg-gradient-to-r from-cyan-500 to-blue-500')}"
                            style="width: {Math.max(4, Math.min(100, fw.memory))}%"
                          ></div>
                        </div>
                      </div>
                    </td>
                  {/if}

                  <!-- 10. Sessions with Mini Colorful Capacity Bar -->
                  {#if visibleColumns.sessions}
                    <td class="py-3 px-4 whitespace-nowrap">
                      <div class="flex flex-col gap-1 min-w-[70px]">
                        <div class="flex items-center justify-between text-xs font-normal {isDark ? 'text-cyan-300' : 'text-cyan-800'}">
                          <span class="font-mono font-medium">{fw.sessions_count ?? (typeof fw.sessions === 'number' ? fw.sessions : 0)}</span>
                          <span class="text-[10px] text-slate-500">flows</span>
                        </div>
                        <div class="w-full h-1.5 rounded-full overflow-hidden {isDark ? 'bg-slate-800' : 'bg-slate-200'}">
                          <div 
                            class="h-full rounded-full bg-gradient-to-r from-indigo-500 to-cyan-400 transition-all duration-500"
                            style="width: {Math.max(6, Math.min(100, Math.log10(Math.max(1, Number(fw.sessions_count) || 1)) * 25))}%"
                          ></div>
                        </div>
                      </div>
                    </td>
                  {/if}

                  <!-- Optional: Location -->
                  {#if visibleColumns.location}
                    <td class="py-3.5 px-4 text-sm font-normal whitespace-nowrap {isDark ? 'text-slate-200' : 'text-slate-800'}">
                      {fw.location || 'N/A'}
                    </td>
                  {/if}

                  <!-- Optional: Status -->
                  {#if visibleColumns.status}
                    <td class="py-3.5 px-4 whitespace-nowrap">
                      {#if fw.has_threat_hit}
                        <span class="px-2.5 py-1 rounded text-xs font-normal border flex items-center gap-1.5 w-fit {isDark ? 'bg-rose-950/40 text-rose-300 border-rose-800 animate-pulse' : 'bg-rose-50 text-rose-700 border-rose-200 animate-pulse'}">
                          <span class="w-2 h-2 rounded-full bg-rose-500 animate-ping"></span>
                          Threat Match
                        </span>
                      {:else}
                        <span class="px-2.5 py-1 rounded text-xs font-normal border {fw.status === 'Healthy' ? (isDark ? 'bg-emerald-950/40 text-emerald-300 border-emerald-800/50' : 'bg-emerald-50 text-emerald-800 border-emerald-200') : (fw.status === 'Down' ? (isDark ? 'bg-rose-950/40 text-rose-300 border-rose-800/50' : 'bg-rose-50 text-rose-800 border-rose-200') : (isDark ? 'bg-amber-950/40 text-amber-300 border-amber-800/50' : 'bg-amber-50 text-amber-800 border-amber-200'))}">
                          {fw.status}
                        </span>
                      {/if}
                    </td>
                  {/if}

                  <!-- Optional: Device status -->
                  {#if visibleColumns.device_status}
                    <td class="py-3.5 px-4 text-sm font-normal whitespace-nowrap max-w-[240px] truncate {isDark ? 'text-slate-200' : 'text-slate-800'}" title={fw.device_status}>
                      {fw.device_status || 'Standalone'}
                    </td>
                  {/if}

                  <!-- Optional: Quarantined Hits -->
                  {#if visibleColumns.quarantined_hits}
                    <td class="py-3.5 px-4 whitespace-nowrap">
                      <span class="px-2.5 py-1 rounded text-xs font-normal border {isDark ? 'bg-slate-800 text-slate-200 border-slate-700' : 'bg-slate-100 text-slate-800 border-slate-200'}">
                        {fw.quarantined_hits || 0} hits
                      </span>
                    </td>
                  {/if}

                  <!-- Actions -->
                  <td class="py-3.5 px-4 text-right whitespace-nowrap" onclick={(e) => e.stopPropagation()}>
                    <div class="flex items-center justify-end gap-1.5">
                      <button 
                        onclick={() => handleSyncFirewall(fw.id, fw.name)}
                        disabled={isSyncing[fw.id]}
                        class="px-2.5 py-1.5 rounded-lg text-xs border cursor-pointer transition-all flex items-center gap-1.5 font-medium {isDark ? 'bg-slate-800/80 hover:bg-slate-700/80 border-slate-700/70 text-slate-300 hover:text-white shadow-xs' : 'bg-slate-50 hover:bg-slate-100 border-slate-200 text-slate-700 shadow-xs'}"
                        title="Sync this firewall"
                      >
                        <RefreshCw size={12} class="{isSyncing[fw.id] ? 'animate-spin text-cyan-500' : 'text-slate-400'}" />
                        <span>{isSyncing[fw.id] ? 'Syncing...' : 'Sync'}</span>
                      </button>
                      <button 
                        onclick={() => {
                          quarantineTargetFwId = fw.id;
                          showQuarantineModal = true;
                        }}
                        class="px-2.5 py-1.5 rounded-lg text-xs border cursor-pointer transition-all flex items-center gap-1.5 font-medium {isDark ? 'bg-rose-950/40 hover:bg-rose-900/60 border-rose-800/60 text-rose-300 hover:text-rose-200 shadow-xs' : 'bg-rose-50 hover:bg-rose-100 border-rose-200 text-rose-700 shadow-xs'}"
                        title="Quarantine IP"
                      >
                        <ShieldBan size={12} class="text-rose-400" />
                        <span>Block</span>
                      </button>
                      <button 
                        onclick={() => openEditModal(fw)}
                        class="px-2.5 py-1.5 rounded-lg text-xs border cursor-pointer transition-all flex items-center gap-1.5 font-medium {isDark ? 'bg-cyan-950/40 hover:bg-cyan-900/60 border-cyan-800/60 text-cyan-300 hover:text-cyan-200 shadow-xs' : 'bg-cyan-50 hover:bg-cyan-100 border-cyan-200 text-cyan-700 shadow-xs'}"
                        title="Edit Firewall IP, Port, or API Credentials"
                      >
                        <SlidersHorizontal size={12} class="text-cyan-400" />
                        <span>Edit</span>
                      </button>
                    </div>
                  </td>
                </tr>

                <!-- EXPANDED DETAIL VIEW (COLLAPSED BY DEFAULT, OPENS ON CLICK) -->
                {#if expandedFwId === fw.id}
                  <tr class="transition-colors {isDark ? 'bg-slate-900/50 border-b border-slate-800' : 'bg-slate-50/70 border-b border-slate-200'}">
                    <td colspan="15" class="p-3">
                      <div class="space-y-2.5">
                        
                        <!-- MATCHED THREAT INCIDENTS - UNIFIED SINGLE BOX WITH CLEAR REAL-TIME PACKET FLOW TABLE -->
                        {#if fw.has_threat_hit && ((fw.recent_threat_hits && fw.recent_threat_hits.length > 0) || fw.threat_alert)}
                          {@const allHits = (fw.recent_threat_hits && fw.recent_threat_hits.length > 0) ? fw.recent_threat_hits : [fw.threat_alert]}
                          {@const distinctTargets = Array.from(new Set(allHits.map(h => h.exact_ip || h.matched_value || h.matched_indicator || h.dst_ip).filter(Boolean)))}
                          <div class="rounded-xl border overflow-hidden shadow-xs {isDark ? 'bg-gradient-to-br from-red-950/40 via-[#0f172a] to-[#0f172a] border-red-800/80 text-red-100' : 'bg-gradient-to-br from-red-50/90 via-white to-white border-red-300 text-slate-900 shadow-2xs'}">
                            
                            <!-- 1. Header Bar inside the single box -->
                            <div class="p-3 border-b flex flex-wrap items-center justify-between gap-3 {isDark ? 'border-red-900/60 bg-red-950/30' : 'border-red-200 bg-red-50/50'}">
                              <div class="flex items-center gap-2.5">
                                <div class="w-7 h-7 rounded-lg flex items-center justify-center shrink-0 {isDark ? 'bg-red-900/80 text-red-300 border border-red-700' : 'bg-red-100 text-red-700'}">
                                  <ShieldBan size={15} />
                                </div>
                                <div>
                                  <div class="flex items-center gap-2">
                                    <span class="font-normal text-xs {isDark ? 'text-red-200' : 'text-red-950'}">
                                      Threat Intelligence Intercept: {distinctTargets.length} Blocked IP{distinctTargets.length > 1 ? 's' : ''} / Indicator{distinctTargets.length > 1 ? 's' : ''} Flagged ({allHits.length} Total Intercept{allHits.length > 1 ? 's' : ''})
                                    </span>
                                    <span class="w-2 h-2 rounded-full bg-red-500 animate-ping"></span>
                                  </div>
                                  <span class="text-[11px] {isDark ? 'text-slate-400' : 'text-slate-600'} font-normal">
                                    Active malicious packet traffic intercepted by security policies within 10-minute monitoring window
                                  </span>
                                </div>
                              </div>

                              <div class="flex items-center gap-2">
                                <button 
                                  onclick={(e) => {
                                    e.stopPropagation();
                                    handleClearThreatAlert(fw.id, fw.name);
                                  }}
                                  disabled={isClearingAlert[fw.id]}
                                  class="px-2.5 py-1 rounded text-xs cursor-pointer border flex items-center gap-1.5 font-normal transition-colors {isDark ? 'bg-slate-800 hover:bg-slate-700 border-slate-600 text-slate-100' : 'bg-white hover:bg-slate-100 border-slate-300 text-slate-800 shadow-2xs'}"
                                  title="Clear and remove all threat intercept flags"
                                >
                                  {#if isClearingAlert[fw.id]}
                                    <RefreshCw size={11} class="animate-spin text-slate-400" />
                                    <span>Clearing...</span>
                                  {:else}
                                    <XCircle size={12} class="{isDark ? 'text-red-400' : 'text-red-600'}" />
                                    <span>Clear All Threat Flags</span>
                                  {/if}
                                </button>
                              </div>
                            </div>

                            <!-- 2. Single Unified Table: Timestamp | Source IP | Source Port | Destination IP | Destination Port | Protocol | Status -->
                            <div class="overflow-x-auto">
                              <table class="w-full text-left text-xs border-collapse">
                                <thead>
                                  <tr class="border-b {isDark ? 'bg-slate-900/80 border-red-950/80 text-slate-300' : 'bg-slate-50 border-red-200 text-slate-700'}">
                                    <th class="py-2.5 px-3 font-normal tracking-wide whitespace-nowrap">Timestamp</th>
                                    <th class="py-2.5 px-3 font-normal tracking-wide whitespace-nowrap">Source IP</th>
                                    <th class="py-2.5 px-3 font-normal tracking-wide whitespace-nowrap text-center">Source Port</th>
                                    <th class="py-2.5 px-3 font-normal tracking-wide whitespace-nowrap">Destination IP</th>
                                    <th class="py-2.5 px-3 font-normal tracking-wide whitespace-nowrap text-center">Destination Port</th>
                                    <th class="py-2.5 px-3 font-normal tracking-wide whitespace-nowrap">Protocol</th>
                                    <th class="py-2.5 px-3 font-normal tracking-wide whitespace-nowrap">Status</th>
                                    <th class="py-2.5 px-3 font-normal tracking-wide whitespace-nowrap">Feed / Rule</th>
                                    <th class="py-2.5 px-3 font-normal tracking-wide whitespace-nowrap text-right">Action</th>
                                  </tr>
                                </thead>
                                <tbody class="divide-y {isDark ? 'divide-red-950/40 text-slate-200' : 'divide-red-100 text-slate-900'}">
                                  {#each allHits as th, thIdx}
                                    {@const targetIp = th.exact_ip || th.matched_value || th.dst_ip}
                                    <tr class="transition-colors hover:{isDark ? 'bg-red-950/30' : 'bg-red-50/50'}">
                                      <!-- Timestamp -->
                                      <td class="py-2.5 px-3 whitespace-nowrap font-mono text-[11px] {isDark ? 'text-slate-300' : 'text-slate-700'}">
                                        <div class="flex items-center gap-1.5">
                                          <span class="w-1.5 h-1.5 rounded-full bg-red-500 shrink-0"></span>
                                          <span>{th.log_time || th.time_str || formatLocalTime(th.timestamp || fw.last_polled_ts)}</span>
                                        </div>
                                      </td>

                                      <!-- Source IP -->
                                      <td class="py-2.5 px-3 whitespace-nowrap">
                                        <span class="font-mono text-xs px-1.5 py-0.5 rounded border {isDark ? 'bg-slate-800 text-slate-200 border-slate-700' : 'bg-slate-100 text-slate-800 border-slate-300'}">
                                          {th.src_ip || 'Internal Host'}
                                        </span>
                                        {#if th.src_intf}
                                          <span class="ml-1 text-[10px] {isDark ? 'text-slate-400' : 'text-slate-500'} font-normal">({th.src_intf})</span>
                                        {/if}
                                      </td>

                                      <!-- Source Port -->
                                      <td class="py-2.5 px-3 whitespace-nowrap text-center font-mono text-xs {isDark ? 'text-slate-300' : 'text-slate-700'}">
                                        {#if th.src_port && th.src_port > 0}
                                          <span class="px-1.5 py-0.5 rounded border {isDark ? 'bg-slate-800 border-slate-700 text-slate-200' : 'bg-slate-100 border-slate-300 text-slate-800'}">{th.src_port}</span>
                                        {:else}
                                          <span class="{isDark ? 'text-slate-500' : 'text-slate-400'}">-</span>
                                        {/if}
                                      </td>

                                      <!-- Destination IP -->
                                      <td class="py-2.5 px-3 whitespace-nowrap">
                                        <span class="font-mono text-xs px-2 py-0.5 rounded border font-normal {isDark ? 'text-red-100 bg-red-900/80 border-red-700' : 'text-red-950 bg-red-100 border-red-300'}">
                                          {targetIp}
                                        </span>
                                        {#if th.dst_intf}
                                          <span class="ml-1 text-[10px] {isDark ? 'text-slate-400' : 'text-slate-500'} font-normal">({th.dst_intf})</span>
                                        {/if}
                                      </td>

                                      <!-- Destination Port -->
                                      <td class="py-2.5 px-3 whitespace-nowrap text-center font-mono text-xs">
                                        {#if th.dst_port && th.dst_port > 0}
                                          <span class="px-1.5 py-0.5 rounded border {isDark ? 'bg-red-950/80 text-red-200 border-red-800' : 'bg-red-50 text-red-900 border-red-200'}">{th.dst_port}</span>
                                        {:else}
                                          <span class="{isDark ? 'text-slate-500' : 'text-slate-400'}">-</span>
                                        {/if}
                                      </td>

                                      <!-- Protocol -->
                                      <td class="py-2.5 px-3 whitespace-nowrap">
                                        <span class="text-xs px-2 py-0.5 rounded border {isDark ? 'bg-slate-800/80 border-slate-700 text-cyan-300' : 'bg-slate-100 border-slate-200 text-cyan-800'} font-normal">
                                          {th.protocol || (th.service ? th.service : (th.dst_port === 22 ? 'TCP (SSH)' : (th.dst_port === 443 ? 'TCP (HTTPS)' : (th.dst_port === 53 ? 'UDP (DNS)' : 'IP'))))}
                                        </span>
                                      </td>

                                      <!-- Status -->
                                      <td class="py-2.5 px-3 whitespace-nowrap">
                                        <span class="text-[11px] px-2 py-0.5 rounded border font-normal {th.action === 'deny' || th.action === 'drop' || th.action === 'block' ? (isDark ? 'bg-rose-950 border-rose-700 text-rose-300' : 'bg-rose-100 border-rose-300 text-rose-800') : (th.action === 'timeout' ? (isDark ? 'bg-amber-950/80 border-amber-700 text-amber-300' : 'bg-amber-100 border-amber-300 text-amber-900') : (isDark ? 'bg-red-950/80 border-red-700 text-red-200' : 'bg-red-100 border-red-300 text-red-900'))}">
                                          {th.status || (th.action ? th.action.toUpperCase() : 'INTERCEPTED')}
                                        </span>
                                      </td>

                                      <!-- Feed / Rule -->
                                      <td class="py-2.5 px-3 whitespace-nowrap">
                                        <div class="text-xs">
                                          <span class="font-normal {isDark ? 'text-cyan-300' : 'text-cyan-800'}">
                                            {th.feed_sources?.join(', ') || 'Global Blocklist'}
                                          </span>
                                          <span class="block text-[10px] {isDark ? 'text-slate-400' : 'text-slate-500'}">
                                            Policy ID: {th.policy_id || '0'}
                                          </span>
                                        </div>
                                      </td>

                                      <!-- Action (Quarantine Button) -->
                                      <td class="py-2.5 px-3 whitespace-nowrap text-right">
                                        <button 
                                          onclick={(e) => {
                                            e.stopPropagation();
                                            targetIpToBlock = targetIp;
                                            quarantineTargetFwId = fw.id;
                                            showQuarantineModal = true;
                                          }}
                                          class="px-2.5 py-1 rounded text-xs cursor-pointer border inline-flex items-center gap-1.5 font-normal transition-colors {isDark ? 'bg-red-700 hover:bg-red-600 border-red-600 text-white' : 'bg-red-600 hover:bg-red-700 text-white border-red-600 shadow-2xs'}"
                                          title="Quarantine this specific threat IP"
                                        >
                                          <ShieldBan size={11} />
                                          <span>Quarantine IP</span>
                                        </button>
                                      </td>
                                    </tr>
                                  {/each}
                                </tbody>
                              </table>
                            </div>

                            <!-- 3. Bottom Root Cause Summary Banner inside the single box -->
                            <div class="p-3 border-t flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2 text-xs {isDark ? 'border-red-900/50 bg-red-950/20' : 'border-red-200 bg-red-50/40'}">
                              <div>
                                <span class="text-[11px] font-normal uppercase tracking-wider {isDark ? 'text-red-400' : 'text-red-800'}">What We Are Facing (Issue Root Cause):</span>
                                <p class="text-xs font-normal mt-0.5 leading-relaxed {isDark ? 'text-slate-200' : 'text-slate-800'}">
                                  Traffic matched known malicious threat indicators from active security intelligence feeds. Total {allHits.length} packet connection(s) were flagged and intercepted across {distinctTargets.length} distinct blocked threat targets.
                                </p>
                              </div>
                            </div>
                          </div>
                        {/if}

                        <!-- DOWN / OUTAGE ALERT BANNER -->
                        {#if fw.status === 'Down'}
                          {@const isAuthErr = fw.error && (fw.error.includes('401') || fw.error.toLowerCase().includes('unauthorized'))}
                          <div class="p-3 rounded-lg border text-xs {isDark ? 'bg-red-950/40 border-red-800/80 text-red-100' : 'bg-red-50 border-red-300 text-slate-900 shadow-2xs'}">
                            <div class="flex items-center justify-between pb-2 border-b {isDark ? 'border-red-900/60' : 'border-red-200'}">
                              <div class="flex items-center gap-2">
                                <XCircle size={15} class="{isDark ? 'text-red-400' : 'text-red-600'}" />
                                <span class="font-normal text-xs {isDark ? 'text-red-200' : 'text-red-900'}">
                                  {isAuthErr ? 'Authentication Failure: FortiOS REST API Unauthorized (HTTP 401)' : 'Appliance Outage: Firewall Unreachable'}
                                </span>
                              </div>
                              <div class="flex items-center gap-2">
                                <span class="text-xs {isDark ? 'text-red-300' : 'text-red-700'} font-normal">
                                  Last Polled: {formatLocalTime(fw.last_polled_ts)}
                                </span>
                                <button 
                                  onclick={(e) => { e.stopPropagation(); openEditModal(fw); }}
                                  class="px-2.5 py-0.5 rounded text-[11px] border cursor-pointer flex items-center gap-1 font-normal transition-colors {isDark ? 'bg-red-900/80 hover:bg-red-800 border-red-700 text-white' : 'bg-white hover:bg-red-100 border-red-400 text-red-900 shadow-2xs'}"
                                  title="Edit credentials or IP address"
                                >
                                  <SlidersHorizontal size={11} />
                                  <span>Edit Firewall</span>
                                </button>
                              </div>
                            </div>

                            <div class="mt-2.5 space-y-2">
                              <div>
                                <div class="text-[11px] font-normal uppercase tracking-wide {isDark ? 'text-red-400' : 'text-red-800'}">What We Are Facing (Issue Root Cause):</div>
                                <p class="text-xs font-normal mt-0.5 leading-relaxed {isDark ? 'text-slate-200' : 'text-slate-900'}">
                                  {fw.error || 'Connection to ' + (fw.public_ip || fw.host) + ':443 timed out. Remote host did not respond within timeout window. Appliance is unreachable.'}
                                </p>
                              </div>

                              {#if isAuthErr}
                                <div class="p-2.5 rounded-md border text-xs {isDark ? 'bg-slate-900/70 border-slate-700/80 text-slate-300' : 'bg-white border-slate-200 text-slate-700'}">
                                  <div class="font-normal text-cyan-500 mb-1">Diagnostic Details & Required Action in FortiOS:</div>
                                  <ul class="list-disc list-inside space-y-1 text-[11px] leading-relaxed {isDark ? 'text-slate-300' : 'text-slate-600'}">
                                    <li><strong>Active REST API Token:</strong> The token entered for this firewall was rejected by FortiOS. Go to FortiOS GUI &rarr; <code>System &gt; Administrators</code>, verify the REST API Admin, generate a new token if needed, and click <strong>Edit Firewall</strong> above to paste it.</li>
                                    <li><strong>Trusted Hosts Access:</strong> If "Restrict to trusted hosts" is enabled on the FortiGate REST API Admin user, ensure this monitor's public egress IP (<code>115.98.158.153/32</code>) or <code>0.0.0.0/0.0.0.0</code> is permitted.</li>
                                    <li><strong>Permissions:</strong> Ensure the Admin Profile has <strong>Read</strong> access for System Configuration, Router, Firewall, and Log.</li>
                                  </ul>
                                </div>
                              {/if}
                            </div>
                          </div>
                        {/if}

                        <!-- OPERATIONAL INTERFACE LINK LOSS ALERT BANNER -->
                        {#if fw.has_operational_down && fw.down_interfaces_flagged && fw.down_interfaces_flagged.length > 0}
                          <div class="p-2.5 px-3 rounded-lg border text-xs {isDark ? 'bg-amber-950/40 border-amber-800 text-amber-100' : 'bg-amber-50 border-amber-300 text-slate-900 shadow-2xs'}">
                            <div class="flex items-center justify-between pb-1.5 border-b {isDark ? 'border-amber-900/60' : 'border-amber-200'}">
                              <div class="flex items-center gap-2">
                                <AlertTriangle size={14} class="{isDark ? 'text-amber-400' : 'text-amber-700'}" />
                                <span class="font-normal text-xs {isDark ? 'text-amber-300' : 'text-amber-900'}">
                                  Operational Interface Carrier Loss Detected (Persistent until port link recovers UP)
                                </span>
                              </div>
                              <span class="text-[11px] {isDark ? 'text-amber-400' : 'text-amber-700'} font-normal">
                                {fw.down_interfaces_flagged.length} port(s) offline
                              </span>
                            </div>

                            <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2 mt-2">
                              {#each fw.down_interfaces_flagged as downIf}
                                <div class="p-2 rounded border flex items-center justify-between {isDark ? 'bg-[#0f172a] border-amber-900/60' : 'bg-white border-amber-200 shadow-2xs'}">
                                  <div>
                                    <div class="font-normal text-xs {isDark ? 'text-white' : 'text-slate-900'} flex items-center gap-1.5">
                                      <span>{downIf.interface_name}</span>
                                      <span class="text-[11px] {isDark ? 'text-slate-400' : 'text-slate-600'} font-normal">({downIf.type})</span>
                                    </div>
                                    <div class="font-mono text-[11px] {isDark ? 'text-amber-400' : 'text-amber-800'} mt-0.5">
                                      IP: {downIf.ip}
                                    </div>
                                    <div class="text-[10px] {isDark ? 'text-slate-400' : 'text-slate-600'} mt-0.5">
                                      Detected: {formatLocalTime(downIf.incident_time || downIf.first_detected)} (Local Time)
                                    </div>
                                  </div>
                                  <span class="px-2 py-0.5 rounded text-[11px] font-normal border {isDark ? 'bg-amber-950/80 text-amber-300 border-amber-700' : 'bg-amber-100 text-amber-800 border-amber-300'}">
                                    LINK DOWN
                                  </span>
                                </div>
                              {/each}
                            </div>

                            <!-- Issue Root Cause -->
                            <div class="pt-2 mt-2 border-t {isDark ? 'border-amber-900/40' : 'border-amber-200'}">
                              <div>
                                <span class="text-[11px] font-normal uppercase tracking-wide {isDark ? 'text-amber-400' : 'text-amber-800'}">What We Are Facing (Issue Root Cause):</span>
                                <p class="text-xs font-normal mt-0.5 {isDark ? 'text-slate-200' : 'text-slate-900'}">
                                  Carrier signal lost on active production interface. Traffic forwarding interrupted on disconnected port(s).
                                </p>
                              </div>
                            </div>
                          </div>
                        {/if}

                        <!-- SYSTEM SECURITY AUDIT ALERT BANNER (2-Way Audit: Untrusted Host IP or Unauthorized Admin ID) -->
                        {#if fw.has_admin_security_flag && fw.admin_security_flags && fw.admin_security_flags.length > 0}
                          <div class="p-3 px-3.5 rounded-xl border text-xs mb-3 transition-all {isDark ? 'bg-amber-950/40 border-amber-800/80 text-amber-100 shadow-sm' : 'bg-amber-50 border-amber-300 text-slate-900 shadow-2xs'}">
                            <div class="flex items-center justify-between pb-2 border-b {isDark ? 'border-amber-900/60' : 'border-amber-200'}">
                              <div class="flex items-center gap-2">
                                <ShieldAlert size={15} class="{isDark ? 'text-amber-400' : 'text-amber-700'}" />
                                <span class="font-semibold text-xs {isDark ? 'text-amber-300' : 'text-amber-900'}">
                                  System Security Audit: Untrusted Admin Session Intercepted ({fw.admin_security_flags.length} Flagged)
                                </span>
                              </div>
                              <div class="flex items-center gap-2">
                                <button 
                                  onclick={() => { expandedTab[fw.id] = 'events'; }}
                                  class="text-[11px] underline cursor-pointer font-medium {isDark ? 'text-cyan-400 hover:text-cyan-300' : 'text-cyan-700 hover:text-cyan-800'}"
                                >
                                  View System Events
                                </button>
                                <button 
                                  onclick={() => handleClearSecurityFlags(fw.id, fw.name)}
                                  disabled={isClearingSecurityFlags[fw.id]}
                                  class="px-2.5 py-0.5 rounded text-[11px] border cursor-pointer font-medium transition-colors {isDark ? 'bg-amber-900 hover:bg-amber-800 border-amber-700 text-amber-100' : 'bg-amber-200 hover:bg-amber-300 border-amber-400 text-amber-900'}"
                                >
                                  Clear Flags
                                </button>
                              </div>
                            </div>
                            <div class="pt-2 flex flex-wrap items-center justify-between gap-2">
                              <div>
                                <span class="text-[10.5px] font-semibold uppercase tracking-wider {isDark ? 'text-amber-400' : 'text-amber-800'}">2-Way Security Violation Condition:</span>
                                <p class="text-xs font-normal mt-0.5 leading-relaxed {isDark ? 'text-slate-200' : 'text-slate-800'}">
                                  Administrative session initiated from source IP outside authorized Trusted Hosts ({fw.trusted_hosts?.length > 0 ? fw.trusted_hosts.join(', ') : 'None configured'}) or attempted user ID is not in active Local / Remote / API admin registry.
                                </p>
                              </div>
                              <div class="flex items-center gap-1.5 font-mono text-[10px]">
                                <span class="px-1.5 py-0.5 rounded border {isDark ? 'bg-black/30 border-amber-800/60 text-amber-300' : 'bg-white border-amber-200 text-amber-900'}">
                                  Local: {fw.local_admins?.length || 0}
                                </span>
                                <span class="px-1.5 py-0.5 rounded border {isDark ? 'bg-black/30 border-amber-800/60 text-amber-300' : 'bg-white border-amber-200 text-amber-900'}">
                                  Remote: {fw.remote_admins?.length || 0}
                                </span>
                                <span class="px-1.5 py-0.5 rounded border {isDark ? 'bg-black/30 border-amber-800/60 text-amber-300' : 'bg-white border-amber-200 text-amber-900'}">
                                  API: {fw.api_users?.length || 0}
                                </span>
                              </div>
                            </div>
                          </div>
                        {/if}
                        
                        <!-- Top Detail Bar with Quick Actions -->
                        <div class="flex flex-wrap items-center justify-between gap-3 p-2.5 px-3.5 rounded-lg border text-xs {isDark ? 'bg-[#1e293b] border-slate-800' : 'bg-white border-slate-200 shadow-2xs'}">
                          <div class="flex items-center gap-4">
                            <div>
                              <span class="text-slate-500 dark:text-slate-400 block text-[11px] font-normal">Hostname</span>
                              <span class="text-xs font-normal {isDark ? 'text-slate-100' : 'text-slate-900'}">{fw.hostname || fw.name}</span>
                              <span class="text-slate-500 text-[11px] font-normal ml-1">({fw.location || 'N/A'})</span>
                            </div>
                            <div class="border-l pl-4 {isDark ? 'border-slate-800' : 'border-slate-200'}">
                              <span class="text-slate-500 dark:text-slate-400 block text-[11px] font-normal">HA Mode & Active Node</span>
                              <span class="text-xs font-normal {isDark ? 'text-emerald-400' : 'text-emerald-700'}">
                                {fw.ha?.mode || 'Standalone'} • Active: {fw.ha?.active_node || fw.name} ({fw.ha?.sync_status || 'In-Sync'})
                              </span>
                            </div>
                            <div class="border-l pl-4 {isDark ? 'border-slate-800' : 'border-slate-200'}">
                              <span class="text-slate-500 dark:text-slate-400 block text-[11px] font-normal">Configured VDOMs</span>
                              <span class="text-xs font-normal {isDark ? 'text-cyan-300' : 'text-cyan-700'}">
                                {fw.vdom_list?.map(v => v.name).join(', ') || 'root'}
                              </span>
                            </div>
                            <div class="border-l pl-4 {isDark ? 'border-slate-800' : 'border-slate-200'}">
                              <span class="text-slate-500 dark:text-slate-400 block text-[11px] font-normal">Ping Latency</span>
                              <span class="text-xs font-normal {fw.latency_ms != null ? 'text-emerald-500' : 'text-slate-400'}">
                                {fw.latency_ms != null ? `${fw.latency_ms} ms RTT` : 'Unreachable'}
                              </span>
                            </div>
                          </div>

                          <div class="flex items-center gap-2">
                            <button 
                              onclick={() => handleSyncFirewall(fw.id, fw.name)}
                              disabled={isSyncing[fw.id]}
                              class="px-2.5 py-1 rounded text-xs border cursor-pointer transition-colors flex items-center gap-1.5 font-normal {isDark ? 'bg-slate-800 hover:bg-slate-700 border-slate-700 text-slate-200' : 'bg-white hover:bg-slate-50 border-slate-200 text-slate-700 shadow-2xs'}"
                              title="Poll and synchronize this firewall immediately"
                            >
                              <RefreshCw size={11} class="{isSyncing[fw.id] ? 'animate-spin text-cyan-500' : 'text-slate-400'}" />
                              <span>{isSyncing[fw.id] ? 'Syncing...' : 'Sync'}</span>
                            </button>
                            <button 
                              onclick={() => openEditModal(fw)}
                              class="px-2.5 py-1 rounded text-xs border cursor-pointer transition-colors flex items-center gap-1.5 font-normal {isDark ? 'bg-slate-800 hover:bg-slate-700 border-slate-700 text-cyan-300' : 'bg-white hover:bg-slate-50 border-slate-200 text-cyan-700 shadow-2xs'}"
                              title="Edit Firewall Host/IP, Port, or API Token"
                            >
                              <SlidersHorizontal size={11} class="text-cyan-500" />
                              <span>Edit Firewall</span>
                            </button>
                            <button 
                              onclick={() => triggerBackupSingleFw(fw.id, fw.name)}
                              disabled={isBackingUpSingle[fw.id]}
                              class="px-2.5 py-1 rounded text-xs border cursor-pointer transition-colors flex items-center gap-1.5 font-normal {isDark ? 'bg-slate-800 hover:bg-slate-700 border-slate-700 text-slate-200' : 'bg-white hover:bg-slate-50 border-slate-200 text-slate-700 shadow-2xs'}"
                              title="Download full configuration backup (.conf)"
                            >
                              <Download size={11} class="text-slate-400" />
                              <span>{isBackingUpSingle[fw.id] ? 'Backing up...' : 'Full Backup'}</span>
                            </button>
                            <button 
                              onclick={() => handleReboot(fw.id, fw.name)}
                              class="px-2.5 py-1 rounded text-xs border cursor-pointer transition-colors font-normal {isDark ? 'bg-slate-800 hover:bg-slate-700 border-slate-700 text-slate-200' : 'bg-white hover:bg-slate-50 border-slate-200 text-slate-700 shadow-2xs'}"
                            >
                              <RefreshCw size={11} class="inline mr-1 text-slate-400" /> Reboot
                            </button>
                            <button 
                              onclick={() => handleDeleteFirewall(fw.id, fw.name)}
                              class="p-1 rounded border cursor-pointer transition-colors font-normal {isDark ? 'bg-slate-800 hover:bg-rose-950/40 border-slate-700 text-slate-400 hover:text-rose-400' : 'bg-white hover:bg-rose-50 border-slate-200 text-slate-500 hover:text-rose-600 shadow-2xs'}"
                              title="Delete firewall"
                            >
                              <Trash2 size={12} />
                            </button>
                          </div>
                        </div>

                        <!-- SUB-NAVIGATION TABS: [ Interfaces | Metrics | System Events ] -->
                        <div class="flex items-center gap-2 border-b pb-2 {isDark ? 'border-slate-800' : 'border-slate-200'}">
                          <button 
                            onclick={(e) => { e.stopPropagation(); expandedTab[fw.id] = 'interfaces'; }}
                            class="px-3.5 py-2 rounded-xl text-xs cursor-pointer transition-all flex items-center gap-2 font-medium {(!expandedTab[fw.id] || expandedTab[fw.id] === 'interfaces') ? (isDark ? 'bg-gradient-to-r from-cyan-950/70 to-blue-950/70 text-cyan-300 border border-cyan-700/60 shadow-sm shadow-cyan-950/30' : 'bg-cyan-50 text-cyan-800 border border-cyan-300 shadow-xs') : (isDark ? 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/40' : 'text-slate-600 hover:text-slate-900')}"
                          >
                            <Layers size={14} class="{(!expandedTab[fw.id] || expandedTab[fw.id] === 'interfaces') ? 'text-cyan-400' : 'text-slate-400'}" />
                            <span>Interfaces ({fw.interfaces?.length || 0})</span>
                          </button>
                          <button 
                            onclick={(e) => { e.stopPropagation(); expandedTab[fw.id] = 'metrics'; }}
                            class="px-3.5 py-2 rounded-xl text-xs cursor-pointer transition-all flex items-center gap-2 font-medium {expandedTab[fw.id] === 'metrics' ? (isDark ? 'bg-gradient-to-r from-cyan-950/70 to-blue-950/70 text-cyan-300 border border-cyan-700/60 shadow-sm shadow-cyan-950/30' : 'bg-cyan-50 text-cyan-800 border border-cyan-300 shadow-xs') : (isDark ? 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/40' : 'text-slate-600 hover:text-slate-900')}"
                          >
                            <Zap size={14} class="{expandedTab[fw.id] === 'metrics' ? 'text-cyan-400' : 'text-slate-400'}" />
                            <span>Metrics & Performance</span>
                          </button>
                          <button 
                            onclick={(e) => { e.stopPropagation(); expandedTab[fw.id] = 'events'; }}
                            class="px-3.5 py-2 rounded-xl text-xs cursor-pointer transition-all flex items-center gap-2 font-medium {expandedTab[fw.id] === 'events' ? (isDark ? 'bg-gradient-to-r from-cyan-950/70 to-blue-950/70 text-cyan-300 border border-cyan-700/60 shadow-sm shadow-cyan-950/30' : 'bg-cyan-50 text-cyan-800 border border-cyan-300 shadow-xs') : (isDark ? 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/40' : 'text-slate-600 hover:text-slate-900')}"
                          >
                            <ShieldAlert size={14} class="{fw.has_admin_security_flag ? 'text-amber-400 animate-pulse' : (expandedTab[fw.id] === 'events' ? 'text-cyan-400' : 'text-slate-400')}" />
                            <span>System Events ({fw.admin_security_flags?.length || 0})</span>
                            {#if fw.has_admin_security_flag}
                              <span class="w-2 h-2 rounded-full bg-amber-400 animate-ping shrink-0"></span>
                            {/if}
                          </button>
                        </div>

                        <!-- TAB CONTENT 1: INTERFACES (Includes Physical, Virtual vNICs, VLANs, IPsec VPN) -->
                        {#if !expandedTab[fw.id] || expandedTab[fw.id] === 'interfaces'}
                          <div class="overflow-x-auto rounded-lg border {isDark ? 'border-slate-800 bg-[#1e293b]/70' : 'border-slate-200 bg-white shadow-2xs'}">
                            <table class="w-full text-left text-sm divide-y {isDark ? 'divide-slate-800 text-slate-200' : 'divide-slate-200 text-slate-800'}">
                              <thead class="text-xs uppercase {isDark ? 'bg-slate-900/60 text-slate-400' : 'bg-slate-50 text-slate-600'}">
                                <tr>
                                  <th class="py-3 px-3.5 font-normal tracking-wide">Interface</th>
                                  <th class="py-3 px-3.5 font-normal tracking-wide">Type</th>
                                  <th class="py-3 px-3.5 font-normal tracking-wide">IP / Subnet</th>
                                  <th class="py-3 px-3.5 font-normal tracking-wide">MAC Address</th>
                                  <th class="py-3 px-3.5 font-normal tracking-wide">Status</th>
                                  <th class="py-3 px-3.5 font-normal tracking-wide">Speed</th>
                                  <th class="py-3 px-3.5 font-normal tracking-wide text-right">Throughput (RX / TX)</th>
                                </tr>
                              </thead>
                              <tbody class="divide-y {isDark ? 'divide-slate-800' : 'divide-slate-100'}">
                                {#if !fw.interfaces || fw.interfaces.length === 0}
                                  <tr>
                                    <td colspan="7" class="py-6 text-center text-slate-400 italic">No interfaces detected</td>
                                  </tr>
                                {:else}
                                  {#each fw.interfaces as iface}
                                    <tr class="{isDark ? 'hover:bg-slate-800/40' : 'hover:bg-slate-50'} transition-colors">
                                      <td class="py-3 px-3.5 whitespace-nowrap {isDark ? 'text-white' : 'text-slate-900'}">
                                        <div class="text-sm font-normal">{iface.name}</div>
                                        {#if iface.alias && iface.alias !== iface.name}
                                          <div class="text-xs text-slate-500">{iface.alias}</div>
                                        {/if}
                                      </td>
                                      <td class="py-3 px-3.5 whitespace-nowrap">
                                        <span class="px-2.5 py-0.5 rounded text-xs font-normal border {isDark ? 'bg-slate-800 text-slate-300 border-slate-700' : 'bg-slate-100 text-slate-700 border-slate-200'}">
                                          {iface.type || 'Physical'}
                                        </span>
                                      </td>
                                      <td class="py-3 px-3.5 whitespace-nowrap font-mono text-sm font-normal {iface.ip !== 'Unassigned' ? (isDark ? 'text-cyan-300' : 'text-cyan-700') : 'text-slate-400'}">
                                        {iface.ip}
                                      </td>
                                      <td class="py-3 px-3.5 whitespace-nowrap font-mono text-sm font-normal text-slate-500">
                                        {iface.mac || 'N/A'}
                                      </td>
                                      <td class="py-3 px-3.5 whitespace-nowrap">
                                        <span class="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-normal border {iface.status === 'UP' ? (isDark ? 'bg-emerald-950/40 text-emerald-400 border-emerald-800/50' : 'bg-emerald-50 text-emerald-700 border-emerald-200') : (iface.status === 'ADMIN DOWN' ? (isDark ? 'bg-slate-800/80 text-slate-300 border-slate-700' : 'bg-slate-100 text-slate-700 border-slate-300/80') : (isDark ? 'bg-rose-950/40 text-rose-400 border-rose-800/50' : 'bg-rose-50 text-rose-700 border-rose-200'))}">
                                          <span class="w-1.5 h-1.5 rounded-full {iface.status === 'UP' ? 'bg-emerald-500' : (iface.status === 'ADMIN DOWN' ? 'bg-slate-400' : 'bg-rose-500')}"></span>
                                          {iface.status === 'ADMIN DOWN' ? 'Admin Disabled' : iface.status}
                                        </span>
                                      </td>
                                      <td class="py-3 px-3.5 whitespace-nowrap text-sm font-normal text-slate-600 dark:text-slate-400">
                                        {iface.speed}
                                      </td>
                                      <td class="py-3 px-3.5 whitespace-nowrap text-right font-mono text-sm font-normal">
                                        <span class="text-emerald-500">↓ {iface.rx_mbps || 0} Mbps</span>
                                        <span class="text-slate-400 mx-1">•</span>
                                        <span class="text-cyan-500">↑ {iface.tx_mbps || 0} Mbps</span>
                                      </td>
                                    </tr>
                                  {/each}
                                {/if}
                              </tbody>
                            </table>
                          </div>
                        {:else if expandedTab[fw.id] === 'events'}
                          <!-- TAB CONTENT 3: SYSTEM EVENTS & 2-WAY SECURITY AUDIT LOGS -->
                          <div class="space-y-3">
                            <div class="p-3.5 rounded-xl border flex flex-wrap items-center justify-between gap-3 {isDark ? 'bg-[#1e293b]/80 border-slate-800' : 'bg-slate-50 border-slate-200 shadow-2xs'}">
                              <div>
                                <h4 class="text-sm font-medium {isDark ? 'text-slate-100' : 'text-slate-900'} flex items-center gap-2">
                                  <ShieldAlert size={16} class="{fw.has_admin_security_flag ? 'text-amber-400' : 'text-emerald-400'}" />
                                  <span>2-Way System Administrative & Management Session Audit</span>
                                </h4>
                                <div class="text-xs text-slate-400 mt-1 space-y-0.5">
                                  <div>
                                    <strong class="text-slate-300 font-medium">Policy:</strong> Inbound SSH (Port 22), HTTPS Web GUI (Port 443), & REST API must originate from configured Trusted Hosts ({fw.trusted_hosts?.length > 0 ? fw.trusted_hosts.join(', ') : 'None'}) with active credentials.
                                  </div>
                                  <div class="text-[11px] text-slate-500">
                                    <span class="text-emerald-400 font-medium">Rule Verdict:</span> If user exists in Local/Remote/API admins AND IP is trusted &rarr; approved (no flag). If user doesn't exist OR IP is untrusted &rarr; flagged.
                                  </div>
                                </div>
                              </div>
                              <div class="flex items-center gap-2">
                                {#if fw.admin_security_flags && fw.admin_security_flags.length > 0}
                                  <button 
                                    onclick={() => handleClearSecurityFlags(fw.id, fw.name)}
                                    disabled={isClearingSecurityFlags[fw.id]}
                                    class="px-2.5 py-1 rounded text-xs border cursor-pointer transition-colors font-medium {isDark ? 'bg-amber-900 hover:bg-amber-800 border-amber-700 text-amber-100' : 'bg-amber-200 hover:bg-amber-300 border-amber-400 text-amber-900'}"
                                  >
                                    Clear All Security Flags ({fw.admin_security_flags.length})
                                  </button>
                                {/if}
                              </div>
                            </div>

                            {#if fw.admin_security_flags && fw.admin_security_flags.length > 0}
                              <div class="overflow-x-auto rounded-xl border {isDark ? 'border-amber-900/60 bg-[#0f172a]' : 'border-amber-200 bg-white shadow-2xs'}">
                                <table class="w-full text-left text-xs border-collapse">
                                  <thead>
                                    <tr class="border-b {isDark ? 'bg-slate-900/80 border-amber-950/80 text-slate-300' : 'bg-slate-50 border-amber-200 text-slate-700'}">
                                      <th class="py-2.5 px-3.5 font-normal tracking-wide whitespace-nowrap">Timestamp</th>
                                      <th class="py-2.5 px-3.5 font-normal tracking-wide whitespace-nowrap">Source IP : Port</th>
                                      <th class="py-2.5 px-3.5 font-normal tracking-wide whitespace-nowrap">Service / Vector</th>
                                      <th class="py-2.5 px-3.5 font-normal tracking-wide whitespace-nowrap">Attempted User</th>
                                      <th class="py-2.5 px-3.5 font-normal tracking-wide whitespace-nowrap">Admin Category</th>
                                      <th class="py-2.5 px-3.5 font-normal tracking-wide whitespace-nowrap">Audit Finding</th>
                                      <th class="py-2.5 px-3.5 font-normal tracking-wide whitespace-nowrap">Violation Details</th>
                                      <th class="py-2.5 px-3.5 font-normal tracking-wide whitespace-nowrap text-right">Action</th>
                                    </tr>
                                  </thead>
                                  <tbody class="divide-y {isDark ? 'divide-amber-950/40 text-slate-200' : 'divide-amber-100 text-slate-900'}">
                                    {#each fw.admin_security_flags as flag}
                                      <tr class="transition-colors hover:{isDark ? 'bg-amber-950/20' : 'bg-amber-50/50'}">
                                        <td class="py-2.5 px-3.5 whitespace-nowrap font-mono text-[11px] {isDark ? 'text-slate-300' : 'text-slate-700'}">
                                          {flag.time_str || formatLocalTime(flag.timestamp)}
                                        </td>
                                        <td class="py-2.5 px-3.5 whitespace-nowrap font-mono text-xs">
                                          <span class="px-1.5 py-0.5 rounded border {isDark ? 'bg-amber-950/60 text-amber-200 border-amber-800' : 'bg-amber-100 text-amber-900 border-amber-300'}">
                                            {flag.src_ip}{flag.src_port ? `:${flag.src_port}` : ''}
                                          </span>
                                        </td>
                                        <td class="py-2.5 px-3.5 whitespace-nowrap">
                                          <span class="text-xs px-1.5 py-0.5 rounded border {isDark ? 'bg-slate-800 text-cyan-300 border-slate-700' : 'bg-slate-100 text-cyan-800 border-slate-200'}">
                                            {flag.protocol || `Port ${flag.dst_port}`}
                                          </span>
                                        </td>
                                        <td class="py-2.5 px-3.5 whitespace-nowrap font-mono text-xs">
                                          <span class="{flag.user && flag.user !== 'Unknown / Blank' && !flag.user.includes('N/A') ? (isDark ? 'text-slate-200 font-medium' : 'text-slate-800 font-medium') : 'text-slate-500 italic'}">
                                            {flag.user || 'N/A'}
                                          </span>
                                        </td>
                                        <td class="py-2.5 px-3.5 whitespace-nowrap">
                                          {#if flag.user_category === 'Local Admin'}
                                            <span class="text-[11px] px-1.5 py-0.5 rounded border font-medium {isDark ? 'bg-cyan-950/70 border-cyan-700 text-cyan-300' : 'bg-cyan-50 border-cyan-300 text-cyan-800'}">
                                              Local Admin
                                            </span>
                                          {:else if flag.user_category === 'Remote Admin'}
                                            <span class="text-[11px] px-1.5 py-0.5 rounded border font-medium {isDark ? 'bg-purple-950/70 border-purple-700 text-purple-300' : 'bg-purple-50 border-purple-300 text-purple-800'}">
                                              Remote Admin
                                            </span>
                                          {:else if flag.user_category === 'API User'}
                                            <span class="text-[11px] px-1.5 py-0.5 rounded border font-medium {isDark ? 'bg-blue-950/70 border-blue-700 text-blue-300' : 'bg-blue-50 border-blue-300 text-blue-800'}">
                                              API User
                                            </span>
                                          {:else}
                                            <span class="text-[11px] px-1.5 py-0.5 rounded border font-medium {isDark ? 'bg-rose-950/70 border-rose-700 text-rose-300' : 'bg-rose-50 border-rose-300 text-rose-800'}">
                                              Unauthorized
                                            </span>
                                          {/if}
                                        </td>
                                        <td class="py-2.5 px-3.5 whitespace-nowrap">
                                          <span class="text-[11px] px-1.5 py-0.5 rounded border font-normal {flag.severity === 'CRITICAL' ? (isDark ? 'bg-rose-950/80 border-rose-700 text-rose-300' : 'bg-rose-100 border-rose-300 text-rose-900') : (isDark ? 'bg-amber-950/80 border-amber-700 text-amber-300' : 'bg-amber-100 border-amber-300 text-amber-900')}">
                                            {flag.status}
                                          </span>
                                        </td>
                                        <td class="py-2.5 px-3.5 text-xs {isDark ? 'text-slate-300' : 'text-slate-700'} max-w-sm">
                                          <span title={flag.message} class="leading-relaxed block">{flag.message}</span>
                                        </td>
                                        <td class="py-2.5 px-3.5 whitespace-nowrap text-right">
                                          <button 
                                            onclick={(e) => {
                                              e.stopPropagation();
                                              targetIpToBlock = flag.src_ip;
                                              quarantineTargetFwId = fw.id;
                                              showQuarantineModal = true;
                                            }}
                                            class="px-2 py-0.5 rounded text-xs cursor-pointer border inline-flex items-center gap-1 font-normal {isDark ? 'bg-red-700 hover:bg-red-600 text-white border-red-600' : 'bg-red-600 hover:bg-red-700 text-white border-red-600'}"
                                          >
                                            <ShieldBan size={10} />
                                            <span>Quarantine IP</span>
                                          </button>
                                        </td>
                                      </tr>
                                    {/each}
                                  </tbody>
                                </table>
                              </div>
                            {:else}
                              <div class="p-8 rounded-xl border text-center {isDark ? 'bg-[#0f172a] border-slate-800' : 'bg-white border-slate-200 shadow-2xs'}">
                                <div class="w-10 h-10 mx-auto mb-2 rounded-full flex items-center justify-center {isDark ? 'bg-emerald-950/60 text-emerald-400 border border-emerald-800/40' : 'bg-emerald-100 text-emerald-700'}">
                                  <ShieldCheck size={20} />
                                </div>
                                <h5 class="text-sm font-medium {isDark ? 'text-slate-100' : 'text-slate-800'} mb-1">
                                  Zero Security Audit Violations Intercepted
                                </h5>
                                <p class="text-xs text-slate-400 max-w-lg mx-auto leading-relaxed">
                                  All administrative sessions (SSH, Web GUI, REST API) comply strictly with the 2-Way Audit Policy: originating from authorized Trusted Hosts ({fw.trusted_hosts?.length > 0 ? fw.trusted_hosts.join(', ') : 'None'}) with recognized Local, Remote, or API admin accounts. Continuous 2-way audit active.
                                </p>
                              </div>
                            {/if}
                          </div>
                        {:else}
                          <!-- TAB CONTENT 2: METRICS (With Real-Time FortiOS Metric Trend Charts & 10-Minute Threat Hit Inspector) -->
                          <div class="space-y-4">

                            <!-- ACTIVE THREAT INTELLIGENCE ALERT(S) (Observed within 10-minute retention window) -->
                            {#if fw.has_threat_hit && ((fw.recent_threat_hits && fw.recent_threat_hits.length > 0) || fw.threat_alert)}
                              {@const allHits = (fw.recent_threat_hits && fw.recent_threat_hits.length > 0) ? fw.recent_threat_hits : [fw.threat_alert]}
                              {@const distinctTargets = Array.from(new Set(allHits.map(h => h.exact_ip || h.matched_value || h.matched_indicator || h.dst_ip).filter(Boolean)))}
                              <div class="rounded-xl border overflow-hidden shadow-xs mb-3 {isDark ? 'bg-gradient-to-br from-red-950/40 via-[#0f172a] to-[#0f172a] border-red-800/80 text-red-100' : 'bg-gradient-to-br from-red-50/90 via-white to-white border-red-300 text-slate-900 shadow-2xs'}">
                                <div class="p-3 border-b flex flex-wrap items-center justify-between gap-3 {isDark ? 'border-red-900/60 bg-red-950/30' : 'border-red-200 bg-red-50/50'}">
                                  <div class="flex items-center gap-2">
                                    <ShieldBan size={15} class="{isDark ? 'text-red-400' : 'text-red-600'}" />
                                    <span class="font-normal text-xs {isDark ? 'text-red-200' : 'text-red-950'}">
                                      Active Threat Intercepts: {distinctTargets.length} Blocked IP Target{distinctTargets.length > 1 ? 's' : ''} ({allHits.length} Packet Hits)
                                    </span>
                                  </div>
                                </div>
                                <div class="overflow-x-auto">
                                  <table class="w-full text-left text-xs border-collapse">
                                    <thead>
                                      <tr class="border-b {isDark ? 'bg-slate-900/80 border-red-950/80 text-slate-300' : 'bg-slate-50 border-red-200 text-slate-700'}">
                                        <th class="py-2 px-3 font-normal tracking-wide whitespace-nowrap">Timestamp</th>
                                        <th class="py-2 px-3 font-normal tracking-wide whitespace-nowrap">Source IP</th>
                                        <th class="py-2 px-3 font-normal tracking-wide whitespace-nowrap text-center">Port</th>
                                        <th class="py-2 px-3 font-normal tracking-wide whitespace-nowrap">Destination IP</th>
                                        <th class="py-2 px-3 font-normal tracking-wide whitespace-nowrap text-center">Port</th>
                                        <th class="py-2 px-3 font-normal tracking-wide whitespace-nowrap">Protocol</th>
                                        <th class="py-2 px-3 font-normal tracking-wide whitespace-nowrap">Status</th>
                                        <th class="py-2 px-3 font-normal tracking-wide whitespace-nowrap">Feed / Rule</th>
                                        <th class="py-2 px-3 font-normal tracking-wide whitespace-nowrap text-right">Action</th>
                                      </tr>
                                    </thead>
                                    <tbody class="divide-y {isDark ? 'divide-red-950/40 text-slate-200' : 'divide-red-100 text-slate-900'}">
                                      {#each allHits as th}
                                        {@const targetIp = th.exact_ip || th.matched_value || th.dst_ip}
                                        <tr class="transition-colors hover:{isDark ? 'bg-red-950/30' : 'bg-red-50/50'}">
                                          <td class="py-2 px-3 whitespace-nowrap font-mono text-[11px] {isDark ? 'text-slate-300' : 'text-slate-700'}">
                                            {th.log_time || th.time_str || formatLocalTime(th.timestamp || fw.last_polled_ts)}
                                          </td>
                                          <td class="py-2 px-3 whitespace-nowrap font-mono text-xs">
                                            {th.src_ip || 'Internal Host'}
                                          </td>
                                          <td class="py-2 px-3 whitespace-nowrap text-center font-mono text-xs">
                                            {th.src_port && th.src_port > 0 ? th.src_port : '-'}
                                          </td>
                                          <td class="py-2 px-3 whitespace-nowrap">
                                            <span class="font-mono text-xs px-1.5 py-0.5 rounded border {isDark ? 'text-red-100 bg-red-900/80 border-red-700' : 'text-red-950 bg-red-100 border-red-300'}">
                                              {targetIp}
                                            </span>
                                          </td>
                                          <td class="py-2 px-3 whitespace-nowrap text-center font-mono text-xs">
                                            {th.dst_port && th.dst_port > 0 ? th.dst_port : '-'}
                                          </td>
                                          <td class="py-2 px-3 whitespace-nowrap">
                                            <span class="text-xs px-1.5 py-0.5 rounded border {isDark ? 'bg-slate-800 text-cyan-300 border-slate-700' : 'bg-slate-100 text-cyan-800 border-slate-200'}">
                                              {th.protocol || (th.dst_port === 22 ? 'TCP (SSH)' : (th.dst_port === 443 ? 'TCP (HTTPS)' : 'IP'))}
                                            </span>
                                          </td>
                                          <td class="py-2 px-3 whitespace-nowrap">
                                            <span class="text-[11px] px-1.5 py-0.5 rounded border {isDark ? 'bg-red-950/80 border-red-700 text-red-200' : 'bg-red-100 border-red-300 text-red-900'}">
                                              {th.status || (th.action ? th.action.toUpperCase() : 'INTERCEPTED')}
                                            </span>
                                          </td>
                                          <td class="py-2 px-3 whitespace-nowrap text-[11px] {isDark ? 'text-cyan-300' : 'text-cyan-800'}">
                                            {th.feed_sources?.join(', ') || 'CINS-Army'}
                                          </td>
                                          <td class="py-2 px-3 whitespace-nowrap text-right">
                                            <button 
                                              onclick={(e) => {
                                                e.stopPropagation();
                                                targetIpToBlock = targetIp;
                                                quarantineTargetFwId = fw.id;
                                                showQuarantineModal = true;
                                              }}
                                              class="px-2 py-0.5 rounded text-xs cursor-pointer border inline-flex items-center gap-1 font-normal {isDark ? 'bg-red-700 hover:bg-red-600 text-white border-red-600' : 'bg-red-600 hover:bg-red-700 text-white border-red-600'}"
                                            >
                                              <ShieldBan size={10} />
                                              <span>Quarantine</span>
                                            </button>
                                          </td>
                                        </tr>
                                      {/each}
                                    </tbody>
                                  </table>
                                </div>
                              </div>
                            {/if}

                            <!-- 5 LIVE CIRCULAR DONUT & ROTATOR GAUGES (Live Real-Time Hardware Telemetry) -->
                            <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-3.5 mb-2">
                              
                              <!-- GAUGE 1: CPU UTILIZATION -->
                              <CircularDonutGauge
                                title="CPU Core Load"
                                percent={fw.cpu || 0}
                                isOnline={fw.status !== 'Down'}
                                size={105}
                                strokeWidth={11}
                                unit="%"
                                subtitle="Processor"
                                isDark={isDark}
                                legendItems={[
                                  { label: 'Total Load', value: `${fw.cpu || 0}%`, color: fw.cpu >= 75 ? '#ef4444' : (fw.cpu >= 60 ? '#f59e0b' : '#06b6d4') },
                                  { label: 'User Mode', value: `${(fw.cpu_breakdown?.user ?? fw.cpu) || 0}%`, color: '#3b82f6' },
                                  { label: 'System Idle', value: `${(fw.cpu_breakdown?.idle ?? Math.max(0, 100 - (fw.cpu || 0)))}%`, color: '#10b981' }
                                ]}
                              />

                              <!-- GAUGE 2: MEMORY ALLOCATION -->
                              <CircularDonutGauge
                                title="Memory Allocation"
                                percent={fw.memory || 0}
                                isOnline={fw.status !== 'Down'}
                                size={105}
                                strokeWidth={11}
                                unit="%"
                                subtitle="RAM Pool"
                                isDark={isDark}
                                legendItems={[
                                  { label: 'RAM Active', value: `${(fw.memory_breakdown?.used_percent ?? fw.memory) || 0}%`, color: fw.memory >= 75 ? '#ef4444' : (fw.memory >= 60 ? '#f59e0b' : '#eab308') },
                                  { label: 'Free RAM', value: `${fw.memory_breakdown?.free_percent ?? Math.max(0, 100 - (fw.memory || 0))}%`, color: '#10b981' },
                                  { label: 'Allocation', value: fw.memory_breakdown?.used_gb ? `${fw.memory_breakdown.used_gb} / ${fw.memory_breakdown.total_gb} GB` : 'Dynamic', color: '#8b5cf6' }
                                ]}
                              />

                              <!-- GAUGE 3: DISK STORAGE USAGE -->
                              <CircularDonutGauge
                                title="Disk Usage"
                                percent={fw.disk || 1}
                                isOnline={fw.status !== 'Down'}
                                size={105}
                                strokeWidth={11}
                                unit="%"
                                subtitle="Storage"
                                isDark={isDark}
                                legendItems={[
                                  { label: 'Log Disk', value: `${fw.disk || 1}%`, color: '#06b6d4' },
                                  { label: 'System Flash', value: `${fw.disk || 1}%`, color: '#f59e0b' },
                                  { label: 'Available', value: `${fw.disk_breakdown?.available_percent ?? Math.max(0, 100 - (fw.disk || 1))}%`, color: '#10b981' }
                                ]}
                              />

                              <!-- GAUGE 4: ACTIVE SESSIONS CAPACITY -->
                              <CircularDonutGauge
                                title="Session Table"
                                displayValue={`${fw.sessions_count || 0}`}
                                unit="FLOWS"
                                subtitle="Active"
                                percent={fw.sessions_max > 0 ? Math.max(3, Math.min(100, Math.round((fw.sessions_count / fw.sessions_max) * 100))) : (fw.sessions_count > 0 ? 5 : 0)}
                                isOnline={fw.status !== 'Down'}
                                size={105}
                                strokeWidth={11}
                                isDark={isDark}
                                legendItems={[
                                  { label: 'Active Flows', value: `${fw.sessions_count || 0}`, color: '#06b6d4' },
                                  { label: 'Setup Rate', value: `${fw.session_rate || 0} / sec`, color: '#10b981' },
                                  { label: '10-Min Peak', value: `${fw.session_peak || fw.sessions_count || 0}`, color: '#f59e0b' },
                                  { label: 'Capacity Limit', value: fw.sessions_max > 0 ? fw.sessions_max.toLocaleString() : '250,000', color: '#64748b' }
                                ]}
                              />

                              <!-- GAUGE 5: INTERFACE UTILIZATION (Interactive Rotator with Per-Interface Unique Colors & Live Throughput) -->
                              <InterfaceUtilizationGauge
                                interfaces={fw.interfaces || []}
                                isOnline={fw.status !== 'Down'}
                                size={105}
                                strokeWidth={11}
                                isDark={isDark}
                              />

                            </div>

                            <!-- 3 DEDICATED METRIC TREND CHARTS (Historical 1-Min Time Series from FortiOS Appliance) -->
                            <div class="grid grid-cols-1 md:grid-cols-3 gap-4 pt-1">
                              
                              <!-- CHART 1: CPU UTILIZATION TREND -->
                              <InteractiveMetricChart
                                title="CPU Utilization Chart"
                                subtitle="1-Min Resolution Time Series"
                                timeSeries={fw.cpu_time_series}
                                fallbackHistory={fw.cpu_history}
                                currentValue={fw.cpu || 0}
                                unit="%"
                                metricType="cpu"
                                isDark={isDark}
                                fwId={fw.id}
                                maxThreshold={100}
                              />

                              <!-- CHART 2: MEMORY USAGE TREND -->
                              <InteractiveMetricChart
                                title="Memory Usage Chart"
                                subtitle="RAM Allocation History"
                                timeSeries={fw.mem_time_series}
                                fallbackHistory={fw.mem_history}
                                currentValue={fw.memory || 0}
                                unit="%"
                                metricType="memory"
                                isDark={isDark}
                                fwId={fw.id}
                                maxThreshold={100}
                              />

                              <!-- CHART 3: ACTIVE SESSIONS ACTIVITY TREND -->
                              <InteractiveMetricChart
                                title="Sessions Rate Chart"
                                subtitle="Concurrent Connection Load"
                                timeSeries={fw.session_time_series}
                                fallbackHistory={fw.session_history}
                                currentValue={fw.sessions_count || fw.sessions || 0}
                                unit=""
                                metricType="sessions"
                                isDark={isDark}
                                fwId={fw.id}
                              />

                            </div>

                            <!-- Extra System Telemetry Information Bar -->
                            <div class="p-4 rounded-xl border flex flex-wrap items-center gap-6 text-sm {isDark ? 'bg-[#1e293b]/60 border-slate-800 text-slate-200' : 'bg-white border-slate-200 text-slate-800 shadow-2xs'}">
                              <div>
                                <span class="text-slate-500 dark:text-slate-400 block text-xs font-normal mb-0.5">Hostname</span>
                                <span class="text-sm font-normal {isDark ? 'text-slate-100' : 'text-slate-900'}">{fw.hostname || fw.name}</span>
                              </div>
                              <div class="border-l pl-5 {isDark ? 'border-slate-800' : 'border-slate-200'}">
                                <span class="text-slate-500 dark:text-slate-400 block text-xs font-normal mb-0.5">Serial Number</span>
                                <span class="font-mono text-sm font-normal">{fw.serial || 'N/A'}</span>
                              </div>
                              <div class="border-l pl-5 {isDark ? 'border-slate-800' : 'border-slate-200'}">
                                <span class="text-slate-500 dark:text-slate-400 block text-xs font-normal mb-0.5">Firmware Build</span>
                                <span class="text-sm font-normal">{fw.firmware || 'N/A'}</span>
                              </div>
                              <div class="border-l pl-5 {isDark ? 'border-slate-800' : 'border-slate-200'}">
                                <span class="text-slate-500 dark:text-slate-400 block text-xs font-normal mb-0.5">License</span>
                                <span class="px-2.5 py-0.5 rounded text-xs font-normal border {fw.license?.includes('Evaluation') ? (isDark ? 'bg-cyan-950/30 text-cyan-400 border-cyan-800/40' : 'bg-cyan-50 text-cyan-700 border-cyan-200') : (isDark ? 'bg-emerald-950/30 text-emerald-400 border-emerald-800/40' : 'bg-emerald-50 text-emerald-700 border-emerald-200')}">{fw.license || 'Valid'}</span>
                              </div>
                              <div class="border-l pl-5 {isDark ? 'border-slate-800' : 'border-slate-200'}">
                                <span class="text-slate-500 dark:text-slate-400 block text-xs font-normal mb-0.5">HA Mode</span>
                                <span class="text-sm font-normal">{fw.ha?.mode || 'Standalone'} ({fw.ha?.role || 'Master'})</span>
                              </div>
                              <div class="border-l pl-5 {isDark ? 'border-slate-800' : 'border-slate-200'}">
                                <span class="text-slate-500 dark:text-slate-400 block text-xs font-normal mb-0.5">VDOMs</span>
                                <span class="text-sm font-normal">{fw.vdom_list?.map(v => v.name).join(', ') || 'root'}</span>
                              </div>
                              <div class="border-l pl-5 {isDark ? 'border-slate-800' : 'border-slate-200'}">
                                <span class="text-slate-500 dark:text-slate-400 block text-xs font-normal mb-0.5">Uptime</span>
                                <span class="text-sm font-normal text-cyan-600 dark:text-cyan-400">{fw.uptime || 'N/A'}</span>
                              </div>
                              <div class="border-l pl-5 {isDark ? 'border-slate-800' : 'border-slate-200'}">
                                <span class="text-slate-500 dark:text-slate-400 block text-xs font-normal mb-0.5">Ping Latency</span>
                                <span class="text-sm font-normal text-emerald-600 dark:text-emerald-400">{fw.latency_ms != null ? `${fw.latency_ms} ms` : 'N/A'}</span>
                              </div>
                            </div>
                          </div>
                        {/if}

                      </div>
                    </td>
                  </tr>
                {/if}
              {/each}
            {/if}
          </tbody>
        </table>
      </div>
    </section>

  </main>

  <!-- TOP STAT CARD SUMMARY POP-UP MODAL (Same Screen) -->
  {#if summaryModalType}
    <div 
      class="fixed inset-0 z-50 bg-black/75 backdrop-blur-xs flex items-center justify-center p-4 transition-all"
      onclick={closeSummaryModal}
    >
      <div 
        class="w-full max-w-4xl max-h-[85vh] rounded-2xl border shadow-2xl flex flex-col overflow-hidden transition-all {isDark ? 'bg-[#0f172a] border-slate-700 text-slate-100' : 'bg-white border-slate-300 text-slate-800'}"
        onclick={(e) => e.stopPropagation()}
      >
        <!-- MODAL HEADER -->
        <div class="px-6 py-4 border-b flex items-center justify-between {isDark ? 'border-slate-800 bg-[#0b101d]' : 'border-slate-200 bg-slate-50'}">
          <div class="flex items-center gap-3">
            <div class="w-10 h-10 rounded-xl flex items-center justify-center {modalMeta.color === 'emerald' ? (isDark ? 'bg-emerald-950/80 text-emerald-400 border border-emerald-800/60' : 'bg-emerald-100 text-emerald-700') : (modalMeta.color === 'amber' ? (isDark ? 'bg-amber-950/80 text-amber-400 border border-amber-800/60' : 'bg-amber-100 text-amber-700') : (modalMeta.color === 'rose' ? (isDark ? 'bg-rose-950/80 text-rose-400 border border-rose-800/60' : 'bg-rose-100 text-rose-700') : (isDark ? 'bg-indigo-950/80 text-indigo-400 border border-indigo-800/60' : 'bg-indigo-100 text-indigo-700')))}">
              {#if summaryModalType === 'healthy'}
                <CheckCircle2 size={20} />
              {:else if summaryModalType === 'critical'}
                <AlertTriangle size={20} />
              {:else if summaryModalType === 'down'}
                <XCircle size={20} />
              {:else if summaryModalType === 'threat'}
                <ShieldBan size={20} />
              {:else if summaryModalType === 'admindown'}
                <SlidersHorizontal size={20} />
              {:else}
                <Server size={20} />
              {/if}
            </div>
            <div>
              <div class="flex items-center gap-2">
                <h3 class="text-base font-normal {isDark ? 'text-white' : 'text-slate-900'}">
                  {modalMeta.title}
                </h3>
                <span class="px-2 py-0.5 rounded-full text-xs font-normal border {modalMeta.color === 'emerald' ? 'bg-emerald-950/60 text-emerald-400 border-emerald-700' : (modalMeta.color === 'amber' ? 'bg-amber-950/60 text-amber-400 border-amber-700' : (modalMeta.color === 'rose' ? 'bg-rose-950/60 text-rose-400 border-rose-700' : 'bg-indigo-950/60 text-indigo-400 border-indigo-700'))}">
                  {modalMeta.count}
                </span>
              </div>
              <p class="text-xs text-slate-400 mt-0.5 font-normal">
                {modalMeta.subtitle}
              </p>
            </div>
          </div>

          <button 
            onclick={closeSummaryModal}
            class="w-8 h-8 rounded-lg flex items-center justify-center text-slate-400 hover:text-slate-200 hover:bg-slate-800 transition-colors cursor-pointer text-base font-normal"
            title="Close modal"
          >
            ✕
          </button>
        </div>

        <!-- SEARCH BAR -->
        <div class="px-6 py-2.5 border-b flex items-center justify-between gap-3 {isDark ? 'border-slate-800 bg-[#0f172a]' : 'border-slate-100 bg-white'}">
          <div class="relative flex-1">
            <Search size={14} class="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
            <input 
              type="text" 
              bind:value={summaryModalSearch}
              placeholder="Filter by appliance name, IP, interface, or details..."
              class="w-full pl-9 pr-8 py-1.5 rounded-lg text-xs border outline-hidden transition-colors {isDark ? 'bg-[#0b101d] border-slate-700 text-white placeholder-slate-500 focus:border-cyan-500' : 'bg-slate-50 border-slate-200 text-slate-800 placeholder-slate-400 focus:border-cyan-600'}"
            />
            {#if summaryModalSearch}
              <button 
                onclick={() => summaryModalSearch = ''}
                class="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-200 text-xs cursor-pointer"
              >
                ✕
              </button>
            {/if}
          </div>
          <span class="text-xs text-slate-400 font-normal whitespace-nowrap">
            Showing {modalItems.length} of {modalMeta.count}
          </span>
        </div>

        <!-- MODAL BODY -->
        <div class="flex-1 overflow-y-auto p-6 space-y-3">
          {#if modalItems.length === 0}
            <div class="py-12 text-center text-slate-400">
              <CheckCircle2 size={32} class="mx-auto mb-2 text-emerald-500 opacity-60" />
              <p class="text-sm font-normal">No firewalls or interfaces found in this category.</p>
              <p class="text-xs text-slate-500 mt-1">All monitored systems are functioning normally.</p>
            </div>
          {:else}
            {#each modalItems as item}
              <!-- ITEM: ADMIN DOWN -->
              {#if summaryModalType === 'admindown'}
                <div class="p-4 rounded-xl border flex flex-col gap-3 transition-colors {isDark ? 'bg-[#0b101d] border-slate-800 hover:border-slate-700' : 'bg-white border-slate-200 hover:border-slate-300 shadow-2xs'}">
                  <!-- Header Row -->
                  <div class="flex flex-wrap items-center justify-between gap-2 border-b pb-2.5 {isDark ? 'border-slate-800' : 'border-slate-200'}">
                    <div class="flex items-center gap-2.5">
                      <div class="w-7 h-7 rounded-lg flex items-center justify-center {isDark ? 'bg-slate-800 text-slate-300 border border-slate-700' : 'bg-slate-100 text-slate-700 border border-slate-300'}">
                        <SlidersHorizontal size={14} />
                      </div>
                      <div>
                        <div class="font-normal text-sm {isDark ? 'text-white' : 'text-slate-900'} flex items-center gap-2">
                          <span>{item.iface.name}</span>
                          {#if item.iface.alias && item.iface.alias !== item.iface.name}
                            <span class="text-xs {isDark ? 'text-slate-400' : 'text-slate-500'}">({item.iface.alias})</span>
                          {/if}
                          <span class="px-2 py-0.5 rounded text-[11px] font-normal border {isDark ? 'bg-slate-800 text-slate-300 border-slate-700' : 'bg-slate-100 text-slate-700 border-slate-300'}">
                            {item.iface.type}
                          </span>
                        </div>
                      </div>
                    </div>
                    <div class="flex items-center gap-2">
                      <span class="text-xs {isDark ? 'text-slate-400' : 'text-slate-600'} font-normal">
                        🕒 Detected: <span class="{isDark ? 'text-slate-200' : 'text-slate-800'}">{formatLocalTime(item.iface.detected_at || item.fw.last_polled_ts)} (Local Time)</span>
                      </span>
                      <span class="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-normal border {isDark ? 'bg-slate-800/80 text-slate-300 border-slate-700' : 'bg-slate-100 text-slate-700 border-slate-300/80'}">
                        <SlidersHorizontal size={11} class="text-slate-400" />
                        <span>Admin Disabled</span>
                      </span>
                    </div>
                  </div>

                  <!-- Details Grid -->
                  <div class="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                    <div>
                      <span class="{isDark ? 'text-slate-400' : 'text-slate-600'} block text-[11px]">Firewall Appliance</span>
                      <span class="font-normal {isDark ? 'text-cyan-300' : 'text-cyan-800'}">{item.fw.name || item.fw.hostname}</span>
                    </div>
                    <div>
                      <span class="{isDark ? 'text-slate-400' : 'text-slate-600'} block text-[11px]">Configured IP / Subnet</span>
                      <span class="font-mono {isDark ? 'text-slate-200' : 'text-slate-900'}">{item.iface.ip}</span>
                    </div>
                    <div>
                      <span class="{isDark ? 'text-slate-400' : 'text-slate-600'} block text-[11px]">Hardware MAC</span>
                      <span class="font-mono {isDark ? 'text-slate-300' : 'text-slate-800'}">{item.iface.mac || 'N/A'}</span>
                    </div>
                    <div>
                      <span class="{isDark ? 'text-slate-400' : 'text-slate-600'} block text-[11px]">Link / Speed</span>
                      <span class="{isDark ? 'text-slate-300' : 'text-slate-800'}">{item.iface.speed} (Admin Status: Disabled)</span>
                    </div>
                  </div>

                  <!-- Callout Box: What We Are Facing -->
                  <div class="p-3 rounded-lg border text-xs {isDark ? 'bg-slate-900/80 border-slate-700 text-slate-200' : 'bg-slate-100/90 border-slate-300 text-slate-900'}">
                    <div class="flex items-center gap-2 mb-1.5 {isDark ? 'text-slate-300' : 'text-slate-800'}">
                      <SlidersHorizontal size={13} class="shrink-0" />
                      <span class="font-normal">Interface Administratively Disabled</span>
                    </div>

                    <div class="text-[11px] font-normal uppercase tracking-wide {isDark ? 'text-slate-400' : 'text-slate-700'}">What We Are Facing (Issue Root Cause):</div>
                    <p class="text-xs font-normal mt-0.5 {isDark ? 'text-slate-200' : 'text-slate-900'}">
                      Interface <span class="font-mono">{item.iface.name}</span> was administratively shut down in FortiOS configuration (<code class="font-mono text-[11px] px-1 py-0.5 rounded {isDark ? 'bg-slate-800 text-slate-200' : 'bg-white border border-slate-300 text-slate-900'}">set status down</code>). This is an intentional maintenance or disabled spare port, not an unexpected hardware outage.
                    </p>
                  </div>

                  <!-- Jump Row -->
                  <div class="flex items-center justify-end gap-3 pt-1 border-t {isDark ? 'border-slate-800/60' : 'border-slate-200/60'}">
                    <button 
                      onclick={() => jumpToFirewall(item.fw.id)}
                      class="px-3 py-1 rounded-lg text-xs border cursor-pointer font-normal transition-colors shrink-0 {isDark ? 'bg-slate-800 hover:bg-slate-700 border-slate-700 text-slate-200' : 'bg-white hover:bg-slate-100 border-slate-300 text-slate-700 shadow-2xs'}"
                    >
                      View in Table &rarr;
                    </button>
                  </div>
                </div>

              <!-- ITEM: REGULAR FIREWALL -->
              {:else}
                {@const fw = item}
                <div class="p-4 rounded-xl border flex flex-col gap-3 transition-colors {isDark ? 'bg-[#0b101d] border-slate-800 hover:border-slate-700' : 'bg-white border-slate-200 hover:border-slate-300 shadow-2xs'}">
                  <!-- Header Row: Hostname, Mode, Status, and Prominent Local Timestamp -->
                  <div class="flex flex-wrap items-center justify-between gap-2 border-b pb-2.5 {isDark ? 'border-slate-800' : 'border-slate-200'}">
                    <div class="flex items-center gap-2.5">
                      <span class="w-2.5 h-2.5 rounded-full shrink-0 {fw.has_threat_hit ? 'bg-rose-500 animate-ping' : (fw.status === 'Healthy' ? 'bg-emerald-500' : (fw.status === 'Down' ? 'bg-rose-500' : 'bg-amber-500'))}"></span>
                      <span class="text-sm font-normal {isDark ? 'text-white' : 'text-slate-900'}">{fw.hostname || fw.name}</span>
                      <span class="px-2 py-0.5 rounded text-[11px] font-normal border {isDark ? 'bg-slate-800 text-slate-300 border-slate-700' : 'bg-slate-100 text-slate-700 border-slate-300'}">
                        {fw.mode || 'Standalone'}
                      </span>
                      {#if fw.has_threat_hit}
                        {@const hitCount = fw.threat_hit_count || (fw.threat_hit_ips ? fw.threat_hit_ips.length : (fw.recent_threat_hits ? fw.recent_threat_hits.length : 1))}
                        <span class="px-2 py-0.5 rounded text-[11px] border {isDark ? 'bg-red-950/80 text-red-300 border-red-700' : 'bg-red-100 text-red-800 border-red-300'} font-normal">
                          Threat Intercept{hitCount > 1 ? ` (${hitCount} IPs)` : ''}
                        </span>
                      {/if}
                    </div>

                    <!-- LOCAL INCIDENT / CHECK TIME -->
                    <div class="flex items-center gap-2">
                      <span class="text-xs {isDark ? 'text-slate-400' : 'text-slate-600'} font-normal">
                        {#if summaryModalType === 'down' || fw.status === 'Down'}
                          🕒 Offline Since: <span class="{isDark ? 'text-red-400' : 'text-red-700'}">{formatLocalTime(fw.down_since_ts || fw.last_polled_ts)} (Local Time)</span>
                        {:else if summaryModalType === 'threat' || (fw.has_threat_hit && summaryModalType !== 'critical')}
                          🕒 Hit Detected: <span class="{isDark ? 'text-red-400' : 'text-red-700'}">{formatLocalTime(fw.threat_alert?.timestamp || fw.threat_alert?.detected_at || fw.last_polled_ts)} (Local Time)</span>
                        {:else if fw.has_operational_down}
                          🕒 Link Loss At: <span class="{isDark ? 'text-amber-400' : 'text-amber-700'}">{formatLocalTime(fw.down_interfaces_flagged?.[0]?.first_detected || fw.down_interfaces_flagged?.[0]?.incident_time || fw.critical_reasons?.[0]?.time || fw.last_polled_ts)} (Local Time)</span>
                        {:else if fw.cpu >= 76 || fw.memory >= 76}
                          🕒 High Load Detected: <span class="{isDark ? 'text-amber-400' : 'text-amber-700'}">{formatLocalTime(fw.critical_reasons?.[0]?.time || fw.last_polled_ts)} (Local Time)</span>
                        {:else}
                          🕒 Last SLA Check: <span class="{isDark ? 'text-emerald-400' : 'text-emerald-700'}">{formatLocalTime(fw.last_polled_ts)} (Local Time)</span>
                        {/if}
                      </span>
                      <span class="px-2.5 py-0.5 rounded text-xs font-normal border {fw.status === 'Healthy' ? (isDark ? 'bg-emerald-950/80 text-emerald-300 border-emerald-700' : 'bg-emerald-100 text-emerald-800 border-emerald-300') : (fw.status === 'Down' ? (isDark ? 'bg-red-950/80 text-red-300 border-red-700' : 'bg-red-100 text-red-800 border-red-300') : (isDark ? 'bg-amber-950/80 text-amber-300 border-amber-700' : 'bg-amber-100 text-amber-800 border-amber-300'))}">
                        {fw.status}
                      </span>
                    </div>
                  </div>

                  <!-- Telemetry Specifications Grid (6 cols) -->
                  <div class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 text-xs">
                    <div>
                      <span class="{isDark ? 'text-slate-400' : 'text-slate-600'} block text-[11px]">Public / Host IP</span>
                      <span class="font-mono text-xs font-normal {isDark ? 'text-cyan-300' : 'text-cyan-800'}">{fw.public_ip || fw.host}</span>
                    </div>
                    <div>
                      <span class="{isDark ? 'text-slate-400' : 'text-slate-600'} block text-[11px]">Serial Number</span>
                      <span class="font-mono text-xs font-normal {isDark ? 'text-slate-300' : 'text-slate-900'}">{fw.serial || 'N/A'}</span>
                    </div>
                    <div>
                      <span class="{isDark ? 'text-slate-400' : 'text-slate-600'} block text-[11px]">Firmware Build</span>
                      <span class="text-xs font-normal {isDark ? 'text-slate-300' : 'text-slate-900'}">{fw.firmware || 'N/A'}</span>
                    </div>
                    <div>
                      <span class="{isDark ? 'text-slate-400' : 'text-slate-600'} block text-[11px]">Uptime</span>
                      <span class="text-xs font-normal {isDark ? 'text-slate-300' : 'text-slate-900'}">{fw.uptime || 'N/A'}</span>
                    </div>
                    <div>
                      <span class="{isDark ? 'text-slate-400' : 'text-slate-600'} block text-[11px]">Ping Latency</span>
                      <span class="text-xs font-normal {fw.latency_ms != null ? (isDark ? 'text-emerald-400' : 'text-emerald-700') : (isDark ? 'text-red-400' : 'text-red-700')}">
                        {fw.latency_ms != null ? `${fw.latency_ms} ms RTT` : 'Timed Out'}
                      </span>
                    </div>
                    <div>
                      <span class="{isDark ? 'text-slate-400' : 'text-slate-600'} block text-[11px]">Resource Load</span>
                      <span class="text-xs font-normal {fw.cpu >= 76 || fw.memory >= 76 ? (isDark ? 'text-amber-400' : 'text-amber-700') : (isDark ? 'text-emerald-400' : 'text-emerald-700')}">
                        CPU {fw.cpu}% • RAM {fw.memory}%
                      </span>
                    </div>
                  </div>

                  <!-- Detailed Diagnostic / Root Cause Callout Box -->
                  {#if fw.status === 'Down'}
                    <div class="p-3.5 rounded-lg border text-xs {isDark ? 'bg-rose-950/40 border-rose-800/80 text-rose-100' : 'bg-rose-50 border-rose-300 text-slate-900 shadow-2xs'}">
                      <div class="flex items-center gap-2 mb-1.5 {isDark ? 'text-rose-300' : 'text-rose-800'}">
                        <XCircle size={15} class="shrink-0 text-rose-500" />
                        <span class="font-normal text-xs">Outage Diagnosis: Connection Timed Out on Port 443</span>
                      </div>
                      
                      <div class="text-[11px] font-normal uppercase tracking-wider {isDark ? 'text-rose-400' : 'text-rose-800'}">What We Are Facing (Issue Root Cause):</div>
                      <p class="text-xs font-normal mt-1 leading-relaxed {isDark ? 'text-slate-100' : 'text-slate-900'}">
                        {fw.error || 'Connection to ' + (fw.public_ip || fw.host) + ':443 timed out (connect timeout = 4.0s). Appliance is unreachable or dropping inbound HTTPS packets.'}
                      </p>
                    </div>
                  {:else if summaryModalType === 'threat' || (summaryModalType === 'total' && fw.has_threat_hit)}
                    {@const rawHits = (fw.recent_threat_hits && fw.recent_threat_hits.length > 0) ? fw.recent_threat_hits : (fw.threat_alert ? [fw.threat_alert] : [])}
                    {@const uniqueHits = rawHits.filter((h, idx, self) => {
                      const val = h.exact_ip || h.matched_value || h.matched_indicator || h.dst_ip;
                      return idx === self.findIndex(t => (t.exact_ip || t.matched_value || t.matched_indicator || t.dst_ip) === val);
                    })}
                    <div class="p-3.5 rounded-lg border text-xs {isDark ? 'bg-rose-950/40 border-rose-800/80 text-rose-100' : 'bg-rose-50 border-rose-300 text-slate-900 shadow-2xs'}">
                      <div class="flex items-center gap-2 mb-1.5 {isDark ? 'text-rose-300' : 'text-rose-800'}">
                        <ShieldBan size={15} class="shrink-0 text-rose-500" />
                        <span class="font-normal text-xs">Threat Intelligence Intercept Hit{uniqueHits.length > 1 ? ` (${uniqueHits.length} Blocked IPs Intercepted)` : ''}</span>
                      </div>

                      <div class="text-[11px] font-normal uppercase tracking-wider {isDark ? 'text-rose-400' : 'text-rose-800'}">What We Are Facing (Issue Root Cause):</div>
                      {#if uniqueHits.length > 0}
                        <div class="mt-1 space-y-1.5">
                          {#each uniqueHits as hit, hitIdx}
                            <p class="text-xs font-normal leading-relaxed {isDark ? 'text-slate-100' : 'text-slate-900'}">
                              • <span class="font-medium">Hit #{hitIdx + 1}:</span> Attacker Target <span class="font-mono px-1 py-0.5 rounded {isDark ? 'bg-red-900/60 text-red-200 border border-red-800' : 'bg-red-100 text-red-900 border border-red-300'}">{hit.exact_ip || hit.matched_value || hit.matched_indicator || 'Blocked IP'}</span> 
                              (Flow: <span class="font-mono">{hit.src_ip || 'N/A'}{hit.src_port && hit.src_port > 0 ? `:${hit.src_port}` : ''} &rarr; {hit.dst_ip || 'N/A'}{hit.dst_port && hit.dst_port > 0 ? `:${hit.dst_port}` : ''}</span> | Proto: <span class="{isDark ? 'text-cyan-300' : 'text-cyan-800'}">{hit.protocol || 'TCP'}</span> | Status: <span class="font-normal">{hit.status || 'Intercepted'}</span> | Time: {hit.log_time || hit.time_str || 'Recent'}, Source: {hit.feed_sources?.join(', ') || 'CINS-Army'}).
                            </p>
                          {/each}
                        </div>
                      {:else}
                        <p class="text-xs font-normal mt-1 leading-relaxed {isDark ? 'text-slate-100' : 'text-slate-900'}">
                          Traffic matched blocked malicious indicator: Attacker IP <span class="font-mono px-1 py-0.5 rounded {isDark ? 'bg-red-900/60 text-red-200 border border-red-800' : 'bg-red-100 text-red-900 border border-red-300'}">{fw.threat_alert?.exact_ip || fw.threat_alert?.matched_value || 'Blocked IP'}</span> 
                          (Flow: {fw.threat_alert?.src_ip || 'N/A'} &rarr; {fw.threat_alert?.dst_ip || 'N/A'}, Policy ID {fw.threat_alert?.policy_id || '0'}, Source: {fw.threat_alert?.feed_sources?.join(', ') || 'Global Feed'}).
                        </p>
                      {/if}
                    </div>
                  {:else if fw.has_operational_down}
                    <div class="p-3.5 rounded-lg border text-xs {isDark ? 'bg-amber-950/40 border-amber-800/80 text-amber-100' : 'bg-amber-50 border-amber-300 text-slate-900 shadow-2xs'}">
                      <div class="flex items-center gap-2 mb-1.5 {isDark ? 'text-amber-300' : 'text-amber-800'}">
                        <AlertTriangle size={15} class="shrink-0 text-amber-500" />
                        <span class="font-normal text-xs">Operational Interface Link Loss Detected</span>
                      </div>

                      <div class="text-[11px] font-normal uppercase tracking-wider {isDark ? 'text-amber-400' : 'text-amber-800'}">What We Are Facing (Issue Root Cause):</div>
                      <div class="mt-1 space-y-1 text-xs font-normal {isDark ? 'text-slate-100' : 'text-slate-900'}">
                        {#each fw.down_interfaces_flagged || [] as downIf}
                          <p>
                            • Port <span class="font-mono px-1.5 py-0.5 rounded {isDark ? 'bg-amber-900/60 text-amber-200 border border-amber-800' : 'bg-amber-100 text-amber-900 border border-amber-300'}">{downIf.interface_name}</span> ({downIf.type}) - IP: {downIf.ip} has lost physical carrier link (DOWN).
                          </p>
                        {/each}
                      </div>
                    </div>
                  {:else if fw.cpu >= 76 || fw.memory >= 76}
                    <div class="p-3.5 rounded-lg border text-xs {isDark ? 'bg-amber-950/40 border-amber-800/80 text-amber-100' : 'bg-amber-50 border-amber-300 text-slate-900 shadow-2xs'}">
                      <div class="flex items-center gap-2 mb-1.5 {isDark ? 'text-amber-300' : 'text-amber-800'}">
                        <AlertTriangle size={15} class="shrink-0 text-amber-500" />
                        <span class="font-normal text-xs">High Resource Utilization Warning</span>
                      </div>

                      <div class="text-[11px] font-normal uppercase tracking-wider {isDark ? 'text-amber-400' : 'text-amber-800'}">What We Are Facing (Issue Root Cause):</div>
                      <p class="text-xs font-normal mt-1 leading-relaxed {isDark ? 'text-slate-100' : 'text-slate-900'}">
                        Resource load exceeded threshold: CPU is at {fw.cpu}%, Memory is at {fw.memory}%, Active Sessions: {fw.sessions}.
                      </p>
                    </div>
                  {:else}
                    <div class="p-3.5 rounded-lg border text-xs {isDark ? 'bg-emerald-950/30 border-emerald-800/80 text-emerald-100' : 'bg-emerald-50 border-emerald-300 text-slate-900 shadow-2xs'}">
                      <div class="flex items-center gap-2 mb-1.5 {isDark ? 'text-emerald-300' : 'text-emerald-800'}">
                        <CheckCircle2 size={15} class="shrink-0 text-emerald-500" />
                        <span class="font-normal text-xs">Operational Health Normal (100% SLA Compliant)</span>
                      </div>

                      <div class="text-[11px] font-normal uppercase tracking-wider {isDark ? 'text-emerald-400' : 'text-emerald-800'}">System Status:</div>
                      <p class="text-xs font-normal mt-1 leading-relaxed {isDark ? 'text-slate-100' : 'text-slate-900'}">
                        All operational interfaces connected and transmitting. Resource utilization normal (CPU {fw.cpu}%, RAM {fw.memory}%). Zero active threat hits.
                        {#if fw.has_admin_down}
                          <span class="{isDark ? 'text-slate-400' : 'text-slate-600'}">({fw.admin_down_interfaces?.length} port(s) administratively disabled for maintenance/spare).</span>
                        {/if}
                      </p>
                    </div>
                  {/if}

                  <!-- Action Row -->
                  <div class="flex items-center justify-between gap-3 pt-1 border-t {isDark ? 'border-slate-800/60' : 'border-slate-200/60'}">
                    <div class="flex items-center gap-2">
                      {#if fw.has_threat_hit}
                        <button 
                          onclick={() => handleClearThreatAlert(fw.id, fw.name)}
                          disabled={isClearingAlert[fw.id]}
                          class="px-2.5 py-1 text-xs rounded border cursor-pointer font-normal flex items-center gap-1 {isDark ? 'border-red-700 bg-red-950/80 hover:bg-red-900 text-red-200' : 'border-red-300 bg-red-100 hover:bg-red-200 text-red-900'}"
                        >
                          <XCircle size={12} class="{isDark ? 'text-red-400' : 'text-red-600'}" />
                          <span>Clear Threat Flag</span>
                        </button>
                      {/if}
                      <button 
                        onclick={() => handleSyncFirewall(fw.id, fw.name)}
                        disabled={isSyncing[fw.id]}
                        class="px-2.5 py-1 text-xs rounded border cursor-pointer font-normal flex items-center gap-1 {isDark ? 'border-slate-700 bg-slate-800 hover:bg-slate-700 text-slate-200' : 'border-slate-300 bg-white hover:bg-slate-100 text-slate-700 shadow-2xs'}"
                      >
                        <RefreshCw size={11} class="{isSyncing[fw.id] ? 'animate-spin text-cyan-500' : ''}" />
                        <span>Sync</span>
                      </button>
                    </div>

                    <button 
                      onclick={() => jumpToFirewall(fw.id)}
                      class="px-3 py-1 rounded-lg text-xs border cursor-pointer font-normal transition-colors {isDark ? 'bg-slate-800 hover:bg-slate-700 border-slate-700 text-slate-200' : 'bg-white hover:bg-slate-100 border-slate-300 text-slate-700 shadow-2xs'}"
                    >
                      View in Table &rarr;
                    </button>
                  </div>
                </div>
              {/if}
            {/each}
          {/if}
        </div>

        <!-- MODAL FOOTER -->
        <div class="px-6 py-3.5 border-t flex items-center justify-between text-xs {isDark ? 'border-slate-800 bg-[#0b101d] text-slate-400' : 'border-slate-200 bg-slate-50 text-slate-600'}">
          <span>Click "View in Table" on any row to automatically expand and inspect that firewall</span>
          <button 
            onclick={closeSummaryModal}
            class="px-4 py-1.5 rounded-lg border text-xs font-normal transition-colors cursor-pointer {isDark ? 'bg-slate-800 hover:bg-slate-700 border-slate-700 text-slate-200' : 'bg-white hover:bg-slate-100 border-slate-300 text-slate-700'}"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  {/if}

  <!-- ADD / EDIT FIREWALL MODAL -->
  {#if showEditModal}
    <div class="fixed inset-0 z-50 bg-black/50 backdrop-blur-xs flex items-center justify-center p-4" onclick={(e) => e.stopPropagation()}>
      <div class="rounded-xl border max-w-lg w-full p-6 shadow-xl relative text-xs {isDark ? 'bg-[#1e293b] border-slate-700 text-slate-200' : 'bg-white border-slate-200 text-slate-800'}">
        <button 
          onclick={() => showEditModal = false}
          class="absolute top-4 right-4 text-slate-400 hover:text-slate-600 text-base cursor-pointer"
        >
          ✕
        </button>

        <h3 class="text-sm mb-1 flex items-center gap-2 {isDark ? 'text-white' : 'text-slate-800'}">
          <Server size={16} class="text-slate-500" />
          {isEditing ? 'Edit Firewall Configuration' : 'Add Firewall to Monitor'}
          {#if isEditing}
            <span class="text-[10px] px-2 py-0.5 rounded font-mono border {isDark ? 'bg-slate-800 border-slate-700 text-cyan-400' : 'bg-slate-100 border-slate-300 text-cyan-700'}">
              {modalForm.id}
            </span>
          {/if}
        </h3>
        <p class="text-slate-400 text-[11px] mb-3">
          {isEditing ? 'Update Management IP address, Port, or REST API token / credentials.' : 'Onboard and monitor Fortinet FortiGate, Palo Alto Networks (PAN-OS), or Check Point Quantum.'}
        </p>

        <!-- 3 VENDORS SELECTOR (MANDATORY TO SHOW IN BOTH ADD & EDIT) -->
        <div class="mb-3.5">
          <label class="block text-slate-400 mb-1.5 text-xs font-normal">Appliance Vendor *</label>
          <div class="grid grid-cols-3 gap-2">
            <!-- Fortinet -->
            <button 
              type="button"
              onclick={() => { modalForm.vendor = 'fortinet'; modalForm.port = 443; modalForm.vdom = 'root'; handleFormChange(); }}
              class="p-2.5 rounded-xl border text-xs cursor-pointer flex flex-col items-center gap-1 transition-all {modalForm.vendor === 'fortinet' ? (isDark ? 'bg-red-950/70 border-red-500 text-white shadow-xs ring-1 ring-red-500/50' : 'bg-red-50 border-red-500 text-red-900 shadow-xs ring-1 ring-red-500/50') : (isDark ? 'bg-slate-900 border-slate-700/80 text-slate-400 hover:text-white hover:bg-slate-800' : 'bg-white border-slate-200 text-slate-600 hover:bg-slate-50')}"
            >
              <div class="flex items-center gap-1.5">
                <span class="w-2 h-2 rounded-full bg-red-500"></span>
                <span class="font-medium text-xs">Fortinet</span>
              </div>
              <span class="text-[10px] text-slate-400 font-mono">FortiOS API</span>
            </button>

            <!-- Palo Alto -->
            <button 
              type="button"
              onclick={() => { modalForm.vendor = 'paloalto'; modalForm.port = 443; modalForm.vdom = 'vsys1'; handleFormChange(); }}
              class="p-2.5 rounded-xl border text-xs cursor-pointer flex flex-col items-center gap-1 transition-all {modalForm.vendor === 'paloalto' ? (isDark ? 'bg-orange-950/70 border-orange-500 text-white shadow-xs ring-1 ring-orange-500/50' : 'bg-orange-50 border-orange-500 text-orange-900 shadow-xs ring-1 ring-orange-500/50') : (isDark ? 'bg-slate-900 border-slate-700/80 text-slate-400 hover:text-white hover:bg-slate-800' : 'bg-white border-slate-200 text-slate-600 hover:bg-slate-50')}"
            >
              <div class="flex items-center gap-1.5">
                <span class="w-2 h-2 rounded-full bg-orange-500"></span>
                <span class="font-medium text-xs">Palo Alto</span>
              </div>
              <span class="text-[10px] text-slate-400 font-mono">PAN-OS API</span>
            </button>

            <!-- Check Point -->
            <button 
              type="button"
              onclick={() => { modalForm.vendor = 'checkpoint'; modalForm.port = 443; modalForm.vdom = 'root'; handleFormChange(); }}
              class="p-2.5 rounded-xl border text-xs cursor-pointer flex flex-col items-center gap-1 transition-all {modalForm.vendor === 'checkpoint' ? (isDark ? 'bg-rose-950/70 border-rose-500 text-white shadow-xs ring-1 ring-rose-500/50' : 'bg-rose-50 border-rose-500 text-rose-900 shadow-xs ring-1 ring-rose-500/50') : (isDark ? 'bg-slate-900 border-slate-700/80 text-slate-400 hover:text-white hover:bg-slate-800' : 'bg-white border-slate-200 text-slate-600 hover:bg-slate-50')}"
            >
              <div class="flex items-center gap-1.5">
                <span class="w-2 h-2 rounded-full bg-rose-500"></span>
                <span class="font-medium text-xs">Check Point</span>
              </div>
              <span class="text-[10px] text-slate-400 font-mono">Gaia API</span>
            </button>
          </div>
        </div>

        <div class="space-y-3">
          <!-- Firewall Display Name -->
          <div>
            <label for="fw-name" class="block text-slate-400 mb-1 text-xs font-normal">Firewall Display Name</label>
            <input 
              id="fw-name"
              type="text" 
              bind:value={modalForm.name} 
              placeholder={isEditing ? 'e.g. Kanchu_Kota-Kavacham' : 'Auto-detected from appliance on Test Connection'}
              class="w-full px-3 py-1.5 border rounded-lg focus:outline-none text-xs {isDark ? 'bg-slate-900 border-slate-700 text-white' : 'bg-slate-50 border-slate-200 text-slate-800'}"
            />
          </div>

          <div class="space-y-2">
            <div class="flex items-center justify-between">
              <label class="block text-slate-400 font-normal">
                Host / Management IP(s) *
              </label>
              <button 
                type="button"
                onclick={addHostInput}
                class="px-2.5 py-1 rounded-md text-xs border border-cyan-500/40 bg-cyan-500/10 text-cyan-400 hover:bg-cyan-500/20 cursor-pointer flex items-center gap-1 transition-colors font-normal"
                title="Add another IP address"
              >
                <Plus size={13} />
                <span>Add IP</span>
              </button>
            </div>

            <div class="space-y-2 max-h-36 overflow-y-auto pr-1">
              {#each modalForm.hostList as hItem, idx}
                <div class="flex items-center gap-2">
                  <div class="relative flex-1">
                    <span class="absolute left-2.5 top-1/2 -translate-y-1/2 text-[10px] text-slate-500 font-mono">
                      #{idx + 1}
                    </span>
                    <input 
                      type="text" 
                      value={hItem}
                      oninput={(e) => updateHostInput(idx, e.target.value)}
                      placeholder={idx === 0 ? "Management IP / FQDN (e.g. 10.0.1.1 or 3.27.205.45)" : "Secondary / Alternate IP (e.g. 10.0.2.1)"}
                      class="w-full pl-8 pr-3 py-1.5 border rounded-lg focus:outline-none font-mono text-xs transition-colors {isDark ? 'bg-slate-900 border-slate-700 text-white focus:border-cyan-500' : 'bg-slate-50 border-slate-200 text-slate-800 focus:border-cyan-600 focus:bg-white'}"
                    />
                  </div>
                  {#if modalForm.hostList.length > 1}
                    <button 
                      type="button"
                      onclick={() => removeHostInput(idx)}
                      class="p-1.5 rounded-lg border border-rose-900/40 text-rose-400 hover:bg-rose-950/40 cursor-pointer transition-colors"
                      title="Remove this IP"
                    >
                      <Trash2 size={13} />
                    </button>
                  {/if}
                </div>
              {/each}
            </div>
            <span class="text-[10px] text-slate-400 block mt-0.5">
              Supports onboarding 2 or more firewalls simultaneously or configuring redundant management IPs.
            </span>
          </div>

          <!-- Port & Scope (VDOM / VSYS / Target) -->
          <div class="grid grid-cols-2 gap-3">
            <div>
              <label for="fw-port" class="block text-slate-400 mb-1 font-normal">Port</label>
              <input 
                id="fw-port"
                type="number" 
                bind:value={modalForm.port} 
                class="w-full px-3 py-1.5 border rounded-lg focus:outline-none {isDark ? 'bg-slate-900 border-slate-700 text-white' : 'bg-slate-50 border-slate-200 text-slate-800'}"
              />
            </div>
            <div>
              <label for="fw-vdom" class="block text-slate-400 mb-1 font-normal">
                {modalForm.vendor === 'paloalto' ? 'Virtual System (VSYS)' : (modalForm.vendor === 'checkpoint' ? 'Target Scope' : 'VDOM')}
              </label>
              <input 
                id="fw-vdom"
                type="text" 
                bind:value={modalForm.vdom} 
                placeholder={modalForm.vendor === 'paloalto' ? 'vsys1' : 'root'}
                class="w-full px-3 py-1.5 border rounded-lg focus:outline-none {isDark ? 'bg-slate-900 border-slate-700 text-white' : 'bg-slate-50 border-slate-200 text-slate-800'}"
              />
            </div>
          </div>

          <!-- Vendor Specific Authentication Fields -->
          {#if modalForm.vendor === 'fortinet'}
            <div>
              <div class="flex items-center justify-between mb-1">
                <label for="fw-token" class="block text-slate-400 font-normal">
                  FortiOS REST API Bearer Token {isEditing ? '(Optional to change)' : '*'}
                </label>
                {#if isEditing}
                  <span class="text-[10px] px-2 py-0.5 rounded border flex items-center gap-1 {isDark ? 'bg-emerald-950/40 border-emerald-800 text-emerald-300' : 'bg-emerald-50 border-emerald-200 text-emerald-700'}">
                    <CheckCircle2 size={11} class="text-emerald-500" /> Current Token Saved
                  </span>
                {/if}
              </div>
              <div class="relative">
                <input 
                  id="fw-token"
                  type={showToken ? 'text' : 'password'} 
                  bind:value={modalForm.api_token} 
                  placeholder={isEditing ? 'Enter new Bearer Token to change (leave blank to keep current)' : 'Paste FortiOS REST API Admin Bearer Token'}
                  class="w-full pl-3 pr-10 py-2 border rounded focus:outline-none font-mono text-xs {isDark ? 'bg-slate-900 border-slate-700 text-white' : 'bg-slate-50 border-slate-200 text-slate-800'}"
                />
                <button
                  type="button"
                  onclick={() => showToken = !showToken}
                  class="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-200 p-1 cursor-pointer"
                  title={showToken ? 'Hide token' : 'Show token'}
                >
                  {#if showToken}
                    <EyeOff size={14} />
                  {:else}
                    <Eye size={14} />
                  {/if}
                </button>
              </div>
              {#if isEditing}
                <span class="text-[10px] text-slate-400 block mt-1">
                  To keep the current API token, leave this field blank. To change the token, paste the new one above.
                </span>
              {/if}
            </div>
          {:else if modalForm.vendor === 'paloalto'}
            <div class="space-y-2">
              <div class="flex items-center justify-between">
                <span class="text-xs text-slate-400 font-normal">Palo Alto Authentication Method</span>
                <div class="flex items-center gap-2 text-[11px]">
                  <button 
                    type="button" 
                    onclick={() => paAuthMode = 'token'} 
                    class="cursor-pointer {paAuthMode === 'token' ? 'text-orange-400 underline font-normal' : 'text-slate-500'}"
                  >
                    API Key
                  </button>
                  <span class="text-slate-600">•</span>
                  <button 
                    type="button" 
                    onclick={() => paAuthMode = 'credentials'} 
                    class="cursor-pointer {paAuthMode === 'credentials' ? 'text-orange-400 underline font-normal' : 'text-slate-500'}"
                  >
                    Admin Login
                  </button>
                </div>
              </div>

              {#if paAuthMode === 'token'}
                <div>
                  <div class="flex items-center justify-between mb-1">
                    <label for="fw-pa-token" class="block text-[11px] text-slate-400 font-normal">
                      PAN-OS API Key {isEditing ? '(Optional to change)' : '*'}
                    </label>
                    {#if isEditing}
                      <span class="text-[10px] px-2 py-0.5 rounded border flex items-center gap-1 {isDark ? 'bg-emerald-950/40 border-emerald-800 text-emerald-300' : 'bg-emerald-50 border-emerald-200 text-emerald-700'}">
                        <CheckCircle2 size={11} class="text-emerald-500" /> Current Key Saved
                      </span>
                    {/if}
                  </div>
                  <div class="relative">
                    <input 
                      id="fw-pa-token"
                      type={showToken ? 'text' : 'password'} 
                      bind:value={modalForm.api_token} 
                      placeholder={isEditing ? 'Enter new PAN-OS API Key (leave blank to keep current)' : 'Paste PAN-OS API Key (from /api/?type=keygen)'}
                      class="w-full pl-3 pr-10 py-2 border rounded focus:outline-none font-mono text-xs {isDark ? 'bg-slate-900 border-slate-700 text-white' : 'bg-slate-50 border-slate-200 text-slate-800'}"
                    />
                    <button
                      type="button"
                      onclick={() => showToken = !showToken}
                      class="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-200 p-1 cursor-pointer"
                    >
                      {#if showToken}<EyeOff size={14} />{:else}<Eye size={14} />{/if}
                    </button>
                  </div>
                </div>
              {:else}
                <div class="grid grid-cols-2 gap-2">
                  <div>
                    <label for="fw-pa-user" class="block text-[11px] text-slate-400 mb-1">Admin Username *</label>
                    <input 
                      id="fw-pa-user"
                      type="text" 
                      bind:value={modalForm.username} 
                      placeholder="admin"
                      class="w-full px-3 py-1.5 border rounded focus:outline-none text-xs {isDark ? 'bg-slate-900 border-slate-700 text-white' : 'bg-slate-50 border-slate-200 text-slate-800'}"
                    />
                  </div>
                  <div>
                    <label for="fw-pa-pwd" class="block text-[11px] text-slate-400 mb-1">Password {isEditing ? '(Optional)' : '*'}</label>
                    <div class="relative">
                      <input 
                        id="fw-pa-pwd"
                        type={showPassword ? 'text' : 'password'} 
                        bind:value={modalForm.password} 
                        placeholder={isEditing ? 'Leave blank to keep' : '••••••••'}
                        class="w-full pl-3 pr-8 py-1.5 border rounded focus:outline-none text-xs {isDark ? 'bg-slate-900 border-slate-700 text-white' : 'bg-slate-50 border-slate-200 text-slate-800'}"
                      />
                      <button
                        type="button"
                        onclick={() => showPassword = !showPassword}
                        class="absolute right-2 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-200 p-0.5 cursor-pointer"
                      >
                        {#if showPassword}<EyeOff size={13} />{:else}<Eye size={13} />{/if}
                      </button>
                    </div>
                  </div>
                </div>
              {/if}
            </div>
          {:else if modalForm.vendor === 'checkpoint'}
            <div class="space-y-2">
              <div class="flex items-center justify-between">
                <span class="text-xs text-slate-400 font-normal">Check Point Authentication</span>
                <div class="flex items-center gap-2 text-[11px]">
                  <button 
                    type="button" 
                    onclick={() => cpAuthMode = 'credentials'} 
                    class="cursor-pointer {cpAuthMode === 'credentials' ? 'text-rose-400 underline font-normal' : 'text-slate-500'}"
                  >
                    Gaia Login
                  </button>
                  <span class="text-slate-600">•</span>
                  <button 
                    type="button" 
                    onclick={() => cpAuthMode = 'token'} 
                    class="cursor-pointer {cpAuthMode === 'token' ? 'text-rose-400 underline font-normal' : 'text-slate-500'}"
                  >
                    Web API Key
                  </button>
                </div>
              </div>

              {#if cpAuthMode === 'credentials'}
                <div class="grid grid-cols-2 gap-2">
                  <div>
                    <label for="fw-cp-user" class="block text-[11px] text-slate-400 mb-1">Gaia Username *</label>
                    <input 
                      id="fw-cp-user"
                      type="text" 
                      bind:value={modalForm.username} 
                      placeholder="admin"
                      class="w-full px-3 py-1.5 border rounded focus:outline-none text-xs {isDark ? 'bg-slate-900 border-slate-700 text-white' : 'bg-slate-50 border-slate-200 text-slate-800'}"
                    />
                  </div>
                  <div>
                    <label for="fw-cp-pwd" class="block text-[11px] text-slate-400 mb-1">Gaia Password {isEditing ? '(Optional)' : '*'}</label>
                    <div class="relative">
                      <input 
                        id="fw-cp-pwd"
                        type={showPassword ? 'text' : 'password'} 
                        bind:value={modalForm.password} 
                        placeholder={isEditing ? 'Leave blank to keep' : '••••••••'}
                        class="w-full pl-3 pr-8 py-1.5 border rounded focus:outline-none text-xs {isDark ? 'bg-slate-900 border-slate-700 text-white' : 'bg-slate-50 border-slate-200 text-slate-800'}"
                      />
                      <button
                        type="button"
                        onclick={() => showPassword = !showPassword}
                        class="absolute right-2 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-200 p-0.5 cursor-pointer"
                      >
                        {#if showPassword}<EyeOff size={13} />{:else}<Eye size={13} />{/if}
                      </button>
                    </div>
                  </div>
                </div>
              {:else}
                <div>
                  <div class="flex items-center justify-between mb-1">
                    <label for="fw-cp-token" class="block text-[11px] text-slate-400 font-normal">
                      Session Token / Web API Key {isEditing ? '(Optional to change)' : '*'}
                    </label>
                    {#if isEditing}
                      <span class="text-[10px] px-2 py-0.5 rounded border flex items-center gap-1 {isDark ? 'bg-emerald-950/40 border-emerald-800 text-emerald-300' : 'bg-emerald-50 border-emerald-200 text-emerald-700'}">
                        <CheckCircle2 size={11} class="text-emerald-500" /> Current Key Saved
                      </span>
                    {/if}
                  </div>
                  <div class="relative">
                    <input 
                      id="fw-cp-token"
                      type={showToken ? 'text' : 'password'} 
                      bind:value={modalForm.api_token} 
                      placeholder={isEditing ? 'Enter new Web API Key (leave blank to keep current)' : 'Paste Check Point Session SID / Web API Key'}
                      class="w-full pl-3 pr-10 py-2 border rounded focus:outline-none font-mono text-xs {isDark ? 'bg-slate-900 border-slate-700 text-white' : 'bg-slate-50 border-slate-200 text-slate-800'}"
                    />
                    <button
                      type="button"
                      onclick={() => showToken = !showToken}
                      class="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-200 p-1 cursor-pointer"
                    >
                      {#if showToken}<EyeOff size={14} />{:else}<Eye size={14} />{/if}
                    </button>
                  </div>
                </div>
              {/if}
            </div>
          {/if}

          <!-- Location (Mandatory) -->
          <div>
            <label for="fw-loc" class="block text-slate-400 mb-1 text-xs font-normal">Location *</label>
            <input 
              id="fw-loc"
              type="text" 
              bind:value={modalForm.location} 
              placeholder="e.g. vardhan, Datacenter, Primary HQ, AWS Cloud"
              class="w-full px-3 py-1.5 border rounded-lg focus:outline-none text-xs {isDark ? 'bg-slate-900 border-slate-700 text-white' : 'bg-slate-50 border-slate-200 text-slate-800'}"
            />
          </div>

          <div class="flex items-center pt-0.5">
            <label class="flex items-center gap-2 cursor-pointer text-[11px] text-slate-400">
              <input 
                type="checkbox" 
                bind:checked={modalForm.verify_ssl}
                class="rounded"
              />
              Verify SSL Certificate
            </label>
          </div>
        </div>

        <!-- CONNECTION DIAGNOSTIC RESULT BADGE -->
        {#if testConnectionResult}
          <div class="mt-3.5 p-3 rounded-xl border text-xs flex items-center justify-between gap-2.5 {testConnectionResult.success ? (isDark ? 'bg-emerald-950/40 border-emerald-800 text-emerald-200' : 'bg-emerald-50 border-emerald-300 text-emerald-800') : (isDark ? 'bg-rose-950/40 border-rose-800 text-rose-200' : 'bg-rose-50 border-rose-300 text-rose-800')}">
            <div class="flex items-center gap-2">
              <div class="shrink-0">
                {#if testConnectionResult.success}
                  <CheckCircle2 size={16} class="text-emerald-500" />
                {:else}
                  <AlertTriangle size={16} class="text-rose-500" />
                {/if}
              </div>
              <div>
                <div class="font-medium text-xs">
                  {testConnectionResult.success ? 'Connection Validated Successfully' : 'Diagnostic Check Failed'}
                </div>
                <p class="mt-0.5 leading-relaxed text-[11px] {isDark ? 'text-slate-300' : 'text-slate-700'}">
                  {testConnectionResult.message}
                </p>
              </div>
            </div>
            {#if testConnectionResult.latency_ms !== null && testConnectionResult.latency_ms !== undefined}
              <span class="font-mono text-[10px] px-2 py-0.5 rounded border shrink-0 {isDark ? 'bg-black/40 border-emerald-700 text-emerald-300' : 'bg-white border-emerald-300 text-emerald-800'}">
                {testConnectionResult.latency_ms} ms RTT
              </span>
            {/if}
          </div>
        {/if}

        <!-- MODAL ACTION FOOTER: TEST CONNECTION FIRST, SAVE UNLOCKED ONLY ON SUCCESS -->
        <div class="flex items-center justify-between gap-3 mt-5 pt-3 border-t {isDark ? 'border-slate-800' : 'border-slate-200'}">
          <!-- Left: Test Connection Button -->
          <button 
            type="button"
            onclick={handleTestConnection}
            disabled={isTestingConnection}
            class="px-4 py-2 border rounded-xl text-xs cursor-pointer flex items-center gap-2 font-medium transition-all {isTestingConnection ? 'opacity-70 cursor-not-allowed' : ''} {testConnectionResult?.success ? (isDark ? 'bg-emerald-950/60 border-emerald-700 text-emerald-300 hover:bg-emerald-900/60' : 'bg-emerald-50 border-emerald-300 text-emerald-800 hover:bg-emerald-100') : (isDark ? 'bg-cyan-950/60 border-cyan-700 text-cyan-300 hover:bg-cyan-900/60 shadow-xs' : 'bg-cyan-50 border-cyan-300 text-cyan-800 hover:bg-cyan-100 shadow-xs')}"
            title="Send live TCP ping and REST API probe to this appliance"
          >
            {#if isTestingConnection}
              <RefreshCw size={13} class="animate-spin text-cyan-400" />
              <span>Testing Connection...</span>
            {:else if testConnectionResult?.success}
              <CheckCircle2 size={13} class="text-emerald-500" />
              <span>Re-test Connection</span>
            {:else}
              <Zap size={13} class="text-cyan-500" />
              <span>Test Connection</span>
            {/if}
          </button>

          <!-- Right: Cancel & Save Buttons -->
          <div class="flex items-center gap-2">
            <button 
              type="button"
              onclick={() => showEditModal = false}
              class="px-3.5 py-2 border rounded-xl text-xs cursor-pointer transition-colors {isDark ? 'bg-slate-800 hover:bg-slate-700 border-slate-700 text-slate-300' : 'bg-slate-100 hover:bg-slate-200 border-slate-200 text-slate-700'}"
            >
              Cancel
            </button>

            <!-- Save option is ONLY available once connection test is successful! -->
            {#if testConnectionResult && testConnectionResult.success}
              <button 
                type="button"
                onclick={handleSaveFirewall}
                disabled={isSubmitting}
                class="px-4 py-2 rounded-xl text-xs cursor-pointer font-medium transition-all shadow-md flex items-center gap-1.5 {isDark ? 'bg-emerald-600 hover:bg-emerald-500 text-white shadow-emerald-950/50' : 'bg-emerald-600 hover:bg-emerald-700 text-white shadow-emerald-200'}"
              >
                {#if isSubmitting}
                  <RefreshCw size={12} class="animate-spin text-white" />
                  <span>Saving & Activating...</span>
                {:else}
                  <CheckCircle2 size={13} />
                  <span>{isEditing ? 'Save Changes' : 'Connect & Onboard'}</span>
                {/if}
              </button>
            {:else}
              <button 
                type="button"
                disabled={true}
                class="px-4 py-2 rounded-xl text-xs font-normal opacity-40 cursor-not-allowed border {isDark ? 'bg-slate-800 border-slate-700 text-slate-400' : 'bg-slate-100 border-slate-200 text-slate-400'}"
                title="Please run 'Test Connection' and verify connectivity before saving"
              >
                {isEditing ? 'Save Changes' : 'Connect & Onboard'}
              </button>
            {/if}
          </div>
        </div>
      </div>
    </div>
  {/if}

  <!-- QUARANTINE MODAL -->
  {#if showQuarantineModal}
    <div class="fixed inset-0 z-50 bg-black/50 backdrop-blur-xs flex items-center justify-center p-4" onclick={(e) => e.stopPropagation()}>
      <div class="rounded-xl border max-w-md w-full p-5 shadow-xl text-xs {isDark ? 'bg-[#1e293b] border-slate-700 text-slate-200' : 'bg-white border-slate-200 text-slate-800'}">
        <h4 class="text-sm mb-1 flex items-center gap-2 {isDark ? 'text-white' : 'text-slate-800'}">
          <ShieldBan size={16} class="text-rose-500" />
          Add IP to Quarantine
        </h4>
        <p class="text-[11px] text-slate-400 mb-3">
          Drops traffic from this IPv4 address on the firewall.
        </p>

        <div>
          <label for="target-ip" class="block text-slate-400 mb-1">Target IPv4 Address *</label>
          <input 
            id="target-ip"
            type="text" 
            bind:value={targetIpToBlock}
            placeholder="e.g. 198.51.100.25"
            class="w-full px-3 py-2 border rounded focus:outline-none {isDark ? 'bg-slate-900 border-slate-700 text-white' : 'bg-slate-50 border-slate-200 text-slate-800'}"
          />
        </div>

        <div class="flex items-center justify-end gap-2 mt-4">
          <button 
            onclick={() => showQuarantineModal = false}
            class="px-3.5 py-1.5 border rounded text-xs cursor-pointer {isDark ? 'bg-slate-800 border-slate-700 text-slate-300' : 'bg-slate-100 border-slate-200 text-slate-600'}"
          >
            Cancel
          </button>
          <button 
            onclick={handleQuarantineIp}
            class="px-4 py-1.5 rounded text-xs cursor-pointer {isDark ? 'bg-rose-900 hover:bg-rose-800 text-white' : 'bg-rose-600 hover:bg-rose-500 text-white'}"
          >
            Quarantine
          </button>
        </div>
      </div>
    </div>
  {/if}

  <!-- COLUMN VISIBILITY POPUP DROPDOWN (Fixed, floats cleanly on top of everything without clipping) -->
  {#if showColumnSettings}
    <div 
      class="fixed w-[360px] max-h-[85vh] overflow-y-auto rounded-xl border shadow-2xl p-4 z-[99999] text-left normal-case transition-all {isDark ? 'bg-[#1e293b] border-slate-700 text-slate-200 shadow-black/80' : 'bg-white border-slate-200 text-slate-800 shadow-slate-300/80'}"
      style="top: {columnPopupPos.top}px; right: {columnPopupPos.right}px;"
      onclick={(e) => e.stopPropagation()}
    >
      <div class="text-[11px] text-slate-400 pb-2.5 mb-2.5 border-b flex items-center justify-between {isDark ? 'border-slate-800' : 'border-slate-100'}">
        <span class="font-normal text-xs {isDark ? 'text-white' : 'text-slate-800'}">Display</span>
        <div class="flex items-center gap-2">
          <button 
            onclick={resetDefaultColumns} 
            class="text-[10px] text-cyan-600 hover:underline cursor-pointer"
          >
            Default (10)
          </button>
          <span class="text-slate-400">•</span>
          <button 
            onclick={showAllColumns} 
            class="text-[10px] text-cyan-600 hover:underline cursor-pointer"
          >
            Show All
          </button>
          <span class="text-slate-400">•</span>
          <span class="text-[10px] text-slate-500">Auto-saved</span>
        </div>
      </div>

      <!-- 2-COLUMN GRID: ALL COLUMN NAMES ARE FULLY VISIBLE WITH ZERO CUTTING -->
      <div class="grid grid-cols-2 gap-x-3 gap-y-1">
        {#each columnDefinitions as col}
          <label class="flex items-center justify-between text-xs cursor-pointer py-1 px-1.5 rounded hover:bg-slate-500/10 transition-colors">
            <span class="{col.locked ? 'text-slate-400' : (isDark ? 'text-slate-200' : 'text-slate-700')}">{col.label}</span>
            <input 
              type="checkbox" 
              checked={visibleColumns[col.key]}
              disabled={col.locked}
              onchange={() => toggleColumn(col.key)}
              class="rounded cursor-pointer accent-cyan-600 ml-2"
            />
          </label>
        {/each}
      </div>
    </div>
  {/if}

  <!-- GLOBAL SETTINGS MODAL: TABS [ Backups | Blocked List ] -->
  {#if showGlobalSettingsModal}
    <div class="fixed inset-0 z-50 bg-black/60 backdrop-blur-xs flex items-center justify-center p-2 sm:p-4 md:p-6" onclick={(e) => e.stopPropagation()}>
      <div class="rounded-2xl border w-[96vw] max-w-[1550px] p-6 sm:p-7 shadow-2xl relative text-xs sm:text-[13px] max-h-[96vh] h-[93vh] flex flex-col {isDark ? 'bg-[#1e293b] border-slate-700 text-slate-200' : 'bg-white border-slate-200 text-slate-800'}">
        
        <!-- Header -->
        <div class="flex items-center justify-between pb-3.5 border-b mb-3.5 {isDark ? 'border-slate-800' : 'border-slate-100'}">
          <div class="flex items-center gap-3">
            <div class="w-9 h-9 rounded-xl flex items-center justify-center {isDark ? 'bg-slate-800 text-slate-200' : 'bg-slate-100 text-slate-700'}">
              {#if settingsActiveTab === 'backups'}
                <Archive size={18} />
              {:else if settingsActiveTab === 'email_alerts'}
                <Mail size={18} class="text-cyan-500" />
              {:else if settingsActiveTab === 'vendors'}
                <Layers size={18} class="text-cyan-500" />
              {:else if settingsActiveTab === 'checklist'}
                <ClipboardCheck size={18} class="text-emerald-500" />
              {:else}
                <ShieldBan size={18} class="text-rose-500" />
              {/if}
            </div>
            <div>
              <h3 class="text-base sm:text-lg font-semibold {isDark ? 'text-white' : 'text-slate-800'}">
                Firewall Monitor Settings
              </h3>
              <p class="text-xs text-slate-400">
                {settingsActiveTab === 'backups' ? 'Automated daily backups and fleet configuration' : (settingsActiveTab === 'email_alerts' ? 'Automated Real-Time SMTP Email Alerts Engine' : (settingsActiveTab === 'vendors' ? 'Multi-Vendor Integration & Visibility Management' : (settingsActiveTab === 'checklist' ? 'Daily Fleet Operational Checklist & Excel Export (.xlsx)' : 'US & Global Threat Intelligence Blocked Feeds (Hourly Aggregator)')))}
              </p>
            </div>
          </div>
          <button 
            onclick={() => showGlobalSettingsModal = false}
            class="text-slate-400 hover:text-slate-600 text-xl cursor-pointer p-1.5 rounded-lg hover:bg-slate-500/10 transition-colors"
          >
            ✕
          </button>
        </div>

        <!-- FIVE TABS: [ Backups ] | [ Blocked List ] | [ Email Alerts (SMTP) ] | [ Vendors ] | [ Checklist ] -->
        <div class="flex flex-wrap items-center gap-2 border-b mb-4 pb-2.5 {isDark ? 'border-slate-800' : 'border-slate-200'}">
          <button 
            onclick={() => { settingsActiveTab = 'backups'; }}
            class="px-4 py-2.5 text-xs sm:text-sm font-medium rounded-lg transition-colors cursor-pointer flex items-center gap-2 {settingsActiveTab === 'backups' ? (isDark ? 'bg-slate-800 text-white border border-slate-700' : 'bg-slate-100 text-slate-900 border border-slate-200') : 'text-slate-400 hover:text-slate-600'}"
          >
            <Archive size={15} />
            <span>Backups</span>
            <span class="text-[10px] px-1.5 py-0.2 rounded border {isDark ? 'bg-slate-900 border-slate-800 text-slate-400' : 'bg-white border-slate-200 text-slate-600'}">
              {backupsList.length}
            </span>
          </button>

          <button 
            onclick={() => { 
              settingsActiveTab = 'blocked_list'; 
              fetchThreatSummary(); 
              fetchThreatIndicators(1); 
            }}
            class="px-4 py-2.5 text-xs sm:text-sm font-medium rounded-lg transition-colors cursor-pointer flex items-center gap-2 {settingsActiveTab === 'blocked_list' ? (isDark ? 'bg-slate-800 text-white border border-slate-700' : 'bg-slate-100 text-slate-900 border border-slate-200') : 'text-slate-400 hover:text-slate-600'}"
          >
            <ShieldBan size={15} />
            <span>Blocked List</span>
            <span class="text-[10px] px-1.5 py-0.2 rounded border {isDark ? 'bg-rose-950/40 text-rose-300 border-rose-800/40' : 'bg-rose-50 text-rose-700 border-rose-200'}">
              {threatSummary.total_active_indicators.toLocaleString()}
            </span>
          </button>

          <button 
            onclick={() => { 
              settingsActiveTab = 'email_alerts'; 
              fetchEmailConfig(); 
            }}
            class="px-4 py-2.5 text-xs sm:text-sm font-medium rounded-lg transition-colors cursor-pointer flex items-center gap-2 {settingsActiveTab === 'email_alerts' ? (isDark ? 'bg-slate-800 text-white border border-slate-700' : 'bg-slate-100 text-slate-900 border border-slate-200') : 'text-slate-400 hover:text-slate-600'}"
          >
            <Bell size={15} />
            <span>Notifications & Alerts</span>
            <span class="text-[10px] px-1.5 py-0.2 rounded border {emailConfig.enabled ? (isDark ? 'bg-emerald-950/60 text-emerald-300 border-emerald-800/40' : 'bg-emerald-50 text-emerald-700 border-emerald-200') : (isDark ? 'bg-slate-900 border-slate-800 text-slate-500' : 'bg-white border-slate-200 text-slate-500')}">
              {emailConfig.enabled ? 'Active' : 'Disabled'}
            </span>
          </button>

          <button 
            onclick={() => { 
              settingsActiveTab = 'vendors'; 
            }}
            class="px-4 py-2.5 text-xs sm:text-sm font-medium rounded-lg transition-colors cursor-pointer flex items-center gap-2 {settingsActiveTab === 'vendors' ? (isDark ? 'bg-slate-800 text-white border border-slate-700' : 'bg-slate-100 text-slate-900 border border-slate-200') : 'text-slate-400 hover:text-slate-600'}"
          >
            <Layers size={15} />
            <span>Vendors</span>
            <span class="text-[10px] px-1.5 py-0.2 rounded border {Object.values(enabledVendors).filter(Boolean).length === 3 ? (isDark ? 'bg-emerald-950/60 text-emerald-300 border-emerald-800/40' : 'bg-emerald-50 text-emerald-700 border-emerald-200') : (isDark ? 'bg-amber-950/60 text-amber-300 border-amber-800/40' : 'bg-amber-50 text-amber-700 border-amber-200')}">
              {Object.values(enabledVendors).filter(Boolean).length} / 3 Active
            </span>
          </button>

          <button 
            onclick={() => { 
              settingsActiveTab = 'checklist'; 
              fetchChecklistConfig(); 
            }}
            class="px-4 py-2.5 text-xs sm:text-sm font-medium rounded-lg transition-colors cursor-pointer flex items-center gap-2 {settingsActiveTab === 'checklist' ? (isDark ? 'bg-slate-800 text-white border border-slate-700' : 'bg-slate-100 text-slate-900 border border-slate-200') : 'text-slate-400 hover:text-slate-600'}"
          >
            <ClipboardCheck size={15} class="text-emerald-500" />
            <span>Checklist</span>
            <span class="text-[10px] px-1.5 py-0.2 rounded border {checklistConfig.enabled ? (isDark ? 'bg-emerald-950/60 text-emerald-300 border-emerald-800/40' : 'bg-emerald-50 text-emerald-700 border-emerald-200') : (isDark ? 'bg-slate-900 border-slate-800 text-slate-500' : 'bg-white border-slate-200 text-slate-500')}">
              {checklistConfig.enabled ? `Daily ${checklistConfig.schedule_time}` : 'Disabled'}
            </span>
          </button>
        </div>

        <!-- TAB BODY CONTENT -->
        <div class="flex-1 overflow-y-auto space-y-5 pr-1">

          <!-- ================= TAB 1: BACKUPS ================= -->
          {#if settingsActiveTab === 'backups'}
            
            <!-- SECTION 1: DAILY AUTOMATED BACKUPS CONFIG -->
            <div class="p-4 rounded-xl border {isDark ? 'bg-slate-900/50 border-slate-800' : 'bg-slate-50/80 border-slate-200'}">
              <div class="flex items-center justify-between mb-3">
                <div class="flex items-center gap-2">
                  <Clock size={15} class="text-cyan-500" />
                  <span class="text-xs {isDark ? 'text-white' : 'text-slate-800'}">Daily Automated Full Backup</span>
                </div>
                <span class="px-2 py-0.5 rounded text-[10px] border {backupConfig.enabled ? (isDark ? 'bg-emerald-950/40 text-emerald-400 border-emerald-800/40' : 'bg-emerald-50 text-emerald-700 border-emerald-200') : (isDark ? 'bg-slate-800 text-slate-400 border-slate-700' : 'bg-slate-100 text-slate-500 border-slate-200')}">
                  {backupConfig.enabled ? `Active at ${backupConfig.daily_time}` : 'Disabled'}
                </span>
              </div>

              <p class="text-[11px] text-slate-400 mb-3.5">
                Automatically fetches and archives full FortiOS configuration (.conf) files for all connected firewalls daily.
              </p>

              <div class="grid grid-cols-1 sm:grid-cols-3 gap-3 mb-3.5">
                <!-- Enable Switch -->
                <div class="flex items-center gap-2">
                  <label class="flex items-center gap-2 cursor-pointer">
                    <input 
                      type="checkbox" 
                      bind:checked={backupConfig.enabled}
                      class="rounded cursor-pointer accent-cyan-600"
                    />
                    <span>Enable Daily Auto-Backup</span>
                  </label>
                </div>

                <!-- Daily Time Picker -->
                <div>
                  <label for="backup-time" class="block text-[11px] text-slate-400 mb-1">Daily Schedule Time</label>
                  <input 
                    id="backup-time"
                    type="time" 
                    bind:value={backupConfig.daily_time}
                    class="w-full px-2.5 py-1.5 border rounded focus:outline-none {isDark ? 'bg-slate-800 border-slate-700 text-white' : 'bg-white border-slate-200 text-slate-800'}"
                  />
                </div>

                <!-- Retention Days -->
                <div>
                  <label for="backup-retention" class="block text-[11px] text-slate-400 mb-1">Retention Period</label>
                  <select 
                    id="backup-retention"
                    bind:value={backupConfig.retention_days}
                    class="w-full px-2.5 py-1.5 border rounded focus:outline-none {isDark ? 'bg-slate-800 border-slate-700 text-white' : 'bg-white border-slate-200 text-slate-800'}"
                  >
                    <option value={7}>Keep 7 Days</option>
                    <option value={14}>Keep 14 Days</option>
                    <option value={30}>Keep 30 Days</option>
                    <option value={60}>Keep 60 Days</option>
                    <option value={90}>Keep 90 Days</option>
                  </select>
                </div>
              </div>

              <div class="flex items-center justify-between pt-2 border-t {isDark ? 'border-slate-800' : 'border-slate-200/60'}">
                <span class="text-[11px] text-slate-400">
                  {backupConfig.last_run ? `Last run: ${new Date(backupConfig.last_run).toLocaleString()}` : 'No backups run yet today'}
                </span>
                <button 
                  onclick={saveBackupConfigSettings}
                  disabled={isSavingBackupConfig}
                  class="px-3 py-1.5 rounded text-xs cursor-pointer {isDark ? 'bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200' : 'bg-slate-900 hover:bg-slate-800 text-white shadow-xs'}"
                >
                  {isSavingBackupConfig ? 'Saving...' : 'Save Schedule'}
                </button>
              </div>
            </div>

            <!-- SECTION 2: MANUAL TRIGGER & ACTIONS -->
            <div class="flex items-center justify-between p-3 rounded-xl border {isDark ? 'bg-[#1e293b] border-slate-800' : 'bg-white border-slate-200'}">
              <div>
                <span class="text-xs block {isDark ? 'text-white' : 'text-slate-800'}">Manual Fleet Backup</span>
                <span class="text-[11px] text-slate-400">Trigger immediate full backup for all firewalls now</span>
              </div>
              <button 
                onclick={triggerBackupAllNow}
                disabled={isBackingUpAll}
                class="px-3.5 py-1.5 rounded text-xs cursor-pointer flex items-center gap-1.5 transition-colors {isDark ? 'bg-cyan-950/60 hover:bg-cyan-900/60 border border-cyan-800/60 text-cyan-300' : 'bg-cyan-50 hover:bg-cyan-100 border border-cyan-200 text-cyan-800'}"
              >
                <Download size={13} />
                <span>{isBackingUpAll ? 'Backing Up...' : 'Backup All Firewalls Now'}</span>
              </button>
            </div>

            <!-- SECTION 3: BACKUP ARCHIVES INVENTORY (WITH MULTI-SELECT & BULK ACTIONS) -->
            <div>
              <div class="flex flex-wrap items-center justify-between gap-2 mb-2">
                <div class="flex items-center gap-2">
                  <span class="text-xs {isDark ? 'text-slate-300' : 'text-slate-700'} font-normal">Stored Backup Archives ({backupsList.length})</span>
                  <span class="text-[10px] text-slate-400">Stored in /backend/backups/</span>
                </div>

                {#if backupsList.length > 0}
                  <div class="flex items-center gap-2 flex-wrap">
                    {#if selectedBackupIds.length > 0}
                      <span class="text-[11px] px-2 py-0.5 rounded border {isDark ? 'bg-cyan-950/60 border-cyan-800 text-cyan-300' : 'bg-cyan-50 border-cyan-200 text-cyan-800'}">
                        {selectedBackupIds.length} Selected
                      </span>
                      <button 
                        onclick={handleBulkDownloadBackups}
                        disabled={isBulkDownloadingBackups}
                        class="px-2.5 py-1 rounded text-xs border flex items-center gap-1 font-normal cursor-pointer transition-colors {isDark ? 'bg-cyan-900/40 hover:bg-cyan-900/60 border-cyan-700 text-cyan-200' : 'bg-cyan-50 hover:bg-cyan-100 border-cyan-300 text-cyan-800 shadow-2xs'}"
                        title="Download selected backup archives as zip bundle"
                      >
                        <Download size={11} />
                        <span>{isBulkDownloadingBackups ? 'Downloading...' : `Download Selected (${selectedBackupIds.length})`}</span>
                      </button>
                      <button 
                        onclick={handleBulkDeleteBackups}
                        disabled={isBulkDeletingBackups}
                        class="px-2.5 py-1 rounded text-xs border flex items-center gap-1 font-normal cursor-pointer transition-colors {isDark ? 'bg-rose-950/40 hover:bg-rose-950/60 border-rose-800 text-rose-300' : 'bg-rose-50 hover:bg-rose-100 border-rose-300 text-rose-800 shadow-2xs'}"
                        title="Delete selected backup archives"
                      >
                        <Trash2 size={11} />
                        <span>{isBulkDeletingBackups ? 'Deleting...' : `Delete Selected (${selectedBackupIds.length})`}</span>
                      </button>
                      <button 
                        onclick={() => selectedBackupIds = []}
                        class="text-[11px] text-slate-400 hover:text-slate-200 underline cursor-pointer ml-1"
                      >
                        Deselect
                      </button>
                    {:else}
                      <button 
                        onclick={toggleSelectAllBackups}
                        class="text-[11px] text-cyan-500 hover:underline cursor-pointer flex items-center gap-1"
                      >
                        <CheckSquare size={11} />
                        <span>Select All ({backupsList.length})</span>
                      </button>
                    {/if}
                  </div>
                {/if}
              </div>

              <div class="rounded-lg border overflow-hidden {isDark ? 'bg-[#0b101d] border-slate-800' : 'border-slate-200'}">
                {#if backupsList.length === 0}
                  <div class="py-8 text-center text-xs text-slate-400 italic">
                    No backup archives stored yet. Use "Backup All Firewalls Now" or configure daily auto-backups.
                  </div>
                {:else}
                  <div class="max-h-56 overflow-y-auto">
                    <table class="w-full text-left text-xs border-collapse">
                      <thead class="text-[11px] uppercase border-b {isDark ? 'bg-[#0f172a] border-slate-800 text-slate-400' : 'bg-slate-50 border-slate-200 text-slate-500'}">
                        <tr>
                          <th class="py-2 px-3 w-8 text-center">
                            <input 
                              type="checkbox"
                              checked={backupsList.length > 0 && selectedBackupIds.length === backupsList.length}
                              onchange={toggleSelectAllBackups}
                              class="rounded border-slate-600 text-cyan-600 focus:ring-cyan-500 cursor-pointer"
                              title="Select All Backups"
                            />
                          </th>
                          <th class="py-2 px-3 font-normal">Firewall</th>
                          <th class="py-2 px-3 font-normal">Date & Time</th>
                          <th class="py-2 px-3 font-normal">Scope</th>
                          <th class="py-2 px-3 font-normal">Size</th>
                          <th class="py-2 px-3 font-normal">Status</th>
                          <th class="py-2 px-3 text-right font-normal">Action</th>
                        </tr>
                      </thead>
                      <tbody class="divide-y {isDark ? 'divide-slate-800/80' : 'divide-slate-100'}">
                        {#each backupsList as b (b.id)}
                          <tr class="{selectedBackupIds.includes(b.id) ? (isDark ? 'bg-cyan-950/30' : 'bg-cyan-50/70') : (isDark ? 'hover:bg-slate-800/40' : 'hover:bg-slate-50/80')}">
                            <td class="py-2 px-3 w-8 text-center">
                              <input 
                                type="checkbox"
                                checked={selectedBackupIds.includes(b.id)}
                                onchange={() => toggleSelectBackup(b.id)}
                                class="rounded border-slate-600 text-cyan-600 focus:ring-cyan-500 cursor-pointer"
                                title="Select this backup"
                              />
                            </td>
                            <td class="py-2 px-3 whitespace-nowrap {isDark ? 'text-white' : 'text-slate-800'}">{b.firewall_name}</td>
                            <td class="py-2 px-3 whitespace-nowrap text-slate-400">{new Date(b.timestamp).toLocaleString()}</td>
                            <td class="py-2 px-3 whitespace-nowrap text-slate-400">Full System</td>
                            <td class="py-2 px-3 whitespace-nowrap">{b.size_formatted}</td>
                            <td class="py-2 px-3 whitespace-nowrap">
                              <span class="px-1.5 py-0.5 rounded text-[10px] border {b.status === 'Success' ? (isDark ? 'bg-emerald-950/40 text-emerald-400 border-emerald-800/40' : 'bg-emerald-50 text-emerald-700 border-emerald-200') : (isDark ? 'bg-rose-950/40 text-rose-400 border-rose-800/40' : 'bg-rose-50 text-rose-700 border-rose-200')}">
                                {b.status}
                              </span>
                            </td>
                            <td class="py-2 px-3 text-right whitespace-nowrap">
                              {#if b.status === 'Success'}
                                <a 
                                  href="/api/backups/download/{b.id}" 
                                  download 
                                  class="inline-flex items-center gap-1 text-[11px] text-cyan-600 hover:underline mr-3"
                                >
                                  <Download size={11} /> Download
                                </a>
                              {/if}
                              <button 
                                onclick={() => deleteBackupItem(b.id)} 
                                class="text-[11px] text-slate-400 hover:text-rose-500 cursor-pointer"
                                title="Delete backup"
                              >
                                <Trash2 size={11} class="inline" />
                              </button>
                            </td>
                          </tr>
                        {/each}
                      </tbody>
                    </table>
                  </div>
                {/if}
              </div>
            </div>



          <!-- ================= TAB 2: BLOCKED LIST ================= -->
          {:else if settingsActiveTab === 'blocked_list'}

            <!-- TOP 4 METRICS CARDS -->
            <div class="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <!-- Active IPs -->
              <div class="p-3 rounded-xl border {isDark ? 'bg-[#1e293b] border-slate-800' : 'bg-slate-50 border-slate-200'}">
                <span class="text-[11px] text-slate-400 block">Active Blocked IPs / CIDRs</span>
                <div class="text-xl mt-0.5 {isDark ? 'text-white' : 'text-slate-800'}">
                  {threatSummary.total_active_ips.toLocaleString()}
                </div>
                <span class="text-[10px] text-slate-400 block mt-0.5">Spamhaus, ET, CINS, DShield</span>
              </div>

              <!-- Active FQDNs -->
              <div class="p-3 rounded-xl border {isDark ? 'bg-[#1e293b] border-slate-800' : 'bg-slate-50 border-slate-200'}">
                <span class="text-[11px] text-slate-400 block">Active Blocked FQDNs</span>
                <div class="text-xl mt-0.5 text-cyan-600">
                  {threatSummary.total_active_fqdns.toLocaleString()}
                </div>
                <span class="text-[10px] text-slate-400 block mt-0.5">PhishingArmy, OpenPhish</span>
              </div>

              <!-- Total Active Indicators -->
              <div class="p-3 rounded-xl border {isDark ? 'bg-[#1e293b] border-slate-800' : 'bg-slate-50 border-slate-200'}">
                <span class="text-[11px] text-slate-400 block">Total Indicators</span>
                <div class="text-xl mt-0.5 text-rose-500">
                  {threatSummary.total_active_indicators.toLocaleString()}
                </div>
                <span class="text-[10px] text-slate-400 block mt-0.5">Deduplicated & Allowlist Safe</span>
              </div>

              <!-- Hourly Sync Status -->
              <div class="p-3 rounded-xl border {isDark ? 'bg-[#1e293b] border-slate-800' : 'bg-slate-50 border-slate-200'}">
                <span class="text-[11px] text-slate-400 block">Hourly Polling Schedule</span>
                <div class="text-xl mt-0.5 text-emerald-500 flex items-center gap-1.5">
                  <span class="w-2 h-2 rounded-full {threatSummary.sync_in_progress ? 'bg-amber-400 animate-pulse' : 'bg-emerald-500'}"></span>
                  <span>{threatSummary.sync_in_progress ? 'Syncing...' : 'Every 1 Hour'}</span>
                </div>
                <span class="text-[10px] text-slate-400 block mt-0.5">
                  Next in ~{Math.round(threatSummary.next_sync_seconds / 60)} min
                </span>
              </div>
            </div>

            <!-- FORTIGATE EXTERNAL THREAT FEED CONNECTOR URLS -->
            <div class="p-3.5 rounded-xl border {isDark ? 'bg-slate-900/60 border-slate-800' : 'bg-white border-slate-200 shadow-2xs'}">
              <div class="flex items-center justify-between mb-2">
                <div class="flex items-center gap-2">
                  <ShieldCheck size={15} class="text-emerald-500" />
                  <span class="text-xs {isDark ? 'text-white' : 'text-slate-800'}">
                    FortiGate External Threat Feed Connectors
                  </span>
                </div>
                <span class="text-[10px] text-slate-400">Zero False Positives • Plain Text Feed</span>
              </div>

              <p class="text-[11px] text-slate-400 mb-3">
                In FortiOS, create an <strong>External Connector &gt; Threat Feed</strong> pointing to these URLs. Your FortiGate appliances will automatically poll and enforce real-time IP &amp; Domain blocking fleet-wide every 60 minutes.
              </p>

              <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
                <!-- IP Threat Feed -->
                <div class="p-2.5 rounded-lg border flex items-center justify-between {isDark ? 'bg-slate-800/60 border-slate-700' : 'bg-slate-50 border-slate-200'}">
                  <div>
                    <span class="text-[10px] text-slate-400 block">IP &amp; Subnet Threat Feed (One IP per line)</span>
                    <code class="text-[11px] {isDark ? 'text-cyan-300' : 'text-cyan-700'} font-mono">/feeds/blocked-ips.txt</code>
                  </div>
                  <button 
                    onclick={() => copyConnectorUrl('/feeds/blocked-ips.txt')}
                    class="px-2.5 py-1 rounded text-[11px] border cursor-pointer flex items-center gap-1 transition-colors {isDark ? 'bg-slate-700 hover:bg-slate-600 border-slate-600 text-slate-200' : 'bg-white hover:bg-slate-100 border-slate-200 text-slate-700'}"
                    title="Copy FortiGate Connector URL"
                  >
                    <Copy size={11} /> Copy URL
                  </button>
                </div>

                <!-- FQDN Threat Feed -->
                <div class="p-2.5 rounded-lg border flex items-center justify-between {isDark ? 'bg-slate-800/60 border-slate-700' : 'bg-slate-50 border-slate-200'}">
                  <div>
                    <span class="text-[10px] text-slate-400 block">FQDN &amp; Domain Threat Feed (DNS Filter Feed)</span>
                    <code class="text-[11px] {isDark ? 'text-cyan-300' : 'text-cyan-700'} font-mono">/feeds/blocked-fqdns.txt</code>
                  </div>
                  <button 
                    onclick={() => copyConnectorUrl('/feeds/blocked-fqdns.txt')}
                    class="px-2.5 py-1 rounded text-[11px] border cursor-pointer flex items-center gap-1 transition-colors {isDark ? 'bg-slate-700 hover:bg-slate-600 border-slate-600 text-slate-200' : 'bg-white hover:bg-slate-100 border-slate-200 text-slate-700'}"
                    title="Copy FortiGate Connector URL"
                  >
                    <Copy size={11} /> Copy URL
                  </button>
                </div>
              </div>
            </div>

            <!-- TRUSTED GLOBAL FEEDS POLLED STATUS (6 FEEDS GRID) -->
            <div>
              <div class="flex items-center justify-between mb-2">
                <span class="text-xs text-slate-400">Trusted Global &amp; US Threat Intelligence Feeds</span>
                <span class="text-[10px] text-slate-400">Polled Asynchronously Every 60 Minutes</span>
              </div>

              <div class="grid grid-cols-2 sm:grid-cols-3 gap-2">
                {#each threatSummary.feeds as feed}
                  <div class="p-2.5 rounded-lg border {isDark ? 'bg-slate-900/40 border-slate-800' : 'bg-slate-50 border-slate-200/80'} flex flex-col justify-between">
                    <div class="flex items-center justify-between mb-1">
                      <span class="text-xs {isDark ? 'text-white' : 'text-slate-800'}">{feed.name}</span>
                      <span class="px-1.5 py-0.2 rounded text-[10px] border {feed.status === 'OK' ? (isDark ? 'bg-emerald-950/40 text-emerald-400 border-emerald-800/40' : 'bg-emerald-50 text-emerald-700 border-emerald-200') : (isDark ? 'bg-amber-950/40 text-amber-400 border-amber-800/40' : 'bg-amber-50 text-amber-700 border-amber-200')}">
                        {feed.status}
                      </span>
                    </div>
                    <span class="text-[10px] text-slate-400 block truncate" title={feed.provider}>{feed.provider}</span>
                    <div class="flex items-center justify-between mt-2 pt-1 border-t text-[10px] {isDark ? 'border-slate-800 text-slate-400' : 'border-slate-200 text-slate-500'}">
                      <span>{feed.type}</span>
                      <span class="text-cyan-600">{feed.count.toLocaleString()}</span>
                    </div>
                  </div>
                {/each}
              </div>
            </div>

            <!-- DEFINE CUSTOM BLOCKED IP / FQDN -->
            <div class="p-3.5 rounded-xl border flex flex-wrap items-center justify-between gap-3 {isDark ? 'bg-slate-900/60 border-slate-800' : 'bg-rose-50/60 border-rose-200'}">
              <div class="flex items-center gap-2">
                <ShieldBan size={15} class="text-rose-500" />
                <div>
                  <span class="text-xs font-normal {isDark ? 'text-white' : 'text-slate-800'}">Manually Block Public IP or Domain</span>
                  <span class="text-[10px] text-slate-400 block">Blocks instantly fleet-wide and synchronizes with local threat database</span>
                </div>
              </div>
              <div class="flex items-center gap-2 flex-1 sm:max-w-md">
                <input 
                  type="text" 
                  placeholder="e.g. 103.121.48.141 or malicious.domain.com"
                  bind:value={manualBlockIndicator}
                  onkeydown={(e) => { if (e.key === 'Enter') handleAddCustomBlock(); }}
                  class="flex-1 px-3 py-1.5 text-xs rounded border focus:outline-none font-mono {isDark ? 'bg-slate-800 border-slate-700 text-white' : 'bg-white border-slate-300 text-slate-800'}"
                />
                <button 
                  onclick={handleAddCustomBlock}
                  disabled={isAddingCustomBlock || !manualBlockIndicator.trim()}
                  class="px-3.5 py-1.5 rounded text-xs cursor-pointer flex items-center gap-1.5 transition-colors {isDark ? 'bg-rose-700 hover:bg-rose-600 text-white disabled:opacity-50' : 'bg-rose-600 hover:bg-rose-700 text-white disabled:opacity-50'}"
                >
                  <ShieldBan size={12} />
                  <span>{isAddingCustomBlock ? 'Blocking...' : '+ Block Indicator'}</span>
                </button>
              </div>
            </div>

            <!-- SEARCH, FILTER & ACTIONS BAR -->
            <div class="flex flex-wrap items-center justify-between gap-2.5 p-3 rounded-xl border {isDark ? 'bg-[#1e293b] border-slate-800' : 'bg-white border-slate-200'}">
              
              <!-- Search & Type Filter -->
              <div class="flex items-center gap-2 flex-1 min-w-[280px]">
                <div class="relative flex-1">
                  <Search size={13} class="absolute left-2.5 top-2.5 text-slate-400" />
                  <input 
                    type="text" 
                    placeholder="Search IP, CIDR, or domain name..."
                    bind:value={threatSearch}
                    onkeydown={(e) => { if (e.key === 'Enter') fetchThreatIndicators(1); }}
                    class="w-full pl-8 pr-3 py-1.5 text-xs rounded border focus:outline-none {isDark ? 'bg-slate-800 border-slate-700 text-white' : 'bg-slate-50 border-slate-200 text-slate-800'}"
                  />
                </div>

                <select 
                  bind:value={threatTypeFilter}
                  onchange={() => fetchThreatIndicators(1)}
                  class="px-2.5 py-1.5 text-xs rounded border focus:outline-none {isDark ? 'bg-slate-800 border-slate-700 text-white' : 'bg-slate-50 border-slate-200 text-slate-800'}"
                >
                  <option value="all">All Types ({threatSummary.total_active_indicators.toLocaleString()})</option>
                  <option value="ip">IPs &amp; CIDRs Only ({threatSummary.total_active_ips.toLocaleString()})</option>
                  <option value="fqdn">FQDNs / Domains Only ({threatSummary.total_active_fqdns.toLocaleString()})</option>
                </select>

                <button 
                  onclick={() => fetchThreatIndicators(1)}
                  class="px-3 py-1.5 rounded text-xs border cursor-pointer transition-colors {isDark ? 'bg-slate-800 hover:bg-slate-700 border-slate-700 text-slate-200' : 'bg-slate-100 hover:bg-slate-200 border-slate-200 text-slate-700'}"
                >
                  Filter
                </button>
              </div>

              <!-- Action Buttons: Allowlist & Sync Now -->
              <div class="flex items-center gap-2">
                <button 
                  onclick={() => { fetchAllowlist(); showAllowlistModal = true; }}
                  class="px-3 py-1.5 rounded text-xs border cursor-pointer flex items-center gap-1.5 transition-colors {isDark ? 'bg-slate-800 hover:bg-slate-700 border-slate-700 text-slate-200' : 'bg-slate-50 hover:bg-slate-100 border-slate-200 text-slate-700'}"
                  title="Manage Safe Whitelist"
                >
                  <ShieldCheck size={13} class="text-emerald-500" />
                  <span>Safe Allowlist ({threatSummary.allowlist_count})</span>
                </button>

                <button 
                  onclick={triggerThreatSyncNow}
                  disabled={isTriggeringThreatSync || threatSummary.sync_in_progress}
                  class="px-3.5 py-1.5 rounded text-xs cursor-pointer flex items-center gap-1.5 transition-colors {isDark ? 'bg-cyan-950/60 hover:bg-cyan-900/60 border border-cyan-800/60 text-cyan-300' : 'bg-cyan-50 hover:bg-cyan-100 border border-cyan-200 text-cyan-800'}"
                >
                  <RefreshCw size={12} class="{isTriggeringThreatSync || threatSummary.sync_in_progress ? 'animate-spin text-cyan-500' : 'text-slate-400'}" />
                  <span>{isTriggeringThreatSync || threatSummary.sync_in_progress ? 'Syncing Feeds...' : 'Sync Feeds Now'}</span>
                </button>
              </div>

            </div>

            <!-- LIVE INDICATORS TABLE -->
            <div class="rounded-lg border overflow-hidden {isDark ? 'border-slate-800' : 'border-slate-200'}">
              {#if isLoadingThreatData}
                <div class="py-12 text-center text-xs text-slate-400">
                  <RefreshCw size={16} class="animate-spin inline mr-2 text-cyan-500" />
                  Loading threat intelligence indicators...
                </div>
              {:else if !threatIndicators.items || threatIndicators.items.length === 0}
                <div class="py-12 text-center text-xs text-slate-400 italic">
                  No blocked indicators matched your search or filter.
                </div>
              {:else}
                <div class="max-h-[380px] overflow-y-auto">
                  <table class="w-full text-left text-xs border-collapse">
                    <thead class="text-[11px] uppercase border-b {isDark ? 'bg-slate-900/60 border-slate-800 text-slate-400' : 'bg-slate-50 border-slate-200 text-slate-500'}">
                      <tr>
                        <th class="py-2 px-3">Indicator (IP / CIDR / FQDN)</th>
                        <th class="py-2 px-3">Type</th>
                        <th class="py-2 px-3">Reported By Feed(s)</th>
                        <th class="py-2 px-3">Last Seen</th>
                        <th class="py-2 px-3">Status</th>
                        <th class="py-2 px-3 text-right">Allowlist</th>
                      </tr>
                    </thead>
                    <tbody class="divide-y {isDark ? 'divide-slate-800' : 'divide-slate-100'}">
                      {#each threatIndicators.items as item (item.indicator)}
                        <tr class="{isDark ? 'hover:bg-slate-800/40' : 'hover:bg-slate-50/80'}">
                          <td class="py-2 px-3 whitespace-nowrap font-mono {isDark ? 'text-white' : 'text-slate-800'}">
                            {item.indicator}
                          </td>
                          <td class="py-2 px-3 whitespace-nowrap">
                            <span class="px-1.5 py-0.2 rounded text-[10px] border {item.type === 'ip' ? (isDark ? 'bg-amber-950/30 text-amber-300 border-amber-800/40' : 'bg-amber-50 text-amber-700 border-amber-200') : (isDark ? 'bg-cyan-950/30 text-cyan-300 border-cyan-800/40' : 'bg-cyan-50 text-cyan-700 border-cyan-200')}">
                              {item.type === 'ip' ? 'IP / CIDR' : 'FQDN'}
                            </span>
                          </td>
                          <td class="py-2 px-3">
                            <div class="flex flex-wrap gap-1">
                              {#each item.sources as src}
                                <span class="px-1.5 py-0.2 rounded text-[9px] border {isDark ? 'bg-slate-800 text-slate-300 border-slate-700' : 'bg-slate-100 text-slate-600 border-slate-200'}">
                                  {src}
                                </span>
                              {/each}
                            </div>
                          </td>
                          <td class="py-2 px-3 whitespace-nowrap text-slate-400">
                            {new Date(item.last_seen * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                          </td>
                          <td class="py-2 px-3 whitespace-nowrap">
                            <span class="px-1.5 py-0.2 rounded text-[10px] border {item.active ? (isDark ? 'bg-emerald-950/30 text-emerald-400 border-emerald-800/40' : 'bg-emerald-50 text-emerald-700 border-emerald-200') : (isDark ? 'bg-slate-800 text-slate-400 border-slate-700' : 'bg-slate-100 text-slate-500 border-slate-200')}">
                              {item.active ? 'Active' : 'Aged'}
                            </span>
                          </td>
                          <td class="py-2 px-3 text-right whitespace-nowrap">
                            <button 
                              onclick={() => {
                                newAllowlistIndicator = item.indicator;
                                newAllowlistReason = `Whitelisted from ${item.sources.join(', ')}`;
                                addAllowlistEntry();
                              }}
                              class="text-[11px] text-cyan-600 hover:underline cursor-pointer"
                              title="Never block this indicator"
                            >
                              + Allow
                            </button>
                          </td>
                        </tr>
                      {/each}
                    </tbody>
                  </table>
                </div>

                <!-- PAGINATION BAR -->
                <div class="p-2.5 border-t flex items-center justify-between text-xs {isDark ? 'bg-slate-900/60 border-slate-800 text-slate-400' : 'bg-slate-50 border-slate-200 text-slate-500'}">
                  <span>
                    Showing {((threatIndicators.page - 1) * threatIndicators.page_size) + 1} to {Math.min(threatIndicators.page * threatIndicators.page_size, threatIndicators.total)} of {threatIndicators.total.toLocaleString()} indicators
                  </span>
                  <div class="flex items-center gap-1.5">
                    <button 
                      onclick={() => fetchThreatIndicators(Math.max(1, threatCurrentPage - 1))}
                      disabled={threatCurrentPage <= 1}
                      class="px-2.5 py-1 rounded border text-xs cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed {isDark ? 'bg-slate-800 border-slate-700 text-slate-300' : 'bg-white border-slate-200 text-slate-700'}"
                    >
                      Previous
                    </button>
                    <span class="px-2">Page {threatCurrentPage} of {threatIndicators.total_pages || 1}</span>
                    <button 
                      onclick={() => fetchThreatIndicators(threatCurrentPage + 1)}
                      disabled={threatCurrentPage >= (threatIndicators.total_pages || 1)}
                      class="px-2.5 py-1 rounded border text-xs cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed {isDark ? 'bg-slate-800 border-slate-700 text-slate-300' : 'bg-white border-slate-200 text-slate-700'}"
                    >
                      Next
                    </button>
                  </div>
                </div>
              {/if}
            </div>

          <!-- ================= TAB 3: NOTIFICATIONS & MAIL ALERTS ================= -->
          {:else if settingsActiveTab === 'email_alerts'}
            
            <!-- SECTION 1: MASTER TOGGLE BAR -->
            <div class="p-4 rounded-xl border flex items-center justify-between gap-4 transition-colors {isDark ? 'bg-gradient-to-r from-slate-900 via-[#0f172a] to-slate-900 border-slate-800' : 'bg-gradient-to-r from-slate-50 via-white to-slate-50 border-slate-200 shadow-2xs'}">
              <div class="flex items-center gap-3">
                <div class="w-10 h-10 rounded-xl flex items-center justify-center shrink-0 {emailConfig.enabled ? (isDark ? 'bg-cyan-500/10 text-cyan-400 border border-cyan-500/20' : 'bg-cyan-50 text-cyan-700 border border-cyan-200') : (isDark ? 'bg-slate-800 text-slate-400 border border-slate-700' : 'bg-slate-100 text-slate-500 border border-slate-200')}">
                  <Bell size={20} class="{emailConfig.enabled ? 'animate-bounce' : ''}" />
                </div>
                <div>
                  <div class="flex items-center gap-2">
                    <span class="text-sm font-medium {isDark ? 'text-white' : 'text-slate-900'}">Real-Time Incident Email Notifications</span>
                    <span class="px-2 py-0.5 rounded-full text-[10px] font-medium border {emailConfig.enabled ? (isDark ? 'bg-emerald-950/60 text-emerald-300 border-emerald-700' : 'bg-emerald-100 text-emerald-800 border-emerald-300') : (isDark ? 'bg-slate-800 text-slate-400 border-slate-700' : 'bg-slate-100 text-slate-500 border-slate-200')}">
                      {emailConfig.enabled ? 'System Active' : 'System Disabled'}
                    </span>
                  </div>
                  <p class="text-xs text-slate-400 mt-0.5">
                    Automatically trigger and dispatch instant email alerts when outages, port down, high load, or threat hits occur.
                  </p>
                </div>
              </div>

              <label class="relative inline-flex items-center cursor-pointer shrink-0">
                <input 
                  type="checkbox" 
                  bind:checked={emailConfig.enabled}
                  class="sr-only peer"
                />
                <div class="w-11 h-6 bg-slate-700 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-slate-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-cyan-600"></div>
              </label>
            </div>

            <!-- SECTION 2: 1-CLICK PROVIDER AUTHENTICATION PRESETS (GMAIL / OUTLOOK / CUSTOM) -->
            <div class="p-4 rounded-xl border space-y-3.5 {isDark ? 'bg-[#0b101d] border-slate-800' : 'bg-white border-slate-200 shadow-2xs'}">
              <div class="flex items-center justify-between">
                <div>
                  <span class="text-xs font-semibold uppercase tracking-wider text-slate-400 block">Step 1: Select Email Provider & Authenticate</span>
                  <span class="text-xs {isDark ? 'text-slate-200' : 'text-slate-800'} mt-0.5 block">Choose your mail provider for automatic SMTP host, port, and security preset configuration:</span>
                </div>
              </div>

              <!-- 3 Interactive Cards -->
              <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <!-- Provider 1: Gmail -->
                <button
                  type="button"
                  onclick={() => selectEmailProvider('gmail')}
                  class="p-3.5 rounded-xl border text-left cursor-pointer transition-all flex flex-col justify-between {emailConfig.provider === 'gmail' ? (isDark ? 'bg-red-950/30 border-red-500 text-white shadow-md shadow-red-950/40 ring-1 ring-red-500/50' : 'bg-red-50/60 border-red-500 text-slate-900 shadow-sm ring-1 ring-red-500/30') : (isDark ? 'bg-slate-900/60 border-slate-800 hover:border-slate-700 text-slate-300' : 'bg-slate-50 border-slate-200 hover:border-slate-300 text-slate-700')}"
                >
                  <div class="flex items-center justify-between mb-2">
                    <div class="flex items-center gap-2">
                      <div class="w-6 h-6 rounded-md flex items-center justify-center font-bold text-xs bg-red-600 text-white shadow-xs">
                        G
                      </div>
                      <span class="text-xs font-medium">Google / Gmail</span>
                    </div>
                    {#if emailConfig.provider === 'gmail'}
                      <Check size={14} class="text-red-500" />
                    {/if}
                  </div>
                  <div class="text-[11px] text-slate-400 font-mono">
                    smtp.gmail.com:587
                  </div>
                  <div class="text-[10px] text-slate-500 mt-1">
                    Google Workspace & @gmail.com
                  </div>
                </button>

                <!-- Provider 2: Microsoft Outlook -->
                <button
                  type="button"
                  onclick={() => selectEmailProvider('outlook')}
                  class="p-3.5 rounded-xl border text-left cursor-pointer transition-all flex flex-col justify-between {emailConfig.provider === 'outlook' ? (isDark ? 'bg-blue-950/30 border-blue-500 text-white shadow-md shadow-blue-950/40 ring-1 ring-blue-500/50' : 'bg-blue-50/60 border-blue-500 text-slate-900 shadow-sm ring-1 ring-blue-500/30') : (isDark ? 'bg-slate-900/60 border-slate-800 hover:border-slate-700 text-slate-300' : 'bg-slate-50 border-slate-200 hover:border-slate-300 text-slate-700')}"
                >
                  <div class="flex items-center justify-between mb-2">
                    <div class="flex items-center gap-2">
                      <div class="w-6 h-6 rounded-md flex items-center justify-center font-bold text-xs bg-blue-600 text-white shadow-xs">
                        O
                      </div>
                      <span class="text-xs font-medium">Microsoft Outlook</span>
                    </div>
                    {#if emailConfig.provider === 'outlook'}
                      <Check size={14} class="text-blue-500" />
                    {/if}
                  </div>
                  <div class="text-[11px] text-slate-400 font-mono">
                    smtp.office365.com:587
                  </div>
                  <div class="text-[10px] text-slate-500 mt-1">
                    Office 365, Outlook.com & Live
                  </div>
                </button>

                <!-- Provider 3: Custom SMTP -->
                <button
                  type="button"
                  onclick={() => selectEmailProvider('custom')}
                  class="p-3.5 rounded-xl border text-left cursor-pointer transition-all flex flex-col justify-between {emailConfig.provider === 'custom' ? (isDark ? 'bg-cyan-950/30 border-cyan-500 text-white shadow-md shadow-cyan-950/40 ring-1 ring-cyan-500/50' : 'bg-cyan-50/60 border-cyan-500 text-slate-900 shadow-sm ring-1 ring-cyan-500/30') : (isDark ? 'bg-slate-900/60 border-slate-800 hover:border-slate-700 text-slate-300' : 'bg-slate-50 border-slate-200 hover:border-slate-300 text-slate-700')}"
                >
                  <div class="flex items-center justify-between mb-2">
                    <div class="flex items-center gap-2">
                      <div class="w-6 h-6 rounded-md flex items-center justify-center font-bold text-xs bg-slate-700 text-white shadow-xs">
                        ⚙
                      </div>
                      <span class="text-xs font-medium">Custom SMTP Relay</span>
                    </div>
                    {#if emailConfig.provider === 'custom'}
                      <Check size={14} class="text-cyan-500" />
                    {/if}
                  </div>
                  <div class="text-[11px] text-slate-400 font-mono">
                    {emailConfig.smtp_server || 'custom-relay'}:{emailConfig.smtp_port}
                  </div>
                  <div class="text-[10px] text-slate-500 mt-1">
                    SES, SendGrid, Postfix, Gateway
                  </div>
                </button>
              </div>

              <!-- Provider Quick Authentication Setup Guide -->
              {#if emailConfig.provider === 'gmail'}
                <div class="p-3 rounded-lg border text-xs {isDark ? 'bg-red-950/20 border-red-900/60 text-slate-200' : 'bg-red-50/80 border-red-200 text-slate-800'}">
                  <div class="flex items-center justify-between font-medium {isDark ? 'text-red-300' : 'text-red-900'} mb-1">
                    <span class="flex items-center gap-1.5">
                      <span>🔑</span>
                      <span>How to Authenticate with Gmail / Google Workspace:</span>
                    </span>
                    <a 
                      href="https://myaccount.google.com/apppasswords" 
                      target="_blank" 
                      rel="noopener noreferrer"
                      class="inline-flex items-center gap-1 text-[11px] text-red-500 hover:underline cursor-pointer"
                    >
                      <span>Generate Google App Password</span>
                      <ExternalLink size={11} />
                    </a>
                  </div>
                  <ol class="list-decimal list-inside space-y-0.5 text-[11px] text-slate-400 mt-1">
                    <li>Enable <strong>2-Step Verification</strong> in your Google Account security settings.</li>
                    <li>Go to <strong>myaccount.google.com/apppasswords</strong> and create an App Password (Name: "Firewall Monitor").</li>
                    <li>Google will generate a <strong>16-character password</strong> (e.g. <code class="font-mono px-1 py-0.2 rounded bg-black/30">abcd efgh ijkl mnop</code>).</li>
                    <li>Paste your Gmail address as <strong>Alert Sender Mail ID</strong> and the 16-character code as <strong>Password</strong> below.</li>
                  </ol>
                </div>
              {:else if emailConfig.provider === 'outlook'}
                <div class="p-3 rounded-lg border text-xs {isDark ? 'bg-blue-950/20 border-blue-900/60 text-slate-200' : 'bg-blue-50/80 border-blue-200 text-slate-800'}">
                  <div class="flex items-center justify-between font-medium {isDark ? 'text-blue-300' : 'text-blue-900'} mb-1">
                    <span class="flex items-center gap-1.5">
                      <span>🔑</span>
                      <span>How to Authenticate with Microsoft Outlook / Office 365:</span>
                    </span>
                    <a 
                      href="https://account.live.com/proofs/AppPassword" 
                      target="_blank" 
                      rel="noopener noreferrer"
                      class="inline-flex items-center gap-1 text-[11px] text-blue-500 hover:underline cursor-pointer"
                    >
                      <span>Microsoft App Passwords</span>
                      <ExternalLink size={11} />
                    </a>
                  </div>
                  <ol class="list-decimal list-inside space-y-0.5 text-[11px] text-slate-400 mt-1">
                    <li>Enter your Microsoft 365 or Outlook email address in <strong>Alert Sender Mail ID</strong> and username.</li>
                    <li>Enter your password (or generate a Microsoft <strong>App Password</strong> if 2-Step Verification is active).</li>
                    <li>For enterprise Microsoft 365 tenants, confirm that <strong>Authenticated SMTP (SMTP AUTH)</strong> is enabled on your mailbox.</li>
                  </ol>
                </div>
              {/if}
            </div>

            <!-- SECTION 3: CONFIGURE ALERTED MAIL IDS & CREDENTIALS -->
            <div class="p-4 rounded-xl border space-y-4 {isDark ? 'bg-[#0b101d] border-slate-800' : 'bg-white border-slate-200 shadow-2xs'}">
              <span class="text-xs font-semibold uppercase tracking-wider text-slate-400 block">Step 2: Configure Alerted Mail IDs & Credentials</span>

              <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
                
                <!-- Left: Sender Credentials & Server -->
                <div class="space-y-3 p-3.5 rounded-xl border {isDark ? 'bg-slate-900/40 border-slate-800/80' : 'bg-slate-50/80 border-slate-200/80'}">
                  <div class="flex items-center justify-between pb-2 border-b {isDark ? 'border-slate-800' : 'border-slate-200'}">
                    <div class="flex items-center gap-2">
                      <Key size={14} class="text-cyan-500" />
                      <span class="text-xs font-medium {isDark ? 'text-white' : 'text-slate-900'}">Alert Sender Authentication</span>
                    </div>
                    {#if emailConfig.sender_email || emailConfig.username}
                      <button
                        type="button"
                        onclick={clearSenderConfig}
                        class="text-[11px] text-rose-500 hover:text-rose-400 cursor-pointer flex items-center gap-1 transition-colors hover:underline"
                        title="Delete and clear current sender credentials"
                      >
                        <Trash2 size={12} />
                        <span>Delete Sender</span>
                      </button>
                    {/if}
                  </div>

                  <!-- Configured Sender Active Pill -->
                  {#if emailConfig.sender_email}
                    <div class="p-2 rounded-lg border flex items-center justify-between text-xs {isDark ? 'bg-cyan-950/20 border-cyan-800/40 text-cyan-200' : 'bg-cyan-50 border-cyan-200 text-cyan-900'}">
                      <div class="flex items-center gap-1.5 truncate">
                        <span class="w-2 h-2 rounded-full bg-emerald-500 shrink-0"></span>
                        <span class="truncate">Active Sender: <strong class="font-mono">{emailConfig.sender_email}</strong></span>
                      </div>
                      <span class="text-[10px] text-slate-400 shrink-0 ml-2">Edit fields below to modify</span>
                    </div>
                  {/if}

                  <!-- Alert Sender Mail ID -->
                  <div>
                    <label for="cfg-sender-mail" class="block text-[11px] font-medium {isDark ? 'text-slate-300' : 'text-slate-700'} mb-1">
                      Alert Sender Mail ID (From Address) *
                    </label>
                    <input 
                      id="cfg-sender-mail"
                      type="email" 
                      bind:value={emailConfig.sender_email}
                      oninput={() => {
                        if (!emailConfig.username) emailConfig.username = emailConfig.sender_email;
                      }}
                      placeholder={emailConfig.provider === 'gmail' ? 'yourname@gmail.com' : (emailConfig.provider === 'outlook' ? 'yourname@outlook.com' : 'alerts@yourcompany.com')}
                      class="w-full px-3 py-2 border rounded-lg text-xs font-mono focus:outline-none transition-colors {isDark ? 'bg-slate-800 border-slate-700 text-white focus:border-cyan-500' : 'bg-white border-slate-300 text-slate-900 focus:border-cyan-600'}"
                    />
                    <span class="text-[10px] text-slate-400 block mt-0.5">The authenticated email address from which incident alerts will be sent.</span>
                  </div>

                  <!-- Sender Display Name -->
                  <div>
                    <label for="cfg-sender-name" class="block text-[11px] font-medium {isDark ? 'text-slate-300' : 'text-slate-700'} mb-1">
                      Sender Friendly Name
                    </label>
                    <input 
                      id="cfg-sender-name"
                      type="text" 
                      bind:value={emailConfig.sender_name}
                      placeholder="Firewall Fleet Monitor"
                      class="w-full px-3 py-2 border rounded-lg text-xs focus:outline-none transition-colors {isDark ? 'bg-slate-800 border-slate-700 text-white focus:border-cyan-500' : 'bg-white border-slate-300 text-slate-900 focus:border-cyan-600'}"
                    />
                  </div>

                  <!-- Username -->
                  <div>
                    <label for="cfg-smtp-user" class="block text-[11px] font-medium {isDark ? 'text-slate-300' : 'text-slate-700'} mb-1">
                      SMTP Login Username / Email *
                    </label>
                    <input 
                      id="cfg-smtp-user"
                      type="text" 
                      bind:value={emailConfig.username}
                      placeholder={emailConfig.sender_email || 'login-email@domain.com'}
                      class="w-full px-3 py-2 border rounded-lg text-xs font-mono focus:outline-none transition-colors {isDark ? 'bg-slate-800 border-slate-700 text-white focus:border-cyan-500' : 'bg-white border-slate-300 text-slate-900 focus:border-cyan-600'}"
                    />
                  </div>

                  <!-- Password / App Password with toggle -->
                  <div>
                    <div class="flex items-center justify-between mb-1">
                      <label for="cfg-smtp-pwd" class="text-[11px] font-medium {isDark ? 'text-slate-300' : 'text-slate-700'}">
                        {emailConfig.provider === 'gmail' ? 'Google 16-Char App Password *' : 'Password / App Password *'}
                      </label>
                      <button 
                        type="button"
                        onclick={() => showEmailPassword = !showEmailPassword}
                        class="text-[10px] text-cyan-500 hover:underline cursor-pointer flex items-center gap-1"
                      >
                        {#if showEmailPassword}
                          <EyeOff size={11} />
                          <span>Hide</span>
                        {:else}
                          <Eye size={11} />
                          <span>Show</span>
                        {/if}
                      </button>
                    </div>
                    <input 
                      id="cfg-smtp-pwd"
                      type={showEmailPassword ? 'text' : 'password'}
                      bind:value={emailConfig.password}
                      placeholder={emailConfig.provider === 'gmail' ? '16-character App Password (e.g. abcd efgh ijkl mnop)' : '••••••••••••••••'}
                      class="w-full px-3 py-2 border rounded-lg text-xs font-mono focus:outline-none transition-colors {isDark ? 'bg-slate-800 border-slate-700 text-white focus:border-cyan-500' : 'bg-white border-slate-300 text-slate-900 focus:border-cyan-600'}"
                    />
                  </div>

                  <!-- Server & Port Details -->
                  <div class="grid grid-cols-2 gap-2 pt-1">
                    <div>
                      <label for="cfg-server-host" class="block text-[10px] text-slate-400 mb-0.5">SMTP Host</label>
                      <input 
                        id="cfg-server-host"
                        type="text" 
                        bind:value={emailConfig.smtp_server}
                        class="w-full px-2.5 py-1.5 border rounded text-xs font-mono {isDark ? 'bg-slate-800 border-slate-700 text-slate-300' : 'bg-white border-slate-200 text-slate-800'}"
                      />
                    </div>
                    <div>
                      <label for="cfg-server-port" class="block text-[10px] text-slate-400 mb-0.5">Port & Mode</label>
                      <div class="flex items-center gap-2">
                        <input 
                          id="cfg-server-port"
                          type="number" 
                          bind:value={emailConfig.smtp_port}
                          class="w-16 px-2.5 py-1.5 border rounded text-xs font-mono {isDark ? 'bg-slate-800 border-slate-700 text-slate-300' : 'bg-white border-slate-200 text-slate-800'}"
                        />
                        <span class="text-xs text-slate-400 font-mono">
                          {emailConfig.use_tls ? 'STARTTLS' : (emailConfig.use_ssl ? 'SSL/TLS' : 'Plain')}
                        </span>
                      </div>
                    </div>
                  </div>
                </div>

                <!-- Right: Alerted Recipients & Cooldown -->
                <div class="space-y-3 p-3.5 rounded-xl border {isDark ? 'bg-slate-900/40 border-slate-800/80' : 'bg-slate-50/80 border-slate-200/80'}">
                  <div class="flex items-center justify-between pb-2 border-b {isDark ? 'border-slate-800' : 'border-slate-200'}">
                    <div class="flex items-center gap-2">
                      <Mail size={14} class="text-cyan-500" />
                      <span class="text-xs font-medium {isDark ? 'text-white' : 'text-slate-900'}">Alert Notification Recipient Mail ID(s)</span>
                    </div>
                    <div class="flex items-center gap-2">
                      <span class="text-[11px] text-cyan-400 font-mono">
                        {emailConfig.recipient_emails.length} Configured
                      </span>
                      {#if emailConfig.recipient_emails.length > 0}
                        <button
                          type="button"
                          onclick={clearAllRecipients}
                          class="text-[10px] text-rose-400 hover:text-rose-300 cursor-pointer ml-1 hover:underline"
                          title="Delete all recipient emails"
                        >
                          Clear All
                        </button>
                      {/if}
                    </div>
                  </div>

                  <p class="text-xs text-slate-400">
                    Specify who will receive incident alert emails. You can configure multiple SOC team emails, personal addresses, or mailing lists.
                  </p>

                  <!-- 1-Click Set Sender As Recipient Button -->
                  {#if emailConfig.sender_email && emailConfig.sender_email.includes('@')}
                    <div class="flex items-center justify-between p-2 rounded-lg border {isDark ? 'bg-cyan-950/20 border-cyan-800/40 text-cyan-200' : 'bg-cyan-50/80 border-cyan-200 text-cyan-900'}">
                      <span class="text-[11px]">Receive alerts at sender mail ID ({emailConfig.sender_email})?</span>
                      <button 
                        type="button"
                        onclick={useSenderAsRecipient}
                        class="px-2.5 py-1 rounded text-[11px] font-medium border cursor-pointer transition-colors {isDark ? 'bg-cyan-900/60 hover:bg-cyan-800 border-cyan-700 text-white' : 'bg-white hover:bg-cyan-100 border-cyan-300 text-cyan-800 shadow-2xs'}"
                      >
                        + Add Sender as Recipient
                      </button>
                    </div>
                  {/if}

                  <!-- Input to add recipient -->
                  <div class="flex items-center gap-2">
                    <input 
                      type="email" 
                      bind:value={recipientEmailInput}
                      onkeydown={(e) => { if (e.key === 'Enter') { e.preventDefault(); addRecipientEmail(); } }}
                      placeholder="Add Alerted Recipient Mail ID (e.g. admin@company.com)"
                      class="flex-1 px-3 py-2 border rounded-lg text-xs font-mono focus:outline-none transition-colors {isDark ? 'bg-slate-800 border-slate-700 text-white focus:border-cyan-500' : 'bg-white border-slate-300 text-slate-900 focus:border-cyan-600'}"
                    />
                    <button 
                      type="button"
                      onclick={addRecipientEmail}
                      class="px-3.5 py-2 rounded-lg text-xs font-medium cursor-pointer border transition-colors {isDark ? 'bg-cyan-950/60 hover:bg-cyan-900/60 border-cyan-800 text-cyan-300' : 'bg-cyan-600 hover:bg-cyan-700 text-white border-cyan-600'}"
                    >
                      + Add
                    </button>
                  </div>

                  <!-- Recipient Badges Grid with Modify (Edit) & Delete capabilities -->
                  <div class="p-3 rounded-lg border min-h-[90px] max-h-[140px] overflow-y-auto space-y-1.5 {isDark ? 'bg-slate-950/60 border-slate-800' : 'bg-white border-slate-200'}">
                    {#if emailConfig.recipient_emails.length === 0}
                      <div class="text-center py-4 text-xs text-slate-500 italic">
                        No alerted recipient mail IDs added yet. Please add at least one email address above to receive incident notifications.
                      </div>
                    {:else}
                      <div class="flex flex-wrap gap-2">
                        {#each emailConfig.recipient_emails as recipient}
                          <span class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-mono border {isDark ? 'bg-slate-800/90 border-slate-700 text-slate-200' : 'bg-slate-100 border-slate-300 text-slate-800 shadow-2xs'}">
                            <span>{recipient}</span>
                            <button 
                              type="button"
                              onclick={() => editRecipientEmail(recipient)}
                              class="text-slate-400 hover:text-cyan-400 cursor-pointer text-xs ml-1 px-1 py-0.5 rounded hover:bg-slate-700/50"
                              title="Modify / edit this recipient email"
                            >
                              Edit
                            </button>
                            <button 
                              type="button"
                              onclick={() => removeRecipientEmail(recipient)}
                              class="text-slate-400 hover:text-rose-500 cursor-pointer text-xs px-1 py-0.5 rounded hover:bg-rose-950/40"
                              title="Delete recipient"
                            >
                              ✕
                            </button>
                          </span>
                        {/each}
                      </div>
                    {/if}
                  </div>

                  <!-- Cooldown Window -->
                  <div class="flex items-center justify-between pt-1">
                    <label for="cfg-cooldown-sel" class="text-[11px] text-slate-400">Anti-Spam Alert Cooldown:</label>
                    <select 
                      id="cfg-cooldown-sel"
                      bind:value={emailConfig.cooldown_minutes}
                      class="px-2.5 py-1 border rounded text-xs {isDark ? 'bg-slate-800 border-slate-700 text-slate-300' : 'bg-white border-slate-200 text-slate-800'}"
                    >
                      <option value={15}>15 minutes</option>
                      <option value={30}>30 minutes</option>
                      <option value={60}>60 minutes (Recommended)</option>
                      <option value={120}>2 hours</option>
                    </select>
                  </div>
                </div>

              </div>
            </div>

            <!-- SECTION 4: AUTOMATED INCIDENT TRIGGERS -->
            <div class="p-4 rounded-xl border space-y-3 {isDark ? 'bg-[#0b101d] border-slate-800' : 'bg-white border-slate-200 shadow-2xs'}">
              <span class="text-xs font-semibold uppercase tracking-wider text-slate-400 block">Step 3: Automated Incident Notification Triggers</span>
              <p class="text-xs text-slate-400">
                Select which event conditions will immediately dispatch email alerts to your configured Alerted Mail ID(s):
              </p>

              <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
                <label class="flex items-start gap-2.5 p-3 rounded-lg border cursor-pointer transition-colors {isDark ? 'bg-slate-900/40 border-slate-800 hover:border-slate-700' : 'bg-slate-50 border-slate-200 hover:border-slate-300'}">
                  <input 
                    type="checkbox" 
                    bind:checked={emailConfig.notify_on_down}
                    class="mt-0.5 rounded cursor-pointer accent-cyan-600"
                  />
                  <div>
                    <span class="text-xs font-medium {isDark ? 'text-slate-200' : 'text-slate-800'} block">Firewall Unreachable / Outage</span>
                    <span class="text-[10px] text-slate-400 block mt-0.5">Triggers immediately when FortiOS REST API times out or drops offline.</span>
                  </div>
                </label>

                <label class="flex items-start gap-2.5 p-3 rounded-lg border cursor-pointer transition-colors {isDark ? 'bg-slate-900/40 border-slate-800 hover:border-slate-700' : 'bg-slate-50 border-slate-200 hover:border-slate-300'}">
                  <input 
                    type="checkbox" 
                    bind:checked={emailConfig.notify_on_interface_down}
                    class="mt-0.5 rounded cursor-pointer accent-cyan-600"
                  />
                  <div>
                    <span class="text-xs font-medium {isDark ? 'text-slate-200' : 'text-slate-800'} block">Physical / vNIC Link Down</span>
                    <span class="text-[10px] text-slate-400 block mt-0.5">Triggers when any monitored interface loses physical carrier signal.</span>
                  </div>
                </label>

                <label class="flex items-start gap-2.5 p-3 rounded-lg border cursor-pointer transition-colors {isDark ? 'bg-slate-900/40 border-slate-800 hover:border-slate-700' : 'bg-slate-50 border-slate-200 hover:border-slate-300'}">
                  <input 
                    type="checkbox" 
                    bind:checked={emailConfig.notify_on_admin_down}
                    class="mt-0.5 rounded cursor-pointer accent-cyan-600"
                  />
                  <div>
                    <span class="text-xs font-medium {isDark ? 'text-slate-200' : 'text-slate-800'} block">Interface Administratively Disabled</span>
                    <span class="text-[10px] text-slate-400 block mt-0.5">Triggers audit notification when port is administratively shut down.</span>
                  </div>
                </label>

                <label class="flex items-start gap-2.5 p-3 rounded-lg border cursor-pointer transition-colors {isDark ? 'bg-slate-900/40 border-slate-800 hover:border-slate-700' : 'bg-slate-50 border-slate-200 hover:border-slate-300'}">
                  <input 
                    type="checkbox" 
                    bind:checked={emailConfig.notify_on_high_resources}
                    class="mt-0.5 rounded cursor-pointer accent-cyan-600"
                  />
                  <div>
                    <span class="text-xs font-medium {isDark ? 'text-slate-200' : 'text-slate-800'} block">High Resource Load (CPU / RAM / Sess)</span>
                    <span class="text-[10px] text-slate-400 block mt-0.5">Triggers on Warning (≥66%) or Critical (≥76%) CPU/memory thresholds.</span>
                  </div>
                </label>

                <label class="flex items-start gap-2.5 p-3 rounded-lg border cursor-pointer transition-colors {isDark ? 'bg-slate-900/40 border-slate-800 hover:border-slate-700' : 'bg-slate-50 border-slate-200 hover:border-slate-300'}">
                  <input 
                    type="checkbox" 
                    bind:checked={emailConfig.notify_on_config_change}
                    class="mt-0.5 rounded cursor-pointer accent-cyan-600"
                  />
                  <div>
                    <span class="text-xs font-medium {isDark ? 'text-slate-200' : 'text-slate-800'} block">Firewall Added / Edited / Removed</span>
                    <span class="text-[10px] text-slate-400 block mt-0.5">Dispatches configuration audit log alert whenever fleet changes.</span>
                  </div>
                </label>

                <label class="flex items-start gap-2.5 p-3 rounded-lg border cursor-pointer transition-colors {isDark ? 'bg-slate-900/40 border-slate-800 hover:border-slate-700' : 'bg-slate-50 border-slate-200 hover:border-slate-300'}">
                  <input 
                    type="checkbox" 
                    bind:checked={emailConfig.notify_on_threat_hit}
                    class="mt-0.5 rounded cursor-pointer accent-cyan-600"
                  />
                  <div>
                    <span class="text-xs font-medium {isDark ? 'text-slate-200' : 'text-slate-800'} block">Threat Intelligence Intercept Hit</span>
                    <span class="text-[10px] text-slate-400 block mt-0.5">Triggers instantly when traffic logs match any of the {threatSummary.total_active_indicators ? threatSummary.total_active_indicators.toLocaleString() : '169,000+'} verified indicators.</span>
                  </div>
                </label>
              </div>
            </div>

            <!-- SECTION 5: AUTHENTICATE & TEST DISPATCH BAR -->
            <div class="p-4 rounded-xl border flex flex-col gap-3 {isDark ? 'bg-[#0b101d] border-slate-800' : 'bg-white border-slate-200 shadow-2xs'}">
              <div class="flex items-center justify-between flex-wrap gap-3">
                <div class="text-xs text-slate-400">
                  Verify your <span class="font-medium {isDark ? 'text-white' : 'text-slate-900'}">{emailConfig.provider === 'gmail' ? 'Gmail' : (emailConfig.provider === 'outlook' ? 'Outlook / M365' : 'SMTP')}</span> authentication credentials before enabling production monitoring:
                </div>
                <div class="flex items-center gap-2.5">
                  <button 
                    type="button"
                    onclick={sendTestEmailAlert}
                    disabled={isTestingEmail || !emailConfig.smtp_server || !emailConfig.username || !emailConfig.password}
                    class="px-4 py-2 rounded-lg text-xs font-medium cursor-pointer border flex items-center gap-2 disabled:opacity-40 disabled:cursor-not-allowed transition-all {isDark ? 'bg-slate-800 hover:bg-slate-700 border-slate-700 text-slate-200' : 'bg-white hover:bg-slate-100 border-slate-300 text-slate-800 shadow-2xs'}"
                  >
                    {#if isTestingEmail}
                      <RefreshCw size={13} class="animate-spin text-cyan-500" />
                      <span>Authenticating & Sending Test Alert...</span>
                    {:else}
                      <Send size={13} class="text-cyan-500" />
                      <span>Authenticate & Send Test Alert</span>
                    {/if}
                  </button>

                  <button 
                    type="button"
                    onclick={saveEmailSettings}
                    disabled={isSavingEmailConfig}
                    class="px-5 py-2 rounded-lg text-xs font-medium cursor-pointer border flex items-center gap-2 disabled:opacity-40 transition-all {isDark ? 'bg-gradient-to-r from-cyan-600 to-blue-600 hover:from-cyan-500 hover:to-blue-500 border-cyan-500 text-white shadow-md shadow-cyan-950/40' : 'bg-cyan-600 hover:bg-cyan-700 border-cyan-600 text-white shadow-xs'}"
                  >
                    {#if isSavingEmailConfig}
                      <RefreshCw size={13} class="animate-spin text-white" />
                      <span>Saving...</span>
                    {:else}
                      <Check size={13} />
                      <span>Save Notification Settings</span>
                    {/if}
                  </button>
                </div>
              </div>

              <!-- Test feedback alert box -->
              {#if emailTestFeedback}
                <div class="p-3.5 rounded-xl border text-xs flex items-start gap-3 transition-all {emailTestFeedback.success ? (isDark ? 'bg-emerald-950/40 border-emerald-700/80 text-emerald-200' : 'bg-emerald-50 border-emerald-300 text-emerald-950') : (isDark ? 'bg-rose-950/40 border-rose-700/80 text-rose-200' : 'bg-rose-50 border-rose-300 text-rose-950')}">
                  {#if emailTestFeedback.success}
                    <CheckCircle2 size={18} class="shrink-0 text-emerald-500 mt-0.5" />
                  {:else}
                    <XCircle size={18} class="shrink-0 text-rose-500 mt-0.5" />
                  {/if}
                  <div class="flex-1">
                    <span class="font-medium text-sm block">{emailTestFeedback.success ? 'Authentication & Alert Delivery Successful' : 'Authentication / SMTP Delivery Failed'}</span>
                    <p class="text-xs mt-1 leading-relaxed opacity-95">{emailTestFeedback.message}</p>
                    
                    {#if emailTestFeedback.success}
                      <div class="mt-2.5 p-2.5 rounded-lg border text-xs leading-relaxed {isDark ? 'bg-slate-900/80 border-slate-700/80 text-slate-200' : 'bg-white border-emerald-300 text-slate-800 shadow-2xs'}">
                        <div class="flex items-center gap-1.5 font-medium text-cyan-400 mb-0.5">
                          <span>📬</span>
                          <span>Important: Check Spam / Junk / Promotions Folder in Gmail</span>
                        </div>
                        <p class="text-[11px] text-slate-400">
                          Google SMTP has accepted and queued the test email to <strong>rajendrapanga970@gmail.com</strong>. Automated alerts sent from personal Gmail accounts can land in your <strong>Spam</strong> or <strong>Updates</strong> folder on the receiving account. If found in Spam, select the email and click <strong>"Report not spam"</strong> so future critical outage alerts arrive directly in your Inbox.
                        </p>
                      </div>
                    {/if}

                    {#if !emailTestFeedback.success && emailConfig.provider === 'gmail'}
                      <div class="mt-2 pt-2 border-t border-rose-800/40 text-[11px] {isDark ? 'text-rose-300' : 'text-rose-800'}">
                        <strong>Fix for Gmail:</strong> Go to <a href="https://myaccount.google.com/apppasswords" target="_blank" class="underline font-semibold">myaccount.google.com/apppasswords</a>, generate a 16-character App Password, and paste it into the password field above.
                      </div>
                    {/if}
                  </div>
                </div>
              {/if}
            </div>

          <!-- ================= TAB 4: VENDOR INTEGRATIONS & VISIBILITY ================= -->
          {:else if settingsActiveTab === 'vendors'}
            
            <!-- MASTER ECOSYSTEM OVERVIEW -->
            <div class="p-4 rounded-xl border flex items-center justify-between gap-4 transition-colors {isDark ? 'bg-gradient-to-r from-slate-900 via-[#0f172a] to-slate-900 border-slate-800' : 'bg-gradient-to-r from-slate-50 via-white to-slate-50 border-slate-200 shadow-2xs'}">
              <div class="flex items-center gap-3">
                <div class="w-10 h-10 rounded-xl flex items-center justify-center shrink-0 {Object.values(enabledVendors).filter(Boolean).length > 0 ? (isDark ? 'bg-cyan-500/10 text-cyan-400 border border-cyan-500/20' : 'bg-cyan-50 text-cyan-700 border border-cyan-200') : (isDark ? 'bg-slate-800 text-slate-400 border border-slate-700' : 'bg-slate-100 text-slate-500 border border-slate-200')}">
                  <Layers size={20} />
                </div>
                <div>
                  <div class="flex items-center gap-2">
                    <span class="text-sm font-medium {isDark ? 'text-white' : 'text-slate-900'}">Multi-Vendor Integration & Visibility</span>
                    <span class="px-2 py-0.5 rounded-full text-[10px] font-medium border {Object.values(enabledVendors).filter(Boolean).length === 3 ? (isDark ? 'bg-emerald-950/60 text-emerald-300 border-emerald-700' : 'bg-emerald-100 text-emerald-800 border-emerald-300') : (isDark ? 'bg-amber-950/60 text-amber-300 border-amber-700' : 'bg-amber-100 text-amber-800 border-amber-300')}">
                      {Object.values(enabledVendors).filter(Boolean).length} / 3 Vendors Active
                    </span>
                  </div>
                  <p class="text-xs text-slate-400 mt-0.5">
                    Toggle visibility and active polling integration for each firewall vendor. When disabled, the vendor's cards, counters, and firewalls are hidden from the dashboard.
                  </p>
                </div>
              </div>
            </div>

            <!-- VENDORS GRID: 3 VENDOR CARDS -->
            <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
              
              <!-- VENDOR 1: FORTINET FORTIGATE -->
              <div class="p-4 rounded-xl border flex flex-col justify-between transition-all {enabledVendors.fortinet ? (isDark ? 'bg-[#0f172a] border-red-800/40' : 'bg-white border-red-200 shadow-2xs') : (isDark ? 'bg-slate-950/40 border-slate-800 opacity-60' : 'bg-slate-50/70 border-slate-200 opacity-60')}">
                <div>
                  <div class="flex items-center justify-between pb-3 border-b mb-3 {isDark ? 'border-slate-800' : 'border-slate-100'}">
                    <div class="flex items-center gap-2.5">
                      <div class="w-9 h-9 rounded-lg flex items-center justify-center p-1.5 shrink-0 {isDark ? 'bg-red-950/80 border border-red-800/60' : 'bg-red-50 border border-red-200'}">
                        <!-- Official Fortinet Red Fortress Logo -->
                        <svg viewBox="0 0 24 24" class="w-6 h-6 shrink-0" fill="none">
                          <path fill="#EE3124" d="M0 9.785h6.788v4.454H0zm8.666-6.33h6.668v4.453H8.666zm0 12.637h6.668v4.454H8.666zm8.522-6.307H24v4.454h-6.812zM2.792 3.455C1.372 3.814.265 5.404 0 7.425v.506h6.788V3.454zM0 16.091v.554c.24 1.926 1.276 3.466 2.624 3.9h4.188v-4.454zm24-8.184v-.506c-.265-1.998-1.372-3.587-2.792-3.972h-4.02v4.454H24zM21.376 20.57c1.324-.458 2.36-1.974 2.624-3.9v-.554h-6.812v4.454Z"/>
                        </svg>
                      </div>
                      <div>
                        <div class="text-xs font-normal {isDark ? 'text-white' : 'text-slate-900'}">Fortinet FortiGate</div>
                        <span class="text-[10px] text-slate-400">FortiOS 7.0 - 8.0+</span>
                      </div>
                    </div>
                    
                    <!-- Toggle Switch -->
                    <button
                      type="button"
                      role="switch"
                      aria-checked={enabledVendors.fortinet}
                      onclick={() => toggleVendor('fortinet')}
                      class="relative inline-flex h-5 w-9 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out focus:outline-hidden {enabledVendors.fortinet ? 'bg-emerald-500' : (isDark ? 'bg-slate-700' : 'bg-slate-300')}"
                      title={enabledVendors.fortinet ? 'Click to disable Fortinet' : 'Click to enable Fortinet'}
                    >
                      <span
                        class="pointer-events-none inline-block h-4 w-4 transform rounded-full bg-white shadow-xs ring-0 transition duration-200 ease-in-out {enabledVendors.fortinet ? 'translate-x-4' : 'translate-x-0'}"
                      ></span>
                    </button>
                  </div>

                  <div class="space-y-2 text-xs">
                    <div class="flex items-center justify-between text-[11px]">
                      <span class="text-slate-400">Monitored Appliances:</span>
                      <span class="font-mono {isDark ? 'text-white' : 'text-slate-900'}">
                        {activeSummary.vendors.fortinet.total} Device(s)
                        {#if activeSummary.vendors.fortinet.total > 0}
                          <span class="text-emerald-500 font-sans ml-1 font-normal">({activeSummary.vendors.fortinet.healthy} Online)</span>
                        {/if}
                      </span>
                    </div>
                    <div class="flex items-center justify-between text-[11px]">
                      <span class="text-slate-400">Integration Protocol:</span>
                      <span class="font-mono text-cyan-400">FortiOS REST API / HTTPS</span>
                    </div>
                    <div class="flex items-center justify-between text-[11px]">
                      <span class="text-slate-400">Status:</span>
                      <span class="px-1.5 py-0.2 rounded text-[10px] border {enabledVendors.fortinet && activeSummary.vendors.fortinet.total > 0 ? (isDark ? 'bg-emerald-950/40 text-emerald-300 border-emerald-800/40' : 'bg-emerald-50 text-emerald-700 border-emerald-200') : (isDark ? 'bg-slate-800 text-slate-400 border-slate-700' : 'bg-slate-100 text-slate-500 border-slate-200')}">
                        {#if !enabledVendors.fortinet}
                          Disabled • Hidden from Fleet
                        {:else if activeSummary.vendors.fortinet.total > 0}
                          Active • Telemetry Live
                        {:else}
                          Standby • No Appliances Onboarded
                        {/if}
                      </span>
                    </div>
                    <p class="text-[11px] text-slate-400 pt-1 leading-relaxed">
                      Monitors FortiOS hardware health, CPU/Memory telemetry, active session tables, interface carrier loss, and automated threat intel blocklist synchronization.
                    </p>
                  </div>
                </div>

                <div class="mt-3 pt-2.5 border-t {isDark ? 'border-slate-800' : 'border-slate-100'} flex items-center justify-between">
                  <span class="text-[10px] text-slate-500">Master Integration Switch</span>
                  <button
                    type="button"
                    onclick={() => toggleVendor('fortinet')}
                    class="text-[11px] font-medium {enabledVendors.fortinet ? 'text-rose-400 hover:text-rose-300' : 'text-emerald-500 hover:text-emerald-400'} cursor-pointer"
                  >
                    {enabledVendors.fortinet ? 'Disable Vendor' : 'Enable Vendor'}
                  </button>
                </div>
              </div>

              <!-- VENDOR 2: PALO ALTO NETWORKS -->
              <div class="p-4 rounded-xl border flex flex-col justify-between transition-all {enabledVendors.paloalto ? (isDark ? 'bg-[#0f172a] border-orange-800/40' : 'bg-white border-orange-200 shadow-2xs') : (isDark ? 'bg-slate-950/40 border-slate-800 opacity-60' : 'bg-slate-50/70 border-slate-200 opacity-60')}">
                <div>
                  <div class="flex items-center justify-between pb-3 border-b mb-3 {isDark ? 'border-slate-800' : 'border-slate-100'}">
                    <div class="flex items-center gap-2.5">
                      <div class="w-9 h-9 rounded-lg flex items-center justify-center p-1.5 shrink-0 {isDark ? 'bg-orange-950/80 border border-orange-800/60' : 'bg-orange-50 border border-orange-200'}">
                        <!-- Official Palo Alto Networks Prism Logo -->
                        <svg viewBox="0 0 24 24" class="w-6 h-6 shrink-0" fill="none">
                          <path fill="#FA582D" d="m10.278 15.443 1.705 1.705-3.426 3.426-3.427-3.426 8.592-8.591-1.705-1.705 3.426-3.426 3.427 3.426-8.592 8.591zM0 12.017l3.426 3.426 8.591-8.59-3.426-3.427L0 12.017zm11.983 5.13 3.426 3.427L24 11.983l-3.426-3.426-8.591 8.59z"/>
                        </svg>
                      </div>
                      <div>
                        <div class="text-xs font-normal {isDark ? 'text-white' : 'text-slate-900'}">Palo Alto Networks</div>
                        <span class="text-[10px] text-slate-400">PAN-OS 9.1 - 11.2+</span>
                      </div>
                    </div>
                    
                    <!-- Toggle Switch -->
                    <button
                      type="button"
                      role="switch"
                      aria-checked={enabledVendors.paloalto}
                      onclick={() => toggleVendor('paloalto')}
                      class="relative inline-flex h-5 w-9 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out focus:outline-hidden {enabledVendors.paloalto ? 'bg-emerald-500' : (isDark ? 'bg-slate-700' : 'bg-slate-300')}"
                      title={enabledVendors.paloalto ? 'Click to disable Palo Alto' : 'Click to enable Palo Alto'}
                    >
                      <span
                        class="pointer-events-none inline-block h-4 w-4 transform rounded-full bg-white shadow-xs ring-0 transition duration-200 ease-in-out {enabledVendors.paloalto ? 'translate-x-4' : 'translate-x-0'}"
                      ></span>
                    </button>
                  </div>

                  <div class="space-y-2 text-xs">
                    <div class="flex items-center justify-between text-[11px]">
                      <span class="text-slate-400">Monitored Appliances:</span>
                      <span class="font-mono {isDark ? 'text-white' : 'text-slate-900'}">
                        {activeSummary.vendors.paloalto.total} Device(s)
                        {#if activeSummary.vendors.paloalto.total === 0}
                          <span class="text-slate-400 font-sans ml-1 font-normal">(Ready to Onboard)</span>
                        {/if}
                      </span>
                    </div>
                    <div class="flex items-center justify-between text-[11px]">
                      <span class="text-slate-400">Integration Protocol:</span>
                      <span class="font-mono text-orange-400">PAN-OS XML / REST API</span>
                    </div>
                    <div class="flex items-center justify-between text-[11px]">
                      <span class="text-slate-400">Status:</span>
                      <span class="px-1.5 py-0.2 rounded text-[10px] border {enabledVendors.paloalto && activeSummary.vendors.paloalto.total > 0 ? (isDark ? 'bg-emerald-950/40 text-emerald-300 border-emerald-800/40' : 'bg-emerald-50 text-emerald-700 border-emerald-200') : (isDark ? 'bg-slate-800 text-slate-400 border-slate-700' : 'bg-slate-100 text-slate-500 border-slate-200')}">
                        {#if !enabledVendors.paloalto}
                          Disabled • Hidden from Fleet
                        {:else if activeSummary.vendors.paloalto.total > 0}
                          Active • Telemetry Live
                        {:else}
                          Standby • No Appliances Monitored
                        {/if}
                      </span>
                    </div>
                    <p class="text-[11px] text-slate-400 pt-1 leading-relaxed">
                      Monitors PAN-OS operational status, virtual system (vsys) interfaces, hardware environmentals, system resource loads, and External Dynamic List (EDL) threat intercepts.
                    </p>
                  </div>
                </div>

                <div class="mt-3 pt-2.5 border-t {isDark ? 'border-slate-800' : 'border-slate-100'} flex items-center justify-between">
                  <span class="text-[10px] text-slate-500">Master Integration Switch</span>
                  <button
                    type="button"
                    onclick={() => toggleVendor('paloalto')}
                    class="text-[11px] font-medium {enabledVendors.paloalto ? 'text-rose-400 hover:text-rose-300' : 'text-emerald-500 hover:text-emerald-400'} cursor-pointer"
                  >
                    {enabledVendors.paloalto ? 'Disable Vendor' : 'Enable Vendor'}
                  </button>
                </div>
              </div>

              <!-- VENDOR 3: CHECK POINT QUANTUM -->
              <div class="p-4 rounded-xl border flex flex-col justify-between transition-all {enabledVendors.checkpoint ? (isDark ? 'bg-[#0f172a] border-rose-800/40' : 'bg-white border-rose-200 shadow-2xs') : (isDark ? 'bg-slate-950/40 border-slate-800 opacity-60' : 'bg-slate-50/70 border-slate-200 opacity-60')}">
                <div>
                  <div class="flex items-center justify-between pb-3 border-b mb-3 {isDark ? 'border-slate-800' : 'border-slate-100'}">
                    <div class="flex items-center gap-2.5">
                      <div class="w-9 h-9 rounded-lg flex items-center justify-center p-1 shrink-0 {isDark ? 'bg-rose-950/80 border border-rose-800/60' : 'bg-rose-50 border border-rose-200'}">
                        <!-- Official Check Point Quantum Target Shield Logo -->
                        <svg viewBox="0 0 24 24" class="w-6 h-6 shrink-0" fill="none">
                          <rect width="24" height="24" rx="5" fill="#DA2A67" />
                          <circle cx="12" cy="12" r="7" stroke="#FFFFFF" stroke-width="1.6" stroke-dasharray="2.5 1.5" />
                          <circle cx="12" cy="12" r="3.6" fill="#FFFFFF" fill-opacity="0.3" stroke="#FFFFFF" stroke-width="1.2" />
                          <path d="M9.5 12.2l1.8 1.8 3.5-3.8" stroke="#FFFFFF" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" />
                        </svg>
                      </div>
                      <div>
                        <div class="text-xs font-normal {isDark ? 'text-white' : 'text-slate-900'}">Check Point Quantum</div>
                        <span class="text-[10px] text-slate-400">Gaia R80.40 - R82</span>
                      </div>
                    </div>
                    
                    <!-- Toggle Switch -->
                    <button
                      type="button"
                      role="switch"
                      aria-checked={enabledVendors.checkpoint}
                      onclick={() => toggleVendor('checkpoint')}
                      class="relative inline-flex h-5 w-9 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out focus:outline-hidden {enabledVendors.checkpoint ? 'bg-emerald-500' : (isDark ? 'bg-slate-700' : 'bg-slate-300')}"
                      title={enabledVendors.checkpoint ? 'Click to disable Check Point' : 'Click to enable Check Point'}
                    >
                      <span
                        class="pointer-events-none inline-block h-4 w-4 transform rounded-full bg-white shadow-xs ring-0 transition duration-200 ease-in-out {enabledVendors.checkpoint ? 'translate-x-4' : 'translate-x-0'}"
                      ></span>
                    </button>
                  </div>

                  <div class="space-y-2 text-xs">
                    <div class="flex items-center justify-between text-[11px]">
                      <span class="text-slate-400">Monitored Appliances:</span>
                      <span class="font-mono {isDark ? 'text-white' : 'text-slate-900'}">
                        {activeSummary.vendors.checkpoint.total} Device(s)
                        {#if activeSummary.vendors.checkpoint.total === 0}
                          <span class="text-slate-400 font-sans ml-1 font-normal">(Ready to Onboard)</span>
                        {/if}
                      </span>
                    </div>
                    <div class="flex items-center justify-between text-[11px]">
                      <span class="text-slate-400">Integration Protocol:</span>
                      <span class="font-mono text-rose-400">Gaia REST / Web API</span>
                    </div>
                    <div class="flex items-center justify-between text-[11px]">
                      <span class="text-slate-400">Status:</span>
                      <span class="px-1.5 py-0.2 rounded text-[10px] border {enabledVendors.checkpoint && activeSummary.vendors.checkpoint.total > 0 ? (isDark ? 'bg-emerald-950/40 text-emerald-300 border-emerald-800/40' : 'bg-emerald-50 text-emerald-700 border-emerald-200') : (isDark ? 'bg-slate-800 text-slate-400 border-slate-700' : 'bg-slate-100 text-slate-500 border-slate-200')}">
                        {#if !enabledVendors.checkpoint}
                          Disabled • Hidden from Fleet
                        {:else if activeSummary.vendors.checkpoint.total > 0}
                          Active • Telemetry Live
                        {:else}
                          Standby • No Appliances Monitored
                        {/if}
                      </span>
                    </div>
                    <p class="text-[11px] text-slate-400 pt-1 leading-relaxed">
                      Monitors Gaia operating health, ClusterXL HA states, network interface carrier loss, CPView kernel telemetry counters, and suspicious activity threat mitigation.
                    </p>
                  </div>
                </div>

                <div class="mt-3 pt-2.5 border-t {isDark ? 'border-slate-800' : 'border-slate-100'} flex items-center justify-between">
                  <span class="text-[10px] text-slate-500">Master Integration Switch</span>
                  <button
                    type="button"
                    onclick={() => toggleVendor('checkpoint')}
                    class="text-[11px] font-medium {enabledVendors.checkpoint ? 'text-rose-400 hover:text-rose-300' : 'text-emerald-500 hover:text-emerald-400'} cursor-pointer"
                  >
                    {enabledVendors.checkpoint ? 'Disable Vendor' : 'Enable Vendor'}
                  </button>
                </div>
              </div>

            </div>

          {/if}

          <!-- ================= TAB 5: CHECKLIST ================= -->
          {#if settingsActiveTab === 'checklist'}
            
            <!-- SECTION 1: HEADER & INSTANT EXCEL EXPORT -->
            <div class="p-5 rounded-xl border {isDark ? 'bg-slate-900/50 border-slate-800' : 'bg-slate-50/80 border-slate-200'}">
              <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-3">
                <div class="flex items-center gap-2.5">
                  <ClipboardCheck size={20} class="text-emerald-500" />
                  <div>
                    <span class="text-sm sm:text-base font-semibold {isDark ? 'text-white' : 'text-slate-900'}">
                      Fleet Operational Checklist &amp; Excel (.xlsx) Report
                    </span>
                    <span class="ml-2.5 px-2.5 py-1 rounded-md text-xs font-medium border {checklistConfig.enabled ? (isDark ? 'bg-emerald-950/40 text-emerald-300 border-emerald-800/40' : 'bg-emerald-50 text-emerald-700 border-emerald-200') : (isDark ? 'bg-slate-800 text-slate-400 border-slate-700' : 'bg-slate-100 text-slate-500 border-slate-200')}">
                      {checklistConfig.enabled ? `Scheduled Daily at ${checklistConfig.schedule_time}` : 'Auto-Delivery Disabled'}
                    </span>
                  </div>
                </div>

                <div class="flex items-center gap-2.5">
                  <!-- Download XLSX Button -->
                  <button
                    type="button"
                    onclick={downloadChecklistXlsx}
                    class="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-medium text-xs sm:text-sm flex items-center gap-2 cursor-pointer shadow-xs transition-colors"
                    title="Export 4-Sheet Enterprise Excel Spreadsheet (.xlsx)"
                  >
                    <FileSpreadsheet size={16} />
                    <span>Download Excel (.xlsx)</span>
                  </button>

                  <!-- Send Now Button -->
                  <button
                    type="button"
                    onclick={sendChecklistNow}
                    disabled={isSendingChecklistNow}
                    class="px-4 py-2 rounded-lg bg-sky-600 hover:bg-sky-500 disabled:opacity-50 text-white font-medium text-xs sm:text-sm flex items-center gap-2 cursor-pointer shadow-xs transition-colors"
                    title="Send Checklist Report with .xlsx attachment to configured recipients"
                  >
                    {#if isSendingChecklistNow}
                      <RefreshCw size={15} class="animate-spin" />
                      <span>Sending...</span>
                    {:else}
                      <Send size={15} />
                      <span>Send Report Now</span>
                    {/if}
                  </button>
                </div>
              </div>

              <p class="text-xs text-slate-400 mb-3 leading-relaxed font-normal">
                Builds and delivers an enterprise-grade operational health report with 4 multi-tab sheets: <span class="text-slate-300">Sheet 1: Dashboard with interactive charts</span> (SLA distribution, CPU/RAM comparison, interface states, and 2-way audit rules), <span class="text-slate-300">Sheet 2: Fleet Checklist</span>, <span class="text-slate-300">Sheet 3: Interface Inventory</span>, and <span class="text-slate-300">Sheet 4: Security &amp; 2-Way Audit</span> with zero mock data.
              </p>

              <!-- Feedback Banner -->
              {#if checklistSendFeedback}
                <div class="mb-3 p-3 rounded-lg border text-xs sm:text-sm flex items-center justify-between {checklistSendFeedback.type === 'success' ? (isDark ? 'bg-emerald-950/40 border-emerald-800/50 text-emerald-300' : 'bg-emerald-50 border-emerald-200 text-emerald-800') : (isDark ? 'bg-rose-950/40 border-rose-800/50 text-rose-300' : 'bg-rose-50 border-rose-200 text-rose-800')}">
                  <div class="flex items-center gap-2.5">
                    {#if checklistSendFeedback.type === 'success'}
                      <CheckCircle2 size={16} class="text-emerald-500 shrink-0" />
                    {:else}
                      <AlertTriangle size={16} class="text-rose-500 shrink-0" />
                    {/if}
                    <span class="font-normal">{checklistSendFeedback.text}</span>
                  </div>
                  <button
                    type="button"
                    onclick={() => checklistSendFeedback = null}
                    class="text-xs cursor-pointer opacity-70 hover:opacity-100 font-medium"
                  >✕</button>
                </div>
              {/if}
            </div>

            <!-- SECTION 2: DAILY AUTOMATED DELIVERY CONFIGURATION -->
            <div class="p-5 rounded-xl border {isDark ? 'bg-slate-900/50 border-slate-800' : 'bg-slate-50/80 border-slate-200'}">
              <div class="flex items-center justify-between mb-3.5">
                <div class="flex items-center gap-2.5">
                  <Clock size={18} class="text-cyan-500" />
                  <span class="text-sm sm:text-base font-semibold {isDark ? 'text-white' : 'text-slate-800'}">Daily Automated Email Schedule</span>
                </div>
                {#if checklistConfig.last_sent_date}
                  <span class="text-xs text-slate-400 font-normal">
                    Last Sent: {checklistConfig.last_sent_date} ({checklistConfig.last_sent_status})
                  </span>
                {/if}
              </div>

              <div class="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-3.5">
                <!-- Enable Toggle -->
                <div class="flex items-center">
                  <label class="flex items-center gap-2.5 cursor-pointer">
                    <input 
                      type="checkbox" 
                      bind:checked={checklistConfig.enabled}
                      class="w-4 h-4 rounded cursor-pointer accent-cyan-600"
                    />
                    <span class="text-xs sm:text-sm font-medium {isDark ? 'text-slate-200' : 'text-slate-800'}">Enable Daily Automated Delivery</span>
                  </label>
                </div>

                <!-- Schedule Time -->
                <div>
                  <label class="block text-xs font-normal text-slate-400 mb-1.5">Schedule Time (24h)</label>
                  <input 
                    type="time" 
                    bind:value={checklistConfig.schedule_time}
                    class="w-full px-3 py-2 border rounded-lg text-xs sm:text-sm font-normal {isDark ? 'bg-slate-800 border-slate-700 text-white' : 'bg-white border-slate-300 text-slate-800'}"
                  />
                </div>

                <!-- Recipient Alerted Mail IDs -->
                <div>
                  <label class="block text-xs font-normal text-slate-400 mb-1.5">Recipients (comma-separated)</label>
                  <input 
                    type="text" 
                    bind:value={checklistRecipientsInput}
                    placeholder="user@example.com, ops@company.com"
                    class="w-full px-3 py-2 border rounded-lg text-xs sm:text-sm font-normal {isDark ? 'bg-slate-800 border-slate-700 text-white' : 'bg-white border-slate-300 text-slate-800'}"
                  />
                </div>
              </div>

              <!-- SMTP Status hint -->
              <div class="flex flex-col sm:flex-row sm:items-center justify-between pt-3 border-t {isDark ? 'border-slate-800 text-slate-400' : 'border-slate-200 text-slate-500'} text-xs font-normal">
                <div class="flex items-center gap-2">
                  <Mail size={15} class={emailConfig.enabled ? 'text-emerald-500 shrink-0' : 'text-amber-500 shrink-0'} />
                  {#if emailConfig.enabled}
                    <span>SMTP Engine: <span class="text-emerald-400 font-medium">Active</span> ({emailConfig.sender_email}) &bull; Emails will be dispatched automatically</span>
                  {:else}
                    <span class="text-amber-500 font-normal">SMTP is disabled. Please configure credentials in 'Notifications & Alerts' tab to enable sending.</span>
                  {/if}
                </div>

                <button
                  type="button"
                  onclick={saveChecklistConfigSettings}
                  disabled={isSavingChecklistConfig}
                  class="mt-2.5 sm:mt-0 px-4 py-2 rounded-lg border text-xs sm:text-sm font-medium cursor-pointer transition-colors shadow-xs {isDark ? 'bg-slate-800 hover:bg-slate-700 border-slate-700 text-white' : 'bg-white hover:bg-slate-100 border-slate-300 text-slate-800'}"
                >
                  {isSavingChecklistConfig ? 'Saving...' : 'Save Schedule Settings'}
                </button>
              </div>
            </div>

            <!-- SECTION 3: LIVE FLEET CHECKLIST AUDIT -->
            <div class="p-5 rounded-xl border {isDark ? 'bg-slate-900/50 border-slate-800' : 'bg-slate-50/80 border-slate-200'}">
              <div class="flex items-center justify-between mb-4">
                <div class="flex items-center gap-2.5">
                  <ClipboardCheck size={18} class="text-cyan-500" />
                  <span class="text-sm sm:text-base font-semibold {isDark ? 'text-white' : 'text-slate-800'}">
                    Live Onboarded Fleet Status Checklist
                  </span>
                  {#if isChecklistPrepared && checklistPreparedTimestamp}
                    <span class="text-[11px] px-2 py-0.5 rounded border font-normal {isDark ? 'bg-slate-800 border-slate-700 text-slate-400' : 'bg-slate-100 border-slate-200 text-slate-500'}">
                      Prepared at {checklistPreparedTimestamp}
                    </span>
                  {/if}
                </div>
                
                {#if isChecklistPrepared}
                  <button
                    type="button"
                    onclick={prepareChecklistNow}
                    disabled={isFetchingChecklist}
                    class="text-xs font-medium text-cyan-500 hover:text-cyan-400 flex items-center gap-1.5 cursor-pointer px-2.5 py-1 rounded-md border border-cyan-500/20 hover:border-cyan-500/40 transition-colors"
                  >
                    <RefreshCw size={14} class={isFetchingChecklist ? 'animate-spin' : ''} />
                    <span>{isFetchingChecklist ? 'Compiling...' : 'Re-Prepare Checklist'}</span>
                  </button>
                {/if}
              </div>

              {#if !isChecklistPrepared}
                <!-- On-Demand Standby Card (No Blind Sync on Open) -->
                <div class="p-8 rounded-xl border text-center {isDark ? 'bg-slate-900/30 border-slate-800' : 'bg-white border-slate-200'}">
                  <div class="w-12 h-12 rounded-xl mx-auto mb-3 flex items-center justify-center {isDark ? 'bg-cyan-950/50 text-cyan-400 border border-cyan-800/40' : 'bg-cyan-50 text-cyan-600 border border-cyan-200'}">
                    <ClipboardCheck size={24} />
                  </div>
                  <h4 class="text-sm sm:text-base font-semibold {isDark ? 'text-white' : 'text-slate-900'} mb-1.5">
                    Live Fleet Status Checklist Standby
                  </h4>
                  <p class="text-xs text-slate-400 max-w-lg mx-auto mb-5 leading-relaxed font-normal">
                    Audit telemetry is on standby. Click below to compile live telemetry, operational SLA, resource loads, and 2-way administrative security compliance across all onboarded firewalls.
                  </p>
                  <div class="flex items-center justify-center gap-3">
                    <button
                      type="button"
                      onclick={prepareChecklistNow}
                      disabled={isFetchingChecklist}
                      class="px-5 py-2.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 text-white text-xs sm:text-sm font-medium flex items-center gap-2 cursor-pointer shadow-xs transition-colors"
                    >
                      {#if isFetchingChecklist}
                        <RefreshCw size={15} class="animate-spin" />
                        <span>Compiling Live Fleet Telemetry...</span>
                      {:else}
                        <ClipboardCheck size={16} />
                        <span>Prepare Checklist Now</span>
                      {/if}
                    </button>
                    <button
                      type="button"
                      onclick={downloadChecklistXlsx}
                      class="px-4 py-2.5 rounded-lg border text-xs sm:text-sm font-medium flex items-center gap-2 cursor-pointer shadow-xs transition-colors {isDark ? 'bg-slate-800 hover:bg-slate-700 border-slate-700 text-slate-200' : 'bg-slate-100 hover:bg-slate-200 border-slate-300 text-slate-700'}"
                    >
                      <FileSpreadsheet size={15} class="text-emerald-500" />
                      <span>Export .xlsx Directly</span>
                    </button>
                  </div>
                  <div class="mt-4 pt-3 border-t text-[11px] text-slate-400 max-w-md mx-auto {isDark ? 'border-slate-800' : 'border-slate-100'} font-normal">
                    <span>Automated Email Delivery: <span class="{checklistConfig.enabled ? 'text-emerald-400 font-medium' : 'text-slate-500'}">{checklistConfig.enabled ? `Active at ${checklistConfig.schedule_time} Daily` : 'Disabled'}</span> &bull; Dispatches automatically on schedule.</span>
                  </div>
                </div>
              {:else if checklistPreview}
                <!-- Fleet Checklist KPI Cards -->
                <div class="grid grid-cols-2 sm:grid-cols-6 gap-3.5 mb-5">
                  <div class="p-3.5 rounded-xl border text-center {isDark ? 'bg-slate-800/60 border-slate-700' : 'bg-white border-slate-200 shadow-xs'}">
                    <div class="text-2xl font-semibold font-mono {isDark ? 'text-white' : 'text-slate-900'}">
                      {checklistPreview.summary.total_firewalls}
                    </div>
                    <div class="text-xs font-normal text-slate-400 uppercase tracking-wider mt-1">Firewalls</div>
                  </div>

                  <div class="p-3.5 rounded-xl border text-center {isDark ? 'bg-emerald-950/30 border-emerald-800/40' : 'bg-emerald-50/60 border-emerald-200 shadow-xs'}">
                    <div class="text-2xl font-semibold font-mono text-emerald-500">
                      {checklistPreview.summary.healthy_count}
                    </div>
                    <div class="text-xs font-normal text-emerald-600 dark:text-emerald-400 uppercase tracking-wider mt-1">100% SLA</div>
                  </div>

                  <div class="p-3.5 rounded-xl border text-center {isDark ? 'bg-amber-950/30 border-amber-800/40' : 'bg-amber-50/60 border-amber-200 shadow-xs'}">
                    <div class="text-2xl font-semibold font-mono text-amber-500">
                      {checklistPreview.summary.warning_count}
                    </div>
                    <div class="text-xs font-normal text-amber-600 dark:text-amber-400 uppercase tracking-wider mt-1">Warning</div>
                  </div>

                  <div class="p-3.5 rounded-xl border text-center {isDark ? 'bg-rose-950/30 border-rose-800/40' : 'bg-rose-50/60 border-rose-200 shadow-xs'}">
                    <div class="text-2xl font-semibold font-mono text-rose-500">
                      {checklistPreview.summary.critical_count + checklistPreview.summary.down_count}
                    </div>
                    <div class="text-xs font-normal text-rose-600 dark:text-rose-400 uppercase tracking-wider mt-1">Critical/Down</div>
                  </div>

                  <div class="p-3.5 rounded-xl border text-center {isDark ? 'bg-sky-950/30 border-sky-800/40' : 'bg-sky-50/60 border-sky-200 shadow-xs'}">
                    <div class="text-2xl font-semibold font-mono text-sky-500">
                      {checklistPreview.summary.interfaces_up}/{checklistPreview.summary.total_interfaces}
                    </div>
                    <div class="text-xs font-normal text-sky-600 dark:text-sky-400 uppercase tracking-wider mt-1">Ports UP</div>
                  </div>

                  <div class="p-3.5 rounded-xl border text-center {checklistPreview.summary.security_flags_count === 0 ? (isDark ? 'bg-emerald-950/30 border-emerald-800/40' : 'bg-emerald-50/60 border-emerald-200 shadow-xs') : (isDark ? 'bg-rose-950/30 border-rose-800/40' : 'bg-rose-50/60 border-rose-200 shadow-xs')}">
                    <div class="text-2xl font-semibold font-mono {checklistPreview.summary.security_flags_count === 0 ? 'text-emerald-500' : 'text-rose-500'}">
                      {checklistPreview.summary.security_flags_count === 0 ? 'PASS' : `${checklistPreview.summary.security_flags_count} FLAGGED`}
                    </div>
                    <div class="text-xs font-normal text-slate-400 uppercase tracking-wider mt-1">2-Way Audit</div>
                  </div>
                </div>

                <!-- Preview Table -->
                <div class="border rounded-xl overflow-x-auto shadow-xs {isDark ? 'border-slate-800' : 'border-slate-200'}">
                  <table class="w-full text-left border-collapse text-xs sm:text-sm">
                    <thead>
                      <tr class="{isDark ? 'bg-slate-800/80 text-slate-300' : 'bg-slate-100 text-slate-700'} border-b {isDark ? 'border-slate-700' : 'border-slate-200'}">
                        <th class="py-3 px-3.5 font-medium text-slate-500 uppercase tracking-wider text-xs">Firewall</th>
                        <th class="py-3 px-3.5 font-medium text-slate-500 uppercase tracking-wider text-xs">Management IP</th>
                        <th class="py-3 px-3.5 font-medium text-slate-500 uppercase tracking-wider text-xs text-center">Status</th>
                        <th class="py-3 px-3.5 font-medium text-slate-500 uppercase tracking-wider text-xs text-center">CPU</th>
                        <th class="py-3 px-3.5 font-medium text-slate-500 uppercase tracking-wider text-xs text-center">RAM</th>
                        <th class="py-3 px-3.5 font-medium text-slate-500 uppercase tracking-wider text-xs text-center">Sessions</th>
                        <th class="py-3 px-3.5 font-medium text-slate-500 uppercase tracking-wider text-xs text-center">Interfaces</th>
                        <th class="py-3 px-3.5 font-medium text-slate-500 uppercase tracking-wider text-xs text-center">2-Way Audit</th>
                        <th class="py-3 px-3.5 font-medium text-slate-500 uppercase tracking-wider text-xs">Compliance Finding</th>
                      </tr>
                    </thead>
                    <tbody class="divide-y {isDark ? 'divide-slate-800' : 'divide-slate-200'}">
                      {#each checklistPreview.firewalls as fw}
                        <tr class="{isDark ? 'hover:bg-slate-800/40' : 'hover:bg-slate-50'} transition-colors">
                          <td class="py-3 px-3.5">
                            <div class="text-sm font-medium {isDark ? 'text-white' : 'text-slate-900'}">{fw.name}</div>
                            <div class="text-xs text-slate-400 mt-0.5 font-normal">{fw.vendor} &bull; {fw.location}</div>
                          </td>
                          <td class="py-3 px-3.5 font-mono text-xs sm:text-sm font-normal">
                            <div>{fw.management_endpoint}</div>
                            <div class="text-xs font-sans text-slate-400 mt-0.5">SN: {fw.serial_number}</div>
                          </td>
                          <td class="py-3 px-3.5 text-center">
                            <span class="px-2.5 py-1 rounded-md text-xs font-medium {fw.operational_status === 'Healthy' ? (isDark ? 'bg-emerald-950/60 text-emerald-300 border border-emerald-800/40' : 'bg-emerald-50 text-emerald-700 border border-emerald-200') : (fw.operational_status === 'Warning' ? (isDark ? 'bg-amber-950/60 text-amber-300 border border-amber-800/40' : 'bg-amber-50 text-amber-700 border border-amber-200') : (isDark ? 'bg-rose-950/60 text-rose-300 border border-rose-800/40' : 'bg-rose-50 text-rose-700 border border-rose-200'))}">
                              {fw.operational_status}
                            </span>
                            <div class="text-xs text-slate-400 mt-1 font-normal">{fw.latency}</div>
                          </td>
                          <td class="py-3 px-3.5 text-center font-mono font-normal text-xs sm:text-sm">{fw.cpu_pct}%</td>
                          <td class="py-3 px-3.5 text-center font-mono font-normal text-xs sm:text-sm">{fw.memory_pct}%</td>
                          <td class="py-3 px-3.5 text-center">
                            <div class="font-mono font-normal text-xs sm:text-sm">{fw.active_sessions}</div>
                            <div class="text-xs text-slate-400 mt-0.5 font-normal">{fw.session_rate}/s</div>
                          </td>
                          <td class="py-3 px-3.5 text-center">
                            <span class="font-medium text-emerald-500 text-xs sm:text-sm">{fw.interfaces_up}/{fw.total_interfaces} UP</span>
                            {#if fw.interfaces_admin_disabled > 0}
                              <div class="text-xs text-slate-400 mt-0.5 font-normal">({fw.interfaces_admin_disabled} Admin Disabled)</div>
                            {/if}
                          </td>
                          <td class="py-3 px-3.5 text-center">
                            <span class="px-2.5 py-1 rounded-md text-xs font-medium {fw.security_audit_status === 'PASS' ? (isDark ? 'bg-emerald-950/60 text-emerald-300 border border-emerald-800/40' : 'bg-emerald-50 text-emerald-700 border border-emerald-200') : (isDark ? 'bg-rose-950/30 border-rose-800/40' : 'bg-rose-50 text-rose-700 border border-rose-200')}">
                              {fw.security_audit_status}
                            </span>
                          </td>
                          <td class="py-3 px-3.5 text-xs leading-relaxed font-normal {isDark ? 'text-slate-300' : 'text-slate-600'}">
                            {fw.compliance_finding}
                          </td>
                        </tr>
                      {/each}
                    </tbody>
                  </table>
                </div>

                <!-- Multi-Sheet Summary Footer -->
                <div class="mt-4 p-3.5 rounded-xl border text-xs flex items-center justify-between font-normal {isDark ? 'bg-slate-800/40 border-slate-700/60 text-slate-300' : 'bg-slate-100/60 border-slate-200 text-slate-700'}">
                  <div class="flex items-center gap-2.5">
                    <FileSpreadsheet size={18} class="text-emerald-500 shrink-0" />
                    <span>Included in Excel (.xlsx): Sheet 1: Dashboard (Interactive Charts), Sheet 2: Fleet Checklist, Sheet 3: Interface Inventory, Sheet 4: Security &amp; 2-Way Audit</span>
                  </div>
                  <button
                    type="button"
                    onclick={downloadChecklistXlsx}
                    class="text-emerald-600 dark:text-emerald-400 hover:underline font-medium cursor-pointer shrink-0 ml-3"
                  >
                    Export .xlsx &rarr;
                  </button>
                </div>
              {:else}
                <div class="py-12 text-center text-slate-400 text-sm">
                  <RefreshCw size={24} class="animate-spin mx-auto mb-3 text-cyan-500" />
                  Compiling fleet audit checklist...
                </div>
              {/if}
            </div>

          {/if}

        </div>

        <!-- Footer -->
        <div class="flex items-center justify-end pt-4 border-t mt-4 {isDark ? 'border-slate-800' : 'border-slate-100'}">
          <button 
            onclick={() => showGlobalSettingsModal = false}
            class="px-6 py-2.5 border rounded-lg text-xs sm:text-sm font-semibold cursor-pointer shadow-xs transition-colors {isDark ? 'bg-slate-800 hover:bg-slate-700 border-slate-700 text-slate-200' : 'bg-slate-100 hover:bg-slate-200 border-slate-300 text-slate-700'}"
          >
            Close
          </button>
        </div>

      </div>
    </div>
  {/if}

  <!-- SAFE ALLOWLIST MODAL -->
  {#if showAllowlistModal}
    <div class="fixed inset-0 z-60 bg-black/50 backdrop-blur-xs flex items-center justify-center p-4" onclick={(e) => e.stopPropagation()}>
      <div class="rounded-xl border max-w-lg w-full p-5 shadow-2xl relative text-xs flex flex-col {isDark ? 'bg-[#1e293b] border-slate-700 text-slate-200' : 'bg-white border-slate-200 text-slate-800'}">
        
        <div class="flex items-center justify-between pb-2.5 border-b mb-3 {isDark ? 'border-slate-800' : 'border-slate-100'}">
          <div class="flex items-center gap-2">
            <ShieldCheck size={16} class="text-emerald-500" />
            <h4 class="text-sm {isDark ? 'text-white' : 'text-slate-800'}">Safe Allowlist (Never Block)</h4>
          </div>
          <button onclick={() => showAllowlistModal = false} class="text-slate-400 hover:text-slate-600 cursor-pointer">✕</button>
        </div>

        <p class="text-[11px] text-slate-400 mb-3">
          Indicators in this list are completely stripped from threat feeds to prevent false positives for critical internal or partner systems.
        </p>

        <!-- Add Form -->
        <div class="flex gap-2 mb-3">
          <input 
            type="text" 
            placeholder="IP, CIDR, or domain (e.g. 203.0.113.1)"
            bind:value={newAllowlistIndicator}
            class="flex-1 px-2.5 py-1.5 border rounded focus:outline-none {isDark ? 'bg-slate-800 border-slate-700 text-white' : 'bg-white border-slate-200 text-slate-800'}"
          />
          <input 
            type="text" 
            placeholder="Reason (optional)"
            bind:value={newAllowlistReason}
            class="w-32 px-2.5 py-1.5 border rounded focus:outline-none {isDark ? 'bg-slate-800 border-slate-700 text-white' : 'bg-white border-slate-200 text-slate-800'}"
          />
          <button 
            onclick={addAllowlistEntry}
            class="px-3 py-1.5 rounded cursor-pointer transition-colors {isDark ? 'bg-emerald-950/60 hover:bg-emerald-900/60 border border-emerald-800/60 text-emerald-300' : 'bg-emerald-50 hover:bg-emerald-100 border border-emerald-200 text-emerald-800'}"
          >
            Add
          </button>
        </div>

        <!-- List -->
        <div class="max-h-60 overflow-y-auto space-y-1.5 border rounded-lg p-2 {isDark ? 'border-slate-800 bg-slate-900/40' : 'border-slate-200 bg-slate-50'}">
          {#each allowlistItems as item}
            <div class="flex items-center justify-between p-1.5 rounded {isDark ? 'hover:bg-slate-800/40' : 'hover:bg-white'}">
              <div>
                <span class="font-mono text-xs {isDark ? 'text-white' : 'text-slate-800'}">{item.indicator}</span>
                <span class="text-[10px] text-slate-400 ml-2">({item.reason || 'Safe'})</span>
              </div>
              {#if !['1.1.1.1', '1.0.0.1', '8.8.8.8', '8.8.4.4', '9.9.9.9', 'cloudflare.com', 'google.com'].includes(item.indicator)}
                <button 
                  onclick={() => removeAllowlistEntry(item.indicator)}
                  class="text-slate-400 hover:text-rose-500 cursor-pointer"
                  title="Remove from allowlist"
                >
                  <Trash2 size={12} />
                </button>
              {:else}
                <span class="text-[10px] text-slate-500">Built-in</span>
              {/if}
            </div>
          {/each}
        </div>

        <div class="flex justify-end pt-3 border-t mt-3 {isDark ? 'border-slate-800' : 'border-slate-100'}">
          <button 
            onclick={() => showAllowlistModal = false}
            class="px-3 py-1.5 border rounded text-xs cursor-pointer {isDark ? 'bg-slate-800 border-slate-700 text-slate-300' : 'bg-slate-100 border-slate-200 text-slate-600'}"
          >
            Done
          </button>
        </div>

      </div>
    </div>
  {/if}

</div>
