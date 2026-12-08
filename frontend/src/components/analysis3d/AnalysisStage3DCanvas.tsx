import { ContactShadows, Environment, Lightformer, OrbitControls } from '@react-three/drei';
import { Canvas, useFrame } from '@react-three/fiber';
import { Suspense, useMemo, useRef, useState } from 'react';
import * as THREE from 'three';
import type { AnalysisStage, RiskLevel } from '../../types/analysis';
import { ErrorBoundary } from '../ErrorBoundary';

const STAGE_COLORS: Record<AnalysisStage, { primary: string; secondary: string }> = {
  url_check: { primary: '#19b3a2', secondary: '#38bdf8' },
  page_fetch: { primary: '#38bdf8', secondary: '#2f55f0' },
  content_inspection: { primary: '#2dd4bf', secondary: '#f0a21a' },
  scoring: { primary: '#f0a21a', secondary: '#19b3a2' },
};

const RISK_COLORS: Record<RiskLevel, { primary: string; secondary: string }> = {
  low: { primary: '#23a26a', secondary: '#19b3a2' },
  suspicious: { primary: '#f0a21a', secondary: '#fbbf24' },
  high: { primary: '#ee6352', secondary: '#f43f5e' },
};

function PipelineCoreMesh({ stage, completed }: { stage: AnalysisStage; completed?: boolean }) {
  const rootRef = useRef<THREE.Group>(null);
  const ring1Ref = useRef<THREE.Mesh>(null);
  const ring2Ref = useRef<THREE.Mesh>(null);
  const ring3Ref = useRef<THREE.Mesh>(null);
  const coreRef = useRef<THREE.Mesh>(null);
  const scanBeamRef = useRef<THREE.Mesh>(null);
  const nodesRef = useRef<THREE.Group>(null);

  const colors = completed
    ? { primary: '#23a26a', secondary: '#19b3a2' }
    : STAGE_COLORS[stage];

  const nodeAngles = useMemo(() => Array.from({ length: 14 }, (_, i) => (i / 14) * Math.PI * 2), []);

  useFrame((state, delta) => {
    const t = state.clock.elapsedTime;
    const speedMult = completed ? 0.55 : stage === 'scoring' ? 2 : 1.65;

    if (rootRef.current) {
      rootRef.current.position.y = Math.sin(t * 1.5) * 0.07;
    }
    if (ring1Ref.current) {
      ring1Ref.current.rotation.x += delta * 0.55 * speedMult;
      ring1Ref.current.rotation.y += delta * 0.25 * speedMult;
    }
    if (ring2Ref.current) {
      ring2Ref.current.rotation.y -= delta * 0.65 * speedMult;
      ring2Ref.current.rotation.z += delta * 0.3 * speedMult;
    }
    if (ring3Ref.current) {
      ring3Ref.current.rotation.z -= delta * 0.72 * speedMult;
      ring3Ref.current.rotation.x += delta * 0.22 * speedMult;
    }
    if (coreRef.current) {
      coreRef.current.rotation.y += delta * 0.6;
      const pulse = 1 + Math.sin(t * 2.8) * 0.05;
      coreRef.current.scale.setScalar(pulse);
    }
    if (scanBeamRef.current) {
      scanBeamRef.current.position.y = Math.sin(t * 2.4) * 0.55;
    }
    if (nodesRef.current) {
      nodesRef.current.rotation.y -= delta * 0.45 * speedMult;
    }
  });

  return (
    <group ref={rootRef}>
      {/* Central Crystal Core */}
      <mesh ref={coreRef}>
        <octahedronGeometry args={[0.62, 0]} />
        <meshPhysicalMaterial
          color={colors.primary}
          emissive={colors.primary}
          emissiveIntensity={completed ? 1.1 : 0.85}
          metalness={0.35}
          roughness={0.08}
          transmission={0.45}
          thickness={1.0}
          ior={1.55}
          clearcoat={1}
        />
      </mesh>

      {/* Inner protective wireframe */}
      <mesh>
        <icosahedronGeometry args={[0.88, 0]} />
        <meshStandardMaterial color={colors.secondary} emissive={colors.secondary} emissiveIntensity={0.6} wireframe />
      </mesh>

      {/* Stage 2 (page_fetch) floating scanner plane & sweeping laser */}
      {stage === 'page_fetch' && !completed && (
        <group position={[0, 0, 0.95]}>
          <mesh>
            <boxGeometry args={[1.35, 0.95, 0.03]} />
            <meshPhysicalMaterial color="#0f172a" transmission={0.6} transparent opacity={0.75} roughness={0.1} clearcoat={1} />
          </mesh>
          <mesh ref={scanBeamRef} position={[0, 0, 0.03]}>
            <boxGeometry args={[1.45, 0.045, 0.03]} />
            <meshStandardMaterial color="#ffffff" emissive={colors.primary} emissiveIntensity={2.0} />
          </mesh>
        </group>
      )}

      {/* Tri-axial gimbal rings */}
      <mesh ref={ring1Ref}>
        <torusGeometry args={[1.22, 0.042, 20, 100]} />
        <meshPhysicalMaterial color="#1e293b" metalness={0.9} roughness={0.16} clearcoat={0.9} />
      </mesh>
      <mesh ref={ring2Ref} rotation={[Math.PI / 3, 0.4, 0]}>
        <torusGeometry args={[1.46, 0.032, 20, 100]} />
        <meshStandardMaterial color={colors.primary} emissive={colors.primary} emissiveIntensity={0.85} metalness={0.85} roughness={0.2} />
      </mesh>
      <mesh ref={ring3Ref} rotation={[-Math.PI / 3, -0.35, 0.4]}>
        <torusGeometry args={[1.68, 0.022, 16, 100]} />
        <meshStandardMaterial color={colors.secondary} emissive={colors.secondary} emissiveIntensity={0.7} metalness={0.85} roughness={0.2} />
      </mesh>

      {/* Orbiting data nodes */}
      <group ref={nodesRef}>
        {nodeAngles.map((angle, idx) => (
          <mesh key={idx} position={[Math.cos(angle) * 1.85, Math.sin(angle * 2) * 0.22, Math.sin(angle) * 1.85]}>
            {idx % 2 === 0 ? <boxGeometry args={[0.14, 0.14, 0.14]} /> : <sphereGeometry args={[0.085, 16, 16]} />}
            <meshStandardMaterial
              color="#ffffff"
              emissive={idx % 2 === 0 ? colors.primary : colors.secondary}
              emissiveIntensity={1.4}
            />
          </mesh>
        ))}
      </group>
    </group>
  );
}

