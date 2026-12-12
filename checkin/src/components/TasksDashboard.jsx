import React, { useState, useEffect, useCallback } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  RefreshCw,
  Plus,
  Mail,
  MessageSquare,
  Server,
  Home,
  Briefcase,
  Bot,
  ExternalLink,
  Trash2,
  RotateCcw,
  XCircle,
  Link2,
} from 'lucide-react';

const CATEGORY_META = {
  infra: { label: 'Infra', icon: Server, badge: 'bg-rose-100 text-rose-700 dark:bg-rose-900/40 dark:text-rose-300' },
  ha: { label: 'Home Assistant', icon: Home, badge: 'bg-cyan-100 text-cyan-700 dark:bg-cyan-900/40 dark:text-cyan-300' },
  agent_blocker: { label: 'Agent Input', icon: Bot, badge: 'bg-purple-100 text-purple-700 dark:bg-purple-900/40 dark:text-purple-300' },
  gmail: { label: 'Gmail', icon: Mail, badge: 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300' },
  sms: { label: 'SMS', icon: MessageSquare, badge: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300' },
  work: { label: 'Work', icon: Briefcase, badge: 'bg-indigo-100 text-indigo-700 dark:bg-indigo-900/40 dark:text-indigo-300' },
  crm: { label: 'CRM', icon: Briefcase, badge: 'bg-blue-100 text-blue-700 dark:bg-blue-900/40 dark:text-blue-300' },
};

const PRIORITY_STYLE = {
  high: 'bg-red-600 text-white',
  normal: 'bg-neutral-200 text-neutral-800 dark:bg-neutral-700 dark:text-neutral-200',
  low: 'bg-neutral-100 text-neutral-500 dark:bg-neutral-800 dark:text-neutral-400',
};

function formatTime(iso) {
  if (!iso) return '';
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

export default function TasksDashboard({ onCountsChange }) {
  const [tasks, setTasks] = useState([]);
  const [counts, setCounts] = useState({ total: 0, active: 0, high_priority: 0, needs_input: 0, resolved: 0 });
  const [googleStatus, setGoogleStatus] = useState({ connected: false, has_tasks_scope: false });
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [syncMessage, setSyncMessage] = useState('');
  const [filter, setFilter] = useState('active');
  const [showAddForm, setShowAddForm] = useState(false);

  const [newTitle, setNewTitle] = useState('');
  const [newDesc, setNewDesc] = useState('');
  const [newPriority, setNewPriority] = useState('high');
  const [newCategory, setNewCategory] = useState('work');
  const [newSyncGoogle, setNewSyncGoogle] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  const fetchTasks = useCallback(async () => {
    try {
      const res = await fetch('/api/manager/tasks?limit=150');
      const data = await res.json();
      if (data.ok) {
        setTasks(data.tasks || []);
        setCounts(data.counts || {});
        setGoogleStatus(data.google_tasks || { connected: false, has_tasks_scope: false });
        if (onCountsChange) onCountsChange(data.counts || {});
      }
    } catch (err) {
      console.error('Failed to fetch tasks:', err);
    } finally {
      setLoading(false);
    }
  }, [onCountsChange]);

  useEffect(() => {
    fetchTasks();
    const timer = setInterval(fetchTasks, 30000);
    return () => clearInterval(timer);
  }, [fetchTasks]);

  const handleSync = async (scanGmail = true) => {
    setSyncing(true);
    setSyncMessage('');
    try {
      const res = await fetch('/api/manager/tasks/sync', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ scan_gmail: scanGmail }),
      });
      const data = await res.json();
      const parts = [];
      if (data.google_sync?.ok) {
        parts.push(`Google Sync: ${data.google_sync.pushed_to_google || 0} pushed, ${data.google_sync.resolved_from_google || 0} completed`);
      } else if (data.google_sync?.needs_reauth) {
        parts.push('Google Tasks needs OAuth permission');
      }
      if (data.gmail_scan?.ok) {
        parts.push(`Gmail: ${data.gmail_scan.tasks_upserted || 0} scanned, ${data.gmail_scan.auto_resolved || 0} auto-resolved`);
      }
      setSyncMessage(parts.join(' • ') || 'Sync complete');
      await fetchTasks();
    } catch (err) {
      setSyncMessage(`Sync failed: ${err.message}`);
    } finally {
      setSyncing(false);
    }
  };

  const handleConnectGoogleTasks = async () => {
    try {
      const res = await fetch('/api/manager/workspace/oauth/url');
      const data = await res.json();
      const targetUrl = data.auth_url || data.url;
      if (targetUrl) {
        window.open(targetUrl, '_blank', 'noopener,noreferrer');
      }
    } catch (err) {
      setSyncMessage(`Failed to get OAuth URL: ${err.message}`);
    }
  };

  const handleCreateTask = async (e) => {
    e.preventDefault();
    if (!newTitle.trim()) return;
    setSubmitting(true);
    try {
      const res = await fetch('/api/manager/tasks', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          title: newTitle.trim(),
          description: newDesc.trim(),
          priority: newPriority,
          category: newCategory,
          source: 'manual',
          status: 'open',
          auto_resolvable: false,
          sync_to_google: newSyncGoogle,
        }),
      });
      const data = await res.json();
      if (data.ok) {
        setNewTitle('');
        setNewDesc('');
        setShowAddForm(false);
        await fetchTasks();
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleStatusChange = async (taskId, newStatus, note = '') => {
    await fetch(`/api/manager/tasks/${encodeURIComponent(taskId)}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status: newStatus, resolution_note: note }),
    });
    await fetchTasks();
  };

  const handleDelete = async (taskId) => {
    await fetch(`/api/manager/tasks/${encodeURIComponent(taskId)}`, { method: 'DELETE' });
    await fetchTasks();
  };

  const activeTasks = tasks.filter((t) => t.status === 'open' || t.status === 'needs_input');
  const resolvedTasks = tasks.filter((t) => t.status === 'resolved' || t.status === 'dismissed');

  const highPriorityTasks = activeTasks.filter((t) => t.priority === 'high' || t.status === 'needs_input');
  const otherActiveTasks = activeTasks.filter((t) => t.priority !== 'high' && t.status !== 'needs_input');

  const matchesFilter = (t) => {
    if (filter === 'active') return t.status === 'open' || t.status === 'needs_input';
    if (filter === 'high') return (t.status === 'open' || t.status === 'needs_input') && t.priority === 'high';
    if (filter === 'needs_input') return t.status === 'needs_input';
    if (filter === 'resolved') return t.status === 'resolved' || t.status === 'dismissed';
    if (filter === 'infra_ha') return (t.status === 'open' || t.status === 'needs_input') && (t.category === 'infra' || t.category === 'ha' || t.category === 'agent_blocker');
    return (t.status === 'open' || t.status === 'needs_input') && t.category === filter;
  };

  const visibleTasks = tasks.filter(matchesFilter);

  const renderTaskCard = (task) => {
    const meta = CATEGORY_META[task.category] || CATEGORY_META.work;
    const Icon = meta.icon;
    const isResolved = task.status === 'resolved' || task.status === 'dismissed';

    return (
      <div
        key={task.id}
        className={`rounded-xl border p-4 transition-all ${
          isResolved
            ? 'bg-neutral-50/70 dark:bg-charcoal-dark/50 border-neutral-200 dark:border-neutral-800 opacity-80'
            : task.priority === 'high'
            ? 'bg-white dark:bg-charcoal-dark border-red-300 dark:border-red-900/60 shadow-sm'
            : 'bg-white dark:bg-charcoal-dark border-neutral-200 dark:border-neutral-800 shadow-sm'
        }`}
      >
        <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
          <div className="flex-1 min-w-0 space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <span className={`px-2 py-0.5 rounded-md text-[10px] font-bold uppercase tracking-wider ${PRIORITY_STYLE[task.priority] || PRIORITY_STYLE.normal}`}>
                {task.priority}
              </span>
              <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-semibold ${meta.badge}`}>
                <Icon className="w-3 h-3" />
                {meta.label}
              </span>
              {task.status === 'needs_input' && (
                <span className="px-2 py-0.5 rounded-md text-[10px] font-bold uppercase bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300">
                  Needs Input
                </span>
              )}
              {task.agent_name && (
                <span className="text-[11px] text-neutral-500 dark:text-neutral-400">
                  Agent: <strong className="text-neutral-700 dark:text-neutral-200">{task.agent_name}</strong>
                </span>
              )}
              {task.google_task_id && (
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[10px] font-medium bg-blue-50 text-blue-700 dark:bg-blue-900/30 dark:text-blue-300">
                  <Link2 className="w-2.5 h-2.5" />
                  Google Tasks
                </span>
              )}
            </div>

            <h3 className={`text-sm font-bold ${isResolved ? 'line-through text-neutral-500' : 'text-neutral-900 dark:text-neutral-100'}`}>
              {task.title}
            </h3>

            {task.description && (
              <p className="text-xs text-neutral-600 dark:text-neutral-400 whitespace-pre-line break-words">
                {task.description}
              </p>
            )}

            {isResolved && task.resolution_note && (
              <p className="text-xs text-emerald-700 dark:text-emerald-400 font-medium">
                Resolution: {task.resolution_note}
              </p>
            )}

            <div className="flex flex-wrap items-center gap-3 pt-1 text-[11px] text-neutral-400">
              <span>Updated: {formatTime(task.updated_at)}</span>
              {task.resolved_at && <span>Resolved: {formatTime(task.resolved_at)}</span>}
              {task.action_url && (
                <a
                  href={task.action_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 text-indigo-600 dark:text-indigo-400 hover:underline font-medium"
                >
                  Open Link <ExternalLink className="w-3 h-3" />
                </a>
              )}
            </div>
          </div>

          <div className="flex items-center gap-1.5 shrink-0">
            {!isResolved ? (
              <>
                <button
                  type="button"
                  onClick={() => handleStatusChange(task.id, 'resolved', 'Resolved by Lokesh in Check-in Dashboard.')}
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-semibold bg-emerald-600 hover:bg-emerald-700 text-white transition-colors"
                  title="Mark Resolved (also completes linked Google Task)"
                >
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  Resolve
                </button>
                <button
                  type="button"
                  onClick={() => handleStatusChange(task.id, 'dismissed', 'Dismissed by Lokesh.')}
                  className="p-1.5 rounded-lg text-neutral-500 hover:text-neutral-800 dark:hover:text-neutral-200 hover:bg-neutral-100 dark:hover:bg-neutral-800 transition-colors"
                  title="Dismiss"
                >
                  <XCircle className="w-4 h-4" />
                </button>
              </>
            ) : (
              <button
                type="button"
                onClick={() => handleStatusChange(task.id, 'open')}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-semibold bg-neutral-200 dark:bg-neutral-700 text-neutral-800 dark:text-neutral-200 hover:opacity-90"
                title="Reopen"
              >
                <RotateCcw className="w-3.5 h-3.5" />
                Reopen
              </button>
            )}
            <button
              type="button"
              onClick={() => handleDelete(task.id)}
              className="p-1.5 rounded-lg text-neutral-400 hover:text-red-600 hover:bg-red-50 dark:hover:bg-red-900/20 transition-colors"
              title="Delete permanently"
            >
              <Trash2 className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>
    );
  };

  return (
    <div className="max-w-7xl w-full mx-auto px-4 sm:px-6 py-6 space-y-6">
      {/* Header & Controls */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-serif font-bold text-neutral-900 dark:text-neutral-100">
            Action Center &amp; Tasks
          </h2>
          <p className="text-xs text-neutral-500 dark:text-neutral-400 mt-0.5">
            Unified queue for Agent Blockers, Infra/HA Alerts, Gmail, SMS, and Work — synced with Google Tasks.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {!googleStatus.has_tasks_scope && (
            <button
              type="button"
              onClick={handleConnectGoogleTasks}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-bold bg-amber-500 hover:bg-amber-600 text-white shadow-sm transition-colors"
            >
              <Link2 className="w-3.5 h-3.5" />
              Authorize Google Tasks
            </button>
          )}
          <button
            type="button"
            onClick={() => handleSync(true)}
            disabled={syncing}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold bg-neutral-900 dark:bg-neutral-100 text-white dark:text-neutral-900 hover:opacity-90 disabled:opacity-50 transition-opacity"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${syncing ? 'animate-spin' : ''}`} />
            {syncing ? 'Syncing...' : 'Sync Google Tasks & Gmail'}
          </button>
          <button
            type="button"
            onClick={() => setShowAddForm((v) => !v)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold bg-indigo-600 hover:bg-indigo-700 text-white shadow-sm transition-colors"
          >
            <Plus className="w-3.5 h-3.5" />
            New Task
          </button>
        </div>
      </div>

      {syncMessage && (
        <div className="px-4 py-2.5 rounded-xl bg-indigo-50 dark:bg-indigo-900/30 border border-indigo-200 dark:border-indigo-800 text-xs font-medium text-indigo-800 dark:text-indigo-200">
          {syncMessage}
        </div>
      )}

      {/* Summary KPI Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <div className="rounded-xl bg-white dark:bg-charcoal-dark border border-red-200 dark:border-red-900/50 p-4">
          <div className="flex items-center justify-between text-red-600 dark:text-red-400">
            <span className="text-xs font-bold uppercase tracking-wider">High Priority</span>
            <AlertTriangle className="w-4 h-4" />
          </div>
          <p className="text-2xl font-bold mt-1">{counts.high_priority || 0}</p>
        </div>
        <div className="rounded-xl bg-white dark:bg-charcoal-dark border border-amber-200 dark:border-amber-900/50 p-4">
          <div className="flex items-center justify-between text-amber-600 dark:text-amber-400">
            <span className="text-xs font-bold uppercase tracking-wider">Needs Input</span>
            <Clock className="w-4 h-4" />
          </div>
          <p className="text-2xl font-bold mt-1">{counts.needs_input || 0}</p>
        </div>
        <div className="rounded-xl bg-white dark:bg-charcoal-dark border border-neutral-200 dark:border-neutral-800 p-4">
          <div className="flex items-center justify-between text-indigo-600 dark:text-indigo-400">
            <span className="text-xs font-bold uppercase tracking-wider">Total Active</span>
            <Briefcase className="w-4 h-4" />
          </div>
          <p className="text-2xl font-bold mt-1">{counts.active || 0}</p>
        </div>
        <div className="rounded-xl bg-white dark:bg-charcoal-dark border border-emerald-200 dark:border-emerald-900/50 p-4">
          <div className="flex items-center justify-between text-emerald-600 dark:text-emerald-400">
            <span className="text-xs font-bold uppercase tracking-wider">Resolved</span>
            <CheckCircle2 className="w-4 h-4" />
          </div>
          <p className="text-2xl font-bold mt-1">{counts.resolved || 0}</p>
        </div>
      </div>

      {/* Add Task Form */}
      {showAddForm && (
        <form
          onSubmit={handleCreateTask}
          className="rounded-2xl bg-white dark:bg-charcoal-dark border border-neutral-200 dark:border-neutral-800 p-4 space-y-3 shadow-sm"
        >
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <input
              type="text"
              placeholder="Task title..."
              value={newTitle}
              onChange={(e) => setNewTitle(e.target.value)}
              className="sm:col-span-2 px-3 py-2 rounded-xl border border-neutral-300 dark:border-neutral-700 bg-neutral-50 dark:bg-charcoal text-sm"
              required
            />
            <div className="flex gap-2">
              <select
                value={newPriority}
                onChange={(e) => setNewPriority(e.target.value)}
                className="flex-1 px-2.5 py-2 rounded-xl border border-neutral-300 dark:border-neutral-700 bg-neutral-50 dark:bg-charcoal text-xs font-semibold"
              >
                <option value="high">High Priority</option>
                <option value="normal">Normal</option>
                <option value="low">Low</option>
              </select>
              <select
                value={newCategory}
                onChange={(e) => setNewCategory(e.target.value)}
                className="flex-1 px-2.5 py-2 rounded-xl border border-neutral-300 dark:border-neutral-700 bg-neutral-50 dark:bg-charcoal text-xs font-semibold"
              >
                <option value="work">Work</option>
                <option value="crm">CRM</option>
                <option value="gmail">Gmail</option>
                <option value="sms">SMS</option>
                <option value="agent_blocker">Agent</option>
              </select>
            </div>
          </div>
          <textarea
            rows={2}
            placeholder="Optional notes or context..."
            value={newDesc}
            onChange={(e) => setNewDesc(e.target.value)}
            className="w-full px-3 py-2 rounded-xl border border-neutral-300 dark:border-neutral-700 bg-neutral-50 dark:bg-charcoal text-xs"
          />
          <div className="flex items-center justify-between">
            <label className="inline-flex items-center gap-2 text-xs text-neutral-600 dark:text-neutral-300 cursor-pointer">
              <input
                type="checkbox"
                checked={newSyncGoogle}
                onChange={(e) => setNewSyncGoogle(e.target.checked)}
                className="rounded"
              />
              Mirror to Google Tasks
            </label>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setShowAddForm(false)}
                className="px-3 py-1.5 rounded-lg text-xs font-semibold text-neutral-600 dark:text-neutral-400 hover:bg-neutral-100 dark:hover:bg-neutral-800"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting}
                className="px-4 py-1.5 rounded-lg text-xs font-bold bg-indigo-600 hover:bg-indigo-700 text-white disabled:opacity-50"
              >
                {submitting ? 'Saving...' : 'Add Task'}
              </button>
            </div>
          </div>
        </form>
      )}

      {/* Filter Tabs */}
      <div className="flex flex-wrap items-center gap-1.5">
        {[
          { id: 'active', label: `All Active (${activeTasks.length})` },
          { id: 'high', label: `High Priority (${counts.high_priority || 0})` },
          { id: 'needs_input', label: `Needs Input (${counts.needs_input || 0})` },
          { id: 'infra_ha', label: 'Infra / HA / Agents' },
          { id: 'gmail', label: 'Gmail' },
          { id: 'sms', label: 'SMS' },
          { id: 'work', label: 'Work' },
          { id: 'resolved', label: `Resolved (${resolvedTasks.length})` },
        ].map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => setFilter(tab.id)}
            className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-colors ${
              filter === tab.id
                ? 'bg-neutral-900 text-white dark:bg-white dark:text-neutral-900'
                : 'bg-white dark:bg-charcoal-dark text-neutral-600 dark:text-neutral-400 border border-neutral-200 dark:border-neutral-800 hover:text-neutral-900 dark:hover:text-neutral-100'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Task Sections */}
      {loading ? (
        <div className="text-center py-12 text-sm text-neutral-500">Loading tasks...</div>
      ) : filter === 'active' ? (
        <div className="space-y-6">
          {/* High Priority & Needs Input Section */}
          <section className="space-y-3">
            <h3 className="text-xs font-bold uppercase tracking-wider text-red-600 dark:text-red-400 flex items-center gap-1.5">
              <AlertTriangle className="w-3.5 h-3.5" />
              High Priority &amp; Needs Your Input ({highPriorityTasks.length})
            </h3>
            {highPriorityTasks.length === 0 ? (
              <div className="rounded-xl border border-dashed border-neutral-300 dark:border-neutral-700 p-6 text-center text-xs text-neutral-500">
                No high-priority blockers or urgent items right now.
              </div>
            ) : (
              <div className="space-y-2.5">{highPriorityTasks.map(renderTaskCard)}</div>
            )}
          </section>

          {/* Other Work / Gmail / SMS Section */}
          <section className="space-y-3">
            <h3 className="text-xs font-bold uppercase tracking-wider text-neutral-500 dark:text-neutral-400 flex items-center gap-1.5">
              <Briefcase className="w-3.5 h-3.5" />
              Work, Gmail &amp; Follow-ups ({otherActiveTasks.length})
            </h3>
            {otherActiveTasks.length === 0 ? (
              <div className="rounded-xl border border-dashed border-neutral-300 dark:border-neutral-700 p-6 text-center text-xs text-neutral-500">
                No normal/low-priority tasks in queue.
              </div>
            ) : (
              <div className="space-y-2.5">{otherActiveTasks.map(renderTaskCard)}</div>
            )}
          </section>
        </div>
      ) : (
        <div className="space-y-2.5">
          {visibleTasks.length === 0 ? (
            <div className="rounded-xl border border-dashed border-neutral-300 dark:border-neutral-700 p-8 text-center text-xs text-neutral-500">
              No tasks match this filter.
            </div>
          ) : (
            visibleTasks.map(renderTaskCard)
          )}
        </div>
      )}
    </div>
  );
}
