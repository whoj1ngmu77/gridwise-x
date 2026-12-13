"use client";

// Controls, per-car status (with the prediction interval the scheduler used) and the agent log.

import { useEffect, useRef } from "react";

import type { Status } from "../lib/useRun";
import {
  type Done,
  type EVSpec,
  type Estimate,
  type Frame,
  type LogEntry,
  type Meta,
  METHODS,
  type RunParams,
  fmtH,
} from "../lib/types";

const card: React.CSSProperties = {
  background: "rgba(15,23,42,0.7)",
  border: "1px solid rgba(148,163,184,0.15)",
  borderRadius: 12,
  padding: 14,
};
const label: React.CSSProperties = { fontSize: 11, color: "#94a3b8", textTransform: "uppercase" };
const LEVEL_COLOR = { info: "#94a3b8", warning: "#fbbf24", critical: "#f43f5e" };
const AGENT_COLOR: Record<string, string> = {
  Coordinator: "#a78bfa",
  "Grid Guardian": "#34d399",
  Prediction: "#22d3ee",
  EV: "#fbbf24",
};

export function Controls({
  params,
  setParams,
  onRun,
  status,
}: {
  params: RunParams;
  setParams: (p: RunParams) => void;
  onRun: () => void;
  status: Status;
}) {
  const busy = status === "connecting" || status === "running";
  return (
    <div style={card}>
      <div style={label}>Method</div>
      <select
        value={params.method}
        onChange={(e) => setParams({ ...params, method: e.target.value })}
        style={{ width: "100%", margin: "4px 0 12px", padding: 6, borderRadius: 8,
                 background: "#020617", color: "#e2e8f0", border: "1px solid #334155" }}
      >
        {METHODS.map((m) => (
          <option key={m}>{m}</option>
        ))}
      </select>
      <div style={label}>
        Driver unpredictability <span style={{ textTransform: "none" }}>σ = {params.sigma.toFixed(1)}</span>
      </div>
      <input
        type="range" min={0} max={0.4} step={0.1} value={params.sigma}
        onChange={(e) => setParams({ ...params, sigma: Number(e.target.value) })}
        style={{ width: "100%", accentColor: "#22d3ee" }}
      />
      <div style={{ display: "flex", gap: 10, marginTop: 8 }}>
        <label style={{ flex: 1 }}>
          <div style={label}>Scenario seed</div>
          <input
            type="number" min={0} value={params.seed}
            onChange={(e) => setParams({ ...params, seed: Math.max(0, Number(e.target.value)) })}
            style={{ width: "100%", padding: 6, borderRadius: 8, background: "#020617",
                     color: "#e2e8f0", border: "1px solid #334155" }}
          />
        </label>
        <label style={{ flex: 1 }}>
          <div style={label}>Speed (steps/s)</div>
          <input
            type="number" min={1} max={60} value={params.steps_per_s}
            onChange={(e) => setParams({ ...params, steps_per_s: Number(e.target.value) || 6 })}
            style={{ width: "100%", padding: 6, borderRadius: 8, background: "#020617",
                     color: "#e2e8f0", border: "1px solid #334155" }}
          />
        </label>
      </div>
      <button
        onClick={onRun}
        style={{ width: "100%", marginTop: 12, padding: 10, borderRadius: 10, border: 0,
                 fontWeight: 700, cursor: "pointer", color: "#020617",
                 background: "linear-gradient(90deg,#22d3ee,#a78bfa)" }}
      >
        {busy ? "Restart run" : "Run simulation"}
      </button>
    </div>
  );
}

