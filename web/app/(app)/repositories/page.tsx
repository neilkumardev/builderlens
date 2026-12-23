import { Card, Empty, Title, pct } from "@/components/ui";
import { getProfile } from "@/lib/profile";

export default async function Repositories() {
  const p = await getProfile();
  if (!p) return <><Title>Repositories</Title><Empty /></>;
  return (
    <>
      <Title sub="How your workflow differs between projects. A habit needs five chances in a project before it gets a percentage.">Repositories</Title>
      <div className="space-y-4">
        {p.repositories.map((r) => (
          <Card key={r.repo}>
            <h2 className="break-all font-mono text-base">{r.repo}</h2>
            <p className="text-sm text-muted">
              {r.metrics.sessions} sessions · {r.metrics.prompts} prompts · {r.metrics.test_runs} test runs · {r.metrics.commits} commits
              {!!r.metrics.prompt_only_sessions && ` · ${r.metrics.prompt_only_sessions} prompts-only`}
              {Object.keys(r.metrics.languages).length > 0 && ` · ${Object.keys(r.metrics.languages).slice(0, 3).join(", ")}`}
            </p>
            <dl className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-5">
              {(r.habits ?? []).map((h) => (
                <div key={h.id}><dt className="text-xs text-muted">{h.label}</dt>
                  <dd className="font-mono text-2xl">{h.rate === null ? "–" : pct(h.rate)}<span className="ml-1 text-xs text-muted">{h.done}/{h.chances}</span></dd></div>
              ))}
            </dl>
          </Card>
        ))}
      </div>
    </>
  );
}
