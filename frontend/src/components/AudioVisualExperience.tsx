import React, { useEffect, useRef, useState, useCallback } from 'react';

interface AudioVisualExperienceProps {
  isPlaying: boolean;
  isPaused: boolean;
  currentTrack?: {
    title?: string;
    artist?: string;
    thumbnail?: string;
  } | null;
  activeTheme?: string;
}

interface Particle {
  x: number;
  y: number;
  vx: number;
  vy: number;
  symbol: string;
  size: number;
  color: string;
  alpha: number;
  rotation: number;
  rotSpeed: number;
  birth: number;
  life: number;
}

const MUSICAL_SYMBOLS = ['♪', '♫', '♬', '✦', '✨', '•'];
const THEME_COLORS: Record<string, string[]> = {
  Midnight: ['#a855f7', '#ec4899', '#c084fc', '#e879f9'],
  CyberRose: ['#f43f5e', '#fb7185', '#fda4af', '#e11d48'],
  Cyan: ['#06b6d4', '#38bdf8', '#67e8f9', '#0284c7'],
  Emerald: ['#10b981', '#34d399', '#6ee7b7', '#059669'],
  Aurora: ['#8b5cf6', '#06b6d4', '#a78bfa', '#22d3ee'],
  Mono: ['#94a3b8', '#cbd5e1', '#e2e8f0', '#64748b'],
};

export const AudioVisualExperience: React.FC<AudioVisualExperienceProps> = ({
  isPlaying,
  isPaused,
  currentTrack,
  activeTheme = 'Midnight',
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const particlesRef = useRef<Particle[]>([]);
  const animFrameRef = useRef<number | null>(null);

  // 1. Global Raycast/Linear Spotlight Tracker
  useEffect(() => {
    if (typeof window === 'undefined') return;

    let rafId: number | null = null;
    let latestEvent: MouseEvent | null = null;

    const updateSpotlights = () => {
      if (!latestEvent) return;
      const target = latestEvent.target as HTMLElement | null;
      const card = target?.closest?.('.spotlight-card') as HTMLElement | null;

      if (card) {
        const rect = card.getBoundingClientRect();
        const x = latestEvent.clientX - rect.left;
        const y = latestEvent.clientY - rect.top;
        card.style.setProperty('--mouse-x', `${Math.round(x)}px`);
        card.style.setProperty('--mouse-y', `${Math.round(y)}px`);
      }
      rafId = null;
    };

    const handleMouseMove = (e: MouseEvent) => {
      latestEvent = e;
      if (!rafId) {
        rafId = requestAnimationFrame(updateSpotlights);
      }
    };

    window.addEventListener('mousemove', handleMouseMove, { passive: true });
    return () => {
      window.removeEventListener('mousemove', handleMouseMove);
      if (rafId) cancelAnimationFrame(rafId);
    };
  }, []);

  // 2. Click Particle Burst (Musical Notes & Stardust)
  useEffect(() => {
    if (typeof window === 'undefined') return;

    const colors = THEME_COLORS[activeTheme] || THEME_COLORS.Midnight;

    const handleClick = (e: MouseEvent) => {
      // Don't burst on input typing
      const tag = (e.target as HTMLElement)?.tagName?.toLowerCase();
      if (tag === 'input' || tag === 'textarea' || tag === 'select') return;

      const count = 5 + Math.floor(Math.random() * 3);
      const now = performance.now();

      for (let i = 0; i < count; i++) {
        const angle = (Math.PI * 2 * i) / count + (Math.random() - 0.5) * 0.7;
        const speed = 1.2 + Math.random() * 2.4;
        const symbol = MUSICAL_SYMBOLS[Math.floor(Math.random() * MUSICAL_SYMBOLS.length)];
        const color = colors[Math.floor(Math.random() * colors.length)];

        particlesRef.current.push({
          x: e.clientX,
          y: e.clientY,
          vx: Math.cos(angle) * speed,
          vy: Math.sin(angle) * speed - 1.2, // slight upward float
          symbol,
          size: symbol === '•' ? 4 : 11 + Math.random() * 5,
          color,
          alpha: 1.0,
          rotation: (Math.random() - 0.5) * 0.4,
          rotSpeed: (Math.random() - 0.5) * 0.08,
          birth: now,
          life: 650 + Math.random() * 300,
        });
      }

      if (!animFrameRef.current) {
        animFrameRef.current = requestAnimationFrame(renderParticles);
      }
    };

    window.addEventListener('click', handleClick, { passive: true });
    return () => window.removeEventListener('click', handleClick);
  }, [activeTheme]);

  // Particle Canvas Render Loop
  const renderParticles = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const now = performance.now();
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    const remaining: Particle[] = [];

    for (const p of particlesRef.current) {
      const age = now - p.birth;
      if (age < p.life) {
        remaining.push(p);
        const progress = age / p.life;
        p.x += p.vx;
        p.y += p.vy;
        p.vy += 0.04; // Gentle gravity
        p.rotation += p.rotSpeed;
        p.alpha = Math.max(0, 1 - progress);

        ctx.save();
        ctx.translate(p.x, p.y);
        ctx.rotate(p.rotation);
        ctx.globalAlpha = p.alpha;
        ctx.fillStyle = p.color;

        if (p.symbol === '•') {
          ctx.beginPath();
          ctx.arc(0, 0, p.size / 2, 0, Math.PI * 2);
          ctx.fill();
        } else {
          ctx.font = `bold ${Math.round(p.size)}px "Space Grotesk", sans-serif`;
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          ctx.fillText(p.symbol, 0, 0);
        }
        ctx.restore();
      }
    }

    particlesRef.current = remaining;

    if (remaining.length > 0) {
      animFrameRef.current = requestAnimationFrame(renderParticles);
    } else {
      animFrameRef.current = null;
    }
  }, []);

  // Resize canvas to full viewport
  useEffect(() => {
    const handleResize = () => {
      if (canvasRef.current) {
        canvasRef.current.width = window.innerWidth;
        canvasRef.current.height = window.innerHeight;
      }
    };
    handleResize();
    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, []);

  return (
    <>
      {/* Global Interactive Stardust Particle Canvas */}
      <canvas
        ref={canvasRef}
        className="experience-particle-canvas"
        aria-hidden="true"
      />
    </>
  );
};

export default AudioVisualExperience;

