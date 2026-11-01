import React from 'react';

export const WelcomeNeonGraphic: React.FC = () => {
  return (
    <div className="welcome-neon-graphic-container" aria-hidden="true">
      <svg
        className="welcome-neon-svg"
        viewBox="0 0 360 360"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        <defs>
          {/* Radial Neon Center Gradient */}
          <radialGradient id="centerGlow" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#c084fc" stopOpacity="0.45" />
            <stop offset="50%" stopColor="#a855f7" stopOpacity="0.18" />
            <stop offset="100%" stopColor="#ec4899" stopOpacity="0" />
          </radialGradient>

          {/* Linear Ring Gradients */}
          <linearGradient id="ringGrad1" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#a855f7" stopOpacity="0.8" />
            <stop offset="50%" stopColor="#ec4899" stopOpacity="0.5" />
            <stop offset="100%" stopColor="#6366f1" stopOpacity="0.1" />
          </linearGradient>

          <linearGradient id="ringGrad2" x1="100%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stopColor="#06b6d4" stopOpacity="0.6" />
            <stop offset="50%" stopColor="#a855f7" stopOpacity="0.3" />
            <stop offset="100%" stopColor="#f43f5e" stopOpacity="0.7" />
          </linearGradient>

          <filter id="neonBlur" x="-20%" y="-20%" width="140%" height="140%">
            <feGaussianBlur stdDeviation="6" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>

        {/* Ambient Center Glow Orb */}
        <circle cx="180" cy="180" r="140" fill="url(#centerGlow)" className="neon-ambient-orb" />

        {/* Layer 1: Outermost Faint Pulse Ring */}
        <circle
          cx="180"
          cy="180"
          r="160"
          stroke="url(#ringGrad1)"
          strokeWidth="1.2"
          strokeOpacity="0.35"
          className="neon-ring-outer"
        />

        {/* Layer 2: Orbiting Dashed Ring */}
        <circle
          cx="180"
          cy="180"
          r="135"
          stroke="url(#ringGrad2)"
          strokeWidth="1.6"
          strokeDasharray="8 14"
          filter="url(#neonBlur)"
          className="neon-ring-dashed-clockwise"
        />

        {/* Layer 3: Counter-rotating Accent Ring */}
        <circle
          cx="180"
          cy="180"
          r="105"
          stroke="url(#ringGrad1)"
          strokeWidth="2"
          strokeDasharray="40 18 10 18"
          className="neon-ring-dashed-counter"
        />

        {/* Layer 4: Inner Core Resonant Ring */}
        <circle
          cx="180"
          cy="180"
          r="75"
          stroke="#c084fc"
          strokeWidth="1.5"
          strokeOpacity="0.6"
          filter="url(#neonBlur)"
          className="neon-ring-core"
        />

        {/* Layer 5: Orbital Glowing Satellite Nodes */}
        <g className="neon-satellites">
          <circle cx="180" cy="45" r="4" fill="#f43f5e" filter="url(#neonBlur)" />
          <circle cx="315" cy="180" r="3.5" fill="#a855f7" filter="url(#neonBlur)" />
          <circle cx="180" cy="315" r="3" fill="#06b6d4" filter="url(#neonBlur)" />
          <circle cx="45" cy="180" r="4.5" fill="#c084fc" filter="url(#neonBlur)" />
        </g>
      </svg>
    </div>
  );
};

