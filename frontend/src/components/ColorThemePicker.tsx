import React, { useState, useRef, useEffect } from 'react';
import { Palette, Check, Sparkles, Sliders } from 'lucide-react';

export interface ThemeOption {
  id: string;
  name: string;
  primary: string;
  accent: string;
  glow: string;
  badge: string;
}

export const THEME_PRESETS: ThemeOption[] = [
  {
    id: 'Midnight',
    name: 'Midnight Violet',
    primary: '#a855f7',
    accent: '#ec4899',
    glow: 'rgba(168, 85, 247, 0.45)',
    badge: '🔮',
  },
  {
    id: 'CyberRose',
    name: 'Cyber Rose',
    primary: '#f43f5e',
    accent: '#fb7185',
    glow: 'rgba(244, 63, 94, 0.45)',
    badge: '🌸',
  },
  {
    id: 'Cyan',
    name: 'Electric Cyan',
    primary: '#06b6d4',
    accent: '#3b82f6',
    glow: 'rgba(6, 182, 212, 0.45)',
    badge: '💎',
  },
  {
    id: 'Emerald',
    name: 'Neon Emerald',
    primary: '#10b981',
    accent: '#059669',
    glow: 'rgba(16, 185, 129, 0.45)',
    badge: '🌿',
  },
  {
    id: 'Aurora',
    name: 'Cosmic Aurora',
    primary: '#8b5cf6',
    accent: '#06b6d4',
    glow: 'rgba(139, 92, 246, 0.45)',
    badge: '✨',
  },
  {
    id: 'Mono',
    name: 'Void Monochrome',
    primary: '#94a3b8',
    accent: '#64748b',
    glow: 'rgba(148, 163, 184, 0.35)',
    badge: '⚡',
  },
];

interface ColorThemePickerProps {
  currentTheme: string;
  onThemeChange: (themeId: string, customColor?: string) => void;
}

export const ColorThemePicker: React.FC<ColorThemePickerProps> = ({
  currentTheme,
  onThemeChange,
}) => {
  const [isOpen, setIsOpen] = useState(false);
  const [customHex, setCustomHex] = useState('#a855f7');
  const containerRef = useRef<HTMLDivElement>(null);

  const activePreset = THEME_PRESETS.find(t => t.id === currentTheme) || THEME_PRESETS[0];

  // Close when clicking outside
  useEffect(() => {
    const handleOutsideClick = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setIsOpen(false);
      }
    };
    if (isOpen) {
      document.addEventListener('mousedown', handleOutsideClick);
    }
    return () => document.removeEventListener('mousedown', handleOutsideClick);
  }, [isOpen]);

  const applyCustomColor = (color: string) => {
    setCustomHex(color);
    document.documentElement.style.setProperty('--purple', color);
    document.documentElement.style.setProperty('--accent-glow', `${color}55`);
    onThemeChange('Custom', color);
  };

  const selectPreset = (preset: ThemeOption) => {
    document.documentElement.style.setProperty('--purple', preset.primary);
    document.documentElement.style.setProperty('--accent-glow', preset.glow);
    onThemeChange(preset.id);
    setIsOpen(false);
  };

  return (
    <div className="rem-theme-picker-container" ref={containerRef}>
      <button
        className={`rem-theme-picker-trigger ${isOpen ? 'is-open' : ''}`}
        onClick={() => setIsOpen(!isOpen)}
        title="Custom Theme Color Palette"
        aria-label="Select visual theme and colors"
      >
        <span
          className="theme-swatch-dot"
          style={{
            background: activePreset.primary,
            boxShadow: `0 0 10px ${activePreset.glow}`,
          }}
        />
        <span className="theme-name">{activePreset.name.split(' ')[0]}</span>
        <Palette size={13} className="theme-palette-icon" />
      </button>

      {isOpen && (
        <div className="rem-theme-picker-menu">
          <div className="theme-picker-header">
            <Sparkles size={13} className="sparkle-icon" />
            <span>Theme & Accent Glow</span>
          </div>

          <div className="theme-presets-grid">
            {THEME_PRESETS.map(preset => {
              const isSelected = currentTheme === preset.id;
              return (
                <button
                  key={preset.id}
                  className={`theme-preset-card ${isSelected ? 'selected' : ''}`}
                  onClick={() => selectPreset(preset)}
                >
                  <span
                    className="preset-preview-circle"
                    style={{
                      background: `linear-gradient(135deg, ${preset.primary}, ${preset.accent})`,
                      boxShadow: isSelected ? `0 0 12px ${preset.glow}` : 'none',
                    }}
                  />
                  <span className="preset-name">{preset.name}</span>
                  {isSelected && <Check size={13} className="preset-check" />}
                </button>
              );
            })}
          </div>

          <div className="theme-custom-section">
            <div className="custom-label">
              <Sliders size={12} />
              <span>Custom Accent Color</span>
            </div>
            <div className="custom-input-row">
              <input
                type="color"
                className="color-wheel-input"
                value={customHex}
                onChange={e => applyCustomColor(e.target.value)}
              />
              <input
                type="text"
                className="color-hex-input"
                value={customHex}
                maxLength={7}
                onChange={e => {
                  setCustomHex(e.target.value);
                  if (/^#[0-9A-Fa-f]{6}$/.test(e.target.value)) {
                    applyCustomColor(e.target.value);
                  }
                }}
              />
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

