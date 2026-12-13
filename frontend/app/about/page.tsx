// "How it works" page: the project in plain words, the AI/ML concepts applied, the tech stack, a step-by-step
// walk-through of one run, and a glossary of every term the simulator shows.
// Result numbers are copied from data/experiments/*.txt and are SIMULATED.

import Link from "next/link";

const C = {
  bg: "radial-gradient(circle at 15% 0%, #1e1b4b 0%, #060912 50%)",
  card: "rgba(15,23,42,0.72)",
  border: "1px solid rgba(148,163,184,0.15)",
  text: "#e2e8f0",
  muted: "#94a3b8",
  cyan: "#22d3ee",
  violet: "#a78bfa",
  pink: "#f472b6",
  green: "#34d399",
  amber: "#fbbf24",
};

const card: React.CSSProperties = {
  background: C.card,
  border: C.border,
  borderRadius: 16,
  padding: 20,
};

const h2: React.CSSProperties = {
  fontSize: 24,
  fontWeight: 800,
  margin: "0 0 6px",
  background: `linear-gradient(90deg, ${C.cyan}, ${C.violet})`,
  WebkitBackgroundClip: "text",
  color: "transparent",
};

const NAV = [
  ["simple", "In simple words"],
  ["agents", "Agents"],
  ["concepts", "Concepts applied"],
  ["stack", "Tech stack"],
  ["steps", "Step by step"],
  ["terms", "Terms"],
  ["results", "Results"],
];

const PARTS = [
  ["🔋", "Simulator", "Charges 5 EVs in 5-minute steps and checks the electrical limits every step."],
  ["🔮", "Predictor", "A Random Forest guesses when each driver really leaves, with a 90% time window."],
  ["🧮", "Optimizer", "A linear program plans who charges when, using the early end of that window."],
  ["🤖", "Agents", "EV, Prediction, Solar and Grid Guardian agents talk to a Coordinator; unsafe plans are rejected."],
];

type Agent = { icon: string; name: string; kind: string; sees: string; does: string; says?: string };

const AGENTS: Agent[] = [
  {
    icon: "🚗", name: "EV Agent (one per car)", kind: "Goal-based agent",
    sees: "Its own car: battery state of charge, target, charger limit and its deadline.",
    does: "Reports how much energy is still needed and its laxity — the spare minutes before it would be too late even at full power. Raises a warning when laxity goes negative.",
    says: "EV-1 cannot finish by its conservative deadline: laxity -12.0 min, 3.40 kWh still needed",
  },
  {
    icon: "🔮", name: "Prediction Agent", kind: "Learning agent (ML model)",
    sees: "Only what is known at arrival: arrival hour, weekday, declared stay and energy needed — never the real departure.",
    does: "Runs the Random Forest + conformal model once per car and returns a 90 % departure window (early, likely, late). If no calibrated model exists it falls back to a wide default window and flags it.",
    says: "EV-2 still parked past its estimate: tau->nu, nu->horizon",
  },
  {
    icon: "☀️", name: "Renewable Agent", kind: "Reporting agent",
    sees: "The solar plant.",
    does: "Reports how much solar power is available this step (a fixed 15 kW profile in this version) so the plan uses solar before grid.",
  },
  {
    icon: "🧠", name: "Coordinator", kind: "Utility-based agent",
    sees: "Every message above, plus the 20 kW grid limit.",
    does: "Turns windows into deadlines, solves the LP every 5 minutes for the best charging plan, sends it to the Guardian, and switches to the EDF backup if the LP fails or the plan is rejected. Logs every decision with real numbers.",
    says: "LP Optimal in 3 ms: EV-3 22.0 kW, EV-5 13.0 kW; grid 20.0 kW, solar 15.0 of 15.0 kW",
  },
  {
    icon: "🛡️", name: "Grid Guardian", kind: "Simple reflex agent",
    sees: "The proposed plan.",
    does: "Checks four electrical rules before anything is applied — E1 charger/vehicle limits, E2 power balance, E3 grid 0–20 kW with no export, E4 solar ≤ available — then approves, or rejects with the reasons.",
    says: "approved: E1-E4 satisfied",
  },
];

const FLOW = ["🚗 EV Agents", "🔮 Prediction", "☀️ Renewable", "🧠 Coordinator", "🛡️ Grid Guardian", "⚡ Chargers"];

