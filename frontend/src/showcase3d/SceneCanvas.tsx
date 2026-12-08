import { ContactShadows, Environment, Lightformer, OrbitControls } from '@react-three/drei';
import { Canvas } from '@react-three/fiber';
import { Suspense, useState } from 'react';
import { ErrorBoundary } from '../components/ErrorBoundary';
import { AmbientDecorations } from './models/AmbientDecorations';
import { HeroModels } from './models/HeroModels';
import type { SlideId, SlideModeOption } from './slidesData';

interface SceneCanvasProps {
  slideId: SlideId;
  mode: SlideModeOption;
}

function StudioEnvironment({ accentHex, secondaryHex }: { accentHex: string; secondaryHex: string }) {
  return (
    <Environment resolution={256} frames={1}>
      <group rotation={[-Math.PI / 3, 0, 1]}>
        {/* Main overhead softbox */}
        <Lightformer
          form="rect"
          intensity={3.2}
          color="#ffffff"
          scale={[10, 4, 1]}
          position={[0, 5, -2]}
          target={[0, 0, 0]}
        />
        {/* Warm studio key fill */}
        <Lightformer
          form="circle"
          intensity={2.4}
          color="#fff4e6"
          scale={[5, 5, 1]}
          position={[-5, 2, 4]}
          target={[0, 0, 0]}
        />
        {/* Accent color rim strip */}
        <Lightformer
          form="rect"
          intensity={3.5}
          color={accentHex}
          scale={[8, 2, 1]}
          position={[5, 1.5, -3]}
          target={[0, 0, 0]}
        />
        {/* Secondary color lower bounce */}
        <Lightformer
          form="rect"
          intensity={2.2}
          color={secondaryHex}
          scale={[8, 2.5, 1]}
          position={[0, -4, 3]}
          target={[0, 0, 0]}
        />
      </group>
    </Environment>
  );
}

function WebGLFallback({ accentHex }: { accentHex: string }) {
  return (
    <div className="flex h-full w-full items-center justify-center">
      <div
        className="size-48 rounded-full opacity-40 blur-3xl"
        style={{ background: accentHex }}
        aria-hidden
      />
    </div>
  );
}

export function SceneCanvas({ slideId, mode }: SceneCanvasProps) {
  const [dragging, setDragging] = useState(false);

  return (
    <div
      className="relative h-full w-full cursor-grab active:cursor-grabbing"
      aria-label="360 derece etkileşimli 3D sahne"
    >
      <ErrorBoundary resetKey={slideId} fallback={<WebGLFallback accentHex={mode.accentHex} />}>
        <Canvas
          dpr={[1, 2]}
          camera={{ position: [0, 0.2, 6.6], fov: 41 }}
          gl={{ antialias: true, alpha: true, powerPreference: 'high-performance' }}
        >
          <ambientLight intensity={0.35} />
          <directionalLight position={[5, 6, 5]} intensity={1.8} color="#ffffff" />
          <directionalLight position={[-5, -2, -4]} intensity={1.15} color={mode.accentHex} />
          <pointLight position={[0, 2.5, 3.2]} intensity={1.4} color={mode.secondaryHex} distance={12} />
          <pointLight position={[0, -2.5, -3]} intensity={0.9} color={mode.accentHex} distance={10} />

          <Suspense fallback={null}>
            <StudioEnvironment accentHex={mode.accentHex} secondaryHex={mode.secondaryHex} />

            <group position={[0.14, 0.08, 0]}>
              <HeroModels slideId={slideId} mode={mode} />
            </group>

            <AmbientDecorations accentHex={mode.accentHex} secondaryHex={mode.secondaryHex} />

            <ContactShadows
              position={[0, -2.05, 0]}
              opacity={0.48}
              scale={8.5}
              blur={2.4}
              far={4}
              color="#000000"
            />
          </Suspense>

          <OrbitControls
            makeDefault
            enableZoom={false}
            enablePan={false}
            enableDamping
            dampingFactor={0.055}
            rotateSpeed={0.85}
            minPolarAngle={0.18}
            maxPolarAngle={Math.PI - 0.18}
            autoRotate={!dragging}
            autoRotateSpeed={1.15}
            onStart={() => setDragging(true)}
            onEnd={() => setDragging(false)}
          />
        </Canvas>
      </ErrorBoundary>
    </div>
  );
}
