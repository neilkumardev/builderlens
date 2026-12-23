"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";

const PAGES = [["/", "Overview"], ["/profile", "Builder profile"], ["/sessions", "Sessions"], ["/repositories", "Repositories"], ["/models", "Models"],
  ["/patterns", "Patterns"], ["/recommendations", "Recommendations"], ["/history", "History"], ["/settings", "Privacy & settings"]];

export function Nav() {
  const path = usePathname();
  return (
    <nav aria-label="Main" className="flex gap-1 overflow-x-auto md:flex-col">
      {PAGES.map(([href, label]) => (
        <Link key={href} href={href} aria-current={path === href ? "page" : undefined}
          className={`whitespace-nowrap rounded-md px-3 py-2 text-sm ${path === href ? "bg-card font-semibold shadow-sm" : "text-muted hover:text-ink"}`}>
          {label}
        </Link>
      ))}
    </nav>
  );
}
