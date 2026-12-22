"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, errorMessage, getToken, isAuthError, type AnalysisResponse } from "@/lib/api";
import { Empty, ErrorBox, LoginPrompt, feeText } from "../components/ui";

const EXAMPLES = [
  "Mujhe kaan mein dard hai aur sunai kam de raha hai",
  "I have an itchy skin rash on my arms for three days",
  "Mere ghutne mein dard hai, seedhi chadhne mein takleef hoti hai",
  "Persistent headache with light sensitivity since yesterday",
];

export default function SymptomsPage() {
  const [text, setText] = useState("");
  const [result, setResult] = useState<AnalysisResponse | null>(null);
  const [error, setError] = useState("");
  const [needsLogin, setNeedsLogin] = useState(false);
  const [loading, setLoading] = useState(false);

  useEffect(() => { if (!getToken()) setNeedsLogin(true); }, []);

  async function analyze() {
    setError(""); setResult(null);
    if (!getToken()) { setNeedsLogin(true); return; }
    setLoading(true);
    try { setResult(await api.analyzeSymptoms(text.trim())); }
    catch (e) {
      if (isAuthError(e)) setNeedsLogin(true);
      else setError(errorMessage(e));
    } finally { setLoading(false); }
  }

  const emergency = Boolean(result?.emergency_flag);

  return (
    <div>
      <p className="eyebrow">Guidance, not diagnosis</p>
      <h1>Symptom checker</h1>
      <p className="subtitle">
        Describe your symptoms in English or Roman Urdu. You will get a probable specialty and
        urgency guidance. This tool does not diagnose, prescribe, or replace a doctor.
      </p>

      <div className="card">
        <label className="field" htmlFor="symptoms" style={{ marginTop: 0 }}>How are you feeling?</label>
        <textarea id="symptoms" value={text} maxLength={2000}
          onChange={(e) => setText(e.target.value)}
          placeholder="e.g. Mujhe kaan mein dard hai…" aria-describedby="symptom-hint" />
        <p className="field-hint" id="symptom-hint">
          Include where it hurts, since when, and how severe it feels. {text.length}/2000 characters.
        </p>
        <div className="example-row" aria-label="Example symptom descriptions">
          {EXAMPLES.map((ex) => (
            <button key={ex} type="button" className="chip" onClick={() => setText(ex)}>{ex}</button>
          ))}
        </div>
        <div className="form-actions">
          <button type="button" className="btn" onClick={analyze} disabled={loading || text.trim().length < 3}>
            {loading ? "Analyzing…" : "Analyze symptoms"}
          </button>
          {text && <button type="button" className="btn secondary" onClick={() => { setText(""); setResult(null); }}>Clear</button>}
        </div>
        {needsLogin && <LoginPrompt what="use the symptom checker" />}
        {error && <ErrorBox message={error} onRetry={analyze} />}
        <p className="meta" style={{ marginTop: 12 }}>
          AI mode is disclosed on every result. Currently this runs in Mock Mode: deterministic
          keyword analysis with a red-flag safety layer, not a live medical LLM.
        </p>
      </div>

      {result && emergency && (
        <div className="banner emergency" role="alert" aria-live="assertive">
          <strong>Emergency warning — seek urgent medical care now.</strong>
          <p style={{ marginTop: 6 }}>
            {result.emergency_reason || "Your description contains warning signs."} Routine
            appointment booking has been stopped. Go to the nearest emergency department or call
            your local emergency number.
          </p>
          {result.red_flag_symptoms.length > 0 && (
            <p style={{ marginTop: 6 }}>Warning signs detected: {result.red_flag_symptoms.join(", ")}.</p>
          )}
        </div>
      )}

      {result && !emergency && (
        <section className="card" aria-live="polite" aria-label="Symptom analysis result">
          <div className="badge-row">
            <span className="badge">{result.mode === "mock" ? "Mock Mode — simplified analysis" : `Mode: ${result.mode}`}</span>
            <span className="badge">Confidence: {result.confidence}</span>
          </div>
          {result.primary_specialty ? (
            <>
              <h2>Suggested specialty: {result.primary_specialty}</h2>
              {result.alternate_specialty && <p className="meta">Also consider: {result.alternate_specialty}</p>}
            </>
          ) : (
            <h2>We could not map this to a specialty</h2>
          )}
          <p style={{ margin: "10px 0" }}>{result.rationale}</p>

          {result.followup_questions.length > 0 && (
            <div className="banner">
              <strong>Your doctor may ask:</strong>
              <ul style={{ margin: "8px 0 0 18px" }}>
                {result.followup_questions.map((q) => <li key={q}>{q}</li>)}
              </ul>
            </div>
          )}

          <p className="meta">{result.guidance}</p>

          {result.primary_specialty && result.suggested_doctors.length > 0 && (
            <>
              <h3 style={{ margin: "18px 0 10px" }}>Verified doctors with demo slots in the next 7 days</h3>
              <div className="grid">
                {result.suggested_doctors.map((d) => (
                  <article key={d.doctor_id} className="person-card">
                    <h3>{d.full_name}</h3>
                    <div className="badge-row">
                      <span className="badge verified">PM&amp;DC verified</span>
                      <span className="badge">{d.specialty}</span>
                      <span className="badge demo">Demo slots</span>
                    </div>
                    <p className="meta">{d.open_slots_next_7d} open demo slot{d.open_slots_next_7d === 1 ? "" : "s"} · {feeText(d.consultation_fee)}</p>
                    <div className="spacer" />
                    <Link href={`/doctors/${d.doctor_id}`} className="btn secondary">View &amp; book</Link>
                  </article>
                ))}
              </div>
            </>
          )}
          {result.primary_specialty && result.suggested_doctors.length === 0 && (
            <Empty title="No verified doctor with open demo slots right now">
              <p><Link href="/doctors">Browse all verified doctors</Link> or try another date from a doctor profile.</p>
            </Empty>
          )}
          {!result.primary_specialty && (
            <p style={{ marginTop: 12 }}>
              <Link href="/doctors" className="btn secondary">Browse specialties and doctors</Link>
            </p>
          )}
        </section>
      )}
    </div>
  );
}
