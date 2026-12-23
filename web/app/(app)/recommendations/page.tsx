import { Card, Empty, Evidence, Title } from "@/components/ui";
import { getProfile } from "@/lib/profile";

export default async function Recommendations() {
  const p = await getProfile();
  if (!p) return <><Title>Recommendations</Title><Empty /></>;
  return (
    <>
      <Title sub="Each one comes from your own sessions and says how to tell whether it worked.">Recommendations</Title>
      <div className="space-y-4">
        {p.recommendations.map((r) => (
          <Card key={r.signal}>
            <h2 className="text-xl">{r.observed}</h2>
            <dl className="mt-3 space-y-2 text-sm">
              <div><dt className="font-semibold">Why it matters</dt><dd>{r.why}</dd></div>
              <div><dt className="font-semibold">Try this</dt><dd>{r.action}</dd></div>
              <div><dt className="font-semibold">You&apos;ll know it worked when</dt><dd>{r.success_criterion}</dd></div>
            </dl>
            <details className="mt-3"><summary className="cursor-pointer text-sm text-muted">Supporting evidence</summary><div className="mt-2"><Evidence items={r.evidence} /></div></details>
          </Card>
        ))}
        {!p.recommendations.length && <Card><p className="text-sm text-muted">Nothing recurring enough to recommend a change.</p></Card>}
      </div>
    </>
  );
}
