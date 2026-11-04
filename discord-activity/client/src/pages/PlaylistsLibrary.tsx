import React from 'react';
import { Loader, Music } from 'lucide-react';

/**
 * Placeholder page for "Playlists & Library".
 * Includes premium detection via URL query param (e.g., ?premium=true).
 */
const MOCK_PLAYLISTS = Array.from({ length: 10 }, (_, i) => ({
  id: `playlist-${i + 1}`,
  name: `Demo Playlist ${i + 1}`,
}));

const PLAYLIST_LIMIT_FREE = 50; // free‑tier limit

export default function PlaylistsLibrary() {
  // Detect premium flag from URL query string
  const params = new URLSearchParams(window.location.search);
  const isPremium = params.get('premium') === 'true';

  const displayedPlaylists = isPremium
    ? MOCK_PLAYLISTS.concat(
        // Simulate many more playlists for premium users
        Array.from({ length: 50 }, (_, i) => ({
          id: `premium-${i + 1}`,
          name: `Premium Playlist ${i + 1}`,
        }))
      )
    : MOCK_PLAYLISTS.slice(0, PLAYLIST_LIMIT_FREE);

  const [loading] = React.useState(false);
  const [error] = React.useState<null | string>(null);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full">
        <Loader className="animate-spin" /> Loading playlists…
      </div>
    );
  }

  if (error) {
    return (
      <div className="text-red-400 text-center">
        <Music className="inline-block mr-2" /> {error}
      </div>
    );
  }

  if (displayedPlaylists.length === 0) {
    return (
      <div className="text-gray-400 text-center">No playlists saved yet.</div>
    );
  }

  return (
    <div className="p-4 space-y-4">
      <h2 className="text-xl font-semibold text-purple-400">
        {isPremium ? 'Unlimited Playlists (Premium)' : `Playlists (limit: ${PLAYLIST_LIMIT_FREE})`}
      </h2>
      <ul className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {displayedPlaylists.map((pl) => (
          <li
            key={pl.id}
            className="bg-gray-800 rounded-lg p-3 hover:bg-gray-700 transition-colors"
          >
            <div className="font-medium text-gray-200">{pl.name}</div>
            <div className="text-xs text-gray-500">ID: {pl.id}</div>
          </li>
        ))}
      </ul>
    </div>
  );
}

