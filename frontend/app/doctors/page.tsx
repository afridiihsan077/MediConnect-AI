"use client";

import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import { api, errorMessage, type DoctorRead, type HospitalRead, type SpecialtyRead } from "@/lib/api";
import { DoctorCard, Empty, ErrorBox, Loading } from "../components/ui";

function DoctorsInner() {
  const search = useSearchParams();
  const [doctors, setDoctors] = useState<DoctorRead[]>([]);
  const [specialties, setSpecialties] = useState<SpecialtyRead[]>([]);
  const [hospitals, setHospitals] = useState<HospitalRead[]>([]);
  const [query, setQuery] = useState("");
  const [specialtyId, setSpecialtyId] = useState(search.get("specialty_id") ?? "");
  const [hospitalId, setHospitalId] = useState(search.get("hospital_id") ?? "");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const [docs, specs, hosps] = await Promise.all([
        api.listDoctors({ specialty_id: specialtyId || undefined, hospital_id: hospitalId || undefined }),
        api.listSpecialties(),
        api.listHospitals(),
      ]);
      setDoctors(docs); setSpecialties(specs); setHospitals(hosps);
    } catch (e) { setError(errorMessage(e)); }
    finally { setLoading(false); }
  }, [specialtyId, hospitalId]);

  useEffect(() => { load(); }, [load]);

  const hospitalName = useMemo(() => new Map(hospitals.map((h) => [h.id, h.name])), [hospitals]);
  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    const verified = doctors.filter((d) => d.is_verified && d.approval_status === "approved");
    if (!q) return verified;
    return verified.filter((d) =>
      [d.full_name, d.qualification_text ?? "", hospitalName.get(d.hospital_id) ?? "",
       ...d.specialties.map((s) => s.name)].join(" ").toLowerCase().includes(q));
  }, [doctors, query, hospitalName]);

  return (
    <div>
      <p className="eyebrow">Directory</p>
      <h1>Verified doctors in Peshawar</h1>
      <p className="subtitle">
        Only approved, PM&amp;DC-verified doctors are listed. Doctors still pending verification
        stay hidden. Unpublished fees are shown as “not published” — never invented.
      </p>

      <div className="toolbar" role="search">
        <label>Search by name, specialty or hospital
          <input type="search" value={query} onChange={(e) => setQuery(e.target.value)}
            placeholder="e.g. cardiology, ENT, Khyber…" aria-label="Search doctors" />
        </label>
        <label>Specialty
          <select value={specialtyId} onChange={(e) => setSpecialtyId(e.target.value)} aria-label="Filter by specialty">
            <option value="">All specialties</option>
            {specialties.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
        </label>
        <label>Hospital
          <select value={hospitalId} onChange={(e) => setHospitalId(e.target.value)} aria-label="Filter by hospital">
            <option value="">All hospitals</option>
            {hospitals.map((h) => <option key={h.id} value={h.id}>{h.name}</option>)}
          </select>
        </label>
      </div>

      {specialties.length > 0 && (
        <div className="chips" aria-label="Quick specialty filters">
          <button type="button" className={`chip ${!specialtyId ? "active" : ""}`} onClick={() => setSpecialtyId("")}>All</button>
          {specialties.slice(0, 14).map((s) => (
            <button key={s.id} type="button" className={`chip ${specialtyId === s.id ? "active" : ""}`}
              onClick={() => setSpecialtyId(specialtyId === s.id ? "" : s.id)}>{s.name}</button>
          ))}
        </div>
      )}

      {error && <ErrorBox message={error} onRetry={load} />}
      {loading && <Loading label="Loading verified doctors…" />}
      {!loading && !error && (
        <p className="meta" role="status">{visible.length} verified doctor{visible.length === 1 ? "" : "s"} found.</p>
      )}
      {!loading && !error && visible.length === 0 && (
        <Empty title="No verified doctors match">
          <p>Try a different specialty or hospital. Some specialties may have no verified doctor yet — we show that honestly instead of listing unverified profiles.</p>
        </Empty>
      )}
      <div className="grid">
        {visible.map((d) => <DoctorCard key={d.id} doctor={d} hospitalName={hospitalName.get(d.hospital_id)} />)}
      </div>
    </div>
  );
}

export default function DoctorsPage() {
  return <Suspense fallback={<Loading label="Loading doctors…" />}><DoctorsInner /></Suspense>;
}
