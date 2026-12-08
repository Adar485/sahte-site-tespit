import { useFrame } from '@react-three/fiber';
import { useEffect, useMemo, useRef } from 'react';
import * as THREE from 'three';
import type { SlideId, SlideModeOption } from '../slidesData';

interface HeroModelProps {
  slideId: SlideId;
  mode: SlideModeOption;
}

function createShieldShape(scale = 1): THREE.Shape {
  const s = new THREE.Shape();
  s.moveTo(0, 1.32 * scale);
  s.bezierCurveTo(0.55 * scale, 1.24 * scale, 0.96 * scale, 1.05 * scale, 1.08 * scale, 0.88 * scale);
  s.bezierCurveTo(1.12 * scale, 0.22 * scale, 0.92 * scale, -0.58 * scale, 0, -1.38 * scale);
  s.bezierCurveTo(-0.92 * scale, -0.58 * scale, -1.12 * scale, 0.22 * scale, -1.08 * scale, 0.88 * scale);
  s.bezierCurveTo(-0.96 * scale, 1.05 * scale, -0.55 * scale, 1.24 * scale, 0, 1.32 * scale);
  return s;
}

function UrlShieldModel({ mode }: { mode: SlideModeOption }) {
  const rootRef = useRef<THREE.Group>(null);
  const ringARef = useRef<THREE.Mesh>(null);
  const ringBRef = useRef<THREE.Mesh>(null);
  const coreRef = useRef<THREE.Mesh>(null);

  const { outerGeometry, innerGeometry, satelliteAngles } = useMemo(() => {
    const outerShape = createShieldShape(1);
    const outer = new THREE.ExtrudeGeometry(outerShape, {
      depth: 0.24,
      bevelEnabled: true,
      bevelSegments: 5,
      steps: 2,
      bevelSize: 0.08,
      bevelThickness: 0.08,
    });
    outer.center();

    const innerShape = createShieldShape(0.66);
    const inner = new THREE.ExtrudeGeometry(innerShape, {
      depth: 0.34,
      bevelEnabled: true,
      bevelSegments: 4,
      steps: 1,
      bevelSize: 0.05,
      bevelThickness: 0.05,
    });
    inner.center();

    const angles = Array.from({ length: 8 }, (_, idx) => (idx / 8) * Math.PI * 2);
    return { outerGeometry: outer, innerGeometry: inner, satelliteAngles: angles };
  }, []);

  useEffect(() => {
    return () => {
      outerGeometry.dispose();
      innerGeometry.dispose();
    };
  }, [outerGeometry, innerGeometry]);

  useFrame((state, delta) => {
    const t = state.clock.elapsedTime;
    if (rootRef.current) {
      rootRef.current.position.y = Math.sin(t * 1.4) * 0.08;
    }
    if (ringARef.current) {
      ringARef.current.rotation.z += delta * 0.38;
      ringARef.current.rotation.x = 0.55 + Math.sin(t * 0.6) * 0.08;
    }
    if (ringBRef.current) {
      ringBRef.current.rotation.z -= delta * 0.28;
      ringBRef.current.rotation.y = Math.cos(t * 0.5) * 0.12;
    }
    if (coreRef.current) {
      const pulse = 1 + Math.sin(t * 2.4) * 0.035;
      coreRef.current.scale.setScalar(pulse);
    }
  });

  return (
    <group ref={rootRef}>
      {/* Sculpted dark metallic armor shield */}
      <mesh geometry={outerGeometry} castShadow receiveShadow>
        <meshPhysicalMaterial
          color="#0f172a"
          metalness={mode.metalness}
          roughness={mode.roughness}
          clearcoat={0.9}
          clearcoatRoughness={0.14}
          reflectivity={1}
        />
      </mesh>

      {/* Luminous translucent crystal shield inlay (visible front & back) */}
      <mesh ref={coreRef} geometry={innerGeometry}>
        <meshPhysicalMaterial
          color={mode.accentHex}
          emissive={mode.accentHex}
          emissiveIntensity={mode.emissiveIntensity * 0.42}
          metalness={0.18}
          roughness={0.08}
          transmission={0.55}
          thickness={0.8}
          ior={1.48}
          clearcoat={1}
        />
      </mesh>

      {/* Central floating cyber lock diamond visible 360° */}
      <mesh position={[0, 0.04, 0]}>
        <octahedronGeometry args={[0.34, 0]} />
        <meshPhysicalMaterial
          color="#ffffff"
          emissive={mode.secondaryHex}
          emissiveIntensity={mode.emissiveIntensity * 0.9}
          metalness={0.35}
          roughness={0.08}
          clearcoat={1}
        />
      </mesh>

      {/* Twin counter-rotating 360° telemetry gyroscope rings */}
      <mesh ref={ringARef} rotation={[0.55, 0.35, 0]}>
        <torusGeometry args={[1.68, 0.024, 20, 120]} />
        <meshStandardMaterial
          color={mode.accentHex}
          emissive={mode.accentHex}
          emissiveIntensity={mode.emissiveIntensity * 0.75}
          metalness={0.85}
          roughness={0.2}
        />
      </mesh>

      <mesh ref={ringBRef} rotation={[-0.65, -0.45, 0]}>
        <torusGeometry args={[1.92, 0.018, 20, 120]} />
        <meshStandardMaterial
          color={mode.secondaryHex}
          emissive={mode.secondaryHex}
          emissiveIntensity={mode.emissiveIntensity * 0.55}
          metalness={0.9}
          roughness={0.22}
        />
      </mesh>

      {/* Orbiting security telemetry nodes */}
      <group rotation={[0.25, 0, -0.18]}>
        {satelliteAngles.map((angle, i) => (
          <mesh
            key={i}
            position={[Math.cos(angle) * 1.92, Math.sin(angle) * 0.55, Math.sin(angle) * 1.92]}
          >
            <sphereGeometry args={[0.055, 16, 16]} />
            <meshStandardMaterial
              color="#ffffff"
              emissive={i % 2 === 0 ? mode.accentHex : mode.secondaryHex}
              emissiveIntensity={1.6}
            />
          </mesh>
        ))}
      </group>
    </group>
  );
}

