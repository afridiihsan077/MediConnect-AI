"use client";

import Link from "next/link";

export default function HomePage() {
  return (
    <div>
      <h1>Find the right doctor, faster.</h1>
      <p className="subtitle">
        Describe your symptoms in your own words — MediConnect AI suggests the right medical
        specialty and helps you book a verified doctor in Peshawar.
      </p>

      <div className="grid">
        <div className="card">
          <h2 style={{ color: "var(--teal-dark)", fontSize: 18, marginBottom: 8 }}>
            🩺 Symptom Checker
          </h2>
          <p className="meta">
            Describe how you feel. AI suggests a specialty (guidance only — never a diagnosis).
            Emergency symptoms get an immediate warning banner.
          </p>
          <Link href="/symptoms" className="btn" style={{ marginTop: 12 }}>
            Start symptom check
          </Link>
        </div>

        <div className="card">
          <h2 style={{ color: "var(--teal-dark)", fontSize: 18, marginBottom: 8 }}>
            👨‍⚕️ Find Doctors
          </h2>
          <p className="meta">
            Browse verified doctors by specialty and city. Transparent ranking shows exactly why
            each doctor is positioned where they are.
          </p>
          <Link href="/doctors" className="btn" style={{ marginTop: 12 }}>
            Browse doctors
          </Link>
        </div>

        <div className="card">
          <h2 style={{ color: "var(--teal-dark)", fontSize: 18, marginBottom: 8 }}>
            📅 My Appointments
          </h2>
          <p className="meta">
            View your bookings with their MC- reference codes, and cancel any appointment you no
            longer need — the slot instantly becomes available again.
          </p>
          <Link href="/appointments" className="btn" style={{ marginTop: 12 }}>
            View appointments
          </Link>
        </div>
      </div>

      <div className="banner info">
        Simplified (Mock) Mode is active by default — the full system runs without any paid AI
        service. Safety behavior is identical in both modes.
      </div>
    </div>
  );
}
