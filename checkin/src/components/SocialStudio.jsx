import React, { useEffect, useState, useCallback } from 'react';
import {
  CheckCircle2,
  XCircle,
  Edit3,
  Sparkles,
  Image as ImageIcon,
  BarChart3,
  CalendarClock,
  RefreshCw,
  Upload,
  ExternalLink,
  ShieldCheck,
  AlertTriangle,
  Send,
  Star,
  Trash2,
  VolumeX,
  Radar,
  Zap,
  Link2,
  Brain,
  FolderUp,
  Search,
  Award,
  PawPrint,
  ChevronDown,
  ChevronUp,
  Lightbulb,
} from 'lucide-react';

const PLATFORM_LABELS = {
  instagram_carousel: 'IG Carousel (4:5)',
  market_infographic: 'WA Data Infographic (4:5 / 9:16)',
  gbp_post: 'Google Business Profile (4:3 Drive)',
  instagram_post: 'IG Editorial Photo (4:5)',
  instagram_story: 'IG Story Card (9:16)',
  facebook: 'Facebook Community Card (1.91:1)',
  twitter: 'X / Twitter Native Notes (16:9)',
};

const ARCHETYPE_LABELS = {
  viral_carousel: 'Viral Carousel',
  data_infographic: 'Data Infographic',
  editorial_photo: 'Editorial Photo',
  native_notes: 'Native Notes',
  loki_poki_story: 'Loki & Poki Story',
  gbp_post: 'GBP Local Drop',
};

const SUBJECT_TAGS = [
  { id: 'loki_and_poki', label: 'Loki & Poki' },
  { id: 'poki', label: 'Poki' },
  { id: 'loki', label: 'Loki' },
  { id: 'neighborhood', label: 'Neighborhood' },
  { id: 'home', label: 'Home / Listing' },
];

const REJECT_REASONS = [
  { id: 'too_generic', label: 'Too generic' },
  { id: 'visual_layout', label: 'Visual layout' },
  { id: 'wrong_topic', label: 'Wrong topic' },
  { id: 'too_salesy', label: 'Too salesy' },
  { id: 'bad_data', label: 'Bad data' },
];

const mediaUrl = (path) => `/api/manager/social/media-file?path=${encodeURIComponent(path)}`;

const isUrl = (val) => typeof val === 'string' && /^https?:\/\//i.test(val.trim());

