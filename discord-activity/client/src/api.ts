import { GenreCategory, PlaybackState, Track } from './types';

export const activityApi = {
  getGenres: async (): Promise<GenreCategory[]> => {
    try {
      const res = await fetch('/api/activity/genres');
      const data = await res.json();
      return data.data?.genres || [];
    } catch {
      return [];
    }
  },

  getSession: async (guildId: string): Promise<PlaybackState | null> => {
    try {
      const res = await fetch(`/api/activity/session?guild_id=${encodeURIComponent(guildId)}`);
      const data = await res.json();
      return data.data || data;
    } catch {
      return null;
    }
  },

  getQueue: async (guildId: string): Promise<Track[]> => {
    try {
      const res = await fetch(`/api/activity/queue?guild_id=${encodeURIComponent(guildId)}`);
      const data = await res.json();
      return data.data?.queue || data.queue || [];
    } catch {
      return [];
    }
  },

  sendControl: async (action: string, payload: any = {}): Promise<boolean> => {
    try {
      const res = await fetch('/api/activity/control', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action, payload }),
      });
      return res.ok;
    } catch {
      return false;
    }
  },

  enqueueTrack: async (track: Track, guildId: string, channelId: string, requester: string): Promise<boolean> => {
    try {
      const res = await fetch('/api/activity/enqueue', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          query: track.query || `${track.title} ${track.artist || ''}`.trim(),
          guild_id: guildId,
          channel_id: channelId,
          title: track.title,
          artist: track.artist,
          requester_name: requester,
        }),
      });
      return res.ok;
    } catch {
      return false;
    }
  },

  searchTracks: async (query: string): Promise<Track[]> => {
    try {
      const res = await fetch(`/api/activity/search?q=${encodeURIComponent(query)}`);
      const data = await res.json();
      return data.data?.tracks || data.tracks || [];
    } catch {
      return [];
    }
  },

  voteSkip: async (guildId: string, channelId: string, userId: string): Promise<any> => {
    try {
      const res = await fetch('/api/activity/vote-skip', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ guild_id: guildId, channel_id: channelId, user_id: userId }),
      });
      return await res.json();
    } catch {
      return null;
    }
  },
};

