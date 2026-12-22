"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { api, errorMessage } from "@/lib/api";

export default function RegisterPage() {
  const router = useRouter();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [consent, setConsent] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    if (fullName.trim().length < 2) { setError("Enter your full name."); return; }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) { setError("Enter a valid email address."); return; }
    if (password.length < 8) { setError("Password must be at least 8 characters."); return; }
    if (password !== confirm) { setError("Passwords do not match."); return; }
    if (!consent) { setError("Please confirm you understand this is guidance, not a diagnosis."); return; }
    setBusy(true);
    try {
      await api.register({
        email: email.trim(), password, full_name: fullName.trim(),
        phone: phone.trim() ? phone.trim() : null,
      });
      await api.login(email.trim(), password);
      router.push("/dashboard");
    } catch (err) { setError(errorMessage(err)); }
    finally { setBusy(false); }
  }

  return (
    <div className="auth-wrap">
      <p className="eyebrow">Patient account</p>
      <h1>Create account</h1>
      <p className="subtitle">Register as a patient to use symptom guidance and booking. Doctor and hospital accounts are created by hospital staff, not self-service.</p>
      <form onSubmit={submit} className="card" noValidate>
        <label className="field" htmlFor="name" style={{ marginTop: 0 }}>Full name</label>
        <input id="name" type="text" autoComplete="name" value={fullName}
          onChange={(e) => setFullName(e.target.value)} required placeholder="Your full name" />
        <label className="field" htmlFor="email">Email</label>
        <input id="email" type="email" autoComplete="email" value={email}
          onChange={(e) => setEmail(e.target.value)} required placeholder="you@example.com" />
        <label className="field" htmlFor="phone">Phone (optional)</label>
        <input id="phone" type="tel" autoComplete="tel" value={phone}
          onChange={(e) => setPhone(e.target.value)} placeholder="03xx xxxxxxx" />
        <label className="field" htmlFor="password">Password</label>
        <input id="password" type="password" autoComplete="new-password" value={password}
          onChange={(e) => setPassword(e.target.value)} required minLength={8}
          aria-describedby="pw-hint" placeholder="At least 8 characters" />
        <p className="field-hint" id="pw-hint">Use at least 8 characters. Never reuse your email password.</p>
        <label className="field" htmlFor="confirm">Confirm password</label>
        <input id="confirm" type="password" autoComplete="new-password" value={confirm}
          onChange={(e) => setConfirm(e.target.value)} required placeholder="Repeat password" />
        <label style={{ display: "flex", gap: 10, marginTop: 16, fontSize: 14, alignItems: "flex-start" }}>
          <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)}
            style={{ width: "auto", marginTop: 3 }} />
          <span>I understand MediConnect AI gives specialty guidance only — it does not diagnose or treat, and emergency symptoms need emergency care.</span>
        </label>
        {error && <p className="error" role="alert">{error}</p>}
        <div className="form-actions">
          <button className="btn" type="submit" disabled={busy}>{busy ? "Creating account…" : "Create account"}</button>
        </div>
      </form>
      <p className="meta">Already have an account? <Link href="/login">Sign in</Link></p>
    </div>
  );
}
