import React, { useState, useEffect, useCallback, useMemo, useRef } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  XCircle,
  Clock,
  RefreshCw,
  Search,
  Plus,
  Sparkles,
  Server,
  Activity,
  Bot,
  Trash2,
  RotateCcw,
  ExternalLink,
  Link2,
  X,
  CheckSquare,
  ShieldAlert,
  Play,
  Mail,
  Home,
  Briefcase,
  MessageSquare,
} from 'lucide-react';

const LANES = [
  { id: 'all', label: 'All' },
  { id: 'needs_you', label: 'Needs You' },
  { id: 'issues', label: 'Issues' },
  { id: 'agents', label: 'Agents' },
  { id: 'logs', label: 'Logs' },
];

const CATEGORY_ICON = {
  infra: Server,
  ha: Home,
  agent_blocker: Bot,
  gmail: Mail,
  sms: MessageSquare,
  work: Briefcase,
  crm: Briefcase,
};

function formatTime(iso) {
  if (!iso) return '—';
  try {
    return new Date(iso).toLocaleString([], {
      month: 'short',
      day: 'numeric',
      hour: 'numeric',
      minute: '2-digit',
    });
  } catch {
    return iso;
  }
}

function relativeTime(iso) {
  if (!iso) return '';
  const ts = new Date(iso).getTime();
  if (Number.isNaN(ts)) return '';
  const diffSec = Math.max(0, Math.floor((Date.now() - ts) / 1000));
  if (diffSec < 60) return `${diffSec}s ago`;
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`;
  if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}h ago`;
  return `${Math.floor(diffSec / 86400)}d ago`;
}

function isIssueStatus(status) {
  const s = String(status || '').toLowerCase();
  return ['failed', 'error', 'warning', 'down', 'alert_only', 'critical'].includes(s);
}

function statusPillClasses(status) {
  const s = String(status || '').toLowerCase();
  if (['up', 'running', 'success', 'completed', 'healed', 'resolved', 'pass', 'ok'].includes(s)) {
    return 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300';
  }
  if (['failed', 'error', 'down', 'critical', 'exited', 'dead'].includes(s)) {
    return 'bg-rose-100 text-rose-700 dark:bg-rose-900/40 dark:text-rose-300';
  }
  if (['warning', 'alert_only', 'needs_input', 'pending_approval', 'high'].includes(s)) {
    return 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300';
  }
  return 'bg-neutral-200 text-neutral-700 dark:bg-neutral-800 dark:text-neutral-300';
}

