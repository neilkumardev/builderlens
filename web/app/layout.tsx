import "./globals.css";
import type { Metadata } from "next";

export const metadata: Metadata = { title: "BuilderLens", description: "See how you build with coding agents" };

export default function Root({ children }: { children: React.ReactNode }) {
  return <html lang="en"><body>{children}</body></html>;
}
