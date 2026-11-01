import React, { useEffect, useRef, useState, useCallback } from 'react';

interface PlayerVisualEffectsProps {
  isPlaying: boolean;
  isPaused: boolean;
  parentElementRef: React.RefObject<HTMLElement | null>;
}

interface Wavelet {
  x: number;
  y: number;
  birth: number;
}

export const PlayerVisualEffects: React.FC<PlayerVisualEffectsProps> = ({
  isPlaying,
  isPaused,
  parentElementRef,
}) => {
  // Cursor nudge offset
  const [nudge, setNudge] = useState<{ x: number; y: number }>({ x: 0, y: 0 });
  const [isHovered, setIsHovered] = useState(false);

  // Canvas ref for soundwave trail
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const waveletsRef = useRef<Wavelet[]>([]);
  const animFrameIdRef = useRef<number | null>(null);
  const lastMousePosRef = useRef<{ x: number; y: number } | null>(null);

  // Check touch & reduced-motion capabilities
  const isTouchDevice = useRef(false);
  const prefersReducedMotion = useRef(false);

  useEffect(() => {
    if (typeof window !== 'undefined') {
      isTouchDevice.current =
        'ontouchstart' in window ||
        navigator.maxTouchPoints > 0 ||
        window.matchMedia('(pointer: coarse)').matches;
      prefersReducedMotion.current = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    }
  }, []);

  // Soundwave canvas animation loop
  const renderSoundwaveTrail = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const now = performance.now();
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    const maxLifetime = 420; // ms
    const updatedWavelets: Wavelet[] = [];

    for (const w of waveletsRef.current) {
      const age = now - w.birth;
      if (age < maxLifetime) {
        updatedWavelets.push(w);
        const progress = age / maxLifetime;
        // Fade out as progress increases
        const alpha = (1 - progress) * 0.28;
        const radius = 3 + progress * 14;

        ctx.save();
        ctx.beginPath();
        ctx.arc(w.x, w.y, radius, 0, Math.PI * 2);
        ctx.strokeStyle = `rgba(192, 132, 252, ${alpha})`;
        ctx.lineWidth = 1.2;
        ctx.stroke();

        // Secondary subtle inner ring
        if (progress > 0.15) {
          ctx.beginPath();
          ctx.arc(w.x, w.y, radius * 0.55, 0, Math.PI * 2);
          ctx.strokeStyle = `rgba(168, 85, 247, ${alpha * 0.5})`;
          ctx.lineWidth = 0.8;
          ctx.stroke();
        }
        ctx.restore();
      }
    }

    waveletsRef.current = updatedWavelets;

    // Continue loop only if there are active wavelets
    if (updatedWavelets.length > 0) {
      animFrameIdRef.current = requestAnimationFrame(renderSoundwaveTrail);
    } else {
      animFrameIdRef.current = null;
    }
  }, []);

  // Track cursor movement on parent element
  useEffect(() => {
    const parent = parentElementRef.current;
    if (!parent) return;

    const handleMouseMove = (e: MouseEvent) => {
      if (isTouchDevice.current) return;

      const rect = parent.getBoundingClientRect();
      const clientX = e.clientX - rect.left;
      const clientY = e.clientY - rect.top;

      // Calculate normalized offset from center (-1 to 1)
      const centerX = rect.width / 2;
      const centerY = rect.height / 2;
      const normX = Math.max(-1, Math.min(1, (clientX - centerX) / centerX));
      const normY = Math.max(-1, Math.min(1, (clientY - centerY) / centerY));

      // Limited subtle nudge radius (max ±22px horizontal, ±18px vertical)
      setNudge({ x: Math.round(normX * 22), y: Math.round(normY * 18) });
      setIsHovered(true);

      // Soundwave trail: emit wavelet if moved at least 6px
      if (!prefersReducedMotion.current) {
        const last = lastMousePosRef.current;
        const dist = last ? Math.hypot(clientX - last.x, clientY - last.y) : 10;
        if (dist >= 6) {
          waveletsRef.current.push({ x: clientX, y: clientY, birth: performance.now() });
          lastMousePosRef.current = { x: clientX, y: clientY };
          if (!animFrameIdRef.current) {
            animFrameIdRef.current = requestAnimationFrame(renderSoundwaveTrail);
          }
        }
      }
    };

    const handleMouseLeave = () => {
      setIsHovered(false);
      setNudge({ x: 0, y: 0 });
      lastMousePosRef.current = null;
    };

    parent.addEventListener('mousemove', handleMouseMove, { passive: true });
    parent.addEventListener('mouseleave', handleMouseLeave, { passive: true });

    return () => {
      parent.removeEventListener('mousemove', handleMouseMove);
      parent.removeEventListener('mouseleave', handleMouseLeave);
      if (animFrameIdRef.current) {
        cancelAnimationFrame(animFrameIdRef.current);
      }
    };
  }, [parentElementRef, renderSoundwaveTrail]);

  // Sync canvas dimensions with parent element
  useEffect(() => {
    const parent = parentElementRef.current;
    const canvas = canvasRef.current;
    if (!parent || !canvas) return;

    const updateSize = () => {
      if (canvas && parent) {
        canvas.width = parent.clientWidth;
        canvas.height = parent.clientHeight;
      }
    };

    updateSize();
    const observer = new ResizeObserver(updateSize);
    observer.observe(parent);

    return () => observer.disconnect();
  }, [parentElementRef]);

  const glowStateClass = isPlaying ? 'state-playing' : isPaused ? 'state-paused' : 'state-idle';

  return (
    <>
      {/* 1. Audio-Reactive Background Glow Layer */}
      <div
        className={`audio-reactive-glow ${glowStateClass} ${isHovered ? 'hovered' : ''}`}
        style={{
          transform: `translate3d(${nudge.x}px, ${nudge.y}px, 0)`,
        }}
        aria-hidden="true"
      />

      {/* 2. Cursor Soundwave Trail Canvas */}
      <canvas
        ref={canvasRef}
        className="soundwave-trail-canvas"
        aria-hidden="true"
      />
    </>
  );
};

