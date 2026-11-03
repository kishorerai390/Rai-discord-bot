import React from 'react';
import { Play, Plus, Music, Sparkles } from 'lucide-react';
import { Track } from '../types';

interface RecentlyPlayedProps {
  tracks: Track[];
  onPlayTrack: (track: Track) => void;
  onEnqueueTrack: (track: Track) => void;
}

export const RecentlyPlayed: React.FC<RecentlyPlayedProps> = ({
  tracks,
  onPlayTrack,
  onEnqueueTrack,
}) => {
  return (
    <section style={{ marginTop: 28 }}>
      <div className="section-header">
        <h2>Your recents</h2>
        <p style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
          <Sparkles size={13} color="#ec4899" />
          <span>Based on your listening history in this server</span>
        </p>
      </div>

      <div className="tracks-list">
        {tracks.map((track, idx) => (
          <div key={idx} className="track-row">
            <div className="track-thumb">
              {track.thumbnail ? (
                <img src={track.thumbnail} alt="" />
              ) : (
                <Music size={18} />
              )}
            </div>

            <div className="track-meta">
              <div className="track-title">{track.title}</div>
              <div className="track-artist">
                {track.artist || 'Rem Music Stream'} {track.requester_name ? `• Requested by ${track.requester_name}` : ''}
              </div>
            </div>

            <div className="track-actions">
              <button
                className="action-icon-btn"
                onClick={() => onEnqueueTrack(track)}
                title="Add to queue"
              >
                <Plus size={16} />
              </button>
              <button
                className="action-icon-btn"
                onClick={() => onPlayTrack(track)}
                title="Play immediately"
                style={{ color: '#a855f7' }}
              >
                <Play size={16} fill="#a855f7" />
              </button>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
};