function RiskPrismMesh({ level }: { level: RiskLevel }) {
  const rootRef = useRef<THREE.Group>(null);
  const ringRef = useRef<THREE.Mesh>(null);
  const ring2Ref = useRef<THREE.Mesh>(null);
  const colors = RISK_COLORS[level];

  useFrame((state, delta) => {
    const t = state.clock.elapsedTime;
    if (rootRef.current) {
      rootRef.current.position.y = Math.sin(t * 1.4) * 0.06;
      rootRef.current.rotation.y += delta * 0.45;
    }
    if (ringRef.current) {
      ringRef.current.rotation.z += delta * 0.55;
      ringRef.current.rotation.x = 0.6 + Math.sin(t * 0.7) * 0.08;
    }
    if (ring2Ref.current) {
      ring2Ref.current.rotation.z -= delta * 0.4;
      ring2Ref.current.rotation.y = Math.cos(t * 0.6) * 0.12;
    }
  });

  return (
    <group ref={rootRef}>
      <mesh>
        <octahedronGeometry args={[0.78, 0]} />
        <meshPhysicalMaterial
          color={colors.primary}
          emissive={colors.primary}
          emissiveIntensity={0.9}
          metalness={0.32}
          roughness={0.08}
          transmission={0.42}
          thickness={1.1}
          ior={1.58}
          clearcoat={1}
        />
      </mesh>
      <mesh>
        <dodecahedronGeometry args={[1.05, 0]} />
        <meshStandardMaterial color={colors.secondary} emissive={colors.secondary} emissiveIntensity={0.55} wireframe />
      </mesh>
      <mesh ref={ringRef} rotation={[0.6, 0.25, 0]}>
        <torusGeometry args={[1.45, 0.035, 18, 96]} />
        <meshStandardMaterial color={colors.primary} emissive={colors.primary} emissiveIntensity={0.9} metalness={0.85} roughness={0.18} />
      </mesh>
      <mesh ref={ring2Ref} rotation={[-0.65, -0.35, 0]}>
        <torusGeometry args={[1.66, 0.02, 16, 96]} />
        <meshStandardMaterial color="#e2e8f0" emissive={colors.secondary} emissiveIntensity={0.55} metalness={0.9} roughness={0.2} />
      </mesh>
    </group>
  );
}

