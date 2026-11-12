import React, { useState } from 'react';
import { Sliders, Zap, Disc3, Radio, Coffee, Mic, Sparkles, Shuffle, ShieldCheck, Activity } from 'lucide-react';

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

type DJTab = 'filters' | 'crossfade' | 'ducking' | 'loudness' | 'visualizer';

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
  const [activeTab, setActiveTab] = useState<DJTab>('filters');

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
    if (onUpdateCrossfade) onUpdateCrossfade(!cfEnabled, cfDur, cfStyle);
  };

  const handleSelectDuration = (duration: number) => {
    if (onUpdateCrossfade) onUpdateCrossfade(true, duration, cfStyle);
  };

  const handleSelectStyle = (style: string) => {
    if (onUpdateCrossfade) onUpdateCrossfade(cfEnabled, cfDur, style);
  };

  const handleToggleDucking = () => {
    if (onUpdateDucking) onUpdateDucking(!duckEnabled, duckLevel);
  };

  const handleSelectDuckLevel = (level: number) => {
    if (onUpdateDucking) onUpdateDucking(true, level);
  };

  const handleToggleLoudness = () => {
    if (onUpdateLoudness) onUpdateLoudness(!loudEnabled, loudProfile);
  };

  const handleSelectLoudProfile = (profile: string) => {
    if (onUpdateLoudness) onUpdateLoudness(true, profile);
  };

  return (
    <div className="dj-filter-deck" title="Rem Studio DSP & DJ Suite">
      {/* Studio Deck Tab Switcher */}
      <div className="dj-tab-bar" style={{ display: 'flex', alignItems: 'center', gap: '4px', overflowX: 'auto', paddingBottom: '8px', borderBottom: '1px solid rgba(255,255,255,0.08)', marginBottom: '10px' }}>
        {[
          { id: 'filters', label: '🎛️ DSP Filters', activeBadge: normActive !== 'flat' && normActive !== 'none' },
          { id: 'crossfade', label: '🔀 Crossfade', activeBadge: cfEnabled },
          { id: 'ducking', label: '🎙️ Voice Ducking', activeBadge: duckEnabled },
          { id: 'loudness', label: '🎚️ Loudness EBU', activeBadge: loudEnabled },
          { id: 'visualizer', label: '⚡ Visualizer', activeBadge: true },
        ].map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => setActiveTab(tab.id as DJTab)}
            style={{
              padding: '4px 10px',
              fontSize: '11px',
              fontWeight: 700,
              borderRadius: '8px',
              cursor: 'pointer',
              whiteSpace: 'nowrap',
              border: activeTab === tab.id ? '1px solid #c084fc' : '1px solid rgba(255,255,255,0.06)',
              background: activeTab === tab.id ? 'rgba(192, 132, 252, 0.22)' : 'rgba(255,255,255,0.03)',
              color: activeTab === tab.id ? '#ffffff' : '#9ca3af',
              display: 'flex',
              alignItems: 'center',
              gap: '5px',
              transition: 'all 0.15s ease',
            }}
          >
            {tab.label}
            {tab.activeBadge && (
              <span style={{ width: '5px', height: '5px', borderRadius: '50%', background: '#a855f7', boxShadow: '0 0 5px #a855f7' }} />
            )}
          </button>
        ))}
      </div>

      {/* Tab 1: Audio DSP Filters */}
      {activeTab === 'filters' && (
        <div className="dj-tab-content">
          <div className="dj-filter-header" style={{ marginBottom: '8px' }}>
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
        </div>
      )}

      {/* Tab 2: Club Audio Crossfade */}
      {activeTab === 'crossfade' && (
        <div className="dj-tab-content">
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '10px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '12px', fontWeight: 700, color: '#e9d5ff' }}>
              <Shuffle size={14} style={{ color: '#c084fc' }} /> Club Audio Crossfade & Transitions
            </div>
            <button
              type="button"
              onClick={handleToggleCrossfade}
              disabled={isLoading || !onUpdateCrossfade}
              style={{
                padding: '3px 10px',
                fontSize: '11px',
                fontWeight: 700,
                borderRadius: '12px',
                border: 'none',
                cursor: 'pointer',
                background: cfEnabled ? 'linear-gradient(135deg, #a855f7, #ec4899)' : 'rgba(255,255,255,0.1)',
                color: cfEnabled ? '#ffffff' : '#9ca3af',
              }}
            >
              {cfEnabled ? '● Active' : '○ Off'}
            </button>
          </div>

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
                    padding: '4px 10px',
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
              <span style={{ fontSize: '10px', color: '#9ca3af', textTransform: 'uppercase', letterSpacing: '0.05em' }}>DJ Style:</span>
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
                    padding: '4px 10px',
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
        </div>
      )}

      {/* Tab 3: AI Voiceover Ducking */}
      {activeTab === 'ducking' && (
        <div className="dj-tab-content">
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '10px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '12px', fontWeight: 700, color: '#e9d5ff' }}>
              <Mic size={14} style={{ color: '#38bdf8' }} /> AI Smart Voiceover Ducking
            </div>
            <button
              type="button"
              onClick={handleToggleDucking}
              disabled={isLoading || !onUpdateDucking}
              style={{
                padding: '3px 10px',
                fontSize: '11px',
                fontWeight: 700,
                borderRadius: '12px',
                border: 'none',
                cursor: 'pointer',
                background: duckEnabled ? 'linear-gradient(135deg, #0284c7, #38bdf8)' : 'rgba(255,255,255,0.1)',
                color: duckEnabled ? '#ffffff' : '#9ca3af',
              }}
            >
              {duckEnabled ? '● Active' : '○ Off'}
            </button>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
            <span style={{ fontSize: '10px', color: '#9ca3af', textTransform: 'uppercase', letterSpacing: '0.05em' }}>Level:</span>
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
                  padding: '4px 10px',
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
                  padding: '5px 12px',
                  fontSize: '11px',
                  fontWeight: 700,
                  borderRadius: '8px',
                  cursor: 'pointer',
                  border: duckActive ? '1px solid #38bdf8' : '1px solid rgba(56, 189, 248, 0.4)',
                  background: duckActive ? '#0284c7' : 'rgba(56, 189, 248, 0.15)',
                  color: '#ffffff',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '5px',
                  boxShadow: duckActive ? '0 0 12px rgba(56, 189, 248, 0.6)' : 'none',
                }}
              >
                <Mic size={12} /> {duckActive ? '🎙️ Talking...' : '🎙️ Hold to Talk'}
              </button>
            )}
          </div>
        </div>
      )}

      {/* Tab 4: EBU R128 Loudness Leveling */}
      {activeTab === 'loudness' && (
        <div className="dj-tab-content">
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '10px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '12px', fontWeight: 700, color: '#e9d5ff' }}>
              <ShieldCheck size={14} style={{ color: '#10b981' }} /> EBU R128 Smart Loudness Leveling
            </div>
            <button
              type="button"
              onClick={handleToggleLoudness}
              disabled={isLoading || !onUpdateLoudness}
              style={{
                padding: '3px 10px',
                fontSize: '11px',
                fontWeight: 700,
                borderRadius: '12px',
                border: 'none',
                cursor: 'pointer',
                background: loudEnabled ? 'linear-gradient(135deg, #059669, #10b981)' : 'rgba(255,255,255,0.1)',
                color: loudEnabled ? '#ffffff' : '#9ca3af',
              }}
            >
              {loudEnabled ? '● Normalized' : '○ Raw'}
            </button>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
            <span style={{ fontSize: '10px', color: '#9ca3af', textTransform: 'uppercase', letterSpacing: '0.05em' }}>Target:</span>
            {[
              { id: 'studio', label: '🎧 Studio (-14 LUFS)', desc: 'Standard YouTube & Spotify master leveling' },
              { id: 'club', label: '🔊 Club (-11 LUFS)', desc: 'Punchy dancefloor loudness' },
              { id: 'night', label: '🌙 Night (-20 LUFS)', desc: 'Gentle late-night ear protection' },
            ].map((tgt) => (
              <button
                key={tgt.id}
                type="button"
                onClick={() => handleSelectLoudProfile(tgt.id)}
                disabled={isLoading || !onUpdateLoudness}
                title={tgt.desc}
                style={{
                  padding: '4px 10px',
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
      )}

      {/* Tab 5: Beat-Synced Room Visualizer */}
      {activeTab === 'visualizer' && (
        <div className="dj-tab-content">
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '10px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '12px', fontWeight: 700, color: '#e9d5ff' }}>
              <Activity size={14} style={{ color: '#f59e0b' }} /> Beat-Synced Room Lighting & Visualizer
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
                  padding: '4px 10px',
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
      )}
    </div>
  );
};

export default DJFilterDeck;
