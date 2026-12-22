"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import {
  api, errorMessage, getToken, isAuthError,
  type AppointmentRead, type DoctorRead, type HospitalRead, type SlotRead,
} from "@/lib/api";
import { Empty, ErrorBox, Loading, LoginPrompt, feeText, formatDate, formatTime, initials, isoDay } from "../../components/ui";

export default function DoctorDetailPage() {
  const { doctorId } = useParams<{ doctorId: string }>();
  const router = useRouter();
  const [doctor, setDoctor] = useState<DoctorRead | null>(null);
  const [hospital, setHospital] = useState<HospitalRead | null>(null);
  const [slots, setSlots] = useState<SlotRead[]>([]);
  const [day, setDay] = useState(isoDay(0));
  const [selected, setSelected] = useState<SlotRead | null>(null);
  const [reason, setReason] = useState("");
  const [confirmed, setConfirmed] = useState<AppointmentRead | null>(null);
  const [error, setError] = useState("");
  const [slotError, setSlotError] = useState("");
  const [needsLogin, setNeedsLogin] = useState(false);
  const [loadingDoctor, setLoadingDoctor] = useState(true);
  const [loadingSlots, setLoadingSlots] = useState(false);
  const [booking, setBooking] = useState(false);

  useEffect(() => {
    let live = true;
    api.getDoctor(doctorId)
      .then(async (d) => {
        if (!live) return;
        setDoctor(d);
        try { setHospital(await api.getHospital(d.hospital_id)); } catch { /* hospital name optional */ }
      })
      .catch((e) => { if (live) setError(errorMessage(e)); })
      .finally(() => { if (live) setLoadingDoctor(false); });
    return () => { live = false; };
  }, [doctorId]);

  const loadSlots = useCallback(async () => {
    if (!getToken()) { setNeedsLogin(true); setSlots([]); return; }
    setNeedsLogin(false); setLoadingSlots(true); setSlotError(""); setSelected(null);
    try { setSlots(await api.listSlots(doctorId, day)); }
    catch (e) {
      if (isAuthError(e)) setNeedsLogin(true);
      else setSlotError(errorMessage(e));
    } finally { setLoadingSlots(false); }
  }, [doctorId, day]);

  useEffect(() => { loadSlots(); }, [loadSlots]);

  async function book() {
    if (!selected) return;
    setBooking(true); setSlotError("");
    try {
      const appt = await api.book(selected.id, reason);
      setConfirmed(appt);
      setSlots((prev) => prev.filter((s) => s.id !== selected.id));
      setSelected(null);
    } catch (e) {
      setSlotError(
        e instanceof Error && e.message.toLowerCase().includes("just booked")
          ? "Someone just booked this slot — please pick another time."
          : errorMessage(e));
      loadSlots();
    } finally { setBooking(false); }
  }

  if (loadingDoctor) return <Loading label="Loading doctor profile…" />;
  if (error && !doctor) return (
    <div><h1>Doctor not available</h1><ErrorBox message={error} />
      <Link href="/doctors" className="btn secondary">Back to verified doctors</Link></div>
  );
  if (!doctor) return <Empty title="Doctor not found" />;

  const days = Array.from({ length: 14 }, (_, i) => isoDay(i));

  return (
    <div>
      <p className="meta"><Link href="/doctors">Doctors</Link> / {doctor.full_name}</p>
      <div className="card">
        <div className="detail-head">
          <div className="avatar" aria-hidden="true">{initials(doctor.full_name)}</div>
          <div>
            <h1 style={{ marginBottom: 4 }}>{doctor.full_name}</h1>
            <div className="badge-row">
              {doctor.is_verified
                ? <span className="badge verified">PM&amp;DC verified</span>
                : <span className="badge demo">Verification pending</span>}
              {doctor.specialties.map((s) => <span key={s.id} className="badge">{s.name}</span>)}
            </div>
            {hospital && <p className="meta">{hospital.name} · {hospital.city}{hospital.area ? ` · ${hospital.area}` : ""}</p>}
          </div>
        </div>
        <dl className="kv">
          <div><dt>Qualification</dt><dd>{doctor.qualification_text ?? "Not published"}</dd></div>
          <div><dt>Experience</dt><dd>{doctor.years_experience != null ? `${doctor.years_experience} years` : "Not recorded"}</dd></div>
          <div><dt>Consultation fee</dt><dd>{feeText(doctor.consultation_fee)}</dd></div>
          <div><dt>Room</dt><dd>{doctor.room_number ?? "Not published"}</dd></div>
        </dl>
        {doctor.bio && <p>{doctor.bio}</p>}
      </div>

      <section className="card" aria-labelledby="slots-title">
        <h2 id="slots-title">Choose a date and time</h2>
        <p className="meta">
          <span className="badge demo">Demo slots</span>{" "}
          Appointment times in this FYP demo are synthetic and labelled — they are not confirmed
          real hospital availability. Booking itself is transaction-protected against double-booking.
        </p>

        {needsLogin && <LoginPrompt what="view and book appointment slots" />}
        {slotError && <ErrorBox message={slotError} onRetry={loadSlots} />}

        {!needsLogin && (
          <>
            <div className="day-row" role="group" aria-label="Choose a date">
              {days.map((d) => {
                const date = new Date(`${d}T00:00:00`);
                return (
                  <button key={d} type="button" className={`day-btn ${d === day ? "active" : ""}`}
                    aria-pressed={d === day} onClick={() => setDay(d)}>
                    <small>{date.toLocaleDateString("en-GB", { weekday: "short" })}</small>
                    <b>{date.toLocaleDateString("en-GB", { day: "numeric", month: "short" })}</b>
                  </button>
                );
              })}
            </div>

            {loadingSlots && <Loading label="Loading available times…" />}
            {!loadingSlots && slots.length === 0 && !slotError && (
              <Empty title={`No demo slots on ${formatDate(day)}`}>
                <p>Try another date. Slots are generated for the demo window only.</p>
              </Empty>
            )}
            <div className="slot-grid" role="group" aria-label={`Available times on ${formatDate(day)}`}>
              {slots.map((s) => (
                <button key={s.id} type="button" className={`slot ${selected?.id === s.id ? "selected" : ""}`}
                  aria-pressed={selected?.id === s.id} onClick={() => setSelected(s)}>
                  {formatTime(s.start_time)} – {formatTime(s.end_time)}
                </button>
              ))}
            </div>

            {selected && !confirmed && (
              <div className="banner" aria-live="polite">
                <strong>Confirm booking</strong>
                <p style={{ marginTop: 6 }}>
                  {doctor.full_name}{hospital ? ` at ${hospital.name}` : ""} · {formatDate(selected.slot_date)} ·{" "}
                  {formatTime(selected.start_time)} – {formatTime(selected.end_time)} · {feeText(doctor.consultation_fee)}
                </p>
                <label className="field" htmlFor="reason">Reason for visit (optional)</label>
                <input id="reason" type="text" maxLength={1000} value={reason}
                  onChange={(e) => setReason(e.target.value)} placeholder="e.g. follow-up, ear pain for 3 days" />
                <div className="form-actions">
                  <button type="button" className="btn" onClick={book} disabled={booking}>
                    {booking ? "Booking…" : "Confirm booking"}
                  </button>
                  <button type="button" className="btn secondary" onClick={() => setSelected(null)} disabled={booking}>
                    Choose another time
                  </button>
                </div>
              </div>
            )}
          </>
        )}

        {confirmed && (
          <div className="banner success" role="status">
            <strong>Booking confirmed.</strong> Reference code <strong>{confirmed.reference_code}</strong>.
            Keep it for your visit. Email confirmation runs in mock mode in this demo, so no real
            email is sent.
            <div className="form-actions">
              <button type="button" className="btn" onClick={() => router.push(`/appointments?booked=${confirmed.reference_code}`)}>
                View my appointments
              </button>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
