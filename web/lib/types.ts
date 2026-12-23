export type Obs = { signal: string; session_key: string; repo: string; refs: number[]; strength: number; note: string; excerpt: string; method: string; ts: string | null };
export type Behaviour = { signal: string; label: string; sessions: number };
export type Dimension = { label: string; score: number | null; status: string; confidence: number; observations?: number; sessions_with_evidence?: number; strengths?: Behaviour[]; improvements?: Behaviour[]; evidence?: Obs[] };
type Split = { judged: number; reworked: number };
export type Habit = {
  id: string; dimension: string; label: string; chance: string; done_when: string; chances: number; done: number; rate: number | null;
  by: { asked?: number; rules?: number; unprompted?: number }; by_month: { month: string; done: number; chances: number }[];
  missed: string[]; rework: { done: Split; missed: Split } | null;
};
export type Outcomes = { held: number; reworked: number; reverted: number; too_recent: number; judged: number };
export type Metrics = {
  sessions: number; prompts: number; repositories: number; active_days: number; active_hours: number; avg_prompt_words: number; avg_specificity: number;
  planned_share: number; prompt_only_sessions?: number; parallel_sessions: number; agents: Record<string, number>; models: Record<string, number>; languages: Record<string, number>;
  activity: { date: string; sessions: number }[]; recurring_phrases?: { phrase: string; sessions: number }[];
  corrections: number; redirections: number; clarification_requests: number; interrupts: number; delegations: number; model_switches: number;
  test_runs: number; failed_test_runs: number; debug_cycles: number; failed_commands: number; recovered_commands: number; commits: number; pull_requests: number; file_edits: number; tool_calls: number;
};
export type SessionRow = Metrics & { key: string; agent: string; repo: string; prompt_only?: boolean; started_at: string | null; active_minutes: number; planned: boolean; models: Record<string, number>; files_touched: number };
export type Archetype = { name: string; description: string; fit: number; evidence?: { label: string; value: number; target: number }[] };
export type Report = {
  created_at: string; analysis_version: string; demo: boolean; snapshot_count: number; mixed_methods: boolean; method: { analyzer: string };
  narrative?: { summary: string; strengths: string[]; focus_areas: string[] };
  metrics: Metrics; dimensions: Record<string, Dimension>;
  habits?: Habit[]; outcomes?: Outcomes;
  patterns: { guess?: boolean; signal: string; label: string; definition: string; polarity: number; dimension: string; sessions: number; share: number; repositories: number; by_month: { month: string; sessions: number }[]; examples: Obs[] }[];
  archetypes: { status: string; primary: Archetype | null; secondary: Archetype | null; needed_sessions?: number };
  recommendations: { signal: string; observed: string; why: string; action: string; success_criterion: string; evidence: Obs[] }[];
  repositories: { repo: string; metrics: Metrics; habits?: Habit[]; dimensions: Record<string, Dimension> }[];
  sessions: SessionRow[]; observations: Obs[];
};
