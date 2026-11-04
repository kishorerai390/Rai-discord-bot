import React, { useState } from 'react';
import {
  Radio,
  Users,
  SkipForward,
  Play,
  Pause,
  Volume2,
  Sparkles,
  Heart,
  MessageSquare,
  Share2,
  CheckCircle2,
  Flame,
  Headphones
} from 'lucide-react';

interface ListeningPartyProps {
  currentGuild: any;
  liveSession: any;
  liveQueue: any[];
  onControl: (action: string, payload?: any) => void;
  notify: (msg: string, type?: 'info' | 'success' | 'warning' | 'music' | 'danger') => void;
}

export const ListeningParty: React.FC<ListeningPartyProps> = ({
  currentGuild,
  liveSession,
  liveQueue,
  onControl,
  notify,
}) => {
  const currentTrack = liveSession?.current_track;
  const isPlaying = Boolean(liveSession?.is_playing) && !liveSession?.is_paused;

  // Real voice listeners from live bot session
  const listeners: any[] = Array.isArray(liveSession?.listeners) ? liveSession.listeners : [];
  const totalListeners = listeners.length;

  // Vote-skip consensus state
  const [skipVotes, setSkipVotes] = useState<number>(0);
  const [hasVotedSkip, setHasVotedSkip] = useState<boolean>(false);
  const requiredVotes = Math.max(1, Math.ceil(totalListeners / 2));

  const handleVoteSkip = () => {
    if (!hasVotedSkip) {
      const nextVotes = skipVotes + 1;
      setSkipVotes(nextVotes);
      setHasVotedSkip(true);
      notify(`Vote-skip registered (${nextVotes}/${requiredVotes} needed)!`, 'warning');
      if (nextVotes >= requiredVotes) {
        notify('Vote-skip threshold reached! Skipping song...', 'music');
        onControl('SKIP');
        setSkipVotes(0);
        setHasVotedSkip(false);
      }
    } else {
      setSkipVotes(Math.max(0, skipVotes - 1));
      setHasVotedSkip(false);
      notify('Removed your vote-skip.', 'info');
    }
  };

  return (
    <div className="listening-party-page" style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      {/* Hero Party Header */}
      <section
        className="panel"
        style={{
          background: 'linear-gradient(135deg, rgba(236, 72, 153, 0.15), rgba(168, 85, 247, 0.1))',
          borderColor: 'rgba(236, 72, 153, 0.3)',
          padding: 24,
          borderRadius: 16,
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: 16 }}>
          <div>
            <div style={{ display: 'inline-flex', alignItems: 'center', gap: 6, padding: '4px 10px', borderRadius: 20, background: 'rgba(236, 72, 153, 0.2)', color: '#f472b6', fontSize: 11, fontWeight: 700, marginBottom: 10 }}>
              <Radio size={13} className="pulse-icon" /> LIVE LISTENING PARTY
            </div>
            <h2 style={{ fontSize: 24, fontWeight: 800, color: '#fff', margin: '0 0 8px 0' }}>
              Synchronized Voice Room Session
            </h2>
            <p style={{ color: '#a49cb8', fontSize: 13, margin: 0, maxWidth: 640, lineHeight: 1.6 }}>
              All members in #{liveSession?.voice_channel_name || 'voice channel'} hear the exact same lossless audio stream at the same millisecond. Share requests, vote to skip, and vibe together!
            </p>
          </div>

          <div style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
            <div style={{ background: 'rgba(255,255,255,0.06)', padding: '8px 14px', borderRadius: 10, border: '1px solid rgba(255,255,255,0.1)', textAlign: 'center' }}>
              <div style={{ fontSize: 11, color: '#a49cb8' }}>Active Listeners</div>
              <div style={{ fontSize: 18, fontWeight: 800, color: '#fff' }}>{totalListeners} connected</div>
            </div>
          </div>
        </div>
      </section>

      {/* Main Party Grid */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: 20 }}>
        {/* Left Column: Now Playing & Consensus Controls */}
        <section className="panel" style={{ padding: 22 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
            <h3 style={{ margin: 0, fontSize: 16, fontWeight: 700, color: '#fff', display: 'flex', alignItems: 'center', gap: 8 }}>
              <Radio size={16} color="#ec4899" /> Shared Stage
            </h3>
            <span style={{ fontSize: 11, padding: '3px 8px', borderRadius: 12, background: 'rgba(34, 197, 94, 0.15)', color: '#4ade80', fontWeight: 600 }}>
              ● 320kbps Synced
            </span>
          </div>

          {currentTrack ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
              <div style={{ display: 'flex', gap: 16, alignItems: 'center' }}>
                <img
                  src={currentTrack.thumbnail || '/public/rem_avatar_static.png'}
                  alt={currentTrack.title}
                  style={{ width: 80, height: 80, borderRadius: 12, objectFit: 'cover', border: '1px solid rgba(168, 85, 247, 0.4)' }}
                />
                <div>
                  <h4 style={{ margin: '0 0 4px 0', fontSize: 16, color: '#fff' }}>{currentTrack.title}</h4>
                  <p style={{ margin: 0, fontSize: 13, color: '#c4b5fd' }}>{currentTrack.artist || currentTrack.author}</p>
                  <span style={{ fontSize: 11, color: '#8c82a2', marginTop: 4, display: 'inline-block' }}>
                    Requested by {currentTrack.requester_name || 'Member'}
                  </span>
                </div>
              </div>

              {/* Vote Skip Bar */}
              <div style={{ background: 'rgba(255,255,255,0.03)', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 12, padding: 14 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12, marginBottom: 8 }}>
                  <span style={{ color: '#fff', fontWeight: 600 }}>Community Vote-Skip</span>
                  <span style={{ color: '#ec4899', fontWeight: 700 }}>
                    {skipVotes} / {requiredVotes} votes needed
                  </span>
                </div>
                <div style={{ width: '100%', height: 6, background: 'rgba(255,255,255,0.08)', borderRadius: 3, overflow: 'hidden', marginBottom: 12 }}>
                  <div
                    style={{
                      width: `${Math.min(100, (skipVotes / requiredVotes) * 100)}%`,
                      height: '100%',
                      background: 'linear-gradient(90deg, #ec4899, #a855f7)',
                      transition: 'width 0.2s ease',
                    }}
                  />
                </div>
                <button
                  onClick={handleVoteSkip}
                  className="primary-button"
                  style={{
                    width: '100%',
                    justifyContent: 'center',
                    background: hasVotedSkip ? 'rgba(236, 72, 153, 0.3)' : undefined,
                    borderColor: hasVotedSkip ? '#ec4899' : undefined,
                  }}
                >
                  <SkipForward size={14} />
                  <span>{hasVotedSkip ? 'Cancel My Vote-Skip' : 'Vote to Skip Track'}</span>
                </button>
              </div>
            </div>
          ) : (
            <div style={{ textAlign: 'center', padding: '30px 10px', color: '#a49cb8' }}>
              <Radio size={32} style={{ opacity: 0.5, marginBottom: 8 }} />
              <p style={{ margin: 0, fontSize: 13 }}>No track currently streaming in the party.</p>
              <p style={{ margin: '4px 0 0 0', fontSize: 11, color: '#71717a' }}>Queue a song to start the listening party!</p>
            </div>
          )}
        </section>

        {/* Right Column: Real In-Room Participants */}
        <section className="panel" style={{ padding: 22 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
            <h3 style={{ margin: 0, fontSize: 16, fontWeight: 700, color: '#fff', display: 'flex', alignItems: 'center', gap: 8 }}>
              <Users size={16} color="#a855f7" /> Listening Together
            </h3>
            <span style={{ fontSize: 11, color: '#71717a' }}>#{liveSession?.voice_channel_name || 'Voice'}</span>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {listeners.length > 0 ? (
              listeners.map((p, i) => {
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
                      padding: '10px 12px',
                      background: 'rgba(255,255,255,0.03)',
                      border: '1px solid rgba(255,255,255,0.06)',
                      borderRadius: 10,
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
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

                    <span style={{ fontSize: 11, color: '#22c55e', fontWeight: 600 }}>
                      Synced
                    </span>
                  </div>
                );
              })
            ) : (
              <div style={{ textAlign: 'center', padding: '30px 16px', background: 'rgba(255,255,255,0.02)', borderRadius: 12, border: '1px dashed rgba(255,255,255,0.08)' }}>
                <Headphones size={28} style={{ color: '#a855f7', opacity: 0.6, marginBottom: 8 }} />
                <div style={{ fontSize: 13, fontWeight: 600, color: '#fff' }}>No Active Voice Listeners</div>
                <div style={{ fontSize: 11, color: '#a49cb8', marginTop: 4, maxWidth: 260, margin: '4px auto 0' }}>
                  Connect to #{liveSession?.voice_channel_name || 'a voice channel'} in Discord to synchronize listening with server members.
                </div>
              </div>
            )}
          </div>

          {/* Quick Party Reactions */}
          <div style={{ marginTop: 18, borderTop: '1px solid rgba(255,255,255,0.08)', paddingTop: 14 }}>
            <span style={{ fontSize: 11, color: '#a49cb8', display: 'block', marginBottom: 8 }}>Send Party SFX Reaction:</span>
            <div style={{ display: 'flex', gap: 8 }}>
              {['🔥 Hype', '💜 Love', '👏 Applause', '✨ Vibe'].map((reaction) => (
                <button
                  key={reaction}
                  onClick={() => notify(`Sent reaction: ${reaction}!`, 'music')}
                  style={{
                    background: 'rgba(255,255,255,0.05)',
                    border: '1px solid rgba(255,255,255,0.1)',
                    color: '#fff',
                    borderRadius: 8,
                    padding: '6px 12px',
                    fontSize: 12,
                    cursor: 'pointer',
                    transition: 'all 0.12s ease',
                  }}
                >
                  {reaction}
                </button>
              ))}
            </div>
          </div>
        </section>
      </div>
    </div>
  );
};
