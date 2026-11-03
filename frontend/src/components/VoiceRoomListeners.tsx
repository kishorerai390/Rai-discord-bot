import React from 'react';
import { Headphones, MicOff, VolumeX, Users } from 'lucide-react';

export interface VoiceListener {
  id: string;
  name: string;
  avatar?: string | null;
  is_deaf?: boolean;
  is_mute?: boolean;
}

interface VoiceRoomListenersProps {
  listeners?: VoiceListener[];
  channelName?: string;
  className?: string;
}

export const VoiceRoomListeners: React.FC<VoiceRoomListenersProps> = ({
  listeners = [],
  channelName,
  className = '',
}) => {
  if (!listeners || listeners.length === 0) {
    return (
      <div className={`voice-listeners-empty ${className}`}>
        <Users size={14} />
        <span>No members in voice channel</span>
      </div>
    );
  }

  return (
    <div className={`voice-room-listeners-wrap ${className}`} title={`Active listeners in #${channelName || 'Voice'}`}>
      <div className="listeners-header">
        <span className="listeners-badge">
          <Headphones size={13} />
          <strong>{listeners.length}</strong> {listeners.length === 1 ? 'Listener' : 'Listeners'}
        </span>
        {channelName && <span className="channel-tag">#{channelName}</span>}
      </div>

      <div className="listeners-avatar-cluster">
        {listeners.map((listener) => {
          const initials = (listener.name || 'M').slice(0, 2).toUpperCase();
          return (
            <div
              key={listener.id}
              className="listener-avatar-item"
              title={`${listener.name}${listener.is_mute ? ' (Muted)' : ''}${listener.is_deaf ? ' (Deafened)' : ''}`}
            >
              {listener.avatar ? (
                <img
                  src={listener.avatar}
                  alt={listener.name}
                  className="listener-img"
                  onError={(e) => {
                    (e.currentTarget as HTMLElement).style.display = 'none';
                  }}
                />
              ) : (
                <div className="listener-fallback">{initials}</div>
              )}
              {listener.is_deaf && (
                <span className="listener-sub-badge deaf-badge" title="Deafened">
                  <VolumeX size={9} />
                </span>
              )}
              {!listener.is_deaf && listener.is_mute && (
                <span className="listener-sub-badge mute-badge" title="Muted">
                  <MicOff size={9} />
                </span>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
};

export default VoiceRoomListeners;

