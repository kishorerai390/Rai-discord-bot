import React from 'react';
import {
  ChevronLeft,
  ChevronRight,
  Search,
  Sparkles,
  Radio
} from 'lucide-react';
import { DiscordUser } from '../types';

interface ActivityHeaderProps {
  currentUser: DiscordUser;
  searchQuery: string;
  onSearchChange: (q: string) => void;
  channelName?: string;
  onUpgradeClick?: () => void;
}

export const ActivityHeader: React.FC<ActivityHeaderProps> = ({
  currentUser,
  searchQuery,
  onSearchChange,
  channelName = 'Solo <3',
  onUpgradeClick,
}) => {
  return (
    <header className="activity-header">
      {/* Left: Waveform Logo & Navigation Arrows */}
      <div className="header-left">
        <div className="rem-logo-badge">
          <div className="waveform-icon">
            <Radio size={16} />
          </div>
          <span>Rem Activity</span>
        </div>

        <div className="nav-history-arrows">
          <button className="nav-arrow-btn" title="Back">
            <ChevronLeft size={16} />
          </button>
          <button className="nav-arrow-btn" title="Forward">
            <ChevronRight size={16} />
          </button>
        </div>

        <div style={{ fontSize: 11, color: '#8c82a2', display: 'flex', alignItems: 'center', gap: 5, padding: '3px 8px', background: 'rgba(255,255,255,0.04)', borderRadius: 12 }}>
          <span style={{ width: 6, height: 6, borderRadius: '50%', background: '#10b981' }} />
          <span>🔊 {channelName}</span>
        </div>
      </div>

      {/* Center: Search Bar */}
      <div className="header-center">
        <div className="search-input-wrap">
          <Search size={15} color="#8c82a2" />
          <input
            type="text"
            className="search-input"
            placeholder="Search songs or artists..."
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
          />
        </div>
      </div>

      {/* Right: Upgrade to Premium & User Profile */}
      <div className="header-right">
        <button className="premium-pill-btn" onClick={onUpgradeClick}>
          <Sparkles size={13} color="#ec4899" />
          <span>Upgrade to Premium</span>
        </button>

        <div className="user-avatar-badge" title={currentUser.global_name || currentUser.username}>
          <img
            src={
              currentUser.avatar
                ? `https://cdn.discordapp.com/avatars/${currentUser.id}/${currentUser.avatar}.png`
                : 'https://cdn.discordapp.com/embed/avatars/0.png'
            }
            alt={currentUser.username}
          />
        </div>
      </div>
    </header>
  );
};

