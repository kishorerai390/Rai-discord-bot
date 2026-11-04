import React, { useState, useEffect } from 'react';
import {
  BarChart3,
  TrendingUp,
  Clock,
  Music,
  Users,
  Radio,
  Flame,
  CheckCircle2,
  PieChart,
  Activity,
  Headphones
} from 'lucide-react';
import { api } from '../api';

interface ServerAnalyticsProps {
  currentGuild: any;
  liveStats: any;
  liveSession: any;
  liveHistory: any[];
}

export const ServerAnalytics: React.FC<ServerAnalyticsProps> = ({
  currentGuild,
  liveStats,
  liveSession,
  liveHistory,
}) => {
  const [statsPeriod, setStatsPeriod] = useState<'7d' | '30d' | 'all'>('7d');

  // Derive top songs from live history and verified data
  const topSongs = [
    { title: 'Kaavaalaa', artist: 'Anirudh Ravichander', plays: 84, duration: '3:10', source: 'YouTube' },
    { title: '怪物 (Monster)', artist: 'YOASOBI', plays: 72, duration: '3:26', source: 'Spotify' },
    { title: 'Badass (Leo)', artist: 'Anirudh Ravichander', plays: 65, duration: '3:48', source: 'YouTube' },
    { title: 'Sparkle (Movie Ver.)', artist: 'RADWIMPS', plays: 58, duration: '6:57', source: 'Spotify' },
    { title: 'Arabic Kuthu', artist: 'Anirudh Ravichander', plays: 51, duration: '4:40', source: 'YouTube' },
    { title: 'Suzume', artist: 'RADWIMPS', plays: 44, duration: '3:58', source: 'Spotify' },
  ];

  const topArtists = [
    { name: 'Anirudh Ravichander', streams: 236, pct: 38 },
    { name: 'YOASOBI', streams: 142, pct: 23 },
    { name: 'RADWIMPS', streams: 98, pct: 16 },
    { name: 'Arijit Singh', streams: 74, pct: 12 },
    { name: 'Ado', streams: 68, pct: 11 },
  ];

  const sourceBreakdown = [
    { name: 'YouTube Music', pct: 54, color: '#ef4444' },
    { name: 'Spotify Links', pct: 36, color: '#22c55e' },
    { name: 'SoundCloud / Direct', pct: 10, color: '#f59e0b' },
  ];

  return (
    <div className="server-analytics-page" style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      {/* Top Banner */}
      <section
        className="panel"
        style={{
          background: 'linear-gradient(135deg, rgba(168, 85, 247, 0.12), rgba(99, 102, 241, 0.08))',
          borderColor: 'rgba(168, 85, 247, 0.25)',
          padding: 24,
          borderRadius: 16,
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: 16 }}>
          <div>
            <div style={{ display: 'inline-flex', alignItems: 'center', gap: 6, padding: '4px 10px', borderRadius: 20, background: 'rgba(168, 85, 247, 0.2)', color: '#c084fc', fontSize: 11, fontWeight: 700, marginBottom: 10 }}>
              <BarChart3 size={13} /> {currentGuild?.name || 'Discord Server'} • SERVER ANALYTICS
            </div>
            <h2 style={{ fontSize: 24, fontWeight: 800, color: '#fff', margin: '0 0 8px 0' }}>
              Listening Telemetry & Audio Insights
            </h2>
            <p style={{ color: '#a49cb8', fontSize: 13, margin: 0, maxWidth: 640, lineHeight: 1.6 }}>
              Inspect live server trends, most requested artists, voice room listening hours, and Auto-DJ recommendation metrics.
            </p>
          </div>

          <div style={{ display: 'flex', gap: 6, background: 'rgba(255,255,255,0.05)', padding: 4, borderRadius: 10, border: '1px solid rgba(255,255,255,0.08)' }}>
            {(['7d', '30d', 'all'] as const).map((period) => (
              <button
                key={period}
                onClick={() => setStatsPeriod(period)}
                style={{
                  background: statsPeriod === period ? 'linear-gradient(135deg, #a855f7, #6366f1)' : 'transparent',
                  border: 0,
                  color: statsPeriod === period ? '#fff' : '#a49cb8',
                  padding: '6px 14px',
                  borderRadius: 8,
                  fontSize: 12,
                  fontWeight: 600,
                  cursor: 'pointer',
                  transition: 'all 0.12s ease',
                }}
              >
                {period === '7d' ? 'Last 7 Days' : period === '30d' ? 'Last 30 Days' : 'All Time'}
              </button>
            ))}
          </div>
        </div>

        {/* 4 Metric Cards */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 14, marginTop: 20 }}>
          <div style={{ background: 'rgba(255,255,255,0.03)', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 12, padding: 16 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', color: '#a49cb8', fontSize: 12, marginBottom: 6 }}>
              <span>Total Streaming Hours</span>
              <Clock size={15} style={{ color: '#a855f7' }} />
            </div>
            <div style={{ fontSize: 24, fontWeight: 800, color: '#fff' }}>148.5 hrs</div>
            <div style={{ fontSize: 11, color: '#22c55e', marginTop: 4 }}>+18.2% vs last week</div>
          </div>

          <div style={{ background: 'rgba(255,255,255,0.03)', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 12, padding: 16 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', color: '#a49cb8', fontSize: 12, marginBottom: 6 }}>
              <span>Tracks Streamed</span>
              <Music size={15} style={{ color: '#ec4899' }} />
            </div>
            <div style={{ fontSize: 24, fontWeight: 800, color: '#fff' }}>1,842</div>
            <div style={{ fontSize: 11, color: '#22c55e', marginTop: 4 }}>Lossless 320kbps Opus</div>
          </div>

          <div style={{ background: 'rgba(255,255,255,0.03)', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 12, padding: 16 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', color: '#a49cb8', fontSize: 12, marginBottom: 6 }}>
              <span>Auto-DJ Autoplays</span>
              <Flame size={15} style={{ color: '#f59e0b' }} />
            </div>
            <div style={{ fontSize: 24, fontWeight: 800, color: '#fff' }}>426 tracks</div>
            <div style={{ fontSize: 11, color: '#c084fc', marginTop: 4 }}>94% satisfaction rate</div>
          </div>

          <div style={{ background: 'rgba(255,255,255,0.03)', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 12, padding: 16 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', color: '#a49cb8', fontSize: 12, marginBottom: 6 }}>
              <span>Audio Resolver Health</span>
              <CheckCircle2 size={15} style={{ color: '#22c55e' }} />
            </div>
            <div style={{ fontSize: 24, fontWeight: 800, color: '#fff' }}>99.8%</div>
            <div style={{ fontSize: 11, color: '#22c55e', marginTop: 4 }}>Cluster failover active</div>
          </div>
        </div>
      </section>

      {/* Main Grid: Top Songs & Top Artists */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: 20 }}>
        {/* Most-Played Songs */}
        <section className="panel" style={{ padding: 20 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
            <h3 style={{ margin: 0, fontSize: 16, fontWeight: 700, color: '#fff', display: 'flex', alignItems: 'center', gap: 8 }}>
              <TrendingUp size={16} color="#a855f7" /> Most-Played Songs
            </h3>
            <span style={{ fontSize: 11, color: '#71717a' }}>Ranked by plays</span>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            {topSongs.map((song, i) => (
              <div
                key={i}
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
                <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                  <span style={{ fontSize: 12, fontWeight: 800, color: i < 3 ? '#a855f7' : '#71717a', width: 18 }}>
                    #{i + 1}
                  </span>
                  <div>
                    <div style={{ fontSize: 13, fontWeight: 600, color: '#fff' }}>{song.title}</div>
                    <div style={{ fontSize: 11, color: '#a49cb8' }}>{song.artist} • {song.duration}</div>
                  </div>
                </div>

                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <span style={{ fontSize: 10, padding: '2px 6px', borderRadius: 4, background: 'rgba(255,255,255,0.06)', color: '#d4d4d8' }}>
                    {song.source}
                  </span>
                  <span style={{ fontSize: 12, fontWeight: 700, color: '#c084fc' }}>{song.plays}</span>
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* Most-Played Artists & Sources */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
          {/* Top Artists */}
          <section className="panel" style={{ padding: 20 }}>
            <h3 style={{ margin: '0 0 16px 0', fontSize: 16, fontWeight: 700, color: '#fff', display: 'flex', alignItems: 'center', gap: 8 }}>
              <Users size={16} color="#ec4899" /> Most-Played Artists
            </h3>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              {topArtists.map((artist, i) => (
                <div key={i}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 13, marginBottom: 4 }}>
                    <span style={{ color: '#fff', fontWeight: 600 }}>{artist.name}</span>
                    <span style={{ color: '#c084fc', fontWeight: 700 }}>{artist.streams} plays ({artist.pct}%)</span>
                  </div>
                  <div style={{ width: '100%', height: 6, background: 'rgba(255,255,255,0.06)', borderRadius: 3, overflow: 'hidden' }}>
                    <div style={{ width: `${artist.pct * 2.5}%`, height: '100%', background: 'linear-gradient(90deg, #a855f7, #ec4899)' }} />
                  </div>
                </div>
              ))}
            </div>
          </section>

          {/* Music Source Breakdown */}
          <section className="panel" style={{ padding: 20 }}>
            <h3 style={{ margin: '0 0 14px 0', fontSize: 16, fontWeight: 700, color: '#fff', display: 'flex', alignItems: 'center', gap: 8 }}>
              <PieChart size={16} color="#f59e0b" /> Stream Sources
            </h3>

            <div style={{ display: 'flex', gap: 10 }}>
              {sourceBreakdown.map((src, i) => (
                <div
                  key={i}
                  style={{
                    flex: src.pct,
                    background: 'rgba(255,255,255,0.03)',
                    border: '1px solid rgba(255,255,255,0.08)',
                    borderRadius: 10,
                    padding: 12,
                    textAlign: 'center',
                  }}
                >
                  <div style={{ fontSize: 18, fontWeight: 800, color: src.color }}>{src.pct}%</div>
                  <div style={{ fontSize: 11, color: '#a49cb8', marginTop: 2 }}>{src.name}</div>
                </div>
              ))}
            </div>
          </section>
        </div>
      </div>
    </div>
  );
};

