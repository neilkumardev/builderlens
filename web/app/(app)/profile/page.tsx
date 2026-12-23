import { Card, Empty, Evidence, Habits, Score, Title, pct } from "@/components/ui";
import { getProfile } from "@/lib/profile";
import type { Archetype } from "@/lib/types";

function Arch({ a, rank }: { a: Archetype; rank: string }) {
  return (
    <Card>
      <div className="text-xs text-muted">{rank} archetype · fit {pct(a.fit)}</div>
      <h2 className="mt-1 text-2xl">{a.name}</h2>
      <p className="text-sm text-muted">{a.description}</p>
      <ul className="mt-3 space-y-1 text-sm">
        {a.evidence?.map((e) => <li key={e.label} className="flex justify-between gap-3"><span>{e.label}</span><span className="font-mono">{e.value <= 1 ? pct(e.value) : e.value}</span></li>)}
      </ul>
    </Card>
  );
}

export default async function Profile() {
  const p = await getProfile();
  if (!p) return <><Title>Builder profile</Title><Empty /></>;
  const { primary, secondary, status } = p.archetypes;
  return (
    <>
      <Title sub="Habit rates are counted from what happened in your sessions. 0–100 scores appear only with model analysis.">Builder profile</Title>
      {p.narrative && <Card className="mb-4"><p>{p.narrative.summary}</p><p className="mt-2 text-xs text-muted">Model-written summary of the aggregated findings.</p></Card>}
      <Card title="Work habits" className="mb-4"><Habits items={p.habits ?? []} detail /></Card>
      {p.method.analyzer === "rules" && primary && <p className="mb-2 text-xs text-muted">Archetypes are a rough guess: they rest partly on wording cues.</p>}
      <div className="grid gap-4 lg:grid-cols-2">
        {primary ? <Arch a={primary} rank="Primary" /> : <Card><p className="text-sm text-muted">{status === "insufficient_evidence" ? `Archetypes need at least ${p.archetypes.needed_sessions} sessions.` : "No archetype fits clearly yet."}</p></Card>}
        {secondary && <Arch a={secondary} rank="Secondary" />}
      </div>
      {Object.entries(p.dimensions).map(([k, d]) => (
        <Card key={k} className="mt-4">
          <Score d={d} />
          <div className="mt-3 grid gap-4 text-sm sm:grid-cols-2">
            <div><h3 className="font-semibold">{d.score === null ? "Spotted" : "Strengths"}</h3>
              {d.strengths?.length ? d.strengths.map((s) => <div key={s.signal}>+ {s.label} <span className="text-muted">({s.sessions} sessions)</span></div>) : <div className="text-muted">None observed.</div>}</div>
            <div><h3 className="font-semibold">To improve</h3>
              {d.improvements?.length ? d.improvements.map((s) => <div key={s.signal}><span className="text-warn">−</span> {s.label} <span className="text-muted">({s.sessions} sessions)</span></div>) : <div className="text-muted">None observed.</div>}</div>
          </div>
          <details className="mt-3"><summary className="cursor-pointer text-sm text-muted">{d.score === null ? "Examples to check" : "Supporting evidence"} ({d.evidence?.length ?? 0} of {d.observations})</summary>
            <div className="mt-3"><Evidence items={d.evidence ?? []} /></div></details>
        </Card>
      ))}
    </>
  );
}
