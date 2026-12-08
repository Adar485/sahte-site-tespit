import { Float, Sparkles } from '@react-three/drei';
import { useFrame } from '@react-three/fiber';
import { useRef } from 'react';
import * as THREE from 'three';

interface AmbientDecorationsProps {
  accentHex: string;
  secondaryHex: string;
}

export function AmbientDecorations({ accentHex, secondaryHex }: AmbientDecorationsProps) {
  const parallaxRef = useRef<THREE.Group>(null);

  useFrame((state, delta) => {
    if (!parallaxRef.current) return;
    const targetX = -state.pointer.x * 0.28;
    const targetY = -state.pointer.y * 0.18;
    parallaxRef.current.position.x = THREE.MathUtils.damp(parallaxRef.current.position.x, targetX, 3.5, delta);
    parallaxRef.current.position.y = THREE.MathUtils.damp(parallaxRef.current.position.y, targetY, 3.5, delta);
  });

  return (
    <group ref={parallaxRef}>
      {/* Top-right woven metallic torus knot (echoes luxury studio rings) */}
      <Float speed={1.4} rotationIntensity={0.45} floatIntensity={0.55}>
        <mesh position={[3.35, 1.55, -1.35]} rotation={[0.4, 0.7, 0.2]}>
          <torusKnotGeometry args={[0.42, 0.11, 140, 24, 2, 3]} />
          <meshPhysicalMaterial
            color="#d4af37"
            metalness={0.94}
            roughness={0.18}
            clearcoat={0.85}
          />
        </mesh>
      </Float>

      {/* Bottom-left brushed titanium/silver torus knot */}
      <Float speed={1.2} rotationIntensity={0.35} floatIntensity={0.5}>
        <mesh position={[-3.4, -1.45, -1.1]} rotation={[-0.3, 0.5, 0.4]}>
          <torusKnotGeometry args={[0.38, 0.095, 128, 22, 3, 2]} />
          <meshPhysicalMaterial
            color="#94a3b8"
            metalness={0.92}
            roughness={0.22}
            clearcoat={0.9}
          />
        </mesh>
      </Float>

      {/* Top-left translucent glass prism */}
      <Float speed={1.6} rotationIntensity={0.6} floatIntensity={0.65}>
        <mesh position={[-3.25, 1.68, -1.8]} rotation={[0.5, 0.3, 0.7]}>
          <octahedronGeometry args={[0.46, 0]} />
          <meshPhysicalMaterial
            color={accentHex}
            emissive={accentHex}
            emissiveIntensity={0.28}
            transmission={0.72}
            ior={1.52}
            thickness={0.9}
            roughness={0.08}
            clearcoat={1}
          />
        </mesh>
      </Float>

      {/* Bottom-right sculpted dark ring & glowing crystal core */}
      <Float speed={1.5} rotationIntensity={0.5} floatIntensity={0.6}>
        <group position={[3.45, -1.5, -1.4]} rotation={[0.8, -0.4, 0.3]}>
          <mesh>
            <torusGeometry args={[0.44, 0.12, 24, 80]} />
            <meshPhysicalMaterial
              color="#0f172a"
              metalness={0.85}
              roughness={0.22}
              clearcoat={0.9}
            />
          </mesh>
          <mesh>
            <icosahedronGeometry args={[0.2, 0]} />
            <meshStandardMaterial
              color={secondaryHex}
              emissive={secondaryHex}
              emissiveIntensity={1.1}
              metalness={0.4}
              roughness={0.15}
            />
          </mesh>
        </group>
      </Float>

      {/* Distant mid-left chamfered dark capsule */}
      <Float speed={1.1} rotationIntensity={0.4} floatIntensity={0.4}>
        <mesh position={[-4.2, 0.1, -2.5]} rotation={[0.3, 0.9, 0.5]}>
          <dodecahedronGeometry args={[0.34, 0]} />
          <meshPhysicalMaterial
            color="#1e293b"
            metalness={0.88}
            roughness={0.24}
            clearcoat={0.85}
          />
        </mesh>
      </Float>

      {/* Subtle floating studio dust particles */}
      <Sparkles
        count={48}
        scale={[10, 6, 6]}
        size={1.8}
        speed={0.28}
        opacity={0.45}
        color={accentHex}
      />
    </group>
  );
}