function VisualScannerModel({ mode }: { mode: SlideModeOption }) {
  const rootRef = useRef<THREE.Group>(null);
  const irisRef = useRef<THREE.Group>(null);
  const scanBeamRef = useRef<THREE.Mesh>(null);
  const haloRef = useRef<THREE.Mesh>(null);

  const { barrelGeometry, bladeAngles } = useMemo(() => {
    const pts = [
      new THREE.Vector2(0.74, -0.68),
      new THREE.Vector2(0.95, -0.68),
      new THREE.Vector2(1.06, -0.52),
      new THREE.Vector2(1.06, -0.22),
      new THREE.Vector2(1.16, -0.16),
      new THREE.Vector2(1.16, 0.16),
      new THREE.Vector2(1.04, 0.24),
      new THREE.Vector2(1.04, 0.52),
      new THREE.Vector2(1.12, 0.58),
      new THREE.Vector2(1.12, 0.72),
      new THREE.Vector2(0.88, 0.72),
      new THREE.Vector2(0.82, 0.48),
      new THREE.Vector2(0.76, 0.1),
      new THREE.Vector2(0.74, -0.68),
    ];
    const barrel = new THREE.LatheGeometry(pts, 64);
    barrel.rotateX(Math.PI / 2);

    const blades = Array.from({ length: 10 }, (_, idx) => (idx / 10) * Math.PI * 2);
    return { barrelGeometry: barrel, bladeAngles: blades };
  }, []);

  useEffect(() => {
    return () => {
      barrelGeometry.dispose();
    };
  }, [barrelGeometry]);

  useFrame((state, delta) => {
    const t = state.clock.elapsedTime;
    if (rootRef.current) {
      rootRef.current.position.y = Math.sin(t * 1.25) * 0.08;
    }
    if (irisRef.current) {
      irisRef.current.rotation.z += delta * 0.3;
    }
    if (scanBeamRef.current) {
      scanBeamRef.current.position.y = Math.sin(t * 2.1) * 0.52;
    }
    if (haloRef.current) {
      haloRef.current.rotation.z -= delta * 0.45;
    }
  });

  return (
    <group ref={rootRef}>
      {/* Precision machined optical scanner barrel (360° detailed housing) */}
      <mesh geometry={barrelGeometry} castShadow receiveShadow>
        <meshPhysicalMaterial
          color="#111827"
          metalness={mode.metalness}
          roughness={mode.roughness}
          clearcoat={0.95}
          clearcoatRoughness={0.1}
        />
      </mesh>

      {/* Glowing rear & front aperture accent rings */}
      <mesh position={[0, 0, 0.71]}>
        <torusGeometry args={[1.0, 0.03, 18, 96]} />
        <meshStandardMaterial
          color={mode.accentHex}
          emissive={mode.accentHex}
          emissiveIntensity={mode.emissiveIntensity}
        />
      </mesh>
      <mesh position={[0, 0, -0.66]}>
        <torusGeometry args={[0.92, 0.028, 18, 96]} />
        <meshStandardMaterial
          color={mode.secondaryHex}
          emissive={mode.secondaryHex}
          emissiveIntensity={mode.emissiveIntensity * 0.85}
        />
      </mesh>

      {/* Mechanical aperture iris blades */}
      <group ref={irisRef} position={[0, 0, 0.18]}>
        {bladeAngles.map((angle, idx) => (
          <mesh
            key={idx}
            position={[Math.cos(angle) * 0.56, Math.sin(angle) * 0.56, 0]}
            rotation={[0, 0, angle + 0.52]}
          >
            <boxGeometry args={[0.48, 0.14, 0.05]} />
            <meshStandardMaterial color="#1e293b" metalness={0.92} roughness={0.22} />
          </mesh>
        ))}
      </group>

      {/* Double convex refractive optical glass lens */}
      <mesh scale={[0.84, 0.84, 0.36]}>
        <sphereGeometry args={[1, 48, 48]} />
        <meshPhysicalMaterial
          color={mode.accentHex}
          emissive={mode.accentHex}
          emissiveIntensity={0.22}
          transmission={0.78}
          ior={1.58}
          thickness={1.1}
          roughness={0.04}
          metalness={0.05}
          clearcoat={1}
        />
      </mesh>

      {/* Rear optical sensor core for 360° rear view richness */}
      <mesh position={[0, 0, -0.45]}>
        <cylinderGeometry args={[0.42, 0.42, 0.16, 32]} />
        <meshPhysicalMaterial
          color={mode.secondaryHex}
          emissive={mode.secondaryHex}
          emissiveIntensity={mode.emissiveIntensity * 0.7}
          metalness={0.7}
          roughness={0.18}
        />
      </mesh>

      {/* Floating translucent browser page frame being laser-scanned */}
      <group position={[0, 0, 1.25]}>
        <mesh>
          <boxGeometry args={[1.55, 1.12, 0.035]} />
          <meshPhysicalMaterial
            color="#0f172a"
            transmission={0.62}
            transparent
            opacity={0.78}
            roughness={0.1}
            metalness={0.15}
            clearcoat={1}
          />
        </mesh>
        {/* Wireframe border */}
        <mesh>
          <boxGeometry args={[1.57, 1.14, 0.038]} />
          <meshStandardMaterial color={mode.accentHex} wireframe emissive={mode.accentHex} emissiveIntensity={0.5} />
        </mesh>
        {/* Active sweeping laser scan bar */}
        <mesh ref={scanBeamRef} position={[0, 0, 0.035]}>
          <boxGeometry args={[1.64, 0.045, 0.03]} />
          <meshStandardMaterial
            color="#ffffff"
            emissive={mode.accentHex}
            emissiveIntensity={mode.emissiveIntensity * 1.9}
          />
        </mesh>
      </group>

      {/* Outer calibration halo */}
      <mesh ref={haloRef} rotation={[Math.PI / 2.3, 0.2, 0]}>
        <torusGeometry args={[1.76, 0.018, 16, 110]} />
        <meshStandardMaterial
          color={mode.secondaryHex}
          emissive={mode.secondaryHex}
          emissiveIntensity={0.8}
          metalness={0.85}
          roughness={0.2}
        />
      </mesh>
    </group>
  );
}

