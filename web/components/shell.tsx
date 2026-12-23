import { Nav } from "@/components/nav";

export function Shell({ account, children }: { account: React.ReactNode; children: React.ReactNode }) {
  return (
    <div className="mx-auto max-w-6xl px-4 pb-16 md:px-8">
      <header className="mb-8 border-b border-line pt-5">
        <div className="mb-3 flex items-center justify-between gap-4">
          <div className="flex items-center gap-2 text-base font-bold">
            <svg width="26" height="26" viewBox="0 0 64 64" fill="none" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <circle cx="28" cy="28" r="21" stroke="var(--ink)" strokeWidth="6" />
              <path d="M44 44L57 57" stroke="var(--ink)" strokeWidth="7" />
              <path d="M16 31l7 0 5-11 6 17 4-9 3 0" stroke="var(--warn)" strokeWidth="4.5" />
            </svg>
            BuilderLens
          </div>
          {account}
        </div>
        <Nav />
      </header>
      <main className="min-w-0">{children}</main>
    </div>
  );
}
