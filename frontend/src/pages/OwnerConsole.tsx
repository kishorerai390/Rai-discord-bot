import React, { useState, useEffect, useMemo } from 'react';
import { api } from '../api';
import {
  ShieldAlert,
  Server,
  Cpu,
  Activity,
  AlertTriangle,
  Users,
  Search,
  RefreshCw,
  Copy,
  Check,
  Power,
  Volume2,
  Trash2,
  CheckCircle2,
  Lock,
  Zap,
  Radio,
  Clock,
  Database,
  ArrowRight,
  Megaphone
} from 'lucide-react';

interface OwnerConsoleProps {
  discordAccount: any;
  authLoading?: boolean;
  onNavigateHome: () => void;
  notify: (msg: string, type?: 'info' | 'success' | 'warning' | 'music' | 'danger') => void;
}

export const OwnerConsole: React.FC<OwnerConsoleProps> = ({
  discordAccount,
  authLoading = false,
  onNavigateHome,
  notify,
}) => {
  const isOwner = Boolean(discordAccount?.is_owner);

  const [activeTab, setActiveTab] = useState<'servers' | 'presence' | 'entitlements' | 'audit'>('servers');

  // Bot Presence Controller State
  const [presenceMode, setPresenceMode] = useState<'dynamic' | 'manual'>('dynamic');
  const [presenceStatus, setPresenceStatus] = useState<string>('online');
  const [activityType, setActivityType] = useState<string>('listening');
  const [activityText, setActivityText] = useState<string>('/play | Rem 🎧💜');
  const [idleText, setIdleText] = useState<string>('Ready for music! (•ᴗ•) 🌸');
  const [signatureSymbol, setSignatureSymbol] = useState<string>('vr_headset');
  const [presenceGatewayConnected, setPresenceGatewayConnected] = useState<boolean>(true);
  const [presenceSaving, setPresenceSaving] = useState<boolean>(false);
  const [loading, setLoading] = useState(false);
  const [copiedDiag, setCopiedDiag] = useState(false);

  // Telemetry data
  const [overview, setOverview] = useState<any>(null);
  const [health, setHealth] = useState<any>(null);
  const [guilds, setGuilds] = useState<any[]>([]);
  const [incidents, setIncidents] = useState<any[]>([]);
  const [auditLogs, setAuditLogs] = useState<any[]>([]);

  // Search and filters
  const [guildSearch, setGuildSearch] = useState('');
  const [disconnectModalGuild, setDisconnectModalGuild] = useState<any | null>(null);

  // User entitlement search & update
  const [userSearchQuery, setUserSearchQuery] = useState('');
  const [searchedUser, setSearchedUser] = useState<any | null>(null);
  const [searchingUser, setSearchingUser] = useState(false);
  const [grantTier, setGrantTier] = useState('premium');
  const [grantDays, setGrantDays] = useState('30');
  const [grantReason, setGrantReason] = useState('Promotional owner grant via Web Console');
  const [updatingEntitlement, setUpdatingEntitlement] = useState(false);
  const [purgingCache, setPurgingCache] = useState(false);
  const [announcementText, setAnnouncementText] = useState('');
  const [announcementType, setAnnouncementType] = useState('info');
  const [announcementActive, setAnnouncementActive] = useState(false);
  const [updatingAnnouncement, setUpdatingAnnouncement] = useState(false);

  const handlePurgeCache = async () => {
    if (!window.confirm('Purge temporary audio cache and downloaded chunks? This is non-destructive.')) return;
    setPurgingCache(true);
    try {
      const res = await api.post('/api/owner/cache/purge');
      if (res.ok && res.data?.success) {
        notify(res.data.message || 'Temporary audio cache purged successfully!', 'success');
        fetchOwnerTelemetry();
      } else {
        notify(res.data?.error?.message || 'Failed to purge cache', 'danger');
      }
    } catch (e: any) {
      notify('Purge failed: ' + (e?.message || 'Network error'), 'danger');
    } finally {
      setPurgingCache(false);
    }
  };

  const handleUpdateAnnouncement = async (e: React.FormEvent) => {
    e.preventDefault();
    setUpdatingAnnouncement(true);
    try {
      const res = await api.post('/api/owner/announcement', {
        message: announcementText,
        type: announcementType,
        active: announcementActive,
      });
      if (res.ok && res.data?.success) {
        notify('Global dashboard announcement broadcasted! 📢', 'success');
      } else {
        notify('Failed to broadcast announcement', 'danger');
      }
    } catch (e: any) {
      notify('Broadcast failed: ' + (e?.message || 'Network error'), 'danger');
    } finally {
      setUpdatingAnnouncement(false);
    }
  };

  // Fetch all owner data
  const fetchOwnerTelemetry = async () => {
    if (!isOwner) return;
    setLoading(true);
    try {
      const [ovRes, hlRes, gdRes, incRes, audRes] = await Promise.all([
        api.get('/api/owner/overview'),
        api.get('/api/owner/health'),
        api.get('/api/owner/guilds'),
        api.get('/api/owner/incidents'),
        api.get('/api/owner/audit-logs'),
      ]);

      if (ovRes.ok && ovRes.data?.data) {
        setOverview(ovRes.data.data);
      }
      if (hlRes.ok && hlRes.data?.data) {
        setHealth(hlRes.data.data);
      }
      if (gdRes.ok && gdRes.data?.data?.guilds) {
        setGuilds(gdRes.data.data.guilds);
      }
      if (incRes.ok && incRes.data?.data?.incidents) {
        setIncidents(incRes.data.data.incidents);
      }
      if (audRes.ok && audRes.data?.data?.audit_logs) {
        setAuditLogs(audRes.data.data.audit_logs);
      }
      try {
        const presRes = await api.get('/api/owner/presence');
        if (presRes.ok && presRes.data?.data) {
          const pd = presRes.data.data;
          if (pd.mode) setPresenceMode(pd.mode);
          if (pd.status || pd.configured_status) setPresenceStatus(pd.status || pd.configured_status);
          if (pd.activity_type) setActivityType(pd.activity_type);
          if (pd.activity_text !== undefined) setActivityText(pd.activity_text || '');
          if (pd.idle_text !== undefined) setIdleText(pd.idle_text || '');
          if (pd.signature_symbol) setSignatureSymbol(pd.signature_symbol);
          setPresenceGatewayConnected(Boolean(pd.gateway_connected));
        }
      } catch {}
      try {
        const annRes = await api.get('/api/owner/announcement');
        if (annRes.ok && annRes.data?.data) {
          const ad = annRes.data.data;
          if (ad.message !== undefined) setAnnouncementText(ad.message || '');
          if (ad.type) setAnnouncementType(ad.type);
          if (ad.active !== undefined) setAnnouncementActive(Boolean(ad.active));
        }
      } catch {}
    } catch (e: any) {
      notify('Failed to load owner telemetry: ' + (e?.message || 'Network error'), 'danger');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (isOwner) {
      fetchOwnerTelemetry();
    }
  }, [isOwner]);

  // Format uptime seconds into human-readable string
  const formatUptime = (seconds?: number) => {
    if (typeof seconds !== 'number' || seconds <= 0) return '0m';
    const d = Math.floor(seconds / 86400);
    const h = Math.floor((seconds % 86400) / 3600);
    const m = Math.floor((seconds % 3600) / 60);
    if (d > 0) return `${d}d ${h}h ${m}m`;
    if (h > 0) return `${h}h ${m}m`;
    return `${m}m`;
  };

  // Save Bot Presence to Discord Gateway
  const handleSavePresence = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    setPresenceSaving(true);
    try {
      const res = await api.post('/api/owner/presence', {
        mode: presenceMode,
        status: presenceStatus,
        activity_type: activityType,
        activity_text: activityText,
        idle_text: idleText,
        signature_symbol: signatureSymbol,
      });
      if (res.ok) {
        notify('Discord Presence synchronized with Gateway! 🌸', 'success');
      } else {
        notify('Failed to update presence: ' + (res.data?.error?.message || 'Error'), 'danger');
      }
    } catch (err: any) {
      notify('Error updating presence: ' + err.message, 'danger');
    } finally {
      setPresenceSaving(false);
    }
  };

  // Search User Entitlements
  const handleSearchUser = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    const q = userSearchQuery.trim();
    if (!q) {
      notify('Please enter a Discord snowflake ID or username', 'warning');
      return;
    }
    setSearchingUser(true);
    setSearchedUser(null);
    try {
      const res = await api.get(`/api/owner/users/search?user_id=${encodeURIComponent(q)}`);
      if (res.ok && res.data?.data) {
        setSearchedUser(res.data.data);
        notify('User entitlement record retrieved', 'success');
      } else {
        const msg = res.data?.error?.message || 'User not found';
        notify(msg, 'warning');
      }
    } catch (err: any) {
      notify('Search failed: ' + (err?.message || 'Network error'), 'danger');
    } finally {
      setSearchingUser(false);
    }
  };

  // Submit Entitlement Grant / Revoke
  const handleUpdateEntitlement = async (e: React.FormEvent) => {
    e.preventDefault();
    const uid = searchedUser?.user_id || userSearchQuery.trim();
    if (!uid) {
      notify('No target user specified', 'warning');
      return;
    }
    setUpdatingEntitlement(true);
    try {
      const action = grantTier === 'free' ? 'revoke' : 'grant';
      const body = {
        user_id: String(uid),
        action,
        tier: grantTier,
        duration_days: parseInt(grantDays, 10) || 0,
        reason: grantReason.trim() || 'Owner console administrative update',
      };
      const res = await api.post('/api/owner/users/entitlement', body);
      if (res.ok && res.data?.success) {
        notify(`Entitlement updated: Tier '${grantTier}' applied to user ${uid}`, 'success');
        // Refresh searched user and audit logs
        handleSearchUser();
        const audRes = await api.get('/api/owner/audit-logs');
        if (audRes.ok && audRes.data?.data?.audit_logs) {
          setAuditLogs(audRes.data.data.audit_logs);
        }
      } else {
        notify(res.data?.error?.message || 'Failed to update entitlement', 'danger');
      }
    } catch (err: any) {
      notify('Entitlement request failed: ' + (err?.message || 'Network error'), 'danger');
    } finally {
      setUpdatingEntitlement(false);
    }
  };

  // Disconnect bot from server voice channel
  const handleDisconnectGuild = async (guildId: string) => {
    try {
      const res = await api.post('/api/music/control', {
        action: 'LEAVE',
        guild_id: String(guildId),
      });
      if (res.ok) {
        notify(`Rem disconnected from server ${guildId}`, 'success');
        setDisconnectModalGuild(null);
        // Refresh guild list
        const gdRes = await api.get('/api/owner/guilds');
        if (gdRes.ok && gdRes.data?.data?.guilds) {
          setGuilds(gdRes.data.data.guilds);
        }
      } else {
        notify(res.data?.error?.message || 'Failed to disconnect from voice', 'danger');
      }
    } catch (err: any) {
      notify('Action failed: ' + (err?.message || 'Network error'), 'danger');
    }
  };

  // Acknowledge Incident
  const handleAcknowledgeIncident = async (incidentId: string) => {
    try {
      const res = await api.post('/api/owner/incidents/acknowledge', {
        incident_id: incidentId,
      });
      if (res.ok) {
        notify(`Incident ${incidentId.slice(0, 8)} acknowledged`, 'success');
        setIncidents(prev => prev.filter(inc => inc.id !== incidentId && inc.correlation_id !== incidentId));
      }
    } catch {
      notify('Failed to acknowledge incident', 'danger');
    }
  };

  // Sanitized Copy Diagnostics
  const handleCopyDiagnostics = () => {
    const diag = {
      timestamp: new Date().toISOString(),
      cluster: overview?.cluster_name || 'Rem-Core-01',
      version: overview?.version || '2.7.0',
      commit: overview?.commit || 'staging',
      bot_status: overview?.bot_status || 'UNKNOWN',
      uptime_seconds: overview?.uptime_seconds ?? null,
      gateway_latency_ms: overview?.gateway_latency_ms ?? null,
      active_guilds: overview?.active_guilds ?? null,
      active_voice_sessions: overview?.active_voice_sessions ?? null,
      currently_playing: overview?.currently_playing ?? null,
      system: health?.system || null,
      database: health?.database || null,
      audio_engine: health?.audio_engine || null,
    };
    navigator.clipboard.writeText(JSON.stringify(diag, null, 2));
    setCopiedDiag(true);
    notify('Sanitized cluster diagnostics copied to clipboard!', 'success');
    setTimeout(() => setCopiedDiag(false), 2500);
  };

  // Filter guilds by search
  const filteredGuilds = useMemo(() => {
    const q = guildSearch.toLowerCase().trim();
    if (!q) return guilds;
    return guilds.filter(g =>
      (g.name && g.name.toLowerCase().includes(q)) ||
      (g.id && String(g.id).includes(q))
    );
  }, [guilds, guildSearch]);

  // While checking auth, show loading state
  if (authLoading) {
    return (
      <div className="owner-access-denied-container">
        <div className="owner-denied-card" style={{ textAlign: 'center' }}>
          <div className="denied-icon-wrap" style={{ animation: 'spin 2s linear infinite' }}>
            <RefreshCw size={42} color="#c084fc" />
          </div>
          <h2>Verifying Operator Credentials...</h2>
          <p>
            Establishing secure connection to Rem Cluster telemetry...
          </p>
        </div>
      </div>
    );
  }

  // If unauthorized, show Access Denied
  if (!isOwner) {
    return (
      <div className="owner-access-denied-container">
        <div className="owner-denied-card">
          <div className="denied-icon-wrap">
            <ShieldAlert size={42} color="#ef4444" />
          </div>
          <h2>403 — Owner Authorization Required</h2>
          <p>
            The Owner Console is strictly restricted to verified bot operators.
            Your current Discord identity (ID: {discordAccount?.id || 'Unauthenticated'})
            is not registered as an authorized bot developer.
          </p>
          <div className="denied-actions" style={{ display: 'flex', gap: '10px', justifyContent: 'center', flexWrap: 'wrap' }}>
            <button className="primary-button" onClick={() => { window.location.href = '/api/auth/login?next=/owner'; }}>
              Sign In as Operator
            </button>
            <button className="secondary-button" style={{ background: 'rgba(255,255,255,0.08)', color: '#fff', border: '1px solid rgba(255,255,255,0.15)', borderRadius: '12px', padding: '0 18px', cursor: 'pointer' }} onClick={onNavigateHome}>
              Return to Music Dashboard
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="owner-console-wrapper">
      {/* Header */}
      <div className="owner-top-header">
        <div className="owner-header-left">
          <div className="owner-badge">
            <ShieldAlert size={14} />
            <span>OPERATOR ACCESS</span>
          </div>
          <h1>Cluster Control Center</h1>
          <p>Real-time cluster telemetry, server fleet management, user entitlement grants, and audit log.</p>
        </div>

        <div className="owner-header-actions">
          <button
            className="secondary-button"
            onClick={fetchOwnerTelemetry}
            disabled={loading}
            title="Refresh live telemetry"
          >
            <RefreshCw size={14} className={loading ? 'spin' : ''} />
            <span>{loading ? 'Refreshing...' : 'Refresh'}</span>
          </button>
          <button
            className="primary-button"
            onClick={handleCopyDiagnostics}
            title="Copy sanitized cluster diagnostics (excludes tokens & credentials)"
          >
            {copiedDiag ? <Check size={14} /> : <Copy size={14} />}
            <span>{copiedDiag ? 'Copied' : 'Copy Diagnostics'}</span>
          </button>
        </div>
      </div>

      {/* Telemetry Stat Cards Grid */}
      <div className="owner-stat-grid">
        <div className="owner-stat-card">
          <div className="owner-stat-icon-wrap status-icon">
            <Power size={20} color={overview?.bot_status === 'ONLINE' ? '#10b981' : '#f59e0b'} />
          </div>
          <div className="owner-stat-meta">
            <span className="owner-stat-title">Bot Core Status</span>
            <div className="owner-stat-val-row">
              <strong className={`status-pill ${overview?.bot_status === 'ONLINE' ? 'online' : 'starting'}`}>
                {overview?.bot_status || 'UNKNOWN'}
              </strong>
              {typeof overview?.gateway_latency_ms === 'number' && (
                <span className="owner-stat-sub">{overview.gateway_latency_ms}ms ping</span>
              )}
            </div>
          </div>
        </div>

        <div className="owner-stat-card">
          <div className="owner-stat-icon-wrap uptime-icon">
            <Clock size={20} color="#a855f7" />
          </div>
          <div className="owner-stat-meta">
            <span className="owner-stat-title">Cluster Uptime</span>
            <strong className="owner-stat-val">{formatUptime(overview?.uptime_seconds)}</strong>
            <span className="owner-stat-sub">Commit: {overview?.commit || 'prod'}</span>
          </div>
        </div>

        <div className="owner-stat-card">
          <div className="owner-stat-icon-wrap guilds-icon">
            <Server size={20} color="#38bdf8" />
          </div>
          <div className="owner-stat-meta">
            <span className="owner-stat-title">Connected Servers</span>
            <strong className="owner-stat-val">{overview?.active_guilds ?? guilds.length}</strong>
            <span className="owner-stat-sub">Across cluster</span>
          </div>
        </div>

        <div className="owner-stat-card">
          <div className="owner-stat-icon-wrap voice-icon">
            <Radio size={20} color="#ec4899" />
          </div>
          <div className="owner-stat-meta">
            <span className="owner-stat-title">Active Voice Rooms</span>
            <strong className="owner-stat-val">{overview?.active_voice_sessions ?? 0}</strong>
            <span className="owner-stat-sub">{overview?.currently_playing ?? 0} streaming audio</span>
          </div>
        </div>

        <div className="owner-stat-card">
          <div className="owner-stat-icon-wrap mem-icon">
            <Cpu size={20} color="#6366f1" />
          </div>
          <div className="owner-stat-meta">
            <span className="owner-stat-title">Host Resources</span>
            <strong className="owner-stat-val">
              {health?.system?.memory_mb ? `${health.system.memory_mb} MB` : 'N/A'}
            </strong>
            <span className="owner-stat-sub">
              {typeof health?.system?.cpu_percent === 'number' ? `CPU: ${health.system.cpu_percent}%` : 'Python 3.11'}
            </span>
          </div>
        </div>

        <div className="owner-stat-card">
          <div className="owner-stat-icon-wrap db-icon">
            <Database size={20} color="#14b8a6" />
          </div>
          <div className="owner-stat-meta">
            <span className="owner-stat-title">Database Storage</span>
            <strong className="owner-stat-val">{health?.database?.mode || 'SQLite WAL'}</strong>
            <span className="owner-stat-sub">Integrity: {health?.database?.integrity || 'verified'}</span>
          </div>
        </div>
      </div>

      {/* Quick Operator Maintenance, Presence & Broadcast Controls */}
      <div className="owner-operations-banner">
        <div className="owner-op-card" style={{ borderColor: 'rgba(168,85,247,0.4)', background: 'linear-gradient(135deg, rgba(168,85,247,0.12), rgba(236,72,153,0.06))' }}>
          <div className="owner-op-header">
            <Radio size={16} style={{ color: '#c084fc' }} />
            <h4>Discord Presence & Status Controller</h4>
          </div>
          <p>
            Status: <strong style={{ color: presenceStatus === 'online' ? '#10b981' : '#f59e0b', textTransform: 'capitalize' }}>{presenceStatus}</strong> • Mode: <strong style={{ textTransform: 'capitalize' }}>{presenceMode}</strong> • {presenceGatewayConnected ? '🟢 Gateway Live' : '🔴 Standby'}
          </p>
          <button
            type="button"
            className="primary-button"
            onClick={() => setActiveTab('presence')}
            style={{ marginTop: 8, padding: '7px 14px', fontSize: 12 }}
          >
            🎮 Open Bot Presence Controller
          </button>
        </div>
        <div className="owner-op-card">
          <div className="owner-op-header">
            <Trash2 size={16} style={{ color: '#ec4899' }} />
            <h4>Audio Storage & Cache Maintenance</h4>
          </div>
          <p>Clear temporary audio stream chunks and obsolete ffmpeg buffers to free disk storage on Render.</p>
          <button
            type="button"
            className="secondary-button"
            onClick={handlePurgeCache}
            disabled={purgingCache}
            style={{ marginTop: 8 }}
          >
            {purgingCache ? 'Purging Cache...' : '⚡ Purge Audio Cache'}
          </button>
        </div>

        <div className="owner-op-card broadcast-card">
          <div className="owner-op-header">
            <Megaphone size={16} style={{ color: '#a855f7' }} />
            <h4>Global Dashboard Announcement Banner</h4>
          </div>
          <form onSubmit={handleUpdateAnnouncement} style={{ display: 'flex', flexDirection: 'column', gap: 8, marginTop: 8 }}>
            <input
              type="text"
              className="owner-search-input"
              placeholder="e.g. Scheduled audio node upgrade tonight at 2 AM UTC..."
              value={announcementText}
              onChange={e => setAnnouncementText(e.target.value)}
              style={{ width: '100%', padding: '7px 10px', fontSize: 12 }}
            />
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
              <select
                className="user-server-select"
                value={announcementType}
                onChange={e => setAnnouncementType(e.target.value)}
                style={{ width: 110, height: 32, fontSize: 11 }}
              >
                <option value="info">Info (Purple)</option>
                <option value="warning">Warning (Amber)</option>
                <option value="success">Success (Green)</option>
                <option value="danger">Urgent (Rose)</option>
              </select>
              <label style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 12, cursor: 'pointer', color: '#d1c8e6' }}>
                <input
                  type="checkbox"
                  checked={announcementActive}
                  onChange={e => setAnnouncementActive(e.target.checked)}
                />
                <span>Active Banner</span>
              </label>
              <button
                type="submit"
                className="primary-button"
                disabled={updatingAnnouncement}
                style={{ padding: '6px 14px', fontSize: 12, marginLeft: 'auto' }}
              >
                {updatingAnnouncement ? 'Syncing...' : 'Broadcast'}
              </button>
            </div>
          </form>
        </div>
      </div>

      {/* Tabs */}
      <div className="owner-tabs">
        <button
          className={`owner-tab-btn ${activeTab === 'servers' ? 'active' : ''}`}
          onClick={() => setActiveTab('servers')}
        >
          <Server size={15} />
          <span>Server Fleet ({guilds.length})</span>
        </button>
        <button
          className={`owner-tab-btn ${activeTab === 'presence' ? 'active' : ''}`}
          onClick={() => setActiveTab('presence')}
        >
          <Radio size={15} />
          <span>Bot Presence Controller</span>
        </button>
        <button
          className={`owner-tab-btn ${activeTab === 'entitlements' ? 'active' : ''}`}
          onClick={() => setActiveTab('entitlements')}
        >
          <Zap size={15} />
          <span>User Entitlements</span>
        </button>
        <button
          className={`owner-tab-btn ${activeTab === 'audit' ? 'active' : ''}`}
          onClick={() => setActiveTab('audit')}
        >
          <Activity size={15} />
          <span>Incidents & Audit Logs</span>
        </button>
      </div>

      {/* TAB: Bot Presence Controller */}
      {activeTab === 'presence' && (
        <div className="owner-panel-section">
          <div className="owner-panel-header">
            <div className="panel-title-wrap">
              <Radio size={18} color="#c084fc" />
              <h3>Discord Gateway Presence & Activity Controller</h3>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <span className={`status-pill ${presenceGatewayConnected ? 'status-connected' : 'status-recovering'}`}>
                {presenceGatewayConnected ? '🟢 Gateway Socket Active' : '🟡 Reconnecting to Discord'}
              </span>
            </div>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: 20, marginTop: 16 }}>
            {/* Live Discord Client Preview */}
            <div className="owner-server-card" style={{ padding: 20, border: '1px solid rgba(168,85,247,0.3)', background: '#120e22' }}>
              <h4 style={{ fontSize: 13, textTransform: 'uppercase', letterSpacing: 0.5, color: '#9d93b3', marginBottom: 14 }}>
                Live Discord Member Preview
              </h4>
              <div style={{ display: 'flex', alignItems: 'center', gap: 14, background: '#18122c', padding: 16, borderRadius: 12, border: '1px solid rgba(255,255,255,0.06)' }}>
                <div style={{ position: 'relative' }}>
                  <img
                    src="/public/rem_avatar_static.png"
                    alt="Rem"
                    style={{ width: 48, height: 48, borderRadius: '50%', objectFit: 'cover', border: '2px solid rgba(168,85,247,0.6)' }}
                  />
                  <span
                    style={{
                      position: 'absolute',
                      bottom: 0,
                      right: 0,
                      width: 14,
                      height: 14,
                      borderRadius: '50%',
                      background: presenceStatus === 'online' ? '#10b981' : (presenceStatus === 'idle' ? '#f59e0b' : (presenceStatus === 'dnd' ? '#ef4444' : '#6b7280')),
                      border: '2px solid #18122c',
                    }}
                  />
                </div>
                <div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                    <strong style={{ fontSize: 15, color: '#f3e8ff' }}>Rem</strong>
                    <span style={{ background: '#5865F2', color: '#fff', fontSize: 10, fontWeight: 700, padding: '1px 5px', borderRadius: 4 }}>BOT</span>
                  </div>
                  <div style={{ fontSize: 12, color: '#c084fc', marginTop: 3 }}>
                    <span style={{ textTransform: 'capitalize' }}>{activityType}</span> to <strong style={{ color: '#fff' }}>{activityText || idleText || 'Lossless Audio'}</strong>
                  </div>
                </div>
              </div>

              {/* Quick Presets */}
              <div style={{ marginTop: 20 }}>
                <label style={{ fontSize: 11, fontWeight: 600, color: '#9d93b3', textTransform: 'uppercase' }}>
                  Quick Presets
                </label>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>
                  <button
                    type="button"
                    className="outline-button"
                    style={{ fontSize: 11, padding: '4px 10px' }}
                    onClick={() => {
                      setActivityType('listening');
                      setActivityText('/play | Rem 🎧💜');
                      setPresenceStatus('online');
                    }}
                  >
                    🎧 Rem Default Vibe
                  </button>
                  <button
                    type="button"
                    className="outline-button"
                    style={{ fontSize: 11, padding: '4px 10px' }}
                    onClick={() => {
                      setActivityType('listening');
                      setActivityText('Endless 2:00 AM Lofi Radio 🌸');
                      setPresenceStatus('online');
                    }}
                  >
                    🌸 Anime Radio 24/7
                  </button>
                  <button
                    type="button"
                    className="outline-button"
                    style={{ fontSize: 11, padding: '4px 10px' }}
                    onClick={() => {
                      setActivityType('playing');
                      setActivityText('Lossless Hi-Fi Studio Audio 🎵');
                      setPresenceStatus('online');
                    }}
                  >
                    🎮 Hi-Fi Studio Mode
                  </button>
                  <button
                    type="button"
                    className="outline-button"
                    style={{ fontSize: 11, padding: '4px 10px' }}
                    onClick={() => {
                      setActivityType('watching');
                      setActivityText('Cluster Maintenance 🛠️');
                      setPresenceStatus('idle');
                    }}
                  >
                    🛠️ Maintenance Mode
                  </button>
                </div>
              </div>
            </div>

            {/* Presence Configuration Form */}
            <form onSubmit={handleSavePresence} className="owner-server-card" style={{ padding: 20, display: 'flex', flexDirection: 'column', gap: 14 }}>
              {/* Mode Switch */}
              <div>
                <label style={{ fontSize: 11, fontWeight: 700, textTransform: 'uppercase', color: '#9d93b3', display: 'block', marginBottom: 6 }}>
                  Presence Mode
                </label>
                <div style={{ display: 'flex', gap: 8 }}>
                  <button
                    type="button"
                    className={presenceMode === 'dynamic' ? 'primary-button' : 'secondary-button'}
                    style={{ flex: 1, padding: '8px 12px', fontSize: 12 }}
                    onClick={() => setPresenceMode('dynamic')}
                  >
                    🔄 Dynamic Autopilot
                  </button>
                  <button
                    type="button"
                    className={presenceMode === 'manual' ? 'primary-button' : 'secondary-button'}
                    style={{ flex: 1, padding: '8px 12px', fontSize: 12 }}
                    onClick={() => setPresenceMode('manual')}
                  >
                    🔒 Manual Override
                  </button>
                </div>
                <span style={{ fontSize: 11, color: '#8c82a2', display: 'block', marginTop: 4 }}>
                  {presenceMode === 'dynamic' ? 'Autopilot automatically synchronizes status with current music track or idle companion message.' : 'Manual mode locks custom Discord presence permanently.'}
                </span>
              </div>

              {/* Discord Status */}
              <div>
                <label style={{ fontSize: 11, fontWeight: 700, textTransform: 'uppercase', color: '#9d93b3', display: 'block', marginBottom: 6 }}>
                  Discord Status
                </label>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 6 }}>
                  {[
                    { id: 'online', label: 'Online', color: '#10b981' },
                    { id: 'idle', label: 'Idle', color: '#f59e0b' },
                    { id: 'dnd', label: 'DND', color: '#ef4444' },
                    { id: 'invisible', label: 'Invisible', color: '#6b7280' },
                  ].map(st => (
                    <button
                      key={st.id}
                      type="button"
                      className="outline-button"
                      style={{
                        padding: '6px 4px',
                        fontSize: 11,
                        borderColor: presenceStatus === st.id ? st.color : 'rgba(255,255,255,0.1)',
                        background: presenceStatus === st.id ? `${st.color}22` : 'transparent',
                        color: presenceStatus === st.id ? '#fff' : '#8c82a2',
                      }}
                      onClick={() => setPresenceStatus(st.id)}
                    >
                      <span style={{ display: 'inline-block', width: 8, height: 8, borderRadius: '50%', background: st.color, marginRight: 5 }} />
                      {st.label}
                    </button>
                  ))}
                </div>
              </div>

              {/* Activity Type & Text */}
              <div>
                <label style={{ fontSize: 11, fontWeight: 700, textTransform: 'uppercase', color: '#9d93b3', display: 'block', marginBottom: 6 }}>
                  Activity Type & Display Message
                </label>
                <div style={{ display: 'flex', gap: 8, marginBottom: 8 }}>
                  <select
                    className="user-server-select"
                    value={activityType}
                    onChange={e => setActivityType(e.target.value)}
                    style={{ width: 140, height: 38, fontSize: 12 }}
                  >
                    <option value="listening">Listening to</option>
                    <option value="playing">Playing</option>
                    <option value="watching">Watching</option>
                    <option value="competing">Competing in</option>
                    <option value="custom">Custom Status</option>
                  </select>
                  <input
                    type="text"
                    className="owner-search-input"
                    placeholder="e.g. /play | Rem 🎧💜"
                    value={activityText}
                    maxLength={120}
                    onChange={e => setActivityText(e.target.value)}
                    style={{ flex: 1, padding: '8px 12px', fontSize: 12 }}
                  />
                </div>
              </div>

              {/* Idle Message */}
              <div>
                <label style={{ fontSize: 11, fontWeight: 700, textTransform: 'uppercase', color: '#9d93b3', display: 'block', marginBottom: 6 }}>
                  Idle Text (When no music is active)
                </label>
                <input
                  type="text"
                  className="owner-search-input"
                  placeholder="e.g. Ready for music! (•ᴗ•) 🌸"
                  value={idleText}
                  maxLength={120}
                  onChange={e => setIdleText(e.target.value)}
                  style={{ width: '100%', padding: '8px 12px', fontSize: 12 }}
                />
              </div>

              {/* Signature Symbol */}
              <div>
                <label style={{ fontSize: 11, fontWeight: 700, textTransform: 'uppercase', color: '#9d93b3', display: 'block', marginBottom: 6 }}>
                  Signature Symbol
                </label>
                <select
                  className="user-server-select"
                  value={signatureSymbol}
                  onChange={e => setSignatureSymbol(e.target.value)}
                  style={{ width: '100%', height: 38, fontSize: 12 }}
                >
                  <option value="vr_headset">🎧 VR Headset (Rem Anime Companion)</option>
                  <option value="music_note">🎵 Music Note (Lossless Hi-Fi)</option>
                  <option value="soundwave">🌊 Soundwave (Cyber Studio)</option>
                  <option value="radio">📻 Radio (Endless 2:00 AM)</option>
                  <option value="vinyl">💿 Vinyl (Retro Collector)</option>
                  <option value="energy_core">⚡ Energy Core (Apex Boost)</option>
                </select>
              </div>

              <button
                type="submit"
                className="primary-button"
                disabled={presenceSaving}
                style={{ marginTop: 8, padding: '10px 18px', fontSize: 13, fontWeight: 700 }}
              >
                {presenceSaving ? 'Synchronizing with Gateway...' : '🚀 Apply to Discord Gateway'}
              </button>
            </form>
          </div>
        </div>
      )}

      {/* TAB 1: Server Fleet */}
      {activeTab === 'servers' && (
        <div className="owner-panel-section">
          <div className="owner-panel-header">
            <div>
              <h3>Connected Discord Servers ({filteredGuilds.length})</h3>
              <p>Search and manage server sessions where Rem is authorized.</p>
            </div>
            <div className="owner-search-wrap">
              <Search size={15} className="search-icon" />
              <input
                type="text"
                placeholder="Search server name or ID..."
                value={guildSearch}
                onChange={e => setGuildSearch(e.target.value)}
              />
            </div>
          </div>

          <div className="owner-table-card">
            <table className="owner-table">
              <thead>
                <tr>
                  <th>Server Name</th>
                  <th>Server ID</th>
                  <th>Members</th>
                  <th>Voice Channel</th>
                  <th>Player State</th>
                  <th>Volume</th>
                  <th style={{ textAlign: 'right' }}>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filteredGuilds.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="empty-row">
                      No matching servers found.
                    </td>
                  </tr>
                ) : (
                  filteredGuilds.map(g => (
                    <tr key={g.id}>
                      <td>
                        <div className="guild-name-cell">
                          {g.icon_url ? (
                            <img src={g.icon_url} alt="" className="guild-icon-img" />
                          ) : (
                            <div className="guild-icon-fallback">
                              {(g.name || 'S').charAt(0)}
                            </div>
                          )}
                          <span className="guild-name-text">{g.name}</span>
                        </div>
                      </td>
                      <td className="code-font">{g.id}</td>
                      <td>{g.member_count ?? 'N/A'}</td>
                      <td>
                        {g.voice_channel ? (
                          <span className="channel-pill">
                            <Volume2 size={12} />
                            #{g.voice_channel}
                          </span>
                        ) : (
                          <span className="muted-text">Disconnected</span>
                        )}
                      </td>
                      <td>
                        {g.has_active_player ? (
                          <span className="status-pill playing">
                            {g.is_paused ? 'Paused' : 'Playing'}
                          </span>
                        ) : (
                          <span className="status-pill idle">Idle</span>
                        )}
                      </td>
                      <td>{g.volume ?? 80}%</td>
                      <td style={{ textAlign: 'right' }}>
                        <button
                          className="danger-subtle-btn"
                          disabled={!g.voice_channel}
                          onClick={() => setDisconnectModalGuild(g)}
                          title="Disconnect Rem from server voice channel"
                        >
                          <Power size={13} />
                          <span>Disconnect VC</span>
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TAB 2: User Entitlements */}
      {activeTab === 'entitlements' && (
        <div className="owner-panel-section">
          <div className="owner-panel-header">
            <div>
              <h3>User Entitlement Management</h3>
              <p>Inspect Discord user accounts, grant promotional VIP tiers, or revoke entitlements.</p>
            </div>
          </div>

          <div className="entitlements-two-col">
            {/* User Search & Card */}
            <div className="entitlement-card">
              <h4>1. Inspect User Identity</h4>
              <form onSubmit={handleSearchUser} className="user-search-form">
                <input
                  type="text"
                  placeholder="Enter Discord Snowflake ID or Username..."
                  value={userSearchQuery}
                  onChange={e => setUserSearchQuery(e.target.value)}
                />
                <button type="submit" className="primary-button" disabled={searchingUser}>
                  <Search size={14} />
                  <span>{searchingUser ? 'Searching...' : 'Inspect User'}</span>
                </button>
              </form>

              {searchedUser && (
                <div className="inspected-user-box">
                  <div className="user-profile-row">
                    {searchedUser.avatar_url && (
                      <img src={searchedUser.avatar_url} alt="" className="user-avatar-img" />
                    )}
                    <div>
                      <strong className="user-title">{searchedUser.username || searchedUser.user_id}</strong>
                      <span className="user-snowflake">ID: {searchedUser.user_id}</span>
                    </div>
                    <span className={`entitlement-badge ${searchedUser.current_tier || 'free'}`}>
                      {(searchedUser.current_tier || 'free').toUpperCase()}
                    </span>
                  </div>

                  <div className="user-detail-grid">
                    <div>
                      <span className="detail-lbl">Active Subscription:</span>
                      <strong>{searchedUser.is_active ? 'Yes (Active)' : 'No'}</strong>
                    </div>
                    <div>
                      <span className="detail-lbl">Expires:</span>
                      <strong>{searchedUser.expires_at ? new Date(searchedUser.expires_at).toLocaleDateString() : 'Never / Lifetime'}</strong>
                    </div>
                    <div>
                      <span className="detail-lbl">Granted By:</span>
                      <strong>{searchedUser.granted_by || 'System'}</strong>
                    </div>
                    <div>
                      <span className="detail-lbl">Last Reason:</span>
                      <strong>{searchedUser.reason || 'None recorded'}</strong>
                    </div>
                  </div>
                </div>
              )}
            </div>

            {/* Grant / Revoke Form */}
            <div className="entitlement-card">
              <h4>2. Apply Entitlement Grant</h4>
              <form onSubmit={handleUpdateEntitlement} className="entitlement-grant-form">
                <div className="form-group">
                  <label>Selected Tier:</label>
                  <select value={grantTier} onChange={e => setGrantTier(e.target.value)}>
                    <option value="free">Free Tier (Revoke Premium)</option>
                    <option value="premium">Rem Premium VIP</option>
                    <option value="creator_vip">Creator / Developer VIP (Lifetime)</option>
                  </select>
                </div>

                <div className="form-group">
                  <label>Duration:</label>
                  <select value={grantDays} onChange={e => setGrantDays(e.target.value)}>
                    <option value="7">7 Days (Promotional)</option>
                    <option value="30">30 Days (Standard Month)</option>
                    <option value="90">90 Days (Quarterly)</option>
                    <option value="365">365 Days (1 Year)</option>
                    <option value="0">Permanent / Lifetime (0 days)</option>
                  </select>
                </div>

                <div className="form-group">
                  <label>Mandatory Audit Reason:</label>
                  <input
                    type="text"
                    placeholder="e.g. Creator partner sponsorship, bug bounty reward"
                    value={grantReason}
                    onChange={e => setGrantReason(e.target.value)}
                    required
                  />
                </div>

                <button
                  type="submit"
                  className="primary-button grant-submit-btn"
                  disabled={updatingEntitlement || (!searchedUser && !userSearchQuery.trim())}
                >
                  <Zap size={14} />
                  <span>{updatingEntitlement ? 'Applying...' : 'Apply Entitlement Grant'}</span>
                </button>
              </form>
            </div>
          </div>
        </div>
      )}

      {/* TAB 3: Incidents & Audit Logs */}
      {activeTab === 'audit' && (
        <div className="owner-panel-section">
          {/* Recent Operational Incidents */}
          <div className="incidents-container">
            <div className="owner-panel-header">
              <div>
                <h3>Recent Operational Incidents ({incidents.length})</h3>
                <p>Playback errors, gateway reconnects, and node anomalies logged chronologically.</p>
              </div>
            </div>

            {incidents.length === 0 ? (
              <div className="empty-card">
                <CheckCircle2 size={24} color="#10b981" />
                <span>Zero unresolved operational incidents. Cluster health is 100%.</span>
              </div>
            ) : (
              <div className="incidents-list">
                {incidents.map(inc => (
                  <div key={inc.id || inc.correlation_id} className="incident-row">
                    <div className="incident-meta">
                      <span className={`severity-badge ${inc.severity || 'warning'}`}>
                        {inc.severity || 'WARNING'}
                      </span>
                      <span className="incident-time">
                        {inc.created_at ? new Date(inc.created_at).toLocaleString() : 'Recent'}
                      </span>
                      <span className="incident-corr">ID: {(inc.id || inc.correlation_id || '').slice(0, 12)}</span>
                    </div>
                    <div className="incident-msg">{inc.message || inc.error}</div>
                    <button
                      className="outline-button ack-btn"
                      onClick={() => handleAcknowledgeIncident(inc.id || inc.correlation_id)}
                    >
                      Acknowledge
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Audit Logs Table */}
          <div className="audit-logs-container" style={{ marginTop: 28 }}>
            <div className="owner-panel-header">
              <div>
                <h3>Administrative Audit Logs</h3>
                <p>Verifiable trail of all operator actions, entitlement grants, and configuration changes.</p>
              </div>
            </div>

            <div className="owner-table-card">
              <table className="owner-table">
                <thead>
                  <tr>
                    <th>Timestamp</th>
                    <th>Actor ID</th>
                    <th>Action</th>
                    <th>Target User</th>
                    <th>Reason / Details</th>
                  </tr>
                </thead>
                <tbody>
                  {auditLogs.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="empty-row">
                        No audit logs recorded yet.
                      </td>
                    </tr>
                  ) : (
                    auditLogs.map((log, idx) => (
                      <tr key={idx}>
                        <td className="muted-text">
                          {log.created_at ? new Date(log.created_at).toLocaleString() : 'N/A'}
                        </td>
                        <td className="code-font">{log.actor_id || log.admin_id || 'System'}</td>
                        <td>
                          <span className="action-pill">{log.action || 'UPDATE'}</span>
                        </td>
                        <td className="code-font">{log.target_id || log.target_user_id || '—'}</td>
                        <td>{log.reason || log.details || '—'}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* Disconnect VC Confirmation Modal */}
      {disconnectModalGuild && (
        <div className="modal-overlay" onClick={() => setDisconnectModalGuild(null)}>
          <div className="modal-content" onClick={e => e.stopPropagation()}>
            <div className="modal-header">
              <div className="modal-title-wrap">
                <AlertTriangle size={18} color="#ef4444" />
                <h3>Disconnect Rem from Voice</h3>
              </div>
            </div>
            <p className="modal-desc">
              Are you sure you want to disconnect Rem from server{' '}
              <strong>"{disconnectModalGuild.name}"</strong> (ID: {disconnectModalGuild.id})?
              Any ongoing music playback in #{disconnectModalGuild.voice_channel || 'voice'} will immediately stop.
            </p>
            <div className="modal-actions">
              <button
                className="danger-button"
                onClick={() => handleDisconnectGuild(disconnectModalGuild.id)}
              >
                Yes, Disconnect
              </button>
              <button
                className="outline-button"
                onClick={() => setDisconnectModalGuild(null)}
              >
                Cancel
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

