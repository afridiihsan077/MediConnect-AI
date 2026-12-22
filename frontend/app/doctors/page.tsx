"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, ApiError, DoctorRead } from "@/lib/api";

export default function DoctorsPage() {
  const [doctors, setDoctors] = useState<DoctorRead[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .listDoctors()
      .then(setDoctors)
      .catch((e) => setError(e instanceof ApiError ? e.message : "Failed to load doctors"))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div>
      <h1>Verified Doctors</h1>
      <p className="subtitle">
        Only approved, verified profiles are listed. Missing information (fee, experience) is
        shown as “not published” — it is never treated as a negative.
      </p>
      {error && <p className="error">{error}</p>}
      {loading && <p className="meta">Loading…</p>}

      <div className="grid">
        {doctors.map((d) => (
          <div key={d.id} className="doctor-card">
            <h3>{d.full_name}</h3>
            {d.specialties.length > 0 && (
              <p className="meta">
                {d.specialties.map((s) => s.name).join(", ")}
              </p>
            )}
            <p className="meta">
              {d.years_experience != null ? `${d.years_experience} yrs experience` : "Experience not recorded"}
              {d.consultation_fee != null ? ` · PKR ${d.consultation_fee}` : " · fee not published"}
            </p>
            {d.qualification_text && <p className="meta">{d.qualification_text}</p>}
            <Link href={`/doctors/${d.id}`} className="btn secondary" style={{ marginTop: 8 }}>
              View slots & book
            </Link>
          </div>
        ))}
      </div>
      {!loading && doctors.length === 0 && !error && (
        <p className="meta">No approved doctors yet. Check back soon.</p>
      )}
    </div>
  );
}
