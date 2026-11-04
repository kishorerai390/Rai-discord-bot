import React, { useState, useEffect, useRef } from 'react';
import { initDiscordSdk, ActivityContext } from './discord';
import { activityApi } from './api';
import { GenreCategory, PlaybackState, Track, DiscordUser } from './types';
import { ActivityHeader } from './components/ActivityHeader';

// New placeholder pages
import UserDashboard from './pages/UserDashboard';
import RemVIP from './pages/RemVIP';
import SearchDiscover from './pages/SearchDiscover';
import QueueLivePlayer from './pages/QueueLivePlayer';
import StageVisualizer from './pages/StageVisualizer';
import VoiceSoundboard from './pages/VoiceSoundboard';
import SmartAutoDJ from './pages/SmartAutoDJ';
import PlaylistsLibrary from './pages/PlaylistsLibrary';
import EqualizerDSP from './pages/EqualizerDSP';


export const App: React.FC = () => {
  const [context, setContext] = useState<ActivityContext | null>(null);
  const [currentView, setCurrentView] = useState('home');
  const [genres, setGenres] = useState<GenreCategory[]>([]);
  const [queue, setQueue] = useState<Track[]>([]);
  const [isQueueOpen, setIsQueueOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState<Track[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const [skipVotes, setSkipVotes] = useState({ votes: 0, needed: 1 });

  const [playback, setPlayback] = useState<PlaybackState>({
    is_playing: false,
    is_paused: false,
    current_track: null,
    position: 0,
    duration: 0,
    volume: 80,
    repeat_mode: 'off',
    is_shuffled: false,
    state: 'IDLE',
  });

  const [recentTracks, setRecentTracks] = useState<Track[]>([
    { title: 'Naa Ready', artist: 'Anirudh Ravichander, Vijay', duration: 248, requester_name: 'Akame ⚡', query: 'Naa Ready Leo' },
    { title: 'Kadhale Kadhale', artist: 'Govind Vasantha, Chinmayi', duration: 195, requester_name: 'TheRealRai', query: 'Kadhale Kadhale 96' },
    { title: 'Oo Antava Mava', artist: 'Devi Sri Prasad, Indravathi', duration: 228, requester_name: 'Thor Mama', query: 'Oo Antava Mava' },
    { title: 'Husn', artist: 'Anuv Jain', duration: 218, requester_name: 'Rem Companion', query: 'Husn Anuv Jain' },
  ]);

  const wsRef = useRef<WebSocket | null>(null);

  // 1. Initialize Discord Embedded App SDK
  useEffect(() => {
    (async () => {
      const ctx = await initDiscordSdk();
      setContext(ctx);

      // Connect to Activity Real-time WebSocket
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      const host = window.location.hostname === 'localhost' ? 'localhost:3001' : window.location.host;
      const ws = new WebSocket(`${protocol}//${host}`);
      wsRef.current = ws;

      ws.onopen = () => {
        ws.send(JSON.stringify({
          type: 'JOIN_ROOM',
          channelId: ctx.channelId,
          guildId: ctx.guildId,
          user: ctx.currentUser,
        }));
      };

      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data);
          if (msg.type === 'VOTE_SKIP_UPDATE') {
            setSkipVotes({ votes: msg.votes, needed: msg.needed });
          } else if (msg.type === 'CONTROL_TRIGGERED' || msg.type === 'TRACK_ENQUEUED') {
            // Refresh shared session & queue
            refreshPlayback(ctx.guildId);
          }
        } catch {}
      };
    })();

    return () => {
      if (wsRef.current) wsRef.current.close();
    };
  }, []);

  // 2. Fetch Catalog & Initial Session State
  useEffect(() => {
    (async () => {
      const g = await activityApi.getGenres();
      setGenres(g);
    })();
  }, []);

  const refreshPlayback = async (gid?: string) => {
    const targetGuildId = gid || context?.guildId;
    if (!targetGuildId) return;

    const [sess, q] = await Promise.all([
      activityApi.getSession(targetGuildId),
      activityApi.getQueue(targetGuildId),
    ]);

    if (sess) {
      setPlayback((prev) => ({
        ...prev,
        ...sess,
        is_playing: Boolean(sess.is_playing),
        is_paused: Boolean(sess.is_paused),
        current_track: sess.current_track || prev.current_track,
        duration: sess.duration || prev.duration,
        position: sess.position ?? prev.position,
        volume: sess.volume ?? prev.volume,
      }));
    }
    if (Array.isArray(q)) {
      setQueue(q);
    }
  };

  // Poll playback progress smoothly
  useEffect(() => {
    if (!context?.guildId) return;
    refreshPlayback(context.guildId);
    const interval = setInterval(() => {
      refreshPlayback(context.guildId);
    }, 3500);
    return () => clearInterval(interval);
  }, [context?.guildId]);

  // Client-side position ticker when playing
  useEffect(() => {
    if (!playback.is_playing || playback.is_paused) return;
    const tick = setInterval(() => {
      setPlayback((prev) => {
        if (!prev.is_playing || prev.is_paused) return prev;
        const nextPos = prev.position + 1;
        return {
          ...prev,
          position: prev.duration > 0 ? Math.min(prev.duration, nextPos) : nextPos,
        };
      });
    }, 1000);
    return () => clearInterval(tick);
  }, [playback.is_playing, playback.is_paused]);

  // 3. Search with Debounce
  useEffect(() => {
    if (!searchQuery.trim()) {
      setSearchResults([]);
      setIsSearching(false);
      return;
    }
    setIsSearching(true);
    const timer = setTimeout(async () => {
      const res = await activityApi.searchTracks(searchQuery);
      setSearchResults(res);
      setIsSearching(false);
    }, 350);
    return () => clearTimeout(timer);
  }, [searchQuery]);

  // 4. Music Transport Actions
  const handlePlayPause = async () => {
    const action = playback.is_playing ? 'PAUSE' : 'RESUME';
    setPlayback((prev) => ({ ...prev, is_playing: !prev.is_playing, is_paused: prev.is_playing }));
    await activityApi.sendControl(action, { guild_id: context?.guildId, channel_id: context?.channelId });
  };

  const handleSkip = async () => {
    await activityApi.sendControl('SKIP', { guild_id: context?.guildId, channel_id: context?.channelId });
    setTimeout(() => refreshPlayback(), 600);
  };

  const handlePrevious = async () => {
    await activityApi.sendControl('PREVIOUS', { guild_id: context?.guildId, channel_id: context?.channelId });
    setTimeout(() => refreshPlayback(), 600);
  };

  const handleSeek = async (seconds: number) => {
    setPlayback((prev) => ({ ...prev, position: seconds }));
    await activityApi.sendControl('SEEK', { position: seconds, guild_id: context?.guildId });
  };

  const handleVolume = async (vol: number) => {
    setPlayback((prev) => ({ ...prev, volume: vol }));
    await activityApi.sendControl('VOLUME', { volume: vol, guild_id: context?.guildId });
  };

  const handleShuffle = async () => {
    setPlayback((prev) => ({ ...prev, is_shuffled: !prev.is_shuffled }));
    await activityApi.sendControl('SHUFFLE', { guild_id: context?.guildId });
  };

  const handleRepeat = async () => {
    const modes: Array<'off' | 'track' | 'queue'> = ['off', 'track', 'queue'];
    const nextMode = modes[(modes.indexOf(playback.repeat_mode) + 1) % modes.length];
    setPlayback((prev) => ({ ...prev, repeat_mode: nextMode }));
    await activityApi.sendControl('REPEAT', { mode: nextMode, guild_id: context?.guildId });
  };

  const handlePlayTrack = async (track: Track) => {
    if (!context) return;
    setPlayback((prev) => ({
      ...prev,
      current_track: track,
      is_playing: true,
      is_paused: false,
      position: 0,
      duration: track.duration || 210,
    }));
    await activityApi.enqueueTrack(track, context.guildId, context.channelId, context.currentUser.global_name || context.currentUser.username);
    setSearchQuery('');
    setTimeout(() => refreshPlayback(), 800);
  };

  const handleEnqueueTrack = async (track: Track) => {
    if (!context) return;
    setQueue((prev) => [...prev, track]);
    await activityApi.enqueueTrack(track, context.guildId, context.channelId, context.currentUser.global_name || context.currentUser.username);
    setSearchQuery('');
  };

  const handlePlayGenre = (genre: GenreCategory) => {
    if (!genre.tracks.length) return;
    handlePlayTrack(genre.tracks[0]);
    // Enqueue remainder
    for (let i = 1; i < genre.tracks.length; i++) {
      handleEnqueueTrack(genre.tracks[i]);
    }
  };

  const handleVoteSkip = async () => {
    if (!context) return;
    const res = await activityApi.voteSkip(context.guildId, context.channelId, context.currentUser.id);
    if (res?.data) {
      setSkipVotes({ votes: res.data.votes, needed: res.data.needed });
    }
  };

  const user: DiscordUser = context?.currentUser || {
    id: '872384645373788170',
    username: 'theee.ug',
    discriminator: '0',
    avatar: null,
    global_name: 'TheRealRai',
  };

  return (
    <div className="activity-container">
      {/* Top Header */}
      <ActivityHeader
        currentUser={user}
        searchQuery={searchQuery}
        onSearchChange={setSearchQuery}
        channelName="Solo <3"
        onUpgradeClick={() => window.open('https://rai-discord-bot.onrender.com/premium', '_blank')}
      />

      {/* Floating Search Results */}
      {searchQuery.trim() && (
        <SearchResults
          results={searchResults}
          onPlayTrack={handlePlayTrack}
          onEnqueueTrack={handleEnqueueTrack}
          onClose={() => setSearchQuery('')}
        />
      )}

      {/* Activity Body */}
      <div className="activity-body">
        {/* Left Icon Dock */}
        <ActivitySidebar
          currentView={currentView}
          onViewChange={setCurrentView}
          queueCount={queue.length}
          onToggleQueue={() => setIsQueueOpen(!isQueueOpen)}
          isQueueOpen={isQueueOpen}
        />

        {/* Main Content View */}
        <main className="activity-main">
          {currentView === 'home' && (
            <>
              {/* Genre Carousel matching screenshot */}
              <GenreShelves
                genres={genres}
                onPlayGenre={handlePlayGenre}
                onPlayTrack={handlePlayTrack}
              />

              {/* Your Recents matching screenshot */}
              <RecentlyPlayed
                tracks={recentTracks}
                onPlayTrack={handlePlayTrack}
                onEnqueueTrack={handleEnqueueTrack}
              />
            </>
          )}

          {currentView === 'search' && (
            <div style={{ maxWidth: 700 }}>
              <h2 style={{ fontSize: 18, color: '#fff', marginBottom: 12 }}>Search Music Catalog</h2>
              <p style={{ color: '#8c82a2', fontSize: 13, marginBottom: 20 }}>
                Type any song, artist, album, or YouTube/SoundCloud URL in the search bar above to stream into the voice channel.
              </p>
              <RecentlyPlayed tracks={recentTracks} onPlayTrack={handlePlayTrack} onEnqueueTrack={handleEnqueueTrack} />
            </div>
          )}

          {currentView === 'library' && (
            <div style={{ padding: '20px 0' }}>
              <h2 style={{ fontSize: 18, color: '#fff', marginBottom: 8 }}>Your Server Library</h2>
              <p style={{ color: '#8c82a2', fontSize: 13, marginBottom: 16 }}>Playlists and shared favorites saved by members of this voice room.</p>
              <RecentlyPlayed tracks={recentTracks} onPlayTrack={handlePlayTrack} onEnqueueTrack={handleEnqueueTrack} />
            </div>
          )}

          {currentView === 'favorites' && (
            <div style={{ padding: '20px 0' }}>
              <h2 style={{ fontSize: 18, color: '#fff', marginBottom: 8 }}>Liked Songs</h2>
              <p style={{ color: '#8c82a2', fontSize: 13, marginBottom: 16 }}>Your personal saved tracks across Discord activities.</p>
              <RecentlyPlayed tracks={recentTracks.slice(0, 2)} onPlayTrack={handlePlayTrack} onEnqueueTrack={handleEnqueueTrack} />
            </div>
          )}

          {currentView === 'radio' && (
            <div style={{ padding: '20px 0' }}>
              <h2 style={{ fontSize: 18, color: '#fff', marginBottom: 8 }}>24/7 Rem Anime & Lofi Radio</h2>
              <p style={{ color: '#8c82a2', fontSize: 13, marginBottom: 16 }}>Continuous 24/7 non-stop chill streams for studying and gaming in voice channels.</p>
              <RecentlyPlayed tracks={recentTracks} onPlayTrack={handlePlayTrack} onEnqueueTrack={handleEnqueueTrack} />
            </div>
          )}

          {currentView === 'settings' && (
            <div style={{ padding: '20px 0', maxWidth: 600 }}>
              <h2 style={{ fontSize: 18, color: '#fff', marginBottom: 8 }}>Activity Audio Settings</h2>
              <p style={{ color: '#8c82a2', fontSize: 13, marginBottom: 20 }}>Configure stream fidelity, volume normalization, and Discord Activity preferences.</p>
              <div style={{ background: '#120e24', padding: 16, borderRadius: 12, border: '1px solid rgba(255,255,255,0.08)' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 12 }}>
                  <span style={{ fontSize: 13, color: '#fff', fontWeight: 600 }}>Audio Engine</span>
                  <span style={{ fontSize: 12, color: '#10b981', fontWeight: 700 }}>Lavalink v4 Opus (320kbps)</span>
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 12 }}>
                  <span style={{ fontSize: 13, color: '#fff', fontWeight: 600 }}>AI Maid Voice DJ</span>
                  <span style={{ fontSize: 12, color: '#c084fc', fontWeight: 700 }}>Rem Anime Commentary (Active)</span>
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span style={{ fontSize: 13, color: '#fff', fontWeight: 600 }}>Gaming Clutch Ducking</span>
                  <span style={{ fontSize: 12, color: '#38bdf8', fontWeight: 700 }}>Enabled (Hotkey 'C')</span>
                </div>
              </div>
            </div>
          )}
        {/* New placeholder pages */}
        {currentView === 'dashboard' && <UserDashboard />}
        {currentView === 'vip' && <RemVIP />}
        {currentView === 'search' && <SearchDiscover />}
        {currentView === 'queue' && <QueueLivePlayer />}
        {currentView === 'visualizer' && <StageVisualizer />}
        {currentView === 'soundboard' && <VoiceSoundboard />}
        {currentView === 'autodj' && <SmartAutoDJ />}
        {currentView === 'playlists' && <PlaylistsLibrary />}
        {currentView === 'equalizer' && <EqualizerDSP />}
        </main>

        {/* Shared Queue Drawer */}
        <QueueDrawer
          queue={queue}
          isOpen={isQueueOpen}
          onClose={() => setIsQueueOpen(false)}
          onClearQueue={async () => {
            setQueue([]);
            await activityApi.sendControl('CLEAR_QUEUE', { guild_id: context?.guildId });
          }}
          onPlayQueueTrack={async (idx) => {
            await activityApi.sendControl('SKIP', { index: idx, guild_id: context?.guildId });
            setTimeout(() => refreshPlayback(), 600);
          }}
        />
      </div>

      {/* Persistent Bottom Music Player */}
      <SharedPlayer
        playback={playback}
        onPlayPause={handlePlayPause}
        onSkip={handleSkip}
        onPrevious={handlePrevious}
        onSeek={handleSeek}
        onVolumeChange={handleVolume}
        onShuffle={handleShuffle}
        onRepeat={handleRepeat}
        onToggleQueue={() => setIsQueueOpen(!isQueueOpen)}
        isQueueOpen={isQueueOpen}
        onVoteSkip={handleVoteSkip}
        skipVotes={skipVotes}
      />
    </div>
  );
};

