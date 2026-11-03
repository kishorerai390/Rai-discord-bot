import React, { useState } from 'react';
import { api } from '../api';

interface FloatingEmoji {
  id: number;
  emoji: string;
  left: number; // percentage (0 to 100)
}

const EMOJI_PRESETS = ['💜', '🔥', '✨', '🌸', '🎉', '🎧'];

interface SocialVoiceDockProps {
  guildId?: string;
  onReact?: (emoji: string) => void;
}

export const SocialVoiceDock: React.FC<SocialVoiceDockProps> = ({ guildId, onReact }) => {
  const [activeEmojis, setActiveEmojis] = useState<FloatingEmoji[]>([]);

  const triggerFloatingEmoji = (emoji: string) => {
    const id = Date.now() + Math.random();
    const left = 35 + Math.random() * 30; // Float upwards around center-right
    setActiveEmojis(prev => [...prev.slice(-15), { id, emoji, left }]);

    setTimeout(() => {
      setActiveEmojis(prev => prev.filter(e => e.id !== id));
    }, 2400);

    if (onReact) onReact(emoji);

    if (guildId) {
      // Fire-and-forget sync to backend/Discord
      api.post('/api/music/reaction', {
        guild_id: guildId,
        emoji,
      }).catch(() => {});
    }
  };

  return (
    <>
      {/* Floating Emojis Screen Overlay */}
      <div className="floating-emojis-layer" aria-hidden="true">
        {activeEmojis.map(item => (
          <span
            key={item.id}
            className="floating-emoji-item"
            style={{ left: `${item.left}%` }}
          >
            {item.emoji}
          </span>
        ))}
      </div>

      {/* Social Reaction Dock */}
      <div className="social-voice-dock" title="Live Reaction Dock">
        <span className="dock-label">Reactions:</span>
        <div className="dock-buttons">
          {EMOJI_PRESETS.map(em => (
            <button
              key={em}
              type="button"
              className="emoji-reaction-pill"
              onClick={() => triggerFloatingEmoji(em)}
              title={`React ${em}`}
            >
              {em}
            </button>
          ))}
        </div>
      </div>
    </>
  );
};

export default SocialVoiceDock;
