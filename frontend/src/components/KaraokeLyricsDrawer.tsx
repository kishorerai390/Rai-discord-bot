import React, { useEffect, useRef, useState } from 'react';
import { api } from '../api';
import { X, Mic2, Music, Sparkles, RefreshCw } from 'lucide-react';

interface LyricLine {
  time: number;
  text: string;
}

interface KaraokeLyricsDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  title?: string;
  artist?: string;
  positionSec: number;
  durationSec: number;
  accentColor?: string;
}

export const KaraokeLyricsDrawer: React.FC<KaraokeLyricsDrawerProps> = ({
  isOpen,
  onClose,
  title = '',
  artist = '',
  positionSec,
  durationSec,
  accentColor = '#a855f7',
}) => {
  const [lines, setLines] = useState<LyricLine[]>([]);
  const [plainLyrics, setPlainLyrics] = useState<string>('');
  const [loading, setLoading] = useState(false);
  const [hasSynced, setHasSynced] = useState(false);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const activeLineRef = useRef<HTMLParagraphElement | null>(null);

  useEffect(() => {
    if (!isOpen || !title) return;

    let isMounted = true;
    setLoading(true);

    const fetchLyrics = async () => {
      try {
        const query = `/api/music/lyrics?title=${encodeURIComponent(title)}&artist=${encodeURIComponent(artist)}`;
        const res = await api.get(query);
        if (!isMounted) return;

        if (res.ok && res.data) {
          const lrcLines = res.data.lines || [];
          if (Array.isArray(lrcLines) && lrcLines.length > 0) {
            setLines(lrcLines);
            setHasSynced(true);
            setPlainLyrics('');
          } else {
            setLines([]);
            setHasSynced(false);
            setPlainLyrics(res.data.plain || res.data.lyrics || 'No lyrics available for this track.');
          }
        } else {
          setLines([]);
          setHasSynced(false);
          setPlainLyrics('Lyrics could not be found for this song.');
        }
      } catch {
        if (isMounted) {
          setLines([]);
          setHasSynced(false);
          setPlainLyrics('Unable to connect to lyrics provider.');
        }
      } finally {
        if (isMounted) setLoading(false);
      }
    };

    fetchLyrics();

    return () => {
      isMounted = false;
    };
  }, [isOpen, title, artist]);

  // Find active line index based on current song playback position
  const activeIndex = React.useMemo(() => {
    if (!hasSynced || lines.length === 0) return -1;
    let idx = -1;
    for (let i = 0; i < lines.length; i++) {
      if (lines[i].time <= positionSec) {
        idx = i;
      } else {
        break;
      }
    }
    return idx;
  }, [hasSynced, lines, positionSec]);

  // Smooth auto-scroll active lyric into center view
  useEffect(() => {
    if (activeLineRef.current && containerRef.current) {
      activeLineRef.current.scrollIntoView({
        behavior: 'smooth',
        block: 'center',
      });
    }
  }, [activeIndex]);

  if (!isOpen) return null;

  return (
    <div className="karaoke-drawer-overlay" onClick={onClose}>
      <aside
        className="karaoke-drawer-panel"
        onClick={(e) => e.stopPropagation()}
        style={{ '--accent-theme': accentColor } as React.CSSProperties}
      >
        {/* Header */}
        <div className="karaoke-drawer-header">
          <div className="karaoke-drawer-title">
            <Mic2 size={18} className="karaoke-mic-icon" />
            <div>
              <h3>Karaoke Lyrics</h3>
              <p className="truncate-text">{title || 'Unknown Title'} {artist ? `— ${artist}` : ''}</p>
            </div>
          </div>
          <div className="karaoke-drawer-actions">
            {hasSynced && (
              <span className="synced-badge">
                <Sparkles size={12} /> Synced
              </span>
            )}
            <button className="drawer-close-btn" onClick={onClose} title="Close Lyrics">
              <X size={18} />
            </button>
          </div>
        </div>

        {/* Lyrics Body */}
        <div className="karaoke-lyrics-content" ref={containerRef}>
          {loading ? (
            <div className="karaoke-loading">
              <RefreshCw size={24} className="spin-icon" />
              <span>Fetching lyrics & synced timestamps...</span>
            </div>
          ) : hasSynced && lines.length > 0 ? (
            <div className="karaoke-lines-list">
              {lines.map((line, idx) => {
                const isActive = idx === activeIndex;
                const isPast = idx < activeIndex;
                return (
                  <p
                    key={idx}
                    ref={isActive ? activeLineRef : null}
                    className={`karaoke-line ${isActive ? 'is-active' : isPast ? 'is-past' : 'is-upcoming'}`}
                  >
                    {line.text || '♪ ♪ ♪'}
                  </p>
                );
              })}
            </div>
          ) : (
            <div className="karaoke-plain-text">
              <Music size={28} className="plain-icon" />
              <div className="plain-body">
                {plainLyrics ? (
                  plainLyrics.split('\n').map((l, i) => (
                    <p key={i}>{l || <br />}</p>
                  ))
                ) : (
                  <p>No lyrics found for this song.</p>
                )}
              </div>
            </div>
          )}
        </div>
      </aside>
    </div>
  );
};

export default KaraokeLyricsDrawer;

