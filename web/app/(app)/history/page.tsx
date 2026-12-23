import Link from "next/link";
import { Trend } from "@/components/charts";
import { Card, Empty, Title, button, pct } from "@/components/ui";
import { api } from "@/lib/api";
import { deleteReport, shareReport, unshareReport } from "../actions";

type Row = { id: string; created_at: string; analyzer: string; demo: boolean; sessions: number; shared: string | null; planned_share: number; test_runs_per_session: number; scores: Record<string, number | null>; habits?: Record<string, number | null>; patterns: string[]; model_shares: Record<string, number> };
const NAMES: Record<string, string> = { planning: "Planning", steering: "Steering", execution: "Execution", engineering: "Engineering", product: "Product instinct" };
const HABITS: Record<string, string> = { plan: "Planned large changes", verify: "Checked after last edit", tests: "Ran tests", recover: "Fixed failing checks", commit: "Committed" };
const words = (s: string) => s.replaceAll("_", " ");

export default async function History() {
  const { reports } = await api<{ reports: Row[] }>("/reports");
  if (!reports.length) return <><Title>Historical reports</Title><Empty /></>;
  const sameDay = new Set(reports.map((r) => r.created_at.slice(0, 10))).size < reports.length;
  const series = (f: (r: Row) => number | null) => reports.map((r) => ({ label: r.created_at.slice(5, sameDay ? 19 : 10).replace("T", " "), value: f(r) }));
  return (
    <>
      <Title sub="Each report is a snapshot that never changes. Compare them to see whether your habits are moving.">Historical reports</Title>
      {reports.length > 1 && (
        <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {Object.entries(HABITS).map(([k, label]) => <Card key={k}><h2 className="text-base">{label} (%)</h2><Trend max={100} data={series((r) => r.habits?.[k] == null ? null : Math.round(r.habits[k]! * 100))} /></Card>)}
          {Object.entries(NAMES).filter(([k]) => reports.some((r) => r.scores[k] != null)).map(([k, label]) => <Card key={k}><h2 className="text-base">{label}</h2><Trend max={100} data={series((r) => r.scores[k])} /></Card>)}
          <Card><h2 className="text-base">Sessions that began with a plan (%)</h2><Trend max={100} data={series((r) => Math.round(r.planned_share * 100))} /></Card>
          <Card><h2 className="text-base">Test runs per session</h2><Trend data={series((r) => r.test_runs_per_session)} /></Card>
        </div>
      )}
      <div className="space-y-3">
        {reports.map((r, i) => {
          const before = i ? new Set(reports[i - 1].patterns) : null;
          const fresh = before ? r.patterns.filter((x) => !before.has(x)) : [];
          return (
            <Card key={r.id}>
              <div className="font-mono text-sm">{r.created_at.slice(0, 16).replace("T", " ")} UTC{r.demo && " · demo data"}</div>
              <p className="text-sm text-muted">{r.sessions} sessions · {r.analyzer} · {Object.entries(r.model_shares).map(([m, v]) => `${m} ${pct(v)}`).join(", ")}</p>
              <p className="text-sm">{Object.entries(r.habits ?? {}).filter(([, v]) => v !== null).map(([k, v]) => `${HABITS[k]} ${pct(v!)}`).join(" · ")}</p>
              {Object.values(r.scores).some((v) => v !== null) && <p className="text-sm">{Object.entries(r.scores).map(([k, v]) => `${NAMES[k]} ${v ?? "n/a"}`).join(" · ")}</p>}
              {!!fresh.length && <p className="text-sm">New patterns since the previous report: {fresh.map(words).join(", ")}</p>}
              <div className="mt-3 flex flex-wrap items-center gap-3">
                <form action={r.shared ? unshareReport : shareReport}>
                  <input type="hidden" name="id" value={r.id} />
                  <button className={button}>{r.shared ? "Revoke share link" : "Create share link"}</button>
                </form>
                {r.shared && <Link className="text-sm underline" href={`/share/${r.shared}`}>Public summary</Link>}
                <form action={deleteReport} className="ml-auto flex items-center gap-2 text-sm">
                  <input type="hidden" name="id" value={r.id} />
                  <label className="flex items-center gap-1"><input type="checkbox" name="confirm" required /> permanently</label>
                  <button className={button}>Delete</button>
                </form>
              </div>
            </Card>
          );
        })}
      </div>
    </>
  );
}