const CONCEPTS: [string, string][] = [
  ["Intelligent agents", "Five agents with one job each (EV, Prediction, Renewable, Grid Guardian, Coordinator) that exchange typed messages."],
  ["Utility-based agent", "The Coordinator picks the plan with the best utility: least unmet energy first, then fairness, grid energy and peak."],
  ["Goal-based agents", "Every EV agent has a goal — reach its target charge before its driver leaves — and reports how much slack (laxity) it has."],
  ["Simple reflex agent", "The Grid Guardian applies condition → action rules: every limit satisfied → approve, any violation → reject and fall back."],
  ["Task environment analysis", "Partially observable (true departure hidden), stochastic, sequential, dynamic, discrete-time and multi-agent."],
  ["Optimisation as search", "A linear program searches all feasible charging schedules for the best one; the simplex solver climbs to the optimum."],
  ["Supervised learning — regression", "Predicts how long each driver will really stay, learned from 5,000 labelled sessions."],
  ["Random forest & decision trees", "200 trees averaged into one prediction; permutation importance shows which inputs matter."],
  ["Data preprocessing", "Feature selection, a log-ratio target, and separate train / calibration / test sets."],
  ["Controlling overfitting", "Minimum leaf size, evaluation on unseen data, and tuning on one set of scenarios while judging on a fresh set."],
  ["Uncertainty quantification", "Conformal prediction turns one guess into a time window that is right about 90 % of the time."],
  ["Demand side management", "EV charging load is shifted and shared to stay under a 20 kW grid limit."],
  ["Renewable energy integration", "15 kW of solar is used first; the grid only covers what is left, with no export."],
  ["Battery management", "State of charge, AC/DC charging efficiency, charger and vehicle power limits, and no overcharging."],
  ["Demand forecasting", "Forecasting when each car's demand disappears (its departure) drives the whole schedule."],
  ["Fault detection & safe fallback", "Any electrical violation is caught before it is applied and replaced by a safe EDF schedule, and logged."],
];

const STACK: [string, string[]][] = [
  ["Machine learning", ["Python 3.12", "scikit-learn (Random Forest, permutation importance)", "NumPy", "pandas"]],
  ["Optimisation", ["PuLP (linear programming)", "CBC solver (pinned for reproducibility)", "HiGHS (optional)"]],
  ["Backend & API", ["FastAPI", "Uvicorn", "Pydantic (typed agent messages)", "REST + WebSocket streaming"]],
  ["Frontend", ["Next.js 16 (App Router, Turbopack)", "React 19", "TypeScript"]],
  ["3D visualisation", ["Three.js", "React Three Fiber", "drei (sky, shadows, camera controls)"]],
  ["Quality & tooling", ["pytest (180+ tests)", "Ruff", "ESLint", "conda", "Git & GitHub"]],
];

const STEPS = [
  ["Pick a scenario", "σ and seed define the day: 5 cars with random batteries, charge needs and declared leave times. The method decides how they are charged."],
  ["Cars arrive", "Each car plugs into a bay: the two neediest cars get the DC 50 kW chargers, the rest AC 22 kW."],
  ["Predict departures", "The Prediction Agent gives each car a 90 % window, e.g. “leaves between 1:18 and 2:14”. The real time stays hidden."],
  ["Set deadlines", "The early end of the window becomes the safe (conservative) deadline; the middle is the nominal one."],
  ["Plan", "Every 5 minutes the Coordinator solves the LP: “how many kW does each car get, now and later?” Solar is used before grid."],
  ["Check", "The Grid Guardian verifies the plan: charger limits, 20 kW grid cap, solar available, no overcharging. Unsafe → EDF fallback."],
  ["Charge & repeat", "Only the first 5 minutes of the plan are applied, then everything is re-planned with fresh information (MPC)."],
  ["Adapt", "If a car stays past its window, its deadlines are pushed later (logged as “still parked past its estimate”)."],
  ["Score", "When every car has left: energy still missing (unmet kWh), % of cars that reached target, fairness, peak grid."],
];

