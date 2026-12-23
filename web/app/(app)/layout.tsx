import { Shell } from "@/components/shell";
import { api } from "@/lib/api";
import { logout } from "./actions";

export default async function AppLayout({ children }: { children: React.ReactNode }) {
  const me = await api<{ email: string }>("/me");
  const account = (
    <form action={logout} className="flex min-w-0 items-center gap-3 text-xs text-muted">
      <span className="truncate">{me.email}</span>
      <button className="shrink-0 cursor-pointer underline">Sign out</button>
    </form>
  );
  return <Shell account={account}>{children}</Shell>;
}
