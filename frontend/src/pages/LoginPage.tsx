import { Shield, Lock } from "lucide-react";
import { type FormEvent, useState } from "react";
import { api, setStoredToken } from "../api/client";
import type { User } from "../types";

interface LoginPageProps {
  onSuccess: (user: User) => void;
}

export function LoginPage({ onSuccess }: LoginPageProps) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await api.login(email, password);
      setStoredToken(res.access_token);
      onSuccess(res.user);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-brand-gradient flex items-center justify-center p-6">
      <div className="w-full max-w-md bg-white text-ink rounded-3xl p-8 shadow-xl border border-white/40">
        <div className="flex items-center gap-3 mb-6">
          <div className="h-11 w-11 rounded-full bg-navy text-white flex items-center justify-center">
            <Shield className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-tight">Honeypot Command</h1>
            <p className="text-xs text-ink/70">Agentic AI Interactive Console</p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="email" className="block text-xs font-semibold uppercase tracking-wide mb-1.5">
              Officer Email
            </label>
            <input
              id="email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="admin@tnpolice-demo.local"
              className="w-full rounded-full border border-ink/25 bg-white px-4 py-2.5 text-sm text-ink focus:outline-none focus:ring-2 focus:ring-royal"
            />
          </div>

          <div>
            <label htmlFor="password" className="block text-xs font-semibold uppercase tracking-wide mb-1.5">
              Password
            </label>
            <input
              id="password"
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter password from .env"
              className="w-full rounded-full border border-ink/25 bg-white px-4 py-2.5 text-sm text-ink focus:outline-none focus:ring-2 focus:ring-royal"
            />
          </div>

          {error && (
            <div className="rounded-2xl bg-danger text-white px-4 py-2.5 text-xs font-semibold">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full inline-flex items-center justify-center gap-2 rounded-full bg-lime text-ink font-bold text-sm py-3 hover:opacity-90 transition disabled:opacity-60"
          >
            <Lock className="h-4 w-4" />
            {loading ? "Signing in..." : "Enter Command Console"}
          </button>
        </form>

        <p className="mt-6 text-[11px] text-ink/60 text-center">
          Demo environment only. Authorized test accounts & consenting participants.
        </p>
      </div>
    </div>
  );
}
