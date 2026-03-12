import { useEffect, useRef, useMemo } from 'react';
import { noise2D } from './perlin';

interface FlowFieldProps {
  color: string;
  opacity: number;
  particleCount?: number;
  noiseScale?: number;
  speed?: number;
}

interface Particle {
  x: number;
  y: number;
  prevX: number;
  prevY: number;
  life: number;
  maxLife: number;
}

function seededRandom(seed: number) {
  let s = seed;
  return () => {
    s = (s * 16807 + 0) % 2147483647;
    return s / 2147483647;
  };
}

function hexToRgb(hex: string): [number, number, number] {
  const v = parseInt(hex.replace('#', ''), 16);
  return [(v >> 16) & 255, (v >> 8) & 255, v & 255];
}

export function FlowField({
  color,
  opacity,
  particleCount = 150,
  noiseScale = 0.003,
  speed = 1.2,
}: FlowFieldProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const particlesRef = useRef<Particle[]>([]);
  const timeRef = useRef(0);
  const animFrameRef = useRef(0);
  const colorRef = useRef(color);
  const opacityRef = useRef(opacity);

  colorRef.current = color;
  opacityRef.current = opacity;

  const initialPositions = useMemo(() => {
    const rng = seededRandom(2026);
    return Array.from({ length: particleCount }).map(() => ({
      x: rng(),
      y: rng(),
      maxLife: 60 + Math.floor(rng() * 180),
      startLife: Math.floor(rng() * 120),
    }));
  }, [particleCount]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const resize = () => {
      canvas.width = canvas.offsetWidth;
      canvas.height = canvas.offsetHeight;
    };
    resize();
    window.addEventListener('resize', resize);

    const rng = seededRandom(2026);
    particlesRef.current = initialPositions.map((init) => ({
      x: init.x * canvas.width,
      y: init.y * canvas.height,
      prevX: init.x * canvas.width,
      prevY: init.y * canvas.height,
      life: init.startLife,
      maxLife: init.maxLife,
    }));

    const resetParticle = (p: Particle) => {
      p.x = rng() * canvas.width;
      p.y = rng() * canvas.height;
      p.prevX = p.x;
      p.prevY = p.y;
      p.life = 0;
      p.maxLife = 60 + Math.floor(rng() * 180);
    };

    const render = () => {
      const w = canvas.width;
      const h = canvas.height;
      if (w === 0 || h === 0) {
        animFrameRef.current = requestAnimationFrame(render);
        return;
      }

      timeRef.current += 0.008;
      const t = timeRef.current;

      ctx.fillStyle = `rgba(0, 0, 0, 0.06)`;
      ctx.fillRect(0, 0, w, h);

      const [r, g, b] = hexToRgb(colorRef.current);
      const op = opacityRef.current;

      for (const p of particlesRef.current) {
        p.life++;
        if (p.life > p.maxLife || p.x < 0 || p.x > w || p.y < 0 || p.y > h) {
          resetParticle(p);
          continue;
        }

        const angle = noise2D(p.x * noiseScale, p.y * noiseScale + t) * Math.PI * 4;
        p.prevX = p.x;
        p.prevY = p.y;
        p.x += Math.cos(angle) * speed;
        p.y += Math.sin(angle) * speed;

        const lifeFrac = p.life / p.maxLife;
        const alpha = Math.sin(lifeFrac * Math.PI) * op;

        if (alpha > 0.01) {
          ctx.strokeStyle = `rgba(${r}, ${g}, ${b}, ${alpha})`;
          ctx.lineWidth = 1;
          ctx.beginPath();
          ctx.moveTo(p.prevX, p.prevY);
          ctx.lineTo(p.x, p.y);
          ctx.stroke();
        }
      }

      animFrameRef.current = requestAnimationFrame(render);
    };

    animFrameRef.current = requestAnimationFrame(render);

    return () => {
      cancelAnimationFrame(animFrameRef.current);
      window.removeEventListener('resize', resize);
    };
  }, [initialPositions, noiseScale, speed]);

  return (
    <canvas
      ref={canvasRef}
      className="absolute inset-0 w-full h-full pointer-events-none"
    />
  );
}
