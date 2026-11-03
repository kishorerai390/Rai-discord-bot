import React from 'react';
import { Play, Pause, SkipForward, Volume2, VolumeX, Mic2, X, Music2 } from 'lucide-react';

interface MiniFloatingPlayerProps {
  isVisible: boolean;
  onClose: () => void;
  isPlaying: boolean;
  isPaused: boolean;
  track?: {
    title?: string;
    artist?: string;
    author?: string;
    thumbnail?: string;
  } | null;
  positionSec: number;
  durationSec: number;
  onPlayPause: () => void;
  onSkip: () => void;
  onToggleLyrics: () => void;
  volume: number;
  onVolumeChange: (vol: number) => void;
  accentColor?: string;
}

export const MiniFloatingPlayer: React.FC<MiniFloatingPlayerProps> = ({
  isVisible,
  onClose,
  isPlaying,
  isPaused,
  track,
  positionSec,
  durationSec,
  onPlayPause,
  onSkip,
  onToggleLyrics,
  volume,
  onVolumeChange,
  accentColor = '#a855f7',
}) => {
  if (!isVisible || !track) return null;

  const pct = durationSec > 0 ? Math.min(100, Math.max(0, (positionSec / durationSec) * 100)) : 0;
  const title = track.title || 'Lossless Streaming';
  const artist = track.artist || track.author || 'Rem Voice Link';

  return (
    <div
      className="mini-floating-player-dock"
      style={{ '--accent-theme': accentColor } as React.CSSProperties}
    >
      {/* Top micro progress bar */}
      <div className="mini-progress-rail">
        <div className="mini-progress-fill" style={{ width: `${pct}%` }} />
      </div>

      <div className="mini-player-body">
        {/* Cover Art with spin */}
        <div className={`mini-cover-wrap ${isPlaying ? 'is-spinning' : ''}`}>
          {track.thumbnail ? (
            <img src={track.thumbnail} alt="" className="mini-cover-img" />
          ) : (
            <div className="mini-cover-fallback">
              <Music2 size={16} />
            </div>
          )}
        </div>

        {/* Track Info */}
        <div className="mini-track-info">
          <h4 className="truncate-text">{title}</h4>
          <p className="truncate-text">{artist}</p>
        </div>

        {/* Action Controls */}
        <div className="mini-player-controls">
          <button
            type="button"
            className="mini-ctrl-btn main-action"
            onClick={onPlayPause}
            title={isPlaying ? 'Pause' : 'Play'}
          >
            {isPlaying ? <Pause size={17} fill="currentColor" /> : <Play size={17} fill="currentColor" />}
          </button>
          <button
            type="button"
            className="mini-ctrl-btn"
            onClick={onSkip}
            title="Skip Track"
          >
            <SkipForward size={17} />
          </button>
          <button
            type="button"
            className="mini-ctrl-btn"
            onClick={onToggleLyrics}
            title="Lyrics Karaoke"
          >
            <Mic2 size={16} />
          </button>
          <button
            type="button"
            className="mini-ctrl-btn"
            onClick={() => onVolumeChange(volume > 0 ? 0 : 80)}
            title={volume > 0 ? 'Mute' : 'Unmute'}
          >
            {volume > 0 ? <Volume2 size={16} /> : <VolumeX size={16} style={{ color: '#ef4444' }} />}
          </button>
          <button
            type="button"
            className="mini-close-btn"
            onClick={onClose}
            title="Hide Mini Player"
          >
            <X size={15} />
          </button>
        </div>
      </div>
    </div>
  );
};

export default MiniFloatingPlayer;

