"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api, ApiError, AppointmentRead, SlotRead, getToken } from "@/lib/api";

function nextDays(n: number): string[] {
  const out: string[] = [];
  const today = new Date();
  for (let i = 0; i < n; i++) {
    const d = new Date(today);
    d.setDate(today.getDate() + i);
    out.push(d.toISOString().slice(0, 10));
  }
  return out;
}

export default function DoctorDetailPage() {
  const { doctorId } = useParams<{ doctorId: string }>();
  const router = useRouter();
  const [slots, setSlots] = useState<SlotRead[]>([]);
  const [day, setDay] = useState(nextDays(7)[0]);
  const [error, setError] = useState("");
  const [booking, setBooking] = useState("");
  const [needsLogin, setNeedsLogin] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!getToken()) {
      setNeedsLogin(true);
      setSlots([]);
      setLoading(false);
      return;
    }
    setNeedsLogin(false);
    setLoading(true);
    api
      .listSlots(doctorId, day)
      .then(setSlots)
      .catch((e) => {
        if (e instanceof ApiError && e.status === 401) setNeedsLogin(true);
        else setError(e instanceof ApiError ? e.message : "Failed to load slots");
      })
      .finally(() => setLoading(false));
  }, [doctorId, day]);

  async function book(slotId: string) {
    setError("");
    setBooking("Booking…");
    try {
      const appt: AppointmentRead = await api.book(slotId);
      router.push(`/appointments?booked=${appt.reference_code}`);
    } catch (e) {
      setBooking("");
      setError(
        e instanceof ApiError
          ? e.status === 409
            ? "Someone just booked this slot — please pick another."
            : e.message
          : "Booking failed"
      );
    }
  }

  return (
    <div>
      <h1>Available Slots</h1>
      <p className="subtitle">Pick a date, then a time slot. Booking is protected against double-booking.</p>

      <div style={{ margin: "12px 0" }}>
        {nextDays(7).map((d) => (
          <button key={d} className={`slot ${d === day ? "active" : ""}`} onClick={() => setDay(d)}
            style={d === day ? { background: "var(--teal)", color: "white" } : undefined}>
            {d.slice(5)}
          </button>
        ))}
      </div>

      {needsLogin && (
        <div className="banner info">
          Please <Link href="/login">log in</Link> to view and book slots. Demo account:{" "}
          <code>patient@example.com</code> / <code>Patient1234!</code>
        </div>
      )}
      {error && <p className="error">{error}</p>}
      {booking && <p className="meta">{booking}</p>}
      {loading && <p className="meta">Loading slots…</p>}
      {!loading && slots.length === 0 && !error && !needsLogin && (
        <p className="meta">No available slots on this date.</p>
      )}

      <div>
        {slots.map((s) => (
          <span key={s.id} className="slot" onClick={() => book(s.id)}>
            {s.start_time.slice(0, 5)} – {s.end_time.slice(0, 5)}
          </span>
        ))}
      </div>
    </div>
  );
}
