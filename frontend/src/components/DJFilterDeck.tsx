import React from 'react';
import { Sliders, Zap, Disc3, Radio, Coffee, Mic, Sparkles } from 'lucide-react';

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

interface DJFilterDeckProps {
  activeFilter?: string;
  onSelectFilter: (filterId: string) => void;
  isLoading?: boolean;
}

export const DJFilterDeck: React.FC<DJFilterDeckProps> = ({
  activeFilter = 'flat',
  onSelectFilter,
  isLoading = false,
}) => {
  const normActive = (activeFilter || 'flat').toLowerCase();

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
    </div>
  );
};

export default DJFilterDeck;

