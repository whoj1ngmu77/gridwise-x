// "How it works" page: the project in plain words, the curriculum mapping, a step-by-step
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
  ["curriculum", "Curriculum map"],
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

type Status = "Applied" | "Related" | "Not used";
const STATUS_COLOR: Record<Status, string> = { Applied: C.green, Related: C.amber, "Not used": "#64748b" };

const MODULES: { m: string; title: string; items: [string, Status, string][] }[] = [
  {
    m: "Module 1",
    title: "Introduction to AI",
    items: [
      ["Agents: structure, behaviour, rationality", "Applied",
        "Five agents, each with one job, exchanging typed messages; the Coordinator acts rationally by choosing the plan with the best objective value."],
      ["Environment and its properties", "Applied",
        "Partially observable (true departure is hidden), stochastic (drivers are noisy), sequential, dynamic, discrete-time (5-min steps) and multi-agent."],
      ["Simple reflex agents", "Applied",
        "Grid Guardian: condition → action rule (all limits E1–E4 OK → approve, else reject). EV Agent: warns when laxity < 0."],
      ["Goal-based agents", "Applied", "Each EV has a goal: reach its target state of charge before it leaves."],
      ["Utility-based agents", "Applied",
        "The Coordinator maximises a utility (minimises a weighted cost: unmet energy ≫ fairness ≫ grid energy ≫ peak)."],
    ],
  },
  {
    m: "Module 2",
    title: "Problem Solving and Search",
    items: [
      ["State space search", "Related",
        "Each step the system state is (SoC of every car, time, deadlines); the planner searches for the best sequence of charging actions over the horizon."],
      ["Local search / hill-climbing", "Related",
        "The LP solver (simplex inside CBC) moves from corner to better corner of the feasible region; because an LP is convex, the local optimum is the global one."],
      ["BFS, DFS, A*, alpha-beta", "Not used",
        "The scheduling problem is continuous (kW values), so it is solved as an LP rather than by tree search."],
    ],
  },
  {
    m: "Module 3",
    title: "Overview of Machine Learning",
    items: [
      ["Regression", "Applied", "Predicting how long a driver actually stays (a number), from arrival-time data."],
      ["Supervised learning", "Applied", "Trained on 5,000 synthetic sessions where the true departure is known."],
      ["Data preprocessing", "Applied",
        "Feature choice (arrival hour, weekday, declared stay, energy), log-ratio target, separate train / calibration / test sets."],
      ["Underfitting and overfitting", "Applied",
        "Min 20 samples per leaf; tested on unseen data; the LP fix was tuned on scenarios 0–29 and judged only on fresh scenarios 1000–1099."],
      ["Classification", "Related", "Not a model here, but the Grid Guardian's approve/reject is a rule-based two-class decision."],
      ["Reinforcement learning", "Not used", "Planning uses an explicit model (LP) instead of learning by trial and error."],
    ],
  },
  {
    m: "Module 4",
    title: "Supervised and Unsupervised Methods",
    items: [
      ["Random forest", "Applied", "200 decision trees averaged together predict the departure; permutation importance explains which inputs matter."],
      ["Decision tree", "Applied", "The building block of the random forest."],
      ["SVM, Naïve Bayes, linear/logistic regression, K-means, PCA", "Not used",
        "Not needed for this problem; the random forest handles the non-linear driver behaviour."],
    ],
  },
  {
    m: "Module 5",
    title: "AI & ML in Electrical Systems",
    items: [
      ["Demand side management", "Applied", "Shifting and sharing EV charging load under a 20 kW grid limit — the core of the project."],
      ["Renewable energy integration", "Applied", "15 kW of solar is used first; grid only covers the rest (no export)."],
      ["Battery management", "Applied", "State of charge, charging efficiency (AC 90 %, DC 93 %), charger/vehicle power limits, no overcharging."],
      ["Load / generation forecasting", "Related",
        "Forecasting when demand disappears (departure) is a form of demand forecasting; solar uses a simple persistence forecast."],
      ["Fault identification", "Related", "The Grid Guardian detects any limit violation and triggers a safe fallback (rule-based, not ML)."],
      ["EV motor control", "Not used", "The project is about charging, not driving."],
    ],
  },
  {
    m: "Module 6",
    title: "Contemporary Issues",
    items: [
      ["Uncertainty quantification", "Applied", "Conformal prediction gives time windows that are right ~90 % of the time instead of a single guess."],
      ["Responsible and reproducible AI", "Applied",
        "Every result is labelled SIMULATED, the solver is pinned (D9), decisions are logged, and failures are reported honestly."],
    ],
  },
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

        <Section
          id="curriculum"
          title="Curriculum concepts used"
          sub="AI and ML for Electrical Systems — what each module contributes. Honest labels: Applied = implemented in the code; Related = conceptually connected; Not used = not part of this project."
        >
          <div style={{ display: "flex", gap: 14, marginBottom: 14, fontSize: 13 }}>
            {(Object.keys(STATUS_COLOR) as Status[]).map((s) => (
              <span key={s} style={{ color: STATUS_COLOR[s] }}>● {s}</span>
            ))}
          </div>
          <div style={{ display: "grid", gap: 14 }}>
            {MODULES.map((mod) => (
              <div key={mod.m} style={card}>
                <div style={{ fontWeight: 800, marginBottom: 10 }}>
                  <span style={{ color: C.violet }}>{mod.m}</span> · {mod.title}
                </div>
                {mod.items.map(([concept, status, how]) => (
                  <div key={concept} style={{ display: "grid", gridTemplateColumns: "230px 90px 1fr", gap: 12,
                                               padding: "8px 0", borderTop: "1px solid rgba(148,163,184,0.1)",
                                               fontSize: 14 }}>
                    <div style={{ fontWeight: 600 }}>{concept}</div>
                    <div style={{ color: STATUS_COLOR[status], fontSize: 12, fontWeight: 700 }}>{status}</div>
                    <div style={{ color: C.muted }}>{how}</div>
                  </div>
                ))}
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
