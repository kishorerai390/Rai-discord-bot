export interface DiscordUser {
  id: string;
  username: string;
  discriminator: string;
  avatar: string | null;
  global_name?: string | null;
}

export interface Track {
  title: string;
  artist?: string;
  duration?: number;
  thumbnail?: string;
  uri?: string;
  requester_name?: string;
  query?: string;
}

export interface PlaybackState {
  is_playing: boolean;
  is_paused: boolean;
  current_track: Track | null;
  position: number;
  duration: number;
  volume: number;
  repeat_mode: 'off' | 'track' | 'queue';
  is_shuffled: boolean;
  state: 'PLAYING' | 'PAUSED' | 'IDLE';
}

export interface GenreCategory {
  id: string;
  title: string;
  subtitle: string;
  gradient: string;
  cover?: string;
  tracks: Track[];
}

export interface Participant {
  id: string;
  username: string;
  avatar?: string | null;
  global_name?: string | null;
}

