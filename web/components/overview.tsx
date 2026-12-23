import Link from "next/link";
import { ActivityChart } from "@/components/charts";
import { Bar, Card, Held, Score, num, pct } from "@/components/ui";
import type { Habit, Report } from "@/lib/types";

const kicker = "text-xs font-semibold uppercase tracking-[0.16em]";

function HabitRow({ h }: { h: Habit }) {
  const weak = h.rate !== null && h.rate < 0.5;
  return (
    <li className="grid grid-cols-[1fr_auto] items-center gap-x-5 gap-y-2 border-t border-line py-4 sm:grid-cols-[13rem_1fr_4.5rem]">
      <div>
        <div className="font-display text-lg leading-snug">{h.label}</div>
        <div className="text-xs text-muted">{h.done} of {h.chances} chances</div>
      </div>
      <div className="order-last col-span-2 sm:order-none sm:col-span-1">
        {h.rate === null
          ? <p className="text-xs text-muted">Not enough chances yet for a rate</p>
          : <div className="h-2 rounded-full bg-line/60"><div className={`h-full rounded-full ${weak ? "bg-warn" : "bg-accent"}`} style={{ width: pct(h.rate) }} /></div>}
      </div>
      <div className={`text-right font-display text-3xl ${weak ? "text-warn" : ""}`}>{h.rate === null ? "—" : pct(h.rate)}</div>
    </li>
  );
}

export function Overview({ p }: { p: Report }) {
  const m = p.metrics;
  const total = Object.values(m.models).reduce((a, b) => a + b, 0) || 1;
  const { primary, secondary } = p.archetypes;
  const [focus, ...others] = p.recommendations;
  const stats = [["sessions", num(m.sessions)], ["prompts", num(m.prompts)], ["repositories", num(m.repositories)], ["active days", num(m.active_days)]];
  return (
    <>
      <div className="grid items-center gap-8 lg:grid-cols-[1fr_28rem]">
        <div>
          <p className={`${kicker} text-warn`}>{p.demo ? "Demonstration data · " : ""}{p.method.analyzer} analysis</p>
          <h1 className="mt-3 text-5xl leading-[1.05] tracking-tight md:text-6xl">{primary?.name ?? "Your builder profile"}</h1>
          {secondary && <p className="mt-2 font-display text-2xl italic text-muted">with a {secondary.name} streak</p>}
          <dl className="mt-6 flex flex-wrap gap-y-3">
            {stats.map(([label, value]) => (
              <div key={label} className="flex flex-col border-l border-line px-6 first:border-0 first:pl-0">
                <dt className="order-last text-xs text-muted">{label}</dt><dd className="font-display text-3xl">{value}</dd>
              </div>
            ))}
          </dl>
        </div>
        {focus && (
          <section className="rounded-2xl bg-focus p-8 text-[#f6f1e6] shadow-xl">
            <p className={`${kicker} text-[#e8a87c]`}>One thing to change</p>
            <h2 className="mt-3 text-2xl leading-snug">{focus.action}</h2>
            <p className="mt-4 border-t border-white/15 pt-4 text-sm text-[#cfc6b4]">{focus.observed}</p>
            <Link href="/recommendations" className="mt-3 inline-block text-sm underline">See the evidence</Link>
          </section>
        )}
      </div>
      <p className="mt-6 text-xs text-muted">{p.snapshot_count} report{p.snapshot_count > 1 ? "s" : ""} combined · analysis version {p.analysis_version}</p>
      {p.mixed_methods && <p className="mt-2 text-sm text-warn">Reports from different analyzers are combined here, so compare scores over time with care.</p>}
      {!!m.prompt_only_sessions && <p className="mt-2 text-sm text-muted">{m.prompt_only_sessions} of {m.sessions} sessions survive only as prompt history. They count towards activity and prompting, not planning, execution or engineering.</p>}

      <div className="mt-4 grid items-start gap-5 lg:grid-cols-[1.65fr_1fr]">
        <Card title="Work habits">
          <ul>{(p.habits ?? []).map((h) => <HabitRow key={h.id} h={h} />)}</ul>
          <Link className="mt-3 inline-block text-sm underline" href="/profile">By month and by session</Link>
        </Card>
        {others.length > 0 && (
          <Card title="Also worth changing">
            <ol>
              {others.slice(0, 3).map((r, i) => (
                <li key={r.signal} className="flex gap-4 border-t border-line py-4">
                  <span className="font-display text-3xl italic leading-none text-warn">{i + 2}</span>
                  <div><p className="text-sm">{r.action}</p><p className="mt-1 text-xs text-muted">{r.observed}</p></div>
                </li>
              ))}
            </ol>
          </Card>
        )}
      </div>

      <div className="mt-5 grid gap-5 lg:grid-cols-2">
        <Card title="Did the work hold up?"><Held o={p.outcomes} /></Card>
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
      {Object.values(p.dimensions).some((d) => d.score !== null) && (
        <Card title="Model-judged dimensions" className="mt-5">{Object.entries(p.dimensions).map(([k, d]) => <Score key={k} d={d} />)}</Card>
      )}
      <Card title="Sessions per day" className="mt-5">
        <ActivityChart data={m.activity} />
        <details className="mt-2 text-sm"><summary className="cursor-pointer text-muted">Show as table</summary>
          <table className="mt-2"><tbody>{m.activity.map((a) => <tr key={a.date}><td className="pr-6 font-mono">{a.date}</td><td>{a.sessions}</td></tr>)}</tbody></table>
        </details>
      </Card>
    </>
  );
}
