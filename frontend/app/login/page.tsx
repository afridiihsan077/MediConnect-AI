"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { api, errorMessage } from "@/lib/api";
import { Loading } from "../components/ui";

function LoginInner() {
  const router = useRouter();
  const next = useSearchParams().get("next");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) { setError("Enter a valid email address."); return; }
    if (!password) { setError("Enter your password."); return; }
    setBusy(true);
    try {
      await api.login(email.trim(), password);
      const me = await api.me().catch(() => null);
      const safeNext = next && next.startsWith("/") && !next.startsWith("//") ? next : null;
      router.push(safeNext ?? (me && me.role !== "patient" ? "/appointments" : "/dashboard"));
    } catch (err) { setError(errorMessage(err)); }
    finally { setBusy(false); }
  }

  return (
    <div className="auth-wrap">
      <p className="eyebrow">Welcome back</p>
      <h1>Log in</h1>
      <p className="subtitle">Access symptom guidance, booking, and your appointments.</p>
      <form onSubmit={submit} className="card" noValidate>
        <label className="field" htmlFor="email" style={{ marginTop: 0 }}>Email</label>
        <input id="email" type="email" autoComplete="email" value={email}
          onChange={(e) => setEmail(e.target.value)} required placeholder="you@example.com" />
        <label className="field" htmlFor="password">Password</label>
        <input id="password" type="password" autoComplete="current-password" value={password}
          onChange={(e) => setPassword(e.target.value)} required placeholder="Your password" />
        {error && <p className="error" role="alert">{error}</p>}
        <div className="form-actions">
          <button className="btn" type="submit" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
        </div>
      </form>
      <p className="meta">Don&apos;t have an account? <Link href="/register">Create a patient account</Link></p>
      <div className="banner">
        <strong>Demo account (dev seed only):</strong>
        <br />Patient: <code>patient@example.com</code> / <code>Patient1234!</code>
        <br /><span className="small">Remove demo accounts before any real deployment.</span>
      </div>
    </div>
  );
}

export default function LoginPage() {
  return <Suspense fallback={<Loading label="Loading login…" />}><LoginInner /></Suspense>;
}
