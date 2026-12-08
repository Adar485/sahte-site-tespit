import { Environment, Float, Lightformer, Sparkles } from '@react-three/drei';
import { Canvas, useFrame } from '@react-three/fiber';
import { Suspense, useRef } from 'react';
import * as THREE from 'three';
import { ErrorBoundary } from '../ErrorBoundary';

function AmbientShapes() {
  const groupRef = useRef<THREE.Group>(null);
  const itemsRef = useRef<Array<THREE.Mesh | null>>([]);

  useFrame((state, delta) => {
    if (groupRef.current) {
      const tx = -state.pointer.x * 0.35;
      const ty = -state.pointer.y * 0.24;
      groupRef.current.position.x = THREE.MathUtils.damp(groupRef.current.position.x, tx, 4.2, delta);
      groupRef.current.position.y = THREE.MathUtils.damp(groupRef.current.position.y, ty, 4.2, delta);
    }
    itemsRef.current.forEach((mesh, idx) => {
      if (!mesh) return;
      const dir = idx % 2 === 0 ? 1 : -1;
      mesh.rotation.x += delta * (0.62 + (idx % 3) * 0.2) * dir;
      mesh.rotation.y += delta * (0.8 + (idx % 4) * 0.18) * dir;
    });
  });

  const setMesh = (idx: number) => (el: THREE.Mesh | null) => {
    itemsRef.current[idx] = el;
  };

  return (
    <group ref={groupRef}>
      <Float speed={3.3} rotationIntensity={0.75} floatIntensity={0.7}>
        <mesh ref={setMesh(0)} position={[4.1, 1.85, -2.2]}>
          <torusKnotGeometry args={[0.52, 0.12, 128, 20, 2, 3]} />
          <meshPhysicalMaterial color="#2dd4bf" emissive="#19b3a2" emissiveIntensity={0.25} metalness={0.85} roughness={0.18} clearcoat={0.95} transparent opacity={0.55} />
        </mesh>
      </Float>

      <Float speed={3.1} rotationIntensity={0.7} floatIntensity={0.65}>
        <mesh ref={setMesh(1)} position={[-4.2, -1.55, -2.0]}>
          <torusGeometry args={[0.68, 0.13, 24, 90]} />
          <meshPhysicalMaterial color="#38bdf8" emissive="#2f55f0" emissiveIntensity={0.28} metalness={0.88} roughness={0.2} clearcoat={0.9} transparent opacity={0.5} />
        </mesh>
      </Float>

      <Float speed={3.5} rotationIntensity={0.85} floatIntensity={0.75}>
        <mesh ref={setMesh(2)} position={[-3.7, 1.9, -2.6]}>
          <octahedronGeometry args={[0.54, 0]} />
          <meshPhysicalMaterial color="#38bdf8" emissive="#19b3a2" emissiveIntensity={0.35} transmission={0.55} ior={1.48} thickness={0.7} roughness={0.08} transparent opacity={0.6} />
        </mesh>
      </Float>

      <Float speed={3.2} rotationIntensity={0.8} floatIntensity={0.65}>
        <mesh ref={setMesh(3)} position={[4.2, -1.8, -2.5]}>
          <icosahedronGeometry args={[0.5, 0]} />
          <meshStandardMaterial color="#38bdf8" emissive="#19b3a2" emissiveIntensity={0.45} wireframe transparent opacity={0.55} />
        </mesh>
      </Float>

      <Float speed={3.7} rotationIntensity={0.9} floatIntensity={0.75}>
        <mesh ref={setMesh(4)} position={[0.2, 2.55, -3.2]}>
          <torusKnotGeometry args={[0.36, 0.085, 110, 18, 3, 2]} />
          <meshPhysicalMaterial color="#f0a21a" emissive="#f0a21a" emissiveIntensity={0.2} metalness={0.92} roughness={0.16} clearcoat={0.9} transparent opacity={0.48} />
        </mesh>
      </Float>

      <Float speed={3.4} rotationIntensity={0.85} floatIntensity={0.7}>
        <mesh ref={setMesh(5)} position={[-2.2, -2.3, -2.8]}>
          <dodecahedronGeometry args={[0.38, 0]} />
          <meshPhysicalMaterial color="#19b3a2" emissive="#2dd4bf" emissiveIntensity={0.3} metalness={0.8} roughness={0.18} clearcoat={0.9} transparent opacity={0.5} />
        </mesh>
      </Float>

      <Float speed={3.6} rotationIntensity={0.9} floatIntensity={0.7}>
        <mesh ref={setMesh(6)} position={[2.3, -2.2, -3.1]}>
          <boxGeometry args={[0.42, 0.42, 0.42]} />
          <meshPhysicalMaterial color="#60a5fa" emissive="#38bdf8" emissiveIntensity={0.32} metalness={0.78} roughness={0.16} clearcoat={1} transparent opacity={0.48} />
        </mesh>
      </Float>

      <Float speed={3.3} rotationIntensity={0.75} floatIntensity={0.65}>
        <mesh ref={setMesh(7)} position={[-4.8, 0.2, -3.0]}>
          <torusGeometry args={[0.45, 0.09, 20, 72]} />
          <meshPhysicalMaterial color="#2dd4bf" emissive="#19b3a2" emissiveIntensity={0.3} metalness={0.88} roughness={0.18} transparent opacity={0.46} />
        </mesh>
      </Float>

      <Float speed={3.4} rotationIntensity={0.8} floatIntensity={0.7}>
        <mesh ref={setMesh(8)} position={[4.85, 0.15, -2.9]}>
          <octahedronGeometry args={[0.4, 0]} />
          <meshPhysicalMaterial color="#93c5fd" emissive="#38bdf8" emissiveIntensity={0.35} metalness={0.75} roughness={0.15} clearcoat={1} transparent opacity={0.5} />
        </mesh>
      </Float>

      <Float speed={3.6} rotationIntensity={0.85} floatIntensity={0.75}>
        <mesh ref={setMesh(9)} position={[0.8, 2.75, -3.5]}>
          <icosahedronGeometry args={[0.3, 0]} />
          <meshStandardMaterial color="#93c5fd" emissive="#38bdf8" emissiveIntensity={0.45} wireframe transparent opacity={0.6} />
        </mesh>
      </Float>

      <Float speed={3.4} rotationIntensity={0.8} floatIntensity={0.7}>
        <mesh ref={setMesh(10)} position={[-1.4, -2.7, -3.6]}>
          <torusGeometry args={[0.34, 0.08, 18, 60]} />
          <meshPhysicalMaterial color="#2dd4bf" emissive="#19b3a2" emissiveIntensity={0.35} metalness={0.82} roughness={0.18} transparent opacity={0.55} />
        </mesh>
      </Float>

      <Float speed={3.5} rotationIntensity={0.85} floatIntensity={0.7}>
        <mesh ref={setMesh(11)} position={[5.2, 1.35, -3.5]}>
          <dodecahedronGeometry args={[0.32, 0]} />
          <meshPhysicalMaterial color="#60a5fa" emissive="#38bdf8" emissiveIntensity={0.4} metalness={0.8} roughness={0.16} transparent opacity={0.55} />
        </mesh>
      </Float>

      <Float speed={3.2} rotationIntensity={0.8} floatIntensity={0.65}>
        <mesh ref={setMesh(12)} position={[-5.25, -1.1, -3.4]}>
          <octahedronGeometry args={[0.32, 0]} />
          <meshPhysicalMaterial color="#38bdf8" emissive="#19b3a2" emissiveIntensity={0.4} transmission={0.45} ior={1.48} thickness={0.5} roughness={0.1} transparent opacity={0.58} />
        </mesh>
      </Float>

      <Float speed={3.7} rotationIntensity={0.9} floatIntensity={0.75}>
        <mesh ref={setMesh(13)} position={[1.1, -2.85, -3.7]}>
          <boxGeometry args={[0.28, 0.28, 0.28]} />
          <meshPhysicalMaterial color="#f0a21a" emissive="#f0a21a" emissiveIntensity={0.3} metalness={0.85} roughness={0.18} transparent opacity={0.55} />
        </mesh>
      </Float>

      <Float speed={3.3} rotationIntensity={0.85} floatIntensity={0.7}>
        <mesh ref={setMesh(14)} position={[-0.8, 2.9, -4]}>
          <torusGeometry args={[0.28, 0.07, 18, 56]} />
          <meshStandardMaterial color="#38bdf8" emissive="#2f55f0" emissiveIntensity={0.45} metalness={0.82} roughness={0.2} transparent opacity={0.55} />
        </mesh>
      </Float>

      <Sparkles count={96} scale={[13, 8, 6]} size={2.1} speed={0.8} opacity={0.55} color="#38bdf8" />
    </group>
  );
}