export default function AgentView({ onCountsChange, onOpenSocial }) {
  const [tasks, setTasks] = useState([]);
  const [taskCounts, setTaskCounts] = useState({ active: 0, high_priority: 0, needs_input: 0, resolved: 0 });
  const [googleStatus, setGoogleStatus] = useState({ connected: false, has_tasks_scope: false });
  const [socialPending, setSocialPending] = useState([]);
  const [agents, setAgents] = useState([]);
  const [flows, setFlows] = useState([]);
  const [containers, setContainers] = useState([]);
  const [monitors, setMonitors] = useState([]);

  const [lane, setLane] = useState('all');
  const [search, setSearch] = useState('');
  const [showResolvedTasks, setShowResolvedTasks] = useState(false);
  const [selectedKey, setSelectedKey] = useState(null);

  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [lastUpdated, setLastUpdated] = useState(null);
  const [toast, setToast] = useState(null);

  // Task creation & sync state
  const [showAddTask, setShowAddTask] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [healingName, setHealingName] = useState(null);
  const [taskForm, setTaskForm] = useState({
    title: '',
    description: '',
    priority: 'high',
    category: 'work',
    sync_to_google: true,
  });
  const [submittingTask, setSubmittingTask] = useState(false);

  const searchRef = useRef(null);

  const showToast = useCallback((text, tone = 'info') => {
    setToast({ text, tone });
    setTimeout(() => setToast(null), 4000);
  }, []);

  const loadAll = useCallback(async (isManual = false) => {
    if (isManual) setRefreshing(true);
    try {
      const results = await Promise.allSettled([
        fetch('/api/manager/tasks?limit=150').then((r) => r.json()),
        fetch('/api/manager/social/posts?status=PENDING_APPROVAL&limit=25').then((r) => r.json()),
        fetch('/api/manager/office/floor-state').then((r) => r.json()),
        fetch('/api/manager/office/flows?limit=120').then((r) => r.json()),
        fetch('/api/manager/office/containers').then((r) => r.json()),
        fetch('/api/manager/office/monitors').then((r) => r.json()),
      ]);

      let activeTaskBadge = 0;
      let pendingSocialCount = 0;
      let downMonitorCount = 0;

      if (results[0].status === 'fulfilled' && results[0].value?.ok) {
        const d = results[0].value;
        setTasks(d.tasks || []);
        setTaskCounts(d.counts || {});
        setGoogleStatus(d.google_tasks || { connected: false, has_tasks_scope: false });
        activeTaskBadge = d.counts?.active || 0;
      }

      if (results[1].status === 'fulfilled' && results[1].value?.ok) {
        const posts = results[1].value.posts || [];
        setSocialPending(posts);
        pendingSocialCount = posts.length;
      }

      if (results[2].status === 'fulfilled' && Array.isArray(results[2].value?.agents)) {
        setAgents(results[2].value.agents);
      }

      if (results[3].status === 'fulfilled' && Array.isArray(results[3].value)) {
        setFlows(results[3].value);
      }

      if (results[4].status === 'fulfilled' && results[4].value?.ok) {
        setContainers(results[4].value.containers || []);
      }

      if (results[5].status === 'fulfilled' && results[5].value?.ok) {
        const ms = results[5].value.monitors || [];
        setMonitors(ms);
        downMonitorCount = ms.filter((m) => String(m.status || '').toUpperCase() !== 'UP').length;
      }

      if (onCountsChange) {
        onCountsChange(activeTaskBadge + pendingSocialCount + downMonitorCount);
      }
      setLastUpdated(new Date());
    } catch (err) {
      showToast(`Refresh failed: ${err.message}`, 'error');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [onCountsChange, showToast]);

  useEffect(() => {
    loadAll(false);
    const timer = setInterval(() => loadAll(false), 30000);
    return () => clearInterval(timer);
  }, [loadAll]);

  // Build unified priority-ordered items
  const { needsYouItems, issueItems, agentItems, logItems, counts } = useMemo(() => {
    const q = search.trim().toLowerCase();
    const matchQ = (...fields) => !q || fields.some((f) => String(f || '').toLowerCase().includes(q));

    const visibleTasks = tasks.filter((t) => {
      const isActive = t.status === 'open' || t.status === 'needs_input';
      return showResolvedTasks ? true : isActive;
    });

    const sortedTasks = [...visibleTasks].sort((a, b) => {
      const pOrder = { high: 0, normal: 1, low: 2 };
      const sOrder = { needs_input: 0, open: 1, resolved: 2, dismissed: 3 };
      const sd = (sOrder[a.status] ?? 9) - (sOrder[b.status] ?? 9);
      if (sd !== 0) return sd;
      const pd = (pOrder[a.priority] ?? 9) - (pOrder[b.priority] ?? 9);
      if (pd !== 0) return pd;
      return String(b.updated_at || b.created_at || '').localeCompare(String(a.updated_at || a.created_at || ''));
    });

    const needs = [];
    for (const post of socialPending) {
      if (!matchQ(post.title, post.hook, post.platform, post.pillar, 'social approval')) continue;
      needs.push({
        key: `social:${post.id}`,
        group: 'needs_you',
        kind: 'social',
        title: post.title || 'Pending Social Post',
        subtitle: `${post.platform || 'social'} • ${post.pillar || 'draft'}`,
        badge: 'APPROVAL',
        timestamp: post.created_at || post.updated_at,
        data: post,
      });
    }
    for (const t of sortedTasks) {
      if (!matchQ(t.title, t.description, t.category, t.source, t.agent_name, t.status)) continue;
      const badgeText =
        t.status === 'resolved'
          ? 'RESOLVED'
          : t.status === 'dismissed'
          ? 'DISMISSED'
          : t.status === 'needs_input'
          ? 'NEEDS INPUT'
          : (t.priority || 'normal').toUpperCase();
      needs.push({
        key: `task:${t.id}`,
        group: 'needs_you',
        kind: 'task',
        title: t.title,
        subtitle: `${t.category || 'work'}${t.agent_name ? ` • ${t.agent_name}` : ''}`,
        badge: badgeText,
        timestamp: t.updated_at || t.created_at,
        data: t,
      });
    }

    const issues = [];
    for (const m of monitors) {
      if (String(m.status || '').toUpperCase() === 'UP') continue;
      if (!matchQ(m.name, m.url, m.msg, 'monitor down')) continue;
      issues.push({
        key: `monitor:${m.id}`,
        group: 'issues',
        kind: 'monitor',
        title: `Monitor Down: ${m.name}`,
        subtitle: m.msg || m.url || 'Unreachable',
        badge: String(m.status || 'DOWN').toUpperCase(),
        timestamp: m.last_heartbeat,
        data: m,
      });
    }
    const upMonitorNames = new Set(
      monitors
        .filter((m) => String(m.status || '').toUpperCase() === 'UP')
        .map((m) => String(m.name || '').trim().toLowerCase())
    );
    for (const c of containers) {
      if (String(c.state || '').toLowerCase() === 'running') continue;
      // Ignore clean one-shot init/migration containers that exited with code 0
      if (String(c.state || '').toLowerCase() === 'exited' && /exited\s*\(0\)/i.test(String(c.status || ''))) {
        continue;
      }
      if (!matchQ(c.name, c.image, c.status, c.state, 'container')) continue;
      issues.push({
        key: `container:${c.id || c.name}`,
        group: 'issues',
        kind: 'container',
        title: `Container ${c.state}: ${c.name}`,
        subtitle: c.status || c.image,
        badge: String(c.state || 'STOPPED').toUpperCase(),
        timestamp: null,
        data: c,
      });
    }
    const failedFlows = flows.filter((f) => {
      if (!isIssueStatus(f.status)) return false;
      // Don't keep historical monitor-down alerts in Issues once the monitor is back UP
      const titleMatch = String(f.title || '').match(/^Infra Alert:\s*(.+?)\s+is\s+DOWN$/i);
      if (titleMatch && upMonitorNames.has(titleMatch[1].trim().toLowerCase())) {
        return false;
      }
      return true;
    }).slice(0, 30);
    for (const f of failedFlows) {
      if (!matchQ(f.title, f.source, f.result_summary, (f.agents_involved || []).join(' '))) continue;
      issues.push({
        key: `issue_flow:${f.flow_id}`,
        group: 'issues',
        kind: 'flow',
        title: f.title || f.source,
        subtitle: `${f.source} • ${(f.agents_involved || []).join(', ') || 'system'}`,
        badge: String(f.status || 'FAILED').toUpperCase(),
        timestamp: f.created_at || f.timestamp,
        data: f,
      });
    }

    const agItems = agents
      .filter((a) => matchQ(a.name, a.role, a.station, a.current_activity, a.id))
      .map((a) => ({
        key: `agent:${a.id}`,
        group: 'agents',
        kind: 'agent',
        title: a.name,
        subtitle: a.role,
        badge: String(a.status || 'idle').toUpperCase(),
        timestamp: null,
        data: a,
      }));

    const lItems = flows
      .filter((f) => matchQ(f.title, f.source, f.result_summary, f.status, (f.agents_involved || []).join(' ')))
      .slice(0, 60)
      .map((f) => ({
        key: `flow:${f.flow_id}`,
        group: 'logs',
        kind: 'flow',
        title: f.title || f.source || 'Flow',
        subtitle: `${f.source || 'system'}${f.duration_ms ? ` • ${f.duration_ms}ms` : ''}`,
        badge: String(f.status || 'OK').toUpperCase(),
        timestamp: f.created_at || f.timestamp,
        data: f,
      }));

    const downMonitors = monitors.filter((m) => String(m.status || '').toUpperCase() !== 'UP').length;
    const stoppedContainers = containers.filter((c) => String(c.state || '').toLowerCase() !== 'running').length;

    return {
      needsYouItems: needs,
      issueItems: issues,
      agentItems: agItems,
      logItems: lItems,
      counts: {
        needsYou: (taskCounts.active || 0) + socialPending.length,
        issues: downMonitors + stoppedContainers + failedFlows.length,
        agents: agents.length,
        logs: flows.length,
      },
    };
  }, [tasks, taskCounts, socialPending, monitors, containers, flows, agents, search, showResolvedTasks]);

  const visibleList = useMemo(() => {
    if (lane === 'needs_you') return needsYouItems;
    if (lane === 'issues') return issueItems;
    if (lane === 'agents') return agentItems;
    if (lane === 'logs') return logItems;
    return [
      ...needsYouItems,
      ...issueItems,
      ...agentItems.slice(0, 12),
      ...logItems.slice(0, 25),
    ];
  }, [lane, needsYouItems, issueItems, agentItems, logItems]);

  // Keep a valid item selected
  useEffect(() => {
    if (!visibleList.length) {
      setSelectedKey(null);
      return;
    }
    if (!selectedKey || !visibleList.some((item) => item.key === selectedKey)) {
      setSelectedKey(visibleList[0].key);
    }
  }, [visibleList, selectedKey]);

  const selectedItem = useMemo(
    () => visibleList.find((item) => item.key === selectedKey) || null,
    [visibleList, selectedKey]
  );

  // Keyboard triage shortcuts (mirrors agy agentview)
  useEffect(() => {
    const onKeyDown = (e) => {
      const tag = (e.target?.tagName || '').toLowerCase();
      const inInput = tag === 'input' || tag === 'textarea' || tag === 'select';

      if (e.key === 'Escape') {
        if (showAddTask) setShowAddTask(false);
        else if (inInput && search) {
          setSearch('');
          e.target.blur();
        }
        return;
      }

      if (inInput) return;

      if (e.key === '/') {
        e.preventDefault();
        searchRef.current?.focus();
      } else if (e.key === 'r') {
        e.preventDefault();
        loadAll(true);
      } else if ((e.key === 'j' || e.key === 'ArrowDown') && visibleList.length) {
        e.preventDefault();
        const idx = visibleList.findIndex((i) => i.key === selectedKey);
        const next = visibleList[Math.min(visibleList.length - 1, idx + 1)];
        if (next) setSelectedKey(next.key);
      } else if ((e.key === 'k' || e.key === 'ArrowUp') && visibleList.length) {
        e.preventDefault();
        const idx = visibleList.findIndex((i) => i.key === selectedKey);
        const prev = visibleList[Math.max(0, idx - 1)];
        if (prev) setSelectedKey(prev.key);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [visibleList, selectedKey, search, showAddTask, loadAll]);

  // Actions
  const handleSyncTasks = async () => {
    setSyncing(true);
    try {
      const res = await fetch('/api/manager/tasks/sync', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ scan_gmail: true }),
      });
      const data = await res.json();
      const parts = [];
      if (data.google_sync?.ok) {
        parts.push(`Google: ${data.google_sync.pushed_to_google || 0} pushed, ${data.google_sync.resolved_from_google || 0} done`);
      } else if (data.google_sync?.needs_reauth) {
        parts.push('Google Tasks needs OAuth');
      }
      if (data.gmail_scan?.ok) {
        parts.push(`Gmail: ${data.gmail_scan.tasks_upserted || 0} scanned`);
      }
      showToast(parts.join(' • ') || 'Sync complete', 'success');
      await loadAll(false);
    } catch (err) {
      showToast(`Sync failed: ${err.message}`, 'error');
    } finally {
      setSyncing(false);
    }
  };

  const handleConnectGoogle = async () => {
    try {
      const res = await fetch('/api/manager/workspace/oauth/url');
      const data = await res.json();
      if (data.url) window.open(data.url, '_blank', 'noopener,noreferrer');
      else showToast(data.error || 'OAuth URL unavailable', 'error');
    } catch (err) {
      showToast(`OAuth error: ${err.message}`, 'error');
    }
  };

  const handleCreateTask = async (e) => {
    e.preventDefault();
    if (!taskForm.title.trim()) return;
    setSubmittingTask(true);
    try {
      const res = await fetch('/api/manager/tasks', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(taskForm),
      });
      const data = await res.json();
      if (data.ok) {
        setShowAddTask(false);
        setTaskForm({ title: '', description: '', priority: 'high', category: 'work', sync_to_google: true });
        showToast('Task created', 'success');
        await loadAll(false);
        if (data.task?.id) setSelectedKey(`task:${data.task.id}`);
      } else {
        showToast(data.detail || data.error || 'Could not create task', 'error');
      }
    } catch (err) {
      showToast(`Create failed: ${err.message}`, 'error');
    } finally {
      setSubmittingTask(false);
    }
  };

  const handleUpdateTaskStatus = async (taskId, status) => {
    try {
      const res = await fetch(`/api/manager/tasks/${taskId}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status }),
      });
      const data = await res.json();
      if (data.ok) {
        showToast(`Task marked ${status}`, 'success');
        await loadAll(false);
      } else {
        showToast(data.detail || data.error || 'Update failed', 'error');
      }
    } catch (err) {
      showToast(`Update failed: ${err.message}`, 'error');
    }
  };

  const handleDeleteTask = async (taskId) => {
    try {
      const res = await fetch(`/api/manager/tasks/${taskId}`, { method: 'DELETE' });
      const data = await res.json();
      if (data.ok) {
        showToast('Task deleted', 'success');
        await loadAll(false);
      } else {
        showToast('Delete failed', 'error');
      }
    } catch (err) {
      showToast(`Delete failed: ${err.message}`, 'error');
    }
  };

  const handleRestartContainer = async (name) => {
    setHealingName(name);
    try {
      const res = await fetch('/api/manager/office/heal', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ container_name: name }),
      });
      const data = await res.json();
      if (data.ok) {
        showToast(`Restarted ${name}`, 'success');
        await loadAll(false);
      } else {
        showToast(data.detail || data.error || `Failed to restart ${name}`, 'error');
      }
    } catch (err) {
      showToast(`Restart failed: ${err.message}`, 'error');
    } finally {
      setHealingName(null);
    }
  };

  const renderGroupHeader = (label, count, key) => (
    <div
      key={`hdr:${key}`}
      className="sticky top-0 z-10 px-3 py-1.5 text-[10px] font-bold uppercase tracking-wider bg-neutral-100/95 dark:bg-neutral-900/95 text-neutral-500 dark:text-neutral-400 border-b border-neutral-200 dark:border-neutral-800 flex items-center justify-between backdrop-blur-sm"
    >
      <span>{label}</span>
      <span className="font-mono">{count}</span>
    </div>
  );

  const renderRow = (item) => {
    const active = item.key === selectedKey;
    const Icon =
      item.kind === 'social'
        ? Sparkles
        : item.kind === 'monitor'
        ? ShieldAlert
        : item.kind === 'container'
        ? Server
        : item.kind === 'agent'
        ? Bot
        : item.kind === 'task'
        ? CATEGORY_ICON[item.data?.category] || CheckSquare
        : Activity;

    return (
      <button
        key={item.key}
        type="button"
        onClick={() => setSelectedKey(item.key)}
        className={`w-full text-left px-3 py-2.5 border-b border-neutral-200/70 dark:border-neutral-800/80 transition-colors flex items-start gap-2.5 ${
          active
            ? 'bg-indigo-50/90 dark:bg-indigo-950/50 border-l-2 border-l-indigo-500'
            : 'hover:bg-neutral-50 dark:hover:bg-neutral-800/50 border-l-2 border-l-transparent'
        }`}
      >
        <Icon className="w-4 h-4 mt-0.5 shrink-0 text-neutral-500 dark:text-neutral-400" />
        <div className="min-w-0 flex-1">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-semibold text-neutral-900 dark:text-neutral-100 truncate">
              {item.title}
            </span>
            <span className={`px-1.5 py-0.5 rounded text-[9px] font-bold uppercase shrink-0 ${statusPillClasses(item.badge)}`}>
              {item.badge}
            </span>
          </div>
          <div className="mt-0.5 flex items-center justify-between gap-2 text-[11px] text-neutral-500 dark:text-neutral-400">
            <span className="truncate">{item.subtitle}</span>
            {item.timestamp && <span className="shrink-0 text-[10px]">{relativeTime(item.timestamp)}</span>}
          </div>
        </div>
      </button>
    );
  };

  const renderInspector = () => {
    if (!selectedItem) {
      return (
        <div className="h-full flex flex-col items-center justify-center p-8 text-center text-neutral-500 dark:text-neutral-400">
          <Activity className="w-8 h-8 mb-3 opacity-40" />
          <p className="text-sm font-medium">Nothing selected</p>
          <p className="text-xs mt-1">Select an item on the left or press <kbd className="px-1.5 py-0.5 rounded bg-neutral-200 dark:bg-neutral-800 text-[10px]">j</kbd> / <kbd className="px-1.5 py-0.5 rounded bg-neutral-200 dark:bg-neutral-800 text-[10px]">k</kbd> to triage.</p>
        </div>
      );
    }

    const { kind, data } = selectedItem;

    if (kind === 'task') {
      const isResolved = data.status === 'resolved' || data.status === 'dismissed';
      return (
        <div className="p-5 space-y-4 overflow-y-auto h-full">
          <div className="flex items-start justify-between gap-3">
            <div>
              <div className="flex items-center gap-2 flex-wrap mb-1.5">
                <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${statusPillClasses(data.status)}`}>
                  {data.status}
                </span>
                <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${statusPillClasses(data.priority)}`}>
                  {data.priority}
                </span>
                <span className="px-2 py-0.5 rounded text-[10px] font-medium bg-neutral-100 dark:bg-neutral-800 text-neutral-600 dark:text-neutral-300 uppercase">
                  {data.category || 'work'}
                </span>
              </div>
              <h2 className="text-base font-bold text-neutral-900 dark:text-white">{data.title}</h2>
              <p className="text-xs text-neutral-500 dark:text-neutral-400 mt-1">
                {data.agent_name ? `Agent: ${data.agent_name} • ` : ''}Source: {data.source || 'manual'} • {formatTime(data.updated_at || data.created_at)}
              </p>
            </div>
          </div>

          {data.description && (
            <div className="p-3.5 rounded-xl bg-neutral-50 dark:bg-neutral-900/70 border border-neutral-200 dark:border-neutral-800 text-xs text-neutral-700 dark:text-neutral-300 whitespace-pre-wrap leading-relaxed">
              {data.description}
            </div>
          )}

          {data.resolution_note && (
            <div className="p-3 rounded-xl bg-emerald-50 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-900 text-xs text-emerald-800 dark:text-emerald-300">
              <strong>Resolution:</strong> {data.resolution_note}
            </div>
          )}

          <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-neutral-200 dark:border-neutral-800">
            {!isResolved ? (
              <>
                <button
                  type="button"
                  onClick={() => handleUpdateTaskStatus(data.id, 'resolved')}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-emerald-600 hover:bg-emerald-700 text-white"
                >
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  Resolve
                </button>
                <button
                  type="button"
                  onClick={() => handleUpdateTaskStatus(data.id, 'dismissed')}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-neutral-200 hover:bg-neutral-300 dark:bg-neutral-800 dark:hover:bg-neutral-700 text-neutral-800 dark:text-neutral-200"
                >
                  <XCircle className="w-3.5 h-3.5" />
                  Dismiss
                </button>
              </>
            ) : (
              <button
                type="button"
                onClick={() => handleUpdateTaskStatus(data.id, 'open')}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-indigo-600 hover:bg-indigo-700 text-white"
              >
                <RotateCcw className="w-3.5 h-3.5" />
                Reopen
              </button>
            )}
            {data.action_url && (
              <a
                href={data.action_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold border border-neutral-300 dark:border-neutral-700 hover:bg-neutral-100 dark:hover:bg-neutral-800"
              >
                <ExternalLink className="w-3.5 h-3.5" />
                Open Link
              </a>
            )}
            <button
              type="button"
              onClick={() => handleDeleteTask(data.id)}
              className="ml-auto inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold text-rose-600 dark:text-rose-400 hover:bg-rose-50 dark:hover:bg-rose-950/40"
            >
              <Trash2 className="w-3.5 h-3.5" />
              Delete
            </button>
          </div>
        </div>
      );
    }

    if (kind === 'social') {
      return (
        <div className="p-5 space-y-4 overflow-y-auto h-full">
          <div className="flex items-center gap-2">
            <span className="px-2 py-0.5 rounded text-[10px] font-bold uppercase bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300">
              PENDING APPROVAL
            </span>
            <span className="text-xs text-neutral-500 dark:text-neutral-400">{data.platform} • {data.pillar}</span>
          </div>
          <h2 className="text-base font-bold text-neutral-900 dark:text-white">{data.title}</h2>
          {data.hook && (
            <p className="text-sm font-medium text-neutral-700 dark:text-neutral-200">{data.hook}</p>
          )}
          {data.storyline && (
            <div className="p-3.5 rounded-xl bg-neutral-50 dark:bg-neutral-900/70 border border-neutral-200 dark:border-neutral-800 text-xs text-neutral-700 dark:text-neutral-300 whitespace-pre-wrap leading-relaxed">
              {data.storyline}
            </div>
          )}
          {data.caption && (
            <div className="p-3.5 rounded-xl bg-neutral-50 dark:bg-neutral-900/70 border border-neutral-200 dark:border-neutral-800 text-xs text-neutral-700 dark:text-neutral-300 whitespace-pre-wrap leading-relaxed">
              {data.caption}
            </div>
          )}
          <div className="pt-2 border-t border-neutral-200 dark:border-neutral-800">
            <button
              type="button"
              onClick={() => onOpenSocial && onOpenSocial()}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold bg-rose-600 hover:bg-rose-700 text-white"
            >
              <Sparkles className="w-3.5 h-3.5" />
              Review & Approve in Social Studio
            </button>
          </div>
        </div>
      );
    }

    if (kind === 'monitor') {
      return (
        <div className="p-5 space-y-4 overflow-y-auto h-full">
          <div className="flex items-center gap-2">
            <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${statusPillClasses(data.status)}`}>
              {data.status}
            </span>
            <span className="text-xs text-neutral-500 dark:text-neutral-400">Uptime Kuma Monitor #{data.id}</span>
          </div>
          <h2 className="text-base font-bold text-neutral-900 dark:text-white">{data.name}</h2>
          <div className="grid grid-cols-2 gap-3 text-xs">
            <div className="p-3 rounded-xl bg-neutral-50 dark:bg-neutral-900/70 border border-neutral-200 dark:border-neutral-800">
              <div className="text-[10px] uppercase text-neutral-500 font-bold mb-1">URL</div>
              <div className="break-all text-neutral-800 dark:text-neutral-200">{data.url || '—'}</div>
            </div>
            <div className="p-3 rounded-xl bg-neutral-50 dark:bg-neutral-900/70 border border-neutral-200 dark:border-neutral-800">
              <div className="text-[10px] uppercase text-neutral-500 font-bold mb-1">Last Heartbeat</div>
              <div className="text-neutral-800 dark:text-neutral-200">{formatTime(data.last_heartbeat)}</div>
            </div>
          </div>
          {data.msg && (
            <div className="p-3.5 rounded-xl bg-rose-50 dark:bg-rose-950/30 border border-rose-200 dark:border-rose-900 text-xs text-rose-800 dark:text-rose-300 font-mono">
              {data.msg}
            </div>
          )}
        </div>
      );
    }

    if (kind === 'container') {
      return (
        <div className="p-5 space-y-4 overflow-y-auto h-full">
          <div className="flex items-center gap-2">
            <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${statusPillClasses(data.state)}`}>
              {data.state}
            </span>
            <span className="text-xs text-neutral-500 dark:text-neutral-400 font-mono">{data.id}</span>
          </div>
          <h2 className="text-base font-bold text-neutral-900 dark:text-white">{data.name}</h2>
          <div className="p-3.5 rounded-xl bg-neutral-50 dark:bg-neutral-900/70 border border-neutral-200 dark:border-neutral-800 text-xs space-y-1.5">
            <div><strong>Image:</strong> <span className="font-mono">{data.image}</span></div>
            <div><strong>Status:</strong> {data.status}</div>
          </div>
          <button
            type="button"
            disabled={healingName === data.name}
            onClick={() => handleRestartContainer(data.name)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold bg-amber-600 hover:bg-amber-700 text-white disabled:opacity-50"
          >
            <Play className="w-3.5 h-3.5" />
            {healingName === data.name ? 'Restarting...' : 'Restart Container'}
          </button>
        </div>
      );
    }

    if (kind === 'agent') {
      const recentForAgent = flows
        .filter((f) => (f.agents_involved || []).some((n) => n.toLowerCase().includes((data.name || '').split(' ')[0].toLowerCase())))
        .slice(0, 8);
      return (
        <div className="p-5 space-y-4 overflow-y-auto h-full">
          <div className="flex items-start gap-3">
            <div className="w-10 h-10 rounded-xl bg-neutral-100 dark:bg-neutral-800 flex items-center justify-center text-xl">
              {data.avatar || '🤖'}
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-base font-bold text-neutral-900 dark:text-white">{data.name}</h2>
                <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${statusPillClasses(data.status)}`}>
                  {data.status}
                </span>
              </div>
              <p className="text-xs text-neutral-500 dark:text-neutral-400">{data.role}</p>
            </div>
          </div>
          <div className="p-3.5 rounded-xl bg-neutral-50 dark:bg-neutral-900/70 border border-neutral-200 dark:border-neutral-800 text-xs">
            <div className="text-[10px] uppercase font-bold text-neutral-500 mb-1">Current Activity</div>
            <div className="text-neutral-800 dark:text-neutral-200">{data.current_activity || data.default_activity || 'Idle'}</div>
            {data.station && <div className="text-[11px] text-neutral-500 mt-1">Station: {data.station}</div>}
          </div>
          <div>
            <h3 className="text-[11px] font-bold uppercase tracking-wider text-neutral-500 mb-2">Recent Runs ({recentForAgent.length})</h3>
            {recentForAgent.length === 0 ? (
              <p className="text-xs text-neutral-500">No recent runs logged.</p>
            ) : (
              <div className="space-y-1.5">
                {recentForAgent.map((f) => (
                  <button
                    key={f.flow_id}
                    type="button"
                    onClick={() => {
                      setLane('logs');
                      setSelectedKey(`flow:${f.flow_id}`);
                    }}
                    className="w-full text-left p-2.5 rounded-lg border border-neutral-200 dark:border-neutral-800 hover:bg-neutral-50 dark:hover:bg-neutral-800/60"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-medium truncate">{f.title}</span>
                      <span className={`px-1.5 py-0.5 rounded text-[9px] font-bold uppercase ${statusPillClasses(f.status)}`}>{f.status}</span>
                    </div>
                    <div className="text-[10px] text-neutral-500 mt-0.5 truncate">{f.result_summary}</div>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      );
    }

    // Default: flow / log inspector
    return (
      <div className="p-5 space-y-4 overflow-y-auto h-full">
        <div className="flex items-center gap-2 flex-wrap">
          <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${statusPillClasses(data.status)}`}>
            {data.status}
          </span>
          <span className="text-xs text-neutral-500 dark:text-neutral-400">
            {data.source} {data.duration_ms ? `• ${data.duration_ms}ms` : ''}
          </span>
        </div>
        <h2 className="text-base font-bold text-neutral-900 dark:text-white">{data.title}</h2>
        <p className="text-xs text-neutral-500 dark:text-neutral-400">
          {formatTime(data.created_at || data.timestamp)}
          {(data.agents_involved || []).length > 0 ? ` • Agents: ${data.agents_involved.join(', ')}` : ''}
        </p>

        {data.result_summary && (
          <div className="p-3.5 rounded-xl bg-neutral-50 dark:bg-neutral-900/70 border border-neutral-200 dark:border-neutral-800 text-xs text-neutral-700 dark:text-neutral-300 whitespace-pre-wrap leading-relaxed">
            {data.result_summary}
          </div>
        )}

        {Array.isArray(data.steps) && data.steps.length > 0 && (
          <div>
            <h3 className="text-[11px] font-bold uppercase tracking-wider text-neutral-500 mb-2">Execution Steps</h3>
            <div className="space-y-2">
              {data.steps.map((s, idx) => (
                <div key={idx} className="p-2.5 rounded-lg border border-neutral-200 dark:border-neutral-800 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-neutral-800 dark:text-neutral-200">{s.step || s.action || `Step ${idx + 1}`}</span>
                    {s.status && (
                      <span className={`px-1.5 py-0.5 rounded text-[9px] font-bold uppercase ${statusPillClasses(s.status)}`}>
                        {s.status}
                      </span>
                    )}
                  </div>
                  {s.agent && <div className="text-[11px] text-neutral-500 mt-0.5">Agent: {s.agent}</div>}
                  {s.step && s.action && <div className="text-[11px] text-neutral-600 dark:text-neutral-400 mt-0.5">{s.action}</div>}
                </div>
              ))}
            </div>
          </div>
        )}

        {data.payload_preview && (
          <div>
            <h3 className="text-[11px] font-bold uppercase tracking-wider text-neutral-500 mb-1.5">Payload</h3>
            <pre className="p-3 rounded-xl bg-neutral-950 text-neutral-200 text-[11px] overflow-x-auto">
              {typeof data.payload_preview === 'string'
                ? data.payload_preview
                : JSON.stringify(data.payload_preview, null, 2)}
            </pre>
          </div>
        )}
      </div>
    );
  };

  const renderLeftList = () => {
    if (loading) {
      return <div className="p-6 text-center text-xs text-neutral-500">Loading Agent View...</div>;
    }

    if (visibleList.length === 0) {
      return (
        <div className="p-6 text-center text-xs text-neutral-500">
          {search ? 'No matches for your search.' : 'All clear — nothing waiting here.'}
        </div>
      );
    }

    if (lane !== 'all') {
      return visibleList.map(renderRow);
    }

    return (
      <>
        {needsYouItems.length > 0 && (
          <>
            {renderGroupHeader('Needs You', needsYouItems.length, 'needs')}
            {needsYouItems.map(renderRow)}
          </>
        )}
        {issueItems.length > 0 && (
          <>
            {renderGroupHeader('Issues & Alerts', issueItems.length, 'issues')}
            {issueItems.map(renderRow)}
          </>
        )}
        {agentItems.length > 0 && (
          <>
            {renderGroupHeader('Autonomous Agents', agentItems.length, 'agents')}
            {agentItems.slice(0, 12).map(renderRow)}
          </>
        )}
        {logItems.length > 0 && (
          <>
            {renderGroupHeader('Recent Logs', logItems.length, 'logs')}
            {logItems.slice(0, 25).map(renderRow)}
          </>
        )}
      </>
    );
  };

  return (
    <div className="flex-1 flex flex-col max-w-7xl w-full mx-auto px-3 sm:px-6 py-4 gap-3 min-h-[calc(100dvh-4rem)]">
      {/* Toast */}
      {toast && (
        <div
          className={`fixed bottom-4 right-4 z-50 px-3.5 py-2 rounded-lg text-xs font-semibold shadow-lg border ${
            toast.tone === 'error'
              ? 'bg-rose-600 text-white border-rose-500'
              : toast.tone === 'success'
              ? 'bg-emerald-600 text-white border-emerald-500'
              : 'bg-neutral-900 text-white border-neutral-700'
          }`}
        >
          {toast.text}
        </div>
      )}

      {/* Top KPI / Lane Bar */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
        <button
          type="button"
          onClick={() => setLane(lane === 'needs_you' ? 'all' : 'needs_you')}
          className={`text-left p-3 rounded-xl border transition-all ${
            lane === 'needs_you'
              ? 'bg-amber-50 dark:bg-amber-950/40 border-amber-400'
              : 'bg-white dark:bg-charcoal-dark border-neutral-200 dark:border-neutral-800 hover:border-amber-300'
          }`}
        >
          <div className="text-[10px] font-bold uppercase tracking-wider text-neutral-500 dark:text-neutral-400">Needs You</div>
          <div className="text-xl font-bold text-amber-600 dark:text-amber-400 mt-0.5">{counts.needsYou}</div>
        </button>

        <button
          type="button"
          onClick={() => setLane(lane === 'issues' ? 'all' : 'issues')}
          className={`text-left p-3 rounded-xl border transition-all ${
            lane === 'issues'
              ? 'bg-rose-50 dark:bg-rose-950/40 border-rose-400'
              : 'bg-white dark:bg-charcoal-dark border-neutral-200 dark:border-neutral-800 hover:border-rose-300'
          }`}
        >
          <div className="text-[10px] font-bold uppercase tracking-wider text-neutral-500 dark:text-neutral-400">Issues & Alerts</div>
          <div className="text-xl font-bold text-rose-600 dark:text-rose-400 mt-0.5">{counts.issues}</div>
        </button>

        <button
          type="button"
          onClick={() => setLane(lane === 'agents' ? 'all' : 'agents')}
          className={`text-left p-3 rounded-xl border transition-all ${
            lane === 'agents'
              ? 'bg-emerald-50 dark:bg-emerald-950/40 border-emerald-400'
              : 'bg-white dark:bg-charcoal-dark border-neutral-200 dark:border-neutral-800 hover:border-emerald-300'
          }`}
        >
          <div className="text-[10px] font-bold uppercase tracking-wider text-neutral-500 dark:text-neutral-400">Agents</div>
          <div className="text-xl font-bold text-emerald-600 dark:text-emerald-400 mt-0.5">{counts.agents}</div>
        </button>

        <button
          type="button"
          onClick={() => setLane(lane === 'logs' ? 'all' : 'logs')}
          className={`text-left p-3 rounded-xl border transition-all ${
            lane === 'logs'
              ? 'bg-indigo-50 dark:bg-indigo-950/40 border-indigo-400'
              : 'bg-white dark:bg-charcoal-dark border-neutral-200 dark:border-neutral-800 hover:border-indigo-300'
          }`}
        >
          <div className="text-[10px] font-bold uppercase tracking-wider text-neutral-500 dark:text-neutral-400">Recent Flows</div>
          <div className="text-xl font-bold text-indigo-600 dark:text-indigo-400 mt-0.5">{counts.logs}</div>
        </button>
      </div>

      {/* Controls */}
      <div className="flex flex-wrap items-center gap-2">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="w-3.5 h-3.5 absolute left-3 top-1/2 -translate-y-1/2 text-neutral-400" />
          <input
            ref={searchRef}
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search tasks, alerts, agents, logs... ( / )"
            className="w-full pl-8 pr-8 py-1.5 rounded-lg text-xs bg-white dark:bg-charcoal-dark border border-neutral-200 dark:border-neutral-800 focus:outline-none focus:ring-2 focus:ring-indigo-500/40"
          />
          {search && (
            <button
              type="button"
              onClick={() => setSearch('')}
              className="absolute right-2.5 top-1/2 -translate-y-1/2 text-neutral-400 hover:text-neutral-700"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          )}
        </div>

        <div className="flex items-center bg-neutral-100 dark:bg-neutral-900 p-0.5 rounded-lg border border-neutral-200 dark:border-neutral-800">
          {LANES.map((l) => (
            <button
              key={l.id}
              type="button"
              onClick={() => setLane(l.id)}
              className={`px-2.5 py-1 rounded-md text-[11px] font-semibold transition-colors ${
                lane === l.id
                  ? 'bg-white dark:bg-charcoal-dark text-neutral-900 dark:text-white shadow-sm'
                  : 'text-neutral-500 dark:text-neutral-400 hover:text-neutral-900 dark:hover:text-neutral-200'
              }`}
            >
              {l.label}
            </button>
          ))}
        </div>

        <button
          type="button"
          onClick={() => setShowResolvedTasks((v) => !v)}
          className={`px-2.5 py-1.5 rounded-lg text-[11px] font-semibold border transition-colors ${
            showResolvedTasks
              ? 'bg-emerald-50 dark:bg-emerald-950/30 border-emerald-400 text-emerald-700 dark:text-emerald-300'
              : 'bg-white dark:bg-charcoal-dark border-neutral-200 dark:border-neutral-800 text-neutral-600 dark:text-neutral-400'
          }`}
        >
          {showResolvedTasks ? 'Showing Done' : 'Hide Done'}
        </button>

        {!googleStatus.has_tasks_scope && (
          <button
            type="button"
            onClick={handleConnectGoogle}
            className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-[11px] font-semibold bg-amber-100 dark:bg-amber-900/40 text-amber-800 dark:text-amber-300"
          >
            <Link2 className="w-3.5 h-3.5" />
            Connect Google Tasks
          </button>
        )}

        <button
          type="button"
          onClick={() => setShowAddTask(true)}
          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-[11px] font-semibold bg-indigo-600 hover:bg-indigo-700 text-white"
        >
          <Plus className="w-3.5 h-3.5" />
          New Task
        </button>

        <button
          type="button"
          onClick={handleSyncTasks}
          disabled={syncing}
          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-[11px] font-semibold bg-white dark:bg-charcoal-dark border border-neutral-200 dark:border-neutral-800 hover:bg-neutral-50 dark:hover:bg-neutral-800 disabled:opacity-50"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${syncing ? 'animate-spin' : ''}`} />
          Sync
        </button>

        <button
          type="button"
          onClick={() => loadAll(true)}
          disabled={refreshing}
          title="Refresh ( r )"
          className="p-1.5 rounded-lg bg-white dark:bg-charcoal-dark border border-neutral-200 dark:border-neutral-800 hover:bg-neutral-50 dark:hover:bg-neutral-800"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? 'animate-spin' : ''}`} />
        </button>
      </div>

      {/* Add Task Modal */}
      {showAddTask && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4">
          <form
            onSubmit={handleCreateTask}
            className="w-full max-w-md bg-white dark:bg-charcoal-dark rounded-2xl border border-neutral-200 dark:border-neutral-800 p-5 space-y-3 shadow-xl"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold">New Action Task</h3>
              <button type="button" onClick={() => setShowAddTask(false)} className="text-neutral-400 hover:text-neutral-700">
                <X className="w-4 h-4" />
              </button>
            </div>
            <input
              type="text"
              required
              autoFocus
              placeholder="Task title"
              value={taskForm.title}
              onChange={(e) => setTaskForm((f) => ({ ...f, title: e.target.value }))}
              className="w-full px-3 py-2 rounded-lg text-xs bg-neutral-50 dark:bg-neutral-900 border border-neutral-200 dark:border-neutral-700"
            />
            <textarea
              rows={3}
              placeholder="Details (optional)"
              value={taskForm.description}
              onChange={(e) => setTaskForm((f) => ({ ...f, description: e.target.value }))}
              className="w-full px-3 py-2 rounded-lg text-xs bg-neutral-50 dark:bg-neutral-900 border border-neutral-200 dark:border-neutral-700"
            />
            <div className="grid grid-cols-2 gap-2">
              <select
                value={taskForm.priority}
                onChange={(e) => setTaskForm((f) => ({ ...f, priority: e.target.value }))}
                className="px-2.5 py-2 rounded-lg text-xs bg-neutral-50 dark:bg-neutral-900 border border-neutral-200 dark:border-neutral-700"
              >
                <option value="high">High Priority</option>
                <option value="normal">Normal</option>
                <option value="low">Low</option>
              </select>
              <select
                value={taskForm.category}
                onChange={(e) => setTaskForm((f) => ({ ...f, category: e.target.value }))}
                className="px-2.5 py-2 rounded-lg text-xs bg-neutral-50 dark:bg-neutral-900 border border-neutral-200 dark:border-neutral-700"
              >
                <option value="work">Work</option>
                <option value="infra">Infra</option>
                <option value="ha">Home Assistant</option>
                <option value="crm">CRM</option>
                <option value="gmail">Gmail</option>
                <option value="sms">SMS</option>
              </select>
            </div>
            <label className="flex items-center gap-2 text-xs text-neutral-600 dark:text-neutral-300">
              <input
                type="checkbox"
                checked={taskForm.sync_to_google}
                onChange={(e) => setTaskForm((f) => ({ ...f, sync_to_google: e.target.checked }))}
              />
              Sync to Google Tasks
            </label>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setShowAddTask(false)}
                className="px-3 py-1.5 rounded-lg text-xs font-semibold text-neutral-600 dark:text-neutral-300 hover:bg-neutral-100 dark:hover:bg-neutral-800"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={submittingTask}
                className="px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-indigo-600 hover:bg-indigo-700 text-white disabled:opacity-50"
              >
                {submittingTask ? 'Saving...' : 'Create Task'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Split Pane */}
      <div className="flex-1 grid grid-cols-1 lg:grid-cols-12 gap-3 min-h-[520px]">
        <div className="lg:col-span-5 bg-white dark:bg-charcoal-dark rounded-2xl border border-neutral-200 dark:border-neutral-800 overflow-hidden flex flex-col max-h-[70vh] lg:max-h-[calc(100dvh-16rem)]">
          <div className="overflow-y-auto flex-1">{renderLeftList()}</div>
        </div>
        <div className="lg:col-span-7 bg-white dark:bg-charcoal-dark rounded-2xl border border-neutral-200 dark:border-neutral-800 overflow-hidden max-h-[70vh] lg:max-h-[calc(100dvh-16rem)]">
          {renderInspector()}
        </div>
      </div>

      {/* Status Footer */}
      <div className="flex items-center justify-between text-[10px] text-neutral-500 dark:text-neutral-400 px-1">
        <span>
          <kbd className="px-1 rounded bg-neutral-200 dark:bg-neutral-800">/</kbd> search ·{' '}
          <kbd className="px-1 rounded bg-neutral-200 dark:bg-neutral-800">j/k</kbd> move ·{' '}
          <kbd className="px-1 rounded bg-neutral-200 dark:bg-neutral-800">r</kbd> refresh
        </span>
        <span>
          {lastUpdated ? `Updated ${relativeTime(lastUpdated.toISOString()) || 'just now'}` : 'Loading...'}
        </span>
      </div>
    </div>
  );
}
