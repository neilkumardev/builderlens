import "server-only";
import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { getToken } from "next-auth/jwt";
import { API_URL } from "./config";

async function apiToken(): Promise<string> {
  const h = await headers();
  const token = await getToken({
    req: { headers: h }, secret: process.env.AUTH_SECRET!,
    secureCookie: (h.get("cookie") ?? "").includes("__Secure-authjs"),
  });
  if (!token?.apiToken) redirect("/login");
  return token.apiToken as string;
}

export async function api<T = unknown>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...init, cache: "no-store",
    headers: { "content-type": "application/json", authorization: `Bearer ${await apiToken()}` },
  });
  if (res.status === 401) redirect("/login?expired=1");
  if (!res.ok) throw new Error(`API ${res.status} for ${path}`);
  return (res.status === 204 ? undefined : await res.json()) as T;
}
