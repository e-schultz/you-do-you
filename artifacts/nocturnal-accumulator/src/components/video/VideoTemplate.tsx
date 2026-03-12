import { useVideoPlayer } from '@/lib/video/hooks';
import { AccumulatorLayers } from './AccumulatorLayers';

const SCENE_DURATIONS = {
  field: 5000,
  body: 5000,
  drift: 6000,
  wall: 6000,
  gather: 6000,
  resolve: 5000,
  fade: 2000,
};

export default function VideoTemplate() {
  const { currentScene } = useVideoPlayer({
    durations: SCENE_DURATIONS,
    loop: true
  });

  return (
    <div className="w-full h-screen overflow-hidden relative bg-black font-mono">
      <AccumulatorLayers currentScene={currentScene} />
    </div>
  );
}
