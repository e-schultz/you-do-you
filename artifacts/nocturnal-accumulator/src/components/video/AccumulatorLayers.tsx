import { useEffect, useMemo, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';

const PHASE_NAMES = ["FIELD", "BODY", "DRIFT", "WALL", "GATHER", "RESOLVE", "FADE"];

const PALETTES = [
  { bg: "#0a0f0a", primary: "#33ff66", accent: "#66ffaa", fg: "#b0c4b0", hot: "#ff3333", border: "#225533", dim: "#113322" },
  { bg: "#0a0f0a", primary: "#33ff66", accent: "#66ffaa", fg: "#b0c4b0", hot: "#ff3333", border: "#225533", dim: "#113322" },
  { bg: "#120a18", primary: "#cc66ff", accent: "#66ffcc", fg: "#c0b0d0", hot: "#ff3333", border: "#442255", dim: "#221133" },
  { bg: "#1a0f0a", primary: "#ff6633", accent: "#ffaa33", fg: "#d0c0b0", hot: "#ff3333", border: "#552211", dim: "#331100" },
  { bg: "#0f0a1a", primary: "#ff66cc", accent: "#66ccff", fg: "#c0b0d0", hot: "#ff3333", border: "#442255", dim: "#221133" },
  { bg: "#0a0f12", primary: "#33ccff", accent: "#66ffaa", fg: "#b0c0d0", hot: "#ff3333", border: "#113344", dim: "#0a1a22" },
  { bg: "#000000", primary: "#000000", accent: "#000000", fg: "#000000", hot: "#000000", border: "#000000", dim: "#000000" },
];

const PALETTE_TRANSITION = { duration: 2, ease: "easeInOut" as const };

const FEED_MESSAGES = [
  'memory trace recovered', 'context compaction complete',
  'buffer stable', 'drift aligned', 'phase lock acquired',
  'accumulator sync', 'field coherence nominal', 'resonance mapped',
  'thread preserved', 'marker captured', 'outline updated',
  'session persisted', 'heartbeat nominal', 'ctx:: indexed',
  'stack unwound',
];

function seededRandom(seed: number) {
  let s = seed;
  return () => {
    s = (s * 16807 + 0) % 2147483647;
    return s / 2147483647;
  };
}

export function AccumulatorLayers({ currentScene }: { currentScene: number }) {
  const p = PALETTES[currentScene] || PALETTES[PALETTES.length - 1];
  const isWall = currentScene === 3;
  const isFade = currentScene === 6;

  const [beat, setBeat] = useState(false);
  useEffect(() => {
    const interval = setInterval(() => {
      setBeat(b => !b);
    }, 491.8);
    return () => clearInterval(interval);
  }, []);

  const pressureBandTimings = useMemo(() => {
    const rng = seededRandom(42);
    return Array.from({ length: 10 }).map(() => ({
      duration: 0.5 + rng() * 0.8,
    }));
  }, []);

  const pressureBarHeights = useMemo(() => {
    const rng = seededRandom(99);
    return Array.from({ length: 20 }).map(() => ({
      mid: rng() * 24 + 10,
      dur: 0.1 + rng() * 0.2,
    }));
  }, []);

  const feedCardIds = useMemo(() => {
    const rng = seededRandom(77);
    return Array.from({ length: 15 }).map(() =>
      Math.floor(rng() * 0xffffff).toString(16).padStart(6, '0')
    );
  }, []);

  return (
    <motion.div
      className={`relative w-full h-full overflow-hidden ${isWall ? 'jitter' : ''}`}
      animate={{ backgroundColor: p.bg }}
      transition={PALETTE_TRANSITION}
    >
      <FlowFieldParticles currentScene={currentScene} primary={p.primary} />

      <motion.div
        className="absolute inset-0 pointer-events-none"
        initial={{ opacity: 0 }}
        animate={{
          opacity: currentScene >= 1 && !isFade ? (isWall ? 0.35 : 0.15) : 0,
        }}
        transition={{ duration: 3 }}
      >
        <motion.div
          className="w-full h-full"
          animate={{
            backgroundImage: `linear-gradient(to right, ${isWall ? p.hot : p.primary} 1px, transparent 1px), linear-gradient(to bottom, ${isWall ? p.hot : p.primary} 1px, transparent 1px)`,
          }}
          transition={PALETTE_TRANSITION}
          style={{ backgroundSize: '50px 50px' }}
        />
      </motion.div>

      <motion.div
        className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 pointer-events-none flex items-center justify-center"
        initial={{ opacity: 0 }}
        animate={{ opacity: currentScene >= 1 && !isFade ? 1 : 0 }}
        transition={{ duration: 2 }}
      >
        <div className="relative" style={{ width: '18vw', height: '18vw' }}>
          {beat && (
            <motion.div
              className="absolute inset-0 rounded-full beat-pulse-ring pointer-events-none"
              animate={{ borderColor: p.primary }}
              transition={PALETTE_TRANSITION}
            />
          )}
        </div>
      </motion.div>

      <motion.div
        className="absolute inset-0 pointer-events-none mix-blend-screen"
        initial={{ opacity: 0 }}
        animate={{ opacity: currentScene >= 2 && !isFade ? 0.25 : 0 }}
        transition={{ duration: 4 }}
      >
        <motion.div
          className="absolute -top-1/2 -left-1/2 w-[200%] h-[200%]"
          animate={{ rotate: 360 }}
          transition={{ duration: 20, repeat: Infinity, ease: "linear" }}
          style={{
            background: `repeating-radial-gradient(circle at 50% 50%, transparent 0, ${p.accent} 20px, transparent 40px)`
          }}
        />
      </motion.div>

      <motion.div
        className="absolute inset-0 pointer-events-none flex flex-col justify-between"
        initial={{ opacity: 0 }}
        animate={{ opacity: currentScene >= 3 && !isFade ? (isWall ? 0.2 : 0.06) : 0 }}
        transition={{ duration: 1.5 }}
      >
        {pressureBandTimings.map((timing, i) => (
          <motion.div
            key={i}
            className="w-full h-[10vh]"
            animate={{
              backgroundColor: p.hot,
              opacity: [0.1, 0.8, 0.1],
            }}
            transition={{
              backgroundColor: PALETTE_TRANSITION,
              opacity: { duration: timing.duration, repeat: Infinity, ease: "easeInOut" },
            }}
          />
        ))}
      </motion.div>

      <motion.div
        className="absolute inset-0 pointer-events-none"
        initial={{ opacity: 0 }}
        animate={{ opacity: currentScene >= 4 && !isFade ? 0.4 : 0 }}
        transition={{ duration: 2 }}
      >
        <PulseNetwork primary={p.primary} accent={p.accent} />
      </motion.div>

      <div className="absolute inset-0 p-8 pointer-events-none z-10 flex flex-col font-mono text-sm">

        <motion.div
          className="w-full flex flex-col gap-2 mb-6"
          initial={{ opacity: 0, y: -20 }}
          animate={{ opacity: currentScene >= 4 && !isFade ? 1 : 0, y: currentScene >= 4 ? 0 : -20 }}
          transition={{ duration: 1.5 }}
        >
          <motion.div
            className="w-full h-1"
            animate={{ background: `linear-gradient(to right, ${p.primary}, ${p.hot})` }}
            transition={PALETTE_TRANSITION}
          />
          <div className="flex justify-between items-center w-full px-2">
            <motion.span
              className="font-bold tracking-widest"
              animate={{ color: p.primary }}
              transition={PALETTE_TRANSITION}
            >
              NOCTURNAL ACCUMULATOR
            </motion.span>
            <motion.span animate={{ color: p.fg }} transition={PALETTE_TRANSITION}>
              LAYERS: {Math.min(currentScene + 1, 6)}/6
            </motion.span>
          </div>
          <motion.div
            className="w-full h-px"
            animate={{ backgroundColor: p.border }}
            transition={PALETTE_TRANSITION}
          />
        </motion.div>

        <motion.div
          className="absolute bottom-6 left-8 right-8 flex justify-between items-end"
          initial={{ opacity: 0 }}
          animate={{ opacity: !isFade ? 1 : 0 }}
          transition={{ duration: 1 }}
        >
          <div>
            <motion.span className="opacity-50" animate={{ color: p.fg }} transition={PALETTE_TRANSITION}>
              PHASE {Math.min(currentScene, 5)}:
            </motion.span>{' '}
            <motion.span animate={{ color: p.primary }} transition={PALETTE_TRANSITION}>
              {PHASE_NAMES[currentScene] || "..."}
            </motion.span>
          </div>
          <div className="flex gap-1">
            {Array.from({ length: 6 }).map((_, i) => (
              <motion.div
                key={i}
                className="w-8 h-1"
                animate={{
                  backgroundColor: i <= currentScene ? p.primary : p.dim,
                  opacity: i === currentScene ? (beat ? 1 : 0.5) : 1,
                }}
                transition={{ backgroundColor: PALETTE_TRANSITION }}
              />
            ))}
          </div>
        </motion.div>

        <div className="flex-1 relative w-full h-full">

          <motion.div
            className="absolute bottom-16 left-0 border p-3 backdrop-blur-sm bg-black/20"
            style={{ width: '15vw' }}
            initial={{ opacity: 0, x: -20 }}
            animate={{
              opacity: currentScene >= 1 && !isFade ? 1 : 0,
              x: currentScene >= 1 ? 0 : -20,
              borderColor: p.border,
              color: p.fg,
            }}
            transition={{ duration: 1, borderColor: PALETTE_TRANSITION, color: PALETTE_TRANSITION }}
          >
            <motion.div
              className="mb-2 font-bold"
              animate={{ color: p.primary }}
              transition={PALETTE_TRANSITION}
            >
              ┌ KICK ────────┐
            </motion.div>
            <div className="flex items-center gap-2">
              <span className="opacity-70">punch:</span>
              <motion.div
                className="h-2 flex-1"
                animate={{ backgroundColor: p.primary, scaleX: beat ? 1 : 0.3 }}
                transition={{ scaleX: { duration: 0.2 }, backgroundColor: PALETTE_TRANSITION }}
                style={{ transformOrigin: 'left' }}
              />
            </div>
            <div className="mt-2 text-xs opacity-50">└──────────────┘</div>
          </motion.div>

          <motion.div
            className="absolute top-0 left-0 border p-3 backdrop-blur-sm bg-black/20"
            style={{ width: '20vw' }}
            initial={{ opacity: 0, x: -20 }}
            animate={{
              opacity: currentScene >= 2 && !isFade ? 1 : 0,
              x: currentScene >= 2 ? 0 : -20,
              borderColor: p.border,
              color: p.fg,
            }}
            transition={{ duration: 1, borderColor: PALETTE_TRANSITION, color: PALETTE_TRANSITION }}
          >
            <motion.div
              className="mb-2 font-bold"
              animate={{ color: p.accent }}
              transition={PALETTE_TRANSITION}
            >
              ┌ OSCILLATORS ───────┐
            </motion.div>
            <div>sub: 43.65 Hz (F1)</div>
            <div className="opacity-50">drift: Fm {'>'} Db {'>'} Ab {'>'} Eb</div>
          </motion.div>

          <motion.div
            className="absolute top-0 border p-3 backdrop-blur-sm bg-black/20"
            style={{ width: '20vw', left: '22vw' }}
            initial={{ opacity: 0, x: -20 }}
            animate={{
              opacity: currentScene >= 2 && !isFade ? 1 : 0,
              x: currentScene >= 2 ? 0 : -20,
              borderColor: p.border,
              color: p.fg,
            }}
            transition={{ duration: 1, delay: 0.2, borderColor: PALETTE_TRANSITION, color: PALETTE_TRANSITION }}
          >
            <motion.div
              className="mb-2 font-bold"
              animate={{ color: p.accent }}
              transition={PALETTE_TRANSITION}
            >
              ┌ FILTER ────────────┐
            </motion.div>
            <div>cutoff: perlin(0.4)</div>
            <div className="opacity-50">range: 180 {'>'} 1380 Hz</div>
          </motion.div>

          <motion.div
            className="absolute top-1/3 left-1/4 border p-6 backdrop-blur-md bg-black/60 shadow-2xl"
            style={{ width: '35vw' }}
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{
              opacity: currentScene >= 3 && !isFade ? (isWall ? 1 : 0.3) : 0,
              scale: currentScene >= 3 ? 1 : 0.9,
              borderColor: isWall ? p.hot : p.border,
            }}
            transition={{ duration: 0.5, borderColor: PALETTE_TRANSITION }}
          >
            <motion.div
              className="mb-4 text-xl font-bold flex items-center gap-4"
              animate={{ color: p.hot }}
              transition={PALETTE_TRANSITION}
            >
              {isWall && (
                <motion.span animate={{ opacity: [1, 0, 1] }} transition={{ duration: 0.2, repeat: Infinity }}>!</motion.span>
              )}
              SYSTEM PRESSURE
            </motion.div>
            <motion.div animate={{ color: p.accent }} transition={PALETTE_TRANSITION}>
              waveshape: tanh(x * 3.5)
            </motion.div>
            <motion.div
              className="mt-2 text-lg"
              animate={{ color: p.hot }}
              transition={PALETTE_TRANSITION}
            >
              distort: {isWall ? '100%' : '0%'}
            </motion.div>
            <div className="mt-4 flex gap-1">
              {pressureBarHeights.map((bar, i) => (
                <motion.div
                  key={i}
                  className="flex-1"
                  animate={{
                    backgroundColor: p.hot,
                    height: isWall ? [24, bar.mid, 24] : [12, 12, 12],
                  }}
                  transition={{
                    backgroundColor: PALETTE_TRANSITION,
                    height: { duration: bar.dur, repeat: Infinity },
                  }}
                />
              ))}
            </div>
          </motion.div>

          <motion.div
            className="absolute top-24 bottom-32 flex flex-col gap-4 overflow-hidden mask-image-vertical"
            style={{ right: '3vw', width: '22vw' }}
            initial={{ opacity: 0, x: 20 }}
            animate={{
              opacity: currentScene >= 5 && !isFade ? 1 : 0,
              x: currentScene >= 5 ? 0 : 20,
            }}
            transition={{ duration: 2 }}
          >
            <motion.div
              animate={{ y: [0, -1000] }}
              transition={{ duration: 30, ease: "linear", repeat: Infinity }}
              className="flex flex-col gap-4"
            >
              {feedCardIds.map((id, i) => (
                <motion.div
                  key={i}
                  className="p-3 border backdrop-blur-sm bg-black/10"
                  animate={{ borderColor: p.dim, color: p.fg }}
                  transition={PALETTE_TRANSITION}
                >
                  <div className="text-xs opacity-50 mb-1">id: {id}</div>
                  <motion.div
                    animate={{ color: i % 2 === 0 ? p.primary : p.accent }}
                    transition={PALETTE_TRANSITION}
                  >
                    {FEED_MESSAGES[i % FEED_MESSAGES.length]}
                  </motion.div>
                </motion.div>
              ))}
            </motion.div>
          </motion.div>

          <motion.div
            className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 pointer-events-none"
            initial={{ opacity: 0 }}
            animate={{ opacity: currentScene >= 5 && !isFade ? 0.6 : 0 }}
            transition={{ duration: 2 }}
          >
            {Array.from({ length: 4 }).map((_, i) => (
              <motion.div
                key={i}
                className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 rounded-full border border-dashed"
                animate={{
                  borderColor: p.primary,
                  rotate: i % 2 === 0 ? 360 : -360,
                  scale: [1, 1.05, 1],
                }}
                style={{ width: (7 + i * 10.5) + 'vw', height: (7 + i * 10.5) + 'vw' }}
                transition={{
                  borderColor: PALETTE_TRANSITION,
                  rotate: { duration: 20 + i * 10, repeat: Infinity, ease: "linear" },
                  scale: { duration: 4 + i, repeat: Infinity, ease: "easeInOut" },
                }}
              />
            ))}
          </motion.div>

        </div>
      </div>

      <div className="absolute inset-0 scanlines z-50 opacity-20" />

      <motion.div
        className="absolute inset-0 bg-white pointer-events-none z-40 mix-blend-overlay"
        animate={{ opacity: beat && currentScene >= 1 && !isFade ? 0.05 : 0 }}
        transition={{ duration: 0.1 }}
      />
    </motion.div>
  );
}

