import React from 'react';
import { Play, Plus, Music, X } from 'lucide-react';
import { Track } from '../types';

interface SearchResultsProps {
  results: Track[];
  onPlayTrack: (track: Track) => void;
  onEnqueueTrack: (track: Track) => void;
  onClose: () => void;
}

export const SearchResults: React.FC<SearchResultsProps> = ({
  results,
  onPlayTrack,
  onEnqueueTrack,
  onClose,
}) => {
  return (
    <div style={{
      position: 'absolute',
      top: 56,
      left: 60,
      right: 0,
      maxHeight: 400,
      background: 'rgba(14, 11, 26, 0.98)',
      backdropFilter: 'blur(24px)',
      borderBottom: '1px solid rgba(168, 85, 247, 0.3)',
      boxShadow: '0 12px 32px rgba(0,0,0,0.6)',
      padding: 16,
      zIndex: 45,
      overflowY: 'auto'
    }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 12 }}>
        <span style={{ fontSize: 12, fontWeight: 700, color: '#c084fc', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
          Search Results ({results.length})
        </span>
        <button onClick={onClose} style={{ background: 'transparent', border: 'none', color: '#8c82a2', cursor: 'pointer' }}>
          <X size={16} />
        </button>
      </div>

      {results.length === 0 ? (
        <p style={{ color: '#8c82a2', fontSize: 12, textAlign: 'center', padding: '20px 0' }}>No songs found matching query.</p>
      ) : (
        <div className="tracks-list">
          {results.map((track, idx) => (
            <div key={idx} className="track-row">
              <div className="track-thumb">
                {track.thumbnail ? <img src={track.thumbnail} alt="" /> : <Music size={16} />}
              </div>
              <div className="track-meta">
                <div className="track-title">{track.title}</div>
                <div className="track-artist">{track.artist || 'Rem Audio'}</div>
              </div>
              <div className="track-actions">
                <button className="action-icon-btn" onClick={() => onEnqueueTrack(track)} title="Add to queue">
                  <Plus size={16} />
                </button>
                <button className="action-icon-btn" onClick={() => onPlayTrack(track)} style={{ color: '#a855f7' }} title="Play Now">
                  <Play size={16} fill="#a855f7" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

