"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { api, errorMessage, type HospitalRead, type SpecialtyRead } from "@/lib/api";
import { Empty, ErrorBox, Loading } from "../components/ui";

export default function HospitalsPage() {
  const [hospitals, setHospitals] = useState<HospitalRead[]>([]);
  const [specialties, setSpecialties] = useState<SpecialtyRead[]>([]);
  const [query, setQuery] = useState("");
  const [specialtyId, setSpecialtyId] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const [hosps, specs] = await Promise.all([
        api.listHospitals({ specialty_id: specialtyId || undefined }),
        api.listSpecialties(),
      ]);
      setHospitals(hosps); setSpecialties(specs);
    } catch (e) { setError(errorMessage(e)); }
    finally { setLoading(false); }
  }, [specialtyId]);

  useEffect(() => { load(); }, [load]);

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return hospitals;
    return hospitals.filter((h) =>
      [h.name, h.city, h.area ?? "", h.address ?? ""].join(" ").toLowerCase().includes(q));
  }, [hospitals, query]);

  return (
    <div>
      <p className="eyebrow">Directory</p>
      <h1>Hospitals in Peshawar</h1>
      <p className="subtitle">
        Approved hospitals from official sources. Where no official consultant list exists, a
        hospital may show no doctors yet — that gap is stated honestly, not filled with invented data.
      </p>

      <div className="toolbar" role="search">
        <label>Search hospitals
          <input type="search" value={query} onChange={(e) => setQuery(e.target.value)}
            placeholder="Hospital name or area…" aria-label="Search hospitals" />
        </label>
        <label>With specialty
          <select value={specialtyId} onChange={(e) => setSpecialtyId(e.target.value)} aria-label="Filter hospitals by specialty">
            <option value="">Any specialty</option>
            {specialties.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
        </label>
        <label>City
          <input type="text" value="Peshawar" readOnly aria-label="City (Peshawar only in this release)" />
        </label>
      </div>

      {error && <ErrorBox message={error} onRetry={load} />}
      {loading && <Loading label="Loading hospitals…" />}
      {!loading && !error && visible.length === 0 && (
        <Empty title="No hospitals match">
          <p>Try clearing the search or specialty filter.</p>
        </Empty>
      )}

      <div className="grid">
        {visible.map((h) => (
          <article key={h.id} className="person-card">
            <h3>{h.name}</h3>
            <div className="badge-row"><span className="badge">{h.city}</span>{h.area && <span className="badge">{h.area}</span>}</div>
            {h.address && <p className="meta">{h.address}</p>}
            {h.contact_phone && <p className="meta">Phone: {h.contact_phone}</p>}
            {h.contact_email && <p className="meta">Email: {h.contact_email}</p>}
            {!h.address && !h.contact_phone && <p className="meta">Contact details not published in the official source.</p>}
            <div className="spacer" />
            <Link href={`/doctors?hospital_id=${h.id}`} className="btn secondary"
              aria-label={`View verified doctors at ${h.name}`}>
              View verified doctors
            </Link>
          </article>
        ))}
      </div>
    </div>
  );
}
