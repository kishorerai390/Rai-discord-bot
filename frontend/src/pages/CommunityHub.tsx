import React, { useState, useEffect } from 'react';
import {
  Users,
  Play,
  Heart,
  ThumbsUp,
  Share2,
  Sparkles,
  Music2,
  TrendingUp,
  Plus,
  Radio,
  Flame,
  ListPlus,
  Headphones,
  History,
  RefreshCw
} from 'lucide-react';
import { api } from '../api';

interface CommunityHubProps {
  currentGuild: any;
  liveSession: any;
  onPlayQuery: (query: string) => void;
  notify: (msg: string, type?: 'info' | 'success' | 'warning' | 'music' | 'danger') => void;
}

export const CommunityHub: React.FC<CommunityHubProps> = ({
  currentGuild,
  liveSession,
  onPlayQuery,
  notify,
}) => {
  const [activeTab, setActiveTab] = useState<'queue' | 'playlists' | 'listeners' | 'history'>('queue');
  const [newRequestQuery, setNewRequestQuery] = useState('');
  const [playlists, setPlaylists] = useState<any[]>([]);
  const [recentHistory, setRecentHistory] = useState<any[]>([]);
  const [loadingPlaylists, setLoadingPlaylists] = useState<boolean>(false);
  const [loadingHistory, setLoadingHistory] = useState<boolean>(false);

  const currentTrack = liveSession?.current_track;
  const liveQueue: any[] = Array.isArray(liveSession?.queue) ? liveSession.queue : [];
  const voiceListeners: any[] = Array.isArray(liveSession?.listeners) ? liveSession.listeners : [];

  const fetchPlaylists = async () => {
    setLoadingPlaylists(true);
    try {
      const gid = currentGuild?.id || '';
      const res = await api.get(`/api/music/playlists?guild_id=${gid}`);
      if (res.ok && res.data) {
        const list = res.data.playlists || res.data.data?.playlists || [];
        setPlaylists(list);
      }
    } catch {
      // Graceful fallback
    } finally {
      setLoadingPlaylists(false);
    }
  };

  const fetchHistory = async () => {
    setLoadingHistory(true);
    try {
      const gid = currentGuild?.id || '';
      const res = await api.get(`/api/music/history?guild_id=${gid}`);
      if (res.ok && res.data) {
        const hist = res.data.history || res.data.data?.history || [];
        setRecentHistory(hist);
      }
    } catch {
      // Graceful fallback
    } finally {
      setLoadingHistory(false);
    }
  };

  useEffect(() => {
    if (activeTab === 'playlists') fetchPlaylists();
    if (activeTab === 'history') fetchHistory();
  }, [activeTab, currentGuild?.id]);

  const handleAddCommunityRequest = (e: React.FormEvent) => {
    e.preventDefault();
    const q = newRequestQuery.trim();
    if (!q) return;
    onPlayQuery(q);
    notify(`Enqueued "${q}" directly into voice channel!`, 'success');
    setNewRequestQuery('');
  };

  return (
    <div className="community-hub-container" style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      {/* Hero Banner */}
      <section
        className="panel"
        style={{
          background: 'linear-gradient(135deg, rgba(168, 85, 247, 0.15), rgba(236, 72, 153, 0.08))',
          borderColor: 'rgba(168, 85, 247, 0.3)',
          padding: 24,
          borderRadius: 16,
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: 16 }}>
          <div>
            <div style={{ display: 'inline-flex', alignItems: 'center', gap: 6, padding: '4px 10px', borderRadius: 20, background: 'rgba(168, 85, 247, 0.2)', color: '#c084fc', fontSize: 11, fontWeight: 700, marginBottom: 10 }}>
              <Users size={13} /> {currentGuild?.name || 'Discord Server'} • COMMUNITY HUB
            </div>
            <h2 style={{ fontSize: 24, fontWeight: 800, color: '#fff', margin: '0 0 8px 0' }}>
              Server Soundtrack & Shared Playlists
            </h2>
            <p style={{ color: '#a49cb8', fontSize: 13, margin: 0, maxWidth: 640, lineHeight: 1.6 }}>
              Explore the live server queue, suggest tracks directly into voice, browse saved community playlists, and see who is listening in #{liveSession?.voice_channel_name || 'voice'}.
            </p>
          </div>

          <div style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
            <div style={{ background: 'rgba(255,255,255,0.06)', padding: '8px 14px', borderRadius: 10, border: '1px solid rgba(255,255,255,0.1)', textAlign: 'center' }}>
              <div style={{ fontSize: 11, color: '#a49cb8' }}>Voice Room</div>
              <div style={{ fontSize: 14, fontWeight: 700, color: '#c084fc' }}>
                #{liveSession?.voice_channel_name || 'Not Connected'}
              </div>
            </div>
          </div>
        </div>

        {/* Tab Navigation */}
        <div style={{ display: 'flex', gap: 8, marginTop: 22, borderBottom: '1px solid rgba(255,255,255,0.08)', paddingBottom: 10 }}>
          {[
            { id: 'queue', label: 'Live Queue & Request', icon: ThumbsUp },
            { id: 'playlists', label: 'Server Playlists', icon: Music2 },
            { id: 'listeners', label: 'Voice Listeners', icon: Headphones },
            { id: 'history', label: 'Recent Stream History', icon: History },
          ].map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id as any)}
                style={{
                  background: active ? 'linear-gradient(135deg, rgba(168, 85, 247, 0.25), rgba(236, 72, 153, 0.2))' : 'rgba(255,255,255,0.04)',
                  border: active ? '1px solid rgba(168, 85, 247, 0.5)' : '1px solid rgba(255,255,255,0.06)',
                  color: active ? '#fff' : '#a49cb8',
                  padding: '8px 16px',
                  borderRadius: 10,
                  fontSize: 12,
                  fontWeight: 600,
                  cursor: 'pointer',
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: 6,
                  transition: 'all 0.15s ease',
                }}
              >
                <Icon size={14} style={{ color: active ? '#c084fc' : undefined }} />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>
      </section>

      {/* Tab 1: Live Queue & Request */}
      {activeTab === 'queue' && (
        <section className="panel" style={{ padding: 20 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16, flexWrap: 'wrap', gap: 12 }}>
            <div>
              <h3 style={{ margin: 0, fontSize: 16, fontWeight: 700, color: '#fff' }}>Queue Song to Voice Channel</h3>
              <p style={{ margin: '4px 0 0 0', fontSize: 12, color: '#a49cb8' }}>Songs requested here are enqueued directly into Rem's voice playback stream.</p>
            </div>

            <form onSubmit={handleAddCommunityRequest} style={{ display: 'flex', gap: 8 }}>
              <input
                type="text"
                placeholder="Song title, artist, or YouTube/Spotify URL..."
                value={newRequestQuery}
                onChange={(e) => setNewRequestQuery(e.target.value)}
                style={{
                  background: 'rgba(255,255,255,0.06)',
                  border: '1px solid rgba(255,255,255,0.12)',
                  borderRadius: 8,
                  padding: '8px 14px',
                  color: '#fff',
                  fontSize: 13,
                  width: 280,
                  outline: 'none',
                }}
              />
              <button type="submit" className="primary-button" style={{ padding: '8px 16px', fontSize: 12 }}>
                <Plus size={14} /> Enqueue
              </button>
            </form>
          </div>

          {/* Currently Streaming Track */}
          {currentTrack && (
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                padding: '12px 16px',
                background: 'linear-gradient(135deg, rgba(168, 85, 247, 0.1), rgba(236, 72, 153, 0.05))',
                border: '1px solid rgba(168, 85, 247, 0.3)',
                borderRadius: 12,
                marginBottom: 14,
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
                <img
                  src={currentTrack.thumbnail || '/public/rem_avatar_static.png'}
                  alt={currentTrack.title}
                  style={{ width: 44, height: 44, borderRadius: 8, objectFit: 'cover' }}
                />
                <div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <strong style={{ fontSize: 14, color: '#fff' }}>{currentTrack.title}</strong>
                    <span style={{ fontSize: 10, padding: '2px 8px', borderRadius: 4, background: '#a855f7', color: '#fff', fontWeight: 700 }}>
                      NOW STREAMING
                    </span>
                  </div>
                  <div style={{ fontSize: 12, color: '#c4b5fd', marginTop: 2 }}>
                    {currentTrack.artist || currentTrack.author} • Requested by {currentTrack.requester_name || 'Member'}
                  </div>
                </div>
              </div>

              <span style={{ fontSize: 12, color: '#22c55e', fontWeight: 600 }}>● Live in #{liveSession?.voice_channel_name || 'Voice'}</span>
            </div>
          )}

          {/* Live Queue Items */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {liveQueue.length > 0 ? (
              liveQueue.map((track: any, idx: number) => (
                <div
                  key={track.id || idx}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    padding: '10px 14px',
                    background: 'rgba(255,255,255,0.03)',
                    border: '1px solid rgba(255,255,255,0.06)',
                    borderRadius: 10,
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                    <span style={{ fontSize: 12, fontWeight: 700, color: '#a49cb8', width: 24 }}>#{idx + 1}</span>
                    <div>
                      <div style={{ fontSize: 13, fontWeight: 600, color: '#fff' }}>{track.title}</div>
                      <div style={{ fontSize: 11, color: '#a49cb8' }}>{track.artist || track.author}</div>
                    </div>
                  </div>

                  <span style={{ fontSize: 11, color: '#8c82a2' }}>
                    {track.duration ? `${Math.floor(track.duration / 60)}:${String(track.duration % 60).padStart(2, '0')}` : ''}
                  </span>
                </div>
              ))
            ) : (
              <div style={{ textAlign: 'center', padding: '36px 16px', background: 'rgba(255,255,255,0.02)', borderRadius: 12, border: '1px dashed rgba(255,255,255,0.08)' }}>
                <Music2 size={28} style={{ color: '#a855f7', opacity: 0.6, marginBottom: 8 }} />
                <div style={{ fontSize: 13, fontWeight: 600, color: '#fff' }}>No Upcoming Songs in Queue</div>
                <div style={{ fontSize: 11, color: '#a49cb8', marginTop: 4 }}>
                  Use the request box above to add songs to the live voice channel.
                </div>
              </div>
            )}
          </div>
        </section>
      )}

      {/* Tab 2: Shared Server Playlists */}
      {activeTab === 'playlists' && (
        <section className="panel" style={{ padding: 20 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
            <h3 style={{ margin: 0, fontSize: 16, fontWeight: 700, color: '#fff' }}>Saved Server Playlists</h3>
            <button
              onClick={fetchPlaylists}
              disabled={loadingPlaylists}
              className="outline-button"
              style={{ padding: '6px 12px', fontSize: 11, display: 'flex', alignItems: 'center', gap: 6 }}
            >
              <RefreshCw size={12} className={loadingPlaylists ? 'animate-spin' : ''} /> Refresh
            </button>
          </div>

          {playlists.length > 0 ? (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(260px, 1fr))', gap: 14 }}>
              {playlists.map((pl: any, i: number) => (
                <div
                  key={pl.id || i}
                  style={{
                    background: 'rgba(255,255,255,0.03)',
                    border: '1px solid rgba(255,255,255,0.08)',
                    borderRadius: 12,
                    padding: 16,
                    display: 'flex',
                    flexDirection: 'column',
                    justifyContent: 'space-between',
                  }}
                >
                  <div>
                    <h4 style={{ margin: '0 0 4px 0', fontSize: 15, color: '#fff' }}>{pl.name}</h4>
                    <p style={{ margin: 0, fontSize: 11, color: '#a49cb8' }}>{pl.tracks?.length || pl.count || 0} tracks</p>
                  </div>

                  <div style={{ display: 'flex', gap: 8, marginTop: 14 }}>
                    <button
                      className="primary-button"
                      style={{ flex: 1, padding: '7px 12px', fontSize: 12, justifyContent: 'center' }}
                      onClick={() => {
                        onPlayQuery(pl.name);
                        notify(`Loaded playlist "${pl.name}" into voice! 🎵`, 'success');
                      }}
                    >
                      <Play size={13} fill="currentColor" /> Play in VC
                    </button>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div style={{ textAlign: 'center', padding: '36px 16px', background: 'rgba(255,255,255,0.02)', borderRadius: 12, border: '1px dashed rgba(255,255,255,0.08)' }}>
              <Music2 size={28} style={{ color: '#a855f7', opacity: 0.6, marginBottom: 8 }} />
              <div style={{ fontSize: 13, fontWeight: 600, color: '#fff' }}>No Server Playlists Saved Yet</div>
              <div style={{ fontSize: 11, color: '#a49cb8', marginTop: 4 }}>
                Save your active queue in Playlists & Library to share with other server members.
              </div>
            </div>
          )}
        </section>
      )}

      {/* Tab 3: Real Voice Listeners */}
      {activeTab === 'listeners' && (
        <section className="panel" style={{ padding: 20 }}>
          <h3 style={{ margin: '0 0 14px 0', fontSize: 16, fontWeight: 700, color: '#fff' }}>
            Connected Voice Listeners (#{liveSession?.voice_channel_name || 'Voice'})
          </h3>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {voiceListeners.length > 0 ? (
              voiceListeners.map((p: any, i: number) => {
                const isDeaf = p.is_deaf;
                const isMute = p.is_mute;
                const statusLabel = isDeaf ? 'Deafened 🔇' : isMute ? 'Muted 🎙️' : 'Listening 🎧';

                return (
                  <div
                    key={p.id || i}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      padding: '10px 14px',
                      background: 'rgba(255,255,255,0.03)',
                      border: '1px solid rgba(255,255,255,0.06)',
                      borderRadius: 10,
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                      <div
                        style={{
                          width: 32,
                          height: 32,
                          borderRadius: '50%',
                          background: 'linear-gradient(135deg, #a855f7, #6366f1)',
                          display: 'grid',
                          placeItems: 'center',
                          fontSize: 12,
                          fontWeight: 700,
                          color: '#fff',
                          overflow: 'hidden',
                        }}
                      >
                        {p.avatar ? (
                          <img src={p.avatar} alt={p.name} style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
                        ) : (
                          (p.name || 'U').slice(0, 2).toUpperCase()
                        )}
                      </div>
                      <div>
                        <div style={{ fontSize: 13, fontWeight: 600, color: '#fff' }}>{p.name}</div>
                        <div style={{ fontSize: 11, color: '#a49cb8' }}>{statusLabel}</div>
                      </div>
                    </div>

                    <span style={{ fontSize: 11, color: '#22c55e', fontWeight: 600 }}>Active in Voice</span>
                  </div>
                );
              })
            ) : (
              <div style={{ textAlign: 'center', padding: '36px 16px', background: 'rgba(255,255,255,0.02)', borderRadius: 12, border: '1px dashed rgba(255,255,255,0.08)' }}>
                <Headphones size={28} style={{ color: '#a855f7', opacity: 0.6, marginBottom: 8 }} />
                <div style={{ fontSize: 13, fontWeight: 600, color: '#fff' }}>No Active Voice Listeners</div>
                <div style={{ fontSize: 11, color: '#a49cb8', marginTop: 4 }}>
                  Connect to a Discord voice channel to listen synchronously with friends.
                </div>
              </div>
            )}
          </div>
        </section>
      )}

      {/* Tab 4: Real Recent Stream History */}
      {activeTab === 'history' && (
        <section className="panel" style={{ padding: 20 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
            <h3 style={{ margin: 0, fontSize: 16, fontWeight: 700, color: '#fff' }}>Recent Server Playback History</h3>
            <button
              onClick={fetchHistory}
              disabled={loadingHistory}
              className="outline-button"
              style={{ padding: '6px 12px', fontSize: 11, display: 'flex', alignItems: 'center', gap: 6 }}
            >
              <RefreshCw size={12} className={loadingHistory ? 'animate-spin' : ''} /> Refresh
            </button>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {recentHistory.length > 0 ? (
              recentHistory.map((track: any, idx: number) => (
                <div
                  key={idx}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    padding: '10px 14px',
                    background: 'rgba(255,255,255,0.03)',
                    border: '1px solid rgba(255,255,255,0.06)',
                    borderRadius: 10,
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                    <button
                      onClick={() => {
                        onPlayQuery(track.url || `${track.title} ${track.artist || track.author}`);
                        notify(`Replaying "${track.title}" in voice!`, 'music');
                      }}
                      style={{
                        width: 32,
                        height: 32,
                        borderRadius: 8,
                        background: 'linear-gradient(135deg, #a855f7, #6366f1)',
                        border: 0,
                        color: '#fff',
                        display: 'grid',
                        placeItems: 'center',
                        cursor: 'pointer',
                        flexShrink: 0,
                      }}
                      title="Play again in Voice Channel"
                    >
                      <Play size={14} fill="currentColor" />
                    </button>
                    <div>
                      <div style={{ fontSize: 13, fontWeight: 600, color: '#fff' }}>{track.title}</div>
                      <div style={{ fontSize: 11, color: '#a49cb8' }}>{track.artist || track.author}</div>
                    </div>
                  </div>

                  <span style={{ fontSize: 11, color: '#8c82a2' }}>
                    {track.duration ? `${Math.floor(track.duration / 60)}:${String(track.duration % 60).padStart(2, '0')}` : ''}
                  </span>
                </div>
              ))
            ) : (
              <div style={{ textAlign: 'center', padding: '36px 16px', background: 'rgba(255,255,255,0.02)', borderRadius: 12, border: '1px dashed rgba(255,255,255,0.08)' }}>
                <History size={28} style={{ color: '#a855f7', opacity: 0.6, marginBottom: 8 }} />
                <div style={{ fontSize: 13, fontWeight: 600, color: '#fff' }}>No Stream History Recorded Yet</div>
                <div style={{ fontSize: 11, color: '#a49cb8', marginTop: 4 }}>
                  Tracks played in voice will appear here for easy replay.
                </div>
              </div>
            )}
          </div>
        </section>
      )}
    </div>
  );
};
