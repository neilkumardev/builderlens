import { Bar, Card, Empty, Stat, Title, num, pct } from "@/components/ui";
import { getProfile } from "@/lib/profile";

export default async function Models() {
  const p = await getProfile();
  if (!p) return <><Title>Models</Title><Empty /></>;
  const total = Object.values(p.metrics.models).reduce((a, b) => a + b, 0) || 1;
  return (
    <>
      <Title sub="Which models did the work. This describes use; it does not rank models, since they were given different tasks.">Models</Title>
      <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-3">
        <Stat label="Models used" value={Object.keys(p.metrics.models).length} />
        <Stat label="Model switches" value={num(p.metrics.model_switches)} hint="within a session" />
        <Stat label="Coding agents" value={Object.keys(p.metrics.agents).length} />
      </div>
      <Card>
        <table className="w-full text-sm">
          <thead className="text-left text-xs text-muted"><tr><th>Model</th><th className="w-1/3">Share of events</th><th className="text-right">Events</th><th className="text-right">Sessions</th></tr></thead>
          <tbody>
            {Object.entries(p.metrics.models).map(([name, n]) => (
              <tr key={name} className="border-t border-line">
                <td className="py-2">{name}</td>
                <td><div className="flex items-center gap-2"><Bar value={n / total} label={`${name} ${pct(n / total)}`} /><span className="w-10 font-mono text-xs">{pct(n / total)}</span></div></td>
                <td className="text-right font-mono">{num(n)}</td>
                <td className="text-right font-mono">{p.sessions.filter((s) => s.models[name]).length}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </>
  );
}
