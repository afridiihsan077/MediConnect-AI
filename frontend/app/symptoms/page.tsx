"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, ApiError, AnalysisResponse, getToken } from "@/lib/api";

export default function SymptomsPage() {
  const [text, setText] = useState("");
  const [result, setResult] = useState<AnalysisResponse | null>(null);
  const [error, setError] = useState("");
  const [needsLogin, setNeedsLogin] = useState(false);
  const [loading, setLoading] = useState(false);

  // Read localStorage only after mount so SSR and client render agree
  // (calling getToken() during render caused a hydration mismatch).
  useEffect(() => {
    if (!getToken()) setNeedsLogin(true);
  }, []);

  async function analyze() {
    setError("");
    setResult(null);
    if (!getToken()) {
      setNeedsLogin(true);
      return;
    }
    setLoading(true);
    try {
      setResult(await api.analyzeSymptoms(text));
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) {
        setNeedsLogin(true);
      } else {
        setError(e instanceof ApiError ? e.message : "Analysis failed — please try again");
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <h1>Symptom Checker</h1>
      <p className="subtitle">
        Describe your symptoms in your own words (English or Roman Urdu). This is guidance for
        choosing a specialty — not a diagnosis.
      </p>

      <div className="card">
        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="e.g. I have an itchy rash on my arms for three days…"
        />
        <div style={{ marginTop: 12 }}>
          <button className="btn" onClick={analyze} disabled={loading || text.trim().length < 3}>
            {loading ? "Analyzing…" : "Analyze symptoms"}
          </button>
        </div>
        {needsLogin && (
          <div className="banner info" style={{ marginTop: 12 }}>
            Please <Link href="/login">log in</Link> first — the symptom checker is available to
            registered patients. Demo account: <code>patient@example.com</code> / <code>Patient1234!</code>
          </div>
        )}
        {error && <p className="error">{error}</p>}
      </div>

      {result?.emergency_flag && (
        <div className="banner emergency">
          ⚠ EMERGENCY WARNING: {result.emergency_reason}. Please seek immediate medical care now —
          booking a routine appointment is not the right first step.
        </div>
      )}

      {result && (
        <div className="card">
          {result.mode === "mock" && (
            <p className="meta" style={{ marginBottom: 8 }}>
              Simplified mode — deterministic keyword analysis.
            </p>
          )}
          {result.primary_specialty ? (
            <>
              <h2 style={{ color: "var(--teal-dark)", fontSize: 20 }}>
                Suggested specialty: {result.primary_specialty}
              </h2>
              {result.alternate_specialty && (
                <p className="meta">Alternate: {result.alternate_specialty} · confidence: {result.confidence}</p>
              )}
            </>
          ) : (
            <h2 style={{ color: "var(--teal-dark)", fontSize: 18 }}>
              Could not map to a specialty — please browse the full list.
            </h2>
          )}
          <p style={{ margin: "10px 0" }}>{result.rationale}</p>

          {result.followup_questions.length > 0 && (
            <div className="banner info">
              Your doctor may ask: {result.followup_questions.join(" · ")}
            </div>
          )}

          <p className="meta" style={{ margin: "10px 0" }}>{result.guidance}</p>

          {result.suggested_doctors.length > 0 && (
            <>
              <h3 style={{ margin: "12px 0 8px", color: "var(--teal-dark)" }}>Doctors with open slots:</h3>
              <div className="grid">
                {result.suggested_doctors.map((d) => (
                  <div key={d.doctor_id} className="doctor-card">
                    <h3>{d.full_name}</h3>
                    <p className="meta">
                      {d.specialty} · {d.open_slots_next_7d} open slots (7 days)
                      {d.consultation_fee != null ? ` · PKR ${d.consultation_fee}` : " · fee not published"}
                    </p>
                    <Link href={`/doctors/${d.doctor_id}`} className="btn secondary">
                      View & book
                    </Link>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
}
