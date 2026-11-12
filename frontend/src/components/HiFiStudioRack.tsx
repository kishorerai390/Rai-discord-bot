import React, { useEffect, useState, useRef } from 'react';
import { Cpu, Activity, ShieldCheck, Radio, Sparkles, Volume2 } from 'lucide-react';

interface HiFiStudioRackProps {
  isPlaying: boolean;
  isPaused: boolean;
  crossfadeEnabled?: boolean;
  duckingActive?: boolean;
  loudnessProfile?: string;
  source?: string;
}

export const HiFiStudioRack: React.FC<HiFiStudioRackProps> = ({
  isPlaying,
  isPaused,
  crossfadeEnabled = true,
  duckingActive = false,
  loudnessProfile = 'studio',
  source = 'youtube',
}) => {
  const [meterBars, setMeterBars] = useState<number[]>([40, 65, 80, 70, 85, 60, 45, 30]);
  const animRef = useRef<number | null>(null);

  useEffect(() => {
    if (!isPlaying || isPaused) {
      setMeterBars([15, 20, 18, 15, 22, 18, 12, 10]);
      return;
    }

    let t = 0;
    const updateBars = () => {
      t += 0.12;
      setMeterBars((prev) =>
        prev.map((_, i) => {
          const wave = Math.sin(t * 2.2 + i * 0.8) * 35;
          const noise = (Math.random() - 0.5) * 20;
          return Math.max(12, Math.min(96, Math.round(50 + wave + noise)));
        })
      );
      animRef.current = requestAnimationFrame(updateBars);
    };

    animRef.current = requestAnimationFrame(updateBars);
    return () => {
      if (animRef.current) cancelAnimationFrame(animRef.current);
    };
  }, [isPlaying, isPaused]);

  return (
    <div className="hifi-studio-rack" aria-label="Rem Hi-Fi Studio Hardware Monitor">
      {/* Header Bar */}
      <div className="hifi-rack-header">
        <div className="hifi-rack-brand">
          <span className="hifi-led-dot" style={{ background: isPlaying ? '#10b981' : '#71717a' }} />
          <span className="hifi-rack-title">STUDIO RACK MONITOR</span>
        </div>
        <span className="hifi-rack-badge">
          {isPlaying ? 'LIVE STREAM' : 'STANDBY'}
        </span>
      </div>

      {/* 8-Band Hardware LED Spectrum Meter */}
      <div className="hifi-spectrum-strip">
        <div className="hifi-spectrum-label">
          <span>PEAK SPECTRUM</span>
          <span>48 kHz / 24-BIT</span>
        </div>
        <div className="hifi-bars-row">
          {meterBars.map((height, idx) => (
            <div key={idx} className="hifi-bar-channel">
              <div
                className="hifi-bar-fill"
                style={{
                  height: `${height}%`,
                  background:
                    height > 85
                      ? 'linear-gradient(to top, #10b981, #f59e0b, #ef4444)'
                      : height > 65
                      ? 'linear-gradient(to top, #10b981, #f59e0b)'
                      : 'linear-gradient(to top, #06b6d4, #10b981)',
                }}
              />
            </div>
          ))}
        </div>
      </div>

      {/* Hardware Telemetry 2x2 Grid */}
      <div className="hifi-telemetry-grid">
        <div className="hifi-telemetry-cell">
          <span className="telemetry-key">CODEC / BITRATE</span>
          <span className="telemetry-val highlight">OPUS 320 KBPS</span>
        </div>
        <div className="hifi-telemetry-cell">
          <span className="telemetry-key">DSP ENGINE</span>
          <span className="telemetry-val">64-BIT FLOAT</span>
        </div>
        <div className="hifi-telemetry-cell">
          <span className="telemetry-key">EBU R128 LOUDNESS</span>
          <span className="telemetry-val success">
            {loudnessProfile.toUpperCase()} (-14 LUFS)
          </span>
        </div>
        <div className="hifi-telemetry-cell">
          <span className="telemetry-key">BUFFER / JITTER</span>
          <span className="telemetry-val">100% • 0.0ms</span>
        </div>
      </div>

      {/* Status Pills Footer */}
      <div className="hifi-rack-footer">
        <span className={`hifi-status-pill ${crossfadeEnabled ? 'active' : ''}`}>
          🔀 Crossfade {crossfadeEnabled ? 'ON' : 'OFF'}
        </span>
        <span className={`hifi-status-pill ${duckingActive ? 'ducked' : ''}`}>
          🎙️ {duckingActive ? 'Voice Duck Active' : 'Voiceover Ready'}
        </span>
      </div>
    </div>
  );
};

export default HiFiStudioRack;

