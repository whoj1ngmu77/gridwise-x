// Shapes of the backend messages (backend/app/live.py). All data are SIMULATED.

export type Car = { soc_pct: number; power_kw: number; present: boolean };

export type LogEntry = {
  k: number;
  agent: string;
  level: "info" | "warning" | "critical";
  text: string;
};

export type Frame = {
  k: number;
  t_h: number;
  grid_kw: number;
  solar_kw: number;
  curtailed_kw: number;
  cars: Record<string, Car>;
  log: LogEntry[];
};

export type EVSpec = {
  ev_id: string;
  capacity_kwh: number;
  initial_soc_pct: number;
  target_soc_pct: number;
  charger_type: "AC" | "DC";
  charger_rating_kw: number;
  vehicle_max_kw: number;
  efficiency: number;
  arrival_h: number;
  declared_departure_h: number;
};

export type Estimate = {
  ev_id: string;
  lower_h: number;
  point_h: number;
  upper_h: number;
  coverage_target: number;
  n_calib: number;
  fallback_used: boolean;
};

export type Meta = {
  method: string;
  sigma: number;
  seed: number;
  grid_kw: number;
  solar_kw: number;
  dt_h: number;
  n_steps: number;
  solver: string | null;
  fallbacks: number;
  mode: "replay";
  data: "SIMULATED";
  agent_log: boolean;
};

export type Outcome = {
  ev_id: string;
  requested_kwh: number;
  delivered_kwh: number;
  unmet_kwh: number;
  final_soc_pct: number;
  met_target: boolean;
};

export type Done = {
  outcomes: Record<string, Outcome>;
  metrics: Record<string, number>;
  actual_departure_h: Record<string, number>;
};

export type RunParams = { method: string; sigma: number; seed: number; steps_per_s: number };

// Must match METHODS in backend/app/live.py (default first, decision D11).
export const METHODS = [
  "LP-U+u2.0",
  "LP-U",
  "LP-D",
  "B3-EDF",
  "B2-equal-share",
  "B1-uncontrolled",
] as const;

export const fmtH = (h: number) => {
  const m = Math.round(h * 60);
  return `${Math.floor(m / 60)}:${String(m % 60).padStart(2, "0")}`;
};
