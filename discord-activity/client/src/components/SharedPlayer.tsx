import React from 'react';
import {
  Play,
  Pause,
  SkipForward,
  SkipBack,
  Shuffle,
  Repeat,
  Volume2,
  VolumeX,
  ListMusic,
  Heart,
  Music,
  Vote
} from 'lucide-react';
import { PlaybackState } from '../types';

interface SharedPlayerProps {
  playback: PlaybackState;
  onPlayPause: () => void;
  onSkip: () => void;
  onPrevious: () => void;
  onSeek: (seconds: number) => void;
  onVolumeChange: (vol: number) => void;
  onShuffle: () => void;
  onRepeat: () => void;
  onToggleQueue: () => void;
  isQueueOpen: boolean;
  onVoteSkip: () => void;
  skipVotes: { votes: number; needed: number };
}

export const SharedPlayer: React.FC<SharedPlayerProps> = ({
  playback,
  onPlayPause,
  onSkip,
  onPrevious,
  onSeek,
  onVolumeChange,
  onShuffle,
  onRepeat,
  onToggleQueue,
  isQueueOpen,
  onVoteSkip,
  skipVotes,
}) => {
  const current = playback.current_track;

  const formatTime = (secs: number = 0) => {
    const m = Math.floor(secs / 60);
    const s = Math.floor(secs % 60);
    return `${m}:${s < 10 ? '0' : ''}${s}`;
  };

  const progressPercent = playback.duration > 0
    ? Math.min(100, Math.max(0, (playback.position / playback.duration) * 100))
    : 0;

  const handleScrubberClick = (e: React.MouseEvent<HTMLDivElement>) => {
    if (!playback.duration) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const clickX = e.clientX - rect.left;
    const ratio = Math.max(0, Math.min(1, clickX / rect.width));
    onSeek(Math.round(ratio * playback.duration));
  };

  return (
    <div className="persistent-player">
      {/* Left: Artwork, Title, Artist, Like */}
      <div className="player-left">
        <div className="player-thumb">
          {current?.thumbnail ? (
            <img src={current.thumbnail} alt="" />
          ) : (
            <div style={{ width: '100%', height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#a855f7' }}>
              <Music size={24} />
            </div>
          )}
        </div>

        <div className="player-track-info">
          <div className="player-track-title">{current?.title || 'No audio playing'}</div>
          <div className="player-track-sub">
            {current?.artist || 'Select a genre or song above to stream'}
          </div>
        </div>

        <button className="transport-btn" style={{ marginLeft: 6 }} title="Like track">
          <Heart size={16} />
        </button>
      </div>

      {/* Center: Transport Controls & Scrubber */}
      <div className="player-center">
        <div className="player-transport">
          <button
            className={`transport-btn ${playback.is_shuffled ? 'active' : ''}`}
            onClick={onShuffle}
            title="Shuffle queue"
          >
            <Shuffle size={15} />
          </button>

          <button className="transport-btn" onClick={onPrevious} title="Previous track">
            <SkipBack size={18} />
          </button>

          <button
            className="main-play-btn"
            onClick={onPlayPause}
            title={playback.is_playing ? 'Pause' : 'Play'}
          >
            {playback.is_playing ? <Pause size={20} fill="#000" /> : <Play size={20} fill="#000" style={{ marginLeft: 2 }} />}
          </button>

          <button className="transport-btn" onClick={onSkip} title="Skip track">
            <SkipForward size={18} />
          </button>

          <button
            className={`transport-btn ${playback.repeat_mode !== 'off' ? 'active' : ''}`}
            onClick={onRepeat}
            title={`Repeat mode: ${playback.repeat_mode}`}
          >
            <Repeat size={15} />
          </button>
        </div>

        <div className="scrubber-row">
          <span>{formatTime(playback.position)}</span>
          <div className="scrubber-track" onClick={handleScrubberClick}>
            <div className="scrubber-fill" style={{ width: `${progressPercent}%` }} />
          </div>
          <span>{formatTime(playback.duration)}</span>
        </div>
      </div>

      {/* Right: Vote Skip, Volume, Queue Button */}
      <div className="player-right">
        {playback.is_playing && (
          <button className="vote-skip-btn" onClick={onVoteSkip} title="Vote to skip current song">
            <Vote size={13} />
            <span>Vote Skip ({skipVotes.votes}/{skipVotes.needed})</span>
          </button>
        )}

        <div className="volume-slider-wrap">
          {playback.volume === 0 ? <VolumeX size={16} color="#8c82a2" /> : <Volume2 size={16} color="#8c82a2" />}
          <input
            type="range"
            min={0}
            max={100}
            value={playback.volume}
            onChange={(e) => onVolumeChange(Number(e.target.value))}
            className="volume-slider"
          />
        </div>

        <button
          className={`transport-btn ${isQueueOpen ? 'active' : ''}`}
          onClick={onToggleQueue}
          title="Toggle shared queue"
        >
          <ListMusic size={18} />
        </button>
      </div>
    </div>
  );
};

