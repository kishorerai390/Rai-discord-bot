import React from 'react';

interface SoundwaveVisualizerProps {
  isPlaying: boolean;
  isPaused: boolean;
  barsCount?: number;
  compact?: boolean;
}

export const SoundwaveVisualizer: React.FC<SoundwaveVisualizerProps> = ({
  isPlaying,
  isPaused,
  barsCount = 24,
  compact = false,
}) => {
  // Generate random base heights for natural audio frequency appearance
  const bars = Array.from({ length: barsCount }, (_, i) => {
    // Parabolic bell curve shape: higher in the middle
    const mid = barsCount / 2;
    const factor = 1 - Math.pow((i - mid) / mid, 2);
    const delay = ((i * 0.08) % 1.2).toFixed(2);
    const duration = (0.7 + (i % 5) * 0.15).toFixed(2);
    const minHeight = 4;
    const maxHeight = compact ? 18 : 36;
    const activeHeight = Math.max(minHeight, Math.round(minHeight + factor * (maxHeight - minHeight)));

    return {
      id: i,
      delay: `${delay}s`,
      duration: `${duration}s`,
      height: activeHeight,
    };
  });

  const stateClass = isPlaying ? 'is-playing' : isPaused ? 'is-paused' : 'is-idle';

  return (
    <div className={`soundwave-visualizer-container ${stateClass} ${compact ? 'compact' : ''}`} aria-hidden="true">
      <div className="soundwave-bars-wrapper">
        {bars.map(b => (
          <span
            key={b.id}
            className="soundwave-bar"
            style={{
              height: isPlaying ? `${b.height}px` : isPaused ? '8px' : '4px',
              animationDelay: b.delay,
              animationDuration: b.duration,
            }}
          />
        ))}
      </div>
    </div>
  );
};

export default SoundwaveVisualizer;

