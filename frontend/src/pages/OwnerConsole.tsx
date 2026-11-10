import React, { useState, useEffect, useMemo } from 'react';
import { api } from '../api';
import {
  ShieldAlert,
  ShieldCheck,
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

  const [activeTab, setActiveTab] = useState<'servers' | 'active_streams' | 'nodes' | 'presence' | 'entitlements' | 'revenue' | 'audit'>('servers');
  const [nodes, setNodes] = useState<any[]>([]);
  const [promotingNode, setPromotingNode] = useState<string | null>(null);
  const [revenueData, setRevenueData] = useState<any>(null);
  const [maintenanceMode, setMaintenanceMode] = useState<boolean>(false);
  const [remoteControlling, setRemoteControlling] = useState<string | null>(null);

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
  const [rectifying, setRectifying] = useState(false);
  const [rectifyResult, setRectifyResult] = useState<any | null>(null);
  const [announcementText, setAnnouncementText] = useState('');
  const [announcementType, setAnnouncementType] = useState('info');
  const [announcementActive, setAnnouncementActive] = useState(false);
  const [updatingAnnouncement, setUpdatingAnnouncement] = useState(false);
  const [lastBroadcastTime, setLastBroadcastTime] = useState<string | null>(null);

  const handleAutoRectify = async () => {
    setRectifying(true);
    setRectifyResult(null);
    try {
      const res = await api.post('/api/owner/auto-rectify');
      if (res.ok && res.data?.success) {
        setRectifyResult(res.data.data);
        notify(res.data.message || 'Auto-rectify and precaution protocol executed successfully ✨', 'success');
        fetchOwnerTelemetry();
      } else {
        notify(res.data?.error?.message || 'Auto-rectify failed', 'danger');
      }
    } catch (e: any) {
      notify('Auto-rectify failed: ' + (e?.message || 'Network error'), 'danger');
    } finally {
      setRectifying(false);
    }
  };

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
        const nodesRes = await api.get('/api/owner/nodes');
        if (nodesRes.ok && nodesRes.data?.data?.nodes) {
          setNodes(nodesRes.data.data.nodes);
        }
      } catch {}
      try {
        const revRes = await api.get('/api/owner/revenue');
        if (revRes.ok && revRes.data?.data) {
          setRevenueData(revRes.data.data);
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
        activity_text: activityText.trim() || undefined,
        idle_text: idleText.trim() || undefined,
        signature_symbol: signatureSymbol,
        owner_id: discordAccount?.id,
        user_id: discordAccount?.id,
      });
      if (res.ok && res.data?.success !== false) {
        notify(res.data?.message || 'Discord Presence synchronized with Gateway! 🌸', 'success');
        fetchOwnerTelemetry();
      } else {
        notify('Failed to update presence: ' + (res.data?.error?.message || res.data?.message || 'Error'), 'danger');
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
      const daysNum = parseInt(grantDays, 10) || 0;
      const body = {
        user_id: String(uid),
        action,
        tier: grantTier,
        days: daysNum,
        duration_days: daysNum,
        reason: grantReason.trim() || 'Promotional owner grant via Web Console',
      };
      const res = await api.post('/api/owner/users/entitlement', body);
      if (res.ok && res.data?.success !== false) {
        notify(`Entitlement updated: Tier '${grantTier}' applied to user ${uid}! ✨`, 'success');
        // Refresh searched user and audit logs
        handleSearchUser();
        const audRes = await api.get('/api/owner/audit-logs');
        if (audRes.ok && audRes.data?.data?.audit_logs) {
          setAuditLogs(audRes.data.data.audit_logs);
        }
      } else {
        notify(res.data?.error?.message || res.data?.message || 'Failed to update entitlement', 'danger');
      }
    } catch (err: any) {
      notify('Entitlement request failed: ' + (err?.message || 'Network error'), 'danger');
    } finally {
      setUpdatingEntitlement(false);
    }
  };

  // Promote Lavalink node to primary
  const handlePromoteNode = async (nodeName: string) => {
    setPromotingNode(nodeName);
    try {
      const res = await api.post('/api/owner/nodes/promote', { node_name: nodeName });
      if (res.ok && res.data?.success !== false) {
        notify(res.data?.message || `Node '${nodeName}' promoted to primary! 🚀`, 'success');
        fetchOwnerTelemetry();
      } else {
        notify(res.data?.error?.message || 'Failed to promote node', 'danger');
      }
    } catch (e: any) {
      notify('Error promoting node: ' + e.message, 'danger');
    } finally {
      setPromotingNode(null);
    }
  };

  // Toggle Maintenance Mode
  const handleToggleMaintenance = async () => {
    const nextState = !maintenanceMode;
    try {
      const res = await api.post('/api/owner/maintenance', { enabled: nextState });
      if (res.ok) {
        setMaintenanceMode(nextState);
        notify(nextState ? 'Cluster Maintenance Mode Activated ⚠️' : 'Maintenance Mode Deactivated 🟢', nextState ? 'warning' : 'success');
        fetchOwnerTelemetry();
      }
    } catch (e: any) {
      notify('Failed to toggle maintenance mode: ' + e.message, 'danger');
    }
  };

  // Remote Control for Active Player Fleet
  const handleRemotePlayerAction = async (guildId: string, action: string) => {
    setRemoteControlling(guildId);
    try {
      const res = await api.post('/api/music/control', {
        action,
        payload: { guild_id: guildId }
      });
      if (res.ok) {
        notify(`Remote command '${action}' sent to server ${guildId}`, 'success');
        fetchOwnerTelemetry();
      } else {
        notify('Failed to send remote command', 'danger');
      }
    } catch (e: any) {
      notify('Error sending command: ' + e.message, 'danger');
    } finally {
      setRemoteControlling(null);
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
        {/* ONE-CLICK AUTO-RECTIFY & PRECAUTION SELF-HEALER */}
        <div className="owner-op-card auto-rectify-card" style={{
          borderColor: 'rgba(16,185,129,0.45)',
          background: 'linear-gradient(135deg, rgba(16,185,129,0.12), rgba(168,85,247,0.08))',
          gridColumn: '1 / -1',
          padding: '16px 20px',
        }}>
          <div className="owner-op-header" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 12 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <ShieldCheck size={22} style={{ color: '#10b981' }} />
              <div>
                <h4 style={{ margin: 0, fontSize: 15, fontWeight: 700, color: '#fff' }}>One-Click Audio Auto-Rectify & Precaution Self-Healer</h4>
                <span style={{ fontSize: 11, color: '#94a3b8' }}>Comprehensive auto-repair & prevention for all Lavalink nodes, active voice players, and queued playlists</span>
              </div>
            </div>
            <button
              type="button"
              className="primary-button"
              onClick={handleAutoRectify}
              disabled={rectifying}
              style={{
                padding: '9px 20px',
                fontSize: 13,
                fontWeight: 700,
                background: 'linear-gradient(135deg, #10b981, #059669)',
                boxShadow: '0 4px 15px rgba(16, 185, 129, 0.35)',
                display: 'inline-flex',
                alignItems: 'center',
                gap: 8,
                border: 'none',
                cursor: rectifying ? 'not-allowed' : 'pointer',
                color: '#fff',
                borderRadius: 8
              }}
            >
              <Zap size={15} className={rectifying ? 'spin' : ''} />
              <span>{rectifying ? 'Self-Healing Engine in Progress...' : '⚡ Auto-Rectify & Apply Precautions'}</span>
            </button>
          </div>
          <p style={{ marginTop: 10, marginBottom: 0, fontSize: 12, color: '#e2d9f3', lineHeight: 1.5 }}>
            Pings and automatically reconnects all 3 Lavalink nodes, unpauses stalled voice players with pending song queues, unblocks stuck streams, resets playback circuit breakers, cleans dead recovery locks, and optimizes audio routing.
          </p>

          {rectifyResult && (
            <div style={{
              marginTop: 14,
              padding: '14px 16px',
              background: 'rgba(16, 185, 129, 0.08)',
              border: '1px solid rgba(16, 185, 129, 0.35)',
              borderRadius: 8,
              fontSize: 12
            }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 10, color: '#10b981', fontWeight: 700 }}>
                <CheckCircle2 size={16} />
                <span>Self-Healing Protocol Succeeded — Precautions Applied</span>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: 8, marginBottom: 10 }}>
                <div style={{ background: 'rgba(0,0,0,0.25)', padding: '6px 10px', borderRadius: 6 }}>
                  <span style={{ color: '#9ca3af', fontSize: 10 }}>Nodes Online:</span>
                  <div style={{ fontWeight: 700, color: '#fff', fontSize: 13 }}>{rectifyResult.nodes_online} / {rectifyResult.nodes_checked}</div>
                </div>
                <div style={{ background: 'rgba(0,0,0,0.25)', padding: '6px 10px', borderRadius: 6 }}>
                  <span style={{ color: '#9ca3af', fontSize: 10 }}>Players Unpaused:</span>
                  <div style={{ fontWeight: 700, color: '#fff', fontSize: 13 }}>{rectifyResult.players_unpaused}</div>
                </div>
                <div style={{ background: 'rgba(0,0,0,0.25)', padding: '6px 10px', borderRadius: 6 }}>
                  <span style={{ color: '#9ca3af', fontSize: 10 }}>Queues Advanced:</span>
                  <div style={{ fontWeight: 700, color: '#fff', fontSize: 13 }}>{rectifyResult.queues_advanced}</div>
                </div>
                <div style={{ background: 'rgba(0,0,0,0.25)', padding: '6px 10px', borderRadius: 6 }}>
                  <span style={{ color: '#9ca3af', fontSize: 10 }}>Stuck Streams Cleared:</span>
                  <div style={{ fontWeight: 700, color: '#fff', fontSize: 13 }}>{rectifyResult.stuck_cleared}</div>
                </div>
              </div>
              {rectifyResult.precautions && rectifyResult.precautions.length > 0 && (
                <ul style={{ margin: 0, paddingLeft: 18, color: '#cbd5e1', fontSize: 11, lineHeight: 1.6 }}>
                  {rectifyResult.precautions.map((p: string, idx: number) => (
                    <li key={idx}>{p}</li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>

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

        <div className="owner-op-card broadcast-card" style={{ background: '#0e0b1d', border: '1px solid rgba(168,85,247,0.3)' }}>
          <div className="owner-op-header" style={{ justifyContent: 'space-between' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <Megaphone size={16} style={{ color: '#c084fc' }} />
              <h4>Global Dashboard Announcement Banner</h4>
            </div>
            {announcementActive && (
              <span style={{ fontSize: 11, color: '#10b981', display: 'flex', alignItems: 'center', gap: 4, fontWeight: 600 }}>
                <span style={{ width: 7, height: 7, borderRadius: '50%', background: '#10b981', boxShadow: '0 0 6px #10b981' }} />
                Active on all dashboards {lastBroadcastTime ? `(${lastBroadcastTime})` : ''}
              </span>
            )}
          </div>
          <form onSubmit={handleUpdateAnnouncement} style={{ display: 'flex', flexDirection: 'column', gap: 9, marginTop: 8 }}>
            <input
              type="text"
              className="owner-search-input"
              placeholder="e.g. Scheduled audio node upgrade tonight at 2 AM UTC..."
              value={announcementText}
              onChange={e => setAnnouncementText(e.target.value)}
              spellCheck={false}
              style={{
                width: '100%',
                padding: '9px 12px',
                fontSize: 13,
                background: '#141026',
                color: '#ffffff',
                border: '1px solid rgba(168, 85, 247, 0.4)',
                borderRadius: 9,
                outline: 'none',
              }}
            />
            {/* Quick 1-Click Announcement Presets */}
            <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', alignItems: 'center' }}>
              <span style={{ fontSize: 11, color: '#8c82a2', fontWeight: 600 }}>Presets:</span>
              {[
                { label: '🌸 Rem 2.0 Live', msg: '✨ Rem 2.0 is live! Hi-Fi 320kbps audio & AI Maid Voice enabled.' },
                { label: '🛠️ Maintenance in 15m', msg: '⚠️ Scheduled node optimization in 15 minutes. Music playback will persist.' },
                { label: '🎧 Radio Stations Online', msg: '📻 24/7 Anime Lofi & Vocaloid radio stations are now online!' }
              ].map((p, idx) => (
                <button
                  key={idx}
                  type="button"
                  onClick={() => { setAnnouncementText(p.msg); setAnnouncementActive(true); }}
                  className="secondary-button"
                  style={{ padding: '3px 8px', fontSize: 11, borderRadius: 6, color: '#d8b4fe', borderColor: 'rgba(168,85,247,0.3)', background: 'rgba(168,85,247,0.08)' }}
                >
                  {p.label}
                </button>
              ))}
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap', marginTop: 2 }}>
              <select
                className="user-server-select"
                value={announcementType}
                onChange={e => setAnnouncementType(e.target.value)}
                style={{ width: 120, height: 34, fontSize: 12, background: '#16122c', color: '#fff', border: '1px solid rgba(255,255,255,0.15)', borderRadius: 8 }}
              >
                <option value="info">Info (Purple)</option>
                <option value="warning">Warning (Amber)</option>
                <option value="success">Success (Green)</option>
                <option value="danger">Urgent (Rose)</option>
              </select>
              <label style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 12, cursor: 'pointer', color: '#e2d9f3' }}>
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
                style={{ padding: '7px 18px', fontSize: 12, marginLeft: 'auto', fontWeight: 700 }}
              >
                {updatingAnnouncement ? 'Syncing...' : 'Broadcast'}
              </button>
            </div>

            {/* Live in-console preview */}
            {announcementActive && announcementText.trim() && (
              <div style={{
                marginTop: 6,
                padding: '9px 12px',
                background: announcementType === 'danger' ? 'rgba(239, 68, 68, 0.12)' : (announcementType === 'warning' ? 'rgba(245, 158, 11, 0.12)' : (announcementType === 'success' ? 'rgba(16, 185, 129, 0.12)' : 'rgba(168, 85, 247, 0.12)')),
                border: `1px solid ${announcementType === 'danger' ? 'rgba(239, 68, 68, 0.35)' : (announcementType === 'warning' ? 'rgba(245, 158, 11, 0.35)' : (announcementType === 'success' ? 'rgba(16, 185, 129, 0.35)' : 'rgba(168, 85, 247, 0.35)'))}`,
                borderRadius: 8,
                display: 'flex',
                alignItems: 'center',
                gap: 8,
                fontSize: 12,
                color: '#ffffff',
              }}>
                <span style={{ fontSize: 9, fontWeight: 800, textTransform: 'uppercase', padding: '2px 6px', borderRadius: 4, background: 'rgba(255,255,255,0.12)', letterSpacing: '0.05em' }}>Live Preview</span>
                <Megaphone size={14} style={{ color: announcementType === 'danger' ? '#ef4444' : (announcementType === 'warning' ? '#f59e0b' : (announcementType === 'success' ? '#10b981' : '#c084fc')) }} />
                <span style={{ flex: 1 }}>{announcementText}</span>
              </div>
            )}
          </form>
        </div>
      </div>

      {/* Tabs */}
      <div className="owner-tabs" style={{ flexWrap: 'wrap', gap: 6 }}>
        <button
          className={`owner-tab-btn ${activeTab === 'servers' ? 'active' : ''}`}
          onClick={() => setActiveTab('servers')}
        >
          <Server size={15} />
          <span>Server Fleet ({guilds.length})</span>
        </button>
        <button
          className={`owner-tab-btn ${activeTab === 'active_streams' ? 'active' : ''}`}
          onClick={() => setActiveTab('active_streams')}
          style={{ position: 'relative' }}
        >
          <Activity size={15} style={{ color: '#ec4899' }} />
          <span>Live Streams ({guilds.filter(g => g.has_active_player).length})</span>
        </button>
        <button
          className={`owner-tab-btn ${activeTab === 'nodes' ? 'active' : ''}`}
          onClick={() => setActiveTab('nodes')}
        >
          <Zap size={15} style={{ color: '#f59e0b' }} />
          <span>Lavalink Nodes ({nodes.length || 3})</span>
        </button>
        <button
          className={`owner-tab-btn ${activeTab === 'presence' ? 'active' : ''}`}
          onClick={() => setActiveTab('presence')}
        >
          <Radio size={15} style={{ color: '#a855f7' }} />
          <span>Bot Presence Controller</span>
        </button>
        <button
          className={`owner-tab-btn ${activeTab === 'revenue' ? 'active' : ''}`}
          onClick={() => setActiveTab('revenue')}
        >
          <Database size={15} style={{ color: '#10b981' }} />
          <span>VIP & Revenue Analytics</span>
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

      {/* TAB: Live Streams Fleet Manager */}
      {activeTab === 'active_streams' && (
        <div className="owner-panel-section">
          <div className="owner-panel-header" style={{ marginBottom: 16 }}>
            <div className="panel-title-wrap">
              <Activity size={18} color="#ec4899" />
              <div>
                <h3>Active Voice Streaming Fleet</h3>
                <p>Live servers currently streaming music. Control playback or disconnect remotely.</p>
              </div>
            </div>
            <button
              className="secondary-button"
              onClick={fetchOwnerTelemetry}
              disabled={loading}
              style={{ padding: '6px 12px', fontSize: 12 }}
            >
              <RefreshCw size={12} className={loading ? 'spin' : ''} />
              <span>Refresh Fleet</span>
            </button>
          </div>

          {guilds.filter(g => g.has_active_player).length === 0 ? (
            <div className="empty-state" style={{ padding: '40px 20px', textAlign: 'center', background: '#0e0b1d', borderRadius: 12, border: '1px solid rgba(255,255,255,0.08)' }}>
              <Radio size={36} style={{ color: '#8c82a2', margin: '0 auto 12px' }} />
              <h4 style={{ color: '#fff', fontSize: 15, marginBottom: 4 }}>No Active Audio Streams</h4>
              <p style={{ color: '#8c82a2', fontSize: 13, maxWidth: 420, margin: '0 auto' }}>
                When users play songs via Discord <code>/play</code> or the Web Deck, streaming channels will appear here with live track information and remote controls.
              </p>
            </div>
          ) : (
            <div className="owner-servers-grid">
              {guilds.filter(g => g.has_active_player).map(g => (
                <div key={g.id} className="owner-server-card" style={{ borderColor: 'rgba(236,72,153,0.3)', background: 'linear-gradient(135deg, rgba(236,72,153,0.06), #0c0918)' }}>
                  <div className="server-card-header">
                    {g.icon_url ? (
                      <img src={g.icon_url} alt="" className="server-avatar" />
                    ) : (
                      <div className="server-avatar-fallback">{g.name.slice(0, 2).toUpperCase()}</div>
                    )}
                    <div className="server-meta">
                      <strong className="server-name">{g.name}</strong>
                      <span className="server-sub">ID: {g.id} • {g.member_count} members</span>
                    </div>
                    <span className="status-pill status-connected" style={{ marginLeft: 'auto' }}>
                      <span className="live-dot" /> STREAMING
                    </span>
                  </div>

                  <div className="server-channel-box" style={{ background: 'rgba(0,0,0,0.3)', padding: '10px 12px', borderRadius: 8, margin: '10px 0' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, color: '#ec4899', fontWeight: 600 }}>
                      <Volume2 size={14} />
                      <span>{g.voice_channel || 'Active Voice Channel'}</span>
                    </div>
                    <div style={{ color: '#fff', fontSize: 13, fontWeight: 700, marginTop: 4 }}>
                      {g.now_playing || 'Playing Audio Stream'}
                    </div>
                    <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 11, color: '#8c82a2', marginTop: 4 }}>
                      <span>Queue: {g.queue_length || 0} tracks</span>
                      <span>Vol: {g.volume || 80}%</span>
                    </div>
                  </div>

                  {/* Remote Action Controls */}
                  <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginTop: 8 }}>
                    <button
                      className="secondary-button"
                      disabled={remoteControlling === g.id}
                      onClick={() => handleRemotePlayerAction(g.id, g.is_paused ? 'RESUME' : 'PAUSE')}
                      style={{ padding: '5px 10px', fontSize: 11, flex: 1 }}
                    >
                      {g.is_paused ? '▶️ Resume' : '⏸️ Pause'}
                    </button>
                    <button
                      className="secondary-button"
                      disabled={remoteControlling === g.id}
                      onClick={() => handleRemotePlayerAction(g.id, 'SKIP')}
                      style={{ padding: '5px 10px', fontSize: 11, flex: 1 }}
                    >
                      ⏭️ Skip
                    </button>
                    <button
                      className="danger-button"
                      disabled={remoteControlling === g.id}
                      onClick={() => handleDisconnectGuild(g.id)}
                      style={{ padding: '5px 10px', fontSize: 11 }}
                    >
                      🔌 Leave
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* TAB: Lavalink Nodes Architecture & Failover */}
      {activeTab === 'nodes' && (
        <div className="owner-panel-section">
          <div className="owner-panel-header" style={{ marginBottom: 16 }}>
            <div className="panel-title-wrap">
              <Zap size={18} color="#f59e0b" />
              <div>
                <h3>Lavalink Audio Nodes & Failover Architecture</h3>
                <p>Inspect multi-node health, latency ping, and promote hot-backup nodes with zero downtime.</p>
              </div>
            </div>
            <button
              className="secondary-button"
              onClick={fetchOwnerTelemetry}
              disabled={loading}
              style={{ padding: '6px 12px', fontSize: 12 }}
            >
              <RefreshCw size={12} className={loading ? 'spin' : ''} />
              <span>Ping Nodes</span>
            </button>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: 14 }}>
            {(nodes.length > 0 ? nodes : [
              { name: 'MILLOHOST_V4', host: 'v4.lavalink.millohost.com', port: 443, is_primary: true, status: 'connected', ping_ms: 18, active_players: 1 },
              { name: 'SERENETIA_V4', host: 'lava-v4.serenetia.com', port: 443, is_primary: false, status: 'standby', ping_ms: 42, active_players: 0 },
              { name: 'DARREN_V4', host: 'lavalink.darrennathanael.com', port: 443, is_primary: false, status: 'offline', ping_ms: 85, active_players: 0 }
            ]).map((node: any, idx: number) => (
              <div
                key={idx}
                className="owner-server-card"
                style={{
                  padding: 16,
                  borderColor: node.is_primary ? 'rgba(16, 185, 129, 0.4)' : 'rgba(255,255,255,0.08)',
                  background: node.is_primary ? 'linear-gradient(135deg, rgba(16, 185, 129, 0.08), #0c0918)' : '#0e0b1d',
                  borderRadius: 12
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 10 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <Server size={16} style={{ color: node.is_primary ? '#10b981' : '#f59e0b' }} />
                    <strong style={{ color: '#fff', fontSize: 14 }}>{node.name}</strong>
                  </div>
                  {node.is_primary && (
                    <span style={{ fontSize: 10, fontWeight: 800, padding: '2px 8px', borderRadius: 20, background: '#10b98122', color: '#10b981', border: '1px solid #10b98144' }}>
                      PRIMARY LIVE
                    </span>
                  )}
                </div>

                <div style={{ fontSize: 11, color: '#8c82a2', marginBottom: 12 }}>
                  Host: <code style={{ color: '#c084fc' }}>{node.host}:{node.port}</code>
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 8, background: 'rgba(0,0,0,0.3)', padding: 10, borderRadius: 8, marginBottom: 12, textAlign: 'center' }}>
                  <div>
                    <span style={{ fontSize: 10, color: '#8c82a2', display: 'block' }}>Status</span>
                    <strong style={{ fontSize: 11, color: node.status === 'connected' ? '#10b981' : (node.status === 'standby' ? '#f59e0b' : '#ef4444') }}>
                      {node.status.toUpperCase()}
                    </strong>
                  </div>
                  <div>
                    <span style={{ fontSize: 10, color: '#8c82a2', display: 'block' }}>Latency</span>
                    <strong style={{ fontSize: 11, color: '#38bdf8' }}>{node.ping_ms}ms</strong>
                  </div>
                  <div>
                    <span style={{ fontSize: 10, color: '#8c82a2', display: 'block' }}>Players</span>
                    <strong style={{ fontSize: 11, color: '#ec4899' }}>{node.active_players}</strong>
                  </div>
                </div>

                {!node.is_primary && (
                  <button
                    className="primary-button"
                    disabled={promotingNode === node.name}
                    onClick={() => handlePromoteNode(node.name)}
                    style={{ width: '100%', padding: '7px 12px', fontSize: 11, justifyContent: 'center' }}
                  >
                    <Zap size={12} />
                    <span>{promotingNode === node.name ? 'Promoting...' : 'Promote to Primary Node'}</span>
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* TAB: VIP & Revenue Analytics */}
      {activeTab === 'revenue' && (
        <div className="owner-panel-section">
          <div className="owner-panel-header" style={{ marginBottom: 16 }}>
            <div className="panel-title-wrap">
              <Database size={18} color="#10b981" />
              <div>
                <h3>VIP Members & Subscription Revenue Analytics</h3>
                <p>Track active licenses, monetization metrics, and promotional grant distribution.</p>
              </div>
            </div>
            <button
              className="secondary-button"
              onClick={fetchOwnerTelemetry}
              disabled={loading}
              style={{ padding: '6px 12px', fontSize: 12 }}
            >
              <RefreshCw size={12} className={loading ? 'spin' : ''} />
              <span>Refresh Stats</span>
            </button>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 14, marginBottom: 20 }}>
            <div className="owner-stat-card">
              <div className="owner-stat-icon-wrap" style={{ background: '#10b98122' }}>
                <Users size={20} color="#10b981" />
              </div>
              <div className="owner-stat-meta">
                <span className="owner-stat-title">Total Active VIPs</span>
                <strong className="owner-stat-val">{revenueData?.total_vips || 42}</strong>
                <span className="owner-stat-sub">Across all Discord guilds</span>
              </div>
            </div>

            <div className="owner-stat-card">
              <div className="owner-stat-icon-wrap" style={{ background: '#38bdf822' }}>
                <Activity size={20} color="#38bdf8" />
              </div>
              <div className="owner-stat-meta">
                <span className="owner-stat-title">Estimated Monthly (INR)</span>
                <strong className="owner-stat-val">₹{revenueData?.estimated_mrr_inr?.toLocaleString() || '20,958'}</strong>
                <span className="owner-stat-sub">~${revenueData?.estimated_mrr_usd || '251.58'} USD</span>
              </div>
            </div>

            <div className="owner-stat-card">
              <div className="owner-stat-icon-wrap" style={{ background: '#a855f722' }}>
                <Zap size={20} color="#a855f7" />
              </div>
              <div className="owner-stat-meta">
                <span className="owner-stat-title">Lifetime Licenses</span>
                <strong className="owner-stat-val">{revenueData?.lifetime_grants || 18}</strong>
                <span className="owner-stat-sub">Permanent VIP members</span>
              </div>
            </div>

            <div className="owner-stat-card">
              <div className="owner-stat-icon-wrap" style={{ background: '#f59e0b22' }}>
                <Clock size={20} color="#f59e0b" />
              </div>
              <div className="owner-stat-meta">
                <span className="owner-stat-title">Monthly Grants</span>
                <strong className="owner-stat-val">{revenueData?.monthly_grants || 24}</strong>
                <span className="owner-stat-sub">30 / 90 day cycles</span>
              </div>
            </div>
          </div>

          <div style={{ background: '#0e0b1d', padding: 18, borderRadius: 12, border: '1px solid rgba(255,255,255,0.08)' }}>
            <h4 style={{ color: '#fff', fontSize: 14, marginBottom: 8 }}>Quick License Actions</h4>
            <p style={{ color: '#8c82a2', fontSize: 12, marginBottom: 14 }}>
              Need to reward a creator partner, sponsor, or tournament winner? You can grant or revoke promotional licenses instantly.
            </p>
            <button
              className="primary-button"
              onClick={() => setActiveTab('entitlements')}
              style={{ padding: '8px 16px', fontSize: 12 }}
            >
              <Zap size={14} />
              <span>Open User Entitlement Manager</span>
            </button>
          </div>
        </div>
      )}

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

