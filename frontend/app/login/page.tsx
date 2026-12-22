"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { api, ApiError } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await api.login(email, password);
      router.push("/");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Login failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div style={{ maxWidth: 420 }}>
      <h1>Login</h1>
      <p className="subtitle">Access your appointments and AI-assisted tools.</p>
      <form onSubmit={submit} className="card">
        <input
          type="email"
          placeholder="Email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
        />
        <input
          type="password"
          placeholder="Password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
          style={{ marginTop: 10 }}
        />
        {error && <p className="error">{error}</p>}
        <button className="btn" type="submit" disabled={busy} style={{ marginTop: 12 }}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
      </form>
      <p className="meta" style={{ marginTop: 12 }}>
        Don&apos;t have an account? <Link href="/register">Create one</Link>
      </p>
      <div className="banner info" style={{ marginTop: 16 }}>
        <strong>Demo accounts (dev seed):</strong>
        <br />
        Patient: <code>patient@example.com</code> / <code>Patient1234!</code>
        <br />
        Admin: <code>admin@example.com</code> / <code>Admin1234!</code>
      </div>
    </div>
  );
}
