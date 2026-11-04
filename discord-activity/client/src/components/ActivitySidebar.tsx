import React, { useState } from 'react';
import {
  Home,
  User,
  Star,
  Search,
  ListMusic,
  Monitor,
  Mic,
  Bot,
  Music,
  SlidersHorizontal,
  Settings,
  Menu,
} from 'lucide-react';

interface ActivitySidebarProps {
  currentView: string;
  onViewChange: (view: string) => void;
  queueCount: number;
  onToggleQueue: () => void;
  isQueueOpen: boolean;
}

export const ActivitySidebar: React.FC<ActivitySidebarProps> = ({
  currentView,
  onViewChange,
  queueCount,
  onToggleQueue,
  isQueueOpen,
}) => {
  const [isCollapsed, setIsCollapsed] = useState(false);
  const toggleCollapse = () => setIsCollapsed(!isCollapsed);

  const sidebarClass = `activity-sidebar ${isCollapsed ? 'collapsed' : ''}`;

  return (
    <aside className={sidebarClass}>
      {/* Collapse toggle */}
      <button
        className="sidebar-icon-btn"
        onClick={toggleCollapse}
        title={isCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
      >
        <Menu size={19} />
      </button>

      <button
        className={`sidebar-icon-btn ${currentView === 'home' ? 'active' : ''}`}
        onClick={() => onViewChange('home')}
        title="Home"
      >
        <Home size={19} />
      </button>

      <button
        className={`sidebar-icon-btn ${currentView === 'dashboard' ? 'active' : ''}`}
        onClick={() => onViewChange('dashboard')}
        title="User Dashboard"
      >
        <User size={19} />
      </button>

      <button
        className={`sidebar-icon-btn ${currentView === 'vip' ? 'active' : ''}`}
        onClick={() => onViewChange('vip')}
        title="Rem VIP"
      >
        <Star size={19} />
      </button>

      <button
        className={`sidebar-icon-btn ${currentView === 'search' ? 'active' : ''}`}
        onClick={() => onViewChange('search')}
        title="Search & Discover"
      >
        <Search size={19} />
      </button>

      <button
        className={`sidebar-icon-btn ${currentView === 'queue' ? 'active' : ''}`}
        onClick={() => onViewChange('queue')}
        title="Queue & Live Player"
      >
        <ListMusic size={19} />
      </button>

      <button
        className={`sidebar-icon-btn ${currentView === 'visualizer' ? 'active' : ''}`}
        onClick={() => onViewChange('visualizer')}
        title="Stage Visualizer"
      >
        <Monitor size={19} />
      </button>

      <button
        className={`sidebar-icon-btn ${currentView === 'soundboard' ? 'active' : ''}`}
        onClick={() => onViewChange('soundboard')}
        title="Voice Soundboard"
      >
        <Mic size={19} />
      </button>

      <button
        className={`sidebar-icon-btn ${currentView === 'autodj' ? 'active' : ''}`}
        onClick={() => onViewChange('autodj')}
        title="Smart Auto‑DJ"
      >
        <Bot size={19} />
      </button>

      <button
        className={`sidebar-icon-btn ${currentView === 'playlists' ? 'active' : ''}`}
        onClick={() => onViewChange('playlists')}
        title="Playlists & Library"
      >
        <Music size={19} />
      </button>

      <button
        className={`sidebar-icon-btn ${currentView === 'equalizer' ? 'active' : ''}`}
        onClick={() => onViewChange('equalizer')}
        title="Equalizer & DSP"
      >
        <SlidersHorizontal size={19} />
      </button>

      {/* Queue toggle button (kept for quick access) */}
      <button
        className={`sidebar-icon-btn ${isQueueOpen ? 'active' : ''}`}
        onClick={onToggleQueue}
        title="Shared Queue"
        style={{ position: 'relative' }}
      >
        <ListMusic size={19} />
        {queueCount > 0 && (
          <span
            style={{
              position: 'absolute',
              top: 4,
              right: 4,
              width: 14,
              height: 14,
              borderRadius: '50%',
              background: '#ec4899',
              color: '#fff',
              fontSize: 9,
              fontWeight: 800,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            {queueCount > 9 ? '9+' : queueCount}
          </span>
        )}
      </button>

      <button
        className={`sidebar-icon-btn ${currentView === 'settings' ? 'active' : ''}`}
        onClick={() => onViewChange('settings')}
        title="Settings"
      >
        <Settings size={19} />
      </button>

      {/* Pink indicator pill from reference screenshot */}
      <div className="sidebar-active-pill" title="Live Voice Session Active" />
    </aside>
  );
};
