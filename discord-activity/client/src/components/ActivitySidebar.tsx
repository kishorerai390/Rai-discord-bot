import React from 'react';
import {
  Home,
  Compass,
  Library,
  Heart,
  Settings,
  Disc3,
  ListMusic,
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
  return (
    <aside className="activity-sidebar">
      <button
        className={`sidebar-icon-btn ${currentView === 'home' ? 'active' : ''}`}
        onClick={() => onViewChange('home')}
        title="Home"
      >
        <Home size={19} />
      </button>

      <button
        className={`sidebar-icon-btn ${currentView === 'search' ? 'active' : ''}`}
        onClick={() => onViewChange('search')}
        title="Search & Explore"
      >
        <Compass size={19} />
      </button>

      <button
        className={`sidebar-icon-btn ${currentView === 'library' ? 'active' : ''}`}
        onClick={() => onViewChange('library')}
        title="Your Library"
      >
        <Library size={19} />
      </button>

      <button
        className={`sidebar-icon-btn ${currentView === 'favorites' ? 'active' : ''}`}
        onClick={() => onViewChange('favorites')}
        title="Liked Songs"
      >
        <Heart size={19} />
      </button>

      <button
        className={`sidebar-icon-btn ${currentView === 'radio' ? 'active' : ''}`}
        onClick={() => onViewChange('radio')}
        title="24/7 Anime & Lofi Radio"
      >
        <Disc3 size={19} />
      </button>

      <button
        className={`sidebar-icon-btn ${isQueueOpen ? 'active' : ''}`}
        onClick={onToggleQueue}
        title="Shared Queue"
        style={{ position: 'relative' }}
      >
        <ListMusic size={19} />
        {queueCount > 0 && (
          <span style={{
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
          }}>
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

