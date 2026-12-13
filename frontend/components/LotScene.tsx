"use client";

// Low-poly 3D charging lot. Positions, colours and glows are driven only by streamed frames.

import { Html, OrbitControls } from "@react-three/drei";
import { Canvas, useFrame } from "@react-three/fiber";
import { useRef } from "react";
import * as THREE from "three";

import type { Car, EVSpec, Frame } from "../lib/types";

const BAY_X = [-6, -3, 0, 3, 6];
const DEFAULT_TYPES: ("AC" | "DC")[] = ["DC", "DC", "AC", "AC", "AC"];
const TYPE_COLOR = { DC: "#a78bfa", AC: "#22d3ee" };
const AWAY_Z = 10; // where cars drive in from / out to

const SOC_STOPS: [number, THREE.Color][] = [
  [0, new THREE.Color("#f43f5e")],
  [50, new THREE.Color("#f59e0b")],
  [100, new THREE.Color("#34d399")],
];

function socColor(soc: number, out: THREE.Color) {
  for (let i = 1; i < SOC_STOPS.length; i++) {
    const [s1, c1] = SOC_STOPS[i];
    const [s0, c0] = SOC_STOPS[i - 1];
    if (soc <= s1) return out.copy(c0).lerp(c1, (soc - s0) / (s1 - s0));
  }
  return out.copy(SOC_STOPS[SOC_STOPS.length - 1][1]);
}

function Bay({ x, type }: { x: number; type: "AC" | "DC" }) {
  const color = TYPE_COLOR[type];
  return (
    <group position={[x, 0, 0]}>
      <mesh position={[0, 0.01, 0]} receiveShadow>
        <boxGeometry args={[2.6, 0.02, 4.6]} />
        <meshStandardMaterial color="#0f172a" />
      </mesh>
      {[-1.3, 1.3].map((dx) => (
        <mesh key={dx} position={[dx, 0.03, 0]}>
          <boxGeometry args={[0.06, 0.02, 4.6]} />
          <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.6} />
        </mesh>
      ))}
      <mesh position={[0, 0.8, -2.7]} castShadow>
        <boxGeometry args={[0.6, 1.6, 0.4]} />
        <meshStandardMaterial color="#1e293b" flatShading />
      </mesh>
      <mesh position={[0, 1.4, -2.48]}>
        <boxGeometry args={[0.4, 0.25, 0.02]} />
        <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.2} />
      </mesh>
    </group>
  );
}

function Vehicle({ x, id, car }: { x: number; id: string; car: Car }) {
  const group = useRef<THREE.Group>(null);
  const body = useRef<THREE.MeshStandardMaterial>(null);
  const cable = useRef<THREE.MeshStandardMaterial>(null);
  const tmp = useRef(new THREE.Color());

  useFrame((state, dt) => {
    const g = group.current;
    if (!g) return;
    const targetZ = car.present ? 0 : AWAY_Z;
    g.position.z = THREE.MathUtils.damp(g.position.z, targetZ, 3, dt);
    g.visible = g.position.z < AWAY_Z - 0.2;
    if (body.current) body.current.color.copy(socColor(car.soc_pct, tmp.current));
    if (cable.current) {
      const on = car.present && car.power_kw > 0.05;
      const pulse = 0.6 + 0.4 * Math.sin(state.clock.elapsedTime * 6);
      cable.current.emissiveIntensity = on ? (0.5 + (car.power_kw / 50) * 2.5) * pulse : 0.05;
    }
  });

  return (
    <>
      <mesh position={[x, 0.15, -1.85]}>
        <boxGeometry args={[0.08, 0.08, 1.4]} />
        <meshStandardMaterial ref={cable} color="#0ea5e9" emissive="#38bdf8" />
      </mesh>
      <group ref={group} position={[x, 0, AWAY_Z]}>
        <mesh position={[0, 0.55, 0]} castShadow>
          <boxGeometry args={[1.8, 0.6, 3.4]} />
          <meshStandardMaterial ref={body} flatShading metalness={0.3} roughness={0.5} />
        </mesh>
        <mesh position={[0, 1.08, 0.2]} castShadow>
          <boxGeometry args={[1.4, 0.48, 1.8]} />
          <meshStandardMaterial color="#0b1220" flatShading metalness={0.6} roughness={0.2} />
        </mesh>
        {[
          [-0.9, -1.1],
          [0.9, -1.1],
          [-0.9, 1.1],
          [0.9, 1.1],
        ].map(([wx, wz]) => (
          <mesh key={`${wx}${wz}`} position={[wx, 0.3, wz]} rotation={[0, 0, Math.PI / 2]}>
            <cylinderGeometry args={[0.3, 0.3, 0.25, 8]} />
            <meshStandardMaterial color="#020617" flatShading />
          </mesh>
        ))}
        <Html position={[0, 1.9, 0]} center distanceFactor={12}>
          <div
            style={{
              opacity: car.present ? 1 : 0,
              background: "rgba(2,6,23,0.75)",
              border: "1px solid rgba(148,163,184,0.25)",
              borderRadius: 6,
              padding: "2px 6px",
              color: "#e2e8f0",
              fontSize: 12,
              whiteSpace: "nowrap",
              textAlign: "center",
            }}
          >
            <b>{id}</b> {car.soc_pct.toFixed(0)}%
            <div style={{ color: car.power_kw > 0.05 ? "#67e8f9" : "#64748b" }}>
              {car.power_kw.toFixed(1)} kW
            </div>
          </div>
        </Html>
      </group>
    </>
  );
}

