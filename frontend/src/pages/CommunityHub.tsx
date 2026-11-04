import React, { useState } from 'react';
import {
  Users,
  Play,
  Heart,
  ThumbsUp,
  Share2,
  Sparkles,
  Music2,
  TrendingUp,
  Vote,
  Plus,
  Radio,
  Flame,
  ListPlus,
  Headphones
} from 'lucide-react';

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
  const [activeTab, setActiveTab] = useState<'requests' | 'playlists' | 'polls' | 'top'>('requests');
  const [newRequestQuery, setNewRequestQuery] = useState('');

  // Sample community recommendations & requests
  const [communityTracks, setCommunityTracks] = useState([
    {
      id: 'c1',
      title: 'Idol (アイドル)',
      artist: 'YOASOBI',
      requester: 'HoshinoFan',
      votes: 14,
      voted: false,
      tag: 'Anime Hit',
      uri: 'https://www.youtube.com/watch?v=ZRtdQ81jPUQ',
    },
    {
      id: 'c2',
      title: 'Kaavaalaa (Jailer)',
      artist: 'Anirudh Ravichander, Shilpa Rao',
      requester: 'Kishore',
      votes: 11,
      voted: false,
      tag: 'Kollywood Pop',
      uri: 'https://www.youtube.com/watch?v=1FlicTWXfWw',
    },
    {
      id: 'c3',
      title: 'Suzume (すずめ)',
      artist: 'RADWIMPS feat. Toaka',
      requester: 'AetherVibe',
      votes: 9,
      voted: false,
      tag: 'Cinematic',
      uri: 'https://www.youtube.com/watch?v=servTs44NJA',
    },
    {
      id: 'c4',
      title: 'Chaleya (Jawan)',
      artist: 'Arijit Singh, Shilpa Rao',
      requester: 'SoundMaster',
      votes: 8,
      voted: false,
      tag: 'Indian Film Music',
      uri: 'https://www.youtube.com/watch?v=VAdGW7QDJUI',
    },
    {
      id: 'c5',
      title: 'SPECIALZ',
      artist: 'King Gnu',
      requester: 'JujutsuLover',
      votes: 7,
      voted: false,
      tag: 'J-Rock',
      uri: 'https://www.youtube.com/watch?v=5yb2N3pnztU',
    },
  ]);

  // Community Music Polls
  const [polls, setPolls] = useState([
    {
      id: 'p1',
      question: 'Which music theme should we feature for tonight\'s listening party?',
      totalVotes: 38,
      userVoted: null as number | null,
      options: [
        { id: 1, text: 'Anime OP & ED Legends 🌸', votes: 19 },
        { id: 2, text: 'Tamil & South Indian Bass Hits 🔥', votes: 12 },
        { id: 3, text: 'Midnight Lo-Fi & Synthwave 🌙', votes: 7 },
      ],
    },
  ]);

  const handleVoteTrack = (id: string) => {
    setCommunityTracks((prev) =>
      prev.map((track) => {
        if (track.id === id) {
          const nextVoted = !track.voted;
          notify(
            nextVoted ? `Upvoted "${track.title}" (+1)` : `Removed vote for "${track.title}"`,
            'success'
          );
          return {
            ...track,
            votes: nextVoted ? track.votes + 1 : track.votes - 1,
            voted: nextVoted,
          };
        }
        return track;
      })
    );
  };

  const handleVotePoll = (pollId: string, optionId: number) => {
    setPolls((prev) =>
      prev.map((poll) => {
        if (poll.id === pollId) {
          if (poll.userVoted === optionId) return poll;
          notify('Vote recorded! Thanks for your input.', 'info');
          return {
            ...poll,
            userVoted: optionId,
            totalVotes: poll.userVoted ? poll.totalVotes : poll.totalVotes + 1,
            options: poll.options.map((opt) => {
              if (opt.id === optionId) return { ...opt, votes: opt.votes + 1 };
              if (opt.id === poll.userVoted) return { ...opt, votes: Math.max(0, opt.votes - 1) };
              return opt;
            }),
          };
        }
        return poll;
      })
    );
  };

  const handleAddCommunityRequest = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newRequestQuery.trim()) return;
    const newTrack = {
      id: 'custom_' + Date.now(),
      title: newRequestQuery.trim(),
      artist: 'Community Member',
      requester: 'You',
      votes: 1,
      voted: true,
      tag: 'New Request',
      uri: newRequestQuery.trim(),
    };
    setCommunityTracks([newTrack, ...communityTracks]);
    notify(`Submitted "${newRequestQuery}" to Community Requests!`, 'success');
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
              Vote on incoming tracks, suggest songs to the collective queue, vote in music polls, and join shared listening parties with your server members!
            </p>
          </div>

          <div style={{ display: 'flex', gap: 10 }}>
            <button
              className="primary-button"
              onClick={() => onPlayQuery('trending kollywood hits 2026')}
              style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 13 }}
            >
              <Flame size={15} /> Play Community Favorites
            </button>
          </div>
        </div>

        {/* Tab Navigation */}
        <div style={{ display: 'flex', gap: 8, marginTop: 22, borderBottom: '1px solid rgba(255,255,255,0.08)', paddingBottom: 10 }}>
          {[
            { id: 'requests', label: 'Song Requests & Votes', icon: ThumbsUp },
            { id: 'playlists', label: 'Shared Playlists', icon: Music2 },
            { id: 'polls', label: 'Music Polls', icon: Vote },
            { id: 'top', label: 'Top Server Genres', icon: TrendingUp },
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

      {/* Tab 1: Requests & Voting */}
      {activeTab === 'requests' && (
        <section className="panel" style={{ padding: 20 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16, flexWrap: 'wrap', gap: 12 }}>
            <div>
              <h3 style={{ margin: 0, fontSize: 16, fontWeight: 700, color: '#fff' }}>Community Track Requests</h3>
              <p style={{ margin: '4px 0 0 0', fontSize: 12, color: '#a49cb8' }}>Top-voted songs get automatically pushed into Rem's live DJ queue.</p>
            </div>

            <form onSubmit={handleAddCommunityRequest} style={{ display: 'flex', gap: 8 }}>
              <input
                type="text"
                placeholder="Suggest a song or paste URL..."
                value={newRequestQuery}
                onChange={(e) => setNewRequestQuery(e.target.value)}
                style={{
                  background: 'rgba(255,255,255,0.06)',
                  border: '1px solid rgba(255,255,255,0.12)',
                  borderRadius: 8,
                  padding: '7px 12px',
                  color: '#fff',
                  fontSize: 12,
                  width: 220,
                  outline: 'none',
                }}
              />
              <button type="submit" className="primary-button" style={{ padding: '7px 14px', fontSize: 12 }}>
                <Plus size={14} /> Suggest
              </button>
            </form>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {communityTracks.map((track) => (
              <div
                key={track.id}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  padding: '12px 16px',
                  background: 'rgba(255,255,255,0.03)',
                  border: '1px solid rgba(255,255,255,0.07)',
                  borderRadius: 12,
                  transition: 'background 0.15s ease',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
                  <button
                    onClick={() => onPlayQuery(track.uri || `${track.title} ${track.artist}`)}
                    style={{
                      width: 36,
                      height: 36,
                      borderRadius: 10,
                      background: 'linear-gradient(135deg, #a855f7, #ec4899)',
                      border: 0,
                      color: '#fff',
                      display: 'grid',
                      placeItems: 'center',
                      cursor: 'pointer',
                      flexShrink: 0,
                    }}
                    title="Play this track in Voice Channel"
                  >
                    <Play size={16} fill="currentColor" />
                  </button>

                  <div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                      <strong style={{ fontSize: 14, color: '#fff' }}>{track.title}</strong>
                      <span style={{ fontSize: 10, padding: '2px 6px', borderRadius: 4, background: 'rgba(168, 85, 247, 0.15)', color: '#c084fc', fontWeight: 600 }}>
                        {track.tag}
                      </span>
                    </div>
                    <div style={{ fontSize: 12, color: '#a49cb8', marginTop: 2 }}>
                      {track.artist} • <span style={{ opacity: 0.7 }}>Requested by {track.requester}</span>
                    </div>
                  </div>
                </div>

                <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                  <button
                    onClick={() => handleVoteTrack(track.id)}
                    style={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: 6,
                      padding: '6px 12px',
                      borderRadius: 8,
                      background: track.voted ? 'rgba(168, 85, 247, 0.25)' : 'rgba(255,255,255,0.05)',
                      border: track.voted ? '1px solid #a855f7' : '1px solid rgba(255,255,255,0.1)',
                      color: track.voted ? '#f3e8ff' : '#d4d4d8',
                      fontSize: 12,
                      fontWeight: 700,
                      cursor: 'pointer',
                      transition: 'all 0.15s ease',
                    }}
                  >
                    <ThumbsUp size={13} fill={track.voted ? '#c084fc' : 'none'} />
                    <span>{track.votes}</span>
                  </button>

                  <button
                    onClick={() => {
                      onPlayQuery(track.uri || `${track.title} ${track.artist}`);
                      notify(`Queued "${track.title}" directly to voice channel!`, 'music');
                    }}
                    className="outline-button"
                    style={{ padding: '6px 10px', fontSize: 11 }}
                    title="Queue to Voice Channel"
                  >
                    <ListPlus size={13} />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Tab 2: Shared Server Playlists */}
      {activeTab === 'playlists' && (
        <section className="panel" style={{ padding: 20 }}>
          <h3 style={{ margin: '0 0 14px 0', fontSize: 16, fontWeight: 700, color: '#fff' }}>Collaborative Server Playlists</h3>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(260px, 1fr))', gap: 14 }}>
            {[
              { name: 'Kollywood Bass Bangers', count: 48, curator: 'TamilSquad', plays: 342, tag: 'Kollywood' },
              { name: 'Late Night Anime Lofi', count: 65, curator: 'Rem Fanclub', plays: 520, tag: 'Chill' },
              { name: 'Gaming Hype & Synth', count: 32, curator: 'VoiceRoom 1', plays: 219, tag: 'High Energy' },
              { name: 'South Cinema Classics', count: 40, curator: 'Kishore', plays: 185, tag: 'Vintage' },
            ].map((pl, i) => (
              <div
                key={i}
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
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
                    <span style={{ fontSize: 10, padding: '2px 8px', borderRadius: 4, background: 'rgba(168,85,247,0.2)', color: '#c084fc', fontWeight: 700 }}>
                      {pl.tag}
                    </span>
                    <span style={{ fontSize: 11, color: '#71717a' }}>{pl.count} tracks</span>
                  </div>
                  <h4 style={{ margin: '0 0 4px 0', fontSize: 15, color: '#fff' }}>{pl.name}</h4>
                  <p style={{ margin: 0, fontSize: 11, color: '#a49cb8' }}>Curated by {pl.curator} • {pl.plays} streams</p>
                </div>

                <div style={{ display: 'flex', gap: 8, marginTop: 14 }}>
                  <button
                    className="primary-button"
                    style={{ flex: 1, padding: '7px 12px', fontSize: 12, justifyContent: 'center' }}
                    onClick={() => {
                      onPlayQuery(pl.name);
                      notify(`Loaded community playlist "${pl.name}"! 🎵`, 'success');
                    }}
                  >
                    <Play size={13} fill="currentColor" /> Play in VC
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Tab 3: Music Polls */}
      {activeTab === 'polls' && (
        <section className="panel" style={{ padding: 20 }}>
          <h3 style={{ margin: '0 0 14px 0', fontSize: 16, fontWeight: 700, color: '#fff' }}>Server Music Polls</h3>
          {polls.map((poll) => (
            <div
              key={poll.id}
              style={{
                background: 'rgba(255,255,255,0.03)',
                border: '1px solid rgba(255,255,255,0.08)',
                borderRadius: 14,
                padding: 18,
                maxWidth: 600,
              }}
            >
              <h4 style={{ margin: '0 0 6px 0', fontSize: 15, color: '#fff' }}>{poll.question}</h4>
              <p style={{ margin: '0 0 16px 0', fontSize: 11, color: '#a49cb8' }}>{poll.totalVotes} total votes cast so far</p>

              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                {poll.options.map((opt) => {
                  const pct = poll.totalVotes > 0 ? Math.round((opt.votes / poll.totalVotes) * 100) : 0;
                  const isSelected = poll.userVoted === opt.id;
                  return (
                    <button
                      key={opt.id}
                      onClick={() => handleVotePoll(poll.id, opt.id)}
                      style={{
                        position: 'relative',
                        overflow: 'hidden',
                        padding: '12px 14px',
                        borderRadius: 10,
                        background: 'rgba(255,255,255,0.04)',
                        border: isSelected ? '1px solid #a855f7' : '1px solid rgba(255,255,255,0.08)',
                        textAlign: 'left',
                        cursor: 'pointer',
                        color: '#fff',
                        fontSize: 13,
                        fontWeight: 600,
                      }}
                    >
                      <div
                        style={{
                          position: 'absolute',
                          top: 0,
                          bottom: 0,
                          left: 0,
                          width: `${pct}%`,
                          background: isSelected ? 'rgba(168, 85, 247, 0.3)' : 'rgba(255,255,255,0.06)',
                          transition: 'width 0.3s ease',
                          zIndex: 0,
                        }}
                      />
                      <div style={{ position: 'relative', zIndex: 1, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                        <span>{opt.text} {isSelected && '✓'}</span>
                        <span style={{ fontSize: 12, color: '#c084fc' }}>{pct}% ({opt.votes})</span>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>
          ))}
        </section>
      )}

      {/* Tab 4: Top Server Genres */}
      {activeTab === 'top' && (
        <section className="panel" style={{ padding: 20 }}>
          <h3 style={{ margin: '0 0 14px 0', fontSize: 16, fontWeight: 700, color: '#fff' }}>Favorite Server Genres & Artists</h3>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(220px, 1fr))', gap: 14 }}>
            {[
              { genre: 'Kollywood Pop', plays: '1,420 plays', pct: 36, artists: 'Anirudh, A.R. Rahman, Yuvan' },
              { genre: 'Anime & J-Pop', plays: '1,105 plays', pct: 28, artists: 'YOASOBI, RADWIMPS, Ado' },
              { genre: 'Indian Cinema Soundtracks', plays: '812 plays', pct: 20, artists: 'Arijit Singh, Shreya Ghoshal' },
              { genre: 'Lo-Fi Chill & Beats', plays: '624 plays', pct: 16, artists: 'Lofi Girl, ChilledCow' },
            ].map((g, i) => (
              <div
                key={i}
                style={{
                  background: 'rgba(255,255,255,0.03)',
                  border: '1px solid rgba(255,255,255,0.08)',
                  borderRadius: 12,
                  padding: 16,
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
                  <strong style={{ fontSize: 14, color: '#fff' }}>{g.genre}</strong>
                  <span style={{ fontSize: 12, fontWeight: 700, color: '#c084fc' }}>{g.pct}%</span>
                </div>
                <div style={{ width: '100%', height: 4, background: 'rgba(255,255,255,0.08)', borderRadius: 2, marginBottom: 10, overflow: 'hidden' }}>
                  <div style={{ width: `${g.pct * 2.5}%`, height: '100%', background: 'linear-gradient(90deg, #a855f7, #ec4899)' }} />
                </div>
                <p style={{ margin: 0, fontSize: 11, color: '#a49cb8' }}>Top Artists: {g.artists}</p>
                <button
                  className="outline-button"
                  style={{ marginTop: 12, width: '100%', padding: '6px 0', fontSize: 11, justifyContent: 'center' }}
                  onClick={() => onPlayQuery(`top ${g.genre}`)}
                >
                  <Play size={11} /> Stream Genre
                </button>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
};

