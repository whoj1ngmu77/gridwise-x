"use client";

// Daylight, futuristic charging hub. Every moving/glowing part is driven by streamed frames only;
// the city, trees and canopy are static decoration.

import { ContactShadows, OrbitControls, Sky } from "@react-three/drei";
import { Canvas, useFrame } from "@react-three/fiber";
import { useCallback, useMemo, useRef } from "react";
import * as THREE from "three";

import type { Car, EVSpec, Frame } from "../lib/types";

const BAY_X = [-6, -3, 0, 3, 6];
const DEFAULT_TYPES: ("AC" | "DC")[] = ["DC", "DC", "AC", "AC", "AC"];
const TYPE_COLOR = { DC: "#8b5cf6", AC: "#06b6d4" };
const AWAY_Z = 11; // where cars drive in from / out to
const SUN: [number, number, number] = [60, 45, 30];

const SOC_STOPS: [number, THREE.Color][] = [
  [0, new THREE.Color("#ef4444")],
  [50, new THREE.Color("#f59e0b")],
  [100, new THREE.Color("#10b981")],
];

function socColor(soc: number, out: THREE.Color) {
  for (let i = 1; i < SOC_STOPS.length; i++) {
    const [s1, c1] = SOC_STOPS[i];
    const [s0, c0] = SOC_STOPS[i - 1];
    if (soc <= s1) return out.copy(c0).lerp(c1, (soc - s0) / (s1 - s0));
  }
  return out.copy(SOC_STOPS[SOC_STOPS.length - 1][1]);
}

function Ground() {
  return (
    <group>
      <mesh rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <planeGeometry args={[160, 160]} />
        <meshStandardMaterial color="#d7dde3" roughness={0.95} />
      </mesh>
      {/* asphalt apron + drive lane */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.01, 2]} receiveShadow>
        <planeGeometry args={[19, 16]} />
        <meshStandardMaterial color="#3b4452" roughness={0.9} />
      </mesh>
      {[-4, 0, 4].map((x) => (
        <mesh key={x} rotation={[-Math.PI / 2, 0, 0]} position={[x, 0.02, 7.5]}>
          <planeGeometry args={[1.6, 0.18]} />
          <meshStandardMaterial color="#f8fafc" />
        </mesh>
      ))}
      {/* glowing edge strip */}
      <mesh position={[0, 0.03, 10]}>
        <boxGeometry args={[19, 0.04, 0.12]} />
        <meshStandardMaterial color="#22d3ee" emissive="#22d3ee" emissiveIntensity={0.8} />
      </mesh>
    </group>
  );
}

function Bay({ x, type }: { x: number; type: "AC" | "DC" }) {
  const color = TYPE_COLOR[type];
  return (
    <group position={[x, 0, 0]}>
      <mesh position={[0, 0.025, 0]} receiveShadow>
        <boxGeometry args={[2.7, 0.02, 4.8]} />
        <meshStandardMaterial color="#2b3340" roughness={0.8} />
      </mesh>
      {[-1.35, 1.35].map((dx) => (
        <mesh key={dx} position={[dx, 0.04, 0]}>
          <boxGeometry args={[0.08, 0.02, 4.8]} />
          <meshStandardMaterial color="#f8fafc" />
        </mesh>
      ))}
      <mesh position={[0, 0.04, -2.2]}>
        <boxGeometry args={[2.4, 0.02, 0.12]} />
        <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.9} />
      </mesh>
      {/* charger: white pillar, coloured screen and light bar */}
      <mesh position={[0, 0.85, -2.85]} castShadow>
        <boxGeometry args={[0.55, 1.7, 0.35]} />
        <meshStandardMaterial color="#f1f5f9" roughness={0.3} metalness={0.2} />
      </mesh>
      <mesh position={[0, 1.25, -2.66]}>
        <boxGeometry args={[0.38, 0.45, 0.02]} />
        <meshStandardMaterial color="#0f172a" emissive={color} emissiveIntensity={0.5} />
      </mesh>
      <mesh position={[0, 1.72, -2.85]}>
        <boxGeometry args={[0.57, 0.06, 0.37]} />
        <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.2} />
      </mesh>
    </group>
  );
}

