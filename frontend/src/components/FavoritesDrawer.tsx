import React, { useEffect, useState } from 'react';
import { api } from '../api';
import { Heart, Play, Plus, Trash2, X, Search, Music2, RefreshCw } from 'lucide-react';

export interface FavoriteItem {
  id?: number | string;
  title: string;
  url: string;
  artist?: string;
  duration?: number;
  thumbnail?: string;
}

interface FavoritesDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  onPlayTrack: (url: string, title?: string) => void;
  onEnqueueTrack: (url: string, title?: string) => void;
  accentColor?: string;
}

export const FavoritesDrawer: React.FC<FavoritesDrawerProps> = ({
  isOpen,
  onClose,
  onPlayTrack,
  onEnqueueTrack,
  accentColor = '#a855f7',
}) => {
  const [favorites, setFavorites] = useState<FavoriteItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [search, setSearch] = useState('');

  const loadFavorites = async () => {
    setLoading(true);
    try {
      const res = await api.get('/api/music/favorites');
      if (res.ok && res.data) {
        const list = Array.isArray(res.data) ? res.data : (res.data.favorites || []);
        setFavorites(list);
      }
    } catch {
      // ignore
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (isOpen) {
      loadFavorites();
    }
  }, [isOpen]);

  const handleRemove = async (fav: FavoriteItem) => {
    try {
      await api.post('/api/music/favorites/toggle', {
        title: fav.title,
        url: fav.url,
      });
      setFavorites(prev => prev.filter(f => f.url !== fav.url));
    } catch {
      // ignore
    }
  };

  const handlePlayAll = () => {
    if (favorites.length === 0) return;
    favorites.forEach((fav, i) => {
      setTimeout(() => {
        onEnqueueTrack(fav.url, fav.title);
      }, i * 200);
    });
    onClose();
  };

  const filtered = favorites.filter(f =>
    f.title.toLowerCase().includes(search.toLowerCase()) ||
    (f.artist || '').toLowerCase().includes(search.toLowerCase())
  );

  if (!isOpen) return null;

  return (
    <div className="karaoke-drawer-overlay" onClick={onClose}>
      <aside
        className="karaoke-drawer-panel favorites-drawer"
        onClick={(e) => e.stopPropagation()}
        style={{ '--accent-theme': accentColor } as React.CSSProperties}
      >
        <div className="karaoke-drawer-header">
          <div className="karaoke-drawer-title">
            <Heart size={18} className="fav-heart-icon" fill="currentColor" />
            <div>
              <h3>My Favorites</h3>
              <p>{favorites.length} saved {favorites.length === 1 ? 'track' : 'tracks'}</p>
            </div>
          </div>
          <div className="karaoke-drawer-actions">
            {favorites.length > 0 && (
              <button className="play-all-btn" onClick={handlePlayAll} title="Queue all favorite tracks">
                <Play size={13} fill="currentColor" /> Play All
              </button>
            )}
            <button className="drawer-close-btn" onClick={onClose} title="Close Favorites">
              <X size={18} />
            </button>
          </div>
        </div>

        {/* Search */}
        <div className="drawer-search-wrap">
          <Search size={14} className="drawer-search-icon" />
          <input
            type="text"
            placeholder="Search saved songs..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="drawer-search-input"
          />
        </div>

        {/* List */}
        <div className="favorites-list-content">
          {loading ? (
            <div className="karaoke-loading">
              <RefreshCw size={24} className="spin-icon" />
              <span>Loading saved favorites...</span>
            </div>
          ) : filtered.length === 0 ? (
            <div className="favorites-empty">
              <Music2 size={32} />
              <p>{search ? 'No songs match your search.' : 'You haven’t favorited any songs yet. Click the heart icon on any track to save it here!'}</p>
            </div>
          ) : (
            <div className="favorites-items-grid">
              {filtered.map((fav, idx) => (
                <div key={fav.id || idx} className="fav-item-row">
                  <div className="fav-item-cover">
                    {fav.thumbnail ? (
                      <img src={fav.thumbnail} alt="" className="fav-img" />
                    ) : (
                      <Music2 size={16} />
                    )}
                  </div>
                  <div className="fav-item-details">
                    <span className="fav-title truncate-text" title={fav.title}>{fav.title}</span>
                    <span className="fav-artist truncate-text">{fav.artist || 'Artist'}</span>
                  </div>
                  <div className="fav-item-actions">
                    <button
                      className="fav-act-btn play"
                      onClick={() => { onPlayTrack(fav.url, fav.title); onClose(); }}
                      title="Play now"
                    >
                      <Play size={13} fill="currentColor" />
                    </button>
                    <button
                      className="fav-act-btn enqueue"
                      onClick={() => onEnqueueTrack(fav.url, fav.title)}
                      title="Add to queue"
                    >
                      <Plus size={14} />
                    </button>
                    <button
                      className="fav-act-btn remove"
                      onClick={() => handleRemove(fav)}
                      title="Remove from favorites"
                    >
                      <Trash2 size={13} />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </aside>
    </div>
  );
};

export default FavoritesDrawer;

