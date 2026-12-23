import { ActivityChart } from "@/components/charts";
import { Bar, Card, Empty, Score, Stat, Title, num, pct } from "@/components/ui";
import { getProfile } from "@/lib/profile";

export default async function Overview() {
  const p = await getProfile();
  if (!p) return <><Title>Overview</Title><Empty /></>;
  const m = p.metrics;
  const total = Object.values(m.models).reduce((a, b) => a + b, 0) || 1;
  const arche = [p.archetypes.primary, p.archetypes.secondary].filter(Boolean).map((a) => a!.name).join(" · ");
  return (
    <>
      <Title sub={`${p.snapshot_count} report${p.snapshot_count > 1 ? "s" : ""} combined · latest analyzer: ${p.method.analyzer} · analysis version ${p.analysis_version}`}>
        {arche || "Your builder profile"}
      </Title>
      {p.demo && <p className="mb-4 rounded-md border border-warn px-3 py-2 text-sm text-warn">Demonstration data. These sessions are synthetic.</p>}
      {p.mixed_methods && <p className="mb-4 text-sm text-warn">Reports from different analyzers are combined here, so compare scores over time with care.</p>}
      {!!m.prompt_only_sessions && <p className="mb-4 text-sm text-muted">{m.prompt_only_sessions} of {m.sessions} sessions survive only as prompt history. They count towards activity and prompting, not planning, execution or engineering.</p>}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Sessions" value={num(m.sessions)} hint={`${m.active_days} active days`} />
        <Stat label="Repositories" value={m.repositories} />
        <Stat label="Coding agents" value={Object.keys(m.agents).length} hint={Object.keys(m.agents).join(", ")} />
        <Stat label="Prompts" value={num(m.prompts)} hint={`${m.active_hours} active hours`} />
      </div>
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card title="Five dimensions">{Object.entries(p.dimensions).map(([k, d]) => <Score key={k} d={d} />)}</Card>
        <Card title="Model distribution">
          {Object.entries(m.models).slice(0, 8).map(([name, n]) => (
            <div key={name} className="py-1.5">
              <div className="mb-1 flex justify-between gap-2 text-sm"><span className="truncate">{name}</span><span className="font-mono">{pct(n / total)}</span></div>
              <Bar value={n / total} label={`${name}: ${n} agent events`} />
            </div>
          ))}
          <p className="mt-2 text-xs text-muted">Share of recorded agent events, not of tokens or cost.</p>
        </Card>
      </div>
      <Card title="Sessions per day" className="mt-4">
        <ActivityChart data={m.activity} />
        <details className="mt-2 text-sm"><summary className="cursor-pointer text-muted">Show as table</summary>
          <table className="mt-2"><tbody>{m.activity.map((a) => <tr key={a.date}><td className="pr-6 font-mono">{a.date}</td><td>{a.sessions}</td></tr>)}</tbody></table>
        </details>
      </Card>
    </>
  );
}
