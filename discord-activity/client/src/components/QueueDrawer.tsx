import React from 'react';
import { X, Trash2, Music } from 'lucide-react';
import { Track } from '../types';

interface QueueDrawerProps {
  queue: Track[];
  isOpen: boolean;
  onClose: () => void;
  onClearQueue: () => void;
  onPlayQueueTrack: (index: number) => void;
}

export const QueueDrawer: React.FC<QueueDrawerProps> = ({
  queue,
  isOpen,
  onClose,
  onClearQueue,
  onPlayQueueTrack,
}) => {
  if (!isOpen) return null;

  return (
    <div className="queue-drawer">
      <div className="queue-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
          <strong style={{ color: '#fff', fontSize: 14 }}>Shared Voice Queue</strong>
          <span style={{ fontSize: 11, color: '#ec4899', fontWeight: 700 }}>({queue.length})</span>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          {queue.length > 0 && (
            <button
              onClick={onClearQueue}
              style={{ background: 'transparent', border: 'none', color: '#ef4444', fontSize: 11, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 4 }}
              title="Clear queue"
            >
              <Trash2 size={12} />
              <span>Clear</span>
            </button>
          )}
          <button
            onClick={onClose}
            style={{ background: 'transparent', border: 'none', color: '#8c82a2', cursor: 'pointer' }}
          >
            <X size={16} />
          </button>
        </div>
      </div>

      {queue.length === 0 ? (
        <div style={{ flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', color: '#8c82a2', textAlign: 'center', fontSize: 12 }}>
          <Music size={28} style={{ opacity: 0.5, marginBottom: 8 }} />
          <p>Queue is empty</p>
          <p style={{ fontSize: 10, marginTop: 4 }}>Add songs from genres or search above.</p>
        </div>
      ) : (
        <div className="queue-items-scroll">
          {queue.map((track, idx) => (
            <div
              key={idx}
              className="track-row"
              style={{ padding: '6px 10px', cursor: 'pointer' }}
              onClick={() => onPlayQueueTrack(idx)}
            >
              <span style={{ fontSize: 11, color: '#8c82a2', width: 16 }}>{idx + 1}</span>
              <div className="track-thumb" style={{ width: 32, height: 32 }}>
                {track.thumbnail ? (
                  <img src={track.thumbnail} alt="" />
                ) : (
                  <Music size={14} />
                )}
              </div>
              <div className="track-meta">
                <div className="track-title" style={{ fontSize: 12 }}>{track.title}</div>
                <div className="track-artist" style={{ fontSize: 10 }}>
                  {track.artist || 'Audio'} {track.requester_name ? `• ${track.requester_name}` : ''}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

