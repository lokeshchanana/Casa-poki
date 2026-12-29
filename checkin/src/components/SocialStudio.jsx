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
  Rss,
  Zap,
  Link2,
  Brain,
  FolderUp,
  Award,
  PawPrint,
  ChevronDown,
  ChevronUp,
  Lightbulb,
  Plus,
  Smile,
  Palette,
  Power,
  Download,
  Film,
} from 'lucide-react';

const PLATFORM_LABELS = {
  instagram_post: 'Instagram Feed (4:5)',
  instagram_carousel: 'Instagram Carousel (4:5)',
  instagram_story: 'Instagram Story (9:16)',
  market_infographic: 'IG Data Visual (4:5)',
  twitter: 'X / Twitter',
  threads: 'Threads',
  facebook: 'Facebook',
  gbp_post: 'Google Business Profile (4:3 Drive)',
};

const CATEGORY_BADGES = {
  market_update: { label: 'RSS Market Update', cls: 'bg-sky-50 text-sky-700 border-sky-200 dark:bg-sky-950/40 dark:text-sky-300 dark:border-sky-800' },
  ig_reminder_humor: { label: 'IG Humor Reminder', cls: 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/40 dark:text-amber-300 dark:border-amber-800' },
  ig_reminder_local: { label: 'Western WA Local', cls: 'bg-teal-50 text-teal-700 border-teal-200 dark:bg-teal-950/40 dark:text-teal-300 dark:border-teal-800' },
  custom: { label: 'Custom Brief', cls: 'bg-purple-50 text-purple-700 border-purple-200 dark:bg-purple-950/40 dark:text-purple-300 dark:border-purple-800' },
  idea: { label: 'Shared Idea', cls: 'bg-indigo-50 text-indigo-700 border-indigo-200 dark:bg-indigo-950/40 dark:text-indigo-300 dark:border-indigo-800' },
};

const SUBJECT_TAGS = [
  { id: 'loki_and_poki', label: 'Loki & Poki' },
  { id: 'poki', label: 'Poki' },
  { id: 'loki', label: 'Loki' },
  { id: 'neighborhood', label: 'Neighborhood' },
  { id: 'home', label: 'Home / Listing' },
];

const REJECT_REASONS = [
  { id: 'inaccurate_fact', label: 'Fact / Date issue' },
  { id: 'visual_layout', label: 'Visual layout' },
  { id: 'wrong_channel', label: 'Wrong channel' },
  { id: 'too_generic', label: 'Too generic' },
  { id: 'too_salesy', label: 'Too salesy' },
];

const mediaUrl = (path) => `/api/manager/social/media-file?path=${encodeURIComponent(path)}`;
const isUrl = (val) => typeof val === 'string' && /^https?:\/\//i.test(val.trim());

const buildTwitterIntentText = (post, editedCaption) => {
  const rawCaption = (editedCaption ?? post?.caption ?? '').trim();
  const tags = (post?.hashtags || '').trim();
  const firstTag = tags ? tags.split(/\s+/)[0] : '';
  let text = tags && firstTag && !rawCaption.includes(firstTag)
    ? `${rawCaption}\n\n${tags}`.trim()
    : rawCaption;
  if (text.length > 280) {
    text = rawCaption.slice(0, 280);
  }
  return text;
};

const buildTwitterIntentUrl = (post, editedCaption) =>
  `https://x.com/intent/post?text=${encodeURIComponent(buildTwitterIntentText(post, editedCaption))}`;

const formatAge = (iso) => {
  if (!iso) return '';
  try {
    const dt = new Date(iso);
    const hrs = Math.max(0, (Date.now() - dt.getTime()) / 3600000);
    if (hrs < 1) return `${Math.round(hrs * 60)}m ago`;
    if (hrs < 48) return `${Math.round(hrs)}h ago`;
    return `${Math.round(hrs / 24)}d ago`;
  } catch {
    return iso.slice(0, 10);
  }
};

export default function SocialStudio() {
  const [subTab, setSubTab] = useState('queue');
  const [overview, setOverview] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState(null);
  const [pipelineRunning, setPipelineRunning] = useState('');
  const [rssGathering, setRssGathering] = useState(false);
  const [includeP3, setIncludeP3] = useState(false);
  const [statusFilter, setStatusFilter] = useState('PENDING_APPROVAL');
  const [rssFilter, setRssFilter] = useState('ALL');
  const [photoFilter, setPhotoFilter] = useState('all');
  const [editingCaptions, setEditingCaptions] = useState({});
  const [slideIdx, setSlideIdx] = useState({});
  const [expandedCritic, setExpandedCritic] = useState({});
  const [rejectingId, setRejectingId] = useState(null);
  const [rejectReason, setRejectReason] = useState('too_generic');
  const [rejectNote, setRejectNote] = useState('');
  const [slotSuggestions, setSlotSuggestions] = useState({});
  const [toast, setToast] = useState(null);

  // Add RSS Feed form
  const [newFeed, setNewFeed] = useState({
    name: '',
    url: '',
    priority: 2,
    feed_category: 'real_estate_news',
    counties: 'WA State',
    max_age_hours: 168,
    max_items_per_poll: 3,
    requires_re_filter: true,
  });
  const [addingFeed, setAddingFeed] = useState(false);

  // Google Photos Shared Album Import + Upload tag
  const [albumUrl, setAlbumUrl] = useState('');
  const [albumTag, setAlbumTag] = useState('loki_and_poki');
  const [importingAlbum, setImportingAlbum] = useState(false);

  // Freeform Custom Topic Campaign
  const [customTopic, setCustomTopic] = useState('');

  // Manual Static Studio Generator form
  const [form, setForm] = useState({
    platform: 'instagram_post',
    archetype: '',
    visual_mode: 'animated_avatar',
    subject_preference: '',
    mood_preference: '',
    pillar: 'custom',
    kicker: 'WESTERN WASHINGTON',
    region: 'King, Pierce, Thurston & Snohomish, WA',
    title: 'What Western WA Buyers Should Check Before Touring',
    subheadline: 'Local Puget Sound perspective without national noise',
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
      showToast('Failed to load Social Studio v3 data', 'err');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchOverview();
  }, [fetchOverview]);

  const handleRunPipeline = async (mode, topicOverride = '') => {
    if (mode === 'custom' && !topicOverride.trim()) {
      showToast('Enter a custom topic or question first.', 'err');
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
        const count = data.posts_created?.length ?? 0;
        if (count === 0) {
          showToast(data.note || 'Editorial Council found no new items worth drafting right now.');
        } else {
          showToast(`Done! Fact-verified & staged ${count} post${count === 1 ? '' : 's'} in Approval Queue.`);
          if (mode === 'custom') setCustomTopic('');
          setSubTab('queue');
          setStatusFilter('PENDING_APPROVAL');
        }
        fetchOverview();
      } else {
        showToast(data.error || data.detail || 'Pipeline run failed', 'err');
      }
    } catch {
      showToast('Pipeline request timed out — refresh in a moment.', 'err');
    } finally {
      setPipelineRunning('');
    }
  };

  const handleGatherRss = async () => {
    setRssGathering(true);
    try {
      const res = await fetch(`/api/manager/social/rss/gather?include_p3=${includeP3}`, { method: 'POST' });
      const data = await res.json();
      if (data.ok) {
        showToast(
          `Polled ${data.feeds_ok}/${data.feeds_polled} WA RSS feeds: ${data.new_items_ingested} new vetted, ${data.stale_rejected} stale rejected.`
        );
        fetchOverview();
      } else {
        showToast(data.error || 'RSS gather failed', 'err');
      }
    } catch {
      showToast('RSS gather failed', 'err');
    } finally {
      setRssGathering(false);
    }
  };

  const handleToggleFeed = async (feed) => {
    setBusyId(feed.id);
    try {
      const res = await fetch(`/api/manager/social/rss/feeds/${feed.id}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ enabled: !feed.enabled }),
      });
      if (res.ok) {
        showToast(`${feed.enabled ? 'Paused' : 'Enabled'} ${feed.name}`);
        fetchOverview();
      }
    } finally {
      setBusyId(null);
    }
  };

  const handleAddFeed = async (e) => {
    e.preventDefault();
    if (!newFeed.name.trim() || !newFeed.url.trim()) {
      showToast('Provide both a source name and RSS URL.', 'err');
      return;
    }
    setAddingFeed(true);
    try {
      const counties = newFeed.counties.split(',').map((s) => s.trim()).filter(Boolean);
      const res = await fetch('/api/manager/social/rss/feeds', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...newFeed, counties: counties.length ? counties : ['WA State'] }),
      });
      const data = await res.json();
      if (res.ok && data.ok) {
        showToast(`Added RSS feed: ${data.feed.name}`);
        setNewFeed({
          name: '',
          url: '',
          priority: 2,
          feed_category: 'real_estate_news',
          counties: 'WA State',
          max_age_hours: 168,
          max_items_per_poll: 3,
          requires_re_filter: true,
        });
        fetchOverview();
      } else {
        showToast(data.detail || 'Could not add RSS feed', 'err');
      }
    } finally {
      setAddingFeed(false);
    }
  };

  const handleDeleteFeed = async (feedId, name) => {
    if (!window.confirm(`Remove RSS source "${name}"?`)) return;
    setBusyId(feedId);
    try {
      await fetch(`/api/manager/social/rss/feeds/${feedId}`, { method: 'DELETE' });
      showToast(`Removed ${name}`);
      fetchOverview();
    } finally {
      setBusyId(null);
    }
  };

  const handleDraftFromRss = async (item, platform, visualMode) => {
    setBusyId(`${item.id}_${platform}`);
    showToast(`Drafting & fact-checking ${platform === 'twitter' ? 'X tweet' : 'IG visual'} from ${item.source_name}...`);
    try {
      const res = await fetch(`/api/manager/social/rss/items/${item.id}/draft`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ platform, visual_mode: visualMode, use_agy: true }),
      });
      const data = await res.json();
      if (res.ok && data.ok) {
        showToast('Fact-verified draft staged in Approval Queue!');
        setSubTab('queue');
        setStatusFilter('PENDING_APPROVAL');
        fetchOverview();
      } else {
        showToast(data.detail || data.reason || 'Blocked by Audrey Fact-Check Gate', 'err');
      }
    } finally {
      setBusyId(null);
    }
  };

  const handleSuggestSlot = async (post) => {
    setBusyId(post.id);
    try {
      const res = await fetch(`/api/manager/social/posts/${post.id}/suggest-slot`, {
        method: 'POST',
      });
      const data = await res.json();
      if (data.ok) {
        setSlotSuggestions((prev) => ({ ...prev, [post.id]: data }));
      } else {
        showToast(data.detail || data.error || 'Could not compute cadence slot', 'err');
      }
    } catch {
      showToast('Failed to reach cadence agent', 'err');
    } finally {
      setBusyId(null);
    }
  };

  const handleApprove = async (post, overrideScheduledFor = null) => {
    setBusyId(post.id);
    try {
      const edited = editingCaptions[post.id];
      const res = await fetch(`/api/manager/social/posts/${post.id}/approve`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          scheduled_for: overrideScheduledFor || post.scheduled_for,
          edited_caption: edited !== undefined ? edited : null,
        }),
      });
      const data = await res.json();
      if (data.ok) {
        setSlotSuggestions((prev) => {
          const next = { ...prev };
          delete next[post.id];
          return next;
        });
        if (data.dispatched_to === 'gdrive_gbp') {
          showToast('GBP post exported to Google Drive ("GBP posts by Agents") for Gemini Web!');
        } else if (data.dispatched_to === 'postiz') {
          showToast('Approved & scheduled in Postiz!');
        } else if (data.dispatched_to === 'x_web_intent_immediate') {
          showToast('Tweet approved & opened in X compose!');
        } else {
          showToast(data.note || 'Approved locally!');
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
    const note = window.prompt('What should Maya & Leo change? (Post will regenerate & re-verify right away)');
    if (!note) return;
    setBusyId(postId);
    showToast('Revising with Maya, Audrey & Leo... ~15–35s.');
    try {
      const res = await fetch(`/api/manager/social/posts/${postId}/revise`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ revision_notes: note }),
      });
      const data = await res.json();
      if (res.ok && data.ok) {
        showToast('Revised & re-verified post ready in Approval Queue!');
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
      showToast('Paste a link or write a quick idea note first.', 'err');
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
        body: JSON.stringify({ reason_tag: rejectReason, note: rejectNote.trim() }),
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
        showToast(subjectTag ? `Tagged photo: ${subjectTag.replace(/_/g, ' ')}` : `Marked ${status}`);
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
        showToast(`Synced ${data.imported_count || 0} photos (${data.new_downloads || 0} new)!`);
        setAlbumUrl('');
        fetchOverview();
      } else {
        showToast(data.error || 'Could not import shared album.', 'err');
      }
    } catch {
      showToast('Album import failed', 'err');
    } finally {
      setImportingAlbum(false);
    }
  };

  const handleSyncSavedAlbum = async (albumId) => {
    setBusyId(albumId);
    try {
      const res = await fetch(`/api/manager/social/google-photos/sync-album/${albumId}`, { method: 'POST' });
      const data = await res.json();
      if (data.ok) {
        showToast(`Synced album: ${data.imported_count} total (${data.new_downloads || 0} new photos).`);
        fetchOverview();
      } else {
        showToast(data.error || 'Album sync failed', 'err');
      }
    } finally {
      setBusyId(null);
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
        showToast('Bespoke static visual rendered & queued for review!');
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
    const res = await fetch(`/api/manager/social/assets/upload?subject_tag=${encodeURIComponent(albumTag)}`, {
      method: 'POST',
      body: fd,
    });
    const data = await res.json();
    if (data.ok) {
      showToast(`Uploaded ${data.asset.title}`);
      fetchOverview();
    } else {
      showToast(data.detail || 'Upload failed', 'err');
    }
  };

  const handleSyncAnalytics = async () => {
    setLoading(true);
    try {
      await fetch('/api/manager/social/analytics/sync', { method: 'POST' });
      showToast('Analytics synced & v3 cadence updated!');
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
  const stickers = assets.filter((a) => a.asset_type === 'sticker' && a.approval_status !== 'REJECTED');
  const allPhotos = assets.filter((a) => a.asset_type === 'photo');
  const generatedArt = assets.filter((a) => a.asset_type === 'generated');
  const photos = allPhotos.filter((p) => (photoFilter === 'all' ? true : (p.subject_tag || 'loki') === photoFilter));
  const rssFeeds = overview?.rss_feeds || [];
  const rssItems = overview?.rss_items || [];
  const filteredRssItems = rssItems.filter((it) => (rssFilter === 'ALL' ? true : it.vetting_status === rssFilter));
  const savedAlbums = overview?.saved_albums || [];
  const feedbackMemory = overview?.feedback_memory || [];
  const ideas = overview?.ideas || [];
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

      {/* Header + Quick Actions */}
      <div className="bg-white dark:bg-charcoal-dark p-5 rounded-2xl border border-silver/30 dark:border-silver/20 border-l-4 border-l-emerald-600 space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <p className="text-[10px] font-bold uppercase tracking-[0.2em] text-neutral-500 dark:text-silver-dark">
                Social Studio v{overview?.version || '3.0'} • Vetted WA RSS & Editorial Council
              </p>
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800">
                <ShieldCheck className="w-3 h-3" /> Fact-Check Gate ON
              </span>
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-ivory dark:bg-charcoal border border-silver/40 text-charcoal dark:text-silver">
                <CalendarClock className="w-3 h-3" /> IG 7d: {overview?.ig_posts_last_7d ?? 0} / {overview?.ig_weekly_target || '2–3'}
              </span>
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-ivory dark:bg-charcoal border border-silver/40 text-charcoal dark:text-silver">
                <VolumeX className="w-3 h-3" /> Static Only
              </span>
            </div>
            <h2 className="text-2xl font-serif font-bold text-charcoal dark:text-silver mt-1">
              Social Media Studio &amp; Approval Queue
            </h2>
            <p className="text-xs text-neutral-600 dark:text-silver-dark mt-1">
              Devon (WA RSS Gatherer) • Team Council (IG vs X &amp; Text vs Image) • Maya (Copy) • Audrey (Hard Fact-Check) • Nadia (12 Avatars + Loki/Poki) • Leo (Bespoke Art) • Priya (Cadence)
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              disabled={Boolean(pipelineRunning)}
              onClick={() => handleRunPipeline('rss_cycle')}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold bg-emerald-600 hover:bg-emerald-700 text-white disabled:opacity-50 shadow-sm"
            >
              <Zap className={`w-3.5 h-3.5 ${pipelineRunning === 'rss_cycle' ? 'animate-pulse' : ''}`} />
              <span>{pipelineRunning === 'rss_cycle' ? 'Gathering & Deciding...' : 'Run RSS Editorial Council'}</span>
            </button>
            <button
              disabled={Boolean(pipelineRunning)}
              onClick={() => handleRunPipeline('ig_reminder')}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-bold border border-charcoal/25 dark:border-silver/25 hover:bg-neutral-100 dark:hover:bg-charcoal disabled:opacity-50"
              title="Draft a sparse Instagram humor or Western WA local update engagement post"
            >
              <Smile className="w-3.5 h-3.5" />
              <span>{pipelineRunning === 'ig_reminder' ? 'Crafting...' : 'IG Humor / Local'}</span>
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
          <div className="flex flex-wrap items-center gap-2 px-3.5 py-2.5 rounded-xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800/60 text-xs text-amber-900 dark:text-amber-200">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>
              <strong>Postiz API Check:</strong> Connect your social accounts inside Postiz and ensure{' '}
              <code>POSTIZ_API_KEY</code> is set in <code>/tank/agents/.env</code>.
            </span>
          </div>
        )}
      </div>

      {/* Sub-Navigation */}
      <div className="flex flex-wrap gap-2">
        {[
          { id: 'queue', label: `Approval Queue (${pendingCount})`, icon: ShieldCheck },
          { id: 'rss', label: `WA RSS Feeds & Articles (${rssFeeds.length} / ${rssItems.length})`, icon: Rss },
          { id: 'ideas', label: `Share Ideas (${ideas.length})`, icon: Lightbulb },
          { id: 'create', label: 'Custom Brief & Studio', icon: Sparkles },
          { id: 'media', label: `Avatars, Stickers & Photos (${avatars.length} / ${stickers.length} / ${allPhotos.length})`, icon: ImageIcon },
          { id: 'cadence', label: `Cadence & Memory (${feedbackMemory.length})`, icon: BarChart3 },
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

      {/* TAB 1: APPROVAL QUEUE */}
      {subTab === 'queue' && (
        <div className="space-y-4">
          <div className="flex flex-wrap gap-2">
            {['PENDING_APPROVAL', 'SCHEDULED_POSTIZ', 'EXPORTED_GDRIVE_GBP', 'APPROVED', 'REVISION_REQUESTED', 'REJECTED', 'ALL'].map((st) => (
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
                Click <strong>Run RSS Editorial Council</strong> to gather vetted WA real estate RSS feeds and draft fact-checked posts, or click <strong>IG Humor / Local</strong>.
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
                const factCheck = post.fact_check || critic.fact_check || {};
                const criticScore = Number(post.critic_score || critic.overall_score || 0);
                const sources = post.sources || [];
                const isGbp = post.platform === 'gbp_post' || post.archetype === 'gbp_post';
                const isTwitter = post.platform === 'twitter' || post.platform === 'x';
                const twitterCharCount = isTwitter ? buildTwitterIntentText(post, editingCaptions[post.id]).length : 0;
                const twitterIntentUrl = isTwitter ? buildTwitterIntentUrl(post, editingCaptions[post.id]) : '';
                const postToXBtn = isTwitter ? (
                  <a
                    href={twitterIntentUrl}
                    target="_blank"
                    rel="noreferrer"
                    onClick={() =>
                      showToast(
                        media.length > 0
                          ? 'Opened X compose window! (Attach downloaded image manually if needed.)'
                          : 'Opened X compose window — ready to click Post!'
                      )
                    }
                    title="Open X / Twitter with this tweet pre-filled (no API needed)"
                    className="inline-flex items-center justify-center gap-1.5 px-3.5 py-2.5 rounded-xl text-xs font-bold bg-neutral-900 hover:bg-neutral-800 dark:bg-ivory dark:hover:bg-white text-white dark:text-charcoal border border-neutral-800 dark:border-ivory"
                  >
                    <Send className="w-3.5 h-3.5" />
                    <span>Post to X</span>
                    <ExternalLink className="w-3 h-3 opacity-75" />
                  </a>
                ) : null;
                const showCriticDetail = Boolean(expandedCritic[post.id]);
                const catMeta = CATEGORY_BADGES[post.post_category] || CATEGORY_BADGES.market_update;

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
                        <span className={`text-[10px] font-bold px-2 py-0.5 rounded border ${catMeta.cls}`}>
                          {catMeta.label}
                        </span>
                        {post.visual_style ? (
                          <span className="inline-flex items-center gap-1 text-[10px] font-bold px-2 py-0.5 rounded bg-neutral-100 dark:bg-charcoal text-neutral-700 dark:text-silver border border-silver/30">
                            <Palette className="w-2.5 h-2.5" /> {post.visual_style.replace(/_/g, ' ')}
                          </span>
                        ) : post.visual_mode === 'text_only' ? (
                          <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-neutral-100 dark:bg-charcoal text-neutral-600 border border-silver/30">
                            Text-Only
                          </span>
                        ) : null}
                        {factCheck.verified && post.post_category === 'market_update' && (
                          <span className="inline-flex items-center gap-1 text-[10px] font-bold px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800">
                            <ShieldCheck className="w-3 h-3" /> Facts Verified
                          </span>
                        )}
                        {criticScore > 0 && (
                          <button
                            onClick={() => setExpandedCritic((prev) => ({ ...prev, [post.id]: !prev[post.id] }))}
                            className={`inline-flex items-center gap-1 text-[10px] font-bold px-2 py-0.5 rounded-full border ${
                              criticScore >= 8.0
                                ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300'
                                : 'bg-amber-50 text-amber-700 border-amber-200'
                            }`}
                          >
                            <Award className="w-3 h-3" />
                            <span>{criticScore.toFixed(1)}/10</span>
                            {showCriticDetail ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
                          </button>
                        )}
                      </div>
                      <span
                        className={`text-[10px] font-bold px-2.5 py-1 rounded-full ${
                          post.status === 'PENDING_APPROVAL'
                            ? 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300'
                            : post.status === 'SCHEDULED_POSTIZ' || post.status === 'APPROVED' || post.status === 'EXPORTED_GDRIVE_GBP'
                            ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300'
                            : 'bg-neutral-200 text-neutral-700 dark:bg-neutral-800 dark:text-neutral-300'
                        }`}
                      >
                        {post.status.replace(/_/g, ' ')}
                      </span>
                    </div>

                    {/* Expandable Audrey Fact-Check & Critic Panel */}
                    {showCriticDetail && (
                      <div className="px-4 py-3 bg-neutral-50 dark:bg-charcoal border-b border-silver/20 text-[11px] space-y-2">
                        {factCheck.notes && (
                          <p className="text-emerald-800 dark:text-emerald-300 font-semibold">
                            Audrey Fact-Check ({factCheck.checked_by || 'verified'}): {factCheck.notes}
                          </p>
                        )}
                        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                          {Object.entries(critic.axes || {}).map(([axis, val]) => (
                            <div key={axis} className="p-2 rounded-lg bg-white dark:bg-charcoal-dark border border-silver/25 text-center">
                              <div className="text-[9px] uppercase tracking-wider text-neutral-500">{axis.replace(/_/g, ' ')}</div>
                              <div className="font-bold text-charcoal dark:text-silver">{val}/10</div>
                            </div>
                          ))}
                        </div>
                        {(critic.feedback || []).length > 0 && (
                          <p className="text-neutral-600 dark:text-silver-dark">
                            <strong>Notes:</strong> {critic.feedback.join(' • ')}
                          </p>
                        )}
                      </div>
                    )}

                    {/* Visual Preview */}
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

                    {/* Post Body */}
                    <div className="p-4 space-y-3 flex-1">
                      <h3 className="font-serif font-bold text-base text-charcoal dark:text-silver">{post.title}</h3>
                      {post.editorial_rationale && (
                        <p className="text-[11px] px-3 py-2 rounded-lg bg-ivory dark:bg-charcoal border border-silver/25 text-neutral-600 dark:text-silver-dark">
                          <strong>Team Decision:</strong> {post.editorial_rationale}
                        </p>
                      )}
                      <textarea
                        rows={post.platform === 'twitter' ? 4 : 5}
                        value={editingCaptions[post.id] ?? post.caption}
                        onChange={(e) => setEditingCaptions((prev) => ({ ...prev, [post.id]: e.target.value }))}
                        className="w-full text-xs p-3 rounded-xl bg-ivory dark:bg-charcoal border border-silver/30 text-charcoal-light dark:text-silver focus:outline-none focus:border-charcoal"
                      />
                      {isTwitter && (
                        <div className="flex items-center justify-between text-[10px] text-neutral-500">
                          <span>1-click X compose pre-fills caption + hashtags</span>
                          <span className={twitterCharCount > 280 ? 'text-rose-600 font-bold' : 'font-semibold'}>
                            {twitterCharCount}/280 chars
                          </span>
                        </div>
                      )}
                      {post.hashtags && (
                        <p className="text-[11px] font-semibold text-indigo-700 dark:text-indigo-300">{post.hashtags}</p>
                      )}

                      {sources.length > 0 && (
                        <div className="flex flex-wrap items-center gap-1.5 text-[10px]">
                          <span className="font-bold uppercase tracking-wider text-neutral-500">Vetted Sources:</span>
                          {sources.slice(0, 4).map((src, i) =>
                            isUrl(src) ? (
                              <a
                                key={i}
                                href={src}
                                target="_blank"
                                rel="noreferrer"
                                className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-ivory dark:bg-charcoal border border-silver/30 text-indigo-700 dark:text-indigo-300 hover:underline max-w-[220px] truncate"
                              >
                                <Link2 className="w-2.5 h-2.5 shrink-0" />
                                <span className="truncate">{src.replace(/^https?:\/\/(www\.)?/i, '').split('/')[0]}</span>
                              </a>
                            ) : (
                              <span key={i} className="px-2 py-0.5 rounded bg-ivory dark:bg-charcoal border border-silver/30">
                                {String(src).slice(0, 45)}
                              </span>
                            )
                          )}
                        </div>
                      )}

                      {post.gdrive_export_url && (
                        <a
                          href={post.gdrive_export_url}
                          target="_blank"
                          rel="noreferrer"
                          className="flex items-center justify-between gap-2 px-3 py-2 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 text-xs font-bold text-emerald-800 dark:text-emerald-300 hover:underline"
                        >
                          <span className="inline-flex items-center gap-1.5">
                            <FolderUp className="w-4 h-4" />
                            <span>Ready in Google Drive (&quot;GBP posts by Agents&quot;)</span>
                          </span>
                          <ExternalLink className="w-3.5 h-3.5 shrink-0" />
                        </a>
                      )}

                      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-neutral-500">
                        <span className="inline-flex items-center gap-1">
                          <CalendarClock className="w-3.5 h-3.5" />
                          {isTwitter ? 'Immediate on Approval (not scheduled)' : `Target: ${post.scheduled_for || 'Next Optimal Slot'}`}
                        </span>
                        {comp.passed !== false ? (
                          <span className="inline-flex items-center gap-1 text-emerald-600 dark:text-emerald-400 font-semibold">
                            <ShieldCheck className="w-3.5 h-3.5" /> Compliance &amp; Channel Rules OK
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-amber-600 font-semibold">
                            <AlertTriangle className="w-3.5 h-3.5" /> {(comp.issues || []).join('; ')}
                          </span>
                        )}
                      </div>

                      {rejectingId === post.id && (
                        <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/30 border border-rose-200 dark:border-rose-900 space-y-2.5">
                          <p className="text-[11px] font-bold text-rose-800 dark:text-rose-200">
                            Why reject? (Saves directly to Team Feedback Memory)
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
                                    : 'bg-white dark:bg-charcoal-dark text-rose-700 dark:text-rose-300 border-rose-200'
                                }`}
                              >
                                {r.label}
                              </button>
                            ))}
                          </div>
                          <input
                            value={rejectNote}
                            onChange={(e) => setRejectNote(e.target.value)}
                            placeholder="Optional 1-line note..."
                            className="w-full text-xs p-2 rounded-lg bg-white dark:bg-charcoal border border-rose-200"
                          />
                          <div className="flex gap-2">
                            <button
                              disabled={busyId === post.id}
                              onClick={() => handleConfirmReject(post.id)}
                              className="px-3 py-1.5 rounded-lg text-xs font-bold bg-rose-600 text-white"
                            >
                              Confirm Reject &amp; Teach Team
                            </button>
                            <button onClick={() => setRejectingId(null)} className="px-3 py-1.5 rounded-lg text-xs font-bold border border-silver/40">
                              Cancel
                            </button>
                          </div>
                        </div>
                      )}
                    </div>

                    {/* Suggested Cadence Slot Banner */}
                    {post.status === 'PENDING_APPROVAL' && slotSuggestions[post.id] && (
                      <div className="mx-4 mb-2 p-3 rounded-xl bg-sky-50 dark:bg-sky-950/30 border border-sky-200 dark:border-sky-800 space-y-2">
                        <div className="flex items-start justify-between gap-2">
                          <div>
                            <p className="text-[11px] font-bold uppercase tracking-wider text-sky-700 dark:text-sky-300 flex items-center gap-1.5">
                              <CalendarClock className="w-3.5 h-3.5" />
                              Priya Nair Suggests: {slotSuggestions[post.id].display_time}
                            </p>
                            <p className="text-[11px] text-neutral-600 dark:text-neutral-300 mt-0.5">
                              {slotSuggestions[post.id].rationale}
                            </p>
                          </div>
                        </div>
                        <div className="flex flex-wrap gap-2">
                          <button
                            disabled={busyId === post.id}
                            onClick={() => handleApprove(post, slotSuggestions[post.id].suggested_for)}
                            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold bg-sky-600 hover:bg-sky-700 text-white disabled:opacity-50"
                          >
                            <CheckCircle2 className="w-3.5 h-3.5" />
                            <span>Schedule at Suggested Time</span>
                          </button>
                          <button
                            onClick={() =>
                              setSlotSuggestions((prev) => {
                                const next = { ...prev };
                                delete next[post.id];
                                return next;
                              })
                            }
                            className="px-3 py-1.5 rounded-lg text-xs font-bold border border-silver/40 hover:bg-neutral-100 dark:hover:bg-charcoal"
                          >
                            Keep Pending
                          </button>
                        </div>
                      </div>
                    )}

                    {/* Footer Buttons */}
                    <div className="p-4 border-t border-silver/20 flex flex-wrap gap-2">
                      {post.status === 'PENDING_APPROVAL' ? (
                        <>
                          {isTwitter ? (
                            <button
                              disabled={busyId === post.id}
                              onClick={() => {
                                window.open(twitterIntentUrl, '_blank', 'noopener,noreferrer');
                                handleApprove(post);
                              }}
                              title="Opens X compose with this tweet pre-filled and marks it Approved immediately"
                              className="flex-1 inline-flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-xl text-xs font-bold bg-neutral-900 hover:bg-neutral-800 dark:bg-ivory dark:hover:bg-white text-white dark:text-charcoal disabled:opacity-50"
                            >
                              <Send className="w-4 h-4" />
                              <span>Approve &amp; Post to X</span>
                              <ExternalLink className="w-3.5 h-3.5 opacity-75" />
                            </button>
                          ) : (
                            <button
                              disabled={busyId === post.id}
                              onClick={() => handleApprove(post)}
                              className="flex-1 inline-flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-xl text-xs font-bold bg-emerald-600 hover:bg-emerald-700 text-white disabled:opacity-50"
                            >
                              {isGbp ? <FolderUp className="w-4 h-4" /> : <CheckCircle2 className="w-4 h-4" />}
                              <span>{isGbp ? 'Approve & Export GBP' : 'Approve & Schedule'}</span>
                            </button>
                          )}
                          {!isGbp && !isTwitter && (
                            <button
                              disabled={busyId === post.id}
                              onClick={() => handleSuggestSlot(post)}
                              title="Ask Priya Nair (Cadence Agent) for the next open future posting slot"
                              className="inline-flex items-center gap-1.5 px-3 py-2.5 rounded-xl text-xs font-bold border border-sky-300 dark:border-sky-700 text-sky-700 dark:text-sky-300 hover:bg-sky-50 dark:hover:bg-sky-950/30 disabled:opacity-50"
                            >
                              <CalendarClock className="w-3.5 h-3.5" />
                              <span>Suggest Time</span>
                            </button>
                          )}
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
                              setRejectReason('inaccurate_fact');
                              setRejectNote('');
                            }}
                            className="inline-flex items-center gap-1.5 px-3 py-2.5 rounded-xl text-xs font-bold text-rose-600 border border-rose-200 hover:bg-rose-50"
                          >
                            <XCircle className="w-3.5 h-3.5" />
                            <span>Reject</span>
                          </button>
                        </>
                      ) : (
                        <>
                          {postToXBtn}
                          {isGbp && !post.gdrive_export_url && (
                            <button
                              disabled={busyId === post.id}
                              onClick={() => handleExportGbp(post.id)}
                              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-bold bg-emerald-600 text-white"
                            >
                              <FolderUp className="w-3.5 h-3.5" />
                              <span>Export GBP</span>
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

      {/* TAB 2: VETTED WA RSS FEEDS & INGESTED ARTICLES */}
      {subTab === 'rss' && (
        <div className="space-y-6">
          {/* Controls Header */}
          <div className="bg-white dark:bg-charcoal-dark p-5 rounded-2xl border border-silver/30 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div>
              <h3 className="font-serif font-bold text-lg text-charcoal dark:text-silver flex items-center gap-2">
                <Rss className="w-5 h-5 text-emerald-600" />
                <span>Devon Brooks — Prioritized WA Real Estate RSS Gatherer</span>
              </h3>
              <p className="text-xs text-neutral-500 mt-0.5">
                Sole source of market updates (WA State, King, Pierce, Thurston &amp; Snohomish + Daily Mortgage Rates). Priority 1 &amp; 2 poll first; P3 overflows only when needed. Undated or expired articles are automatically rejected.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-3 shrink-0">
              <label className="inline-flex items-center gap-1.5 text-xs font-semibold text-neutral-600 dark:text-silver-dark">
                <input type="checkbox" checked={includeP3} onChange={(e) => setIncludeP3(e.target.checked)} />
                <span>Include P3 Overflow</span>
              </label>
              <button
                disabled={rssGathering}
                onClick={handleGatherRss}
                className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl text-xs font-bold bg-charcoal text-ivory dark:bg-silver dark:text-charcoal disabled:opacity-50"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${rssGathering ? 'animate-spin' : ''}`} />
                <span>{rssGathering ? 'Polling Feeds...' : 'Gather Fresh RSS Now'}</span>
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Ingested & Vetted RSS Articles */}
            <div className="bg-white dark:bg-charcoal-dark p-5 rounded-2xl border border-silver/30 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h4 className="font-serif font-bold text-base">Ingested Articles ({filteredRssItems.length})</h4>
                <div className="flex flex-wrap gap-1">
                  {['ALL', 'VETTED', 'USED', 'SKIPPED'].map((f) => (
                    <button
                      key={f}
                      onClick={() => setRssFilter(f)}
                      className={`px-2 py-1 rounded text-[10px] font-bold border ${
                        rssFilter === f
                          ? 'bg-charcoal text-ivory dark:bg-silver dark:text-charcoal border-transparent'
                          : 'bg-ivory dark:bg-charcoal text-neutral-500 border-silver/30'
                      }`}
                    >
                      {f}
                    </button>
                  ))}
                </div>
              </div>

              <div className="space-y-3 max-h-[38rem] overflow-y-auto pr-1">
                {filteredRssItems.length === 0 ? (
                  <p className="text-xs text-neutral-400 italic py-4 text-center">
                    No ingested RSS articles yet — click &quot;Gather Fresh RSS Now&quot; above.
                  </p>
                ) : (
                  filteredRssItems.map((it) => (
                    <div key={it.id} className="p-3.5 rounded-xl bg-ivory dark:bg-charcoal border border-silver/30 space-y-2">
                      <div className="flex flex-wrap items-center justify-between gap-1 text-[10px] font-bold">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300">
                            P{it.priority}
                          </span>
                          <span className="text-charcoal dark:text-silver">{it.source_name}</span>
                          <span className="text-neutral-500">• {formatAge(it.published_at)}</span>
                        </div>
                        <span
                          className={`px-1.5 py-0.5 rounded uppercase ${
                            it.vetting_status === 'VETTED'
                              ? 'bg-sky-100 text-sky-800'
                              : it.vetting_status === 'USED'
                              ? 'bg-emerald-100 text-emerald-800'
                              : 'bg-neutral-200 text-neutral-600'
                          }`}
                        >
                          {it.vetting_status}
                        </span>
                      </div>

                      <a
                        href={it.url}
                        target="_blank"
                        rel="noreferrer"
                        className="block font-serif font-bold text-sm text-charcoal dark:text-silver hover:underline"
                      >
                        {it.title}
                      </a>

                      <div className="flex flex-wrap items-center gap-1.5 text-[10px]">
                        {(it.counties || []).map((c) => (
                          <span key={c} className="px-2 py-0.5 rounded-full bg-white dark:bg-charcoal-dark border border-silver/30 font-semibold">
                            {c}
                          </span>
                        ))}
                        <span className="px-2 py-0.5 rounded-full bg-white dark:bg-charcoal-dark border border-silver/30 text-neutral-500">
                          {it.content_completeness} • Score {Number(it.relevance_score || 0).toFixed(1)}
                        </span>
                      </div>

                      {it.editorial_decision?.rationale && (
                        <p className="text-[11px] text-neutral-600 dark:text-silver-dark">
                          <strong>Council:</strong> {it.editorial_decision.rationale}
                        </p>
                      )}

                      <div className="flex flex-wrap gap-1.5 pt-1">
                        <button
                          disabled={Boolean(busyId)}
                          onClick={() => handleDraftFromRss(it, 'twitter', 'text_only')}
                          className="px-2.5 py-1 rounded-lg text-[11px] font-bold bg-charcoal text-ivory dark:bg-silver dark:text-charcoal disabled:opacity-50"
                        >
                          {busyId === `${it.id}_twitter` ? 'Drafting...' : 'Draft X Tweet'}
                        </button>
                        <button
                          disabled={Boolean(busyId)}
                          onClick={() => handleDraftFromRss(it, 'instagram_post', 'bespoke_html')}
                          className="px-2.5 py-1 rounded-lg text-[11px] font-bold border border-emerald-600 text-emerald-700 dark:text-emerald-300 disabled:opacity-50"
                        >
                          {busyId === `${it.id}_instagram_post` ? 'Drafting...' : 'Draft IG Visual'}
                        </button>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>

            {/* Prioritized RSS Feed Registry + Add Feed */}
            <div className="space-y-4">
              <div className="bg-white dark:bg-charcoal-dark p-5 rounded-2xl border border-silver/30 space-y-3">
                <h4 className="font-serif font-bold text-base">
                  Prioritized WA RSS Registry ({rssFeeds.filter((f) => f.enabled).length} Active / {rssFeeds.length} Total)
                </h4>
                <div className="space-y-2 max-h-[26rem] overflow-y-auto pr-1">
                  {rssFeeds.map((f) => (
                    <div
                      key={f.id}
                      className={`p-3 rounded-xl border flex items-center justify-between gap-2 text-xs ${
                        f.enabled
                          ? 'bg-ivory dark:bg-charcoal border-silver/30'
                          : 'bg-neutral-100/60 dark:bg-charcoal/40 border-silver/20 opacity-60'
                      }`}
                    >
                      <div className="min-w-0 space-y-0.5">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span
                            className={`px-1.5 py-0.5 rounded text-[10px] font-bold ${
                              f.priority === 1
                                ? 'bg-emerald-600 text-white'
                                : f.priority === 2
                                ? 'bg-sky-600 text-white'
                                : 'bg-neutral-500 text-white'
                            }`}
                          >
                            P{f.priority}
                          </span>
                          <span className="font-bold truncate">{f.name}</span>
                          <span className="text-[10px] px-1.5 py-0.5 rounded bg-white dark:bg-charcoal-dark border border-silver/30">
                            {f.max_age_hours <= 48 ? `${f.max_age_hours}h TTL` : `${Math.round(f.max_age_hours / 24)}d TTL`}
                          </span>
                        </div>
                        <p className="text-[10px] text-neutral-500 truncate">
                          {(f.counties || []).join(', ')} • {f.feed_category.replace(/_/g, ' ')} •{' '}
                          {f.last_status ? `${f.last_status} (${formatAge(f.last_fetched_at)})` : 'Not polled yet'}
                        </p>
                      </div>
                      <div className="flex items-center gap-1 shrink-0">
                        <button
                          disabled={busyId === f.id}
                          onClick={() => handleToggleFeed(f)}
                          className={`p-1.5 rounded-lg border ${
                            f.enabled ? 'text-emerald-600 border-emerald-200' : 'text-neutral-400 border-silver/30'
                          }`}
                          title={f.enabled ? 'Disable feed' : 'Enable feed'}
                        >
                          <Power className="w-3.5 h-3.5" />
                        </button>
                        <button
                          disabled={busyId === f.id}
                          onClick={() => handleDeleteFeed(f.id, f.name)}
                          className="p-1.5 rounded-lg text-rose-500 hover:bg-rose-50"
                          title="Delete feed"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Add New RSS Feed */}
              <form onSubmit={handleAddFeed} className="bg-white dark:bg-charcoal-dark p-4 rounded-2xl border border-silver/30 space-y-2.5">
                <h4 className="font-serif font-bold text-sm flex items-center gap-1.5">
                  <Plus className="w-4 h-4" /> Add Verified RSS Source
                </h4>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                  <input
                    value={newFeed.name}
                    onChange={(e) => setNewFeed({ ...newFeed, name: e.target.value })}
                    placeholder="Source Name (e.g., Thurston Planning)"
                    className="text-xs p-2 rounded-lg bg-ivory dark:bg-charcoal border border-silver/30"
                  />
                  <input
                    value={newFeed.url}
                    onChange={(e) => setNewFeed({ ...newFeed, url: e.target.value })}
                    placeholder="https://example.org/feed/"
                    className="text-xs p-2 rounded-lg bg-ivory dark:bg-charcoal border border-silver/30"
                  />
                </div>
                <div className="grid grid-cols-3 gap-2">
                  <select
                    value={newFeed.priority}
                    onChange={(e) => setNewFeed({ ...newFeed, priority: Number(e.target.value) })}
                    className="text-xs p-2 rounded-lg bg-ivory dark:bg-charcoal border border-silver/30"
                  >
                    <option value={1}>Priority 1 (Core)</option>
                    <option value={2}>Priority 2 (County)</option>
                    <option value={3}>Priority 3 (Overflow)</option>
                  </select>
                  <input
                    value={newFeed.counties}
                    onChange={(e) => setNewFeed({ ...newFeed, counties: e.target.value })}
                    placeholder="King, Pierce..."
                    className="text-xs p-2 rounded-lg bg-ivory dark:bg-charcoal border border-silver/30"
                  />
                  <input
                    type="number"
                    value={newFeed.max_age_hours}
                    onChange={(e) => setNewFeed({ ...newFeed, max_age_hours: Number(e.target.value) })}
                    placeholder="TTL hrs"
                    className="text-xs p-2 rounded-lg bg-ivory dark:bg-charcoal border border-silver/30"
                  />
                </div>
                <button
                  type="submit"
                  disabled={addingFeed}
                  className="w-full py-2 rounded-xl text-xs font-bold bg-charcoal text-ivory dark:bg-silver dark:text-charcoal"
                >
                  {addingFeed ? 'Adding...' : 'Add RSS Feed to Registry'}
                </button>
              </form>
            </div>
          </div>
        </div>
      )}

      {/* TAB 3: SHARE IDEAS INBOX */}
      {subTab === 'ideas' && (
        <div className="space-y-6">
          <div className="rounded-2xl border border-silver/30 bg-white dark:bg-charcoal-dark p-5 space-y-4">
            <div>
              <h2 className="font-serif text-xl font-bold text-charcoal dark:text-ivory">Share a Reel, Link, or Content Idea</h2>
              <p className="text-xs text-neutral-600 dark:text-silver-dark mt-1">
                Drop any link, local observation, or humor idea. The team will evaluate channel fit (X vs. IG) and propose a Western WA angle.
              </p>
            </div>
            <form onSubmit={handleSubmitIdea} className="space-y-3">
              <input
                type="url"
                value={ideaUrl}
                onChange={(e) => setIdeaUrl(e.target.value)}
                placeholder="Paste URL (optional)..."
                className="w-full px-3.5 py-2.5 rounded-xl border border-silver/40 bg-ivory dark:bg-charcoal text-sm"
              />
              <textarea
                rows={2}
                value={ideaNotes}
                onChange={(e) => setIdeaNotes(e.target.value)}
                placeholder="What's the gist? (e.g., 'Funny post about Poki approving the backyard before the kitchen')"
                className="w-full px-3.5 py-2.5 rounded-xl border border-silver/40 bg-ivory dark:bg-charcoal text-sm"
              />
              <button
                type="submit"
                disabled={ideaSubmitting}
                className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white text-xs font-bold disabled:opacity-50"
              >
                <Lightbulb className="w-4 h-4" />
                <span>{ideaSubmitting ? 'Evaluating...' : 'Evaluate Idea with Team'}</span>
              </button>
            </form>
          </div>

          <div className="space-y-3">
            {ideas.map((idea) => (
              <div key={idea.id} className="rounded-2xl border border-silver/30 bg-white dark:bg-charcoal-dark p-4 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-emerald-100 text-emerald-800">
                      {idea.verdict} • {idea.score}/10
                    </span>
                    <span className="px-2.5 py-0.5 rounded-full bg-neutral-100 dark:bg-charcoal text-[11px] font-semibold">
                      {PLATFORM_LABELS[idea.recommended_platform] || idea.recommended_platform}
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    {idea.verdict !== 'SKIP' && idea.status !== 'DRAFTED' && (
                      <button
                        onClick={() => handleDraftFromIdea(idea.id)}
                        disabled={ideaBusyId === idea.id}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-charcoal text-ivory text-xs font-bold"
                      >
                        <Sparkles className="w-3.5 h-3.5" />
                        <span>{ideaBusyId === idea.id ? 'Drafting...' : 'Draft Post'}</span>
                      </button>
                    )}
                    <button onClick={() => handleDeleteIdea(idea.id)} className="p-1.5 text-neutral-400 hover:text-rose-600">
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>
                {idea.notes && <p className="text-xs text-neutral-600"><strong>Your note:</strong> {idea.notes}</p>}
                <p className="text-xs"><strong>Team verdict:</strong> {idea.evaluation_reason}</p>
                {idea.proposed_angle && (
                  <p className="text-xs text-emerald-900 dark:text-emerald-200 bg-emerald-50 dark:bg-emerald-950/30 px-3 py-2 rounded-xl">
                    <strong>Proposed angle:</strong> {idea.proposed_angle}
                  </p>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* TAB 4: CUSTOM BRIEF & BESPOKE STUDIO */}
      {subTab === 'create' && (
        <div className="space-y-6">
          <div className="bg-white dark:bg-charcoal-dark p-5 rounded-2xl border border-silver/30 space-y-3">
            <h3 className="font-serif font-bold text-lg">Freeform Custom Brief (Non-Rigid Mode)</h3>
            <p className="text-xs text-neutral-500">
              Drop any spontaneous client question, Poki story, or Western WA humor prompt. The team crafts a custom non-monotonous visual &amp; caption.
            </p>
            <div className="flex flex-col sm:flex-row gap-3">
              <input
                value={customTopic}
                onChange={(e) => setCustomTopic(e.target.value)}
                placeholder="e.g. 'Funny post about rainy weekend house hunting in Tacoma & Olympia with Poki'"
                className="flex-1 text-xs p-3 rounded-xl bg-ivory dark:bg-charcoal border border-silver/30"
              />
              <button
                disabled={Boolean(pipelineRunning)}
                onClick={() => handleRunPipeline('custom', customTopic)}
                className="inline-flex items-center justify-center gap-2 px-5 py-3 rounded-xl text-xs font-bold bg-charcoal text-ivory dark:bg-silver dark:text-charcoal shrink-0"
              >
                <Sparkles className="w-4 h-4" />
                <span>{pipelineRunning === 'custom' ? 'Drafting...' : 'Draft Custom Post'}</span>
              </button>
            </div>
          </div>

          <form onSubmit={handleGenerate} className="bg-white dark:bg-charcoal-dark p-5 rounded-2xl border border-silver/30 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="font-serif font-bold text-lg">Manual Bespoke Visual Studio</h3>
              <span className="text-[10px] font-bold px-2 py-1 rounded bg-ivory dark:bg-charcoal border border-silver/30">
                8 Rotating Editorial Styles
              </span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div>
                <label className="block text-[11px] font-bold uppercase mb-1">Channel</label>
                <select
                  value={form.platform}
                  onChange={(e) => setForm({ ...form, platform: e.target.value })}
                  className="w-full text-xs p-2.5 rounded-lg bg-ivory dark:bg-charcoal border border-silver/30"
                >
                  {Object.entries(PLATFORM_LABELS).map(([k, v]) => (
                    <option key={k} value={k}>{v}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-[11px] font-bold uppercase mb-1">Visual Mood (Auto-rotates if blank)</label>
                <select
                  value={form.archetype}
                  onChange={(e) => setForm({ ...form, archetype: e.target.value })}
                  className="w-full text-xs p-2.5 rounded-lg bg-ivory dark:bg-charcoal border border-silver/30"
                >
                  <option value="">Auto-Pick Fresh Non-Repeating Style</option>
                  {(overview?.visual_styles || []).map((st) => (
                    <option key={st.id} value={st.id}>{st.label}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-[11px] font-bold uppercase mb-1">Visual Source</label>
                <select
                  value={form.visual_mode}
                  onChange={(e) => setForm({ ...form, visual_mode: e.target.value })}
                  className="w-full text-xs p-2.5 rounded-lg bg-ivory dark:bg-charcoal border border-silver/30"
                >
                  <option value="animated_avatar">2D Vector Avatar (12 Poses)</option>
                  <option value="real_photo">Real Photo (Loki &amp; Poki)</option>
                  <option value="bespoke_html">Pure Editorial Typography / SVG</option>
                  <option value="text_only">Text-Only (X/Twitter)</option>
                </select>
              </div>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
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
                  <option value="">Auto-rotate Least-Used Asset</option>
                  {assets.filter((a) => a.approval_status !== 'REJECTED').map((a) => (
                    <option key={a.id} value={a.id}>[{a.asset_type}] {a.title}</option>
                  ))}
                </select>
              </div>
            </div>
            <div>
              <label className="block text-[11px] font-bold uppercase mb-1">Headline</label>
              <input
                value={form.title}
                onChange={(e) => setForm({ ...form, title: e.target.value })}
                className="w-full text-xs p-2.5 rounded-lg bg-ivory dark:bg-charcoal border border-silver/30"
              />
            </div>
            <div>
              <label className="block text-[11px] font-bold uppercase mb-1">Caption</label>
              <textarea
                rows={3}
                value={form.caption}
                onChange={(e) => setForm({ ...form, caption: e.target.value })}
                className="w-full text-xs p-2.5 rounded-lg bg-ivory dark:bg-charcoal border border-silver/30"
              />
            </div>
            <button
              type="submit"
              disabled={generating}
              className="w-full inline-flex items-center justify-center gap-2 px-4 py-3 rounded-xl text-xs font-bold bg-charcoal text-ivory dark:bg-silver dark:text-charcoal"
            >
              <Send className="w-4 h-4" />
              <span>{generating ? 'Rendering...' : 'Render & Queue for Approval'}</span>
            </button>
          </form>
        </div>
      )}

      {/* TAB 5: AVATARS, LOKI/POKI PHOTOS & AI GENERATED ART */}
      {subTab === 'media' && (
        <div className="space-y-6">
          {/* Shared Album Importer + Saved Albums 1-Click Sync */}
          <div className="bg-white dark:bg-charcoal-dark p-5 rounded-2xl border border-silver/30 space-y-4">
            <form onSubmit={handleImportSharedAlbum} className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h3 className="font-serif font-bold text-lg flex items-center gap-2">
                    <PawPrint className="w-5 h-5" />
                    <span>Loki &amp; Poki Google Photos Shared Album Sync (Up to 60 Photos)</span>
                  </h3>
                  <p className="text-xs text-neutral-500">
                    Paste a Google Photos shared album link once — it saves automatically so you can 1-click re-sync whenever you add new Loki &amp; Poki photos.
                  </p>
                </div>
                <label className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-bold border border-charcoal/30 cursor-pointer hover:bg-neutral-100">
                  <Upload className="w-3.5 h-3.5" />
                  <span>Direct Upload</span>
                  <input type="file" accept="image/*" onChange={handleUploadPhoto} className="hidden" />
                </label>
              </div>
              <div className="flex flex-col sm:flex-row gap-2.5">
                <input
                  value={albumUrl}
                  onChange={(e) => setAlbumUrl(e.target.value)}
                  placeholder="https://photos.app.goo.gl/..."
                  className="flex-1 text-xs p-2.5 rounded-xl bg-ivory dark:bg-charcoal border border-silver/30"
                />
                <select
                  value={albumTag}
                  onChange={(e) => setAlbumTag(e.target.value)}
                  className="text-xs p-2.5 rounded-xl bg-ivory dark:bg-charcoal border border-silver/30 font-bold"
                >
                  {SUBJECT_TAGS.map((t) => (
                    <option key={t.id} value={t.id}>Tag: {t.label}</option>
                  ))}
                </select>
                <button
                  type="submit"
                  disabled={importingAlbum}
                  className="inline-flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-xl text-xs font-bold bg-charcoal text-ivory dark:bg-silver dark:text-charcoal"
                >
                  <Link2 className="w-3.5 h-3.5" />
                  <span>{importingAlbum ? 'Syncing...' : 'Import & Save Album'}</span>
                </button>
              </div>
            </form>

            {savedAlbums.length > 0 && (
              <div className="pt-2 border-t border-silver/20 space-y-2">
                <p className="text-[10px] font-bold uppercase tracking-widest text-neutral-500">Saved Shared Albums</p>
                {savedAlbums.map((alb) => (
                  <div key={alb.id} className="flex flex-wrap items-center justify-between gap-2 p-2.5 rounded-xl bg-ivory dark:bg-charcoal border border-silver/30 text-xs">
                    <div className="min-w-0">
                      <span className="font-bold">{alb.label}</span>
                      <span className="text-neutral-500 ml-2">({alb.photo_count} photos • synced {formatAge(alb.last_synced_at)})</span>
                    </div>
                    <button
                      disabled={busyId === alb.id}
                      onClick={() => handleSyncSavedAlbum(alb.id)}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-[11px] font-bold bg-emerald-600 text-white"
                    >
                      <RefreshCw className={`w-3 h-3 ${busyId === alb.id ? 'animate-spin' : ''}`} />
                      <span>Re-Sync Now</span>
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Real Photos Grid */}
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h4 className="text-xs font-bold uppercase tracking-widest text-neutral-500">
                Loki, Poki &amp; Local Photos ({photos.length})
              </h4>
              <div className="flex flex-wrap gap-1.5">
                {[{ id: 'all', label: 'All' }, ...SUBJECT_TAGS].map((t) => (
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
                <div key={a.id} className="bg-white dark:bg-charcoal-dark rounded-xl border border-silver/30 overflow-hidden flex flex-col">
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
                        <p className="text-[10px] text-neutral-500">Used {a.usage_count}x</p>
                      </div>
                      <button onClick={() => handleRejectAvatar(a.id, a.title)} className="p-1.5 text-rose-500 hover:bg-rose-50 rounded-lg">
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                    <select
                      value={a.subject_tag || 'loki'}
                      onChange={(e) => handleAssetStatus(a.id, a.approval_status || 'APPROVED', e.target.value)}
                      className="w-full text-[11px] p-1.5 rounded-lg bg-ivory dark:bg-charcoal border border-silver/30"
                    >
                      {SUBJECT_TAGS.map((t) => (
                        <option key={t.id} value={t.id}>Subject: {t.label}</option>
                      ))}
                    </select>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Animated Reel Stickers & Reusable Cutouts */}
          {stickers.length > 0 && (
            <div>
              <h4 className="text-xs font-bold uppercase tracking-widest text-neutral-500 mb-3 flex items-center gap-1.5">
                <Film className="w-3.5 h-3.5 text-amber-600" />
                Animated Reel Stickers &amp; Cutouts ({stickers.length})
              </h4>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                {stickers.map((s) => {
                  const fp = s.file_path || '';
                  const low = fp.toLowerCase();
                  const isVideo = low.endsWith('.mp4') || low.endsWith('.webm');
                  const isTransparent = low.endsWith('.webm') || low.endsWith('.gif') || low.endsWith('.png');
                  const extLabel = low.endsWith('.webm')
                    ? 'WebM • Alpha'
                    : low.endsWith('.gif')
                    ? 'GIF • Alpha'
                    : low.endsWith('.mp4') && low.includes('greenscreen')
                    ? 'MP4 • Green Screen'
                    : low.endsWith('.mp4')
                    ? 'MP4 • Preview'
                    : 'PNG • Cutout';
                  const downloadHref = `${mediaUrl(fp)}&download=1`;
                  return (
                    <div key={s.id} className="bg-white dark:bg-charcoal-dark rounded-2xl border border-silver/30 overflow-hidden flex flex-col">
                      <div
                        className={`relative flex items-center justify-center h-44 overflow-hidden ${
                          isTransparent
                            ? 'bg-[linear-gradient(45deg,#e5e7eb_25%,transparent_25%),linear-gradient(-45deg,#e5e7eb_25%,transparent_25%),linear-gradient(45deg,transparent_75%,#e5e7eb_75%),linear-gradient(-45deg,transparent_75%,#e5e7eb_75%)] bg-[length:16px_16px] bg-[position:0_0,0_8px,8px_-8px,-8px_0px] bg-white dark:bg-neutral-800'
                            : 'bg-ivory dark:bg-charcoal'
                        }`}
                      >
                        {isVideo ? (
                          <video
                            src={mediaUrl(fp)}
                            autoPlay
                            loop
                            muted
                            playsInline
                            controls
                            className="w-full h-full object-contain"
                          />
                        ) : (
                          <img src={mediaUrl(fp)} alt={s.title} className="max-h-40 object-contain p-2" />
                        )}
                        <span className="absolute top-2 left-2 text-[10px] font-bold px-2 py-0.5 rounded-full bg-charcoal/90 text-white shadow">
                          {extLabel}
                        </span>
                      </div>
                      <div className="p-3 space-y-2 mt-auto">
                        <p className="text-xs font-serif font-bold truncate" title={s.title}>{s.title}</p>
                        <div className="flex gap-1.5">
                          <a
                            href={downloadHref}
                            download
                            className="flex-1 inline-flex items-center justify-center gap-1 px-2.5 py-1.5 rounded-lg text-[11px] font-bold bg-charcoal text-white hover:bg-charcoal-dark transition-colors"
                          >
                            <Download className="w-3 h-3" /> Download
                          </a>
                          <button
                            onClick={() => handleRejectAvatar(s.id, s.title)}
                            className="px-2 py-1.5 rounded-lg text-[11px] font-bold text-rose-600 border border-rose-200"
                            title="Delete sticker"
                          >
                            <Trash2 className="w-3 h-3" />
                          </button>
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Expanded 2D Vector Avatar Library */}
          <div>
            <h4 className="text-xs font-bold uppercase tracking-widest text-neutral-500 mb-3">
              2D Flat-Vector Loki Avatars — Fair Mood Rotation ({avatars.length})
            </h4>
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-4">
              {avatars.map((a) => {
                const st = a.approval_status || 'APPROVED';
                return (
                  <div key={a.id} className="bg-white dark:bg-charcoal-dark rounded-2xl border border-silver/30 overflow-hidden flex flex-col">
                    <div className="relative bg-ivory dark:bg-charcoal p-4 flex items-center justify-center h-56">
                      <img src={mediaUrl(a.file_path)} alt={a.title} className="max-h-48 object-contain" />
                      <span
                        className={`absolute top-2.5 right-2.5 text-[10px] font-bold px-2 py-0.5 rounded-full ${
                          st === 'MASTER' ? 'bg-indigo-600 text-white' : 'bg-emerald-600 text-white'
                        }`}
                      >
                        {st === 'MASTER' ? '★ MASTER' : st}
                      </span>
                    </div>
                    <div className="p-3 space-y-2">
                      <p className="text-xs font-serif font-bold truncate">{a.title}</p>
                      <p className="text-[10px] text-neutral-500">Transparent PNG • Used {a.usage_count}x</p>
                      <div className="flex gap-1.5">
                        {st !== 'MASTER' && (
                          <button
                            onClick={() => handleAssetStatus(a.id, 'MASTER')}
                            className="flex-1 inline-flex items-center justify-center gap-1 px-2 py-1.5 rounded-lg text-[11px] font-bold border border-indigo-300 text-indigo-700"
                          >
                            <Star className="w-3 h-3" /> Master
                          </button>
                        )}
                        <button
                          onClick={() => handleRejectAvatar(a.id, a.title)}
                          className="px-2 py-1.5 rounded-lg text-[11px] font-bold text-rose-600 border border-rose-200"
                        >
                          <Trash2 className="w-3 h-3" />
                        </button>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {generatedArt.length > 0 && (
            <div>
              <h4 className="text-xs font-bold uppercase tracking-widest text-neutral-500 mb-3">
                AI-Generated Original Artwork ({generatedArt.length})
              </h4>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
                {generatedArt.map((a) => (
                  <div key={a.id} className="bg-white dark:bg-charcoal-dark rounded-xl border border-silver/30 overflow-hidden">
                    <img src={mediaUrl(a.file_path)} alt={a.title} className="w-full h-44 object-cover" />
                    <div className="p-2.5 flex items-center justify-between gap-2">
                      <p className="text-[11px] font-bold truncate">{a.title}</p>
                      <button onClick={() => handleRejectAvatar(a.id, a.title)} className="text-rose-500">
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* TAB 6: CADENCE, ANALYTICS & FEEDBACK MEMORY */}
      {subTab === 'cadence' && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="bg-white dark:bg-charcoal-dark p-4 rounded-2xl border border-silver/30 space-y-1.5">
              <span className="text-xs font-bold uppercase tracking-wider flex items-center gap-1.5">
                <Rss className="w-4 h-4 text-emerald-600" /> Automated RSS Editorial Council
              </span>
              <p className="text-[11px] text-neutral-600 dark:text-silver-dark">
                <strong>Schedule:</strong> 2× Daily (8:00 AM &amp; 3:30 PM PT)
              </p>
              <p className="text-[11px] text-neutral-600 dark:text-silver-dark">
                <strong>X / Twitter:</strong> Fluid volume decided by Council (≥75m spacing)
              </p>
            </div>
            <div className="bg-white dark:bg-charcoal-dark p-4 rounded-2xl border border-silver/30 space-y-1.5">
              <span className="text-xs font-bold uppercase tracking-wider flex items-center gap-1.5">
                <CalendarClock className="w-4 h-4 text-indigo-600" /> Instagram Smart Cadence
              </span>
              <p className="text-[11px] text-neutral-600 dark:text-silver-dark">
                <strong>Target:</strong> 2–3 visually rich IG posts/week (Current 7d: <strong>{overview?.ig_posts_last_7d ?? 0}</strong>)
              </p>
              <p className="text-[11px] text-neutral-600 dark:text-silver-dark">
                <strong>Reminder Check:</strong> Tue &amp; Fri 11:00 AM PT (Humor / Western WA local gap-filler only, ≥5d cooldown)
              </p>
            </div>
            <div className="bg-white dark:bg-charcoal-dark p-4 rounded-2xl border border-silver/30 space-y-1.5">
              <span className="text-xs font-bold uppercase tracking-wider flex items-center gap-1.5">
                <FolderUp className="w-4 h-4 text-emerald-600" /> GBP Google Drive Drop
              </span>
              <p className="text-[11px] text-emerald-700 dark:text-emerald-400 font-semibold">
                <a href="https://drive.google.com/drive/folders/1OK7ihWuP2moj83K_9w8eW6YKO-6zPdVE" target="_blank" rel="noreferrer" className="underline">
                  Open &quot;GBP posts by Agents&quot; Folder
                </a>
              </p>
              <p className="text-[11px] text-neutral-500">Zero auto-publishing: every draft requires your approval.</p>
            </div>
          </div>

          <div className="bg-white dark:bg-charcoal-dark p-5 rounded-2xl border border-silver/30 space-y-3">
            <h3 className="font-serif font-bold text-lg flex items-center gap-2">
              <Brain className="w-5 h-5" /> Team Episodic Feedback Memory ({feedbackMemory.length})
            </h3>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5 max-h-64 overflow-y-auto">
              {feedbackMemory.map((m) => (
                <div key={m.id} className="p-3 rounded-xl bg-ivory dark:bg-charcoal border border-silver/30 text-xs space-y-1">
                  <div className="flex items-center justify-between text-[10px] font-bold uppercase">
                    <span className={m.feedback_type === 'rejection' ? 'text-rose-600' : m.feedback_type === 'approval_win' ? 'text-emerald-600' : 'text-indigo-600'}>
                      {m.feedback_type.replace(/_/g, ' ')} {m.reason_tag ? `• ${m.reason_tag}` : ''}
                    </span>
                    <span className="text-neutral-400">{m.created_at?.slice(0, 10)}</span>
                  </div>
                  <p className="text-charcoal-light dark:text-silver">{m.lesson}</p>
                </div>
              ))}
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-4 bg-white dark:bg-charcoal-dark p-5 rounded-2xl border border-silver/30">
            <div>
              <h3 className="font-serif font-bold text-lg">Priya Nair — v3 Cadence &amp; Analytics</h3>
              <p className="text-xs text-neutral-500">Tracked Posts: {overview?.analytics?.total_tracked_posts || 0}</p>
            </div>
            <button onClick={handleSyncAnalytics} className="inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-bold bg-charcoal text-ivory">
              <RefreshCw className="w-4 h-4" /> Sync Analytics &amp; Refresh Cadence
            </button>
          </div>

          <div className="bg-white dark:bg-charcoal-dark rounded-2xl border border-silver/30 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-ivory dark:bg-charcoal border-b border-silver/20 uppercase text-[10px] tracking-wider">
                <tr>
                  <th className="p-3.5">Channel</th>
                  <th className="p-3.5">Cadence (PT)</th>
                  <th className="p-3.5">Category</th>
                  <th className="p-3.5">Format</th>
                  <th className="p-3.5">Rationale</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-silver/20">
                {(overview?.cadence || []).map((c) => (
                  <tr key={c.id}>
                    <td className="p-3.5 font-bold">{PLATFORM_LABELS[c.platform] || c.platform}</td>
                    <td className="p-3.5">{c.day_of_week} @ {c.time_pt} PT</td>
                    <td className="p-3.5">{c.pillar}</td>
                    <td className="p-3.5">{c.recommended_format}</td>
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
