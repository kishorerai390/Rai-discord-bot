import React, { useState } from 'react';
import {
  Play,
  Pause,
  Square,
  RotateCcw,
  RotateCw,
  SkipBack,
  SkipForward,
  Repeat,
  Flame,
  Mic2,
  Heart,
  Volume2,
  VolumeX,
  Music2,
  Disc3,
  ListMusic,
  Sliders,
  Radio,
  Users,
  Search,
  Plus,
  Trash2,
  ThumbsUp,
  Bot,
  AlertCircle,
  ExternalLink,
} from 'lucide-react';
import { TurntableVUMeter } from './TurntableVUMeter';
import { SoundwaveVisualizer } from './SoundwaveVisualizer';
import { DJFilterDeck } from './DJFilterDeck';
import { VoiceRoomListeners, VoiceListener } from './VoiceRoomListeners';
import { SocialVoiceDock } from './SocialVoiceDock';
import { AudioParticleEqualizer } from './AudioParticleEqualizer';
import { ExtractedPalette } from '../utils/colorExtractor';

type MobileTab = 'player' | 'queue' | 'filters' | 'sfx' | 'favorites';

interface MobileMusicAppProps {
  currentTrack?: {
    title?: string;
    artist?: string;
    author?: string;
    thumbnail?: string;
    requester_name?: string;
    url?: string;
  } | null;
  isPlaying: boolean;
  isPaused: boolean;
  positionSec: number;
  durationSec: number;
  progressPct: number;
  volume: number;
  liveSession: any;
  liveQueue: any[];
  liveGuildId: string;
  guildName: string;
  playbackStatus: {
    key: string;
    label: string;
    className: string;
    dotColor: string;
    desc: string;
  };
  extractedTheme: ExtractedPalette;
  onControl: (action: string, payload?: any) => void;
  onVolumeChange: (vol: number) => void;
  onOpenKaraoke: () => void;
  onOpenFavorites: () => void;
  onTriggerSoundboard: (id: string) => void;
  formatTime: (sec: number) => string;
}

