"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";
import { api, ApiError, AppointmentRead, getToken } from "@/lib/api";

function AppointmentsInner() {
  const search = useSearchParams();
  const bookedRef = search.get("booked");
  const [appointments, setAppointments] = useState<AppointmentRead[]>([]);
  const [error, setError] = useState("");
  const [needsLogin, setNeedsLogin] = useState(false);
  const [loading, setLoading] = useState(true);

  const load = useCallback(() => {
    if (!getToken()) {
      setNeedsLogin(true);
      setLoading(false);
      return;
    }
    setNeedsLogin(false);
    api
      .myAppointments()
      .then(setAppointments)
      .catch((e) => {
        if (e instanceof ApiError && e.status === 401) {
          setNeedsLogin(true);
        } else {
          setError(e instanceof ApiError ? e.message : "Failed to load — please try again");
        }
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(load, [load]);

  async function cancel(id: string) {
    try {
      await api.cancel(id, "Cancelled by patient");
      load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Cancellation failed");
    }
  }

  return (
    <div>
      <h1>My Appointments</h1>
      {bookedRef && (
        <div className="banner info">
          ✅ Booking confirmed — reference code <strong>{bookedRef}</strong>. Keep it for your visit.
        </div>
      )}
      {needsLogin && (
        <div className="banner info">
          Please <Link href="/login">log in</Link> to view your appointments. Demo account:{" "}
          <code>patient@example.com</code> / <code>Patient1234!</code>
        </div>
      )}
      {error && <p className="error">{error}</p>}
      {loading && <p className="meta">Loading…</p>}

      {!loading && appointments.length === 0 && !error && !needsLogin && (
        <p className="meta">No appointments yet. Find a doctor to book your first visit.</p>
      )}

      {appointments.map((a) => (
        <div key={a.id} className="card">
          <strong>{a.reference_code}</strong>
          <span style={{ marginLeft: 10 }} className="meta">
            status: {a.status}
          </span>
          {a.reason_note && <p className="meta">Reason: {a.reason_note}</p>}
          {a.status === "booked" && (
            <button className="btn danger" style={{ marginTop: 8 }} onClick={() => cancel(a.id)}>
              Cancel appointment
            </button>
          )}
        </div>
      ))}
    </div>
  );
}

export default function AppointmentsPage() {
  return (
    <Suspense fallback={<p className="meta">Loading…</p>}>
      <AppointmentsInner />
    </Suspense>
  );
}