const TERMS: [string, string][] = [
  ["Method", "The charging strategy being tested (see the method list below)."],
  ["σ (sigma)", "How unpredictable drivers are. 0 = they leave roughly when they said (only a small per-type bias); 0.4 = very unpredictable. The predictor was trained at σ = 0.2."],
  ["Seed", "A number that fixes the random day. Same seed + same σ = exactly the same cars and departures, so methods can be compared fairly."],
  ["Speed (steps/s)", "Playback speed only. One step = 5 simulated minutes; it does not change results."],
  ["SoC", "State of charge: how full the battery is, in %. The white tick on each bar is the target."],
  ["kW vs kWh", "kW = power right now (how fast); kWh = energy (how much)."],
  ["AC / DC bay", "AC chargers give up to 22 kW (90 % efficient); DC fast chargers up to 50 kW (93 %)."],
  ["Declared leave", "When the driver said they would leave."],
  ["Predicted window", "The predictor's 90 % time window for the real departure."],
  ["Actual leave", "When the driver really left. Hidden from every method; shown only after the run ends."],
  ["Unmet kWh", "Energy cars still needed when they left. Lower is better — the main score."],
  ["EVs met %", "Share of cars that reached their target before leaving."],
  ["Jain index", "Fairness from 0 to 1. 1 = every car got the same share of what it needed."],
  ["Peak grid", "The highest grid power drawn (limit 20 kW)."],
  ["Grid / Solar bars", "Power drawn from the grid (max 20 kW) and from solar (max 15 kW) this step."],
  ["LP Optimal", "The optimizer found the best plan for this step (with solve time in ms)."],
  ["Grid Guardian approved", "The plan passed all electrical checks E1–E4."],
  ["Fallback", "If the LP fails or a plan is rejected, the simple EDF rule is used for that step and it is logged."],
  ["Replay", "The run is computed once by the real engine, then streamed step by step. Nothing is scripted."],
  ["SIMULATED", "Synthetic scenarios, not real hardware or real chargers."],
];

const METHODS: [string, string][] = [
  ["B1-uncontrolled", "Every car asks for full power; if the total is too high, everyone is scaled down by the same factor."],
  ["B2-equal-share", "Available power is split equally between parked cars."],
  ["B3-EDF", "Earliest Deadline First: the car leaving soonest (by declared time) charges first."],
  ["LP-D", "Optimizer using the declared departure times."],
  ["LP-U", "Optimizer + agents using the predicted 90 % window (uncertainty-aware)."],
  ["LP-U+u2.0", "LP-U plus an urgency term that serves earlier deadlines first (default; decision D11)."],
  ["LP-P / LP-O", "Experiment-only: LP-P uses the point prediction without a window; LP-O is an oracle that knows the true departure (best possible)."],
];

const RESULTS: [string, string, string][] = [
  ["B3-EDF", "9.39", "11.34"],
  ["LP-D", "11.89", "—"],
  ["LP-P", "11.57", "—"],
  ["LP-U", "10.46", "12.09"],
  ["LP-U+u2.0", "—", "11.38"],
  ["LP-O (oracle)", "8.88", "—"],
];

function Section({ id, title, sub, children }: { id: string; title: string; sub?: string; children: React.ReactNode }) {
  return (
    <section id={id} style={{ marginTop: 48, scrollMarginTop: 80 }}>
      <h2 style={h2}>{title}</h2>
      {sub && <p style={{ color: C.muted, margin: "0 0 18px", fontSize: 14 }}>{sub}</p>}
      {children}
    </section>
  );
}