export const MobileMusicApp: React.FC<MobileMusicAppProps> = ({
  currentTrack,
  isPlaying = false,
  isPaused = false,
  positionSec = 0,
  durationSec = 0,
  progressPct = 0,
  volume = 80,
  liveSession = {},
  liveQueue = [],
  liveGuildId = '',
  guildName = 'Rem Music',
  playbackStatus = { key: 'IDLE', label: 'Idle', className: 'idle', dotColor: '#71717a', desc: 'No active stream' },
  extractedTheme = { primary: '#a855f7', secondary: '#ec4899', glow: 'rgba(168, 85, 247, 0.45)', border: 'rgba(168, 85, 247, 0.25)', isLight: false },
  onControl = () => {},
  onVolumeChange = () => {},
  onOpenKaraoke = () => {},
  onOpenFavorites = () => {},
  onTriggerSoundboard = () => {},
  formatTime = (s: number) => '0:00',
}) => {
  const [activeTab, setActiveTab] = useState<MobileTab>('player');
  const [touchTilt, setTouchTilt] = useState({ x: 0, y: 0 });

  const triggerHaptic = () => {
    if (typeof navigator !== 'undefined' && 'vibrate' in navigator) {
      try {
        navigator.vibrate(15);
      } catch {}
    }
  };

  const handleTouchMove = (e: React.TouchEvent<HTMLDivElement>) => {
    if (e.touches.length === 0) return;
    const touch = e.touches[0];
    const rect = e.currentTarget.getBoundingClientRect();
    const x = (touch.clientX - rect.left) / rect.width;
    const y = (touch.clientY - rect.top) / rect.height;
    setTouchTilt({
      x: (y - 0.5) * -18,
      y: (x - 0.5) * 18,
    });
  };

  const handleTouchEnd = () => {
    setTouchTilt({ x: 0, y: 0 });
  };

  return (
    <div
      className="mobile-player-shell"
      style={{
        '--album-primary': extractedTheme?.primary || '#a855f7',
        '--album-secondary': extractedTheme?.secondary || '#ec4899',
        '--album-glow': extractedTheme?.glow || 'rgba(168, 85, 247, 0.45)',
        '--album-border': extractedTheme?.border || 'rgba(168, 85, 247, 0.25)',
      } as React.CSSProperties}
    >
      {/* 1. Dynamic Island / Audio Capsule */}
      <div className="mobile-dynamic-island">
        <div className="island-left">
          <span className={`island-dot ${isPlaying ? 'pulse' : ''}`} />
          <span className="island-label truncate-text">{guildName || 'Rem Music'}</span>
        </div>
        <div className="island-center">
          <span className="island-vc-pill">
            <Volume2 size={11} />
            <span className="truncate-text">{liveSession?.voice_channel_name ? `#${liveSession.voice_channel_name}` : 'No VC'}</span>
          </span>
        </div>
        <div className="island-right">
          <span className="island-badge">{liveSession?.twenty_four_seven ? '24/7' : 'Hi-Fi'}</span>
        </div>
      </div>

      {/* Main Tab Content View */}
      <main className="mobile-main-content">
        {/* TAB 1: NOW PLAYING HERO DECK */}
        {activeTab === 'player' && (
          <div className="mobile-player-deck">
            {/* Background Particle Aura */}
            <AudioParticleEqualizer isPlaying={isPlaying} accentColor={extractedTheme.primary} />

            {/* Voice Channel Members Row */}
            <VoiceRoomListeners
              listeners={liveSession?.listeners}
              channelName={liveSession?.voice_channel_name}
              className="mobile-voice-listeners"
            />

            {/* Turntable Vinyl with Tonearm */}
            <div
              className="mobile-vinyl-container"
              onTouchMove={handleTouchMove}
              onTouchEnd={handleTouchEnd}
              style={{
                transform: `perspective(600px) rotateX(${touchTilt.x}deg) rotateY(${touchTilt.y}deg)`,
              }}
            >
              <div className={`album-aurora-backdrop ${isPlaying ? 'is-playing' : isPaused ? 'is-paused' : 'is-idle'}`} aria-hidden="true" />
              <div className={`vinyl-disc ${isPlaying ? 'spin' : 'paused'}`}>
                {currentTrack?.thumbnail ? (
                  <img
                    src={currentTrack.thumbnail}
                    alt=""
                    className="album-cover-img vinyl-art"
                    onError={(e) => { (e.currentTarget as HTMLElement).style.display = 'none'; }}
                  />
                ) : (
                  <div className="vinyl-cover-fallback">
                    <Music2 size={36} style={{ color: extractedTheme.primary }} />
                  </div>
                )}
                <div className="vinyl-groove-overlay" />
                <div className="vinyl-sheen-overlay" />
                <div className="vinyl-spindle-center">
                  <div className="spindle-core" />
                </div>
              </div>

              {/* Authentic Tonearm */}
              <div className={`tonearm-assembly ${isPlaying ? 'arm-on-record' : 'arm-parked'}`}>
                <div className="tonearm-base" />
                <div className="tonearm-shaft" />
                <div className="tonearm-headshell">
                  <span className="tonearm-stylus-led" />
                </div>
              </div>
            </div>

            {/* Dual VU Meters */}
            <div className="mobile-vu-meter-wrap">
              <TurntableVUMeter isPlaying={isPlaying} isPaused={isPaused} />
            </div>

            {/* Track Info */}
            <div className="mobile-track-meta">
              <h2 className="truncate-text">{currentTrack?.title || (isPlaying ? 'Streaming Audio' : 'No Active Track')}</h2>
              <p className="truncate-text">{currentTrack?.artist || currentTrack?.author || 'Join voice channel & select a song!'}</p>
              {currentTrack?.requester_name && (
                <div className="mobile-requester-chip">
                  <Bot size={11} />
                  <span>Queued by <strong>{currentTrack.requester_name}</strong></span>
                </div>
              )}
            </div>

            {/* 32-Band Soundwave Visualizer */}
            <div className="mobile-soundwave-wrap">
              <SoundwaveVisualizer isPlaying={isPlaying} isPaused={isPaused} barsCount={24} />
            </div>

            {/* Touch Scrubber */}
            <div className="mobile-scrubber-wrap">
              <div
                className="mobile-progress-line"
                onClick={(e) => {
                  triggerHaptic();
                  const rect = e.currentTarget.getBoundingClientRect();
                  const pct = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
                  onControl('SEEK', { seconds: Math.round(pct * durationSec) });
                }}
              >
                <div className="mobile-progress-fill" style={{ width: `${progressPct}%` }} />
              </div>
              <div className="mobile-time-display">
                <span>{formatTime(positionSec)}</span>
                <span>{formatTime(durationSec)}</span>
              </div>
            </div>

            {/* Oversized Thumb Zone Primary Controls */}
            <div className="mobile-controls-row">
              <button
                type="button"
                className="mobile-sec-ctrl"
                onClick={() => { triggerHaptic(); onControl('REWIND', { seconds: 10 }); }}
                title="Rewind 10s"
              >
                <RotateCcw size={18} />
              </button>
              <button
                type="button"
                className="mobile-sec-ctrl"
                onClick={() => { triggerHaptic(); onControl('PREVIOUS'); }}
                title="Previous track"
              >
                <SkipBack size={20} />
              </button>
              <button
                type="button"
                className="mobile-main-play"
                onClick={() => { triggerHaptic(); onControl(isPlaying ? 'PAUSE' : 'RESUME'); }}
                title={isPlaying ? 'Pause' : 'Play'}
              >
                {isPlaying ? <Pause size={26} fill="currentColor" /> : <Play size={26} fill="currentColor" />}
              </button>
              <button
                type="button"
                className="mobile-sec-ctrl"
                onClick={() => { triggerHaptic(); onControl('SKIP'); }}
                title="Skip track"
              >
                <SkipForward size={20} />
              </button>
              <button
                type="button"
                className="mobile-sec-ctrl"
                onClick={() => { triggerHaptic(); onControl('FORWARD', { seconds: 10 }); }}
                title="Forward 10s"
              >
                <RotateCw size={18} />
              </button>
            </div>

            {/* Secondary Action Toolbar */}
            <div className="mobile-toolbar-row">
              <button
                type="button"
                className="mobile-pill-btn"
                onClick={() => { triggerHaptic(); onControl('VOTE_SKIP'); }}
                title="Vote to Skip"
              >
                <ThumbsUp size={13} />
                <span>Vote Skip</span>
              </button>
              <button
                type="button"
                className="mobile-pill-btn"
                onClick={() => { triggerHaptic(); onOpenKaraoke(); }}
                title="Synced Karaoke Lyrics"
              >
                <Mic2 size={13} />
                <span>Lyrics</span>
              </button>
              <button
                type="button"
                className="mobile-pill-btn"
                onClick={() => { triggerHaptic(); onControl('AUTODJ_TOGGLE'); }}
                style={{ color: liveSession?.auto_dj ? '#ec4899' : 'inherit' }}
                title="Autoplay Radio"
              >
                <Flame size={13} />
                <span>Radio</span>
              </button>
              <button
                type="button"
                className="mobile-pill-btn"
                onClick={() => { triggerHaptic(); onControl('FAVORITE'); }}
                title="Favorite"
              >
                <Heart size={13} />
              </button>
              <button
                type="button"
                className="mobile-pill-btn"
                onClick={() => { triggerHaptic(); onControl('LOOP'); }}
                title="Loop"
              >
                <Repeat size={13} />
              </button>
            </div>

            {/* Mobile Social Voice Reactions */}
            <div className="mobile-social-dock">
              <SocialVoiceDock guildId={liveGuildId} />
            </div>
          </div>
        )}

        {/* TAB 2: LIVE UPCOMING QUEUE */}
        {activeTab === 'queue' && (
          <div className="mobile-queue-view">
            <div className="mobile-tab-header">
              <div className="flex items-center gap-2">
                <ListMusic size={18} className="text-purple-400" />
                <h3 className="font-bold text-white text-base">Upcoming Queue</h3>
              </div>
              <div className="flex items-center gap-2">
                <button
                  className="mobile-mini-btn"
                  onClick={() => { triggerHaptic(); onControl('SHUFFLE'); }}
                >
                  Shuffle
                </button>
                <button
                  className="mobile-mini-btn danger"
                  onClick={() => { triggerHaptic(); onControl('CLEAR'); }}
                >
                  Clear
                </button>
              </div>
            </div>

            {(liveQueue || []).length === 0 ? (
              <div className="mobile-empty-state">
                <Music2 size={36} className="text-zinc-600 mb-2" />
                <p>The queue is empty.</p>
                <span className="text-xs text-zinc-500">Search any track to start listening!</span>
              </div>
            ) : (
              <div className="mobile-queue-list">
                {(liveQueue || []).map((track, i) => (
                  <div key={i} className="mobile-queue-item">
                    <span className="mobile-queue-idx">{i + 1}</span>
                    <div className="mobile-queue-thumb">
                      {track.thumbnail ? (
                        <img src={track.thumbnail} alt="" />
                      ) : (
                        <Music2 size={14} />
                      )}
                    </div>
                    <div className="mobile-queue-info">
                      <span className="mobile-queue-title truncate-text">{track.title || 'Track'}</span>
                      <span className="mobile-queue-sub truncate-text">{track.author || track.artist || 'Artist'}</span>
                    </div>
                    <button
                      className="mobile-queue-del"
                      onClick={() => { triggerHaptic(); onControl('REMOVE', { index: i }); }}
                      title="Remove"
                    >
                      <Trash2 size={13} />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* TAB 3: DJ AUDIO DSP FILTERS */}
        {activeTab === 'filters' && (
          <div className="mobile-filters-view">
            <div className="mobile-tab-header">
              <div className="flex items-center gap-2">
                <Sliders size={18} className="text-purple-400" />
                <h3 className="font-bold text-white text-base">Studio DSP Audio Filters</h3>
              </div>
              <span className="text-xs text-purple-400 font-mono">Lavalink 64-bit</span>
            </div>
            <DJFilterDeck
              activeFilter={liveSession?.audio_filter || liveSession?.eq_preset}
              onSelectFilter={(presetId) => {
                triggerHaptic();
                onControl('SET_FILTER', { filter: presetId, preset: presetId });
              }}
              crossfade={liveSession?.crossfade}
              onUpdateCrossfade={(enabled, duration, style) => {
                triggerHaptic();
                onControl('SET_CROSSFADE', { enabled, duration, style });
              }}
            />
          </div>
        )}

        {/* TAB 4: SOUNDBOARD MEMES & SFX */}
        {activeTab === 'sfx' && (
          <div className="mobile-sfx-view">
            <div className="mobile-tab-header">
              <div className="flex items-center gap-2">
                <Radio size={18} className="text-purple-400" />
                <h3 className="font-bold text-white text-base">Voice Channel Soundboard</h3>
              </div>
              <span className="text-xs text-zinc-500">3s Anti-Spam</span>
            </div>
            <div className="mobile-sfx-grid">
              {[
                { id: 'airhorn', name: 'Airhorn', emoji: '📢' },
                { id: 'applause', name: 'Applause', emoji: '👏' },
                { id: 'badumtss', name: 'Ba-Dum Tss', emoji: '🥁' },
                { id: 'anime_wow', name: 'Anime Wow', emoji: '✨' },
                { id: 'bruh', name: 'Bruh', emoji: '🗿' },
                { id: 'rem_victory', name: 'Rem Yay!', emoji: '🌸' },
                { id: 'vineboom', name: 'Vine Boom', emoji: '💣' },
                { id: 'fbi', name: 'FBI Open Up', emoji: '🚨' },
                { id: 'sadtrombone', name: 'Sad Trombone', emoji: '🎺' },
                { id: 'victory', name: 'Victory', emoji: '🏆' },
                { id: 'sheesh', name: 'Sheesh', emoji: '🥶' },
                { id: 'oof', name: 'Roblox OOF', emoji: '💥' },
              ].map((sfx) => (
                <button
                  key={sfx.id}
                  type="button"
                  className="mobile-sfx-card"
                  onClick={() => {
                    triggerHaptic();
                    onTriggerSoundboard(sfx.id);
                  }}
                >
                  <span className="sfx-emoji">{sfx.emoji}</span>
                  <span className="sfx-name">{sfx.name}</span>
                </button>
              ))}
            </div>
          </div>
        )}

        {/* TAB 5: FAVORITES & PLAYLISTS */}
        {activeTab === 'favorites' && (
          <div className="mobile-favorites-view">
            <div className="mobile-tab-header">
              <div className="flex items-center gap-2">
                <Heart size={18} className="text-pink-400" fill="currentColor" />
                <h3 className="font-bold text-white text-base">Personal Favorites</h3>
              </div>
              <button
                className="mobile-mini-btn"
                onClick={() => { triggerHaptic(); onOpenFavorites(); }}
              >
                Open Full Library
              </button>
            </div>
            <div className="mobile-empty-state">
              <p>Tap below to view and queue all your saved favorite tracks!</p>
              <button
                className="mt-3 px-4 py-2 bg-gradient-to-r from-purple-600 to-pink-500 rounded-xl font-bold text-xs text-white shadow-lg active:scale-95"
                onClick={() => { triggerHaptic(); onOpenFavorites(); }}
              >
                Browse Favorites
              </button>
            </div>
          </div>
        )}
      </main>

      {/* 4. Fixed Bottom Thumb Navigation Bar */}
      <nav className="mobile-thumb-nav">
        {[
          { id: 'player', label: 'Player', icon: <Disc3 size={18} /> },
          { id: 'queue', label: `Queue (${(liveQueue || []).length})`, icon: <ListMusic size={18} /> },
          { id: 'filters', label: 'DSP FX', icon: <Sliders size={18} /> },
          { id: 'sfx', label: 'SFX', icon: <Radio size={18} /> },
          { id: 'favorites', label: 'Favs', icon: <Heart size={18} /> },
        ].map((tab) => {
          const isActive = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              className={`thumb-nav-item ${isActive ? 'is-active' : ''}`}
              onClick={() => {
                triggerHaptic();
                setActiveTab(tab.id as MobileTab);
              }}
            >
              <span className="nav-icon">{tab.icon}</span>
              <span className="nav-label">{tab.label}</span>
              {isActive && <span className="nav-active-pill" />}
            </button>
          );
        })}
      </nav>
    </div>
  );
};

export default MobileMusicApp;

