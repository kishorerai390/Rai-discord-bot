import React, { useEffect, useState, useRef } from 'react';

interface TurntableVUMeterProps {
  isPlaying: boolean;
  isPaused: boolean;
}

export const TurntableVUMeter: React.FC<TurntableVUMeterProps> = ({
  isPlaying,
  isPaused,
}) => {
  const [leftAngle, setLeftAngle] = useState(-28); // degrees (-35 to +25)
  const [rightAngle, setRightAngle] = useState(-30);
  const animFrameRef = useRef<number | null>(null);

  useEffect(() => {
    if (!isPlaying) {
      setLeftAngle(-30);
      setRightAngle(-32);
      return;
    }

    let t = 0;
    const animateNeedles = () => {
      t += 0.08;
      // Realistic dual VU meter bounce with natural phase offset and occasional bass peaks
      const baseSignal = Math.sin(t * 1.8) * 12 + Math.cos(t * 3.4) * 8;
      const peakKick = Math.random() > 0.88 ? 14 : 0;
      
      const targetLeft = Math.min(22, Math.max(-32, -8 + baseSignal + peakKick));
      const targetRight = Math.min(22, Math.max(-32, -10 + Math.sin(t * 2.1) * 14 + peakKick * 0.85));

      setLeftAngle(prev => prev + (targetLeft - prev) * 0.28);
      setRightAngle(prev => prev + (targetRight - prev) * 0.28);

      animFrameRef.current = requestAnimationFrame(animateNeedles);
    };

    animFrameRef.current = requestAnimationFrame(animateNeedles);
    return () => {
      if (animFrameRef.current) cancelAnimationFrame(animFrameRef.current);
    };
  }, [isPlaying]);

  return (
    <div className="turntable-deck-accessory" aria-hidden="true">
      {/* Dual Vintage Analog VU Meters */}
      <div className="dual-vu-container">
        {/* Left Channel */}
        <div className={`vu-meter-card vu-meter-left ${isPlaying ? 'active' : ''}`}>
          <div className="vu-dial-face">
            <div className="vu-scale-ticks">
              <span className="tick-label">-20</span>
              <span className="tick-label">-10</span>
              <span className="tick-label">-5</span>
              <span className="tick-label zero">0</span>
              <span className="tick-label peak">+3</span>
            </div>
            <div
              className="vu-needle vu-needle-left"
              style={{ transform: `rotate(${leftAngle}deg)` }}
            />
            <div className="vu-pivot-cap" />
          </div>
          <span className="vu-channel-tag">CH L</span>
        </div>

        {/* Right Channel */}
        <div className={`vu-meter-card vu-meter-right ${isPlaying ? 'active' : ''}`}>
          <div className="vu-dial-face">
            <div className="vu-scale-ticks">
              <span className="tick-label">-20</span>
              <span className="tick-label">-10</span>
              <span className="tick-label">-5</span>
              <span className="tick-label zero">0</span>
              <span className="tick-label peak">+3</span>
            </div>
            <div
              className="vu-needle vu-needle-right"
              style={{ transform: `rotate(${rightAngle}deg)` }}
            />
            <div className="vu-pivot-cap" />
          </div>
          <span className="vu-channel-tag">CH R</span>
        </div>
      </div>
    </div>
  );
};

export default TurntableVUMeter;

