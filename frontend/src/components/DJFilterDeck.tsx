import React from 'react';
import { Sliders, Zap, Disc3, Radio, Coffee, Mic, Sparkles, Shuffle, Volume2, ShieldCheck, Activity, Eye, VolumeX } from 'lucide-react';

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

export interface DuckingSettings {
  enabled: boolean;
  level: number;
  active: boolean;
}

export interface LoudnessSettings {
  enabled: boolean;
  profile: string;
}

interface DJFilterDeckProps {
  activeFilter?: string;
  onSelectFilter: (filterId: string) => void;
  crossfade?: CrossfadeSettings;
  onUpdateCrossfade?: (enabled: boolean, duration: number, style: string) => void;
  ducking?: DuckingSettings;
  onUpdateDucking?: (enabled: boolean, level: number) => void;
  onTriggerDucking?: (active: boolean) => void;
  loudness?: LoudnessSettings;
  onUpdateLoudness?: (enabled: boolean, profile: string) => void;
  visualizerPreset?: 'cyberpunk' | 'vinyl' | 'lofi';
  onSelectVisualizerPreset?: (preset: 'cyberpunk' | 'vinyl' | 'lofi') => void;
  isLoading?: boolean;
}

export const DJFilterDeck: React.FC<DJFilterDeckProps> = ({
  activeFilter = 'flat',
  onSelectFilter,
  crossfade = { enabled: true, duration: 3.0, style: 'smooth' },
  onUpdateCrossfade,
  ducking = { enabled: false, level: 0.25, active: false },
  onUpdateDucking,
  onTriggerDucking,
  loudness = { enabled: true, profile: 'studio' },
  onUpdateLoudness,
  visualizerPreset = 'cyberpunk',
  onSelectVisualizerPreset,
  isLoading = false,
}) => {
  const normActive = (activeFilter || 'flat').toLowerCase();
  const cfEnabled = crossfade?.enabled ?? true;
  const cfDur = crossfade?.duration ?? 3.0;
  const cfStyle = crossfade?.style ?? 'smooth';

  const duckEnabled = ducking?.enabled ?? false;
  const duckLevel = ducking?.level ?? 0.25;
  const duckActive = ducking?.active ?? false;

  const loudEnabled = loudness?.enabled ?? true;
  const loudProfile = loudness?.profile ?? 'studio';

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

  const handleToggleDucking = () => {
    if (onUpdateDucking) {
      onUpdateDucking(!duckEnabled, duckLevel);
    }
  };

  const handleSelectDuckLevel = (level: number) => {
    if (onUpdateDucking) {
      onUpdateDucking(true, level);
    }
  };

  const handleToggleLoudness = () => {
    if (onUpdateLoudness) {
      onUpdateLoudness(!loudEnabled, loudProfile);
    }
  };

  const handleSelectLoudProfile = (profile: string) => {
    if (onUpdateLoudness) {
      onUpdateLoudness(true, profile);
    }
  };

  return (
    <div className="dj-filter-deck" title="Rem Studio DSP & DJ Suite">
      {/* 1. Audio DSP Filters */}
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

      {/* 2. Audio Crossfade & DJ Transitions Deck */}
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

      {/* 3. AI Smart Audio Ducking ("DJ Voiceover Mode") */}
      <div className="dj-ducking-section" style={{ marginTop: '14px', paddingTop: '12px', borderTop: '1px solid rgba(255,255,255,0.08)' }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '8px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '12px', fontWeight: 700, color: '#e9d5ff' }}>
            <Mic size={13} style={{ color: '#38bdf8' }} /> AI Smart Audio Ducking (DJ Voiceover)
          </div>
          <button
            type="button"
            onClick={handleToggleDucking}
            disabled={isLoading || !onUpdateDucking}
            style={{
              padding: '3px 9px',
              fontSize: '11px',
              fontWeight: 700,
              borderRadius: '12px',
              border: 'none',
              cursor: 'pointer',
              background: duckEnabled ? 'linear-gradient(135deg, #0284c7, #38bdf8)' : 'rgba(255,255,255,0.1)',
              color: duckEnabled ? '#ffffff' : '#9ca3af',
              transition: 'all 0.15s ease',
            }}
          >
            {duckEnabled ? '● Active' : '○ Off'}
          </button>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
            <span style={{ fontSize: '10px', color: '#9ca3af', textTransform: 'uppercase', letterSpacing: '0.05em' }}>Duck Level:</span>
            {[
              { val: 0.15, label: '15% Whisper' },
              { val: 0.25, label: '25% Balanced' },
              { val: 0.40, label: '40% Gentle' },
            ].map((lvl) => (
              <button
                key={lvl.val}
                type="button"
                onClick={() => handleSelectDuckLevel(lvl.val)}
                disabled={isLoading || !onUpdateDucking}
                style={{
                  padding: '3px 8px',
                  fontSize: '11px',
                  fontWeight: 600,
                  borderRadius: '8px',
                  cursor: 'pointer',
                  border: Math.abs(duckLevel - lvl.val) < 0.05 ? '1px solid #38bdf8' : '1px solid rgba(255,255,255,0.08)',
                  background: Math.abs(duckLevel - lvl.val) < 0.05 ? 'rgba(56, 189, 248, 0.25)' : 'rgba(255,255,255,0.04)',
                  color: Math.abs(duckLevel - lvl.val) < 0.05 ? '#e0f2fe' : '#d1d5db',
                }}
              >
                {lvl.label}
              </button>
            ))}

            {/* Live Push-to-Talk DJ Voiceover Trigger */}
            {onTriggerDucking && (
              <button
                type="button"
                onMouseDown={() => onTriggerDucking(true)}
                onMouseUp={() => onTriggerDucking(false)}
                onTouchStart={() => onTriggerDucking(true)}
                onTouchEnd={() => onTriggerDucking(false)}
                disabled={isLoading}
                style={{
                  marginLeft: 'auto',
                  padding: '4px 10px',
                  fontSize: '11px',
                  fontWeight: 700,
                  borderRadius: '8px',
                  cursor: 'pointer',
                  border: duckActive ? '1px solid #38bdf8' : '1px solid rgba(56, 189, 248, 0.4)',
                  background: duckActive ? '#0284c7' : 'rgba(56, 189, 248, 0.12)',
                  color: '#ffffff',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '4px',
                  boxShadow: duckActive ? '0 0 12px rgba(56, 189, 248, 0.5)' : 'none',
                }}
                title="Hold or click to duck music for instant voiceover"
              >
                <Mic size={12} /> {duckActive ? '🎙️ Talking...' : '🎙️ Hold to Talk'}
              </button>
            )}
          </div>
        </div>
      </div>

      {/* 4. EBU R128 Smart Loudness Leveling ("No Ear-Bleed") */}
      <div className="dj-loudness-section" style={{ marginTop: '14px', paddingTop: '12px', borderTop: '1px solid rgba(255,255,255,0.08)' }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '8px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '12px', fontWeight: 700, color: '#e9d5ff' }}>
            <ShieldCheck size={13} style={{ color: '#10b981' }} /> EBU R128 Loudness Leveling ("No Ear-Bleed")
          </div>
          <button
            type="button"
            onClick={handleToggleLoudness}
            disabled={isLoading || !onUpdateLoudness}
            style={{
              padding: '3px 9px',
              fontSize: '11px',
              fontWeight: 700,
              borderRadius: '12px',
              border: 'none',
              cursor: 'pointer',
              background: loudEnabled ? 'linear-gradient(135deg, #059669, #10b981)' : 'rgba(255,255,255,0.1)',
              color: loudEnabled ? '#ffffff' : '#9ca3af',
              transition: 'all 0.15s ease',
            }}
          >
            {loudEnabled ? '● Normalized' : '○ Raw'}
          </button>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
          <span style={{ fontSize: '10px', color: '#9ca3af', textTransform: 'uppercase', letterSpacing: '0.05em' }}>Target:</span>
          {[
            { id: 'studio', label: '🎧 Studio (-14 LUFS)', desc: 'Standard master clarity' },
            { id: 'club', label: '🔊 Club (-11 LUFS)', desc: 'Punchy festival loudness' },
            { id: 'night', label: '🌙 Night (-20 LUFS)', desc: 'Gentle late-night ear protection' },
          ].map((tgt) => (
            <button
              key={tgt.id}
              type="button"
              onClick={() => handleSelectLoudProfile(tgt.id)}
              disabled={isLoading || !onUpdateLoudness}
              title={tgt.desc}
              style={{
                padding: '3px 8px',
                fontSize: '11px',
                fontWeight: 600,
                borderRadius: '8px',
                cursor: 'pointer',
                border: loudProfile === tgt.id ? '1px solid #10b981' : '1px solid rgba(255,255,255,0.08)',
                background: loudProfile === tgt.id ? 'rgba(16, 185, 129, 0.25)' : 'rgba(255,255,255,0.04)',
                color: loudProfile === tgt.id ? '#d1fae5' : '#d1d5db',
              }}
            >
              {tgt.label}
            </button>
          ))}
        </div>
      </div>

      {/* 5. Beat-Synced Room Lighting & Visualizer Presets */}
      <div className="dj-visualizer-section" style={{ marginTop: '14px', paddingTop: '12px', borderTop: '1px solid rgba(255,255,255,0.08)' }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '8px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '12px', fontWeight: 700, color: '#e9d5ff' }}>
            <Activity size={13} style={{ color: '#f59e0b' }} /> Beat-Synced Room Lighting & Visualizer
          </div>
          <span style={{ fontSize: '10px', color: '#fbbf24', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.05em' }}>
            Reactive Aura
          </span>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
          <span style={{ fontSize: '10px', color: '#9ca3af', textTransform: 'uppercase', letterSpacing: '0.05em' }}>Theme:</span>
          {[
            { id: 'cyberpunk', label: '⚡ Cyberpunk Neon', color: '#06b6d4' },
            { id: 'vinyl', label: '💽 Vinyl Analog Tube', color: '#f59e0b' },
            { id: 'lofi', label: '🌌 Lo-Fi Ambient Chill', color: '#a855f7' },
          ].map((mode) => (
            <button
              key={mode.id}
              type="button"
              onClick={() => onSelectVisualizerPreset && onSelectVisualizerPreset(mode.id as any)}
              disabled={isLoading}
              style={{
                padding: '3px 8px',
                fontSize: '11px',
                fontWeight: 600,
                borderRadius: '8px',
                cursor: 'pointer',
                border: visualizerPreset === mode.id ? `1px solid ${mode.color}` : '1px solid rgba(255,255,255,0.08)',
                background: visualizerPreset === mode.id ? `${mode.color}33` : 'rgba(255,255,255,0.04)',
                color: visualizerPreset === mode.id ? '#ffffff' : '#d1d5db',
              }}
            >
              {mode.label}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
};

export default DJFilterDeck;
