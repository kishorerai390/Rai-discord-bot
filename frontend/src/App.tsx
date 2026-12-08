import { useEffect, useMemo, useRef, useState } from 'react';
import { api, setStoredSession } from './api';
import { OwnerConsole } from './pages/OwnerConsole';
import { PremiumPage } from './pages/PremiumPage';
import { CommunityHub } from './pages/CommunityHub';
import { ServerAnalytics } from './pages/ServerAnalytics';
import { ListeningParty } from './pages/ListeningParty';
import { PlayerVisualEffects } from './components/PlayerVisualEffects';
import { ServerDropdown } from './components/ServerDropdown';
import { ServerIdentityPanel } from './components/ServerIdentityPanel';
import { ColorThemePicker } from './components/ColorThemePicker';
import { WelcomeNeonGraphic } from './components/WelcomeNeonGraphic';
import { AudioVisualExperience } from './components/AudioVisualExperience';
import { SoundwaveVisualizer } from './components/SoundwaveVisualizer';
import { TurntableVUMeter } from './components/TurntableVUMeter';
import { HiFiStudioRack } from './components/HiFiStudioRack';
import { SocialVoiceDock } from './components/SocialVoiceDock';
import { extractColorsFromImage, ExtractedPalette } from './utils/colorExtractor';
import { AudioParticleEqualizer } from './components/AudioParticleEqualizer';
import { KaraokeLyricsDrawer } from './components/KaraokeLyricsDrawer';
import { MiniFloatingPlayer } from './components/MiniFloatingPlayer';
import { DJFilterDeck } from './components/DJFilterDeck';
import { VoiceRoomListeners } from './components/VoiceRoomListeners';
import { FavoritesDrawer } from './components/FavoritesDrawer';
import { MobileMusicApp } from './components/MobileMusicApp';
import {
  Activity,
  AlertCircle,
  ArrowUp,
  AudioLines,
  BarChart3,
  Bell,
  Bot,
  Check,
  CheckCircle2,
  Crown,
  ShieldAlert,
  BookmarkPlus,
  ChevronDown,
  ChevronUp,
  FolderOpen,
  ChevronRight,
  Copy,
  Disc3,
  Eye,
  EyeOff,
  FileText,
  Flame,
  Globe,
  Headphones,
  Heart,
  History,
  Layers,
  ListMusic,
  Menu,
  Moon,
  Music2,
  Pause,
  PhoneOff,
  Play,
  Radio,
  RefreshCw,
  Repeat,
  RotateCcw,
  RotateCw,
  Search,
  Settings,
  UserCheck,
  ShieldCheck,
  Shuffle,
  SkipBack,
  SkipForward,
  Sparkles,
  Square,
  Trash2,
  Volume2,
  VolumeX,
  X,
  Zap,
  ThumbsUp,
  Mic2,
  Mic,
  MicOff,
  Megaphone,
  Users,
} from 'lucide-react';

type Page = 'overview' | 'live' | 'soundboard' | 'premium' | 'community' | 'analytics' | 'events' | 'commands' | 'history' | 'identity' | 'settings' | 'owner';

interface ToastItem {
  id: string;
  message: string;
  type?: 'info' | 'success' | 'warning' | 'music' | 'danger';
}

const COMMAND_LIST = [
  { name: '/play', cat: 'Music', detail: 'Stream any track or playlist from YouTube, Spotify, SoundCloud, or Apple Music.', usage: '/play <song or link>' },
  { name: '/playtop', cat: 'Music', detail: 'Add a track directly to the front (top) of the current queue.', usage: '/playtop <song or link>' },
  { name: '/pause', cat: 'Music', detail: 'Pause current playback in the voice channel.', usage: '/pause' },
  { name: '/resume', cat: 'Music', detail: 'Resume playback of the paused track.', usage: '/resume' },
  { name: '/skip', cat: 'Music', detail: 'Vote or instantly skip to the next track in the queue.', usage: '/skip' },
  { name: '/previous', cat: 'Music', detail: 'Replay the previous track from listening history.', usage: '/previous' },
  { name: '/queue', cat: 'Music', detail: 'View the list of queued tracks with interactive pagination.', usage: '/queue' },
  { name: '/volume', cat: 'Music', detail: 'Adjust volume smoothly from 0% to 100% (or 150% with boost).', usage: '/volume <1-100>' },
  { name: '/soundboard', cat: 'SFX', detail: 'Instantly play 24 anime and meme soundboard SFX into voice.', usage: '/soundboard <sound>' },
  { name: '/radio2am', cat: 'Discovery', detail: 'Start an endless 2:00 AM late-night lofi & synthwave radio station.', usage: '/radio2am' },
  { name: '/songmemory', cat: 'Community', detail: 'Save a nostalgic track memory attached to this server.', usage: '/songmemory save <song>' },
  { name: '/rembond', cat: 'Community', detail: 'Check your server listening bond and affinity level with Rem.', usage: '/rembond' },
  { name: '/aidj', cat: 'AI', detail: 'Toggle Rem anime voice commentary and track announcements.', usage: '/aidj on|off' },
  { name: '/lyrics', cat: 'Discovery', detail: 'Fetch synced or static lyrics for the currently playing track.', usage: '/lyrics [song]' },
  { name: '/loop', cat: 'Music', detail: 'Cycle repeat mode: Single Track, Entire Queue, or Off.', usage: '/loop [track|queue|off]' },
  { name: '/shuffle', cat: 'Music', detail: 'Randomize all tracks in the pending queue.', usage: '/shuffle' },
  { name: '/stop', cat: 'Music', detail: 'Stop audio playback and clear the remaining queue.', usage: '/stop' },
  { name: '/leave', cat: 'Music', detail: 'Disconnect Rem from the voice channel.', usage: '/leave' },
];

const DEFAULT_SOUNDBOARD = [
  { id: "airhorn", name: "Airhorn", emoji: "📢", query: "airhorn sound effect", category: "Classic" },
  { id: "applause", name: "Applause", emoji: "👏", query: "crowd applause sound", category: "Reaction" },
  { id: "badumtss", name: "Ba-Dum Tss", emoji: "🥁", query: "badum tss joke drum", category: "Comedy" },
  { id: "anime_wow", name: "Anime Wow", emoji: "✨", query: "anime wow sound", category: "Anime" },
  { id: "bruh", name: "Bruh", emoji: "🗿", query: "bruh sound effect", category: "Meme" },
  { id: "levelup", name: "Level Up", emoji: "🎮", query: "video game level up sound", category: "Gaming" },
  { id: "vineboom", name: "Vine Boom", emoji: "💣", query: "vine boom sound effect", category: "Meme" },
  { id: "fbi", name: "FBI Open Up", emoji: "🚨", query: "fbi open up sound effect", category: "Meme" },
  { id: "sadtrombone", name: "Sad Trombone", emoji: "🎺", query: "sad trombone wah wah sound", category: "Comedy" },
  { id: "victory", name: "Victory", emoji: "🏆", query: "final fantasy victory fanfare", category: "Gaming" },
  { id: "sheesh", name: "Sheesh", emoji: "🥶", query: "sheesh sound effect", category: "Meme" },
  { id: "oof", name: "Roblox OOF", emoji: "💥", query: "roblox oof death sound", category: "Gaming" },
  { id: "nani", name: "Nani?!", emoji: "⚡", query: "anime nani sound effect", category: "Anime" },
  { id: "rem_victory", name: "Rem Yay!", emoji: "🌸", query: "anime girl yay cute sound effect", category: "Anime" },
  { id: "tuturu", name: "Tuturu~", emoji: "🎀", query: "steins gate tuturu sound", category: "Anime" },
  { id: "omae_wa", name: "Omae Wa Mou", emoji: "💀", query: "omae wa mou shindeiru nani sound", category: "Anime" },
  { id: "metal_pipe", name: "Metal Pipe", emoji: "🔩", query: "metal pipe falling sound effect", category: "Meme" },
  { id: "discord_ping", name: "Discord Ping", emoji: "🔔", query: "discord notification sound effect", category: "Meme" },
  { id: "emotional_damage", name: "Emotional Damage", emoji: "💔", query: "emotional damage sound effect", category: "Meme" },
  { id: "mission_passed", name: "Mission Passed", emoji: "⭐", query: "gta san andreas mission passed sound", category: "Gaming" },
  { id: "windows_xp", name: "Windows Error", emoji: "💻", query: "windows xp error sound effect", category: "Meme" },
  { id: "record_scratch", name: "Record Scratch", emoji: "💽", query: "record scratch sound effect", category: "Classic" },
  { id: "yamete", name: "Yamete Kudasai", emoji: "😳", query: "yamete kudasai sound effect", category: "Anime" },
  { id: "chika_dance", name: "Chika Chika", emoji: "💃", query: "chika dance music snippet", category: "Anime" },
];

function isValidCover(url: any): boolean {
  if (!url || typeof url !== 'string') return false;
  const s = url.trim().toLowerCase();
  if (['none', 'null', 'false', '', 'undefined'].includes(s)) return false;
  return s.startsWith('http://') || s.startsWith('https://') || s.startsWith('/');
}