function SyntaxLatticeModel({ mode }: { mode: SlideModeOption }) {
  const rootRef = useRef<THREE.Group>(null);
  const ringGroupRef = useRef<THREE.Group>(null);
  const coreRef = useRef<THREE.Mesh>(null);

  const { nodes, edges } = useMemo(() => {
    const count = 16;
    const radius = 1.48;
    const pts: THREE.Vector3[] = [];
    const goldenAngle = Math.PI * (3 - Math.sqrt(5));
    for (let i = 0; i < count; i++) {
      const y = 1 - (i / (count - 1)) * 2;
      const r = Math.sqrt(1 - y * y);
      const theta = goldenAngle * i;
      pts.push(new THREE.Vector3(Math.cos(theta) * r * radius, y * radius, Math.sin(theta) * r * radius));
    }

    const edgeList: Array<{ mid: THREE.Vector3; quat: THREE.Quaternion; len: number }> = [];
    const up = new THREE.Vector3(0, 1, 0);

    // Connect each node to center and nearest neighbors
    for (let i = 0; i < pts.length; i++) {
      const p1 = pts[i];
      const lenCenter = p1.length();
      const midCenter = p1.clone().multiplyScalar(0.5);
      const dirCenter = p1.clone().normalize();
      const quatCenter = new THREE.Quaternion().setFromUnitVectors(up, dirCenter);
      edgeList.push({ mid: midCenter, quat: quatCenter, len: lenCenter });

      for (let j = i + 1; j < pts.length; j++) {
        const dist = pts[i].distanceTo(pts[j]);
        if (dist < 1.38) {
          const diff = pts[j].clone().sub(pts[i]);
          const mid = pts[i].clone().addScaledVector(diff, 0.5);
          const quat = new THREE.Quaternion().setFromUnitVectors(up, diff.clone().normalize());
          edgeList.push({ mid, quat, len: dist });
        }
      }
    }

    return { nodes: pts, edges: edgeList };
  }, []);

  useFrame((state, delta) => {
    const t = state.clock.elapsedTime;
    if (rootRef.current) {
      rootRef.current.position.y = Math.sin(t * 1.35) * 0.08;
    }
    if (ringGroupRef.current) {
      ringGroupRef.current.rotation.y += delta * 0.35;
      ringGroupRef.current.rotation.x += delta * 0.2;
    }
    if (coreRef.current) {
      coreRef.current.rotation.y -= delta * 0.45;
      coreRef.current.rotation.z += delta * 0.25;
    }
  });

  return (
    <group ref={rootRef}>
      {/* Central faceted neural icosahedron crystal */}
      <mesh ref={coreRef}>
        <icosahedronGeometry args={[0.64, 1]} />
        <meshPhysicalMaterial
          color={mode.accentHex}
          emissive={mode.accentHex}
          emissiveIntensity={mode.emissiveIntensity * 0.55}
          metalness={mode.metalness}
          roughness={mode.roughness}
          clearcoat={1}
          flatShading
        />
      </mesh>

      {/* Outer translucent DOM glass shell */}
      <mesh>
        <icosahedronGeometry args={[0.92, 1]} />
        <meshPhysicalMaterial
          color={mode.secondaryHex}
          transmission={0.75}
          ior={1.45}
          thickness={0.6}
          roughness={0.08}
          wireframe
        />
      </mesh>

      {/* 360° DOM Tree Nodes */}
      {nodes.map((pos, idx) => (
        <mesh key={`node-${idx}`} position={pos}>
          {idx % 3 === 0 ? <boxGeometry args={[0.16, 0.16, 0.16]} /> : <sphereGeometry args={[0.1, 20, 20]} />}
          <meshPhysicalMaterial
            color="#e2e8f0"
            emissive={idx % 2 === 0 ? mode.accentHex : mode.secondaryHex}
            emissiveIntensity={mode.emissiveIntensity * 0.9}
            metalness={0.85}
            roughness={0.15}
            clearcoat={0.9}
          />
        </mesh>
      ))}

      {/* Connecting graph edges */}
      {edges.map((edge, idx) => (
        <mesh key={`edge-${idx}`} position={edge.mid} quaternion={edge.quat}>
          <cylinderGeometry args={[0.012, 0.012, edge.len, 8]} />
          <meshStandardMaterial
            color={mode.accentHex}
            emissive={mode.accentHex}
            emissiveIntensity={0.45}
            transparent
            opacity={0.75}
          />
        </mesh>
      ))}

      {/* Orthogonal orbital syntax rings */}
      <group ref={ringGroupRef}>
        <mesh rotation={[0.7, 0.4, 0]}>
          <torusGeometry args={[1.86, 0.02, 16, 120]} />
          <meshStandardMaterial
            color={mode.secondaryHex}
            emissive={mode.secondaryHex}
            emissiveIntensity={0.85}
            metalness={0.9}
            roughness={0.2}
          />
        </mesh>
        <mesh rotation={[-0.8, 0.5, 0.3]}>
          <torusGeometry args={[1.72, 0.015, 16, 120]} />
          <meshStandardMaterial
            color={mode.accentHex}
            emissive={mode.accentHex}
            emissiveIntensity={0.75}
            metalness={0.9}
            roughness={0.2}
          />
        </mesh>
      </group>
    </group>
  );
}

