import { Card, Empty, Evidence, Stat, Title, pct } from "@/components/ui";
import { getProfile } from "@/lib/profile";

export default async function Patterns() {
  const p = await getProfile();
  if (!p) return <><Title>Behavioral patterns</Title><Empty /></>;
  const m = p.metrics;
  return (
    <>
      <Title sub="Behaviours seen in at least three sessions. The counts above the list are measured from events; the patterns are inferred, and those marked as wording guesses deserve a check against their examples.">Behavioral patterns</Title>
      <h2 className="mb-2 text-lg">Measured</h2>
      <div className="mb-6 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Began with a plan" value={pct(m.planned_share)} />
        <Stat label="Corrections / redirections" value={`${m.corrections} / ${m.redirections}`} />
        <Stat label="Interrupts" value={m.interrupts} />
        <Stat label="How or why questions" value={m.clarification_requests} />
        <Stat label="Debug cycles" value={m.debug_cycles} hint="failing test → passing" />
        <Stat label="Failed commands recovered" value={`${m.recovered_commands}/${m.failed_commands}`} />
        <Stat label="Parallel sessions" value={m.parallel_sessions} />
        <Stat label="Avg prompt" value={m.avg_prompt_words} hint="words; length is not quality" />
      </div>
      <h2 className="mb-2 text-lg">Inferred</h2>
      <div className="space-y-3">
        {p.patterns.map((x) => (
          <Card key={x.signal}>
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <span className="font-semibold"><span className={x.polarity > 0 ? "text-accent" : "text-warn"}>{x.polarity > 0 ? "+ Strength" : "− Watch"}</span> · {x.label}{x.guess && <span className="ml-2 rounded border border-line px-1 text-xs font-normal text-muted">wording guess</span>}</span>
              <span className="text-sm text-muted">{x.sessions} sessions ({pct(x.share)}) · {x.repositories} repositories</span>
            </div>
            <p className="text-sm text-muted">{x.definition}</p>
            <details className="mt-2"><summary className="cursor-pointer text-sm text-muted">Examples</summary><div className="mt-2"><Evidence items={x.examples} /></div></details>
          </Card>
        ))}
        {!p.patterns.length && <Card><p className="text-sm text-muted">No behaviour has recurred often enough yet.</p></Card>}
      </div>
      {!!m.recurring_phrases?.length && (
        <Card title="Recurring phrases" className="mt-4">
          <ul className="grid gap-1 text-sm sm:grid-cols-2">{m.recurring_phrases.map((r) => <li key={r.phrase}>&ldquo;{r.phrase}&rdquo; <span className="text-muted">in {r.sessions} sessions</span></li>)}</ul>
        </Card>
      )}
    </>
  );
}