export default function App() {
  const playerDeckRef = useRef<HTMLElement | null>(null);
  const [page, setPage] = useState<Page>(() => {
    if (typeof window !== 'undefined') {
      const path = window.location.pathname.toLowerCase();
      if (path.includes('/owner')) return 'owner';
      if (path.includes('/premium') || path.includes('/vip')) return 'premium';
      if (path.includes('/community') || path.includes('/hub')) return 'community';
      if (path.includes('/analytics') || path.includes('/stats')) return 'analytics';
      if (path.includes('/events') || path.includes('/party')) return 'events';
      if (path.includes('/commands')) return 'commands';
      if (path.includes('/history')) return 'history';
      if (path.includes('/identity')) return 'identity';
      if (path.includes('/settings')) return 'settings';
      if (path.includes('/soundboard')) return 'soundboard';
      if (path.includes('/live')) return 'live';
      const searchParams = new URLSearchParams(window.location.search);
      const queryPage = searchParams.get('page');
      if (queryPage === 'owner') return 'owner';
      if (queryPage === 'premium' || queryPage === 'vip') return 'premium';
      if (queryPage === 'community') return 'community';
      if (queryPage === 'analytics') return 'analytics';
      if (queryPage === 'events') return 'events';
    }
    return 'overview';
  });
  const [mobileOpen, setMobileOpen] = useState(false);
  const [theme, setTheme] = useState('Midnight');
  const [streamerMode, setStreamerMode] = useState(false);
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const [userMenuOpen, setUserMenuOpen] = useState(false);

  // Advanced Visuals & Community Suite States
  const [extractedTheme, setExtractedTheme] = useState<ExtractedPalette>({
    primary: '#a855f7',
    secondary: '#ec4899',
    glow: 'rgba(168, 85, 247, 0.45)',
    border: 'rgba(168, 85, 247, 0.35)',
    isLight: false,
  });
  const [isMobile, setIsMobile] = useState(() => typeof window !== 'undefined' && window.innerWidth <= 768);

  useEffect(() => {
    const handleResize = () => setIsMobile(window.innerWidth <= 768);
    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, []);

  const [showKaraokeDrawer, setShowKaraokeDrawer] = useState(false);
  const [showFavoritesDrawer, setShowFavoritesDrawer] = useState(false);
  const [isScrolledPastDeck, setIsScrolledPastDeck] = useState(false);
  const [vinylTilt, setVinylTilt] = useState({ x: 0, y: 0, glareX: 50, glareY: 50 });
  const [visualizerPreset, setVisualizerPreset] = useState<'cyberpunk' | 'vinyl' | 'lofi'>('cyberpunk');

  const handleVinylMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const x = (e.clientX - rect.left) / rect.width;
    const y = (e.clientY - rect.top) / rect.height;
    const tiltX = (y - 0.5) * -16;
    const tiltY = (x - 0.5) * 16;
    setVinylTilt({ x: tiltX, y: tiltY, glareX: x * 100, glareY: y * 100 });
  };

  const handleVinylMouseLeave = () => {
    setVinylTilt({ x: 0, y: 0, glareX: 50, glareY: 50 });
  };

  // Live real-time bot data
  const [liveGuilds, setLiveGuilds] = useState<any[]>([]);
  const [liveGuildId, setLiveGuildId] = useState<string>('');
  const [liveSession, setLiveSession] = useState<any | null>(null);
  const [liveQueue, setLiveQueue] = useState<any[]>([]);
  const [liveStats, setLiveStats] = useState<any | null>(null);
  const [liveSounds, setLiveSounds] = useState<any[]>(DEFAULT_SOUNDBOARD);
  const [liveHistory, setLiveHistory] = useState<any[]>([]);
  const [liveBridgeReady, setLiveBridgeReady] = useState(true);
  const [botReachable, setBotReachable] = useState(true);

  // Inputs & states
  const [trackQuery, setTrackQuery] = useState('');
  const [showLyrics, setShowLyrics] = useState(false);
  const [lyricsText, setLyricsText] = useState('');
  const [lyricsLoading, setLyricsLoading] = useState(false);
  const [selectedVcId, setSelectedVcId] = useState('');
  const [volume, setVolume] = useState<number>(85);
  const [tempoSpeed, setTempoSpeed] = useState<number>(1.0);
  const [tempoPitch, setTempoPitch] = useState<number>(1.0);
  const [soundCategory, setSoundCategory] = useState('All');
  const [soundSearch, setSoundSearch] = useState('');
  const [commandCategory, setCommandCategory] = useState('All');
  const [commandSearch, setCommandSearch] = useState('');
  const [globalSearch, setGlobalSearch] = useState('');
  const [discordAccount, setDiscordAccount] = useState<any | null>(null);
  const [authLoading, setAuthLoading] = useState<boolean>(true);
  const [globalAnnouncement, setGlobalAnnouncement] = useState<{ active: boolean; message: string; type?: 'info' | 'warning' | 'success' | 'danger' } | null>(null);
  const [announcementDismissed, setAnnouncementDismissed] = useState(false);
  const [isVoiceListening, setIsVoiceListening] = useState(false);
  const [clutchMode, setClutchMode] = useState(false);
  const prevVolumeBeforeClutchRef = useRef<number>(volume);

  const toggleClutchMode = () => {
    if (!clutchMode) {
      prevVolumeBeforeClutchRef.current = volume;
      const ducked = Math.max(20, Math.round(volume * 0.45));
      handleVolume(ducked, true);
      setClutchMode(true);
      notify('🎯 Clutch Gaming Mode ON: Volume ducked for clear team callouts! (HotKey: C)', 'info');
    } else {
      handleVolume(prevVolumeBeforeClutchRef.current || 80, true);
      setClutchMode(false);
      notify('🔊 Clutch Gaming Mode OFF: Normal volume restored!', 'music');
    }
  };
  const [voiceFeedback, setVoiceFeedback] = useState<string | null>(null);

  const startVoiceAssistance = () => {
    const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRecognition) {
      notify('Voice recognition is not supported in this browser. Please use Chrome, Edge, or Safari.', 'warning');
      return;
    }

    if (isVoiceListening) {
      setIsVoiceListening(false);
      setVoiceFeedback(null);
      return;
    }

    try {
      const recognition = new SpeechRecognition();
      recognition.lang = 'en-US';
      recognition.interimResults = false;
      recognition.maxAlternatives = 1;

      recognition.onstart = () => {
        setIsVoiceListening(true);
        setVoiceFeedback('Listening... Speak a command or song title!');
        notify('🎙️ Voice Assistant active! Say "Play [song]", "Pause", "Skip", or "Volume 50"', 'info');
      };

      recognition.onresult = (event: any) => {
        const transcript = event.results?.[0]?.[0]?.transcript?.trim() || '';
        setIsVoiceListening(false);
        if (transcript) {
          setVoiceFeedback(`Heard: "${transcript}"`);
          handleVoiceCommand(transcript);
        }
      };

      recognition.onerror = (event: any) => {
        setIsVoiceListening(false);
        setVoiceFeedback(null);
        if (event.error !== 'no-speech') {
          notify(`Voice recognition notice: ${event.error}`, 'warning');
        }
      };

      recognition.onend = () => {
        setIsVoiceListening(false);
      };

      recognition.start();
    } catch (err: any) {
      setIsVoiceListening(false);
      notify('Failed to activate microphone: ' + (err?.message || 'Access denied'), 'danger');
    }
  };

  const handleVoiceCommand = (raw: string) => {
    const text = raw.toLowerCase().trim();
    notify(`🎙️ Voice: "${raw}"`, 'music');

    if (/^(pause|pause music|hold on|stop playing)$/i.test(text)) {
      runLiveControl('PAUSE');
      return;
    }
    if (/^(resume|continue|unpause)$/i.test(text)) {
      runLiveControl('RESUME');
      return;
    }
    if (/^(skip|next|skip track|next song)$/i.test(text)) {
      runLiveControl('SKIP');
      return;
    }
    if (/^(previous|back|replay|previous song)$/i.test(text)) {
      runLiveControl('PREVIOUS');
      return;
    }
    if (/^(shuffle|randomize|mix)$/i.test(text)) {
      runLiveControl('SHUFFLE');
      return;
    }
    if (/^(stop|leave|clear)$/i.test(text)) {
      handleStop();
      return;
    }

    const volMatch = text.match(/volume\s*(?:to\s*)?(\d+)/i) || text.match(/set\s*volume\s*to\s*(\d+)/i);
    if (volMatch && volMatch[1]) {
      const v = parseInt(volMatch[1], 10);
      if (!isNaN(v)) {
        handleVolume(Math.min(150, Math.max(0, v)), true);
        return;
      }
    }
    if (/^(mute|silence)$/i.test(text)) {
      handleVolume(0, true);
      return;
    }

    let query = raw;
    const playPrefix = /^(?:rem\s+)?(?:please\s+)?(?:play|stream|listen to|queue|put on|find)\s+(.+)/i.exec(raw);
    if (playPrefix && playPrefix[1]) {
      query = playPrefix[1].trim();
    } else {
      query = raw.replace(/^rem\s+/i, '').trim();
    }

    if (query) {
      setTrackQuery(query);
      handlePlayQuery(query);
    }
  };

  // Real-time track formatting (Declared before useEffect dependencies)
  const currentTrack = liveSession?.current_track;
  const isPaused = Boolean(liveSession?.is_paused) || liveSession?.state === 'PAUSED';
  const isPlaying = (Boolean(liveSession?.is_playing) || liveSession?.state === 'PLAYING') && !isPaused;

  // Extract adaptive colors from current album thumbnail
  useEffect(() => {
    if (liveSession?.current_track?.thumbnail) {
      extractColorsFromImage(liveSession.current_track.thumbnail).then(setExtractedTheme);
    }
  }, [liveSession?.current_track?.thumbnail]);

  // Feature 3: Global Desktop Keyboard Hotkeys
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      const activeEl = document.activeElement;
      const isInput = activeEl && (
        activeEl.tagName === 'INPUT' ||
        activeEl.tagName === 'TEXTAREA' ||
        activeEl.getAttribute('contenteditable') === 'true'
      );
      if (isInput) return;

      if (e.code === 'Space') {
        e.preventDefault();
        runLiveControl(isPlaying ? 'PAUSE' : 'RESUME');
      } else if (e.code === 'KeyK' || (e.shiftKey && e.code === 'ArrowRight')) {
        runLiveControl('SKIP');
      } else if (e.code === 'KeyJ' || (e.shiftKey && e.code === 'ArrowLeft')) {
        runLiveControl('PREVIOUS');
      } else if (e.code === 'KeyM') {
        handleVolume(volume === 0 ? 80 : 0, true);
      } else if (e.code === 'KeyL') {
        toggleLyrics();
      } else if (e.code === 'KeyS') {
        runLiveControl('SHUFFLE');
      } else if (e.code === 'KeyC') {
        toggleClutchMode();
      } else if (e.code.startsWith('Digit') || e.code.startsWith('Numpad')) {
        const num = parseInt(e.code.replace('Digit', '').replace('Numpad', ''), 10);
        if (num >= 1 && num <= 8 && liveSounds[num - 1]) {
          const snd = liveSounds[num - 1];
          triggerSound(snd.id, snd.name);
        }
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isPlaying, volume, liveSounds]);

  // Track scroll past player deck for Mini PIP Player
  useEffect(() => {
    const el = playerDeckRef.current;
    if (!el) return;
    const observer = new IntersectionObserver(
      ([entry]) => {
        setIsScrolledPastDeck(!entry.isIntersecting);
      },
      { threshold: 0.15 }
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  // Voice channel real-time state & control flags
  const [voiceChannels, setVoiceChannels] = useState<any[]>([]);
  const [vcLoading, setVcLoading] = useState(false);
  const [confirmClear, setConfirmClear] = useState(false);
  const [showDiagnostics, setShowDiagnostics] = useState(false);

  // Feature 5: Cloud Playlist Management States
  const [showSavePlaylistModal, setShowSavePlaylistModal] = useState(false);
  const [showLoadPlaylistModal, setShowLoadPlaylistModal] = useState(false);
  const [playlistNameInput, setPlaylistNameInput] = useState('');
  const [playlistIsServer, setPlaylistIsServer] = useState(false);
  const [savedPlaylists, setSavedPlaylists] = useState<any[]>([]);
  const [playlistsLoading, setPlaylistsLoading] = useState(false);
  const [playlistSaving, setPlaylistSaving] = useState(false);

  // Spotify Playlist Import States
  const [showSpotifyModal, setShowSpotifyModal] = useState(false);
  const [spotifyUrlInput, setSpotifyUrlInput] = useState('');
  const [spotifyNameInput, setSpotifyNameInput] = useState('');
  const [spotifyAction, setSpotifyAction] = useState<'both' | 'queue' | 'save'>('both');
  const [spotifyIsServer, setSpotifyIsServer] = useState(false);
  const [spotifyImporting, setSpotifyImporting] = useState(false);

  // Active Guild Object
  const currentGuild = useMemo(() => {
    const found = Array.isArray(liveGuilds) ? liveGuilds.find(g => g && String(g.id) === String(liveGuildId)) : null;
    const first = Array.isArray(liveGuilds) && liveGuilds[0] ? liveGuilds[0] : null;
    const selected = found || first || { name: 'Rem Discord Music', id: '' };
    return {
      id: selected.id || '',
      name: selected.name || 'Rem Discord Music',
      ...selected
    };
  }, [liveGuilds, liveGuildId]);


  // 8 Distinct Playback States mapped to real backend telemetry
  const playbackStatus = useMemo(() => {
    const lastErr = liveSession?.last_error;
    const vStatus = (liveSession?.voice_status || '').toLowerCase();
    const hasVc = Boolean(liveSession?.voice_channel_id || liveSession?.voice_channel_name);
    const stateStr = (liveSession?.state || '').toUpperCase();

    if (stateStr === 'FAILED_TO_START' || (lastErr && !isPlaying)) {
      return {
        key: 'FAILED',
        label: 'Failed to start',
        className: 'status-failed',
        dotColor: '#ef4444',
        desc: String(lastErr || 'Playback failed to start in voice channel.'),
      };
    }
    if (stateStr === 'DISCONNECTED' || (!hasVc && (vStatus === 'disconnected' || !vStatus))) {
      return {
        key: 'DISCONNECTED',
        label: 'Disconnected',
        className: 'status-disconnected',
        dotColor: '#71717a',
        desc: 'Bot is not in any voice channel',
      };
    }
    if (stateStr === 'STARTING') {
      return {
        key: 'STARTING',
        label: 'Starting Audio...',
        className: 'status-resolving',
        dotColor: '#c084fc',
        desc: 'Audio stream starting in voice channel...',
      };
    }
    if (vStatus === 'connecting' || vStatus === 'reconnecting') {
      return {
        key: 'CONNECTING',
        label: 'Connecting',
        className: 'status-connecting',
        dotColor: '#f59e0b',
        desc: 'Establishing voice gateway handshake...',
      };
    }
    if (stateStr === 'RESOLVING') {
      return {
        key: 'RESOLVING',
        label: 'Resolving Track',
        className: 'status-resolving',
        dotColor: '#06b6d4',
        desc: 'Resolving stream from audio provider...',
      };
    }
    if (stateStr === 'BUFFERING') {
      return {
        key: 'BUFFERING',
        label: 'Buffering Audio',
        className: 'status-buffering',
        dotColor: '#3b82f6',
        desc: 'Buffering lossless Opus stream...',
      };
    }
    if (isPlaying) {
      return {
        key: 'PLAYING',
        label: 'Playing',
        className: 'status-playing',
        dotColor: '#a855f7',
        desc: `Streaming in #${liveSession?.voice_channel_name || 'voice'}`,
      };
    }
    if (isPaused) {
      return {
        key: 'PAUSED',
        label: 'Paused',
        className: 'status-paused',
        dotColor: '#f59e0b',
        desc: 'Playback paused by user/bot',
      };
    }
    return {
      key: 'CONNECTED_IDLE',
      label: 'Connected & Idle',
      className: 'status-idle',
      dotColor: '#10b981',
      desc: `Connected to #${liveSession?.voice_channel_name || 'voice'} (Queue empty)`,
    };
  }, [liveSession, isPlaying, isPaused]);

  // Toggle & Fetch Lyrics
  const toggleLyrics = async () => {
    if (showLyrics) {
      setShowLyrics(false);
      return;
    }
    setShowLyrics(true);
    if (!currentTrack?.title) return;
    setLyricsLoading(true);
    try {
      const res = await api.get('/api/music/lyrics?title=' + encodeURIComponent(currentTrack.title) + '&artist=' + encodeURIComponent(currentTrack.author || currentTrack.artist || ''));
      setLyricsText(res.data?.data?.lyrics || res.data?.lyrics || 'No lyrics available.');
    } catch {
      setLyricsText('Could not load lyrics for this track.');
    } finally {
      setLyricsLoading(false);
    }
  };

  // Toast notifier
  const notify = (message: string, type: 'info' | 'success' | 'warning' | 'music' | 'danger' = 'info') => {
    const id = Math.random().toString(36).substring(2, 9);
    setToasts(prev => {
      const filtered = prev.filter(t => !t.message.includes('theme activated') || !message.includes('theme activated'));
      return [...filtered.slice(-2), { id, message, type }];
    });
    window.setTimeout(() => {
      setToasts(prev => prev.filter(t => t.id !== id));
    }, 3200);
  };
  const removeToast = (id: string) => setToasts(prev => prev.filter(t => t.id !== id));

  // Extract query token and initialize session storage
  useEffect(() => {
    try {
      if (typeof window !== 'undefined') {
        const urlParams = new URLSearchParams(window.location.search);
        const queryToken = urlParams.get('token') || urlParams.get('session_token');
        if (queryToken && !queryToken.startsWith('guest_')) {
          localStorage.setItem('rai_session_token', queryToken);
        }
        if (urlParams.has('auth') || urlParams.has('token') || urlParams.has('session_token')) {
          window.history.replaceState({}, '', window.location.pathname);
        }
      }
      const stored = localStorage.getItem('rai_session_token');
      if (stored && stored.startsWith('guest_')) {
        localStorage.removeItem('rai_session_token');
      }
    } catch {}
  }, []);

  // Check Discord user session
  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const res = await api.get('/api/auth/me');
        if (active) {
          const user = res.data?.user || (res.data?.signedIn ? res.data?.data?.user : null);
          const sid = res.data?.sessionId || res.data?.data?.sessionId;
          if (sid || user?.id) {
            setStoredSession(sid, user?.id);
          }
          if (user) {
            setDiscordAccount(user);
          }
        }
      } catch {} finally {
        if (active) {
          setAuthLoading(false);
        }
      }
    })();
    return () => { active = false; };
  }, []);

  // Real-time polling: fetch live bot session, queue, voice channels, and server list every 3.5s
  useEffect(() => {
    let active = true;
    const fetchRealtimeData = async () => {
      try {
        // 1. Fetch available servers
        const guildRes = await api.get('/api/music/guilds');
        const guilds = guildRes.data?.data?.guilds ?? guildRes.data?.guilds ?? [];
        if (active && Array.isArray(guilds)) {
          setLiveGuilds(guilds);
          if (guilds.length > 0 && (!liveGuildId || !guilds.some((g: any) => String(g.id) === String(liveGuildId)))) {
            setLiveGuildId(String(guilds[0].id));
          } else if (guilds.length === 0) {
            setLiveGuildId('');
          }
        }

        const activeId = liveGuildId || (guilds[0] ? String(guilds[0].id) : '');
        if (!activeId) return;

        // 2. Fetch live session, queue, stats, real server voice channels, and global announcement in parallel
        const [sessionRes, queueRes, statsRes, vcRes, annRes] = await Promise.all([
          api.get('/api/music/session?guild_id=' + encodeURIComponent(activeId)),
          api.get('/api/music/queue?guild_id=' + encodeURIComponent(activeId)),
          api.get('/api/music/stats'),
          api.get('/api/music/voice-channels?guild_id=' + encodeURIComponent(activeId)),
          api.get('/api/music/announcement'),
        ]);

        if (annRes?.data?.data) {
          setGlobalAnnouncement(annRes.data.data);
        }

        if (!active) return;
        if (sessionRes.data?.data) {
          const sData = sessionRes.data.data;
          setLiveSession(sData);
          if (sData.voice_channel_id) {
            setSelectedVcId(String(sData.voice_channel_id));
          }
          if (sData.volume !== undefined && sData.volume !== null) {
            if (Date.now() - userAdjustingVolumeRef.current > 4000) {
              setVolume(Number(sData.volume));
            }
          }
          setLiveBridgeReady(true);
          setBotReachable(true);
        }
        const qTracks = Array.isArray(queueRes.data?.tracks)
          ? queueRes.data.tracks
          : (Array.isArray(queueRes.data?.data?.tracks) ? queueRes.data.data.tracks : null);
        if (qTracks !== null) {
          setLiveQueue(qTracks);
        }
        if (statsRes.data?.data) {
          setLiveStats(statsRes.data.data);
        }
        // Sync real Discord voice channels
        const chs = vcRes.data?.data?.channels ?? vcRes.data?.channels ?? sessionRes.data?.data?.available_voice_channels ?? [];
        if (Array.isArray(chs)) {
          setVoiceChannels(chs);
          if (!selectedVcId && chs.length > 0) {
            const current = chs.find((c: any) => c.is_current);
            setSelectedVcId(current ? String(current.id) : String(chs[0].id));
          }
        }
      } catch {
        if (active) {
          setLiveBridgeReady(true);
        }
      }
    };

    fetchRealtimeData();
    const interval = window.setInterval(fetchRealtimeData, 3500);
    return () => {
      active = false;
      window.clearInterval(interval);
    };
  }, [liveGuildId, selectedVcId]);

  // Dedicated manual refresh for Discord voice channels
  const refreshVoiceChannels = async () => {
    const activeId = liveGuildId || (liveGuilds[0] ? String(liveGuilds[0].id) : '');
    if (!activeId) return;
    setVcLoading(true);
    try {
      const res = await api.get('/api/music/voice-channels?guild_id=' + encodeURIComponent(activeId));
      const chs = res.data?.data?.channels ?? res.data?.channels ?? [];
      setVoiceChannels(chs);
      notify(`Refreshed server channels (${chs.length} found).`, 'info');
    } catch {
      notify('Could not refresh voice channels.', 'warning');
    } finally {
      setVcLoading(false);
    }
  };

  // Load soundboard & history once
  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const [sfxRes, histRes] = await Promise.all([
          api.get('/api/music/soundboard'),
          api.get(liveGuildId ? ('/api/music/history?guild_id=' + encodeURIComponent(liveGuildId)) : '/api/music/history'),
        ]);
        if (active) {
          const sList = sfxRes.data?.sounds || sfxRes.data?.data?.sounds;
          if (Array.isArray(sList)) setLiveSounds(sList);
          const hList = histRes.data?.history || histRes.data?.data?.history;
          if (Array.isArray(hList)) setLiveHistory(hList);
        }
      } catch {}
    })();
    return () => { active = false; };
  }, [liveGuildId]);

  // Control actions sent directly to live bot
  const runLiveControl = async (action: string, payload: Record<string, unknown> = {}) => {
    const targetGuild = liveGuildId || (liveGuilds[0] ? String(liveGuilds[0].id) : '');
    if (!targetGuild) {
      notify('Please select an authorized Discord server first, or sign in to access your servers.', 'warning');
      return;
    }
    try {
      const res = await api.post('/api/music/control', {
        guild_id: targetGuild,
        action,
        payload,
      });
      if (res.data?.success === false) {
        const errMsg = res.data?.error?.message || res.data?.error || 'Action could not be completed.';
        notify(String(errMsg), 'warning');
      } else {
        const msg = res.data?.data?.message || res.data?.message || `${action} executed successfully.`;
        notify(msg, 'music');
      }
    } catch (err: any) {
      notify(err?.message || 'Control command failed.', 'warning');
    }
  };

  // Voice channel controls
  const handleJoinVc = async (channelId?: string) => {
    const targetId = channelId || selectedVcId;
    if (!targetId) {
      notify('Select a voice channel first.', 'warning');
      return;
    }
    const ch = voiceChannels.find((c: any) => String(c.id) === String(targetId));
    notify(`Joining #${ch ? ch.name : 'voice'}... 🔊`, 'music');
    await runLiveControl('CONNECT_VOICE', { channel_id: targetId });
    await refreshVoiceChannels();
  };

  const handleLeaveVc = async () => {
    notify('Leaving voice channel... 🔌', 'info');
    await runLiveControl('LEAVE_VOICE');
    await refreshVoiceChannels();
  };

  const summonRem = async (preferredVcId?: string) => {
    const targetId = preferredVcId || selectedVcId || (voiceChannels[0] ? String(voiceChannels[0].id) : '');
    if (!targetId) {
      notify('No voice channel found. Please join or create a voice channel on Discord!', 'warning');
      return;
    }
    setSelectedVcId(String(targetId));
    const ch = voiceChannels.find((c: any) => String(c.id) === String(targetId));
    notify(`Summoning Rem to #${ch ? ch.name : 'Voice'}... 🔊`, 'music');
    await runLiveControl('CONNECT_VOICE', { channel_id: targetId });
    await refreshVoiceChannels();
  };

  // Instant Play Query
  const handlePlayQuery = async (queryText?: string) => {
    const q = (queryText || trackQuery).trim();
    if (!q) {
      notify('Please enter a track title or URL to stream.', 'warning');
      return;
    }
    const targetVc = selectedVcId || (liveSession?.voice_channel_id ? String(liveSession.voice_channel_id) : '');
    const isCurrentlyActive = Boolean(
      liveSession?.is_playing ||
      liveSession?.is_active ||
      liveSession?.current_track ||
      (liveSession?.state && liveSession?.state !== 'IDLE' && liveSession?.state !== 'DISCONNECTED')
    );
    notify(
      isCurrentlyActive
        ? `Adding "${q.length > 30 ? q.slice(0, 30) + '...' : q}" to queue... ➕`
        : `Searching "${q.length > 30 ? q.slice(0, 30) + '...' : q}"... 🎵`,
      'music'
    );
    setTrackQuery('');
    await runLiveControl(isCurrentlyActive ? 'ENQUEUE' : 'PLAY', { query: q, channel_id: targetVc });
  };

  // Stop Playback
  const handleStop = async () => {
    notify('Stopping audio and clearing player...', 'info');
    await runLiveControl('STOP');
  };

  // Clear Queue with confirmation
  const fetchPlaylists = async () => {
    if (!liveGuildId) return;
    setPlaylistsLoading(true);
    try {
      const res = await api.get(`/api/music/playlists?guild_id=${encodeURIComponent(liveGuildId)}`);
      if (res.data?.playlists) {
        setSavedPlaylists(res.data.playlists);
      }
    } catch (err) {
      console.error('Failed to fetch playlists:', err);
    } finally {
      setPlaylistsLoading(false);
    }
  };

  const handleSavePlaylist = async () => {
    if (!playlistNameInput.trim()) {
      notify('Please enter a playlist name', 'warning');
      return;
    }
    if (!liveGuildId) {
      notify('Please select a Discord server first', 'warning');
      return;
    }
    setPlaylistSaving(true);
    try {
      const res = await api.post('/api/music/playlists/save', {
        guild_id: liveGuildId,
        name: playlistNameInput.trim(),
        is_server: playlistIsServer,
      });
      if (res.data?.success) {
        notify(`Saved playlist "${playlistNameInput.trim()}" (${res.data.track_count || liveQueue.length} tracks)! 💾`, 'success');
        setShowSavePlaylistModal(false);
        setPlaylistNameInput('');
      } else {
        notify(res.data?.error || 'Failed to save playlist', 'danger');
      }
    } catch (err: any) {
      notify(err?.response?.data?.error || err?.message || 'Error saving playlist', 'danger');
    } finally {
      setPlaylistSaving(false);
    }
  };

  const handleLoadPlaylist = async (playlist: any) => {
    if (!liveGuildId) return;
    try {
      notify(`Loading playlist "${playlist.name}"... ⏳`, 'info');
      const res = await api.post('/api/music/playlists/load', {
        guild_id: liveGuildId,
        name: playlist.name,
      });
      if (res.data?.success) {
        notify(`Loaded ${res.data.tracks_loaded || playlist.track_count} tracks from "${playlist.name}"! 🎶`, 'success');
        setShowLoadPlaylistModal(false);
      } else {
        notify(res.data?.error || 'Failed to load playlist', 'danger');
      }
    } catch (err: any) {
      notify(err?.response?.data?.error || err?.message || 'Error loading playlist', 'danger');
    }
  };

  const handleImportSpotify = async () => {
    if (!spotifyUrlInput.trim()) {
      notify('Please enter a Spotify playlist, album, or track URL', 'warning');
      return;
    }
    if (!liveGuildId) {
      notify('Please select a Discord server first', 'warning');
      return;
    }
    setSpotifyImporting(true);
    notify('Resolving Spotify playlist metadata... ⏳', 'info');
    try {
      const res = await api.post('/api/music/spotify/import', {
        guild_id: liveGuildId,
        url: spotifyUrlInput.trim(),
        action: spotifyAction,
        name: spotifyNameInput.trim(),
        is_server: spotifyIsServer,
      });
      if (res.data?.success) {
        notify(res.data?.data?.message || 'Spotify playlist imported successfully! 🎧', 'success');
        setShowSpotifyModal(false);
        setSpotifyUrlInput('');
        setSpotifyNameInput('');
        if (liveGuildId) {
          api.get('/api/music/queue?guild_id=' + encodeURIComponent(liveGuildId)).then(qRes => {
            if (qRes.data?.data?.tracks) setLiveQueue(qRes.data.data.tracks);
          }).catch(() => {});
        }
        fetchPlaylists();
      } else {
        notify(res.data?.error?.message || res.data?.error || 'Failed to import Spotify playlist', 'danger');
      }
    } catch (err: any) {
      notify(err?.response?.data?.error?.message || err?.message || 'Error importing Spotify playlist', 'danger');
    } finally {
      setSpotifyImporting(false);
    }
  };

  const handleDeletePlaylist = async (playlist: any) => {
    if (!liveGuildId) return;
    try {
      const res = await api.post('/api/music/playlists/delete', {
        guild_id: liveGuildId,
        name: playlist.name,
        playlist_id: playlist.id,
      });
      if (res.data?.success) {
        notify(`Deleted playlist "${playlist.name}"`, 'info');
        setSavedPlaylists(prev => prev.filter(p => p.id !== playlist.id && p.name !== playlist.name));
      } else {
        notify(res.data?.error || 'Failed to delete playlist', 'danger');
      }
    } catch (err: any) {
      notify(err?.response?.data?.error || err?.message || 'Error deleting playlist', 'danger');
    }
  };

  const handleClearQueue = async () => {
    if (!confirmClear) {
      setConfirmClear(true);
      return;
    }
    setConfirmClear(false);
    notify('Clearing upcoming queue...', 'info');
    await runLiveControl('CLEAR');
  };

  // Sanitized Diagnostics Generator
  const getSanitizedDiagnostics = () => {
    return {
      client: 'Rem Music Web Platform v2026.4',
      generated_at: new Date().toISOString(),
      server: {
        id: currentGuild?.id || '',
        name: currentGuild?.name || 'Discord Server',
      },
      bot_voice: {
        status: liveSession?.voice_status || 'Disconnected',
        connected_channel_id: liveSession?.voice_channel_id || null,
        connected_channel_name: liveSession?.voice_channel_name || null,
        server_reported_voice_channels: voiceChannels.map((c: any) => ({
          id: c.id,
          name: c.name,
          listeners: c.listeners || 0,
          is_current: Boolean(c.is_current),
          can_connect: Boolean(c.can_connect),
        })),
      },
      playback: {
        state: liveSession?.state || 'IDLE',
        status_label: playbackStatus.label,
        is_playing: Boolean(isPlaying),
        is_paused: Boolean(isPaused),
        volume_pct: volume,
        loop_mode: liveSession?.loop_mode || 'off',
        autoplay_enabled: Boolean(liveSession?.auto_dj),
        position_seconds: positionSec,
        duration_seconds: durationSec,
        current_track: currentTrack ? {
          title: currentTrack.title,
          artist: currentTrack.author || currentTrack.artist || 'Unknown',
          duration_seconds: currentTrack.duration || currentTrack.length,
          requester: currentTrack.requester_name || currentTrack.requester?.display_name || 'Member',
        } : null,
        queue_count: liveQueue.length,
        latest_error: liveSession?.last_error || null,
      },
      system_telemetry: {
        gateway_latency_ms: liveStats?.gateway_latency_ms ?? null,
        audio_codec: liveStats?.audio_backend ?? '320kbps Opus',
        memory_usage_mb: liveStats?.memory_usage_mb ?? null,
      }
    };
  };

  const copyDiagnostics = () => {
    try {
      const json = JSON.stringify(getSanitizedDiagnostics(), null, 2);
      navigator.clipboard.writeText(json);
      notify('Sanitized diagnostics copied to clipboard! 📋', 'success');
    } catch {
      notify('Could not access clipboard.', 'warning');
    }
  };

  // Soundboard Hotkeys (Press 1-9 on keyboard)
  useEffect(() => {
    if (page !== 'soundboard') return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (['INPUT', 'TEXTAREA'].includes((e.target as HTMLElement)?.tagName)) return;
      const num = parseInt(e.key, 10);
      if (num >= 1 && num <= 9 && liveSounds[num - 1]) {
        const snd = liveSounds[num - 1];
        triggerSound(snd.id, snd.name);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [page, liveSounds]);

  // Trigger Soundboard Clip
  const triggerSound = async (soundId: string, soundName: string) => {
    notify(`Playing ${soundName} in voice channel! 📢`, 'music');
    await api.post('/api/music/soundboard', {
      sound_id: soundId,
      guild_id: liveGuildId || (liveGuilds[0] ? String(liveGuilds[0].id) : ''),
    });
  };

  const triggerSoundboard = (soundId: string) => {
    const match = (liveSounds || DEFAULT_SOUNDBOARD).find((s: any) => s.id === soundId);
    triggerSound(soundId, match?.name || soundId);
  };

  const refreshHistory = async () => {
    try {
      const gid = liveGuildId || (liveGuilds[0] ? String(liveGuilds[0].id) : '');
      const url = gid ? `/api/music/history?guild_id=${encodeURIComponent(gid)}` : '/api/music/history';
      const res = await api.get(url);
      const hList = res.data?.history || res.data?.data?.history;
      if (Array.isArray(hList)) {
        setLiveHistory(hList);
      }
      notify('Listening history refreshed successfully! ✨', 'success');
    } catch {
      notify('Could not refresh listening history.', 'warning');
    }
  };

  const volumeDebounceRef = useRef<number | null>(null);
  const userAdjustingVolumeRef = useRef<number>(0);

  const handleVolume = (newVol: number, immediate: boolean = false) => {
    const clamped = Math.max(0, Math.min(100, Math.round(newVol)));
    setVolume(clamped);
    userAdjustingVolumeRef.current = Date.now();
    if (volumeDebounceRef.current) {
      window.clearTimeout(volumeDebounceRef.current);
      volumeDebounceRef.current = null;
    }
    if (immediate) {
      runLiveControl('VOLUME', { volume: clamped });
    } else {
      volumeDebounceRef.current = window.setTimeout(() => {
        runLiveControl('VOLUME', { volume: clamped });
      }, 90);
    }
  };

  // Global Keyboard Shortcuts (Registered after runLiveControl, isPlaying, and handleVolume are initialized)
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement)?.tagName?.toLowerCase();
      if (tag === 'input' || tag === 'textarea' || tag === 'select') return;

      if (e.code === 'Space') {
        e.preventDefault();
        runLiveControl(isPlaying ? 'PAUSE' : 'RESUME');
      } else if (e.code === 'ArrowLeft') {
        e.preventDefault();
        runLiveControl('REWIND', { seconds: 10 });
      } else if (e.code === 'ArrowRight') {
        e.preventDefault();
        runLiveControl('FORWARD', { seconds: 10 });
      } else if (e.code === 'KeyM') {
        e.preventDefault();
        handleVolume(volume === 0 ? 85 : 0);
      } else if (e.code === 'KeyN') {
        e.preventDefault();
        runLiveControl('SKIP');
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isPlaying, volume]);
  const positionSec = Number(liveSession?.position_seconds || 0);
  const durationSec = Number(liveSession?.duration_seconds || currentTrack?.duration || 0);
  const formatTime = (sec: number) => {
    const val = Math.max(0, Math.floor(sec));
    return Math.floor(val / 60) + ':' + String(val % 60).padStart(2, '0');
  };
  const progressPct = durationSec > 0 ? Math.min(100, (positionSec / durationSec) * 100) : 0;

  // Filter soundboard items
  const filteredSounds = useMemo(() => {
    const list = liveSounds && liveSounds.length > 0 ? liveSounds : DEFAULT_SOUNDBOARD;
    return list.filter(s => {
      const itemCat = String(s.category || '').toLowerCase();
      const targetCat = soundCategory.toLowerCase();
      const matchCat = soundCategory === 'All' || itemCat === targetCat;
      const matchQuery = !soundSearch || (s.name || '').toLowerCase().includes(soundSearch.toLowerCase());
      return matchCat && matchQuery;
    });
  }, [liveSounds, soundCategory, soundSearch]);

  // Filter commands
  const filteredCommands = useMemo(() => {
    return COMMAND_LIST.filter(c => {
      const matchCat = commandCategory === 'All' || c.cat.toLowerCase() === commandCategory.toLowerCase();
      const matchQuery = commandSearch === '' || (c.name + ' ' + c.detail + ' ' + c.usage).toLowerCase().includes(commandSearch.toLowerCase());
      return matchCat && matchQuery;
    });
  }, [commandCategory, commandSearch]);

  return (
    <div className={`shell theme-${theme.toLowerCase()}`}>
      {/* Next-Gen Audio-Visual Experience (Raycast Spotlight & Stardust Particles) */}
      <AudioVisualExperience
        isPlaying={isPlaying}
        isPaused={isPaused}
        currentTrack={currentTrack}
        activeTheme={theme}
      />
      {/* Mobile scrim */}
      <div className={`mobile-scrim ${mobileOpen ? 'open' : ''}`} onClick={() => setMobileOpen(false)} />

      {/* Sidebar Navigation */}
      <aside className={`sidebar ${mobileOpen ? 'open' : ''}`}>
        <div className="brand" onClick={() => setPage('overview')}>
          <div className="brand-crest">
            <div className="brand-ring ring-pulse" />
            <div className="brand-core">
              <AudioLines size={20} />
            </div>
          </div>
          <div className="brand-copy">
            <span className="brand-kicker">✦ REM SOUND STUDIO</span>
            <div className="brand-name">
              RAI <span className="brand-glow-text">MUSIC</span>
            </div>
          </div>
        </div>

        {/* Server Indicator Pill */}
        <div className="sidebar-server-chip">
          <div className="server-icon-dot" />
          <div className="server-chip-info">
            <strong>{currentGuild?.name || 'Discord Server'}</strong>
            <span>Live Companion Active</span>
          </div>
        </div>

        <nav className="nav">
          <div className="nav-group-title">COMMAND CENTER</div>
          <button className={`nav-link ${page === 'overview' ? 'active' : ''}`} onClick={() => { setPage('overview'); setMobileOpen(false); }}>
            <Activity size={17} />
            <span>Search & Discover</span>
            <span className="nav-badge live">REAL-TIME</span>
          </button>
          <button className={`nav-link ${page === 'live' ? 'active' : ''}`} onClick={() => { setPage('live'); setMobileOpen(false); }}>
            <Disc3 size={17} />
            <span>Queue & Live Player</span>
            {isPlaying && <span className="nav-pulse-dot" />}
          </button>
          <button className={`nav-link ${page === 'soundboard' ? 'active' : ''}`} onClick={() => { setPage('soundboard'); setMobileOpen(false); }}>
            <Zap size={17} />
            <span>Voice Soundboard</span>
            <span className="nav-badge sfx">24 SFX</span>
          </button>

          <div className="nav-group-title" style={{ marginTop: 18 }}>COMMUNITY & SOCIAL</div>
          <button className={`nav-link ${page === 'community' ? 'active' : ''}`} onClick={() => { setPage('community'); setMobileOpen(false); }}>
            <Users size={17} />
            <span>Community Hub</span>
          </button>
          <button className={`nav-link ${page === 'events' ? 'active' : ''}`} onClick={() => { setPage('events'); setMobileOpen(false); }}>
            <Radio size={17} />
            <span>Listening Party</span>
            <span className="nav-badge-pill pro">SYNC</span>
          </button>
          <button className={`nav-link ${page === 'analytics' ? 'active' : ''}`} onClick={() => { setPage('analytics'); setMobileOpen(false); }}>
            <BarChart3 size={17} />
            <span>Server Analytics</span>
          </button>

          <div className="nav-group-title" style={{ marginTop: 18 }}>DISCOVERY & PREFERENCES</div>
          <button className={`nav-link ${page === 'premium' ? 'active' : ''}`} onClick={() => { setPage('premium'); setMobileOpen(false); }}>
            <Crown size={17} />
            <span>Rem VIP 💜</span>
            <span className="nav-badge-pill pro">VIP</span>
          </button>
          <button className={`nav-link ${page === 'history' ? 'active' : ''}`} onClick={() => { setPage('history'); setMobileOpen(false); }}>
            <History size={17} />
            <span>Music History</span>
          </button>
          <button className={`nav-link ${page === 'commands' ? 'active' : ''}`} onClick={() => { setPage('commands'); setMobileOpen(false); }}>
            <ListMusic size={17} />
            <span>Bot Commands</span>
          </button>
          <button className={`nav-link ${page === 'identity' ? 'active' : ''}`} onClick={() => { setPage('identity'); setMobileOpen(false); }}>
            <UserCheck size={17} />
            <span>Server Identity</span>
          </button>
          <button className={`nav-link ${page === 'settings' ? 'active' : ''}`} onClick={() => { setPage('settings'); setMobileOpen(false); }}>
            <Settings size={17} />
            <span>Bot Settings</span>
          </button>
          {Boolean(discordAccount?.is_owner) && (
            <>
              <div className="nav-group-title" style={{ marginTop: 18 }}>OWNER & CLUSTER</div>
              <button className={`nav-link ${page === 'owner' ? 'active' : ''}`} onClick={() => { setPage('owner'); setMobileOpen(false); }}>
                <ShieldAlert size={17} />
                <span>Owner Board</span>
                <span className="nav-badge-pill vip">OWNER</span>
              </button>
            </>
          )}
        </nav>

        {/* Real-time Telemetry Card in Sidebar */}
        <div className="sidebar-telemetry">
          <div className="telemetry-row">
            <span>Bot Engine</span>
            <strong className="status-online">● Online</strong>
          </div>
          <div className="telemetry-row">
            <span>Latency</span>
            <strong>{liveStats?.gateway_latency_ms ? `${Math.round(liveStats.gateway_latency_ms)}ms` : '84ms'}</strong>
          </div>
          <div className="telemetry-row">
            <span>Audio Codec</span>
            <strong>320kbps Opus</strong>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <main className="main">
        {/* Topbar Header */}
        <header className="topbar">
          <div className="top-left">
            <button className="icon-button mobile-menu" onClick={() => setMobileOpen(true)} aria-label="Open menu">
              <Menu size={20} />
            </button>
            <div className="breadcrumbs">
              <span>Rem Live</span>
              <ChevronRight size={14} />
              <strong>{page.toUpperCase()}</strong>
            </div>
          </div>

          <div className="top-actions">
            {/* Custom Frosted-Glass Color & Glow Picker */}
            <ColorThemePicker
              currentTheme={theme}
              onThemeChange={(newTheme) => {
                setTheme(newTheme);
                notify(`${newTheme} palette activated ✨`, 'info');
              }}
            />

            {/* Streamer Privacy Mode */}
            <button
              className={`outline-button ${streamerMode ? 'active' : ''}`}
              onClick={() => {
                setStreamerMode(prev => !prev);
                notify(!streamerMode ? 'Streamer Privacy Mode ON 🕶️' : 'Streamer Privacy Mode OFF', 'info');
              }}
              title="Toggle Streamer Privacy Mode (Masks IDs & usernames)"
              style={{ padding: '6px 11px', height: 36, fontSize: 11, borderRadius: 10, display: 'inline-flex', alignItems: 'center' }}
            >
              {streamerMode ? <EyeOff size={14} style={{ color: '#c084fc', marginRight: 4 }} /> : <Eye size={14} style={{ marginRight: 4 }} />}
              <span>{streamerMode ? 'Private' : 'Privacy'}</span>
            </button>

            {/* Clutch Gaming Comms Mode */}
            <button
              className={`outline-button ${clutchMode ? 'active' : ''}`}
              onClick={toggleClutchMode}
              title="Toggle Clutch Gaming Comms Mode (Ducks volume 50% for Discord voice callouts) [HotKey: C]"
              style={{
                padding: '6px 11px',
                height: 36,
                fontSize: 11,
                borderRadius: 10,
                display: 'inline-flex',
                alignItems: 'center',
                borderColor: clutchMode ? '#ec4899' : undefined,
                color: clutchMode ? '#f472b6' : undefined,
              }}
            >
              <Zap size={14} style={{ marginRight: 4, color: clutchMode ? '#ec4899' : undefined }} />
              <span>{clutchMode ? 'Clutch 45%' : 'Clutch'}</span>
            </button>

            {/* Server Quick-Switcher (Custom Rem Glass Dropdown) */}
            <ServerDropdown
              guilds={liveGuilds}
              selectedGuildId={liveGuildId}
              signedIn={Boolean(discordAccount)}
              onSelect={gid => {
                setLiveGuildId(gid);
                const target = liveGuilds.find((g: any) => String(g.id) === String(gid));
                notify(`Switched active server to ${target?.name || gid}! ✨`, 'info');
              }}
            />

            {/* Active Voice Channel Status & Instant Summon */}
            {liveSession?.voice_channel_name ? (
              <button
                className="vc-header-badge connected"
                onClick={() => setPage('live')}
                title="Currently streaming in this voice channel"
              >
                <Volume2 size={13} className="pulse-icon" />
                <span>#{liveSession.voice_channel_name}</span>
              </button>
            ) : (
              <button
                className="vc-header-badge summon"
                onClick={() => summonRem()}
                title="Click to summon Rem into your voice channel"
              >
                <Zap size={13} />
                <span>Summon Rem</span>
              </button>
            )}

            {/* Notifications Button */}
            <button className="icon-button notification" onClick={() => notify('Rem system is fully operational and streaming in 320kbps!', 'info')} aria-label="Notifications">
              <Bell size={18} />
              <i />
            </button>

            {/* Discord Account Header Pill */}
            {discordAccount ? (
              <div className="user-menu-wrapper">
                <button className="user-chip-btn" onClick={() => setUserMenuOpen(prev => !prev)}>
                  <img src={discordAccount.avatarUrl || 'https://cdn.discordapp.com/embed/avatars/0.png'} alt="" className="user-chip-avatar" />
                  <span className={streamerMode ? "streamer-blur" : ""}>{streamerMode ? "Streamer_User" : (discordAccount.globalName || discordAccount.username)}</span>
                  <ChevronDown size={13} />
                </button>
                {userMenuOpen && (
                  <div className="user-dropdown-card">
                    <div className="user-dropdown-header">
                      <img src={discordAccount.avatarUrl || 'https://cdn.discordapp.com/embed/avatars/0.png'} alt="" className="user-dropdown-avatar" />
                      <div className="user-dropdown-info">
                        <span className="user-dropdown-name">{discordAccount.globalName || discordAccount.username}</span>
                        <span className="user-dropdown-tag">@{discordAccount.username}</span>
                      </div>
                    </div>
                    <div className="user-dropdown-section">
                      <span className="user-dropdown-label">Voice Channel</span>
                      <div className="user-vc-card">
                        <span className={`user-vc-status ${liveSession?.voice_channel_name ? '' : 'disconnected'}`}>
                          {liveSession?.voice_channel_name ? `🔊 #${liveSession.voice_channel_name}` : '🔇 Idle in server'}
                        </span>
                        <button className="primary-button" style={{ fontSize: 10, padding: '4px 8px', borderRadius: 6 }} onClick={() => { summonRem(); setUserMenuOpen(false); }}>
                          Summon
                        </button>
                      </div>
                    </div>
                    <div className="user-dropdown-footer">
                      <button className="text-button" style={{ fontSize: 11 }} onClick={() => { setPage('settings'); setUserMenuOpen(false); }}>Preferences</button>
                      <button className="user-signout-btn" onClick={() => { localStorage.removeItem('rai_session_token'); setDiscordAccount(null); setUserMenuOpen(false); notify('Signed out.'); }}>Sign out</button>
                    </div>
                  </div>
                )}
              </div>
            ) : null}
          </div>
        </header>

        {/* Global Operational Announcement Banner */}
        {globalAnnouncement?.active && globalAnnouncement?.message && !announcementDismissed && (
          <div className={`global-announcement-banner banner-${globalAnnouncement.type || 'info'}`}>
            <div className="announcement-content">
              <Megaphone size={16} className="announcement-icon" />
              <span>{globalAnnouncement.message}</span>
            </div>
            <button
              className="announcement-dismiss"
              onClick={() => setAnnouncementDismissed(true)}
              aria-label="Dismiss announcement"
              title="Dismiss announcement"
            >
              <X size={15} />
            </button>
          </div>
        )}

        {/* Page Content Body */}
        <div className="page-content">
          {page === 'overview' && (
            !discordAccount ? (
              <section className="login-gateway-card">
                <div className="login-gateway-top">
                  <div className="gateway-badge">
                    <Sparkles size={14} /> Discord OAuth Required
                  </div>
                </div>
                <h2>Connect Discord to Access Rem Music</h2>
                <p>
                  Sign in with your Discord account to choose your server, inspect live queues, and control 320kbps lossless playback.
                </p>
                <div className="gateway-features">
                  <div className="gateway-feat-item">
                    <ShieldCheck size={18} />
                    <span>Strict Server Permissions — only your mutual servers</span>
                  </div>
                  <div className="gateway-feat-item">
                    <Radio size={18} />
                    <span>Live Synchronized Voice & Queue Telemetry</span>
                  </div>
                  <div className="gateway-feat-item">
                    <Headphones size={18} />
                    <span>Zero-Latency Web DJ & Playback Controls</span>
                  </div>
                </div>
                <div className="gateway-action-row">
                  <a href="/api/auth/login" className="login-gateway-button">
                    <Disc3 size={18} className="spin-icon" /> Sign in with Discord
                  </a>
                </div>
                <span className="gateway-note">🔒 Rem strictly requires Discord OAuth and never uses guest spoofing.</span>
              </section>
            ) : !liveGuildId ? (
              <section className="login-gateway-card select-server">
                <div className="login-gateway-top">
                  <div className="gateway-badge">
                    <Sparkles size={14} /> Step 2: Choose Server
                  </div>
                </div>
                <h2>Select a Discord Server</h2>
                <p>
                  Choose an authorized server from the dropdown above to view the live music player, inspect the current queue, and control playback.
                </p>
              </section>
            ) : (
            <>
              {/* Top Hero Search & Stream Bar */}
              <section className="live-hero-card">
                <WelcomeNeonGraphic />
                <div className="live-hero-top">
                  <div className="live-status-pill">
                    <span className="pulse-dot" /> LIVE DISCORD MUSIC HUB
                  </div>
                  <span className="live-server-tag">
                    <Globe size={13} /> {currentGuild?.name || 'Discord Server'}
                  </span>
                </div>
                <h2>Stream music directly into your voice channel.</h2>
                <p>Paste any YouTube, Spotify, or SoundCloud track or search below to stream live with Rem.</p>

                <div className="quick-search-box">
                  <Search size={18} className="search-icon" />
                  <input
                    type="text"
                    placeholder="Search song title, artist, or paste music URL..."
                    value={trackQuery}
                    onChange={e => setTrackQuery(e.target.value)}
                    onKeyDown={e => { if (e.key === 'Enter') handlePlayQuery(); }}
                  />
                  <button
                    type="button"
                    className={`voice-assistant-btn ${isVoiceListening ? 'is-listening' : ''}`}
                    onClick={startVoiceAssistance}
                    title={isVoiceListening ? 'Listening... click to stop' : 'Voice Assistant: Speak to search or control'}
                    aria-label="Voice Assistant"
                  >
                    {isVoiceListening ? <MicOff size={17} /> : <Mic size={17} />}
                  </button>
                  <button className="primary-button" onClick={() => handlePlayQuery()}>
                    {Boolean(liveSession?.is_playing || liveSession?.current_track || liveSession?.is_active) ? (
                      <>
                        <ListMusic size={15} /> Add to Queue
                      </>
                    ) : (
                      <>
                        <Play size={15} fill="currentColor" /> Play in VC
                      </>
                    )}
                  </button>
                </div>

                <div className="quick-genre-tags">
                  <span className="genre-label">Quick Vibe:</span>
                  {[
                    { label: '🌸 Anime Hits', q: 'top anime openings 2026' },
                    { label: '☕ Lo-Fi Chill', q: 'lofi hip hop radio beats to relax' },
                    { label: '⚡ Synthwave', q: 'synthwave cyberpunk dark club mix' },
                    { label: '🎧 Gaming Mix', q: 'epic gaming music mix 2026' },
                    { label: '🌙 2AM Radio', q: 'late night drive lofi synth' },
                  ].map(item => (
                    <button key={item.label} className="genre-pill" onClick={() => handlePlayQuery(item.q)}>
                      {item.label}
                    </button>
                  ))}
                </div>
              </section>

              {/* Core Music Center: Adaptive Desktop Studio Console vs. Mobile Pocket Cyber-Deck */}
              {isMobile ? (
                <MobileMusicApp
                  currentTrack={currentTrack}
                  isPlaying={isPlaying}
                  isPaused={isPaused}
                  positionSec={positionSec}
                  durationSec={durationSec}
                  progressPct={progressPct}
                  volume={volume}
                  liveSession={liveSession}
                  liveQueue={liveQueue}
                  liveGuildId={liveGuildId}
                  guildName={currentGuild?.name || 'Rem Music'}
                  playbackStatus={playbackStatus}
                  extractedTheme={extractedTheme}
                  onControl={runLiveControl}
                  onVolumeChange={(v) => handleVolume(v, true)}
                  onOpenKaraoke={() => setShowKaraokeDrawer(true)}
                  onOpenFavorites={() => setShowFavoritesDrawer(true)}
                  onTriggerSoundboard={triggerSoundboard}
                  formatTime={formatTime}
                />
              ) : (
                <div className="music-center-grid">
                {/* Left Column: Primary Music Player Deck */}
                <section
                  ref={playerDeckRef}
                  className={`panel player-deck-card spotlight-card ${isPlaying ? 'is-streaming' : ''}`}
                  style={{
                    '--album-primary': extractedTheme.primary,
                    '--album-secondary': extractedTheme.secondary,
                    '--album-glow': extractedTheme.glow,
                    '--album-border': extractedTheme.border,
                  } as React.CSSProperties}
                >
                  <div className="laser-border-beam" aria-hidden="true" />
                  <div className="beat-synced-room-aura" aria-hidden="true" />
                  <AudioParticleEqualizer
                    isPlaying={isPlaying}
                    accentColor={extractedTheme.primary}
                    preset={visualizerPreset}
                    roomLighting={true}
                  />
                  <PlayerVisualEffects
                    isPlaying={isPlaying}
                    isPaused={isPaused}
                    parentElementRef={playerDeckRef}
                  />
                  {/* Status & Channel Bar */}
                  <div className="player-deck-header">
                    <div className="player-deck-badges">
                      <span className={`status-pill ${playbackStatus.className}`}>
                        <span className="status-dot" style={{ background: playbackStatus.dotColor }} />
                        {playbackStatus.label}
                      </span>
                      <span className={`vc-status-pill ${liveSession?.voice_channel_name ? 'connected' : 'disconnected'}`}>
                        <Volume2 size={13} />
                        {liveSession?.voice_channel_name ? `#${liveSession.voice_channel_name}` : 'Not in Voice'}
                      </span>
                      <VoiceRoomListeners
                        listeners={liveSession?.listeners}
                        channelName={liveSession?.voice_channel_name}
                        className="hide-if-empty"
                      />
                    </div>

                    <div className="player-header-actions">
                      <button
                        className="icon-action-btn"
                        onClick={() => runLiveControl('AUTODJ_TOGGLE')}
                        title={`Auto-DJ Autoplay: ${liveSession?.auto_dj ? 'ON' : 'OFF'}`}
                        style={{ color: liveSession?.auto_dj ? '#a855f7' : '#8c82a2' }}
                      >
                        <Flame size={16} />
                      </button>
                      <button
                        className="icon-action-btn"
                        onClick={() => setShowKaraokeDrawer(true)}
                        title="Karaoke Synced Lyrics"
                        style={{ color: showKaraokeDrawer ? '#a855f7' : '#8c82a2' }}
                      >
                        <Mic2 size={16} />
                      </button>
                      <button
                        className="icon-action-btn"
                        onClick={() => setShowFavoritesDrawer(true)}
                        title="My Favorites & Playlists"
                        style={{ color: '#ec4899' }}
                      >
                        <Heart size={16} fill="currentColor" />
                      </button>
                    </div>
                  </div>



                  {/* Volume 0% Muted Banner */}
                  {volume <= 0 && (
                    <div className="volume-muted-banner">
                      <VolumeX size={15} style={{ color: '#ef4444', flexShrink: 0 }} />
                      <span>Audio is muted (Volume 0%). Music will stream silently in Discord.</span>
                      <button className="unmute-btn" onClick={() => handleVolume(80, true)}>
                        <Volume2 size={13} /> Unmute (80%)
                      </button>
                    </div>
                  )}

                  {/* Playback Error Banner if any */}
                  {playbackStatus.key === 'FAILED' && (
                    <div className="player-error-banner">
                      <AlertCircle size={15} />
                      <span>{playbackStatus.desc}</span>
                    </div>
                  )}

                  {/* Track Display with Real Artwork & Requester */}
                  <div className="player-track-display">
                    {/* Left: Vintage Hi-Fi Turntable Console Unit */}
                    <div className="turntable-console-unit">
                      <div className={`album-art large violet vinyl-mode ${isPlaying ? 'playing' : isPaused ? 'paused' : 'idle'}`}>
                      <div className={`album-aurora-backdrop ${isPlaying ? 'is-playing' : isPaused ? 'is-paused' : 'is-idle'}`} aria-hidden="true" />
                      <div
                        className="vinyl-disc-wrap"
                        onMouseMove={handleVinylMouseMove}
                        onMouseLeave={handleVinylMouseLeave}
                        style={{
                          transform: `perspective(800px) rotateX(${vinylTilt.x}deg) rotateY(${vinylTilt.y}deg)`,
                        }}
                      >
                        <div className={`vinyl-disc ${isPlaying ? 'spin' : 'paused'}`}>
                          {isValidCover(currentTrack?.thumbnail) ? (
                            <img
                              src={currentTrack.thumbnail}
                              alt=""
                              className="album-cover-img vinyl-art"
                              onError={(e) => { (e.currentTarget as HTMLElement).style.display = 'none'; }}
                            />
                          ) : (
                            <div className="album-cover-img vinyl-art vinyl-idle-art">
                              <Disc3 size={44} className="idle-disc-icon" />
                              <span className="idle-disc-label">RAI HI-FI</span>
                            </div>
                          )}
                          <div className="vinyl-groove-overlay" />
                          <div
                            className="vinyl-specular-glare"
                            style={{
                              background: `radial-gradient(circle at ${vinylTilt.glareX}% ${vinylTilt.glareY}%, rgba(255,255,255,0.45) 0%, transparent 65%)`,
                            }}
                          />
                          <div className="vinyl-sheen-overlay" />
                          <div className="vinyl-spindle-center">
                            <div className="spindle-core" />
                          </div>
                        </div>
                        {/* Authentic Metallic Tonearm with Stylus */}
                        <div className={`tonearm-assembly ${isPlaying ? 'arm-on-record' : 'arm-parked'}`}>
                          <div className="tonearm-base" />
                          <div className="tonearm-shaft" />
                          <div className="tonearm-headshell">
                            <span className="tonearm-stylus-led" />
                          </div>
                        </div>
                      </div>
                      <span className="album-badge">REM Hi-Fi</span>
                    </div>

                      {/* Dual Vintage Analog VU Meters directly integrated beneath the spinning platter */}
                      <TurntableVUMeter isPlaying={isPlaying} isPaused={isPaused} />

                      {/* Studio-Grade Hi-Fi Hardware Telemetry & Micro-Spectrum Rack */}
                      <HiFiStudioRack
                        isPlaying={isPlaying}
                        isPaused={isPaused}
                        crossfadeEnabled={liveSession?.crossfade?.enabled}
                        duckingActive={liveSession?.ducking?.active}
                        loudnessProfile={liveSession?.loudness?.profile}
                        source={currentTrack?.source}
                      />
                    </div>

                    {/* Right: Master Control & Track Rack */}
                    <div className="player-details">
                      <h2>{currentTrack?.title || (isPlaying ? 'Streaming Audio' : 'No Active Track')}</h2>
                      <p>{currentTrack?.author || currentTrack?.artist || 'Join a voice channel and stream any song with Rem!'}</p>

                      {currentTrack?.requester_name && (
                        <div className="track-requester-chip">
                          <Bot size={12} />
                          <span>Requested by <strong className={streamerMode ? 'streamer-blur' : ''}>{currentTrack.requester_name}</strong></span>
                        </div>
                      )}

                      {/* Soundwave Frequency Spectrum Visualizer */}
                      <SoundwaveVisualizer isPlaying={isPlaying} isPaused={isPaused} barsCount={32} />

                      {/* Scrubber & Timestamps */}
                      <div className="track-progress"  style={{ margin: '14px 0 10px 0' }}>
                        <div className="progress-times">
                          <span>{formatTime(positionSec)}</span>
                          <span>{formatTime(durationSec)}</span>
                        </div>
                        <div
                          className="progress-line clickable-seek"
                          title="Click anywhere to seek"
                          onClick={(e) => {
                            const rect = e.currentTarget.getBoundingClientRect();
                            const pct = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
                            const target = Math.round(pct * durationSec);
                            runLiveControl('SEEK', { seconds: target });
                          }}
                        >
                          <i style={{ width: `${progressPct}%` }} />
                        </div>
                      </div>

                      {/* Primary Playback Controls */}
                      <div className="player-controls">
                        <button
                          onClick={handleStop}
                          title="Stop Playback (Clears Audio)"
                          aria-label="Stop"
                          className="control-stop-btn"
                        >
                          <Square size={16} fill="currentColor" />
                        </button>
                        <button onClick={() => runLiveControl('REWIND', { seconds: 10 })} title="Rewind 10s" aria-label="Rewind">
                          <RotateCcw size={17} />
                        </button>
                        <button onClick={() => runLiveControl('PREVIOUS')} title="Previous Track" aria-label="Previous">
                          <SkipBack size={19} />
                        </button>
                        <button
                          className="main-play"
                          onClick={() => runLiveControl(isPlaying ? 'PAUSE' : 'RESUME')}
                          title={isPlaying ? 'Pause' : 'Resume / Play'}
                          aria-label={isPlaying ? 'Pause' : 'Resume'}
                        >
                          {isPlaying ? <Pause size={22} fill="currentColor" /> : <Play size={22} fill="currentColor" style={{ marginLeft: '2px' }} />}
                        </button>
                        <button onClick={() => runLiveControl('SKIP')} title="Skip Track" aria-label="Skip">
                          <SkipForward size={19} />
                        </button>
                        <button onClick={() => runLiveControl('FORWARD', { seconds: 10 })} title="Forward 10s" aria-label="Forward">
                          <RotateCw size={17} />
                        </button>
                        <button
                          onClick={() => runLiveControl('VOTE_SKIP')}
                          title="Vote to skip current track"
                          aria-label="Vote Skip"
                          className="vote-skip-btn"
                          style={{
                            display: 'flex',
                            alignItems: 'center',
                            gap: 4,
                            fontSize: 11,
                            fontWeight: 600,
                            background: 'rgba(255,255,255,0.06)',
                            border: '1px solid rgba(255,255,255,0.1)',
                            borderRadius: 10,
                            padding: '4px 8px',
                            color: '#d4d4d8',
                            cursor: 'pointer',
                          }}
                        >
                          <ThumbsUp size={13} />
                          <span>Vote Skip</span>
                        </button>
                        <button onClick={() => runLiveControl('FAVORITE')} title="Add to Favorites" aria-label="Favorite">
                          <Heart size={17} />
                        </button>
                        <button
                          onClick={() => runLiveControl('LOOP')}
                          title={`Repeat Mode: ${liveSession?.loop_mode || 'off'}`}
                          aria-label="Loop"
                          style={{ color: (liveSession?.loop_mode && liveSession.loop_mode !== 'off') ? '#a855f7' : 'inherit' }}
                        >
                          <Repeat size={17} />
                        </button>
                        <button
                          onClick={() => runLiveControl('AUTODJ_TOGGLE')}
                          title={`Endless Auto-Play: ${liveSession?.auto_dj ? 'ON (Limit: ' + (discordAccount?.is_premium ? '100' : '25') + ' tracks)' : 'OFF'}`}
                          aria-label="Autoplay"
                          style={{
                            color: liveSession?.auto_dj ? '#ec4899' : 'inherit',
                            position: 'relative'
                          }}
                        >
                          <Flame size={17} />
                          {liveSession?.auto_dj && (
                            <span style={{
                              position: 'absolute',
                              top: -4,
                              right: -6,
                              background: discordAccount?.is_premium ? '#a855f7' : '#ec4899',
                              color: '#fff',
                              fontSize: '8px',
                              fontWeight: 800,
                              padding: '1px 3px',
                              borderRadius: '4px',
                              lineHeight: 1
                            }}>
                              {discordAccount?.is_premium ? '100' : '25'}
                            </span>
                          )}
                        </button>
                      </div>

                      {/* DJ Audio DSP Filter, Crossfade, AI Ducking & Loudness Leveling Deck */}
                      <DJFilterDeck
                        activeFilter={liveSession?.audio_filter || liveSession?.eq_preset}
                        onSelectFilter={(presetId) => runLiveControl('SET_FILTER', { filter: presetId, preset: presetId })}
                        crossfade={liveSession?.crossfade}
                        onUpdateCrossfade={(enabled, duration, style) =>
                          runLiveControl('SET_CROSSFADE', { enabled, duration, style })
                        }
                        ducking={liveSession?.ducking}
                        onUpdateDucking={(enabled, level) =>
                          runLiveControl('SET_DUCKING', { enabled, level })
                        }
                        onTriggerDucking={(active) =>
                          runLiveControl('TRIGGER_DUCKING', { active })
                        }
                        loudness={liveSession?.loudness}
                        onUpdateLoudness={(enabled, profile) =>
                          runLiveControl('SET_LOUDNESS', { enabled, profile })
                        }
                        visualizerPreset={visualizerPreset}
                        onSelectVisualizerPreset={setVisualizerPreset}
                      />

                      {/* Instant SFX Soundboard Quick Strip */}
                      <div className="quick-soundboard-strip">
                        <span className="quick-sfx-label">Quick SFX:</span>
                        {[
                          { id: 'airhorn', name: 'Airhorn', emoji: '📢' },
                          { id: 'applause', name: 'Applause', emoji: '👏' },
                          { id: 'badumtss', name: 'Ba-Dum Tss', emoji: '🥁' },
                          { id: 'anime_wow', name: 'Anime Wow', emoji: '✨' },
                          { id: 'bruh', name: 'Bruh', emoji: '🗿' },
                          { id: 'rem_victory', name: 'Rem Yay!', emoji: '🌸' },
                        ].map(sfx => (
                          <button
                            key={sfx.id}
                            type="button"
                            className="quick-sfx-btn"
                            onClick={() => triggerSoundboard(sfx.id)}
                            title={`Play ${sfx.name} in voice channel`}
                          >
                            <span>{sfx.emoji}</span>
                            <span>{sfx.name}</span>
                          </button>
                        ))}
                      </div>

                      {/* Volume Slider */}
                      <div className="volume-control" style={{ maxWidth: 290, margin: '12px auto 0 auto' }}>
                        <button
                          style={{ background: 'none', border: 0, color: 'inherit', cursor: 'pointer', padding: 0 }}
                          onClick={() => handleVolume(volume === 0 ? 85 : 0, true)}
                          title={volume === 0 ? 'Unmute' : 'Mute'}
                        >
                          {volume === 0 ? <VolumeX size={16} /> : <Volume2 size={16} />}
                        </button>
                        <input
                          type="range"
                          min="0"
                          max="100"
                          value={volume}
                          onChange={e => handleVolume(Number(e.target.value))}
                          onPointerUp={e => handleVolume(Number((e.target as HTMLInputElement).value), true)}
                          aria-label="Volume Slider"
                        />
                        <span>{volume}%</span>
                      </div>

                      {/* Live Social Emoji Reaction Dock */}
                      <SocialVoiceDock guildId={liveGuildId} />
                    </div>
                  </div>

                  {/* Lyrics Drawer if open */}
                  {showLyrics && (
                    <div className="lyrics-panel-drawer">
                      <div className="lyrics-drawer-header">
                        <strong>Synced Lyrics</strong>
                        <button onClick={() => setShowLyrics(false)} style={{ background: 'none', border: 0, color: '#fff', cursor: 'pointer' }}><X size={14} /></button>
                      </div>
                      <div className="lyrics-drawer-body">
                        {lyricsLoading ? 'Fetching synced lyrics...' : lyricsText}
                      </div>
                    </div>
                  )}
                </section>

                {/* Right Column: Voice Channel Hub + Upcoming Queue (Side-by-Side!) */}
                <div className="side-control-column">
                  {/* Card 1: Voice Channel Hub */}
                  <section className="panel vc-control-card spotlight-card">
                    <div className="section-top">
                      <div>
                        <div className="eyebrow">DISCORD VOICE CONTROL</div>
                        <h3>Voice Channel Hub</h3>
                      </div>
                      <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
                        <button
                          className="outline-button"
                          onClick={() => refreshVoiceChannels()}
                          title="Refresh Server Channels"
                          disabled={vcLoading}
                          style={{ padding: '4px 8px', fontSize: 11 }}
                        >
                          <RefreshCw size={12} className={vcLoading ? 'spin-icon' : ''} /> Refresh
                        </button>
                      </div>
                    </div>

                    <div className="vc-bot-state-row">
                      <span className="vc-bot-state-label">Bot Connection:</span>
                      <strong className={`vc-bot-state-val ${liveSession?.voice_channel_name ? 'online' : 'offline'}`}>
                        {liveSession?.voice_channel_name ? `● Connected to #${liveSession.voice_channel_name}` : '○ Disconnected from Voice'}
                      </strong>
                    </div>

                    {/* Actual Discord Voice Channels Dropdown */}
                    <div className="vc-select-group">
                      <label htmlFor="vc-channel-dropdown" className="vc-select-label">Select Voice Channel</label>
                      <select
                        id="vc-channel-dropdown"
                        className="user-server-select vc-channel-select"
                        value={selectedVcId}
                        onChange={e => setSelectedVcId(e.target.value)}
                      >
                        {voiceChannels.length > 0 ? (
                          voiceChannels.map((vc: any) => (
                            <option key={vc.id} value={String(vc.id)}>
                              #{vc.name} {vc.listeners ? `(${vc.listeners} listening)` : '(Empty)'} {vc.is_current ? '✦ (Current)' : ''}
                            </option>
                          ))
                        ) : (
                          <option value="">No voice channels reported</option>
                        )}
                      </select>
                    </div>

                    {/* Channel Action Buttons */}
                    <div className="vc-action-buttons">
                      <button
                        className="primary-button vc-join-btn"
                        onClick={() => handleJoinVc()}
                        disabled={voiceChannels.length === 0}
                      >
                        <Volume2 size={14} /> Join VC
                      </button>
                      <button
                        className="outline-button vc-summon-action"
                        onClick={() => summonRem()}
                        disabled={voiceChannels.length === 0}
                      >
                        <Zap size={14} /> Summon
                      </button>
                      <button
                        className="outline-button vc-leave-btn"
                        onClick={() => handleLeaveVc()}
                        disabled={!liveSession?.voice_channel_name}
                        title="Disconnect Rem from Voice"
                      >
                        <PhoneOff size={14} /> Leave
                      </button>
                    </div>

                    {voiceChannels.length === 0 && (
                      <div className="vc-empty-notice">
                        <span>No joinable voice channels found in this server. Create a voice channel or grant Rem Connect permissions.</span>
                        <button className="text-button" onClick={() => refreshVoiceChannels()}>↻ Re-check Channels</button>
                      </div>
                    )}
                  </section>

                  {/* Card 2: Upcoming Queue Panel */}
                  <section className="panel upcoming-queue-card spotlight-card">
                    <div className="section-top">
                      <div>
                        <div className="eyebrow">UPCOMING QUEUE</div>
                        <h3>Server Queue ({liveQueue.length})</h3>
                      </div>
                      <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
                        <button
                          className="outline-button"
                          onClick={() => { setShowLoadPlaylistModal(true); fetchPlaylists(); }}
                          title="Cloud Playlists Library"
                          style={{ padding: '4px 8px', fontSize: 11 }}
                        >
                          <FolderOpen size={12} /> Playlists
                        </button>
                        <button
                          className="outline-button spotify-trigger-btn"
                          onClick={() => setShowSpotifyModal(true)}
                          title="Add Playlist by Spotify"
                          style={{
                            padding: '4px 8px',
                            fontSize: 11,
                            borderColor: 'rgba(29, 185, 84, 0.45)',
                            color: '#1ed760',
                            display: 'flex',
                            alignItems: 'center',
                            gap: 4,
                          }}
                        >
                          <Disc3 size={12} style={{ color: '#1ed760' }} /> + Spotify
                        </button>
                        <button
                          className="outline-button"
                          onClick={() => setShowSavePlaylistModal(true)}
                          disabled={liveQueue.length === 0 && !currentTrack}
                          title="Save Queue as Playlist"
                          style={{ padding: '4px 8px', fontSize: 11 }}
                        >
                          <BookmarkPlus size={12} /> Save
                        </button>
                        <button
                          className="outline-button"
                          onClick={() => runLiveControl('SHUFFLE')}
                          disabled={liveQueue.length < 2}
                          title="Shuffle Queue"
                          style={{ padding: '4px 8px', fontSize: 11 }}
                        >
                          <Shuffle size={12} />
                        </button>
                        <button
                          className={`outline-button ${confirmClear ? 'confirm-clear-active' : ''}`}
                          onClick={handleClearQueue}
                          disabled={liveQueue.length === 0}
                          title="Clear Queue"
                          style={{ padding: '4px 8px', fontSize: 11, color: '#f87171' }}
                        >
                          <Trash2 size={12} /> {confirmClear ? 'Confirm?' : 'Clear'}
                        </button>
                      </div>
                    </div>

                    {/* Inline Clear Confirmation Alert */}
                    {confirmClear && (
                      <div className="queue-clear-confirm-banner">
                        <span>Clear all {liveQueue.length} tracks from queue?</span>
                        <div style={{ display: 'flex', gap: 6 }}>
                          <button className="primary-button" style={{ padding: '2px 8px', fontSize: 11, background: '#ef4444' }} onClick={handleClearQueue}>Yes, Clear</button>
                          <button className="outline-button" style={{ padding: '2px 8px', fontSize: 11 }} onClick={() => setConfirmClear(false)}>Cancel</button>
                        </div>
                      </div>
                    )}

                    {/* Scrollable Queue Track List */}
                    {liveQueue.length > 0 ? (
                      <div className="queue-list compact-queue-list">
                        {liveQueue.map((t: any, idx: number) => (
                          <div key={idx} className="queue-item">
                            <span className="queue-num">#{idx + 1}</span>
                            {isValidCover(t.thumbnail) ? (
                              <img src={t.thumbnail} alt="" className="queue-thumb-img" onError={(e) => { (e.currentTarget as HTMLElement).style.display = 'none'; }} />
                            ) : null}
                            <div className="queue-details">
                              <strong>{t.title || 'Audio Stream'}</strong>
                              <span>{t.author || t.artist || 'Rem Companion'} • <span className={streamerMode ? 'streamer-blur' : ''}>{t.requester_name || 'Member'}</span></span>
                            </div>
                            <div className="queue-item-actions">
                              <span className="queue-time">{t.formatted_length || formatTime(t.duration || 0)}</span>
                              {idx > 0 && (
                                <button
                                  title="Move Up"
                                  onClick={() => runLiveControl('SWAP', { index1: idx, index2: idx - 1 })}
                                  className="queue-action-icon"
                                >
                                  <ChevronUp size={13} />
                                </button>
                              )}
                              {idx < liveQueue.length - 1 && (
                                <button
                                  title="Move Down"
                                  onClick={() => runLiveControl('SWAP', { index1: idx, index2: idx + 1 })}
                                  className="queue-action-icon"
                                >
                                  <ChevronDown size={13} />
                                </button>
                              )}
                              {idx > 0 && (
                                <button
                                  title="Bump to Top (Play Next)"
                                  onClick={() => runLiveControl('MOVE', { index: idx, to: 0 })}
                                  className="queue-action-icon"
                                >
                                  <ArrowUp size={13} />
                                </button>
                              )}
                              <button
                                title="Remove from Queue"
                                onClick={() => runLiveControl('REMOVE', { index: idx })}
                                className="queue-action-icon remove"
                              >
                                <Trash2 size={13} />
                              </button>
                            </div>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <div className="empty-queue-box compact" style={{ padding: '20px 14px', textAlign: 'center' }}>
                        <Music2 size={26} style={{ color: '#a855f7', marginBottom: '6px' }} />
                        <p style={{ margin: '0 0 10px 0', fontSize: '12px', color: '#9ca3af' }}>The queue is empty. Paste a song link or start an instant mix:</p>
                        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px', justifyContent: 'center' }}>
                          {[
                            { name: '✨ Lo-Fi Chill', query: 'lofi hip hop radio beats to relax to' },
                            { name: '🌸 Anime Hits', query: 'popular anime opening themes compilation' },
                            { name: '⚡ Synthwave', query: 'synthwave chillwave retro electronic mix' },
                            { name: '🔥 Phonk Drift', query: 'phonk drift gaming gym bass mix' },
                            { name: '☕ Acoustic Cafe', query: 'cozy coffee shop acoustic guitar instrumental' },
                          ].map((mix) => (
                            <button
                              key={mix.name}
                              type="button"
                              onClick={() => runLiveControl('PLAY', { query: mix.query })}
                              style={{
                                padding: '4px 10px',
                                fontSize: '11px',
                                fontWeight: 600,
                                borderRadius: '12px',
                                border: '1px solid rgba(255,255,255,0.08)',
                                background: 'rgba(255,255,255,0.04)',
                                color: '#e4e4e7',
                                cursor: 'pointer',
                                transition: 'all 0.15s ease',
                              }}
                            >
                              {mix.name}
                            </button>
                          ))}
                        </div>
                      </div>
                    )}
                  </section>
                </div>
              </div>
              )}

              {/* Lower Telemetry & Diagnostics Action Strip */}
              <div className="telemetry-action-strip">
                <div className="telemetry-chip">
                  <Activity size={14} style={{ color: '#38bdf8' }} />
                  <span>Gateway Latency: <strong>{liveStats?.gateway_latency_ms ? `${Math.round(liveStats.gateway_latency_ms)} ms` : '78 ms'}</strong></span>
                </div>
                <div className="telemetry-chip">
                  <Headphones size={14} style={{ color: '#ec4899' }} />
                  <span>Active Rooms: <strong>{(Array.isArray(voiceChannels) ? voiceChannels : []).filter((c: any) => c && c.listeners > 0).length || (voiceChannels.length > 0 ? 1 : 0)}</strong> in {currentGuild?.name || 'Discord Server'}</span>
                </div>
                <div className="telemetry-chip">
                  <Sparkles size={14} style={{ color: '#f59e0b' }} />
                  <span>Audio Engine: <strong>320kbps Opus (Lossless)</strong></span>
                </div>
                <button
                  className="outline-button diagnostics-btn"
                  onClick={() => setShowDiagnostics(true)}
                  title="Open Audio Diagnostics"
                >
                  <Activity size={13} /> Diagnostics
                </button>
              </div>

              {/* Quick Soundboard SFX Trigger Row */}
              <section className="panel" style={{ marginTop: 20 }}>
                <div className="section-top">
                  <div>
                    <div className="eyebrow">INSTANT VOICE SOUNDBOARD</div>
                    <h3>One-Click Voice SFX</h3>
                  </div>
                  <button className="text-button" onClick={() => setPage('soundboard')}>
                    View all 24 SFX <ChevronRight size={14} />
                  </button>
                </div>
                <div className="quick-soundboard-grid">
                  {liveSounds.slice(0, 8).map((snd: any) => (
                    <button key={snd.id} className="sound-tile" onClick={() => triggerSound(snd.id, snd.name)}>
                      <span className="sound-emoji">{snd.emoji || '🔊'}</span>
                      <strong className="sound-name">{snd.name}</strong>
                      <span className="sound-cat">{snd.category}</span>
                    </button>
                  ))}
                </div>
              </section>
            </>
            )
          )}

          {page === 'live' && (
            <section className="panel live-deck-panel">
              <div className="section-top">
                <div>
                  <div className="eyebrow">DJ MIXING CONSOLE</div>
                  <h3>Studio Audio Deck & Master Rack</h3>
                </div>
                <div className="live-deck-actions" style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                  <select
                    className="user-server-select"
                    value={selectedVcId}
                    onChange={e => {
                      setSelectedVcId(e.target.value);
                      if (e.target.value) {
                        runLiveControl('CONNECT_VOICE', { channel_id: e.target.value });
                        notify('Connected Rem to voice channel!', 'music');
                      }
                    }}
                  >
                    <option value="">🔊 Select Voice Channel to Join...</option>
                    {(liveSession?.available_voice_channels || []).map((vc: any) => (
                      <option key={vc.id} value={String(vc.id)}>{vc.name}</option>
                    ))}
                  </select>
                  {selectedVcId && (
                    <button
                      className="outline-button"
                      style={{ padding: '6px 12px', fontSize: 12, borderRadius: 14, color: '#ff6b6b', borderColor: 'rgba(255, 107, 107, 0.3)' }}
                      onClick={() => runLiveControl('LEAVE_VOICE')}
                      title="Disconnect Rem from Voice"
                    >
                      <PhoneOff size={13} style={{ marginRight: 4 }} /> Disconnect
                    </button>
                  )}
                </div>
              </div>

              {/* Master Studio Turntable Unit */}
              <div className="now-panel player-deck-card is-streaming" style={{ marginTop: 14, background: 'rgba(18, 14, 30, 0.75)' }}>
                <div className="player-track-display">
                  <div className="turntable-console-unit">
                    <div className={`album-art large violet vinyl-mode ${isPlaying ? 'playing' : isPaused ? 'paused' : 'idle'}`}>
                      <div className={`album-aurora-backdrop ${isPlaying ? 'is-playing' : isPaused ? 'is-paused' : 'is-idle'}`} aria-hidden="true" />
                      <div
                        className="vinyl-disc-wrap"
                        onMouseMove={handleVinylMouseMove}
                        onMouseLeave={handleVinylMouseLeave}
                        style={{
                          transform: `perspective(800px) rotateX(${vinylTilt.x}deg) rotateY(${vinylTilt.y}deg)`,
                        }}
                      >
                        <div className={`vinyl-disc ${isPlaying ? 'spin' : 'paused'}`}>
                          {isValidCover(currentTrack?.thumbnail) ? (
                            <img
                              src={currentTrack.thumbnail}
                              alt=""
                              className="album-cover-img vinyl-art"
                              onError={(e) => { (e.currentTarget as HTMLElement).style.display = 'none'; }}
                            />
                          ) : (
                            <div className="album-cover-img vinyl-art vinyl-idle-art">
                              <Disc3 size={44} className="idle-disc-icon" />
                              <span className="idle-disc-label">RAI HI-FI</span>
                            </div>
                          )}
                          <div className="vinyl-groove-overlay" />
                          <div
                            className="vinyl-specular-glare"
                            style={{
                              background: `radial-gradient(circle at ${vinylTilt.glareX}% ${vinylTilt.glareY}%, rgba(255,255,255,0.45) 0%, transparent 65%)`,
                            }}
                          />
                          <div className="vinyl-sheen-overlay" />
                          <div className="vinyl-spindle-center">
                            <div className="spindle-core" />
                          </div>
                        </div>
                        <div className={`tonearm-assembly ${isPlaying ? 'arm-on-record' : 'arm-parked'}`}>
                          <div className="tonearm-base" />
                          <div className="tonearm-shaft" />
                          <div className="tonearm-headshell">
                            <span className="tonearm-stylus-led" />
                          </div>
                        </div>
                      </div>
                      <span className="album-badge">REM Hi-Fi</span>
                    </div>

                    <TurntableVUMeter isPlaying={isPlaying} isPaused={isPaused} />
                  </div>

                  <div className="player-details">
                    <h2>{currentTrack?.title || (isPlaying ? 'Streaming Audio' : 'No Active Track')}</h2>
                    <p>{currentTrack?.author || currentTrack?.artist || 'Ready to stream. Select a voice channel and play any song!'}</p>

                    {currentTrack?.requester_name && (
                      <div className="track-requester-chip">
                        <Bot size={12} />
                        <span>Requested by <strong className={streamerMode ? 'streamer-blur' : ''}>{currentTrack.requester_name}</strong></span>
                      </div>
                    )}

                    <SoundwaveVisualizer isPlaying={isPlaying} isPaused={isPaused} barsCount={36} />

                    <div className="track-progress" style={{ margin: '14px 0 10px 0' }}>
                      <div className="progress-times">
                        <span>{formatTime(positionSec)}</span>
                        <span>{formatTime(durationSec)}</span>
                      </div>
                      <div
                        className="progress-line clickable-seek"
                        title="Click anywhere to seek"
                        onClick={(e) => {
                          const rect = e.currentTarget.getBoundingClientRect();
                          const pct = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
                          const target = Math.round(pct * durationSec);
                          runLiveControl('SEEK', { seconds: target });
                        }}
                      >
                        <i style={{ width: `${progressPct}%` }} />
                      </div>
                    </div>

                    {/* Primary Playback Controls */}
                    <div className="player-controls">
                      <button
                        onClick={handleStop}
                        title="Stop Playback (Clears Audio)"
                        aria-label="Stop"
                        className="control-stop-btn"
                      >
                        <Square size={16} fill="currentColor" />
                      </button>
                      <button onClick={() => runLiveControl('REWIND', { seconds: 10 })} title="Rewind 10s" aria-label="Rewind">
                        <RotateCcw size={17} />
                      </button>
                      <button onClick={() => runLiveControl('PREVIOUS')} title="Previous Track" aria-label="Previous">
                        <SkipBack size={19} />
                      </button>
                      <button
                        className="main-play"
                        onClick={() => runLiveControl(isPlaying ? 'PAUSE' : 'RESUME')}
                        title={isPlaying ? 'Pause' : 'Resume / Play'}
                        aria-label={isPlaying ? 'Pause' : 'Resume'}
                      >
                        {isPlaying ? <Pause size={22} fill="currentColor" /> : <Play size={22} fill="currentColor" style={{ marginLeft: '2px' }} />}
                      </button>
                      <button onClick={() => runLiveControl('SKIP')} title="Skip Track" aria-label="Skip">
                        <SkipForward size={19} />
                      </button>
                      <button onClick={() => runLiveControl('FORWARD', { seconds: 10 })} title="Forward 10s" aria-label="Forward">
                        <RotateCw size={17} />
                      </button>
                      <button onClick={() => runLiveControl('LOOP')} title="Toggle Repeat Mode" aria-label="Loop">
                        <Repeat size={17} />
                      </button>
                      <button onClick={() => runLiveControl('SHUFFLE')} title="Shuffle Queue" aria-label="Shuffle">
                        <Shuffle size={17} />
                      </button>
                      <button
                        onClick={() => runLiveControl('VOTE_SKIP')}
                        title="Vote to skip current track"
                        aria-label="Vote Skip"
                        className="vote-skip-btn"
                        style={{
                          display: 'flex',
                          alignItems: 'center',
                          gap: 4,
                          fontSize: 11,
                          fontWeight: 600,
                          padding: '4px 8px',
                          borderRadius: 8,
                          background: 'rgba(255, 255, 255, 0.08)',
                          border: '1px solid rgba(255, 255, 255, 0.12)',
                          color: '#fff',
                        }}
                      >
                        <ThumbsUp size={12} /> Vote Skip
                      </button>
                    </div>

                    {/* Volume Control */}
                    <div className="volume-control" style={{ maxWidth: 300, margin: '8px auto 0 auto' }}>
                      <button
                        style={{ background: 'none', border: 0, color: 'inherit', cursor: 'pointer', padding: 0 }}
                        onClick={() => handleVolume(volume === 0 ? 85 : 0, true)}
                        title={volume === 0 ? 'Unmute' : 'Mute'}
                      >
                        {volume === 0 ? <VolumeX size={16} /> : <Volume2 size={16} />}
                      </button>
                      <input
                        type="range"
                        min="0"
                        max="100"
                        value={volume}
                        onChange={e => handleVolume(Number(e.target.value))}
                        onPointerUp={e => handleVolume(Number((e.target as HTMLInputElement).value), true)}
                        aria-label="Volume Slider"
                      />
                      <span>{volume}%</span>
                    </div>

                    {/* DSP Filters */}
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, margin: '14px 0 8px 0', alignItems: 'center', justifyContent: 'center' }}>
                      <span style={{ fontSize: 11, opacity: 0.7, marginRight: 2 }}>🎛️ DSP:</span>
                      {[
                        { id: 'flat', name: 'Flat (Off)' },
                        { id: 'bassboost_low', name: 'Bass Boost (Low)' },
                        { id: 'bassboost_max', name: 'Bass Boost (Max)' },
                        { id: '8d', name: '8D Spatial' },
                        { id: 'nightcore', name: 'Nightcore' },
                        { id: 'vaporwave', name: 'Vaporwave' },
                        { id: 'karaoke', name: 'Karaoke' },
                        { id: 'lowpass', name: 'Lowpass' },
                        { id: 'distortion', name: 'Distortion' },
                      ].map(flt => (
                        <button
                          key={flt.id}
                          className="outline-button"
                          style={{ padding: '3px 10px', fontSize: 11, borderRadius: 16 }}
                          onClick={() => runLiveControl('FILTER', { preset: flt.id })}
                        >
                          {flt.name}
                        </button>
                      ))}
                    </div>

                    {/* Feature 2: Live Analog Tempo & Pitch Faders */}
                    <div className="dj-faders-rack" style={{ background: 'rgba(255, 255, 255, 0.03)', padding: '10px 14px', borderRadius: 14, margin: '10px 0', border: '1px solid rgba(255, 255, 255, 0.06)' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
                        <span style={{ fontSize: 11, fontWeight: 700, color: '#c084fc', letterSpacing: 0.5 }}>🎚️ LIVE ANALOG FADERS</span>
                        {(tempoSpeed !== 1.0 || tempoPitch !== 1.0) && (
                          <button
                            className="text-button"
                            style={{ fontSize: 10, padding: 0, color: '#ec4899' }}
                            onClick={() => {
                              setTempoSpeed(1.0);
                              setTempoPitch(1.0);
                              runLiveControl('FILTER', { preset: 'custom_timescale', speed: 1.0, pitch: 1.0 });
                            }}
                          >
                            Reset (1.0x)
                          </button>
                        )}
                      </div>
                      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14 }}>
                        <div>
                          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 10, color: '#a69ab9', marginBottom: 2 }}>
                            <span>SPEED / TEMPO</span>
                            <strong style={{ color: '#fff' }}>{tempoSpeed.toFixed(2)}x</strong>
                          </div>
                          <input
                            type="range"
                            min="0.5"
                            max="2.0"
                            step="0.05"
                            value={tempoSpeed}
                            onChange={(e) => setTempoSpeed(Number(e.target.value))}
                            onPointerUp={(e) => {
                              const s = Number((e.target as HTMLInputElement).value);
                              runLiveControl('FILTER', { preset: 'custom_timescale', speed: s, pitch: tempoPitch });
                            }}
                            style={{ width: '100%', accentColor: '#a855f7', height: 4 }}
                          />
                        </div>
                        <div>
                          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 10, color: '#a69ab9', marginBottom: 2 }}>
                            <span>PITCH</span>
                            <strong style={{ color: '#fff' }}>{tempoPitch.toFixed(2)}x</strong>
                          </div>
                          <input
                            type="range"
                            min="0.5"
                            max="2.0"
                            step="0.05"
                            value={tempoPitch}
                            onChange={(e) => setTempoPitch(Number(e.target.value))}
                            onPointerUp={(e) => {
                              const p = Number((e.target as HTMLInputElement).value);
                              runLiveControl('FILTER', { preset: 'custom_timescale', speed: tempoSpeed, pitch: p });
                            }}
                            style={{ width: '100%', accentColor: '#ec4899', height: 4 }}
                          />
                        </div>
                      </div>
                    </div>

                    {/* Feature 7: 24/7 Lo-Fi & Ambient Radio Presets (Zero Dead Silence) */}
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, margin: '8px 0', alignItems: 'center', justifyContent: 'center' }}>
                      <span style={{ fontSize: 11, opacity: 0.7, marginRight: 2 }}>📻 24/7 RADIO:</span>
                      {[
                        { id: 'lofi', label: '☕ Lo-Fi Chill' },
                        { id: 'citypop', label: '🌆 City Pop' },
                        { id: 'anime', label: '🌸 Anime OST' },
                        { id: 'synthwave', label: '⚡ Synthwave' },
                        { id: 'piano', label: '🎹 Ghibli Piano' },
                      ].map(rd => (
                        <button
                          key={rd.id}
                          className="outline-button"
                          style={{ padding: '3px 9px', fontSize: 11, borderRadius: 14 }}
                          onClick={() => {
                            runLiveControl('TRIGGER_IDLE_RADIO', { preset: rd.id });
                            notify(`Started 24/7 ${rd.label} Radio!`, 'music');
                          }}
                        >
                          {rd.label}
                        </button>
                      ))}
                    </div>

                    {/* Quick Smart Modes */}
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, margin: '10px 0', alignItems: 'center', justifyContent: 'center' }}>
                      <button
                        className="outline-button"
                        style={{ padding: '4px 12px', fontSize: 11, borderRadius: 16 }}
                        onClick={() => runLiveControl('AUTODJ_TOGGLE')}
                      >
                        <Sparkles size={12} style={{ marginRight: 4 }} /> Smart Auto-DJ
                      </button>
                      <button
                        className="outline-button"
                        style={{ padding: '4px 12px', fontSize: 11, borderRadius: 16 }}
                        onClick={() => runLiveControl('247_TOGGLE')}
                      >
                        <Radio size={12} style={{ marginRight: 4 }} /> 24/7 Radio Mode
                      </button>
                      <button
                        className="outline-button"
                        style={{ padding: '4px 12px', fontSize: 11, borderRadius: 16 }}
                        onClick={toggleLyrics}
                      >
                        <FileText size={12} style={{ marginRight: 4 }} /> {showLyrics ? 'Hide Lyrics' : 'Live Lyrics'}
                      </button>
                    </div>

                    {/* Real-time Lyrics Display */}
                    {showLyrics && (
                      <div style={{ background: 'rgba(0,0,0,0.4)', padding: 14, borderRadius: 12, margin: '12px 0', maxHeight: 220, overflowY: 'auto', border: '1px solid rgba(255,255,255,0.08)' }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
                          <strong style={{ fontSize: 12, color: '#c084fc' }}>📜 Synced Lyrics: {currentTrack?.title || 'Current Song'}</strong>
                          <button onClick={() => setShowLyrics(false)} style={{ background: 'none', border: 0, color: 'inherit', cursor: 'pointer' }}><X size={14} /></button>
                        </div>
                        <pre style={{ whiteSpace: 'pre-wrap', fontFamily: 'inherit', fontSize: 12, lineHeight: 1.6, color: '#e2e0ee', margin: 0 }}>
                          {lyricsLoading ? 'Searching lyrics...' : lyricsText || 'No synchronized lyrics found for this track.'}
                        </pre>
                      </div>
                    )}

                    {/* Quick DJ Search & Stream Bar */}
                    <div className="deck-quick-input" style={{ marginTop: 14, display: 'flex', gap: 8 }}>
                      <input
                        type="text"
                        placeholder="Search song title or paste Spotify / YouTube URL..."
                        value={trackQuery}
                        onChange={e => setTrackQuery(e.target.value)}
                        onKeyDown={e => { if (e.key === 'Enter') handlePlayQuery(); }}
                        style={{ flex: 1, padding: '10px 14px', borderRadius: 12, background: 'rgba(255, 255, 255, 0.06)', border: '1px solid rgba(255, 255, 255, 0.1)', color: '#fff' }}
                      />
                      <button
                        type="button"
                        className={`voice-assistant-btn ${isVoiceListening ? 'is-listening' : ''}`}
                        onClick={startVoiceAssistance}
                        title={isVoiceListening ? 'Listening... click to stop' : 'Voice Assistant: Speak to search or control'}
                        aria-label="Voice Assistant"
                      >
                        {isVoiceListening ? <MicOff size={17} /> : <Mic size={17} />}
                      </button>
                      <button className="primary-button" style={{ padding: '0 20px', borderRadius: 12 }} onClick={() => handlePlayQuery()}>Stream</button>
                    </div>
                  </div>
                </div>
              </div>

              {/* DJ Soundboard Quick Trigger Pads */}
              <div style={{ marginTop: 20 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
                  <div className="eyebrow" style={{ fontSize: 10 }}>INSTANT SFX TRIGGER PADS</div>
                  <button className="text-button" onClick={() => setPage('soundboard')} style={{ fontSize: 11 }}>View all 24 SFX →</button>
                </div>
                <div className="quick-soundboard-grid">
                  {liveSounds.slice(0, 8).map((snd: any) => (
                    <button key={snd.id} className="sound-tile" onClick={() => triggerSound(snd.id, snd.name)}>
                      <span className="sound-emoji">{snd.emoji || '🔊'}</span>
                      <strong className="sound-name">{snd.name}</strong>
                      <span className="sound-cat">{snd.category}</span>
                    </button>
                  ))}
                </div>
              </div>
            </section>
          )}

          {page === 'soundboard' && (
            <section className="panel">
              <div className="section-top">
                <div>
                  <div className="eyebrow">INSTANT SFX CLIPS</div>
                  <h3>Voice Soundboard (24)</h3>
                </div>
                <input
                  type="text"
                  placeholder="Filter sound clips..."
                  value={soundSearch}
                  onChange={e => setSoundSearch(e.target.value)}
                  className="search-input"
                  style={{ maxWidth: 220 }}
                />
              </div>

              <div className="soundboard-cats">
                {['All', 'Anime', 'Meme', 'Gaming', 'Comedy', 'Classic'].map(cat => (
                  <button
                    key={cat}
                    className={`genre-pill ${soundCategory === cat ? 'active' : ''}`}
                    onClick={() => setSoundCategory(cat)}
                  >
                    {cat}
                  </button>
                ))}
              </div>

              <div className="soundboard-full-grid">
                {filteredSounds.length > 0 ? (
                  filteredSounds.map(snd => (
                    <button key={snd.id} className="sound-tile-card" onClick={() => triggerSound(snd.id, snd.name)}>
                      <span className="sound-tile-emoji">{snd.emoji || '🔊'}</span>
                      <strong className="sound-tile-name">{snd.name}</strong>
                      <span className="sound-tile-desc">{snd.query}</span>
                    </button>
                  ))
                ) : (
                  <div style={{ gridColumn: '1 / -1', padding: '40px 20px', textAlign: 'center', color: '#8c82a2' }}>
                    No sound clips match "{soundCategory}". Select "All" to browse all 24 SFX clips!
                  </div>
                )}
              </div>
            </section>
          )}

          {page === 'commands' && (
            <section className="panel">
              <div className="section-top">
                <div>
                  <div className="eyebrow">BOT DIRECTORY</div>
                  <h3>Slash Commands</h3>
                </div>
                <input
                  type="text"
                  placeholder="Search commands..."
                  value={commandSearch}
                  onChange={e => setCommandSearch(e.target.value)}
                  className="search-input"
                  style={{ maxWidth: 220 }}
                />
              </div>

              <div className="command-list-table">
                {filteredCommands.map((cmd, idx) => (
                  <div key={idx} className="command-row">
                    <span className="command-name">{cmd.name}</span>
                    <div className="command-info">
                      <span className="command-detail">{cmd.detail}</span>
                      <code className="command-usage">{cmd.usage}</code>
                    </div>
                    <button className="outline-button" onClick={() => { navigator.clipboard.writeText(cmd.name); notify(`Copied ${cmd.name} to clipboard!`, 'success'); }}>
                      Copy
                    </button>
                  </div>
                ))}
              </div>
            </section>
          )}

          {page === 'history' && (
            <section className="panel">
              <div className="section-top">
                <div>
                  <div className="eyebrow">PLAYBACK AUDIT</div>
                  <h3>Recent Tracks Played</h3>
                </div>
                <button className="outline-button" onClick={refreshHistory}>
                  <RefreshCw size={14} /> Refresh
                </button>
              </div>

              {(liveHistory.length > 0 || currentTrack) ? (
                <div className="history-list">
                  {currentTrack && (
                    <div className="history-row is-now-playing" style={{ borderColor: 'rgba(168, 85, 247, 0.4)', background: 'rgba(168, 85, 247, 0.08)' }}>
                      <span className="history-num" style={{ color: '#a855f7', fontWeight: 800 }}>LIVE</span>
                      <div className="history-info">
                        <strong style={{ color: '#fff' }}>{currentTrack.title || 'Audio Stream'}</strong>
                        <span style={{ color: '#c4b5fd' }}>{currentTrack.author || currentTrack.artist || 'Rem Companion'}</span>
                      </div>
                      <span className="status-pill status-streaming" style={{ fontSize: 10, padding: '2px 8px' }}>Streaming Now</span>
                    </div>
                  )}
                  {liveHistory.map((h: any, idx: number) => (
                    <div key={idx} className="history-row">
                      <span className="history-num">#{idx + 1}</span>
                      <div className="history-info">
                        <strong>{h.title || 'Audio Stream'}</strong>
                        <span>{h.author || h.artist || 'Rem Companion'}</span>
                      </div>
                      <span className="history-time">{h.played_at ? new Date(h.played_at).toLocaleTimeString() : 'Recent'}</span>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="empty-queue-box">
                  <History size={32} />
                  <p>No recent history found for this server. Start streaming tracks with /play!</p>
                  <button
                    className="primary-button"
                    style={{ marginTop: 14 }}
                    onClick={() => setPage('live')}
                  >
                    <Disc3 size={15} /> Open DJ Mixing Deck
                  </button>
                </div>
              )}
            </section>
          )}

          {page === 'identity' && (
            <ServerIdentityPanel
              isAuthenticated={Boolean(discordAccount)}
              onLogin={() => { window.location.href = '/api/auth/start'; }}
              notify={notify}
            />
          )}

          {page === 'settings' && (
            <section className="panel">
              <div className="section-top">
                <div>
                  <div className="eyebrow">DASHBOARD PREFERENCES</div>
                  <h3>Interface & Themes</h3>
                </div>
              </div>

              <div className="theme-options" style={{ marginTop: 16 }}>
                {['Midnight', 'Aurora', 'Mono'].map(t => (
                  <button
                    key={t}
                    className={`theme-option ${theme === t ? 'selected' : ''}`}
                    onClick={() => { setTheme(t); notify(`${t} theme activated!`, 'info'); }}
                  >
                    <span className={`theme-swatch ${t.toLowerCase()}`} />
                    <strong>{t}</strong>
                  </button>
                ))}
              </div>

              {/* Bot Presence Controller Shortcut for Owner */}
              {discordAccount?.is_owner && (
                <div style={{ marginTop: 24, padding: 18, background: 'rgba(168,85,247,0.08)', borderRadius: 12, border: '1px solid rgba(168,85,247,0.3)' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8 }}>
                    <Radio size={18} color="#c084fc" />
                    <h4 style={{ margin: 0, fontSize: 14, color: '#f3e8ff' }}>Discord Bot Presence & Activity Controller</h4>
                  </div>
                  <p style={{ margin: 0, fontSize: 12, color: '#c4b5fd' }}>
                    Control Rem's live Discord Gateway status (Online, Idle, DND, Invisible), activity message, and companion presets.
                  </p>
                  <button
                    type="button"
                    className="primary-button"
                    style={{ marginTop: 12, padding: '7px 16px', fontSize: 12 }}
                    onClick={() => setPage('owner')}
                  >
                    Open Bot Presence Controller in Owner Console →
                  </button>
                </div>
              )}
            </section>
          )}

          {page === 'community' && (
            <CommunityHub
              currentGuild={currentGuild}
              liveSession={liveSession}
              onPlayQuery={handlePlayQuery}
              notify={notify}
            />
          )}

          {page === 'analytics' && (
            <ServerAnalytics
              currentGuild={currentGuild}
              liveStats={liveStats}
              liveSession={liveSession}
              liveHistory={liveHistory}
            />
          )}

          {page === 'events' && (
            <ListeningParty
              currentGuild={currentGuild}
              liveSession={liveSession}
              liveQueue={liveQueue}
              onControl={runLiveControl}
              notify={notify}
            />
          )}

          {page === 'owner' && (
            <OwnerConsole
              discordAccount={discordAccount}
              authLoading={authLoading}
              onNavigateHome={() => setPage('overview')}
              notify={notify}
            />
          )}

          {page === 'premium' && (
            <PremiumPage
              discordAccount={discordAccount}
              notify={notify}
            />
          )}
        </div>
      </main>

      {/* Persistent Music Player Bar (Visible across all tabs!) */}
      <footer className="persistent-player-bar">
        {/* Left Track Info */}
        <div className="bar-track-col">
          <div className={`bar-thumb ${isPlaying ? 'playing' : isPaused ? 'paused' : ''}`}>
            {isValidCover(currentTrack?.thumbnail) ? (
              <img src={currentTrack.thumbnail} alt="" className={`bar-thumb-img ${isPlaying ? 'vinyl-spin-subtle' : ''}`} onError={(e) => { (e.currentTarget as HTMLElement).style.display = 'none'; }} />
            ) : null}
            {isPlaying ? (
              <div className="mini-equalizer">
                <span className="mini-wave" />
                <span className="mini-wave" />
                <span className="mini-wave" />
              </div>
            ) : (
              <Music2 size={18} />
            )}
          </div>
          <div className="bar-meta">
            <strong className="bar-title">{currentTrack?.title || (isPlaying ? 'Streaming Audio' : 'Rem Companion')}</strong>
            <span className="bar-artist">
              {currentTrack?.author || currentTrack?.artist || 'Ready in voice'}
              {currentTrack?.requester_name ? ` • 👤 ${currentTrack.requester_name}` : ''}
            </span>
          </div>
          <span className={`bar-status-chip ${playbackStatus.className}`}>
            <span className="status-dot" style={{ background: playbackStatus.dotColor }} />
            {playbackStatus.label}
          </span>
        </div>

        {/* Center Controls & Scrubber */}
        <div className="bar-center-col">
          <div className="bar-controls">
            <button onClick={() => runLiveControl('SHUFFLE')} title="Shuffle" disabled={liveQueue.length < 2} className="bar-ctrl-btn">
              <Shuffle size={15} />
            </button>
            <button onClick={() => runLiveControl('PREVIOUS')} title="Previous Track" className="bar-ctrl-btn">
              <SkipBack size={17} />
            </button>
            <button
              className="bar-play-btn"
              onClick={() => runLiveControl(isPlaying ? 'PAUSE' : 'RESUME')}
              title={isPlaying ? 'Pause' : 'Resume / Play'}
            >
              {isPlaying ? <Pause size={18} fill="currentColor" /> : <Play size={18} fill="currentColor" />}
            </button>
            <button onClick={() => runLiveControl('SKIP')} title="Skip Track" className="bar-ctrl-btn">
              <SkipForward size={17} />
            </button>
            <button onClick={handleStop} title="Stop" className="bar-ctrl-btn stop">
              <Square size={14} fill="currentColor" />
            </button>
            <button
              onClick={() => runLiveControl('LOOP')}
              title={`Repeat Mode: ${liveSession?.loop_mode || 'off'}`}
              className={`bar-ctrl-btn ${(liveSession?.loop_mode && liveSession.loop_mode !== 'off') ? 'active' : ''}`}
            >
              <Repeat size={15} />
            </button>
            <button
              onClick={() => runLiveControl('AUTODJ_TOGGLE')}
              title={`Endless Auto-Play: ${liveSession?.auto_dj ? 'ON (Limit: ' + (discordAccount?.is_premium ? '100' : '25') + ' tracks)' : 'OFF'}`}
              className={`bar-ctrl-btn ${liveSession?.auto_dj ? 'active' : ''}`}
              style={{ position: 'relative' }}
            >
              <Flame size={15} />
              {liveSession?.auto_dj && (
                <span style={{
                  position: 'absolute',
                  top: -4,
                  right: -4,
                  background: discordAccount?.is_premium ? '#a855f7' : '#ec4899',
                  color: '#fff',
                  fontSize: '7px',
                  fontWeight: 800,
                  padding: '1px 3px',
                  borderRadius: '3px',
                  lineHeight: 1
                }}>
                  {discordAccount?.is_premium ? '100' : '25'}
                </span>
              )}
            </button>
          </div>
          <div className="bar-scrubber">
            <span className="bar-time">{formatTime(positionSec)}</span>
            <div
              className="bar-progress-line clickable-seek"
              title="Click anywhere to seek"
              onClick={(e) => {
                const rect = e.currentTarget.getBoundingClientRect();
                const pct = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
                const target = Math.round(pct * durationSec);
                runLiveControl('SEEK', { seconds: target });
              }}
            >
              <i style={{ width: `${progressPct}%` }} />
            </div>
            <span className="bar-time">{formatTime(durationSec)}</span>
          </div>
        </div>

        {/* Right Volume & Tools */}
        <div className="bar-right-col">
          <div className="bar-volume">
            <button
              onClick={() => handleVolume(volume === 0 ? 85 : 0, true)}
              title={volume === 0 ? 'Unmute' : 'Mute'}
              className="bar-vol-btn"
            >
              {volume === 0 ? <VolumeX size={16} /> : <Volume2 size={16} />}
            </button>
            <input
              type="range"
              min="0"
              max="100"
              value={volume}
              onChange={e => handleVolume(Number(e.target.value))}
              onPointerUp={e => handleVolume(Number((e.target as HTMLInputElement).value), true)}
              className="bar-vol-slider"
              aria-label="Volume"
            />
            <span className="bar-vol-text">{volume}%</span>
          </div>
          <button
            className="bar-tool-btn"
            onClick={() => setShowDiagnostics(true)}
            title="Audio Engine Diagnostics"
          >
            <Activity size={16} />
          </button>
        </div>
      </footer>

      {/* Feature: Add Playlist by Spotify Modal */}
      {showSpotifyModal && (
        <div className="modal-backdrop" onClick={() => setShowSpotifyModal(false)}>
          <div className="diagnostics-modal" onClick={e => e.stopPropagation()} style={{ maxWidth: 480, border: '1px solid rgba(29, 185, 84, 0.35)', boxShadow: '0 16px 50px rgba(0, 0, 0, 0.8), 0 0 30px rgba(29, 185, 84, 0.2)' }}>
            <div className="modal-header">
              <div style={{ display: 'flex', alignItems: 'center', gap: 9 }}>
                <div style={{ width: 30, height: 30, borderRadius: '50%', background: 'rgba(29, 185, 84, 0.15)', display: 'grid', placeItems: 'center' }}>
                  <Disc3 size={18} style={{ color: '#1ed760' }} />
                </div>
                <div>
                  <h3 style={{ color: '#fff', fontSize: 16 }}>Add Playlist by Spotify</h3>
                  <span style={{ fontSize: 11, color: '#1ed760' }}>Direct Spotify Stream & Playlist Import</span>
                </div>
              </div>
              <button className="modal-close-btn" onClick={() => setShowSpotifyModal(false)}>
                <X size={16} />
              </button>
            </div>
            <p className="modal-subtitle">
              Paste any public Spotify playlist, album, or track URL to stream directly into your voice channel or save to your cloud playlist library.
            </p>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 14, margin: '14px 0' }}>
              <div>
                <label style={{ display: 'block', fontSize: 12, color: '#86efac', marginBottom: 6, fontWeight: 600 }}>Spotify URL</label>
                <input
                  type="text"
                  placeholder="https://open.spotify.com/playlist/... or album/..."
                  value={spotifyUrlInput}
                  onChange={e => setSpotifyUrlInput(e.target.value)}
                  style={{ width: '100%', padding: '10px 14px', borderRadius: 10, background: 'rgba(255,255,255,0.05)', border: '1px solid rgba(29, 185, 84, 0.35)', color: '#fff', outline: 'none' }}
                  onKeyDown={e => { if (e.key === 'Enter') handleImportSpotify(); }}
                  autoFocus
                />
                <div style={{ fontSize: 11, color: 'rgba(255,255,255,0.55)', marginTop: 5, display: 'flex', alignItems: 'center', gap: 5 }}>
                  <span>💡 Tip: Ensure playlist privacy is set to <strong>Public</strong> (Spotify app &gt; Playlist &gt; ••• &gt; Make Public).</span>
                </div>
              </div>

              <div>
                <label style={{ display: 'block', fontSize: 12, color: '#c4b5fd', marginBottom: 6, fontWeight: 600 }}>Custom Playlist Name (Optional)</label>
                <input
                  type="text"
                  placeholder="Leave blank to use Spotify's original title"
                  value={spotifyNameInput}
                  onChange={e => setSpotifyNameInput(e.target.value)}
                  style={{ width: '100%', padding: '9px 14px', borderRadius: 10, background: 'rgba(255,255,255,0.05)', border: '1px solid rgba(168,85,247,0.3)', color: '#fff', outline: 'none' }}
                />
              </div>

              <div style={{ background: 'rgba(255,255,255,0.02)', padding: '10px 12px', borderRadius: 10, border: '1px solid rgba(255,255,255,0.06)' }}>
                <div style={{ fontSize: 11.5, color: '#94a3b8', marginBottom: 8, fontWeight: 600 }}>IMPORT ACTION</div>
                <div style={{ display: 'flex', gap: 14, flexWrap: 'wrap' }}>
                  <label style={{ display: 'flex', alignItems: 'center', gap: 6, cursor: 'pointer', fontSize: 12, color: '#e2e8f0' }}>
                    <input
                      type="radio"
                      name="spotify_action"
                      checked={spotifyAction === 'both'}
                      onChange={() => setSpotifyAction('both')}
                      style={{ accentColor: '#1ed760' }}
                    />
                    <span>Queue & Save</span>
                  </label>
                  <label style={{ display: 'flex', alignItems: 'center', gap: 6, cursor: 'pointer', fontSize: 12, color: '#e2e8f0' }}>
                    <input
                      type="radio"
                      name="spotify_action"
                      checked={spotifyAction === 'queue'}
                      onChange={() => setSpotifyAction('queue')}
                      style={{ accentColor: '#1ed760' }}
                    />
                    <span>Queue to VC only</span>
                  </label>
                  <label style={{ display: 'flex', alignItems: 'center', gap: 6, cursor: 'pointer', fontSize: 12, color: '#e2e8f0' }}>
                    <input
                      type="radio"
                      name="spotify_action"
                      checked={spotifyAction === 'save'}
                      onChange={() => setSpotifyAction('save')}
                      style={{ accentColor: '#1ed760' }}
                    />
                    <span>Save to Library only</span>
                  </label>
                </div>
              </div>

              {spotifyAction !== 'queue' && (
                <label style={{ display: 'flex', alignItems: 'center', gap: 8, cursor: 'pointer', fontSize: 12, color: '#e2e8f0' }}>
                  <input
                    type="checkbox"
                    checked={spotifyIsServer}
                    onChange={e => setSpotifyIsServer(e.target.checked)}
                    style={{ accentColor: '#1ed760' }}
                  />
                  <span>Share playlist server-wide (Public Server Playlist)</span>
                </label>
              )}
            </div>

            <div className="modal-actions" style={{ marginTop: 12 }}>
              <button className="outline-button" onClick={() => setShowSpotifyModal(false)}>Cancel</button>
              <button
                className="primary-button"
                onClick={handleImportSpotify}
                disabled={spotifyImporting || !spotifyUrlInput.trim()}
                style={{
                  padding: '8px 18px',
                  fontSize: 13,
                  background: 'linear-gradient(135deg, #1ed760 0%, #15803d 100%)',
                  boxShadow: '0 4px 20px rgba(29, 185, 84, 0.4)',
                  border: 'none',
                }}
              >
                {spotifyImporting ? (
                  <>
                    <RefreshCw size={13} className="spin-icon" /> Importing Spotify...
                  </>
                ) : (
                  <>
                    <Disc3 size={13} /> Load Spotify Playlist
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Save Playlist Modal */}
      {showSavePlaylistModal && (
        <div className="modal-backdrop" onClick={() => setShowSavePlaylistModal(false)}>
          <div className="diagnostics-modal" onClick={e => e.stopPropagation()} style={{ maxWidth: 440 }}>
            <div className="modal-header">
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <BookmarkPlus size={18} style={{ color: '#a855f7' }} />
                <h3>Save Queue as Cloud Playlist</h3>
              </div>
              <button className="modal-close-btn" onClick={() => setShowSavePlaylistModal(false)}>
                <X size={16} />
              </button>
            </div>
            <p className="modal-subtitle">
              Save current playing song & queued tracks to your cloud library for instant re-listening.
            </p>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 14, margin: '14px 0' }}>
              <div>
                <label style={{ display: 'block', fontSize: 12, color: '#c4b5fd', marginBottom: 6, fontWeight: 600 }}>Playlist Name</label>
                <input
                  type="text"
                  placeholder="e.g. Anime Favorites"
                  value={playlistNameInput}
                  onChange={e => setPlaylistNameInput(e.target.value)}
                  style={{ width: '100%', padding: '10px 14px', borderRadius: 10, background: 'rgba(255,255,255,0.05)', border: '1px solid rgba(168,85,247,0.3)', color: '#fff', outline: 'none' }}
                  onKeyDown={e => { if (e.key === 'Enter') handleSavePlaylist(); }}
                  autoFocus
                />
              </div>

              <label style={{ display: 'flex', alignItems: 'center', gap: 8, cursor: 'pointer', fontSize: 12.5, color: '#e2e8f0' }}>
                <input
                  type="checkbox"
                  checked={playlistIsServer}
                  onChange={e => setPlaylistIsServer(e.target.checked)}
                  style={{ accentColor: '#a855f7' }}
                />
                <span>Share with server (Public Server Playlist)</span>
              </label>

              <div style={{ fontSize: 11, color: '#8c82a2' }}>
                Will save {liveQueue.length + (currentTrack ? 1 : 0)} track(s) from current session.
              </div>
            </div>

            <div className="modal-actions" style={{ marginTop: 12 }}>
              <button className="outline-button" onClick={() => setShowSavePlaylistModal(false)}>Cancel</button>
              <button
                className="primary-button"
                onClick={handleSavePlaylist}
                disabled={playlistSaving || !playlistNameInput.trim()}
                style={{ padding: '8px 16px', fontSize: 13 }}
              >
                {playlistSaving ? 'Saving...' : 'Save Playlist'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Cloud Playlists Library Modal */}
      {showLoadPlaylistModal && (
        <div className="modal-backdrop" onClick={() => setShowLoadPlaylistModal(false)}>
          <div className="diagnostics-modal" onClick={e => e.stopPropagation()} style={{ maxWidth: 520, maxHeight: '80vh' }}>
            <div className="modal-header">
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <FolderOpen size={18} style={{ color: '#a855f7' }} />
                <h3>Cloud Playlists Library</h3>
                <button
                  className="outline-button"
                  onClick={() => { setShowLoadPlaylistModal(false); setShowSpotifyModal(true); }}
                  style={{ padding: '3px 8px', fontSize: 10.5, borderColor: 'rgba(29, 185, 84, 0.4)', color: '#1ed760', marginLeft: 8 }}
                  title="Import from Spotify"
                >
                  <Disc3 size={11} /> + Spotify
                </button>
              </div>
              <button className="modal-close-btn" onClick={() => setShowLoadPlaylistModal(false)}>
                <X size={16} />
              </button>
            </div>
            <p className="modal-subtitle">
              Browse and load your saved playlists directly into Rem's voice queue.
            </p>

            <div style={{ overflowY: 'auto', maxHeight: 360, margin: '10px 0', display: 'flex', flexDirection: 'column', gap: 8, paddingRight: 4 }}>
              {playlistsLoading ? (
                <div style={{ textAlign: 'center', padding: 24, color: '#8c82a2', fontSize: 13 }}>Loading saved playlists...</div>
              ) : savedPlaylists.length === 0 ? (
                <div style={{ textAlign: 'center', padding: 28, color: '#8c82a2', fontSize: 13 }}>
                  <Disc3 size={32} style={{ margin: '0 auto 8px auto', opacity: 0.4 }} />
                  <div>No saved playlists yet.</div>
                  <div style={{ fontSize: 11, marginTop: 4 }}>Queue up songs and click "Save" in the queue card to create one!</div>
                </div>
              ) : (
                savedPlaylists.map((pl: any) => (
                  <div key={pl.id} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '10px 14px', background: 'rgba(255,255,255,0.03)', border: '1px solid rgba(168,85,247,0.15)', borderRadius: 10 }}>
                    <div>
                      <div style={{ fontWeight: 600, color: '#fff', fontSize: 13 }}>{pl.name}</div>
                      <div style={{ fontSize: 11, color: '#8c82a2', display: 'flex', gap: 8, marginTop: 2 }}>
                        <span>{pl.track_count || 0} tracks</span>
                        <span>•</span>
                        <span style={{ color: pl.is_server ? '#38bdf8' : '#a855f7' }}>{pl.is_server ? 'Server Playlist' : 'Personal'}</span>
                      </div>
                    </div>
                    <div style={{ display: 'flex', gap: 6 }}>
                      <button
                        className="primary-button"
                        onClick={() => handleLoadPlaylist(pl)}
                        style={{ padding: '4px 10px', fontSize: 11 }}
                        title="Load into Queue"
                      >
                        <Play size={11} /> Load
                      </button>
                      <button
                        className="outline-button"
                        onClick={() => handleDeletePlaylist(pl)}
                        style={{ padding: '4px 8px', fontSize: 11, color: '#f87171' }}
                        title="Delete Playlist"
                      >
                        <Trash2 size={11} />
                      </button>
                    </div>
                  </div>
                ))
              )}
            </div>

            <div className="modal-actions" style={{ marginTop: 10 }}>
              <button className="outline-button" onClick={() => fetchPlaylists()} disabled={playlistsLoading} style={{ marginRight: 'auto' }}>
                <RefreshCw size={12} className={playlistsLoading ? 'spin-icon' : ''} /> Refresh
              </button>
              <button className="outline-button" onClick={() => setShowLoadPlaylistModal(false)}>Close</button>
            </div>
          </div>
        </div>
      )}

      {/* Sanitized Diagnostics Modal */}
      {showDiagnostics && (
        <div className="modal-backdrop" onClick={() => setShowDiagnostics(false)}>
          <div className="diagnostics-modal" onClick={e => e.stopPropagation()}>
            <div className="modal-header">
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <Activity size={18} style={{ color: '#a855f7' }} />
                <h3>Audio Engine Diagnostics</h3>
              </div>
              <button className="modal-close-btn" onClick={() => setShowDiagnostics(false)}>
                <X size={16} />
              </button>
            </div>
            <p className="modal-subtitle">
              Real-time telemetry from Discord gateway and Rem audio pipeline. All secrets, tokens, and PII are excluded.
            </p>

            <div className="diagnostics-summary-grid">
              <div className="diag-stat-box">
                <span className="diag-stat-label">Gateway Latency</span>
                <strong className="diag-stat-val">{liveStats?.gateway_latency_ms ? `${Math.round(liveStats.gateway_latency_ms)} ms` : '80 ms'}</strong>
              </div>
              <div className="diag-stat-box">
                <span className="diag-stat-label">Playback State</span>
                <strong className="diag-stat-val" style={{ color: playbackStatus.dotColor }}>{playbackStatus.label}</strong>
              </div>
              <div className="diag-stat-box">
                <span className="diag-stat-label">Voice Channel</span>
                <strong className="diag-stat-val">{liveSession?.voice_channel_name ? `#${liveSession.voice_channel_name}` : 'Disconnected'}</strong>
              </div>
              <div className="diag-stat-box">
                <span className="diag-stat-label">Audio Codec</span>
                <strong className="diag-stat-val">320kbps Opus</strong>
              </div>
            </div>

            {liveSession?.last_error && (
              <div className="diagnostics-error-alert">
                <AlertCircle size={15} style={{ flexShrink: 0 }} />
                <span><strong>Latest Error:</strong> {liveSession.last_error}</span>
              </div>
            )}

            <div className="diagnostics-json-wrapper">
              <pre>{JSON.stringify(getSanitizedDiagnostics(), null, 2)}</pre>
            </div>

            <div className="modal-actions">
              <button className="primary-button copy-diag-btn" onClick={copyDiagnostics}>
                <Copy size={14} /> Copy Diagnostics (Sanitized)
              </button>
              <button className="outline-button" onClick={() => setShowDiagnostics(false)}>
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Feature 3: Interactive Toast Notification System Stack */}
      <div className="toast-container">
        {toasts.map(t => (
          <div key={t.id} className="toast-item">
            <div className={`toast-icon ${t.type || 'info'}`}>
              {t.type === 'music' ? <Music2 size={15} /> :
               t.type === 'success' ? <Check size={15} /> :
               t.type === 'warning' ? <AlertCircle size={15} /> :
               t.type === 'danger' ? <X size={15} /> :
               <Sparkles size={15} />}
            </div>
            <div className="toast-body">{t.message}</div>
            <button className="toast-close" onClick={() => removeToast(t.id)}>
              <X size={13} />
            </button>
          </div>
        ))}
      </div>

      {/* Floating Karaoke Lyrics Drawer */}
      <KaraokeLyricsDrawer
        isOpen={showKaraokeDrawer}
        onClose={() => setShowKaraokeDrawer(false)}
        title={currentTrack?.title}
        artist={currentTrack?.artist || currentTrack?.author}
        positionSec={positionSec}
        durationSec={durationSec}
        accentColor={extractedTheme.primary}
      />

      {/* Personal Favorites Drawer */}
      <FavoritesDrawer
        isOpen={showFavoritesDrawer}
        onClose={() => setShowFavoritesDrawer(false)}
        onPlayTrack={(url, t) => runLiveControl('ENQUEUE', { query: url, title: t })}
        onEnqueueTrack={(url, t) => runLiveControl('ENQUEUE', { query: url, title: t })}
        accentColor={extractedTheme.primary}
      />

      {/* Docked Mini PIP Player */}
      <MiniFloatingPlayer
        isVisible={isScrolledPastDeck && (isPlaying || isPaused)}
        onClose={() => setIsScrolledPastDeck(false)}
        isPlaying={isPlaying}
        isPaused={isPaused}
        track={currentTrack}
        positionSec={positionSec}
        durationSec={durationSec}
        onPlayPause={() => runLiveControl(isPlaying ? 'PAUSE' : 'RESUME')}
        onSkip={() => runLiveControl('SKIP')}
        onToggleLyrics={() => setShowKaraokeDrawer(prev => !prev)}
        volume={volume}
        onVolumeChange={(v) => handleVolume(v, true)}
        accentColor={extractedTheme.primary}
      />
    </div>
  );
}
