import { Nav } from "@/components/nav";
import { api } from "@/lib/api";
import { logout } from "./actions";

export default async function AppLayout({ children }: { children: React.ReactNode }) {
  const me = await api<{ email: string }>("/me");
  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-6 md:flex-row">
      <aside className="shrink-0 md:w-48">
        <div className="mb-4 font-display text-2xl">BuilderLens</div>
        <Nav />
        <form action={logout} className="mt-4 px-3 text-xs text-muted">
          <div className="truncate">{me.email}</div>
          <button className="mt-1 cursor-pointer underline">Sign out</button>
        </form>
      </aside>
      <main className="min-w-0 flex-1">{children}</main>
    </div>
  );
}
