import { TokenPanel } from "@/components/token";
import { Card, Title, button, primary } from "@/components/ui";
import { api } from "@/lib/api";
import { deleteAccount, saveSettings } from "../actions";

type Me = { benchmark_opt_in: boolean; experience_level: string | null; retention_days: number | null; has_api_token: boolean };
type Bench = { available: boolean; reason?: string; minimum_cohort?: number; cohort_size?: number; medians?: Record<string, number> };

export default async function Settings({ searchParams }: { searchParams: Promise<{ saved?: string; error?: string }> }) {
  const q = await searchParams;
  const [me, bench] = await Promise.all([api<Me>("/me"), api<Bench>("/benchmarks")]);
  return (
    <>
      <Title sub="Analysis happens on your machine. This server holds only the reports you upload.">Privacy &amp; settings</Title>
      <div className="space-y-4">
        <Card title="CLI access"><TokenPanel exists={me.has_api_token} /></Card>
        <Card title="Retention and benchmarking">
          <form action={saveSettings} className="flex flex-col gap-3 text-sm">
            <label className="flex flex-col gap-1">Delete reports older than (days)<input name="retention_days" type="number" min={1} max={3650} placeholder="Keep until I delete them" defaultValue={me.retention_days ?? ""} />
              <span className="text-xs text-muted">Saving a shorter period deletes older reports immediately and permanently.</span></label>
            <label className="flex items-center gap-2"><input type="checkbox" name="benchmark_opt_in" defaultChecked={me.benchmark_opt_in} /> Include my aggregate scores in anonymous cohort benchmarks</label>
            <label className="flex flex-col gap-1">Experience level (optional, used for cohorts)
              <select name="experience_level" defaultValue={me.experience_level ?? ""}><option value="">Not stated</option>{["student", "junior", "mid", "senior", "staff"].map((x) => <option key={x}>{x}</option>)}</select></label>
            <div className="flex items-center gap-3"><button className={primary}>Save</button>{q.saved && <span role="status" className="text-muted">Saved</span>}</div>
          </form>
          <p className="mt-4 text-sm text-muted">
            {bench.available ? `Cohort of about ${bench.cohort_size}: ${Object.entries(bench.medians ?? {}).map(([k, v]) => `${k} median ${v}`).join(", ")}`
              : `Benchmarks are off. ${bench.reason} A cohort needs at least ${bench.minimum_cohort} people; no estimates are shown before then.`}
          </p>
        </Card>
        <Card title="Delete account">
          <form action={deleteAccount} className="flex flex-col gap-2 text-sm">
            <p className="text-muted">Permanently removes your account, every report and all derived data. This cannot be undone.</p>
            <label className="flex flex-col gap-1">Password<input type="password" name="password" required autoComplete="current-password" /></label>
            {q.error === "password" && <p role="alert" className="text-warn">Wrong password.</p>}
            <button className={button}>Delete my account and data</button>
          </form>
        </Card>
      </div>
    </>
  );
}
