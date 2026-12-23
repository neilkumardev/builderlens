import type { Dimension, Habit, Obs, Outcomes } from "@/lib/types";

export const pct = (v: number) => `${Math.round(v * 100)}%`;
export const num = (v: number) => v.toLocaleString("en-US");
export const short = (path: string) => path.split("/").filter(Boolean).slice(-2).join("/") || path;

export const button = "rounded-md border border-line bg-card px-3 py-2 text-sm font-medium hover:border-accent cursor-pointer";
export const primary = "rounded-md bg-accent px-3 py-2 text-sm font-medium text-white cursor-pointer";

export function Title({ children, sub }: { children: React.ReactNode; sub?: React.ReactNode }) {
  return <header className="mb-6"><h1 className="text-3xl">{children}</h1>{sub && <p className="mt-1 max-w-2xl text-sm text-muted">{sub}</p>}</header>;
}

export function Card({ title, children, className = "" }: { title?: string; children: React.ReactNode; className?: string }) {
  return <section className={`rounded-xl border border-line bg-card p-5 ${className}`}>{title && <h2 className="mb-3 text-xl">{title}</h2>}{children}</section>;
}

export function Stat({ label, value, hint }: { label: string; value: React.ReactNode; hint?: string }) {
  return (
    <div className="rounded-xl border border-line bg-card p-4">
      <div className="text-xs text-muted">{label}</div>
      <div className="mt-1 font-mono text-3xl">{value}</div>
      {hint && <div className="mt-1 text-xs text-muted">{hint}</div>}
    </div>
  );
}

export function Bar({ value, label }: { value: number; label: string }) {
  return (
    <div role="img" aria-label={label} title={label} className="h-2 w-full overflow-hidden rounded-r bg-line/60">
      <div className="h-full rounded-r bg-accent" style={{ width: `${Math.max(0, Math.min(1, value)) * 100}%` }} />
    </div>
  );
}

export const MISSING: Record<string, string> = {
  insufficient_evidence: "Not enough evidence yet",
  needs_model_analysis: "Needs model analysis",
  rates_only: "See habit rates",
};

export function Score({ d }: { d: Dimension }) {
  return (
    <div className="py-2">
      <div className="mb-1 flex items-baseline justify-between gap-3">
        <span className="text-sm font-medium">{d.label}</span>
        {d.score === null
          ? <span className="text-sm text-muted">{MISSING[d.status]}</span>
          : <span className="font-mono text-lg">{d.score}<span className="text-xs text-muted"> / 100</span></span>}
      </div>
      {d.score === null ? <div className="h-2 rounded border border-dashed border-line" /> : <Bar value={d.score / 100} label={`${d.label}: ${d.score} of 100`} />}
      {d.score !== null && <div className="mt-1 text-xs text-muted">Confidence {pct(d.confidence)}</div>}
    </div>
  );
}

const WHO = { asked: "you asked", rules: "your project instructions ask", unprompted: "agent did it unprompted" } as const;

export function Habits({ items, detail = false }: { items: Habit[]; detail?: boolean }) {
  if (!items.length) return <p className="text-sm text-muted">No habit rates here yet. Run builderlens analyze, then builderlens push.</p>;
  return (
    <ul className="divide-y divide-line">
      {items.map((h) => (
        <li key={h.id} className="py-3 first:pt-0 last:pb-0">
          <div className="mb-1 flex items-baseline justify-between gap-3">
            <span className="text-sm font-medium">{h.label}</span>
            <span className="whitespace-nowrap font-mono text-lg">{h.rate === null ? "–" : pct(h.rate)}<span className="ml-2 text-xs text-muted">{h.done} of {h.chances}</span></span>
          </div>
          {h.rate === null ? <div className="h-2 rounded border border-dashed border-line" /> : <Bar value={h.rate} label={`${h.label}: ${h.done} of ${h.chances}`} />}
          <div className="mt-1 text-xs text-muted">
            {h.rate === null && "Too few chances for a rate. "}{h.chance && `A chance: ${h.chance.toLowerCase()}.`}
            {Object.keys(h.by ?? {}).length > 0 && ` When done: ${(Object.keys(WHO) as (keyof typeof WHO)[]).filter((k) => h.by[k]).map((k) => `${WHO[k]} ${h.by[k]}`).join(", ")}.`}
          </div>
          {detail && (
            <details className="mt-2 text-sm">
              <summary className="cursor-pointer text-muted">By month and missed sessions</summary>
              <p className="mt-2 text-muted">{h.done_when}</p>
              <table className="mt-2"><tbody>
                {h.by_month.map((m) => <tr key={m.month}><td className="pr-6 font-mono">{m.month}</td><td className="pr-6 text-right font-mono">{m.done} of {m.chances}</td><td className="text-right font-mono">{m.chances < 5 ? "too few" : pct(m.done / m.chances)}</td></tr>)}
              </tbody></table>
              {h.rework && <p className="mt-2">Fixed or reverted within a week: {h.rework.done.reworked} of {h.rework.done.judged} when done, {h.rework.missed.reworked} of {h.rework.missed.judged} when missed. This is a correlation, not proof of cause.</p>}
              {!!h.missed.length && <p className="mt-2">Latest misses: {h.missed.map((key, i) => <a key={key} className="mr-2 font-mono underline" href={`/sessions?s=${encodeURIComponent(key)}`}>{i + 1}</a>)}</p>}
            </details>
          )}
        </li>
      ))}
    </ul>
  );
}

export function Held({ o }: { o?: Outcomes }) {
  if (!o || !(o.judged + o.too_recent)) return <p className="text-sm text-muted">No session could be matched to a git commit.</p>;
  return (
    <>
      <div className="grid grid-cols-3 gap-3">
        <Stat label="Held for a week" value={o.held} />
        <Stat label="Fixed again" value={o.reworked} />
        <Stat label="Reverted" value={o.reverted} />
      </div>
      <p className="mt-2 text-xs text-muted">Sessions whose commits could be found in git. &ldquo;Fixed again&rdquo; means a later commit within 7 days, with fix or bug in its subject, touched the same files. {o.too_recent} are too recent to judge.</p>
    </>
  );
}

export function Evidence({ items }: { items: Obs[] }) {
  if (!items.length) return <p className="text-sm text-muted">No evidence recorded.</p>;
  return (
    <ul className="space-y-2">
      {items.map((o, i) => (
        <li key={i} className="border-l-2 border-line pl-3 text-sm">
          <div>{o.note}</div>
          {o.excerpt && <blockquote className="mt-1 text-muted">&ldquo;{o.excerpt}&rdquo;</blockquote>}
          <a className="font-mono text-xs text-muted underline" href={`/sessions?s=${encodeURIComponent(o.session_key)}`}>
            {o.ts?.slice(0, 10) ?? "undated"} · {short(o.repo)} · events {o.refs.join(", ")}
          </a>
        </li>
      ))}
    </ul>
  );
}

export function Empty() {
  return (
    <Card title="No reports yet">
      <p className="mb-3 text-sm text-muted">Analysis runs on your machine. Create an API token under Settings, then run:</p>
      <pre className="overflow-x-auto rounded-md bg-paper p-3 font-mono text-sm">{"builderlens login\nbuilderlens analyze\nbuilderlens push"}</pre>
    </Card>
  );
}