function FlowFieldParticles({ currentScene, primary }: { currentScene: number, primary: string }) {
  const particles = useMemo(() => {
    const rng = seededRandom(123);
    return Array.from({ length: 80 }).map((_, i) => ({
      id: i,
      x: rng() * 100,
      y: rng() * 100,
      size: rng() * 2 + 1,
      duration: rng() * 10 + 10,
      delay: rng() * -20,
      dx1: rng() * 100 - 50,
      dx2: rng() * 200 - 100,
      dy1: rng() * 100 - 50,
      dy2: rng() * 200 - 100,
    }));
  }, []);

  return (
    <motion.div
      className="absolute inset-0 pointer-events-none"
      animate={{ opacity: currentScene === 6 ? 0 : 0.6 }}
      transition={{ duration: 2 }}
    >
      {particles.map(pt => (
        <motion.div
          key={pt.id}
          className="absolute rounded-full"
          style={{
            left: `${pt.x}vw`,
            top: `${pt.y}vh`,
            width: pt.size,
            height: pt.size,
          }}
          animate={{
            backgroundColor: primary,
            boxShadow: `0 0 ${pt.size * 2}px ${primary}`,
            x: [0, pt.dx1, pt.dx2],
            y: [0, pt.dy1, pt.dy2],
            opacity: [0, 0.8, 0],
          }}
          transition={{
            x: { duration: pt.duration, delay: pt.delay, repeat: Infinity, ease: "linear" },
            y: { duration: pt.duration, delay: pt.delay, repeat: Infinity, ease: "linear" },
            opacity: { duration: pt.duration, delay: pt.delay, repeat: Infinity, ease: "linear" },
            backgroundColor: PALETTE_TRANSITION,
            boxShadow: PALETTE_TRANSITION,
          }}
        />
      ))}
    </motion.div>
  );
}

