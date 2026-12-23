import NextAuth, { CredentialsSignin } from "next-auth";
import Credentials from "next-auth/providers/credentials";
import { API_URL } from "@/lib/config";

class Throttled extends CredentialsSignin {
  code = "throttled";
}

export const { handlers, signIn, signOut } = NextAuth({
  trustHost: true,
  session: { strategy: "jwt", maxAge: 12 * 60 * 60 },
  pages: { signIn: "/login" },
  providers: [
    Credentials({
      credentials: { email: {}, password: {} },
      async authorize(c) {
        const res = await fetch(`${API_URL}/auth/login`, {
          method: "POST", headers: { "content-type": "application/json" },
          body: JSON.stringify({ email: c.email, password: c.password }), cache: "no-store",
        });
        if (res.status === 429) throw new Throttled();
        if (!res.ok) return null;
        const u = await res.json();
        return { id: u.id, email: u.email, apiToken: u.token };
      },
    }),
  ],
  callbacks: {
    // The API token lives only inside the encrypted, httpOnly cookie. It is not copied
    // into the session object, so /api/auth/session never exposes it to the browser.
    jwt({ token, user }) {
      if (user) token.apiToken = (user as { apiToken?: string }).apiToken;
      return token;
    },
  },
});
