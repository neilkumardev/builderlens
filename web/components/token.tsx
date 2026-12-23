"use client";
import { useState, useTransition } from "react";
import { createToken, revokeToken } from "@/app/(app)/actions";
import { button, primary } from "./ui";

export function TokenPanel({ exists }: { exists: boolean }) {
  const [token, setToken] = useState<string | null>(null);
  const [busy, start] = useTransition();
  return (
    <div>
      <p className="mb-3 text-sm text-muted">The CLI uses this to upload reports. It cannot read or delete them.{exists && !token && " Creating a new token replaces the current one."}</p>
      {token && <><p className="text-sm">Copy it now. It is not shown again.</p><pre className="my-2 overflow-x-auto rounded-md bg-paper p-3 font-mono text-sm">{token}</pre></>}
      <div className="flex gap-2">
        <button className={primary} disabled={busy} onClick={() => start(async () => setToken(await createToken()))}>Create token</button>
        {(exists || token) && <button className={button} disabled={busy} onClick={() => start(async () => { await revokeToken(); setToken(null); })}>Revoke</button>}
      </div>
    </div>
  );
}