export default function About() {
  return (
    <main style={{ minHeight: "100vh", background: C.bg, color: C.text, fontSize: 15, lineHeight: 1.6 }}>
      <nav
        style={{
          position: "sticky", top: 0, zIndex: 10, display: "flex", gap: 18, alignItems: "center",
          padding: "14px 28px", background: "rgba(6,9,18,0.8)", backdropFilter: "blur(10px)",
          borderBottom: C.border, fontSize: 13, flexWrap: "wrap",
        }}
      >
        <Link href="/" style={{ color: C.cyan, fontWeight: 700, textDecoration: "none" }}>
          ← Simulator
        </Link>
        {NAV.map(([id, label]) => (
          <a key={id} href={`#${id}`} style={{ color: C.muted, textDecoration: "none" }}>
            {label}
          </a>
        ))}
      </nav>

      <div style={{ maxWidth: 980, margin: "0 auto", padding: "36px 24px 80px" }}>
        <header>
          <div style={{ fontSize: 40, fontWeight: 900, letterSpacing: 0.5,
                        background: `linear-gradient(90deg, ${C.cyan}, ${C.violet}, ${C.pink})`,
                        WebkitBackgroundClip: "text", color: "transparent" }}>
            GridWise-X
          </div>
          <p style={{ fontSize: 18, color: C.muted, margin: "4px 0 0" }}>
            An uncertainty-aware, multi-agent AI system for EV charging under a limited grid and solar
            supply. All results are SIMULATED.
          </p>
        </header>

        <Section id="simple" title="The project in simple words">
          <div style={{ ...card, marginBottom: 16 }}>
            <p style={{ margin: 0 }}>
              A charging hub has <b>5 electric cars</b> but only <b>20 kW from the grid + 15 kW of solar</b> —
              not enough to charge everyone at full speed. Someone has to decide <b>who charges, how fast, and
              when</b>. The catch: drivers say when they will leave, but they are often wrong. A car whose driver
              leaves early with an empty battery is a failure.
            </p>
            <p style={{ margin: "12px 0 0" }}>
              GridWise-X <b>predicts a time window</b> for each departure instead of trusting the driver, then
              <b> plans charging around the early end of that window</b>, re-planning every 5 minutes, with a
              safety agent checking every decision.
            </p>
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))", gap: 14 }}>
            {PARTS.map(([icon, name, text]) => (
              <div key={name} style={card}>
                <div style={{ fontSize: 26 }}>{icon}</div>
                <div style={{ fontWeight: 700, margin: "6px 0 4px" }}>{name}</div>
                <div style={{ color: C.muted, fontSize: 14 }}>{text}</div>
              </div>
            ))}
          </div>
        </Section>

        <Section id="agents" title="The agents and what each one does" sub="Every 5 minutes they exchange typed messages; every log line is built from real values.">
          <div style={{ ...card, display: "flex", flexWrap: "wrap", alignItems: "center", gap: 8, marginBottom: 14,
                        fontSize: 13 }}>
            {FLOW.map((f, i) => (
              <span key={f} style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <span style={{ padding: "4px 10px", borderRadius: 999, border: "1px solid rgba(167,139,250,0.4)",
                               background: "rgba(167,139,250,0.1)" }}>{f}</span>
                {i < FLOW.length - 1 && <span style={{ color: C.muted }}>{i < 2 ? "+" : "→"}</span>}
              </span>
            ))}
          </div>
          <div style={{ display: "grid", gap: 12 }}>
            {AGENTS.map((a) => (
              <div key={a.name} style={card}>
                <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 8 }}>
                  <span style={{ fontSize: 24 }}>{a.icon}</span>
                  <span style={{ fontWeight: 800 }}>{a.name}</span>
                  <span style={{ fontSize: 12, color: C.cyan, border: "1px solid rgba(34,211,238,0.35)",
                                 borderRadius: 999, padding: "1px 8px" }}>{a.kind}</span>
                </div>
                <div style={{ fontSize: 14, color: C.muted }}>
                  <div><b style={{ color: C.text }}>Sees:</b> {a.sees}</div>
                  <div style={{ marginTop: 4 }}><b style={{ color: C.text }}>Does:</b> {a.does}</div>
                  {a.says && (
                    <div style={{ marginTop: 8, fontFamily: "monospace", fontSize: 12, color: C.text,
                                  background: "rgba(2,6,23,0.6)", borderRadius: 8, padding: "6px 10px" }}>
                      <span style={{ color: C.muted }}>example log ▸ </span>{a.says}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        </Section>

        <Section id="concepts" title="AI & ML concepts applied" sub="What is actually implemented in the code.">
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", gap: 12 }}>
            {CONCEPTS.map(([name, how]) => (
              <div key={name} style={{ ...card, padding: 16, display: "flex", gap: 12 }}>
                <span style={{ color: C.green, fontWeight: 800 }}>✓</span>
                <div>
                  <div style={{ fontWeight: 700 }}>{name}</div>
                  <div style={{ color: C.muted, fontSize: 14 }}>{how}</div>
                </div>
              </div>
            ))}
          </div>
        </Section>

        <Section id="stack" title="Tech stack">
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))", gap: 12 }}>
            {STACK.map(([layer, tools]) => (
              <div key={layer} style={{ ...card, padding: 16 }}>
                <div style={{ fontWeight: 800, color: C.violet, marginBottom: 8 }}>{layer}</div>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                  {tools.map((t) => (
                    <span key={t} style={{ fontSize: 12, padding: "3px 9px", borderRadius: 999,
                                           border: "1px solid rgba(34,211,238,0.35)",
                                           background: "rgba(34,211,238,0.08)", color: C.text }}>
                      {t}
                    </span>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </Section>

        <Section id="steps" title="What happens when you press Run" sub="One simulated day, step by step.">
          <div style={{ display: "grid", gap: 10 }}>
            {STEPS.map(([title, text], i) => (
              <div key={title} style={{ ...card, display: "flex", gap: 16, alignItems: "flex-start", padding: 16 }}>
                <div style={{ minWidth: 34, height: 34, borderRadius: 10, display: "grid", placeItems: "center",
                              fontWeight: 800, color: "#020617",
                              background: `linear-gradient(135deg, ${C.cyan}, ${C.violet})` }}>
                  {i + 1}
                </div>
                <div>
                  <div style={{ fontWeight: 700 }}>{title}</div>
                  <div style={{ color: C.muted, fontSize: 14 }}>{text}</div>
                </div>
              </div>
            ))}
          </div>
        </Section>

        <Section id="terms" title="Terms on the screen">
          <div style={{ ...card, marginBottom: 16 }}>
            <div style={{ fontWeight: 800, marginBottom: 8, color: C.cyan }}>Methods</div>
            {METHODS.map(([name, text]) => (
              <div key={name} style={{ display: "grid", gridTemplateColumns: "150px 1fr", gap: 12, padding: "6px 0",
                                       borderTop: "1px solid rgba(148,163,184,0.1)", fontSize: 14 }}>
                <code style={{ color: C.violet }}>{name}</code>
                <span style={{ color: C.muted }}>{text}</span>
              </div>
            ))}
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))", gap: 12 }}>
            {TERMS.map(([term, text]) => (
              <div key={term} style={{ ...card, padding: 14 }}>
                <div style={{ fontWeight: 700, color: C.text }}>{term}</div>
                <div style={{ color: C.muted, fontSize: 14 }}>{text}</div>
              </div>
            ))}
          </div>
        </Section>

        <Section
          id="results"
          title="What we found"
          sub="Mean unmet energy (kWh, lower is better) at σ = 0.2, 100 scenarios each. SIMULATED."
        >
          <div style={card}>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 160px 200px", fontSize: 14 }}>
              <div style={{ color: C.muted }}>Method</div>
              <div style={{ color: C.muted }}>Main experiment</div>
              <div style={{ color: C.muted }}>Fresh test (seeds 1000+)</div>
              {RESULTS.map(([m, a, b]) => (
                <div key={m} style={{ display: "contents" }}>
                  <div style={{ padding: "6px 0", borderTop: "1px solid rgba(148,163,184,0.1)" }}><code>{m}</code></div>
                  <div style={{ padding: "6px 0", borderTop: "1px solid rgba(148,163,184,0.1)" }}>{a}</div>
                  <div style={{ padding: "6px 0", borderTop: "1px solid rgba(148,163,184,0.1)" }}>{b}</div>
                </div>
              ))}
            </div>
          </div>
          <ul style={{ color: C.muted, fontSize: 14, marginTop: 14 }}>
            <li><span style={{ color: C.green }}>✓</span> Using the prediction <b>window</b> beats trusting the driver and beats a single best guess, and the gain grows as drivers get less predictable.</li>
            <li><span style={{ color: C.green }}>✓</span> The urgency fix (LP-U+u2.0) significantly improves LP-U and is statistically on par with EDF on unseen scenarios.</li>
            <li><span style={{ color: C.amber }}>!</span> The simple EDF rule is still slightly ahead on “% of cars at target”. Reported as is.</li>
            <li><span style={{ color: C.green }}>✓</span> The optimizer solves in about 40 ms per 5-minute step, with zero fallbacks in 2,000 runs.</li>
          </ul>
        </Section>
      </div>
    </main>
  );
}