export default function SocialStudio() {
  const [subTab, setSubTab] = useState('queue');
  const [overview, setOverview] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState(null);
  const [pipelineRunning, setPipelineRunning] = useState('');
  const [researchRunning, setResearchRunning] = useState('');
  const [statusFilter, setStatusFilter] = useState('PENDING_APPROVAL');
  const [photoFilter, setPhotoFilter] = useState('all');
  const [editingCaptions, setEditingCaptions] = useState({});
  const [slideIdx, setSlideIdx] = useState({});
  const [expandedCritic, setExpandedCritic] = useState({});
  const [rejectingId, setRejectingId] = useState(null);
  const [rejectReason, setRejectReason] = useState('too_generic');
  const [rejectNote, setRejectNote] = useState('');
  const [toast, setToast] = useState(null);

  // Google Photos Shared Album Import + Upload tag
  const [albumUrl, setAlbumUrl] = useState('');
  const [albumTag, setAlbumTag] = useState('loki_and_poki');
  const [importingAlbum, setImportingAlbum] = useState(false);

  // Freeform Custom Topic Campaign
  const [customTopic, setCustomTopic] = useState('');

  // Manual Static Studio Generator form
  const [form, setForm] = useState({
    platform: 'instagram_carousel',
    archetype: 'viral_carousel',
    visual_mode: 'animated_avatar',
    subject_preference: '',
    pillar: 'local_math',
    kicker: 'GREATER SEATTLE',
    region: 'King & Pierce County, WA',
    title: 'What Puget Sound Buyers Should Check Before Writing an Offer',
    subheadline: 'Local Seattle-Eastside math without national clickbait',
    caption: '',
    asset_id: '',
  });
  const [generating, setGenerating] = useState(false);
  const [ideaUrl, setIdeaUrl] = useState('');
  const [ideaNotes, setIdeaNotes] = useState('');
  const [ideaSubmitting, setIdeaSubmitting] = useState(false);
  const [ideaBusyId, setIdeaBusyId] = useState(null);

  const showToast = (msg, type = 'ok') => {
    setToast({ msg, type });
    setTimeout(() => setToast(null), 5500);
  };

  const fetchOverview = useCallback(async () => {
    try {
      const res = await fetch('/api/manager/social/overview');
      const data = await res.json();
      if (data.ok) setOverview(data);
    } catch {
      showToast('Failed to load Social Studio v2 data', 'err');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchOverview();
  }, [fetchOverview]);

  const handleRunPipeline = async (mode, topicOverride = '') => {
    if (mode === 'custom' && !topicOverride.trim()) {
      showToast('Enter a custom topic or client question first.', 'err');
      return;
    }
    setPipelineRunning(mode);
    try {
      const res = await fetch('/api/manager/social/pipeline/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          mode,
          custom_topic: topicOverride.trim(),
          use_agy: true,
        }),
      });
      const data = await res.json();
      if (data.ok) {
        const count = data.posts_created?.length ?? data.created_count ?? 0;
        if (mode === 'daily_radar' && count === 0) {
          showToast(
            data.radar?.trigger_reason ||
              `Breaking Radar quiet today (urgency ${data.radar?.urgency_score ?? 'n/a'}/10 < 8.5).`
          );
        } else {
          showToast(
            `Pipeline complete! Drafted ${count} critic-scored post${count === 1 ? '' : 's'} into Approval Queue.`
          );
          if (mode === 'custom') setCustomTopic('');
          setSubTab('queue');
          setStatusFilter('PENDING_APPROVAL');
        }
        fetchOverview();
      } else {
        showToast(data.error || 'Pipeline run failed', 'err');
      }
    } catch {
      showToast('Pipeline request timed out or failed — refresh in a moment.', 'err');
    } finally {
      setPipelineRunning('');
    }
  };

  const handleRunResearch = async (mode) => {
    setResearchRunning(mode);
    try {
      const res = await fetch(`/api/manager/social/research/run?mode=${encodeURIComponent(mode)}`, {
        method: 'POST',
      });
      const data = await res.json();
      if (data.ok) {
        const n = data.briefs_created?.length ?? data.briefs_count ?? (data.brief ? 1 : 0);
        showToast(
          mode === 'daily_radar'
            ? `Daily Radar checked! Urgency: ${data.urgency_score ?? 'n/a'}/10 — ${data.trigger_reason || ''}`
            : `7-Source Research complete! Saved ${n} live WA & viral briefs.`
        );
        fetchOverview();
      } else {
        showToast(data.error || 'Research run failed', 'err');
      }
    } catch {
      showToast('Research request failed', 'err');
    } finally {
      setResearchRunning('');
    }
  };

  const handleApprove = async (post) => {
    setBusyId(post.id);
    try {
      const edited = editingCaptions[post.id];
      const res = await fetch(`/api/manager/social/posts/${post.id}/approve`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          scheduled_for: post.scheduled_for,
          edited_caption: edited !== undefined ? edited : null,
        }),
      });
      const data = await res.json();
      if (data.ok) {
        if (data.dispatched_to === 'gdrive_gbp') {
          showToast('GBP post exported to Google Drive ("GBP posts by Agents") for Gemini Web!');
        } else if (data.dispatched_to === 'postiz') {
          showToast('Approved & scheduled in Postiz!');
        } else {
          showToast('Approved locally! Paste live POSTIZ_API_KEY in /tank/agents/.env to auto-schedule.');
        }
        fetchOverview();
      } else {
        showToast(data.error || 'Approval failed', 'err');
      }
    } finally {
      setBusyId(null);
    }
  };

  const handleExportGbp = async (postId) => {
    setBusyId(postId);
    try {
      const res = await fetch(`/api/manager/social/posts/${postId}/export-gbp`, { method: 'POST' });
      const data = await res.json();
      if (data.ok) {
        showToast('Exported GBP image + SEO copy to Google Drive!');
        fetchOverview();
      } else {
        showToast(data.error || 'GBP Google Drive export failed', 'err');
      }
    } finally {
      setBusyId(null);
    }
  };

  const handleRevise = async (postId) => {
    const note = window.prompt('What should Maya & Leo change? (Post will regenerate right away)');
    if (!note) return;
    setBusyId(postId);
    showToast('Revising with Maya, Audrey & Leo... this takes ~15–30s.');
    try {
      const res = await fetch(`/api/manager/social/posts/${postId}/revise`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ revision_notes: note }),
      });
      const data = await res.json();
      if (res.ok && data.ok) {
        showToast('Revised post ready in Approval Queue!');
        fetchOverview();
      } else {
        showToast(data.detail || data.error || 'Revision failed', 'err');
      }
    } catch (e) {
      showToast(`Revision failed: ${e.message}`, 'err');
    } finally {
      setBusyId(null);
    }
  };

  const handleSubmitIdea = async (e) => {
    e.preventDefault();
    if (!ideaUrl.trim() && !ideaNotes.trim()) {
      showToast('Paste a Reel/post link or write a quick idea note first.', 'err');
      return;
    }
    setIdeaSubmitting(true);
    try {
      const res = await fetch('/api/manager/social/ideas', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ source_url: ideaUrl.trim(), notes: ideaNotes.trim(), use_agy: true }),
      });
      const data = await res.json();
      if (res.ok && data.ok) {
        setIdeaUrl('');
        setIdeaNotes('');
        showToast(`Team evaluated idea: ${data.idea?.verdict} (${data.idea?.score}/10)`);
        fetchOverview();
      } else {
        showToast(data.detail || 'Could not evaluate idea', 'err');
      }
    } finally {
      setIdeaSubmitting(false);
    }
  };

  const handleDraftFromIdea = async (ideaId) => {
    setIdeaBusyId(ideaId);
    showToast('Drafting post from idea with Maya, Audrey & Leo...');
    try {
      const res = await fetch(`/api/manager/social/ideas/${ideaId}/draft`, { method: 'POST' });
      const data = await res.json();
      if (res.ok && data.ok) {
        showToast('Draft created in Approval Queue!');
        fetchOverview();
        setSubTab('queue');
        setStatusFilter('PENDING_APPROVAL');
      } else {
        showToast(data.detail || 'Failed to draft from idea', 'err');
      }
    } finally {
      setIdeaBusyId(null);
    }
  };

  const handleDeleteIdea = async (ideaId) => {
    setIdeaBusyId(ideaId);
    try {
      await fetch(`/api/manager/social/ideas/${ideaId}`, { method: 'DELETE' });
      fetchOverview();
    } finally {
      setIdeaBusyId(null);
    }
  };

  const handleConfirmReject = async (postId) => {
    setBusyId(postId);
    try {
      await fetch(`/api/manager/social/posts/${postId}/reject`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          reason_tag: rejectReason,
          note: rejectNote.trim(),
        }),
      });
      showToast('Rejected & logged lesson into Team Feedback Memory.');
      setRejectingId(null);
      setRejectNote('');
      fetchOverview();
    } finally {
      setBusyId(null);
    }
  };

  const handleDeletePost = async (postId) => {
    setBusyId(postId);
    try {
      await fetch(`/api/manager/social/posts/${postId}`, { method: 'DELETE' });
      showToast('Post deleted.');
      fetchOverview();
    } finally {
      setBusyId(null);
    }
  };

  const handleAssetStatus = async (assetId, status, subjectTag = null) => {
    setBusyId(assetId);
    try {
      const payload = { approval_status: status };
      if (subjectTag) payload.subject_tag = subjectTag;
      const res = await fetch(`/api/manager/social/assets/${assetId}/status`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (data.ok) {
        showToast(
          subjectTag
            ? `Updated photo tag to ${subjectTag.replace(/_/g, ' ')}`
            : status === 'MASTER'
            ? 'Locked as Master Avatar!'
            : `Marked ${status}`
        );
        fetchOverview();
      }
    } finally {
      setBusyId(null);
    }
  };

  const handleRejectAvatar = async (assetId, title) => {
    if (!window.confirm(`Permanently remove "${title}"?`)) return;
    setBusyId(assetId);
    try {
      const res = await fetch(`/api/manager/social/assets/${assetId}`, { method: 'DELETE' });
      const data = await res.json();
      if (data.ok) {
        showToast(`Removed "${title}" from library.`);
        fetchOverview();
      }
    } finally {
      setBusyId(null);
    }
  };

  const handleImportSharedAlbum = async (e) => {
    e.preventDefault();
    if (!albumUrl.trim()) {
      showToast('Paste a Google Photos shared album link (photos.app.goo.gl/...)', 'err');
      return;
    }
    setImportingAlbum(true);
    try {
      const res = await fetch('/api/manager/social/google-photos/import-album', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ album_url: albumUrl.trim(), subject_tag: albumTag }),
      });
      const data = await res.json();
      if (data.ok) {
        showToast(`Imported ${data.imported_count || data.imported?.length || 0} photos tagged "${albumTag}"!`);
        setAlbumUrl('');
        fetchOverview();
      } else {
        showToast(data.error || 'Could not import shared album — ensure link sharing is turned on.', 'err');
      }
    } catch {
      showToast('Album import failed', 'err');
    } finally {
      setImportingAlbum(false);
    }
  };

  const handleGenerate = async (e) => {
    e.preventDefault();
    setGenerating(true);
    try {
      const res = await fetch('/api/manager/social/posts/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...form, asset_id: form.asset_id || null }),
      });
      const data = await res.json();
      if (data.ok) {
        showToast('Chromium Retina graphic rendered & queued for review!');
        setSubTab('queue');
        setStatusFilter('PENDING_APPROVAL');
        fetchOverview();
      } else {
        showToast(data.error || 'Generation failed', 'err');
      }
    } finally {
      setGenerating(false);
    }
  };

  const handleUploadPhoto = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const fd = new FormData();
    fd.append('file', file);
    const res = await fetch(
      `/api/manager/social/assets/upload?subject_tag=${encodeURIComponent(albumTag)}`,
      { method: 'POST', body: fd }
    );
    const data = await res.json();
    if (data.ok) {
      showToast(`Uploaded ${data.asset.title} (${albumTag.replace(/_/g, ' ')})`);
      fetchOverview();
    } else {
      showToast(data.detail || 'Upload failed', 'err');
    }
  };

  const handleGooglePhotosPick = async () => {
    const gp = overview?.google_photos;
    if (!gp?.configured) {
      showToast('Tip: Use the instant Shared Album URL importer right below (no OAuth setup needed)!', 'err');
      return;
    }
    if (!gp?.connected) {
      const r = await fetch('/api/manager/social/google-photos/auth-url');
      const d = await r.json();
      if (d.auth_url) window.open(d.auth_url, '_blank', 'width=520,height=680');
      showToast('Complete Google sign-in in the popup, then click Picker again.');
      return;
    }
    const sr = await fetch('/api/manager/social/google-photos/session', { method: 'POST' });
    const sd = await sr.json();
    if (!sd.ok || !sd.picker_uri) {
      showToast(sd.error || 'Could not start Google Photos Picker', 'err');
      return;
    }
    window.open(sd.picker_uri, '_blank', 'width=900,height=720');
    showToast('Select your photos in Google Photos; syncing automatically...');
    const poll = setInterval(async () => {
      const pr = await fetch(`/api/manager/social/google-photos/session/${sd.session_id}`);
      const pd = await pr.json();
      if (pd.ready) {
        clearInterval(poll);
        showToast(`Imported ${pd.imported?.length || 0} Google Photos!`);
        fetchOverview();
      }
    }, 3000);
    setTimeout(() => clearInterval(poll), 180000);
  };

  const handleSyncAnalytics = async () => {
    setLoading(true);
    try {
      await fetch('/api/manager/social/analytics/sync', { method: 'POST' });
      showToast('Analytics synced & posting cadence updated!');
      fetchOverview();
    } finally {
      setLoading(false);
    }
  };

  const allPosts = overview?.posts || [];
  const posts = allPosts.filter((p) => (statusFilter === 'ALL' ? true : p.status === statusFilter));
  const pendingCount = allPosts.filter((p) => p.status === 'PENDING_APPROVAL').length;
  const assets = overview?.assets || [];
  const avatars = assets.filter((a) => a.asset_type === 'avatar' && a.approval_status !== 'REJECTED');
  const allPhotos = assets.filter((a) => a.asset_type !== 'avatar');
  const photos = allPhotos.filter((p) =>
    photoFilter === 'all' ? true : (p.subject_tag || 'loki') === photoFilter
  );
  const feedbackMemory = overview?.feedback_memory || [];
  const ideas = overview?.ideas || [];
  const quota = overview?.search_quota || {};
  const postizNeedsKey =
    overview?.postiz &&
    (!(overview.postiz.api_key_configured ?? overview.postiz.configured) ||
      (overview.postiz.reachable && (overview.postiz.integrations_count || 0) === 0));

  return (
    <div className="max-w-7xl mx-auto w-full px-4 sm:px-6 py-6 space-y-6">
      {toast && (
        <div
          className={`fixed bottom-5 right-5 z-50 max-w-md px-4 py-3 rounded-xl shadow-lg text-xs font-bold border ${
            toast.type === 'err'
              ? 'bg-rose-600 text-white border-rose-500'
              : 'bg-charcoal text-ivory border-silver/30 dark:bg-silver dark:text-charcoal'
          }`}
        >
          {toast.msg}
        </div>
      )}

      {/* Header + Quick Autopilot Actions */}
      <div className="bg-white dark:bg-charcoal-dark p-5 rounded-2xl border border-silver/30 dark:border-silver/20 border-l-4 border-l-charcoal dark:border-l-silver space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <p className="text-[10px] font-bold uppercase tracking-[0.2em] text-neutral-500 dark:text-silver-dark">
                Social Studio v{overview?.version || '2.0'} • Independent Social Doctrine
              </p>
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-ivory dark:bg-charcoal border border-silver/40 text-charcoal dark:text-silver">
                <VolumeX className="w-3 h-3" /> Static Only (Zero AI Sound)
              </span>
              <span
                className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold border ${
                  overview?.gdrive_gbp_ready
                    ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800'
                    : 'bg-amber-50 text-amber-700 border-amber-200'
                }`}
              >
                <FolderUp className="w-3 h-3" />
                {overview?.gdrive_gbp_ready ? 'GBP → Google Drive Ready' : 'GBP Drive Not Auth'}
              </span>
            </div>
            <h2 className="text-2xl font-serif font-bold text-charcoal dark:text-silver mt-1">
              Social Media Studio & Approval Queue
            </h2>
            <p className="text-xs text-neutral-600 dark:text-silver-dark mt-1">
              Devon (7-Source Viral/WA Intel) • Maya (Doctrine Copy) • Audrey (Anti-Slop Critic) • Nadia (Loki & Poki Photos) • Leo (Chromium Studio) • Priya (Dual Cadence & GBP)
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              disabled={Boolean(pipelineRunning)}
              onClick={() => handleRunPipeline('weekly')}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold bg-emerald-600 hover:bg-emerald-700 text-white disabled:opacity-50 shadow-sm"
            >
              <Zap className={`w-3.5 h-3.5 ${pipelineRunning === 'weekly' ? 'animate-pulse' : ''}`} />
              <span>{pipelineRunning === 'weekly' ? 'Drafting Batch...' : 'Run Weekly Batch (3)'}</span>
            </button>
            <button
              disabled={Boolean(pipelineRunning)}
              onClick={() => handleRunPipeline('daily_radar')}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-bold border border-charcoal/25 dark:border-silver/25 hover:bg-neutral-100 dark:hover:bg-charcoal disabled:opacity-50"
              title="Scans WA rates/housing news and drafts 1 post ONLY if urgency >= 8.5/10"
            >
              <Radar className={`w-3.5 h-3.5 ${pipelineRunning === 'daily_radar' ? 'animate-spin' : ''}`} />
              <span>{pipelineRunning === 'daily_radar' ? 'Scanning...' : 'Breaking Radar'}</span>
            </button>
            <a
              href="https://postiz.lokeshchanana.com"
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-bold border border-charcoal/20 dark:border-silver/20 hover:bg-neutral-100 dark:hover:bg-charcoal transition"
            >
              <ExternalLink className="w-3.5 h-3.5" />
              <span>Postiz</span>
              <span
                className={`w-2 h-2 rounded-full ${
                  overview?.postiz?.reachable && (overview?.postiz?.integrations_count || 0) > 0
                    ? 'bg-emerald-500'
                    : 'bg-amber-500'
                }`}
              />
            </a>
            <button
              onClick={fetchOverview}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-bold bg-charcoal text-ivory dark:bg-silver dark:text-charcoal"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
              <span>Refresh</span>
            </button>
          </div>
        </div>

        {postizNeedsKey && (
          <div className="flex flex-wrap items-center justify-between gap-2 px-3.5 py-2.5 rounded-xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800/60 text-xs text-amber-900 dark:text-amber-200">
            <span className="inline-flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              <span>
                <strong>Postiz API Key Pending:</strong> Instagram is linked inside Postiz, but{' '}
                <code className="px-1 py-0.5 rounded bg-amber-100 dark:bg-amber-900/50">POSTIZ_API_KEY</code> in{' '}
                <code className="px-1 py-0.5 rounded bg-amber-100 dark:bg-amber-900/50">/tank/agents/.env</code> needs
                your key from Postiz → Settings → Public API for 1-click IG scheduling. (GBP Google Drive export already works!)
              </span>
            </span>
          </div>
        )}
      </div>

      {/* Sub-Navigation */}
      <div className="flex flex-wrap gap-2">
        {[
          { id: 'queue', label: `Approval Queue (${pendingCount})`, icon: ShieldCheck },
          { id: 'ideas', label: `Share Reel / Ideas (${ideas.length})`, icon: Lightbulb },
          { id: 'create', label: 'Autopilot, Custom Brief & Research', icon: Sparkles },
          { id: 'media', label: `Avatars & Loki/Poki Photos (${avatars.length} / ${allPhotos.length})`, icon: ImageIcon },
          { id: 'cadence', label: `Analytics, Quota & Memory (${feedbackMemory.length})`, icon: BarChart3 },
        ].map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            onClick={() => setSubTab(id)}
            className={`inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-bold transition border ${
              subTab === id
                ? 'bg-charcoal text-ivory border-charcoal dark:bg-silver dark:text-charcoal dark:border-silver shadow-sm'
                : 'bg-white dark:bg-charcoal-dark text-neutral-600 dark:text-silver-dark border-silver/30 dark:border-silver/20 hover:border-charcoal'
            }`}
          >
            <Icon className="w-4 h-4" />
            <span>{label}</span>
          </button>
        ))}
      </div>

      {/* TAB 1: POST APPROVAL QUEUE */}
      {subTab === 'queue' && (
        <div className="space-y-4">
          <div className="flex flex-wrap gap-2">
            {[
              'PENDING_APPROVAL',
              'EXPORTED_GDRIVE_GBP',
              'SCHEDULED_POSTIZ',
              'APPROVED',
              'REVISION_REQUESTED',
              'REJECTED',
              'ALL',
            ].map((st) => (
              <button
                key={st}
                onClick={() => setStatusFilter(st)}
                className={`px-3 py-1.5 rounded-lg text-[11px] font-bold uppercase tracking-wider border ${
                  statusFilter === st
                    ? 'bg-charcoal text-ivory dark:bg-silver dark:text-charcoal border-transparent'
                    : 'bg-white dark:bg-charcoal-dark text-neutral-500 border-silver/30'
                }`}
              >
                {st.replace(/_/g, ' ')}
              </button>
            ))}
          </div>

          {posts.length === 0 ? (
            <div className="bg-white dark:bg-charcoal-dark p-10 rounded-2xl border border-silver/30 text-center space-y-3">
              <p className="text-sm font-serif font-bold text-charcoal dark:text-silver">
                No posts in {statusFilter.replace(/_/g, ' ')}
              </p>
              <p className="text-xs text-neutral-500">
                Click <strong>Run Weekly Batch (3)</strong> above or write any spontaneous topic in{' '}
                <strong>Autopilot, Custom Brief & Research</strong>.
              </p>
            </div>
          ) : (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {posts.map((post) => {
                const media = post.media_paths || [];
                const curSlide = Math.min(slideIdx[post.id] || 0, Math.max(media.length - 1, 0));
                const activeFile = media[curSlide];
                const comp = post.compliance || {};
                const critic = post.critic || {};
                const criticScore = Number(post.critic_score || critic.overall_score || 0);
                const sources = post.sources || [];
                const isGbp = post.platform === 'gbp_post' || post.archetype === 'gbp_post';
                const showCriticDetail = Boolean(expandedCritic[post.id]);

                return (
                  <div
                    key={post.id}
                    className="bg-white dark:bg-charcoal-dark rounded-2xl border border-silver/30 dark:border-silver/20 overflow-hidden flex flex-col"
                  >
                    {/* Card Header */}
                    <div className="p-4 border-b border-silver/20 flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded bg-ivory dark:bg-charcoal border border-silver/30">
                          {PLATFORM_LABELS[post.platform] || post.platform}
                        </span>
                        {post.archetype && (
                          <span className="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 dark:bg-indigo-950/50 dark:text-indigo-300 border border-indigo-200 dark:border-indigo-800">
                            {ARCHETYPE_LABELS[post.archetype] || post.archetype}
                          </span>
                        )}
                        {criticScore > 0 && (
                          <button
                            onClick={() =>
                              setExpandedCritic((prev) => ({ ...prev, [post.id]: !prev[post.id] }))
                            }
                            className={`inline-flex items-center gap-1 text-[10px] font-bold px-2 py-0.5 rounded-full border ${
                              criticScore >= 8.0
                                ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800'
                                : 'bg-amber-50 text-amber-700 border-amber-200'
                            }`}
                            title="Click to view Audrey Chen's 4-axis critique"
                          >
                            <Award className="w-3 h-3" />
                            <span>Critic {criticScore.toFixed(1)}/10</span>
                            {showCriticDetail ? (
                              <ChevronUp className="w-3 h-3" />
                            ) : (
                              <ChevronDown className="w-3 h-3" />
                            )}
                          </button>
                        )}
                      </div>
                      <span
                        className={`text-[10px] font-bold px-2.5 py-1 rounded-full ${
                          post.status === 'PENDING_APPROVAL'
                            ? 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300'
                            : post.status === 'SCHEDULED_POSTIZ' ||
                              post.status === 'APPROVED' ||
                              post.status === 'EXPORTED_GDRIVE_GBP'
                            ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300'
                            : 'bg-neutral-200 text-neutral-700 dark:bg-neutral-800 dark:text-neutral-300'
                        }`}
                      >
                        {post.status.replace(/_/g, ' ')}
                      </span>
                    </div>

                    {/* Expandable Audrey Chen Critic Panel */}
                    {showCriticDetail && critic && (
                      <div className="px-4 py-3 bg-neutral-50 dark:bg-charcoal border-b border-silver/20 text-[11px] space-y-2">
                        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                          {Object.entries(critic.axis_scores || critic.axes || {}).map(([axis, val]) => (
                            <div
                              key={axis}
                              className="p-2 rounded-lg bg-white dark:bg-charcoal-dark border border-silver/25 text-center"
                            >
                              <div className="text-[9px] uppercase tracking-wider text-neutral-500">
                                {axis.replace(/_/g, ' ')}
                              </div>
                              <div className="font-bold text-charcoal dark:text-silver">{val}/10</div>
                            </div>
                          ))}
                        </div>
                        {(critic.feedback || critic.issues || []).length > 0 && (
                          <p className="text-neutral-600 dark:text-silver-dark">
                            <strong>Audrey notes:</strong>{' '}
                            {(critic.feedback || critic.issues || []).join(' • ')}
                          </p>
                        )}
                      </div>
                    )}

                    {/* Slide Preview */}
                    {activeFile && (
                      <div className="bg-ivory dark:bg-charcoal p-4 flex flex-col items-center">
                        <img
                          src={mediaUrl(activeFile)}
                          alt={post.title}
                          className="max-h-[28rem] object-contain rounded-xl border border-silver/30 shadow-sm"
                        />
                        {media.length > 1 && (
                          <div className="flex flex-wrap items-center justify-center gap-1.5 mt-3">
                            {media.map((_, idx) => (
                              <button
                                key={idx}
                                onClick={() => setSlideIdx((s) => ({ ...s, [post.id]: idx }))}
                                className={`px-2.5 py-1 rounded text-[11px] font-bold ${
                                  curSlide === idx
                                    ? 'bg-charcoal text-ivory dark:bg-silver dark:text-charcoal'
                                    : 'bg-white dark:bg-charcoal-dark border border-silver/30'
                                }`}
                              >
                                Slide {idx + 1}
                              </button>
                            ))}
                          </div>
                        )}
                      </div>
                    )}

                    {/* Body: Title, Caption, Sources, GBP Drive Banner */}
                    <div className="p-4 space-y-3 flex-1">
                      <h3 className="font-serif font-bold text-base text-charcoal dark:text-silver">
                        {post.title}
                      </h3>
                      <textarea
                        rows={5}
                        value={editingCaptions[post.id] ?? post.caption}
                        onChange={(e) =>
                          setEditingCaptions((prev) => ({ ...prev, [post.id]: e.target.value }))
                        }
                        className="w-full text-xs p-3 rounded-xl bg-ivory dark:bg-charcoal border border-silver/30 text-charcoal-light dark:text-silver focus:outline-none focus:border-charcoal"
                      />

                      {/* Cited Sources */}
                      {sources.length > 0 && (
                        <div className="flex flex-wrap items-center gap-1.5 text-[10px]">
                          <span className="font-bold uppercase tracking-wider text-neutral-500">
                            Sources:
                          </span>
                          {sources.slice(0, 4).map((src, i) =>
                            isUrl(src) ? (
                              <a
                                key={i}
                                href={src}
                                target="_blank"
                                rel="noreferrer"
                                className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-ivory dark:bg-charcoal border border-silver/30 text-indigo-700 dark:text-indigo-300 hover:underline max-w-[200px] truncate"
                              >
                                <Link2 className="w-2.5 h-2.5 shrink-0" />
                                <span className="truncate">
                                  {src.replace(/^https?:\/\/(www\.)?/i, '').split('/')[0]}
                                </span>
                              </a>
                            ) : (
                              <span
                                key={i}
                                className="px-2 py-0.5 rounded bg-ivory dark:bg-charcoal border border-silver/30 text-neutral-600 dark:text-silver-dark"
                              >
                                {String(src).slice(0, 45)}
                              </span>
                            )
                          )}
                        </div>
                      )}

                      {/* Exported Google Drive GBP Link */}
                      {post.gdrive_export_url && (
                        <a
                          href={post.gdrive_export_url}
                          target="_blank"
                          rel="noreferrer"
                          className="flex items-center justify-between gap-2 px-3 py-2 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 text-xs font-bold text-emerald-800 dark:text-emerald-300 hover:underline"
                        >
                          <span className="inline-flex items-center gap-1.5">
                            <FolderUp className="w-4 h-4" />
                            <span>Ready in Google Drive ("GBP posts by Agents") for Gemini Web</span>
                          </span>
                          <ExternalLink className="w-3.5 h-3.5 shrink-0" />
                        </a>
                      )}

                      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-neutral-500">
                        <span className="inline-flex items-center gap-1">
                          <CalendarClock className="w-3.5 h-3.5" />
                          Target: {post.scheduled_for || 'Next Optimal Slot'}
                        </span>
                        {comp.passed !== false ? (
                          <span className="inline-flex items-center gap-1 text-emerald-600 dark:text-emerald-400 font-semibold">
                            <ShieldCheck className="w-3.5 h-3.5" /> WA Compliance & Anti-Slop OK
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-amber-600 font-semibold">
                            <AlertTriangle className="w-3.5 h-3.5" /> {(comp.issues || []).join('; ')}
                          </span>
                        )}
                      </div>

                      {/* Inline Rejection Reason Picker */}
                      {rejectingId === post.id && (
                        <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/30 border border-rose-200 dark:border-rose-900 space-y-2.5">
                          <p className="text-[11px] font-bold text-rose-800 dark:text-rose-200">
                            Why reject? (Saves directly to Team Feedback Memory so Maya & Leo improve)
                          </p>
                          <div className="flex flex-wrap gap-1.5">
                            {REJECT_REASONS.map((r) => (
                              <button
                                key={r.id}
                                type="button"
                                onClick={() => setRejectReason(r.id)}
                                className={`px-2.5 py-1 rounded-lg text-[11px] font-bold border ${
                                  rejectReason === r.id
                                    ? 'bg-rose-600 text-white border-rose-600'
                                    : 'bg-white dark:bg-charcoal-dark text-rose-700 dark:text-rose-300 border-rose-200 dark:border-rose-800'
                                }`}
                              >
                                {r.label}
                              </button>
                            ))}
                          </div>
                          <input
                            value={rejectNote}
                            onChange={(e) => setRejectNote(e.target.value)}
                            placeholder="Optional 1-line note (e.g., 'Use Bellevue numbers instead of Seattle')"
                            className="w-full text-xs p-2 rounded-lg bg-white dark:bg-charcoal border border-rose-200 dark:border-rose-800"
                          />
                          <div className="flex gap-2">
                            <button
                              disabled={busyId === post.id}
                              onClick={() => handleConfirmReject(post.id)}
                              className="px-3 py-1.5 rounded-lg text-xs font-bold bg-rose-600 text-white hover:bg-rose-700"
                            >
                              Confirm Reject & Teach Team
                            </button>
                            <button
                              onClick={() => setRejectingId(null)}
                              className="px-3 py-1.5 rounded-lg text-xs font-bold border border-silver/40"
                            >
                              Cancel
                            </button>
                          </div>
                        </div>
                      )}
                    </div>

                    {/* Footer Action Buttons */}
                    <div className="p-4 border-t border-silver/20 flex flex-wrap gap-2">
                      {post.status === 'PENDING_APPROVAL' && (
                        <>
                          <button
                            disabled={busyId === post.id}
                            onClick={() => handleApprove(post)}
                            className="flex-1 inline-flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-xl text-xs font-bold bg-emerald-600 hover:bg-emerald-700 text-white disabled:opacity-50"
                          >
                            {isGbp ? <FolderUp className="w-4 h-4" /> : <CheckCircle2 className="w-4 h-4" />}
                            <span>{isGbp ? 'Approve & Export GBP to Drive' : 'Approve & Schedule'}</span>
                          </button>
                          <button
                            disabled={busyId === post.id}
                            onClick={() => handleRevise(post.id)}
                            className="inline-flex items-center gap-1.5 px-3 py-2.5 rounded-xl text-xs font-bold border border-silver/40 hover:bg-neutral-100 dark:hover:bg-charcoal"
                          >
                            <Edit3 className="w-3.5 h-3.5" />
                            <span>Revise</span>
                          </button>
                          <button
                            disabled={busyId === post.id}
                            onClick={() => {
                              setRejectingId(rejectingId === post.id ? null : post.id);
                              setRejectReason('too_generic');
                              setRejectNote('');
                            }}
                            className="inline-flex items-center gap-1.5 px-3 py-2.5 rounded-xl text-xs font-bold text-rose-600 border border-rose-200 hover:bg-rose-50 dark:border-rose-900/50"
                          >
                            <XCircle className="w-3.5 h-3.5" />
                            <span>Reject</span>
                          </button>
                        </>
                      )}
                      {post.status !== 'PENDING_APPROVAL' && (
                        <>
                          {isGbp && !post.gdrive_export_url && (
                            <button
                              disabled={busyId === post.id}
                              onClick={() => handleExportGbp(post.id)}
                              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-bold bg-emerald-600 text-white"
                            >
                              <FolderUp className="w-3.5 h-3.5" />
                              <span>Export GBP to Drive</span>
                            </button>
                          )}
                          <button
                            disabled={busyId === post.id}
                            onClick={() => handleDeletePost(post.id)}
                            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-bold text-rose-600 border border-rose-200 hover:bg-rose-50"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                            <span>Delete</span>
                          </button>
                        </>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* TAB: SHARE REEL / CONTENT IDEAS INBOX */}
      {subTab === 'ideas' && (
        <div className="space-y-6">
          <div className="rounded-2xl border border-silver/30 dark:border-silver/20 bg-white dark:bg-charcoal-dark p-5 shadow-sm space-y-4">
            <div>
              <h2 className="font-serif text-xl font-bold text-charcoal dark:text-ivory">
                Share a Reel, Link, or Content Idea
              </h2>
              <p className="text-xs text-neutral-600 dark:text-silver-dark mt-1">
                Drop any Instagram Reel, X post, article, or rough idea. Devon, Maya &amp; Audrey will evaluate whether it&apos;s worth adapting (evergreen IG vs. real-time X) and propose a Seattle angle.
              </p>
            </div>
            <form onSubmit={handleSubmitIdea} className="space-y-3">
              <input
                type="url"
                value={ideaUrl}
                onChange={(e) => setIdeaUrl(e.target.value)}
                placeholder="Paste Reel / post / article URL (optional)..."
                className="w-full px-3.5 py-2.5 rounded-xl border border-silver/40 dark:border-silver/20 bg-ivory dark:bg-charcoal text-sm text-charcoal dark:text-ivory"
              />
              <textarea
                rows={2}
                value={ideaNotes}
                onChange={(e) => setIdeaNotes(e.target.value)}
                placeholder="Why did you like it, or what's the gist? (e.g., 'Funny skit about waiving inspection, could do with Poki')"
                className="w-full px-3.5 py-2.5 rounded-xl border border-silver/40 dark:border-silver/20 bg-ivory dark:bg-charcoal text-sm text-charcoal dark:text-ivory"
              />
              <button
                type="submit"
                disabled={ideaSubmitting}
                className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white text-xs font-bold disabled:opacity-50"
              >
                <Lightbulb className="w-4 h-4" />
                <span>{ideaSubmitting ? 'Evaluating with Team...' : 'Evaluate Idea with Team'}</span>
              </button>
            </form>
          </div>

          <div className="space-y-3">
            {ideas.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-silver/40 p-8 text-center text-sm text-neutral-500">
                No shared ideas yet. Paste a Reel or quick idea above for the team to review.
              </div>
            ) : (
              ideas.map((idea) => (
                <div
                  key={idea.id}
                  className="rounded-2xl border border-silver/30 dark:border-silver/20 bg-white dark:bg-charcoal-dark p-4 space-y-2.5"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span
                        className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold uppercase ${
                          idea.verdict === 'WORTH_IT'
                            ? 'bg-emerald-100 text-emerald-800'
                            : idea.verdict === 'SKIP'
                            ? 'bg-rose-100 text-rose-800'
                            : 'bg-amber-100 text-amber-800'
                        }`}
                      >
                        {idea.verdict} • {idea.score}/10
                      </span>
                      <span className="px-2.5 py-0.5 rounded-full bg-neutral-100 dark:bg-charcoal text-[11px] font-semibold text-neutral-700 dark:text-silver">
                        {PLATFORM_LABELS[idea.recommended_platform] || idea.recommended_platform}
                      </span>
                      {idea.status === 'DRAFTED' && (
                        <span className="px-2 py-0.5 rounded-full bg-blue-100 text-blue-800 text-[11px] font-bold">
                          DRAFTED
                        </span>
                      )}
                    </div>
                    <div className="flex items-center gap-2">
                      {idea.verdict !== 'SKIP' && idea.status !== 'DRAFTED' && (
                        <button
                          onClick={() => handleDraftFromIdea(idea.id)}
                          disabled={ideaBusyId === idea.id}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-charcoal text-ivory dark:bg-silver dark:text-charcoal text-xs font-bold disabled:opacity-50"
                        >
                          <Sparkles className="w-3.5 h-3.5" />
                          <span>{ideaBusyId === idea.id ? 'Drafting...' : 'Draft This Post'}</span>
                        </button>
                      )}
                      <button
                        onClick={() => handleDeleteIdea(idea.id)}
                        disabled={ideaBusyId === idea.id}
                        className="p-1.5 rounded-lg text-neutral-400 hover:text-rose-600"
                        title="Dismiss idea"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </div>
                  {idea.source_url && (
                    <a
                      href={idea.source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 text-xs text-emerald-700 dark:text-emerald-400 underline break-all"
                    >
                      <ExternalLink className="w-3 h-3 shrink-0" />
                      <span>{idea.source_url}</span>
                    </a>
                  )}
                  {idea.notes && (
                    <p className="text-xs text-neutral-600 dark:text-silver-dark">
                      <strong>Your note:</strong> {idea.notes}
                    </p>
                  )}
                  <p className="text-xs text-charcoal dark:text-ivory">
                    <strong>Team verdict:</strong> {idea.evaluation_reason}
                  </p>
                  {idea.proposed_angle && (
                    <p className="text-xs text-emerald-900 dark:text-emerald-200 bg-emerald-50 dark:bg-emerald-950/30 px-3 py-2 rounded-xl">
                      <strong>Proposed Seattle angle:</strong> {idea.proposed_angle}
                    </p>
                  )}
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {/* TAB 2: AUTOPILOT, FREEFORM CUSTOM BRIEF & DEEP RESEARCH */}
      {subTab === 'create' && (
        <div className="space-y-6">
          {/* Freeform Non-Rigid Custom Campaign Launcher */}
          <div className="bg-white dark:bg-charcoal-dark p-5 rounded-2xl border border-silver/30 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="font-serif font-bold text-lg text-charcoal dark:text-silver">
                  Freeform Custom Brief (Non-Rigid Mode)
                </h3>
                <p className="text-xs text-neutral-500">
                  Have a spontaneous client question, weekend open house, or Poki story? Drop it here and Maya, Audrey & Leo will craft a custom post outside the weekly template.
                </p>
              </div>
              <span className="text-[10px] font-bold px-2.5 py-1 rounded-full bg-indigo-50 text-indigo-700 dark:bg-indigo-950/50 dark:text-indigo-300 border border-indigo-200 dark:border-indigo-800">
                Audrey Critic Loop Active
              </span>
            </div>
            <div className="flex flex-col sm:flex-row gap-3">
              <input
                value={customTopic}
                onChange={(e) => setCustomTopic(e.target.value)}
                placeholder="e.g. 'Client asked if Kirkland townhome HOA fees beat a Bothell single-family home right now' or 'Poki at Coulon Park in Renton'"
                className="flex-1 text-xs p-3 rounded-xl bg-ivory dark:bg-charcoal border border-silver/30"
              />
              <button
                disabled={Boolean(pipelineRunning)}
                onClick={() => handleRunPipeline('custom', customTopic)}
                className="inline-flex items-center justify-center gap-2 px-5 py-3 rounded-xl text-xs font-bold bg-charcoal text-ivory dark:bg-silver dark:text-charcoal disabled:opacity-50 shrink-0"
              >
                <Sparkles className="w-4 h-4" />
                <span>{pipelineRunning === 'custom' ? 'Drafting Custom Post...' : 'Draft Custom Post'}</span>
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Direct Chromium Graphic Studio */}
            <form
              onSubmit={handleGenerate}
              className="bg-white dark:bg-charcoal-dark p-5 rounded-2xl border border-silver/30 space-y-4"
            >
              <div className="flex items-center justify-between">
                <h3 className="font-serif font-bold text-lg text-charcoal dark:text-silver">
                  Direct Chromium Studio Renderer
                </h3>
                <span className="text-[10px] font-bold px-2 py-1 rounded bg-ivory dark:bg-charcoal border border-silver/30">
                  6 Social Archetypes
                </span>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-[11px] font-bold uppercase mb-1">Platform Slot</label>
                  <select
                    value={form.platform}
                    onChange={(e) => {
                      const plat = e.target.value;
                      const autoArch =
                        plat === 'gbp_post'
                          ? 'gbp_post'
                          : plat === 'market_infographic'
                          ? 'data_infographic'
                          : plat === 'instagram_story'
                          ? 'loki_poki_story'
                          : plat === 'twitter'
                          ? 'native_notes'
                          : plat === 'instagram_carousel'
                          ? 'viral_carousel'
                          : 'editorial_photo';
                      setForm({ ...form, platform: plat, archetype: autoArch });
                    }}
                    className="w-full text-xs p-2.5 rounded-lg bg-ivory dark:bg-charcoal border border-silver/30"
                  >
                    {Object.entries(PLATFORM_LABELS).map(([k, v]) => (
                      <option key={k} value={k}>
                        {v}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-[11px] font-bold uppercase mb-1">Visual Archetype</label>
                  <select
                    value={form.archetype}
                    onChange={(e) => setForm({ ...form, archetype: e.target.value })}
                    className="w-full text-xs p-2.5 rounded-lg bg-ivory dark:bg-charcoal border border-silver/30"
                  >
                    {Object.entries(ARCHETYPE_LABELS).map(([k, v]) => (
                      <option key={k} value={k}>
                        {v}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-[11px] font-bold uppercase mb-1">Visual Source</label>
                  <select
                    value={form.visual_mode}
                    onChange={(e) => setForm({ ...form, visual_mode: e.target.value })}
                    className="w-full text-xs p-2.5 rounded-lg bg-ivory dark:bg-charcoal border border-silver/30"
                  >
                    <option value="animated_avatar">2D Vector Avatar (Loki)</option>
                    <option value="real_photo">Real Photo (Loki / Poki / WA)</option>
                  </select>
                </div>
                <div>
                  <label className="block text-[11px] font-bold uppercase mb-1">Photo Subject Preference</label>
                  <select
                    value={form.subject_preference}
                    onChange={(e) => setForm({ ...form, subject_preference: e.target.value })}
                    className="w-full text-xs p-2.5 rounded-lg bg-ivory dark:bg-charcoal border border-silver/30"
                  >
                    <option value="">Auto-pick Best</option>
                    {SUBJECT_TAGS.map((t) => (
                      <option key={t.id} value={t.id}>
                        {t.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-[11px] font-bold uppercase mb-1">Region / Kicker</label>
                  <input
                    value={form.region}
                    onChange={(e) => setForm({ ...form, region: e.target.value, kicker: e.target.value })}
                    className="w-full text-xs p-2.5 rounded-lg bg-ivory dark:bg-charcoal border border-silver/30"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-bold uppercase mb-1">Specific Asset (Optional)</label>
                  <select
                    value={form.asset_id}
                    onChange={(e) => setForm({ ...form, asset_id: e.target.value })}
                    className="w-full text-xs p-2.5 rounded-lg bg-ivory dark:bg-charcoal border border-silver/30"
                  >
                    <option value="">Auto-select Approved Asset</option>
                    {assets
                      .filter((a) => a.approval_status !== 'REJECTED')
                      .map((a) => (
                        <option key={a.id} value={a.id}>
                          [{a.subject_tag || a.asset_type}] {a.title}
                        </option>
                      ))}
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-[11px] font-bold uppercase mb-1">Headline / Hook</label>
                <input
                  value={form.title}
                  onChange={(e) => setForm({ ...form, title: e.target.value })}
                  className="w-full text-xs p-2.5 rounded-lg bg-ivory dark:bg-charcoal border border-silver/30"
                />
              </div>

              <div>
                <label className="block text-[11px] font-bold uppercase mb-1">Caption (Optional)</label>
                <textarea
                  rows={3}
                  value={form.caption}
                  onChange={(e) => setForm({ ...form, caption: e.target.value })}
                  placeholder="Leave blank for automatic PNW caption..."
                  className="w-full text-xs p-2.5 rounded-lg bg-ivory dark:bg-charcoal border border-silver/30"
                />
              </div>

              <button
                type="submit"
                disabled={generating}
                className="w-full inline-flex items-center justify-center gap-2 px-4 py-3 rounded-xl text-xs font-bold bg-charcoal text-ivory dark:bg-silver dark:text-charcoal disabled:opacity-50"
              >
                <Send className="w-4 h-4" />
                <span>{generating ? 'Rendering Retina PNG...' : 'Render Static Post & Send to Queue'}</span>
              </button>
            </form>

            {/* Devon Brooks 7-Source Viral & WA Research Briefs */}
            <div className="bg-white dark:bg-charcoal-dark p-5 rounded-2xl border border-silver/30 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="font-serif font-bold text-lg text-charcoal dark:text-silver">
                    Devon Brooks — 7-Source Intel Feed
                  </h3>
                  <p className="text-[11px] text-neutral-500">
                    IG/TikTok viral formats • NWMLS/Redfin/Freddie Mac/WSHFC • Puget Sound Reddit • Calendar Open Houses
                  </p>
                </div>
                <div className="flex gap-1.5">
                  <button
                    disabled={Boolean(researchRunning)}
                    onClick={() => handleRunResearch('weekly')}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-[11px] font-bold bg-charcoal text-ivory dark:bg-silver dark:text-charcoal disabled:opacity-50"
                  >
                    <Search className="w-3 h-3" />
                    <span>{researchRunning === 'weekly' ? 'Scanning...' : 'Deep Scan'}</span>
                  </button>
                  <button
                    disabled={Boolean(researchRunning)}
                    onClick={() => handleRunResearch('daily_radar')}
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-[11px] font-bold border border-silver/40 disabled:opacity-50"
                  >
                    <Radar className="w-3 h-3" />
                    <span>{researchRunning === 'daily_radar' ? '...' : 'Radar'}</span>
                  </button>
                </div>
              </div>

              <div className="space-y-3 max-h-[34rem] overflow-y-auto pr-1">
                {(overview?.briefs || []).length === 0 ? (
                  <p className="text-xs text-neutral-400 italic">
                    No research briefs yet — click Deep Scan or Run Weekly Batch above.
                  </p>
                ) : (
                  overview.briefs.map((b) => (
                    <div
                      key={b.id}
                      className="p-3.5 rounded-xl bg-ivory dark:bg-charcoal border border-silver/30 space-y-1.5"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-1 text-[10px] font-bold uppercase text-neutral-500">
                        <span>
                          {b.source_channel || b.brief_type} • {b.region}
                        </span>
                        <div className="flex items-center gap-1.5">
                          {b.urgency_score != null && (
                            <span
                              className={`px-1.5 py-0.5 rounded ${
                                Number(b.urgency_score) >= 8.5
                                  ? 'bg-rose-100 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300'
                                  : 'bg-white dark:bg-charcoal-dark border border-silver/30'
                              }`}
                            >
                              Urgency {Number(b.urgency_score).toFixed(1)}
                            </span>
                          )}
                          <span>{b.created_at?.slice(0, 10)}</span>
                        </div>
                      </div>
                      <p className="font-serif font-bold text-sm text-charcoal dark:text-silver">{b.title}</p>
                      {b.summary && (
                        <p className="text-xs text-neutral-600 dark:text-silver-dark">{b.summary}</p>
                      )}
                      {(b.data_points || []).length > 0 && (
                        <ul className="list-disc pl-4 text-[11px] text-neutral-600 dark:text-silver-dark space-y-0.5">
                          {b.data_points.slice(0, 3).map((dp, i) => (
                            <li key={i}>{dp}</li>
                          ))}
                        </ul>
                      )}
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* TAB 3: AVATARS & LOKI/POKI GOOGLE PHOTOS */}
      {subTab === 'media' && (
        <div className="space-y-6">
          {/* 5-Second Google Photos Shared Album Importer */}
          <form
            onSubmit={handleImportSharedAlbum}
            className="bg-white dark:bg-charcoal-dark p-5 rounded-2xl border border-silver/30 space-y-3"
          >
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="font-serif font-bold text-lg text-charcoal dark:text-silver flex items-center gap-2">
                  <PawPrint className="w-5 h-5" />
                  <span>Import Loki & Poki Photos from Google Photos (5-Second Link)</span>
                </h3>
                <p className="text-xs text-neutral-500 mt-0.5">
                  Create a shared album in Google Photos (e.g., "Loki & Poki"), copy its share link, pick a tag, and import straight into Nadia Kapoor's library.
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <label className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-bold border border-charcoal/30 dark:border-silver/30 cursor-pointer hover:bg-neutral-100 dark:hover:bg-charcoal">
                  <Upload className="w-3.5 h-3.5" />
                  <span>Direct Upload</span>
                  <input type="file" accept="image/*" onChange={handleUploadPhoto} className="hidden" />
                </label>
                {overview?.google_photos?.configured && (
                  <button
                    type="button"
                    onClick={handleGooglePhotosPick}
                    className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold border border-silver/40"
                  >
                    <ImageIcon className="w-3.5 h-3.5" />
                    <span>Google Picker</span>
                  </button>
                )}
              </div>
            </div>

            <div className="flex flex-col sm:flex-row gap-2.5">
              <input
                value={albumUrl}
                onChange={(e) => setAlbumUrl(e.target.value)}
                placeholder="Paste Google Photos shared album link (https://photos.app.goo.gl/...)"
                className="flex-1 text-xs p-2.5 rounded-xl bg-ivory dark:bg-charcoal border border-silver/30"
              />
              <select
                value={albumTag}
                onChange={(e) => setAlbumTag(e.target.value)}
                className="text-xs p-2.5 rounded-xl bg-ivory dark:bg-charcoal border border-silver/30 font-bold"
              >
                {SUBJECT_TAGS.map((t) => (
                  <option key={t.id} value={t.id}>
                    Tag: {t.label}
                  </option>
                ))}
              </select>
              <button
                type="submit"
                disabled={importingAlbum}
                className="inline-flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-xl text-xs font-bold bg-charcoal text-ivory dark:bg-silver dark:text-charcoal disabled:opacity-50"
              >
                <Link2 className="w-3.5 h-3.5" />
                <span>{importingAlbum ? 'Importing...' : 'Import Shared Album'}</span>
              </button>
            </div>
          </form>

          {/* Loki & Poki Photos Grid with Subject Filter */}
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h4 className="text-xs font-bold uppercase tracking-widest text-neutral-500">
                Personal, Poki & Neighborhood Photos ({photos.length})
              </h4>
              <div className="flex flex-wrap gap-1.5">
                {[{ id: 'all', label: 'All Photos' }, ...SUBJECT_TAGS].map((t) => (
                  <button
                    key={t.id}
                    onClick={() => setPhotoFilter(t.id)}
                    className={`px-2.5 py-1 rounded-lg text-[11px] font-bold border ${
                      photoFilter === t.id
                        ? 'bg-charcoal text-ivory dark:bg-silver dark:text-charcoal border-transparent'
                        : 'bg-white dark:bg-charcoal-dark text-neutral-500 border-silver/30'
                    }`}
                  >
                    {t.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-4">
              {photos.map((a) => (
                <div
                  key={a.id}
                  className="bg-white dark:bg-charcoal-dark rounded-xl border border-silver/30 overflow-hidden flex flex-col"
                >
                  <div className="relative">
                    <img src={mediaUrl(a.file_path)} alt={a.title} className="w-full h-52 object-cover" />
                    <span className="absolute top-2 left-2 px-2 py-0.5 rounded-full text-[10px] font-bold bg-charcoal/80 text-ivory">
                      {(a.subject_tag || 'loki').replace(/_/g, ' ')}
                    </span>
                  </div>
                  <div className="p-3 space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <div className="min-w-0">
                        <p className="text-xs font-bold truncate">{a.title}</p>
                        <p className="text-[10px] text-neutral-500">
                          {a.source} • Used {a.usage_count}x
                        </p>
                      </div>
                      <button
                        onClick={() => handleRejectAvatar(a.id, a.title)}
                        className="p-1.5 text-rose-500 hover:bg-rose-50 rounded-lg"
                        title="Remove photo"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                    <select
                      value={a.subject_tag || 'loki'}
                      onChange={(e) =>
                        handleAssetStatus(a.id, a.approval_status || 'APPROVED', e.target.value)
                      }
                      className="w-full text-[11px] p-1.5 rounded-lg bg-ivory dark:bg-charcoal border border-silver/30"
                    >
                      {SUBJECT_TAGS.map((t) => (
                        <option key={t.id} value={t.id}>
                          Subject: {t.label}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* 2D Flat-Vector Avatar Pack */}
          <div>
            <h4 className="text-xs font-bold uppercase tracking-widest text-neutral-500 mb-3">
              Locked 2D Vector Avatars ({avatars.length})
            </h4>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
              {avatars.map((a) => {
                const st = a.approval_status || 'PENDING_REVIEW';
                return (
                  <div
                    key={a.id}
                    className="bg-white dark:bg-charcoal-dark rounded-2xl border border-silver/30 overflow-hidden flex flex-col"
                  >
                    <div className="relative bg-ivory dark:bg-charcoal p-4 flex items-center justify-center h-64">
                      <img
                        src={mediaUrl(a.file_path)}
                        alt={a.title}
                        className="max-h-56 object-contain drop-shadow-sm"
                      />
                      <span
                        className={`absolute top-3 right-3 text-[10px] font-bold px-2.5 py-1 rounded-full ${
                          st === 'MASTER'
                            ? 'bg-indigo-600 text-white'
                            : st === 'APPROVED'
                            ? 'bg-emerald-600 text-white'
                            : 'bg-amber-100 text-amber-800 border border-amber-300'
                        }`}
                      >
                        {st === 'MASTER' ? '★ MASTER REF' : st.replace(/_/g, ' ')}
                      </span>
                    </div>
                    <div className="p-4 space-y-3">
                      <div>
                        <p className="text-sm font-serif font-bold text-charcoal dark:text-silver truncate">
                          {a.title}
                        </p>
                        <p className="text-[11px] text-neutral-500">Transparent PNG • Used {a.usage_count}x</p>
                      </div>
                      <div className="flex flex-wrap gap-2">
                        {st !== 'APPROVED' && st !== 'MASTER' && (
                          <button
                            disabled={busyId === a.id}
                            onClick={() => handleAssetStatus(a.id, 'APPROVED')}
                            className="flex-1 inline-flex items-center justify-center gap-1 px-3 py-2 rounded-xl text-xs font-bold bg-emerald-600 hover:bg-emerald-700 text-white"
                          >
                            <CheckCircle2 className="w-3.5 h-3.5" />
                            <span>Approve</span>
                          </button>
                        )}
                        {st !== 'MASTER' && (
                          <button
                            disabled={busyId === a.id}
                            onClick={() => handleAssetStatus(a.id, 'MASTER')}
                            className="inline-flex items-center justify-center gap-1 px-3 py-2 rounded-xl text-xs font-bold border border-indigo-300 text-indigo-700 dark:text-indigo-300 hover:bg-indigo-50 dark:hover:bg-indigo-950/40"
                          >
                            <Star className="w-3.5 h-3.5" />
                            <span>Master</span>
                          </button>
                        )}
                        <button
                          disabled={busyId === a.id}
                          onClick={() => handleRejectAvatar(a.id, a.title)}
                          className="inline-flex items-center justify-center gap-1 px-3 py-2 rounded-xl text-xs font-bold text-rose-600 border border-rose-200 hover:bg-rose-50 dark:border-rose-900/50"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                          <span>Reject</span>
                        </button>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}

      {/* TAB 4: ANALYTICS, ZERO-SPEND QUOTA, FEEDBACK MEMORY & CADENCE */}
      {subTab === 'cadence' && (
        <div className="space-y-6">
          {/* Zero-Spend Quota & Dual-Cadence Status Grid */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {['tavily', 'brave'].map((prov) => {
              const q = quota[prov] || { day_used: 0, daily_limit: 35, month_used: 0, monthly_limit: 900 };
              const monthPct = Math.min(100, Math.round((q.month_used / Math.max(q.monthly_limit, 1)) * 100));
              return (
                <div
                  key={prov}
                  className="bg-white dark:bg-charcoal-dark p-4 rounded-2xl border border-silver/30 space-y-2"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold uppercase tracking-wider">
                      {prov === 'tavily' ? 'Tavily Search (Free Tier)' : 'Brave Search (Free Tier)'}
                    </span>
                    <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-300">
                      $0 Hard Cap
                    </span>
                  </div>
                  <div className="text-xs text-neutral-600 dark:text-silver-dark flex justify-between">
                    <span>
                      Today: <strong>{q.day_used}</strong> / {q.daily_limit}
                    </span>
                    <span>
                      Month: <strong>{q.month_used}</strong> / {q.monthly_limit}
                    </span>
                  </div>
                  <div className="h-2 rounded-full bg-ivory dark:bg-charcoal overflow-hidden">
                    <div
                      className="h-full bg-emerald-600 rounded-full transition-all"
                      style={{ width: `${monthPct}%` }}
                    />
                  </div>
                </div>
              );
            })}

            <div className="bg-white dark:bg-charcoal-dark p-4 rounded-2xl border border-silver/30 space-y-1.5">
              <span className="text-xs font-bold uppercase tracking-wider flex items-center gap-1.5">
                <CalendarClock className="w-4 h-4" />
                <span>Dual-Cadence Autopilot</span>
              </span>
              <p className="text-[11px] text-neutral-600 dark:text-silver-dark">
                <strong>Weekly Anchor:</strong> Sundays 5:00 PM PT (3 posts)
              </p>
              <p className="text-[11px] text-neutral-600 dark:text-silver-dark">
                <strong>Daily Breaking Radar:</strong> Daily 7:30 AM PT (drafts 1 ONLY if urgency ≥ 8.5)
              </p>
              <p className="text-[11px] text-emerald-700 dark:text-emerald-400 font-semibold">
                GBP Drive Folder:{' '}
                <a
                  href="https://drive.google.com/drive/folders/1OK7ihWuP2moj83K_9w8eW6YKO-6zPdVE"
                  target="_blank"
                  rel="noreferrer"
                  className="underline"
                >
                  GBP posts by Agents
                </a>
              </p>
            </div>
          </div>

          {/* Team Episodic Feedback Memory */}
          <div className="bg-white dark:bg-charcoal-dark p-5 rounded-2xl border border-silver/30 space-y-3">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="font-serif font-bold text-lg flex items-center gap-2">
                  <Brain className="w-5 h-5" />
                  <span>Team Episodic Feedback Memory ({feedbackMemory.length})</span>
                </h3>
                <p className="text-xs text-neutral-500">
                  Every rejection tag, caption edit, and approved post teaches Maya Reyes & Audrey Chen your exact taste automatically.
                </p>
              </div>
            </div>
            {feedbackMemory.length === 0 ? (
              <p className="text-xs text-neutral-400 italic">
                No feedback lessons recorded yet. Approve, edit a caption, or reject a post with a tag to start training your team!
              </p>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5 max-h-64 overflow-y-auto">
                {feedbackMemory.map((m) => (
                  <div
                    key={m.id}
                    className="p-3 rounded-xl bg-ivory dark:bg-charcoal border border-silver/30 text-xs space-y-1"
                  >
                    <div className="flex items-center justify-between text-[10px] font-bold uppercase">
                      <span
                        className={
                          m.feedback_type === 'rejection'
                            ? 'text-rose-600'
                            : m.feedback_type === 'approval_win'
                            ? 'text-emerald-600'
                            : 'text-indigo-600'
                        }
                      >
                        {m.feedback_type.replace(/_/g, ' ')} {m.reason_tag ? `• ${m.reason_tag}` : ''}
                      </span>
                      <span className="text-neutral-400">{m.created_at?.slice(0, 10)}</span>
                    </div>
                    <p className="text-charcoal-light dark:text-silver">{m.lesson}</p>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Analytics Sync & Cadence Table */}
          <div className="flex flex-wrap items-center justify-between gap-4 bg-white dark:bg-charcoal-dark p-5 rounded-2xl border border-silver/30">
            <div>
              <h3 className="font-serif font-bold text-lg">Priya Nair — Weekly Static Cadence & GBP Schedule</h3>
              <p className="text-xs text-neutral-500">
                Tracked Posts: {overview?.analytics?.total_tracked_posts || 0} • Priority Signal: DM Sends & Saves (5x weight)
              </p>
            </div>
            <button
              onClick={handleSyncAnalytics}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-bold bg-charcoal text-ivory dark:bg-silver dark:text-charcoal"
            >
              <RefreshCw className="w-4 h-4" />
              <span>Sync Analytics & Optimize Cadence</span>
            </button>
          </div>

          <div className="bg-white dark:bg-charcoal-dark rounded-2xl border border-silver/30 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-ivory dark:bg-charcoal border-b border-silver/20 uppercase text-[10px] tracking-wider">
                <tr>
                  <th className="p-3.5">Channel / Format</th>
                  <th className="p-3.5">Day & Time (PT)</th>
                  <th className="p-3.5">Content Pillar</th>
                  <th className="p-3.5">Recommended Asset</th>
                  <th className="p-3.5">Visual Mode</th>
                  <th className="p-3.5">Rationale</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-silver/20">
                {(overview?.cadence || []).map((c) => (
                  <tr key={c.id}>
                    <td className="p-3.5 font-bold">{PLATFORM_LABELS[c.platform] || c.platform}</td>
                    <td className="p-3.5">
                      {c.day_of_week} @ {c.time_pt} PT
                    </td>
                    <td className="p-3.5">{c.pillar}</td>
                    <td className="p-3.5">{c.recommended_format}</td>
                    <td className="p-3.5">
                      {c.preferred_visual_mode === 'animated_avatar'
                        ? '2D Vector Avatar'
                        : c.preferred_visual_mode === 'real_photo'
                        ? 'Loki/Poki Photo'
                        : 'Hybrid'}
                    </td>
                    <td className="p-3.5 text-neutral-500">{c.rationale}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
