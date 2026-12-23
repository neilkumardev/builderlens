import Link from "next/link";
import { Card, Empty, Evidence, Stat, Title, button, short } from "@/components/ui";
import { getProfile } from "@/lib/profile";

const SIZE = 25;

export default async function Sessions({ searchParams }: { searchParams: Promise<Record<string, string | undefined>> }) {
  const q = await searchParams;
  const p = await getProfile();
  if (!p) return <><Title>Sessions</Title><Empty /></>;
  const selected = p.sessions.find((s) => s.key === q.s);
  if (selected) {
    return (
      <>
        <Link href="/sessions" className="text-sm underline">All sessions</Link>
        <Title sub={`${selected.agent} · ${selected.repo} · ${selected.started_at?.slice(0, 16).replace("T", " ") ?? "undated"} UTC`}>Session</Title>
        {selected.prompt_only && <p className="mb-4 text-sm text-warn">Prompts only: the transcript is no longer on disk, so file, test and commit counts are unknown rather than zero.</p>}
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Stat label="Prompts" value={selected.prompts} />
          <Stat label="Active minutes" value={selected.active_minutes} />
          <Stat label="Files touched" value={selected.files_touched} />
          <Stat label="Test runs" value={selected.test_runs} hint={`${selected.failed_test_runs} failed`} />
          <Stat label="Commits" value={selected.commits} />
          <Stat label="Failed commands" value={selected.failed_commands} hint={`${selected.recovered_commands} later succeeded`} />
          <Stat label="Corrections" value={selected.corrections} />
          <Stat label="Planned first" value={selected.planned ? "Yes" : "No"} />
        </div>
        <Card title="Observations" className="mt-4"><Evidence items={p.observations.filter((o) => o.session_key === selected.key)} /></Card>
      </>
    );
  }
  const rows = p.sessions.filter((s) => (!q.agent || s.agent === q.agent) && (!q.repo || s.repo === q.repo)).reverse();
  const page = Math.max(1, Number(q.page) || 1);
  const link = (n: number) => `/sessions?${new URLSearchParams({ ...(q.agent && { agent: q.agent }), ...(q.repo && { repo: q.repo }), page: String(n) })}`;
  return (
    <>
      <Title sub="Every analysed session. Transcript text is shown only if you chose to upload excerpts.">Sessions</Title>
      <form className="mb-4 flex flex-wrap gap-2">
        <select name="agent" aria-label="Agent" defaultValue={q.agent ?? ""}><option value="">All agents</option>{Object.keys(p.metrics.agents).map((a) => <option key={a}>{a}</option>)}</select>
        <select name="repo" aria-label="Repository" defaultValue={q.repo ?? ""}><option value="">All repositories</option>{p.repositories.map((r) => <option key={r.repo} value={r.repo}>{short(r.repo)}</option>)}</select>
        <button className={button}>Filter</button>
      </form>
      <Card>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-left text-xs text-muted"><tr><th className="py-1">Started</th><th>Repository</th><th>Agent</th><th className="text-right">Prompts</th><th className="text-right">Tests</th><th className="text-right">Minutes</th></tr></thead>
            <tbody>
              {rows.slice((page - 1) * SIZE, page * SIZE).map((s) => (
                <tr key={s.key} className="border-t border-line">
                  <td className="py-2 font-mono"><Link className="underline" href={`/sessions?s=${encodeURIComponent(s.key)}`}>{s.started_at?.slice(0, 10) ?? "undated"}</Link></td>
                  <td className="max-w-56 truncate" title={s.repo}>{short(s.repo)}</td><td>{s.agent}{s.prompt_only && <span className="ml-1 text-xs text-muted">(prompts only)</span>}</td>
                  <td className="text-right font-mono">{s.prompts}</td><td className="text-right font-mono">{s.prompt_only ? "–" : s.test_runs}</td><td className="text-right font-mono">{s.active_minutes}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="mt-3 flex items-center gap-3 text-sm">
          {page > 1 && <Link className="underline" href={link(page - 1)}>Newer</Link>}
          <span className="text-muted">{rows.length} sessions · page {page} of {Math.max(1, Math.ceil(rows.length / SIZE))}</span>
          {page * SIZE < rows.length && <Link className="underline" href={link(page + 1)}>Older</Link>}
        </div>
      </Card>
    </>
  );
}