function StudioLights({ primary, secondary }: { primary: string; secondary: string }) {
  return (
    <>
      <ambientLight intensity={0.55} />
      <directionalLight position={[4, 5, 4]} intensity={1.8} color="#ffffff" />
      <directionalLight position={[-4, -2, -4]} intensity={1.2} color={primary} />
      <pointLight position={[0, 2, 3]} intensity={1.3} color={secondary} distance={10} />
      <Environment resolution={128} frames={1}>
        <Lightformer form="rect" intensity={3} color="#ffffff" scale={[8, 3, 1]} position={[0, 4, -2]} target={[0, 0, 0]} />
        <Lightformer form="rect" intensity={3.2} color={primary} scale={[6, 2, 1]} position={[4, 1, -2]} target={[0, 0, 0]} />
        <Lightformer form="rect" intensity={2.2} color={secondary} scale={[6, 2, 1]} position={[-4, -2, 2]} target={[0, 0, 0]} />
      </Environment>
    </>
  );
}

export function AnalysisStage3DCanvas({ stage, completed }: { stage: AnalysisStage; completed?: boolean }) {
  const [dragging, setDragging] = useState(false);
  const colors = completed ? { primary: '#23a26a', secondary: '#19b3a2' } : STAGE_COLORS[stage];

  return (
    <div className="relative h-64 w-full cursor-grab active:cursor-grabbing sm:h-72 lg:h-full lg:min-h-[340px]" aria-label="3D analiz aşaması görselleştirmesi">
      <ErrorBoundary resetKey={stage} fallback={null}>
        <Canvas dpr={[1, 2]} camera={{ position: [0, 0.15, 5.2], fov: 40 }} gl={{ antialias: true, alpha: true }}>
          <Suspense fallback={null}>
            <StudioLights primary={colors.primary} secondary={colors.secondary} />
            <PipelineCoreMesh stage={stage} completed={completed} />
            <ContactShadows position={[0, -1.95, 0]} opacity={0.42} scale={6} blur={2.4} far={3.5} color="#000000" />
          </Suspense>
          <OrbitControls
            makeDefault
            enableZoom={false}
            enablePan={false}
            enableDamping
            dampingFactor={0.055}
            autoRotate={!dragging}
            autoRotateSpeed={1.25}
            onStart={() => setDragging(true)}
            onEnd={() => setDragging(false)}
          />
        </Canvas>
      </ErrorBoundary>
    </div>
  );
}

export function RiskCore3DCanvas({ level }: { level: RiskLevel }) {
  const [dragging, setDragging] = useState(false);
  const colors = RISK_COLORS[level];

  return (
    <div className="relative h-44 w-full cursor-grab active:cursor-grabbing sm:h-48" aria-label="3D risk değerlendirme kristali">
      <ErrorBoundary resetKey={level} fallback={null}>
        <Canvas dpr={[1, 2]} camera={{ position: [0, 0.1, 4.6], fov: 40 }} gl={{ antialias: true, alpha: true }}>
          <Suspense fallback={null}>
            <StudioLights primary={colors.primary} secondary={colors.secondary} />
            <RiskPrismMesh level={level} />
          </Suspense>
          <OrbitControls
            makeDefault
            enableZoom={false}
            enablePan={false}
            enableDamping
            dampingFactor={0.055}
            autoRotate={!dragging}
            autoRotateSpeed={1.1}
            onStart={() => setDragging(true)}
            onEnd={() => setDragging(false)}
          />
        </Canvas>
      </ErrorBoundary>
    </div>
  );
}
