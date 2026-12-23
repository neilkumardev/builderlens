"use client";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

const tick = { fill: "var(--muted)", fontSize: 11 };
const tooltip = { contentStyle: { background: "var(--card)", border: "1px solid var(--line)", borderRadius: 6, color: "var(--ink)", fontSize: 12 } };

export function ActivityChart({ data }: { data: { date: string; sessions: number }[] }) {
  return (
    <div className="h-52">
      <ResponsiveContainer>
        <BarChart data={data} margin={{ left: -24, right: 4 }}>
          <CartesianGrid vertical={false} stroke="var(--line)" />
          <XAxis dataKey="date" tick={tick} tickLine={false} stroke="var(--line)" minTickGap={32} />
          <YAxis allowDecimals={false} tick={tick} axisLine={false} tickLine={false} />
          <Tooltip {...tooltip} cursor={{ fill: "var(--line)", opacity: 0.4 }} />
          <Bar dataKey="sessions" fill="var(--accent)" radius={[4, 4, 0, 0]} maxBarSize={18} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function Trend({ data, max }: { data: { label: string; value: number | null }[]; max?: number }) {
  return (
    <div className="h-36">
      <ResponsiveContainer>
        <LineChart data={data} margin={{ left: -28, right: 8, top: 8 }}>
          <CartesianGrid vertical={false} stroke="var(--line)" />
          <XAxis dataKey="label" tick={tick} tickLine={false} stroke="var(--line)" minTickGap={24} />
          <YAxis domain={[0, max ?? "auto"]} tick={tick} axisLine={false} tickLine={false} />
          <Tooltip {...tooltip} />
          {/* gaps stay gaps: a missing score is not zero */}
          <Line dataKey="value" name="value" stroke="var(--accent)" strokeWidth={2} dot={{ r: 4, fill: "var(--accent)" }} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
