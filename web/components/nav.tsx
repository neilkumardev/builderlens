"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";

const PAGES = [["/", "Overview"], ["/profile", "Builder profile"], ["/sessions", "Sessions"], ["/repositories", "Repositories"], ["/models", "Models"],
  ["/patterns", "Patterns"], ["/recommendations", "Recommendations"], ["/history", "History"], ["/settings", "Privacy & settings"]];

export function Nav() {
  const path = usePathname();
  return (
    <nav aria-label="Main" className="flex gap-6 overflow-x-auto">
      {PAGES.map(([href, label]) => (
        <Link key={href} href={href} aria-current={path === href ? "page" : undefined}
          className={`whitespace-nowrap border-b-2 pb-3 pt-1 text-sm ${path === href ? "border-warn text-ink" : "border-transparent text-muted hover:text-ink"}`}>
          {label}
        </Link>
      ))}
    </nav>
  );
}
