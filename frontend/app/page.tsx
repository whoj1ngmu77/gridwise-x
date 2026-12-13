"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useState } from "react";

import { AgentLog, CarTable, Controls } from "../components/Panel";
import type { RunParams } from "../lib/types";
import { useRun } from "../lib/useRun";

const LotScene = dynamic(() => import("../components/LotScene"), { ssr: false });

const STATUS_COLOR = {
  idle: "#64748b", connecting: "#fbbf24", running: "#22d3ee", done: "#34d399", error: "#f43f5e",
};

export default function Home() {
  const run = useRun();
  const [params, setParams] = useState<RunParams>({
    method: "LP-U+u2.0", sigma: 0.2, seed: 7, steps_per_s: 6,
  });

  return (
    <main
      style={{
        display: "grid", gridTemplateColumns: "minmax(0,1fr) 400px", height: "100vh",
        color: "#e2e8f0",
        background: "radial-gradient(circle at 20% 0%, #1e1b4b 0%, #060912 55%)",
      }}
    >
      <section style={{ position: "relative" }}>
        <LotScene
          evs={run.evs}
          frame={run.frame}
          gridMax={run.meta?.grid_kw ?? 20}
          solarMax={run.meta?.solar_kw ?? 15}
        />
        <div
          style={{
            position: "absolute", top: 16, left: 16, pointerEvents: "none", padding: "12px 16px",
            borderRadius: 14, background: "rgba(6,9,18,0.72)", backdropFilter: "blur(8px)",
            border: "1px solid rgba(148,163,184,0.2)", boxShadow: "0 8px 30px rgba(15,23,42,0.25)",
          }}
        >
          <div style={{ fontSize: 22, fontWeight: 800, letterSpacing: 0.5,
                        background: "linear-gradient(90deg,#22d3ee,#a78bfa,#f472b6)",
                        WebkitBackgroundClip: "text", color: "transparent" }}>
            GridWise-X
          </div>
          <div style={{ fontSize: 12, color: "#94a3b8" }}>
            Uncertainty-aware multi-agent EV charging · SIMULATED replay of a real engine run
          </div>
          <div style={{ marginTop: 6, fontSize: 12, color: STATUS_COLOR[run.status] }}>
            ● {run.status}
            {run.meta && ` · ${run.meta.method} · σ ${run.meta.sigma} · seed ${run.meta.seed}`}
          </div>
          <div style={{ marginTop: 6, fontSize: 11, color: "#94a3b8" }}>
            <span style={{ color: "#a78bfa" }}>■</span> DC 50 kW bays ·{" "}
            <span style={{ color: "#22d3ee" }}>■</span> AC 22 kW bays · car colour = state of charge
          </div>
          {run.frame && run.meta && (
            <div style={{ marginTop: 10, width: 260, fontSize: 12 }}>
              {[
                ["Grid", run.frame.grid_kw, run.meta.grid_kw, "#f472b6"],
                ["Solar", run.frame.solar_kw, run.meta.solar_kw, "#fbbf24"],
              ].map(([name, kw, max, color]) => (
                <div key={name as string} style={{ marginBottom: 6 }}>
                  <span style={{ color: color as string }}>{name}</span>{" "}
                  {(kw as number).toFixed(1)} / {max as number} kW
                  <div style={{ height: 5, background: "#1e293b", borderRadius: 3, marginTop: 2 }}>
                    <div style={{ width: `${(100 * (kw as number)) / (max as number)}%`, height: "100%",
                                  borderRadius: 3, background: color as string }} />
                  </div>
                </div>
              ))}
            </div>
          )}
          {run.error && <div style={{ color: "#f43f5e", fontSize: 12, marginTop: 4 }}>{run.error}</div>}
        </div>
      </section>
      <aside style={{ display: "flex", flexDirection: "column", gap: 12, padding: 14, overflow: "hidden",
                      borderLeft: "1px solid rgba(148,163,184,0.12)" }}>
        <Link
          href="/about"
          style={{ textAlign: "center", padding: 9, borderRadius: 10, fontWeight: 700, fontSize: 13,
                   textDecoration: "none", color: "#e2e8f0", border: "1px solid rgba(167,139,250,0.5)",
                   background: "rgba(167,139,250,0.12)" }}
        >
          📘 How it works · concepts · tech stack
        </Link>
        <Controls params={params} setParams={setParams} onRun={() => run.start(params)} status={run.status} />
        <div style={{ overflowY: "auto", display: "flex", flexDirection: "column", gap: 12, flex: 1 }}>
          <CarTable evs={run.evs} frame={run.frame} prediction={run.prediction} done={run.done} meta={run.meta} />
          <AgentLog log={run.log} meta={run.meta} />
        </div>
      </aside>
    </main>
  );
}