function PulseNetwork({ primary, accent }: { primary: string, accent: string }) {
  const { nodes, lineTimings, nodeTimings } = useMemo(() => {
    const rng = seededRandom(456);
    const n = Array.from({ length: 15 }).map((_, i) => ({
      id: i,
      x: 10 + rng() * 80,
      y: 10 + rng() * 80,
    }));
    const lt: { duration: number; delay: number }[] = [];
    for (let i = 0; i < n.length; i++) {
      for (let j = 0; j < Math.min(3, n.length - i - 1); j++) {
        lt.push({ duration: 3 + rng() * 4, delay: rng() * 2 });
      }
    }
    const nt = n.map(() => ({ duration: 1 + rng() }));
    return { nodes: n, lineTimings: lt, nodeTimings: nt };
  }, []);

  let lineIdx = 0;

  return (
    <div className="w-full h-full relative">
      <svg className="absolute inset-0 w-full h-full">
        {nodes.map((n1, i) =>
          nodes.slice(i + 1, i + 4).map((n2, j) => {
            const timing = lineTimings[lineIdx++];
            return (
              <motion.line
                key={`${i}-${j}`}
                x1={`${n1.x}%`} y1={`${n1.y}%`}
                x2={`${n2.x}%`} y2={`${n2.y}%`}
                stroke={accent}
                strokeWidth="1"
                initial={{ opacity: 0, pathLength: 0 }}
                animate={{ opacity: 0.2, pathLength: [0, 1, 0] }}
                transition={{ duration: timing?.duration ?? 4, repeat: Infinity, ease: "linear", delay: timing?.delay ?? 0 }}
              />
            );
          })
        )}
      </svg>
      {nodes.map((n, i) => (
        <motion.div
          key={n.id}
          className="absolute w-2 h-2 rounded-full -translate-x-1/2 -translate-y-1/2"
          style={{ left: `${n.x}%`, top: `${n.y}%` }}
          animate={{ backgroundColor: primary, scale: [1, 1.5, 1], opacity: [0.5, 1, 0.5] }}
          transition={{
            backgroundColor: PALETTE_TRANSITION,
            scale: { duration: nodeTimings[i].duration, repeat: Infinity },
            opacity: { duration: nodeTimings[i].duration, repeat: Infinity },
          }}
        />
      ))}
    </div>
  );
}
