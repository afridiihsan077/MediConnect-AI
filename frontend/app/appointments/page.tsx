"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import {
  api, errorMessage, getToken, isAuthError,
  type AppointmentRead, type DoctorRead, type HospitalRead,
} from "@/lib/api";
import { Empty, ErrorBox, Loading, LoginPrompt, formatDate } from "../components/ui";

function AppointmentsInner() {
  const bookedRef = useSearchParams().get("booked");
  const [appointments, setAppointments] = useState<AppointmentRead[]>([]);
  const [doctors, setDoctors] = useState<Map<string, DoctorRead>>(new Map());
  const [hospitals, setHospitals] = useState<Map<string, HospitalRead>>(new Map());
  const [filter, setFilter] = useState<"all" | "booked" | "cancelled">("all");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [needsLogin, setNeedsLogin] = useState(false);
  const [loading, setLoading] = useState(true);
  const [cancelling, setCancelling] = useState<string | null>(null);
  const [confirmId, setConfirmId] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!getToken()) { setNeedsLogin(true); setLoading(false); return; }
    setNeedsLogin(false); setLoading(true); setError("");
    try {
      const [appts, docs, hosps] = await Promise.all([
        api.myAppointments(),
        api.listDoctors().catch(() => [] as DoctorRead[]),
        api.listHospitals().catch(() => [] as HospitalRead[]),
      ]);
      setAppointments(appts);
      setDoctors(new Map(docs.map((d) => [d.id, d])));
      setHospitals(new Map(hosps.map((h) => [h.id, h])));
    } catch (e) {
      if (isAuthError(e)) setNeedsLogin(true);
      else setError(errorMessage(e));
    } finally { setLoading(false); }
  }, []);

  useEffect(() => { load(); }, [load]);

  async function cancel(id: string) {
    setCancelling(id); setError(""); setNotice("");
    try {
      await api.cancel(id, "Cancelled by patient");
      setNotice("Appointment cancelled. The demo slot is available again.");
      setConfirmId(null);
      await load();
    } catch (e) { setError(errorMessage(e)); }
    finally { setCancelling(null); }
  }

  const visible = useMemo(
    () => appointments.filter((a) => filter === "all" || a.status === filter),
    [appointments, filter]);

  return (
    <div>
      <p className="eyebrow">Your bookings</p>
      <h1>My appointments</h1>
      <p className="subtitle">
        Keep your MC- reference code for your visit. Demo slots are synthetic; the booking record
        and reference are real within this system.
      </p>

      {bookedRef && (
        <div className="banner success" role="status">
          Booking confirmed — reference code <strong>{bookedRef}</strong>.
        </div>
      )}
      {notice && <div className="banner success" role="status">{notice}</div>}
      {needsLogin && <LoginPrompt what="view your appointments" />}
      {error && <ErrorBox message={error} onRetry={load} />}
      {loading && <Loading label="Loading your appointments…" />}

      {!needsLogin && !loading && (
        <div className="chips" role="group" aria-label="Filter appointments by status">
          {(["all", "booked", "cancelled"] as const).map((f) => (
            <button key={f} type="button" className={`chip ${filter === f ? "active" : ""}`}
              aria-pressed={filter === f} onClick={() => setFilter(f)}>
              {f === "all" ? "All" : f === "booked" ? "Booked" : "Cancelled"}
              {` (${f === "all" ? appointments.length : appointments.filter((a) => a.status === f).length})`}
            </button>
          ))}
        </div>
      )}

      {!loading && !needsLogin && !error && visible.length === 0 && (
        <Empty title={appointments.length === 0 ? "No appointments yet" : "Nothing in this filter"}>
          <p style={{ marginBottom: 14 }}>Find a verified doctor and book your first visit.</p>
          <Link href="/doctors" className="btn">Browse verified doctors</Link>
        </Empty>
      )}

      {visible.map((a) => {
        const doctor = doctors.get(a.doctor_id);
        const hospital = hospitals.get(a.hospital_id);
        return (
          <article key={a.id} className="card appt">
            <div>
              <span className="ref">{a.reference_code}</span>{" "}
              <span className={`badge ${a.status === "booked" ? "booked" : "cancelled"}`}>{a.status}</span>{" "}
              <span className="badge demo">Demo slot</span>
              <p style={{ marginTop: 8 }}>
                <strong>{a.doctor_name ?? doctor?.full_name ?? "Doctor"}</strong>
                {doctor?.specialties[0] ? ` · ${doctor.specialties[0].name}` : ""}
                {(a.hospital_name ?? hospital?.name) ? ` · ${a.hospital_name ?? hospital?.name}` : ""}
              </p>
              {a.slot_date && (
                <p className="meta">
                  Visit: {formatDate(a.slot_date)}
                  {a.slot_start_time ? ` · ${a.slot_start_time.slice(0, 5)}` : ""}
                  {a.slot_end_time ? `–${a.slot_end_time.slice(0, 5)}` : ""}
                </p>
              )}
              <p className="meta">Booked on {formatDate(a.booked_at)}</p>
              {a.reason_note && <p className="meta">Reason: {a.reason_note}</p>}
              {a.status === "cancelled" && a.cancellation_reason && (
                <p className="meta">Cancellation: {a.cancellation_reason}</p>
              )}
              {!doctor && !a.doctor_name && (
                <p className="meta">Doctor details are not in the public verified list, so only the reference is shown.</p>
              )}
            </div>
            {a.status === "booked" && (
              confirmId === a.id ? (
                <div>
                  <p className="meta">Cancel this appointment?</p>
                  <div className="form-actions" style={{ marginTop: 8 }}>
                    <button type="button" className="btn danger" disabled={cancelling === a.id}
                      onClick={() => cancel(a.id)}>
                      {cancelling === a.id ? "Cancelling…" : "Yes, cancel"}
                    </button>
                    <button type="button" className="btn secondary" onClick={() => setConfirmId(null)}>Keep it</button>
                  </div>
                </div>
              ) : (
                <button type="button" className="btn danger" onClick={() => setConfirmId(a.id)}>
                  Cancel appointment
                </button>
              )
            )}
          </article>
        );
      })}
    </div>
  );
}

export default function AppointmentsPage() {
  return <Suspense fallback={<Loading label="Loading appointments…" />}><AppointmentsInner /></Suspense>;
}
