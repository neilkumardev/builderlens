import { notFound } from "next/navigation";
import { Card, Habits, Score, Stat, Title } from "@/components/ui";
import { API_URL } from "@/lib/config";
import type { Archetype, Dimension, Habit } from "@/lib/types";

type Shared = { demo: boolean; created_at: string; analyzer: string; metrics: { sessions: number; repositories: number; active_days: number }; dimensions: Record<string, Dimension>; habits?: Habit[]; archetypes: { primary: Archetype | null; secondary: Archetype | null } };

export const metadata = { robots: { index: false, follow: false } };

export default async function Share({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const res = await fetch(`${API_URL}/shared/${encodeURIComponent(id)}`, { cache: "no-store" });
  if (!res.ok) notFound();
  const r: Shared = await res.json();
  const name = [r.archetypes.primary, r.archetypes.secondary].filter(Boolean).map((a) => a!.name).join(" · ");
  return (
    <main className="mx-auto max-w-2xl px-4 py-10">
      <Title sub={`Shared BuilderLens summary · ${r.created_at.slice(0, 10)} · analyzer ${r.analyzer}${r.demo ? " · demonstration data" : ""}`}>{name || "Builder summary"}</Title>
      <div className="mb-4 grid grid-cols-3 gap-3">
        <Stat label="Sessions" value={r.metrics.sessions} /><Stat label="Repositories" value={r.metrics.repositories} /><Stat label="Active days" value={r.metrics.active_days} />
      </div>
      <Card title="Work habits"><Habits items={(r.habits ?? []).map((h) => ({ ...h, by: {} }))} /></Card>
      {Object.values(r.dimensions).some((d) => d.score !== null) && <Card className="mt-4">{Object.entries(r.dimensions).map(([k, d]) => <Score key={k} d={d} />)}</Card>}
      <p className="mt-4 text-xs text-muted">Self-reported from the owner&apos;s own session history. Not a certification.</p>
    </main>
  );
}
