"use client";

import Link from "next/link";
import type { DoctorRead } from "@/lib/api";

export function Loading({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="state" role="status" aria-live="polite">
      <div className="spinner" aria-hidden="true" />
      <strong>{label}</strong>
    </div>
  );
}

export function Empty({ title, children }: { title: string; children?: React.ReactNode }) {
  return (
    <div className="state">
      <strong>{title}</strong>
      {children}
    </div>
  );
}

export function ErrorBox({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="banner emergency" role="alert">
      <p>{message}</p>
      {onRetry && (
        <button type="button" className="btn secondary small-btn" style={{ marginTop: 10 }} onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}

export function LoginPrompt({ what }: { what: string }) {
  return (
    <div className="banner" role="note">
      Please <Link href="/login">log in</Link> to {what}. New here?{" "}
      <Link href="/register">Create a patient account</Link>.
      <div className="small" style={{ marginTop: 6 }}>
        Demo (dev seed only): <code>patient@example.com</code> / <code>Patient1234!</code>
      </div>
    </div>
  );
}

export function initials(name: string): string {
  const parts = name.replace(/^(Dr\.|Prof\. Dr\.|Prof\.)\s*/i, "").split(/\s+/).filter(Boolean);
  return ((parts[0]?.[0] ?? "D") + (parts[1]?.[0] ?? "")).toUpperCase();
}

export function feeText(fee: number | null): string {
  return fee != null ? `PKR ${Number(fee).toLocaleString("en-PK")}` : "Fee not published";
}

export function DoctorCard({ doctor, hospitalName }: { doctor: DoctorRead; hospitalName?: string }) {
  const primary = doctor.specialties.find((s) => s.is_primary) ?? doctor.specialties[0];
  return (
    <article className="person-card">
      <div className="avatar" aria-hidden="true">{initials(doctor.full_name)}</div>
      <h3>{doctor.full_name}</h3>
      <div className="badge-row">
        {doctor.is_verified && <span className="badge verified">PM&amp;DC verified</span>}
        {primary && <span className="badge">{primary.name}</span>}
      </div>
      {doctor.specialties.length > 1 && (
        <p className="meta">{doctor.specialties.map((s) => s.name).join(" · ")}</p>
      )}
      {hospitalName && <p className="meta">{hospitalName}</p>}
      {doctor.qualification_text && <p className="meta">{doctor.qualification_text}</p>}
      <p className="meta">
        {doctor.years_experience != null ? `${doctor.years_experience} years experience` : "Experience not recorded"}
        {" · "}{feeText(doctor.consultation_fee)}
      </p>
      <div className="spacer" />
      <Link href={`/doctors/${doctor.id}`} className="btn secondary" aria-label={`View ${doctor.full_name} and book`}>
        View profile &amp; book
      </Link>
    </article>
  );
}

export function formatDate(iso: string): string {
  const d = new Date(`${iso.slice(0, 10)}T00:00:00`);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short", year: "numeric" });
}
export function formatTime(t: string): string {
  const [h, m] = t.split(":").map(Number);
  if (Number.isNaN(h)) return t.slice(0, 5);
  const suffix = h >= 12 ? "PM" : "AM";
  const hour = h % 12 === 0 ? 12 : h % 12;
  return `${hour}:${String(m ?? 0).padStart(2, "0")} ${suffix}`;
}
export function isoDay(offset: number): string {
  const d = new Date();
  d.setDate(d.getDate() + offset);
  const local = new Date(d.getTime() - d.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 10);
}
