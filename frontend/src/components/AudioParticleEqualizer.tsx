import React, { useEffect, useRef } from 'react';

interface AudioParticleEqualizerProps {
  isPlaying: boolean;
  accentColor?: string;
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
}

export const AudioParticleEqualizer: React.FC<AudioParticleEqualizerProps> = ({
  isPlaying,
  accentColor = '#a855f7',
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

    const particles: Particle[] = [];
    const count = 38;

    for (let i = 0; i < count; i++) {
      const baseR = Math.random() * 2.2 + 1.2;
      particles.push({
        x: Math.random() * width,
        y: Math.random() * height,
        vx: (Math.random() - 0.5) * 0.8,
        vy: (Math.random() - 0.5) * 0.8,
        radius: baseR,
        baseRadius: baseR,
        alpha: Math.random() * 0.5 + 0.3,
        hueOffset: Math.random() * 30 - 15,
      });
    }

    let time = 0;

    const render = () => {
      ctx.clearRect(0, 0, width, height);

      time += isPlaying ? 0.04 : 0.01;
      const energyMultiplier = isPlaying ? 1.6 : 0.3;

      for (let i = 0; i < particles.length; i++) {
        const p = particles[i];

        if (isPlaying) {
          // Subtle pulsation
          const pulse = Math.sin(time * 3 + i) * 1.2;
          p.radius = Math.max(1, p.baseRadius + pulse);
          p.x += p.vx * energyMultiplier + Math.cos(time + i) * 0.4;
          p.y += p.vy * energyMultiplier + Math.sin(time + i) * 0.4;
        } else {
          p.radius = p.baseRadius;
          p.x += p.vx * energyMultiplier;
          p.y += p.vy * energyMultiplier;
        }

        // Wrap around boundaries
        if (p.x < 0) p.x = width;
        if (p.x > width) p.x = 0;
        if (p.y < 0) p.y = height;
        if (p.y > height) p.y = 0;

        // Draw particle
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.radius, 0, Math.PI * 2);
        ctx.fillStyle = isPlaying ? accentColor : 'rgba(168, 85, 247, 0.4)';
        ctx.globalAlpha = p.alpha;
        ctx.shadowColor = accentColor;
        ctx.shadowBlur = isPlaying ? 10 : 3;
        ctx.fill();
        ctx.shadowBlur = 0;

        // Draw connecting laser filaments between nearby particles
        for (let j = i + 1; j < particles.length; j++) {
          const p2 = particles[j];
          const dx = p.x - p2.x;
          const dy = p.y - p2.y;
          const dist = Math.sqrt(dx * dx + dy * dy);

          if (dist < 85) {
            ctx.beginPath();
            ctx.moveTo(p.x, p.y);
            ctx.lineTo(p2.x, p2.y);
            ctx.strokeStyle = accentColor;
            ctx.globalAlpha = (1 - dist / 85) * (isPlaying ? 0.28 : 0.08);
            ctx.lineWidth = 0.8;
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
  }, [isPlaying, accentColor]);

  return (
    <canvas
      ref={canvasRef}
      className="audio-particle-canvas"
      aria-hidden="true"
    />
  );
};

export default AudioParticleEqualizer;

