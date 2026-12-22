"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, ApiError, getToken } from "@/lib/api";

export default function RagPage() {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<{ answer: string; citations: any[] } | null>(null);
  const [error, setError] = useState("");
  const [needsLogin, setNeedsLogin] = useState(false);
  const [loading, setLoading] = useState(false);

  // Read localStorage only after mount so SSR and client render agree
  // (calling getToken() during render caused a hydration mismatch).
  useEffect(() => {
    if (!getToken()) setNeedsLogin(true);
  }, []);

  async function ask() {
    setError("");
    setAnswer(null);
    if (!getToken()) {
      setNeedsLogin(true);
      return;
    }
    setLoading(true);
    try {
      setAnswer(await api.ask(question));
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) setNeedsLogin(true);
      else setError(e instanceof Error ? e.message : "Ask failed — please try again");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <h1>Health Information</h1>
      <p className="subtitle">
        General health information from our curated knowledge base — with sources you can check.
        Not a diagnosis.
      </p>

      <div className="card">
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="e.g. What fever temperature warrants medical evaluation?"
        />
        <div style={{ marginTop: 12 }}>
          <button className="btn" onClick={ask} disabled={loading || question.trim().length < 3}>
            {loading ? "Finding answer…" : "Ask"}
          </button>
        </div>
        {needsLogin && (
          <div className="banner info" style={{ marginTop: 12 }}>
            Please <Link href="/login">log in</Link> to ask questions. Demo account:{" "}
            <code>patient@example.com</code> / <code>Patient1234!</code>
          </div>
        )}
        {error && <p className="error">{error}</p>}
      </div>

      {answer && (
        <div className="card">
          <h2 style={{ color: "var(--teal-dark)", fontSize: 18 }}>Answer</h2>
          <p style={{ marginBottom: 12 }}>{answer.answer}</p>
          <div className="banner info">
            This answer was composed strictly from curated sources — not raw AI memory.
          </div>
          {answer.citations.length > 0 && (
            <>
              <h3 style={{ margin: "12px 0 8px", color: "var(--teal-dark)" }}>Sources</h3>
              {answer.citations.map((c, i) => (
                <div key={i} className="citation">
                  {i + 1}. {c.source_label} · {c.document_title} (relevance {c.similarity.toFixed(2)})
                </div>
              ))}
            </>
          )}
        </div>
      )}
    </div>
  );
}