function Canopy({ solar }: { solar: number }) {
  return (
    <group position={[0, 0, -1]}>
      {[-7.6, -1.5, 1.5, 7.6].map((x) => (
        <mesh key={x} position={[x, 2.1, -2.6]} castShadow>
          <boxGeometry args={[0.22, 4.2, 0.22]} />
          <meshStandardMaterial color="#f8fafc" metalness={0.3} roughness={0.25} />
        </mesh>
      ))}
      <mesh position={[0, 4.25, -0.6]} rotation={[0.08, 0, 0]} castShadow receiveShadow>
        <boxGeometry args={[17, 0.18, 5.4]} />
        <meshStandardMaterial color="#f8fafc" metalness={0.2} roughness={0.3} />
      </mesh>
      {/* solar modules on the roof glow with the solar power actually used */}
      {Array.from({ length: 8 }, (_, i) => (
        <mesh key={i} position={[-7.35 + i * 2.1, 4.38, -0.6]} rotation={[0.08, 0, 0]}>
          <boxGeometry args={[1.95, 0.05, 4.9]} />
          <meshStandardMaterial
            color="#172554"
            metalness={0.7}
            roughness={0.15}
            emissive="#38bdf8"
            emissiveIntensity={0.02 + solar * 0.12}
          />
        </mesh>
      ))}
      {/* LED strip under the front edge */}
      <mesh position={[0, 4.08, 2.05]}>
        <boxGeometry args={[17, 0.05, 0.08]} />
        <meshStandardMaterial color="#67e8f9" emissive="#22d3ee" emissiveIntensity={1.5} />
      </mesh>
    </group>
  );
}

function Substation({ grid }: { grid: number }) {
  return (
    <group position={[11, 0, -4]}>
      <mesh position={[0, 0.15, 0]} receiveShadow>
        <boxGeometry args={[3.4, 0.3, 3]} />
        <meshStandardMaterial color="#cbd5e1" />
      </mesh>
      <mesh position={[0, 1.3, 0]} castShadow>
        <boxGeometry args={[2.2, 2, 1.8]} />
        <meshStandardMaterial color="#f1f5f9" roughness={0.35} metalness={0.2} />
      </mesh>
      <mesh position={[0, 1.3, 0.91]}>
        <boxGeometry args={[1.6, 0.12, 0.02]} />
        <meshStandardMaterial color="#ec4899" emissive="#ec4899" emissiveIntensity={0.3 + grid * 1.5} />
      </mesh>
      <mesh position={[0, 2.5, 0]}>
        <torusGeometry args={[0.55, 0.05, 8, 32]} />
        <meshStandardMaterial color="#ec4899" emissive="#ec4899" emissiveIntensity={0.2 + grid * 2} />
      </mesh>
    </group>
  );
}

function City() {
  // Deterministic low-poly skyline and trees (decoration only).
  const towers = useMemo(() => {
    const out: { x: number; z: number; w: number; h: number; d: number; glass: boolean }[] = [];
    let s = 7;
    const rnd = () => (s = (s * 16807) % 2147483647) / 2147483647;
    for (let i = 0; i < 22; i++) {
      out.push({
        x: -60 + i * 5.5 + rnd() * 2,
        z: -45 - rnd() * 15,
        w: 2.5 + rnd() * 3,
        h: 8 + rnd() * 18,
        d: 2.5 + rnd() * 3,
        glass: rnd() > 0.45,
      });
    }
    return out;
  }, []);
  const trees = [-16, -13.5, 16, 18.5, -18, 20].map((x, i) => ({ x, z: -4 + (i % 3) * 5 }));
  return (
    <group>
      {towers.map((t, i) => (
        <group key={i} position={[t.x, 0, t.z]}>
          <mesh position={[0, t.h / 2, 0]} castShadow>
            <boxGeometry args={[t.w, t.h, t.d]} />
            <meshStandardMaterial
              color={t.glass ? "#93c5fd" : "#e2e8f0"}
              metalness={t.glass ? 0.6 : 0.1}
              roughness={t.glass ? 0.15 : 0.6}
              flatShading
            />
          </mesh>
          {t.glass && (
            <mesh position={[0, t.h + 0.05, 0]}>
              <boxGeometry args={[t.w * 0.9, 0.1, t.d * 0.9]} />
              <meshStandardMaterial color="#22d3ee" emissive="#22d3ee" emissiveIntensity={0.6} />
            </mesh>
          )}
        </group>
      ))}
      {trees.map((t) => (
        <group key={`${t.x}${t.z}`} position={[t.x, 0, t.z]}>
          <mesh position={[0, 0.7, 0]} castShadow>
            <cylinderGeometry args={[0.15, 0.2, 1.4, 6]} />
            <meshStandardMaterial color="#78716c" flatShading />
          </mesh>
          <mesh position={[0, 2.2, 0]} castShadow>
            <icosahedronGeometry args={[1.2, 0]} />
            <meshStandardMaterial color="#4ade80" flatShading />
          </mesh>
        </group>
      ))}
    </group>
  );
}

