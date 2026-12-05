import SmokeScene from "@/components/SmokeScene";

export default function Home() {
  return (
    <main className="relative h-screen w-screen bg-slate-950 text-slate-100">
      <div className="absolute left-6 top-6 z-10">
        <h1 className="text-xl font-semibold">GridWise-X</h1>
        <p className="text-sm text-slate-400">Phase 1 smoke test: 3D rendering check</p>
      </div>
      <SmokeScene />
    </main>
  );
}
