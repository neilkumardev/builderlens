import { AuthError } from "next-auth";
import { redirect } from "next/navigation";
import { signIn } from "@/auth";
import { button, primary } from "@/components/ui";
import { API_URL } from "@/lib/config";

async function submit(form: FormData) {
  "use server";
  const email = String(form.get("email"));
  const password = String(form.get("password"));
  if (form.get("intent") === "register") {
    const res = await fetch(`${API_URL}/auth/register`, {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ email, password }), cache: "no-store",
    });
    if (!res.ok) redirect(`/login?error=${res.status === 409 ? "exists" : "invalid"}`);
  }
  try {
    await signIn("credentials", { email, password, redirectTo: "/" });
  } catch (e) {
    if (e instanceof AuthError) redirect(`/login?error=${(e as { code?: string }).code === "throttled" ? "throttled" : "credentials"}`);
    throw e;
  }
}

const ERRORS: Record<string, string> = {
  credentials: "That email and password did not match. New here? Fill both fields and choose Create account.",
  throttled: "Too many attempts. Wait five minutes, then try again.",
  exists: "That email already has an account. Sign in instead.",
  invalid: "Use a valid email and a password of at least 10 characters.",
};

export default async function Login({ searchParams }: { searchParams: Promise<{ error?: string; expired?: string }> }) {
  const q = await searchParams;
  return (
    <main className="mx-auto mt-24 max-w-sm px-4">
      <h1 className="text-4xl">BuilderLens</h1>
      <p className="mt-2 text-sm text-muted">See how you actually build with coding agents, with the evidence behind every claim.</p>
      <form action={submit} className="mt-8 flex flex-col gap-3">
        <label className="flex flex-col gap-1 text-sm">Email<input name="email" type="email" required autoComplete="email" /></label>
        <label className="flex flex-col gap-1 text-sm">Password<input name="password" type="password" required minLength={10} autoComplete="current-password" /></label>
        {q.error && <p role="alert" className="text-sm text-warn">{ERRORS[q.error] ?? "Something went wrong."}</p>}
        {q.expired && <p className="text-sm text-warn">Your session expired. Sign in again.</p>}
        <button className={primary} name="intent" value="login">Sign in</button>
        <button className={button} name="intent" value="register">Create account</button>
      </form>
    </main>
  );
}