export function CarTable({
  evs, frame, prediction, done, meta,
}: {
  evs: EVSpec[];
  frame: Frame | null;
  prediction: Record<string, Estimate> | null;
  done: Done | null;
  meta: Meta | null;
}) {
  if (!frame) return null;
  return (
    <div style={card}>
      <div style={{ ...label, textTransform: "none", marginBottom: 8 }}>
        t = {fmtH(frame.t_h)} · step {frame.k + 1}/{meta?.n_steps ?? "?"}
      </div>
      {evs.map((ev) => {
        const car = frame.cars[ev.ev_id];
        const est = prediction?.[ev.ev_id];
        const actual = done?.actual_departure_h[ev.ev_id];
        const outcome = done?.outcomes[ev.ev_id];
        return (
          <div key={ev.ev_id} style={{ marginBottom: 10, fontSize: 12 }}>
            <div style={{ display: "flex", justifyContent: "space-between" }}>
              <span>
                <b>{ev.ev_id}</b>{" "}
                <span style={{ color: ev.charger_type === "DC" ? "#a78bfa" : "#22d3ee" }}>
                  {ev.charger_type}
                </span>{" "}
                {car.present ? "" : <span style={{ color: "#64748b" }}>(not parked)</span>}
              </span>
              <span>
                {car.soc_pct.toFixed(0)}% → {ev.target_soc_pct.toFixed(0)}% ·{" "}
                {car.power_kw.toFixed(1)} kW
              </span>
            </div>
            <div style={{ height: 6, background: "#1e293b", borderRadius: 3, marginTop: 3, position: "relative" }}>
              <div style={{ width: `${car.soc_pct}%`, height: "100%", borderRadius: 3,
                            background: "linear-gradient(90deg,#f43f5e,#f59e0b,#34d399)" }} />
              <div style={{ position: "absolute", left: `${ev.target_soc_pct}%`, top: -2,
                            width: 2, height: 10, background: "#e2e8f0" }} />
            </div>
            <div style={{ color: "#94a3b8", marginTop: 3 }}>
              declared leave {fmtH(ev.declared_departure_h)}
              {est && (
                <> · predicted {fmtH(est.lower_h)}–{fmtH(est.upper_h)} ({Math.round(est.coverage_target * 100)}%)</>
              )}
              {actual !== undefined && (
                <span style={{ color: "#e2e8f0" }}> · actual {fmtH(actual)}</span>
              )}
              {outcome && (
                <span style={{ color: outcome.met_target ? "#34d399" : "#f43f5e" }}>
                  {" "}· {outcome.met_target ? "target met" : `${outcome.unmet_kwh.toFixed(1)} kWh short`}
                </span>
              )}
            </div>
          </div>
        );
      })}
      {done && (
        <div style={{ borderTop: "1px solid #1e293b", paddingTop: 8, fontSize: 12 }}>
          Unmet <b>{done.metrics.unmet_kwh.toFixed(2)} kWh</b> · EVs met{" "}
          <b>{done.metrics.ev_met_pct.toFixed(0)}%</b> · peak grid{" "}
          <b>{done.metrics.peak_grid_kw.toFixed(1)} kW</b> · Jain{" "}
          <b>{done.metrics.jain_index.toFixed(3)}</b>
        </div>
      )}
    </div>
  );
}

export function AgentLog({ log, meta }: { log: LogEntry[]; meta: Meta | null }) {
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => {
    end.current?.scrollIntoView({ block: "nearest" });
  }, [log.length]);
  return (
    <div style={{ ...card, flexShrink: 0, height: 260, overflowY: "auto", fontFamily: "var(--font-geist-mono), monospace" }}>
      <div style={{ ...label, marginBottom: 6 }}>Agent log</div>
      {meta && !meta.agent_log && (
        <div style={{ color: "#64748b", fontSize: 12 }}>
          {meta.method} is a baseline rule with no agents, so there is no log for this run.
        </div>
      )}
      {log.map((e, i) => (
        <div key={i} style={{ fontSize: 11, lineHeight: 1.45, color: LEVEL_COLOR[e.level] ?? "#94a3b8" }}>
          <span style={{ color: "#475569" }}>[{String(e.k).padStart(3, "0")}]</span>{" "}
          <span style={{ color: AGENT_COLOR[e.agent] ?? "#e2e8f0" }}>{e.agent}</span>: {e.text}
        </div>
      ))}
      <div ref={end} />
    </div>
  );
}
