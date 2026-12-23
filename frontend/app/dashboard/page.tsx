"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import {
  api, errorMessage, getToken, isAuthError,
  type AppointmentRead, type UserRead,
} from "@/lib/api";
import { Empty, ErrorBox, Loading, LoginPrompt, formatDate, initials } from "../components/ui";

export default function DashboardPage() {
  const router = useRouter();
  const [user, setUser] = useState<UserRead | null>(null);
  const [appointments, setAppointments] = useState<AppointmentRead[]>([]);
  const [error, setError] = useState("");
  const [needsLogin, setNeedsLogin] = useState(false);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    if (!getToken()) { setNeedsLogin(true); setLoading(false); return; }
    setLoading(true); setError("");
    try {
      const [me, appts] = await Promise.all([
        api.me(),
        api.myAppointments().catch(() => [] as AppointmentRead[]),
      ]);
      setUser(me); setAppointments(appts);
    } catch (e) {
      if (isAuthError(e)) setNeedsLogin(true);
      else setError(errorMessage(e));
    } finally { setLoading(false); }
  }, []);

  useEffect(() => { load(); }, [load]);

  if (loading) return <Loading label="Loading your dashboard…" />;
  if (needsLogin) return (
    <div><h1>Dashboard</h1><LoginPrompt what="view your dashboard" /></div>
  );
  if (error && !user) return <div><h1>Dashboard</h1><ErrorBox message={error} onRetry={load} /></div>;
  if (!user) return <Empty title="Profile unavailable" />;

  const booked = appointments.filter((a) => a.status === "booked");
  const cancelled = appointments.filter((a) => a.status === "cancelled");
  const recent = appointments.slice(0, 3);

  return (
    <div>
      <p className="eyebrow">Dashboard</p>
      <h1>Assalam-o-Alaikum, {user.full_name.split(" ")[0]}</h1>
      <p className="subtitle">Your profile, bookings, and quick actions in one place.</p>

      <div className="grid">
        <section className="person-card" aria-label="Your profile">
          <div className="avatar" aria-hidden="true">{initials(user.full_name)}</div>
          <h3>{user.full_name}</h3>
          <div className="badge-row"><span className="badge">{user.role.replace("_", " ")}</span></div>
          <p className="meta">{user.email}</p>
          <p className="meta">{user.phone ?? "Phone not added"}</p>
          <p className="meta">Member since {formatDate(user.created_at)}</p>
          <div className="spacer" />
          <button type="button" className="btn secondary"
            onClick={() => { api.logout(); router.push("/"); }}>Log out</button>
        </section>

        <section className="person-card" aria-label="Appointment summary">
          <h3>Appointments</h3>
          <div className="stats" style={{ gridTemplateColumns: "1fr 1fr", margin: "12px 0" }}>
            <div className="stat" style={{ boxShadow: "none" }}><b>{booked.length}</b><span>booked</span></div>
            <div className="stat" style={{ boxShadow: "none" }}><b>{cancelled.length}</b><span>cancelled</span></div>
          </div>
          {recent.length === 0
            ? <p className="meta">No bookings yet.</p>
            : recent.map((a) => (
              <p key={a.id} className="meta">
                <strong>{a.reference_code}</strong> · {a.status}{a.doctor_name ? ` · ${a.doctor_name}` : ""}{a.slot_date ? ` · visit ${formatDate(a.slot_date)}${a.slot_start_time ? ` ${a.slot_start_time.slice(0, 5)}` : ""}` : ` · booked ${formatDate(a.booked_at)}`}
              </p>
            ))}
          <div className="spacer" />
          <Link href="/appointments" className="btn secondary">Manage appointments</Link>
        </section>

        <section className="person-card" aria-label="Quick actions">
          <h3>What would you like to do?</h3>
          <p className="meta">Start with symptoms, or browse directly if you already know the specialty.</p>
          <div className="spacer" />
          <div style={{ display: "grid", gap: 9 }}>
            <Link href="/symptoms" className="btn">Check symptoms</Link>
            <Link href="/doctors" className="btn secondary">Find verified doctors</Link>
            <Link href="/hospitals" className="btn secondary">Explore hospitals</Link>
            <Link href="/rag" className="btn secondary">Health information</Link>
          </div>
        </section>
      </div>

      {user.role !== "patient" && (
        <div className="banner">
          You are signed in as <strong>{user.role.replace("_", " ")}</strong>. The appointments page
          shows the bookings your role is allowed to see. Patient self-booking is available only to
          patient accounts.
        </div>
      )}

      <div className="banner warn">
        <strong>Emergency?</strong> Chest pain, severe breathing difficulty, uncontrolled bleeding,
        or stroke signs need emergency care now — do not wait for a routine appointment.
      </div>
    </div>
  );
}