function SupplyRig({ frame, gridMax, solarMax }: { frame: Frame | null; gridMax: number; solarMax: number }) {
  const grid = frame ? frame.grid_kw / gridMax : 0;
  const solar = frame ? frame.solar_kw / solarMax : 0;
  return (
    <group position={[0, 0, -8.5]}>
      {[-9.5, -7.9, -6.3].map((px) => (
        <mesh key={px} position={[px, 1, 0]} rotation={[-0.6, 0, 0]} castShadow>
          <boxGeometry args={[1.6, 0.06, 1.1]} />
          <meshStandardMaterial
            color="#1e3a8a"
            emissive="#fbbf24"
            emissiveIntensity={0.1 + solar * 0.9}
            flatShading
          />
        </mesh>
      ))}
      <mesh position={[9, 1, 0]} castShadow>
        <boxGeometry args={[1.8, 2, 1.4]} />
        <meshStandardMaterial
          color="#334155"
          emissive="#f472b6"
          emissiveIntensity={0.05 + grid * 0.8}
          flatShading
        />
      </mesh>
    </group>
  );
}

export default function LotScene({
  evs,
  frame,
  gridMax,
  solarMax,
}: {
  evs: EVSpec[];
  frame: Frame | null;
  gridMax: number;
  solarMax: number;
}) {
  // DC cars take the two DC bays, AC cars the three AC bays (same rule as the backend).
  const ordered = [...evs].sort(
    (a, b) => a.charger_type.localeCompare(b.charger_type) * -1 || a.ev_id.localeCompare(b.ev_id),
  );
  const types = ordered.length === 5 ? ordered.map((e) => e.charger_type) : DEFAULT_TYPES;

  return (
    <Canvas shadows camera={{ position: [0, 10, 17], fov: 45 }} dpr={[1, 2]}>
      <color attach="background" args={["#060912"]} />
      <fog attach="fog" args={["#060912", 20, 42]} />
      <ambientLight intensity={0.35} />
      <hemisphereLight args={["#818cf8", "#020617", 0.5]} />
      <directionalLight position={[6, 12, 8]} intensity={1.1} castShadow />
      <mesh rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <planeGeometry args={[40, 30]} />
        <meshStandardMaterial color="#0b1220" />
      </mesh>
      <gridHelper args={[40, 40, "#1e293b", "#0f172a"]} position={[0, 0.005, 0]} />
      {BAY_X.map((x, i) => (
        <Bay key={x} x={x} type={types[i]} />
      ))}
      {frame &&
        ordered.map((spec, i) => (
          <Vehicle key={spec.ev_id} x={BAY_X[i]} id={spec.ev_id} car={frame.cars[spec.ev_id]} />
        ))}
      <SupplyRig frame={frame} gridMax={gridMax} solarMax={solarMax} />
      <OrbitControls maxPolarAngle={Math.PI / 2.2} minDistance={8} maxDistance={30} />
    </Canvas>
  );
}