function XgboostReactorModel({ mode }: { mode: SlideModeOption }) {
  const rootRef = useRef<THREE.Group>(null);
  const gimbal1Ref = useRef<THREE.Mesh>(null);
  const gimbal2Ref = useRef<THREE.Mesh>(null);
  const gimbal3Ref = useRef<THREE.Mesh>(null);
  const prismRef = useRef<THREE.Mesh>(null);
  const satellitesRef = useRef<THREE.Group>(null);

  const satelliteAngles = useMemo(() => Array.from({ length: 6 }, (_, i) => (i / 6) * Math.PI * 2), []);

  useFrame((state, delta) => {
    const t = state.clock.elapsedTime;
    if (rootRef.current) {
      rootRef.current.position.y = Math.sin(t * 1.3) * 0.08;
    }
    if (gimbal1Ref.current) {
      gimbal1Ref.current.rotation.x += delta * 0.42;
      gimbal1Ref.current.rotation.y += delta * 0.18;
    }
    if (gimbal2Ref.current) {
      gimbal2Ref.current.rotation.y -= delta * 0.52;
      gimbal2Ref.current.rotation.z += delta * 0.24;
    }
    if (gimbal3Ref.current) {
      gimbal3Ref.current.rotation.z -= delta * 0.6;
      gimbal3Ref.current.rotation.x += delta * 0.22;
    }
    if (prismRef.current) {
      prismRef.current.rotation.y += delta * 0.55;
      const scale = 1 + Math.sin(t * 2.6) * 0.04;
      prismRef.current.scale.setScalar(scale);
    }
    if (satellitesRef.current) {
      satellitesRef.current.rotation.y -= delta * 0.25;
    }
  });

  return (
    <group ref={rootRef}>
      {/* Central Glowing Decision Core Prism */}
      <mesh ref={prismRef}>
        <octahedronGeometry args={[0.74, 0]} />
        <meshPhysicalMaterial
          color={mode.accentHex}
          emissive={mode.accentHex}
          emissiveIntensity={mode.emissiveIntensity * 0.95}
          metalness={0.35}
          roughness={0.08}
          transmission={0.42}
          thickness={1.2}
          ior={1.6}
          clearcoat={1}
        />
      </mesh>

      {/* Inner protective wireframe cage */}
      <mesh>
        <dodecahedronGeometry args={[0.98, 0]} />
        <meshStandardMaterial
          color={mode.secondaryHex}
          emissive={mode.secondaryHex}
          emissiveIntensity={0.65}
          wireframe
        />
      </mesh>

      {/* Tri-axial precision machined metallic gimbals */}
      <mesh ref={gimbal1Ref} castShadow>
        <torusGeometry args={[1.32, 0.055, 24, 120]} />
        <meshPhysicalMaterial
          color="#1e293b"
          metalness={mode.metalness}
          roughness={mode.roughness}
          clearcoat={0.95}
        />
      </mesh>

      <mesh ref={gimbal2Ref} rotation={[Math.PI / 3, 0.4, 0]} castShadow>
        <torusGeometry args={[1.58, 0.042, 24, 120]} />
        <meshPhysicalMaterial
          color="#334155"
          metalness={0.92}
          roughness={0.16}
          clearcoat={0.9}
        />
      </mesh>

      <mesh ref={gimbal3Ref} rotation={[-Math.PI / 3, -0.35, 0.5]}>
        <torusGeometry args={[1.82, 0.024, 20, 120]} />
        <meshStandardMaterial
          color={mode.accentHex}
          emissive={mode.accentHex}
          emissiveIntensity={mode.emissiveIntensity * 0.9}
          metalness={0.85}
          roughness={0.2}
        />
      </mesh>

      {/* 6 Orbiting Decision-Tree Satellites */}
      <group ref={satellitesRef}>
        {satelliteAngles.map((angle, idx) => (
          <mesh
            key={idx}
            position={[Math.cos(angle) * 2.02, Math.sin(angle * 2) * 0.24, Math.sin(angle) * 2.02]}
            rotation={[angle, angle * 0.5, 0]}
          >
            <boxGeometry args={[0.18, 0.18, 0.18]} />
            <meshPhysicalMaterial
              color="#0f172a"
              emissive={idx % 2 === 0 ? mode.accentHex : mode.secondaryHex}
              emissiveIntensity={mode.emissiveIntensity * 0.85}
              metalness={0.85}
              roughness={0.15}
              clearcoat={1}
            />
          </mesh>
        ))}
      </group>
    </group>
  );
}

export function HeroModels({ slideId, mode }: HeroModelProps) {
  const stageRef = useRef<THREE.Group>(null);
  const transitionProgress = useRef(0);
  const prevSlideRef = useRef<SlideId>(slideId);

  if (prevSlideRef.current !== slideId) {
    prevSlideRef.current = slideId;
    transitionProgress.current = 0;
  }

  useFrame((_, delta) => {
    transitionProgress.current = THREE.MathUtils.damp(transitionProgress.current, 1, 5.5, delta);
    if (stageRef.current) {
      const s = 0.72 + transitionProgress.current * 0.28;
      stageRef.current.scale.setScalar(s);
      stageRef.current.rotation.y = (1 - transitionProgress.current) * -0.9;
    }
  });

  return (
    <group ref={stageRef}>
      {slideId === 'url' && <UrlShieldModel mode={mode} />}
      {slideId === 'visual' && <VisualScannerModel mode={mode} />}
      {slideId === 'syntax' && <SyntaxLatticeModel mode={mode} />}
      {slideId === 'engine' && <XgboostReactorModel mode={mode} />}
    </group>
  );
}