export function AnalysisBackdrop3D() {
  return (
    <div className="pointer-events-none fixed inset-0 z-0 overflow-hidden" aria-hidden>
      <ErrorBoundary resetKey="analysis-backdrop" fallback={null}>
        <Canvas
          dpr={[1, 1.5]}
          camera={{ position: [0, 0, 6.8], fov: 42 }}
          gl={{ antialias: true, alpha: true, powerPreference: 'low-power' }}
        >
          <ambientLight intensity={0.4} />
          <directionalLight position={[4, 5, 4]} intensity={1.3} color="#ffffff" />
          <directionalLight position={[-4, -3, -3]} intensity={1} color="#19b3a2" />
          <Suspense fallback={null}>
            <Environment resolution={128} frames={1}>
              <Lightformer form="rect" intensity={2.2} color="#ffffff" scale={[10, 4, 1]} position={[0, 5, -2]} target={[0, 0, 0]} />
              <Lightformer form="rect" intensity={2.4} color="#19b3a2" scale={[8, 2, 1]} position={[5, 1, -3]} target={[0, 0, 0]} />
              <Lightformer form="rect" intensity={1.8} color="#2f55f0" scale={[8, 2, 1]} position={[-5, -2, 2]} target={[0, 0, 0]} />
            </Environment>
            <AmbientShapes />
          </Suspense>
        </Canvas>
      </ErrorBoundary>
    </div>
  );
}
