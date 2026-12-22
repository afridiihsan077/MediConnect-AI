"use client";

import { useEffect, useState } from "react";
import { api, errorMessage, getToken, isAuthError, type RagAnswer } from "@/lib/api";
import { ErrorBox, LoginPrompt } from "../components/ui";

const EXAMPLES = [
  "What should I bring to my first cardiology visit?",
  "How can I prepare for a blood pressure check?",
  "What are general warning signs that need urgent care?",
];

export default function RagPage() {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<RagAnswer | null>(null);
  const [error, setError] = useState("");
  const [needsLogin, setNeedsLogin] = useState(false);
  const [loading, setLoading] = useState(false);

  useEffect(() => { if (!getToken()) setNeedsLogin(true); }, []);

  async function ask() {
    setError(""); setAnswer(null);
    if (!getToken()) { setNeedsLogin(true); return; }
    setLoading(true);
    try { setAnswer(await api.ask(question.trim())); }
    catch (e) {
      if (isAuthError(e)) setNeedsLogin(true);
      else setError(errorMessage(e));
    } finally { setLoading(false); }
  }

  const refused = answer?.scope_guard === "refused";

  return (
    <div>
      <p className="eyebrow">Curated sources, cited answers</p>
      <h1>Health information</h1>
      <p className="subtitle">
        General health information retrieved from a curated knowledge base, with sources shown for
        every answer. This is education only — not a diagnosis, prescription, or treatment plan.
      </p>

      <div className="card">
        <label className="field" htmlFor="question" style={{ marginTop: 0 }}>Ask a general health question</label>
        <textarea id="question" value={question} maxLength={1000} style={{ minHeight: 84 }}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="e.g. What should I bring to my first doctor visit?"
          aria-describedby="question-hint" />
        <p className="field-hint" id="question-hint">
          Questions asking for a diagnosis, medicine, or dose are refused by design. {question.length}/1000
        </p>
        <div className="example-row">
          {EXAMPLES.map((ex) => (
            <button key={ex} type="button" className="chip" onClick={() => setQuestion(ex)}>{ex}</button>
          ))}
        </div>
        <div className="form-actions">
          <button type="button" className="btn" onClick={ask} disabled={loading || question.trim().length < 3}>
            {loading ? "Finding answer…" : "Ask"}
          </button>
        </div>
        {needsLogin && <LoginPrompt what="ask health-information questions" />}
        {error && <ErrorBox message={error} onRetry={ask} />}
      </div>

      {answer && (
        <section className="card" aria-live="polite" aria-label="Health information answer">
          <div className="badge-row">
            <span className="badge">Mock Mode — extractive answer</span>
            {refused && <span className="badge cancelled">Out of scope</span>}
          </div>
          <h2>{refused ? "I can't help with that request" : "Answer"}</h2>
          <p style={{ margin: "10px 0" }}>{answer.answer}</p>
          {!refused && (
            <div className="banner">
              Composed only from retrieved curated sources, not from AI memory. Always confirm
              personal medical decisions with a qualified doctor.
            </div>
          )}
          {answer.citations.length > 0 ? (
            <>
              <h3 style={{ margin: "16px 0 6px" }}>Sources</h3>
              {answer.citations.map((c, i) => (
                <div key={`${c.source_label}-${i}`} className="citation">
                  <strong>[{i + 1}] {c.document_title}</strong>
                  <br />{c.source_label}
                  {typeof c.similarity === "number" ? ` · relevance ${c.similarity.toFixed(2)}` : ""}
                </div>
              ))}
            </>
          ) : !refused && (
            <p className="meta">No source passages matched strongly enough, so no citation is shown rather than inventing one.</p>
          )}
        </section>
      )}
    </div>
  );
}
