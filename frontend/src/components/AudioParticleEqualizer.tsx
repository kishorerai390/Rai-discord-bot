import React, { useEffect, useRef } from 'react';

export type VisualizerPreset = 'cyberpunk' | 'vinyl' | 'lofi';

interface AudioParticleEqualizerProps {
  isPlaying: boolean;
  accentColor?: string;
  preset?: VisualizerPreset;
  roomLighting?: boolean;
}

interface Particle {
  x: number;
  y: number;
  vx: number;
  vy: number;
  radius: number;
  baseRadius: number;
  alpha: number;
  hueOffset: number;
  color: string;
}

const PRESET_PALETTES: Record<VisualizerPreset, { primary: string; secondary: string; glow: string }> = {
  cyberpunk: {
    primary: '#06b6d4',   // Electric Cyan
    secondary: '#f43f5e', // Hot Neon Rose
    glow: 'rgba(6, 182, 212, 0.45)',
  },
  vinyl: {
    primary: '#f59e0b',   // Warm Tube Amber
    secondary: '#ea580c', // Analog Copper
    glow: 'rgba(245, 158, 11, 0.4)',
  },
  lofi: {
    primary: '#a855f7',   // Relaxed Lavender
    secondary: '#38bdf8', // Chill Horizon Blue
    glow: 'rgba(168, 85, 247, 0.4)',
  },
};

