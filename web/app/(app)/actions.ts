"use server";
import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { signOut } from "@/auth";
import { api } from "@/lib/api";

const id = (form: FormData) => encodeURIComponent(String(form.get("id")));

export async function logout() {
  await signOut({ redirectTo: "/login" });
}

export async function shareReport(form: FormData) {
  await api(`/reports/${id(form)}/share`, { method: "POST" });
  revalidatePath("/history");
}

export async function unshareReport(form: FormData) {
  await api(`/reports/${id(form)}/share`, { method: "DELETE" });
  revalidatePath("/history");
}

export async function deleteReport(form: FormData) {
  if (form.get("confirm") !== "on") return;
  await api(`/reports/${id(form)}`, { method: "DELETE" });
  revalidatePath("/", "layout");
}

export async function saveSettings(form: FormData) {
  const days = String(form.get("retention_days") ?? "");
  await api("/me/settings", {
    method: "PUT",
    body: JSON.stringify({
      benchmark_opt_in: form.get("benchmark_opt_in") === "on",
      experience_level: form.get("experience_level") || null,
      retention_days: days ? Number(days) : null,
    }),
  });
  redirect("/settings?saved=1");
}

export async function createToken(): Promise<string> {
  return (await api<{ token: string }>("/me/api-token", { method: "POST" })).token;
}

export async function revokeToken() {
  await api("/me/api-token", { method: "DELETE" });
  revalidatePath("/settings");
}

export async function deleteAccount(form: FormData) {
  try {
    await api("/me/delete", { method: "POST", body: JSON.stringify({ password: form.get("password") }) });
  } catch (e) {
    if (e instanceof Error && e.message.startsWith("API 403")) redirect("/settings?error=password");
    throw e;
  }
  await signOut({ redirectTo: "/login" });
}
