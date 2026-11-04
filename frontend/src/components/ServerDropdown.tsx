import React, { useEffect, useRef, useState } from 'react';
import { Check, ChevronDown, Radio, Search, Server } from 'lucide-react';

export interface GuildItem {
  id: string | number;
  name: string;
  icon?: string | null;
  has_active_playback?: boolean;
  voice_status?: string;
  voice_channel?: string | null;
  authorized?: boolean;
}

interface ServerDropdownProps {
  guilds: GuildItem[];
  selectedGuildId: string;
  onSelect: (guildId: string) => void;
  disabled?: boolean;
  signedIn?: boolean;
}

export const ServerDropdown: React.FC<ServerDropdownProps> = ({
  guilds = [],
  selectedGuildId,
  onSelect,
  disabled = false,
  signedIn = true,
}) => {
  const safeGuilds = Array.isArray(guilds) ? guilds : [];
  const [isOpen, setIsOpen] = useState(false);
  const [search, setSearch] = useState('');
  const containerRef = useRef<HTMLDivElement | null>(null);

  // Close on outside click
  useEffect(() => {
    const handleOutsideClick = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setIsOpen(false);
      }
    };
    if (isOpen) {
      document.addEventListener('mousedown', handleOutsideClick);
    }
    return () => {
      document.removeEventListener('mousedown', handleOutsideClick);
    };
  }, [isOpen]);

  // Close on Escape key
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && isOpen) {
        setIsOpen(false);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen]);

  const selectedGuild = safeGuilds.find((g) => g && String(g.id) === String(selectedGuildId));

  const filteredGuilds = safeGuilds.filter((g) =>
    g && g.name ? g.name.toLowerCase().includes(search.toLowerCase().trim()) : false
  );

  return (
    <div className="rem-custom-dropdown-container" ref={containerRef}>
      {/* Trigger Button */}
      <button
        type="button"
        className={`rem-custom-dropdown-trigger ${isOpen ? 'is-open' : ''}`}
        onClick={() => {
          if (!disabled && guilds.length > 0) {
            setIsOpen((prev) => !prev);
          }
        }}
        disabled={disabled || guilds.length === 0}
        aria-haspopup="listbox"
        aria-expanded={isOpen}
        title={
          guilds.length === 0
            ? signedIn
              ? 'No mutual Discord servers found'
              : 'Sign in with Discord to select server'
            : selectedGuild?.name || 'Select Server'
        }
      >
        <div className="rem-dropdown-trigger-content">
          {selectedGuild ? (
            <>
              <span className={`server-status-dot ${selectedGuild.has_active_playback ? 'streaming' : 'idle'}`} />
              <span className="server-trigger-name">{selectedGuild.name}</span>
            </>
          ) : (
            <>
              <Server size={13} style={{ opacity: 0.6, flexShrink: 0 }} />
              <span className="server-trigger-name placeholder">
                {signedIn ? (guilds.length === 0 ? 'No servers' : 'Choose server') : 'Sign in'}
              </span>
            </>
          )}
        </div>
        <ChevronDown size={14} className={`rem-dropdown-chevron ${isOpen ? 'rotated' : ''}`} />
      </button>

      {/* Floating Glass Popover Menu */}
      {isOpen && (
        <div className="rem-custom-dropdown-menu" role="listbox">
          {guilds.length > 5 && (
            <div className="rem-dropdown-search-wrap">
              <Search size={13} className="search-icon" />
              <input
                type="text"
                className="rem-dropdown-search-input"
                placeholder="Filter servers..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                autoFocus
              />
            </div>
          )}

          <div className="rem-dropdown-list-items">
            {filteredGuilds.length === 0 ? (
              <div className="rem-dropdown-empty">No matching servers</div>
            ) : (
              filteredGuilds.map((g) => {
                const isSelected = String(g.id) === String(selectedGuildId);
                return (
                  <button
                    key={String(g.id)}
                    type="button"
                    role="option"
                    aria-selected={isSelected}
                    className={`rem-dropdown-item ${isSelected ? 'selected' : ''}`}
                    onClick={() => {
                      onSelect(String(g.id));
                      setIsOpen(false);
                      setSearch('');
                    }}
                  >
                    <div className="rem-dropdown-item-left">
                      <div className="server-avatar-circle">
                        {g.icon ? (
                          <img
                            src={g.icon}
                            alt=""
                            className="server-avatar-img"
                            onError={(e) => {
                              (e.currentTarget as HTMLElement).style.display = 'none';
                            }}
                          />
                        ) : (
                          <span className="server-initial">{g.name ? g.name.charAt(0).toUpperCase() : 'S'}</span>
                        )}
                      </div>
                      <div className="server-info-col">
                        <span className="server-item-name">{g.name}</span>
                        {g.has_active_playback && (
                          <span className="server-item-badge">
                            <Radio size={10} style={{ marginRight: 3 }} /> Streaming
                          </span>
                        )}
                      </div>
                    </div>
                    {isSelected && <Check size={14} className="rem-item-check" />}
                  </button>
                );
              })
            )}
          </div>
        </div>
      )}
    </div>
  );
};