export const AudioParticleEqualizer: React.FC<AudioParticleEqualizerProps> = ({
  isPlaying,
  accentColor,
  preset = 'cyberpunk',
  roomLighting = true,
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    let animId: number;
    let width = (canvas.width = canvas.parentElement?.clientWidth || 600);
    let height = (canvas.height = canvas.parentElement?.clientHeight || 240);

    const handleResize = () => {
      if (!canvas.parentElement) return;
      width = canvas.width = canvas.parentElement.clientWidth;
      height = canvas.height = canvas.parentElement.clientHeight;
    };
    window.addEventListener('resize', handleResize);

    const palette = PRESET_PALETTES[preset] || PRESET_PALETTES.cyberpunk;
    const activePrimary = accentColor || palette.primary;
    const activeSecondary = palette.secondary;

    const particles: Particle[] = [];
    const count = preset === 'cyberpunk' ? 44 : preset === 'vinyl' ? 36 : 32;

    for (let i = 0; i < count; i++) {
      const baseR = Math.random() * 2.4 + 1.2;
      const isSecondColor = Math.random() > 0.55;
      particles.push({
        x: Math.random() * width,
        y: Math.random() * height,
        vx: (Math.random() - 0.5) * 0.9,
        vy: (Math.random() - 0.5) * 0.9,
        radius: baseR,
        baseRadius: baseR,
        alpha: Math.random() * 0.5 + 0.35,
        hueOffset: Math.random() * 30 - 15,
        color: isSecondColor ? activeSecondary : activePrimary,
      });
    }

    let time = 0;

    const render = () => {
      ctx.clearRect(0, 0, width, height);

      time += isPlaying ? 0.045 : 0.012;
      
      // Dynamic Beat-Sync Oscillator: simulated kick & snare transients
      const kickPulse = Math.max(0, Math.sin(time * 3.8));
      const snarePulse = Math.max(0, Math.cos(time * 7.6) * 0.4);
      const beatEnergy = isPlaying ? (kickPulse * 0.65 + snarePulse * 0.35) : 0.05;

      // Update room ambient glow CSS variables on parent container
      if (roomLighting && canvas.parentElement) {
        const opacity = isPlaying ? (0.28 + beatEnergy * 0.42).toFixed(3) : '0.10';
        const scale = isPlaying ? (1.0 + beatEnergy * 0.04).toFixed(3) : '1.0';
        canvas.parentElement.style.setProperty('--room-beat-opacity', opacity);
        canvas.parentElement.style.setProperty('--room-beat-scale', scale);
        canvas.parentElement.style.setProperty('--room-beat-primary', activePrimary);
        canvas.parentElement.style.setProperty('--room-beat-secondary', activeSecondary);
      }

      // 1. Draw central expanding beat rings if music is actively playing
      if (isPlaying && beatEnergy > 0.3) {
        const ringRadius = (beatEnergy * (width * 0.22)) + 20;
        ctx.beginPath();
        ctx.arc(width / 2, height / 2, ringRadius, 0, Math.PI * 2);
        ctx.strokeStyle = activePrimary;
        ctx.lineWidth = 1.2;
        ctx.globalAlpha = (1 - (ringRadius / (width * 0.28))) * 0.35;
        ctx.stroke();

        if (preset === 'cyberpunk') {
          // Secondary concentric echo ring
          ctx.beginPath();
          ctx.arc(width / 2, height / 2, ringRadius * 0.6, 0, Math.PI * 2);
          ctx.strokeStyle = activeSecondary;
          ctx.lineWidth = 0.8;
          ctx.globalAlpha = (1 - (ringRadius / (width * 0.28))) * 0.22;
          ctx.stroke();
        }
      }

      // 2. Draw floating beat-synced particles
      const energyMultiplier = isPlaying ? 1.6 + beatEnergy * 1.2 : 0.3;

      for (let i = 0; i < particles.length; i++) {
        const p = particles[i];

        if (isPlaying) {
          const pulse = Math.sin(time * 3.2 + i) * 1.1 + beatEnergy * 1.5;
          p.radius = Math.max(1, p.baseRadius + pulse);
          p.x += p.vx * energyMultiplier + Math.cos(time + i) * 0.35;
          p.y += p.vy * energyMultiplier + Math.sin(time + i) * 0.35;
        } else {
          p.radius = p.baseRadius;
          p.x += p.vx * energyMultiplier;
          p.y += p.vy * energyMultiplier;
        }

        // Boundary wrap
        if (p.x < 0) p.x = width;
        if (p.x > width) p.x = 0;
        if (p.y < 0) p.y = height;
        if (p.y > height) p.y = 0;

        ctx.beginPath();
        ctx.arc(p.x, p.y, p.radius, 0, Math.PI * 2);
        ctx.fillStyle = p.color;
        ctx.globalAlpha = isPlaying ? Math.min(1.0, p.alpha + beatEnergy * 0.25) : 0.3;
        ctx.shadowColor = p.color;
        ctx.shadowBlur = isPlaying ? (preset === 'cyberpunk' ? 12 : 7) : 2;
        ctx.fill();
        ctx.shadowBlur = 0;

        // Connecting filaments between nearby particles
        const maxDist = preset === 'cyberpunk' ? 95 : 75;
        for (let j = i + 1; j < particles.length; j++) {
          const p2 = particles[j];
          const dx = p.x - p2.x;
          const dy = p.y - p2.y;
          const dist = Math.sqrt(dx * dx + dy * dy);

          if (dist < maxDist) {
            ctx.beginPath();
            ctx.moveTo(p.x, p.y);
            ctx.lineTo(p2.x, p2.y);
            ctx.strokeStyle = p.color;
            ctx.globalAlpha = (1 - dist / maxDist) * (isPlaying ? 0.26 + beatEnergy * 0.15 : 0.06);
            ctx.lineWidth = preset === 'vinyl' ? 0.6 : 0.9;
            ctx.stroke();
          }
        }
      }

      ctx.globalAlpha = 1;
      animId = requestAnimationFrame(render);
    };

    animId = requestAnimationFrame(render);

    return () => {
      cancelAnimationFrame(animId);
      window.removeEventListener('resize', handleResize);
    };
  }, [isPlaying, accentColor, preset, roomLighting]);

  return (
    <canvas
      ref={canvasRef}
      className="audio-particle-canvas"
      aria-hidden="true"
    />
  );
};

export default AudioParticleEqualizer;
