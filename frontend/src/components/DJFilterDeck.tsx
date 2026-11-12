import React from 'react';
import { Sliders, Zap, Disc3, Radio, Coffee, Mic, Sparkles, Shuffle, Volume2, Music2 } from 'lucide-react';

export interface FilterPreset {
  id: string;
  name: string;
  icon: React.ReactNode;
  desc: string;
}

const PRESETS: FilterPreset[] = [
  { id: 'flat', name: 'Flat (Off)', icon: <Sliders size={13} />, desc: 'Studio flat original master audio' },
  { id: 'bassboost_low', name: 'Bass Boost (Low)', icon: <Zap size={13} />, desc: 'Subtle punchy low-end punch' },
  { id: 'bassboost_heavy', name: 'Bass Boost (Max)', icon: <Zap size={13} />, desc: 'Heavy skull-shaking sub-bass' },
  { id: '8d', name: '8D Spatial', icon: <Radio size={13} />, desc: '360° rotating binaural audio' },
  { id: 'nightcore', name: 'Nightcore', icon: <Sparkles size={13} />, desc: '1.25x speed & pitch boosted' },
  { id: 'vaporwave', name: 'Vaporwave', icon: <Disc3 size={13} />, desc: 'Slowed 0.85x retro cassette' },
  { id: 'lofi', name: 'Lo-Fi Chill', icon: <Coffee size={13} />, desc: 'Warm tape low-pass filter' },
  { id: 'karaoke', name: 'Karaoke', icon: <Mic size={13} />, desc: 'Vocal remover for singing' },
];

export interface CrossfadeSettings {
  enabled: boolean;
  duration: number;
  style: string;
}

interface DJFilterDeckProps {
  activeFilter?: string;
  onSelectFilter: (filterId: string) => void;
  crossfade?: CrossfadeSettings;
  onUpdateCrossfade?: (enabled: boolean, duration: number, style: string) => void;
  isLoading?: boolean;
}

export const DJFilterDeck: React.FC<DJFilterDeckProps> = ({
  activeFilter = 'flat',
  onSelectFilter,
  crossfade = { enabled: true, duration: 3.0, style: 'smooth' },
  onUpdateCrossfade,
  isLoading = false,
}) => {
  const normActive = (activeFilter || 'flat').toLowerCase();
  const cfEnabled = crossfade?.enabled ?? true;
  const cfDur = crossfade?.duration ?? 3.0;
  const cfStyle = crossfade?.style ?? 'smooth';

  const handleToggleCrossfade = () => {
    if (onUpdateCrossfade) {
      onUpdateCrossfade(!cfEnabled, cfDur, cfStyle);
    }
  };

  const handleSelectDuration = (duration: number) => {
    if (onUpdateCrossfade) {
      onUpdateCrossfade(true, duration, cfStyle);
    }
  };

  const handleSelectStyle = (style: string) => {
    if (onUpdateCrossfade) {
      onUpdateCrossfade(cfEnabled, cfDur, style);
    }
  };

  return (
    <div className="dj-filter-deck" title="Rem Studio DSP Filters">
      <div className="dj-filter-header">
        <span className="dj-title">
          <Sliders size={14} className="dj-icon" /> Audio DSP Filters
        </span>
        <span className="dj-subtitle">Lavalink 64-bit Audio DSP</span>
      </div>

      <div className="dj-filter-grid">
        {PRESETS.map((p) => {
          const isActive = normActive === p.id || (p.id === 'flat' && (!normActive || normActive === 'none' || normActive === 'normal'));
          return (
            <button
              key={p.id}
              type="button"
              className={`dj-filter-chip ${isActive ? 'is-active' : ''}`}
              onClick={() => onSelectFilter(p.id)}
              disabled={isLoading}
              title={p.desc}
            >
              <span className="chip-icon">{p.icon}</span>
              <span className="chip-name">{p.name}</span>
              {isActive && <span className="chip-led" />}
            </button>
          );
        })}
      </div>

      {/* Audio Crossfade & DJ Transitions Deck */}
      <div className="dj-crossfade-section" style={{ marginTop: '14px', paddingTop: '12px', borderTop: '1px solid rgba(255,255,255,0.08)' }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '8px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '12px', fontWeight: 700, color: '#e9d5ff' }}>
            <Shuffle size={13} style={{ color: '#c084fc' }} /> Club Audio Crossfade & Transitions
          </div>
          <button
            type="button"
            onClick={handleToggleCrossfade}
            disabled={isLoading || !onUpdateCrossfade}
            style={{
              padding: '3px 9px',
              fontSize: '11px',
              fontWeight: 700,
              borderRadius: '12px',
              border: 'none',
              cursor: 'pointer',
              background: cfEnabled ? 'linear-gradient(135deg, #a855f7, #ec4899)' : 'rgba(255,255,255,0.1)',
              color: cfEnabled ? '#ffffff' : '#9ca3af',
              transition: 'all 0.15s ease',
            }}
          >
            {cfEnabled ? '● Active' : '○ Off'}
          </button>
        </div>

        {/* Crossfade Duration & Style Selectors */}
        {cfEnabled && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
              <span style={{ fontSize: '10px', color: '#9ca3af', textTransform: 'uppercase', letterSpacing: '0.05em' }}>Duration:</span>
              {[
                { sec: 2.0, label: '2s Fast' },
                { sec: 3.0, label: '3s Club DJ' },
                { sec: 5.0, label: '5s Ambient' },
              ].map((d) => (
                <button
                  key={d.sec}
                  type="button"
                  onClick={() => handleSelectDuration(d.sec)}
                  disabled={isLoading || !onUpdateCrossfade}
                  style={{
                    padding: '3px 8px',
                    fontSize: '11px',
                    fontWeight: 600,
                    borderRadius: '8px',
                    cursor: 'pointer',
                    border: Math.abs(cfDur - d.sec) < 0.1 ? '1px solid #c084fc' : '1px solid rgba(255,255,255,0.08)',
                    background: Math.abs(cfDur - d.sec) < 0.1 ? 'rgba(192, 132, 252, 0.25)' : 'rgba(255,255,255,0.04)',
                    color: Math.abs(cfDur - d.sec) < 0.1 ? '#f3e8ff' : '#d1d5db',
                  }}
                >
                  {d.label}
                </button>
              ))}
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
              <span style={{ fontSize: '10px', color: '#9ca3af', textTransform: 'uppercase', letterSpacing: '0.05em' }}>Style:</span>
              {[
                { id: 'smooth', label: '🌊 Smooth Fade' },
                { id: 'scratch', label: '💽 Vinyl Scratch' },
                { id: 'riser', label: '🚀 Riser Drop' },
              ].map((s) => (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => handleSelectStyle(s.id)}
                  disabled={isLoading || !onUpdateCrossfade}
                  style={{
                    padding: '3px 8px',
                    fontSize: '11px',
                    fontWeight: 600,
                    borderRadius: '8px',
                    cursor: 'pointer',
                    border: cfStyle === s.id ? '1px solid #ec4899' : '1px solid rgba(255,255,255,0.08)',
                    background: cfStyle === s.id ? 'rgba(236, 72, 153, 0.25)' : 'rgba(255,255,255,0.04)',
                    color: cfStyle === s.id ? '#fce7f3' : '#d1d5db',
                  }}
                >
                  {s.label}
                </button>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default DJFilterDeck;

