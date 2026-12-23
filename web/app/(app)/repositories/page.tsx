import { Card, Empty, Title, MISSING } from "@/components/ui";
import { getProfile } from "@/lib/profile";

export default async function Repositories() {
  const p = await getProfile();
  if (!p) return <><Title>Repositories</Title><Empty /></>;
  return (
    <>
      <Title sub="How your workflow differs between projects. Small projects rarely have enough evidence to score.">Repositories</Title>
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
              {Object.entries(r.dimensions).map(([k, d]) => (
                <div key={k}><dt className="text-xs text-muted">{d.label}</dt>
                  <dd className={d.score === null ? "text-xs text-muted" : "font-mono text-2xl"}>{d.score ?? MISSING[d.status]}</dd></div>
              ))}
            </dl>
          </Card>
        ))}
      </div>
    </>
  );
}