type PlaceLabel = (id: string, sx: number, sy: number, show: boolean) => void;

function Vehicle({ x, id, car, place }: { x: number; id: string; car: Car; place: PlaceLabel }) {
  const group = useRef<THREE.Group>(null);
  const anchor = useRef(new THREE.Vector3());
  const body = useRef<THREE.MeshStandardMaterial>(null);
  const cable = useRef<THREE.MeshStandardMaterial>(null);
  const tmp = useRef(new THREE.Color());

  useFrame((state, dt) => {
    const g = group.current;
    if (!g) return;
    const targetZ = car.present ? 0.2 : AWAY_Z;
    g.position.z = THREE.MathUtils.damp(g.position.z, targetZ, 3, dt);
    g.visible = g.position.z < 6; // hidden once it has rolled out of the bay
    // Project the label anchor to screen pixels; the parent moves the DOM label there.
    const v = anchor.current.set(x, 2.1, g.position.z).project(state.camera);
    place(
      id,
      (v.x * 0.5 + 0.5) * state.size.width,
      (-v.y * 0.5 + 0.5) * state.size.height,
      g.visible && car.present && v.z < 1,
    );
    if (body.current) body.current.color.copy(socColor(car.soc_pct, tmp.current));
    if (cable.current) {
      const on = car.present && car.power_kw > 0.05;
      const pulse = 0.6 + 0.4 * Math.sin(state.clock.elapsedTime * 6);
      cable.current.emissiveIntensity = on ? (0.6 + (car.power_kw / 50) * 3) * pulse : 0;
    }
  });

  return (
    <>
      <mesh position={[x, 0.12, -2.05]}>
        <boxGeometry args={[0.09, 0.09, 1.3]} />
        <meshStandardMaterial ref={cable} color="#0f172a" emissive="#22d3ee" />
      </mesh>
      <group ref={group} position={[x, 0, AWAY_Z]}>
        {/* body: low wedge + tapered nose */}
        <mesh position={[0, 0.5, 0]} castShadow>
          <boxGeometry args={[1.85, 0.5, 3.7]} />
          <meshStandardMaterial ref={body} metalness={0.55} roughness={0.25} />
        </mesh>
        <mesh position={[0, 0.82, 0.15]} castShadow>
          <boxGeometry args={[1.6, 0.18, 2.6]} />
          <meshStandardMaterial color="#f8fafc" metalness={0.4} roughness={0.2} />
        </mesh>
        <mesh position={[0, 1.12, 0.35]} castShadow>
          <boxGeometry args={[1.45, 0.42, 1.7]} />
          <meshStandardMaterial color="#334155" metalness={0.8} roughness={0.12} />
        </mesh>
        {/* light bars: front white, rear red */}
        <mesh position={[0, 0.6, 1.86]}>
          <boxGeometry args={[1.6, 0.06, 0.02]} />
          <meshStandardMaterial color="#ffffff" emissive="#e0f2fe" emissiveIntensity={2} />
        </mesh>
        <mesh position={[0, 0.62, -1.86]}>
          <boxGeometry args={[1.6, 0.06, 0.02]} />
          <meshStandardMaterial color="#ef4444" emissive="#ef4444" emissiveIntensity={1.5} />
        </mesh>
        {[
          [-0.93, -1.2],
          [0.93, -1.2],
          [-0.93, 1.2],
          [0.93, 1.2],
        ].map(([wx, wz]) => (
          <mesh key={`${wx}${wz}`} position={[wx, 0.32, wz]} rotation={[0, 0, Math.PI / 2]} castShadow>
            <cylinderGeometry args={[0.32, 0.32, 0.24, 12]} />
            <meshStandardMaterial color="#111827" roughness={0.6} />
          </mesh>
        ))}
      </group>
    </>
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
  const grid = frame ? frame.grid_kw / gridMax : 0;
  const solar = frame ? frame.solar_kw / solarMax : 0;

  // Car labels are plain DOM elements moved every frame. (drei's <Html> creates extra React
  // roots and crashed in dev with "removeChild" / "synchronously unmount a root" errors.)
  const labels = useRef<Record<string, HTMLDivElement | null>>({});
  const place = useCallback<PlaceLabel>((id, sx, sy, show) => {
    const el = labels.current[id];
    if (!el) return;
    el.style.display = show ? "block" : "none";
    if (show) el.style.transform = `translate(${sx}px, ${sy}px) translate(-50%, -100%)`;
  }, []);

  return (
    <div style={{ position: "absolute", inset: 0 }}>
      <Canvas shadows camera={{ position: [4, 6, 21], fov: 50 }} dpr={[1, 2]}>
        <Sky sunPosition={SUN} turbidity={4} rayleigh={0.6} mieCoefficient={0.004} />
        <fog attach="fog" args={["#cfe3f5", 35, 85]} />
        <hemisphereLight args={["#e0f2fe", "#94a3b8", 0.9]} />
        <directionalLight
          position={SUN}
          intensity={2.2}
          color="#fff7ed"
          castShadow
          shadow-mapSize={[2048, 2048]}
          shadow-camera-left={-25}
          shadow-camera-right={25}
          shadow-camera-top={25}
          shadow-camera-bottom={-25}
          shadow-camera-far={150}
        />
        <Ground />
        <City />
        <Canopy solar={solar} />
        <Substation grid={grid} />
        {BAY_X.map((x, i) => (
          <Bay key={x} x={x} type={types[i]} />
        ))}
        {frame &&
          ordered.map((spec, i) => (
            <Vehicle
              key={spec.ev_id}
              x={BAY_X[i]}
              id={spec.ev_id}
              car={frame.cars[spec.ev_id]}
              place={place}
            />
          ))}
        <ContactShadows position={[0, 0.05, 0]} scale={30} opacity={0.35} blur={2.5} far={6} />
        <OrbitControls target={[1, 1.8, -2]} maxPolarAngle={Math.PI / 2.15} minDistance={8} maxDistance={40} />
      </Canvas>
      {frame &&
        ordered.map((spec) => {
          const car = frame.cars[spec.ev_id];
          return (
            <div
              key={spec.ev_id}
              ref={(el) => {
                labels.current[spec.ev_id] = el;
              }}
              style={{
                position: "absolute",
                left: 0,
                top: 0,
                display: "none",
                pointerEvents: "none",
                background: "rgba(255,255,255,0.88)",
                border: "1px solid rgba(15,23,42,0.12)",
                boxShadow: "0 2px 8px rgba(15,23,42,0.15)",
                borderRadius: 8,
                padding: "2px 8px",
                color: "#0f172a",
                fontSize: 12,
                whiteSpace: "nowrap",
                textAlign: "center",
              }}
            >
              <b>{spec.ev_id}</b> {car.soc_pct.toFixed(0)}%
              <div style={{ color: car.power_kw > 0.05 ? "#0891b2" : "#94a3b8", fontWeight: 600 }}>
                {car.power_kw.toFixed(1)} kW
              </div>
            </div>
          );
        })}
    </div>
  );
}
