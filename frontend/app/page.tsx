import Link from "next/link";

export default function HomePage() {
  return (
    <div>
      <section className="hero" aria-labelledby="hero-title">
        <p className="eyebrow" style={{ color: "#7dd3fc" }}>Peshawar · PM&amp;DC-verified directory</p>
        <h1 id="hero-title">Find the right specialist, without the guesswork.</h1>
        <p>
          Describe your symptoms in English or Roman Urdu. MediConnect AI suggests a probable
          specialty and urgency, shows verified doctors, and lets you book a slot — guidance only,
          never a diagnosis.
        </p>
        <div className="hero-actions">
          <Link href="/symptoms" className="btn white">Check my symptoms</Link>
          <Link href="/doctors" className="btn outline-light">Browse verified doctors</Link>
        </div>
        <p className="hero-note">
          Emergency warning signs stop routine booking and direct you to emergency care first.
        </p>
      </section>

      <section aria-label="Current project status">
        <div className="stats">
          <div className="stat"><b>9</b><span>hospitals in the checked data package</span></div>
          <div className="stat"><b>49</b><span>PM&amp;DC-verified doctors patient-visible</span></div>
          <div className="stat"><b>44</b><span>doctors pending verification, kept hidden</span></div>
          <div className="stat"><b>132</b><span>symptom test cases (English + Roman Urdu)</span></div>
        </div>
        <p className="meta">
          Honest status: these are the checked data-package numbers. Unverified doctors are never
          shown as verified, unpublished fees stay blank, and demo appointment slots are synthetic
          and labelled — they are not real hospital availability.
        </p>
      </section>

      <section className="section" aria-labelledby="how-title">
        <p className="eyebrow">How it works</p>
        <h2 id="how-title">From symptoms to a booked visit</h2>
        <div className="steps" style={{ marginTop: 16 }}>
          <div className="step"><div className="step-num">1</div><h3>Describe symptoms</h3>
            <p className="meta">Write in your own words, for example “mujhe kaan mein dard hai”. A deterministic red-flag check runs before anything else.</p></div>
          <div className="step"><div className="step-num">2</div><h3>Get specialty guidance</h3>
            <p className="meta">You see a probable specialty with reasons and follow-up questions your doctor may ask. This is not a diagnosis.</p></div>
          <div className="step"><div className="step-num">3</div><h3>Compare verified doctors</h3>
            <p className="meta">Only approved, PM&amp;DC-verified doctors are listed. Missing fees or experience are shown as “not published”, never invented.</p></div>
          <div className="step"><div className="step-num">4</div><h3>Book with confidence</h3>
            <p className="meta">Pick a date and time, confirm, and keep your MC- reference code. Booking is protected against double-booking.</p></div>
        </div>
      </section>

      <section className="section" aria-labelledby="safety-title">
        <div className="card">
          <p className="eyebrow">Safety first</p>
          <h2 id="safety-title">Built to know its limits</h2>
          <div className="grid" style={{ marginTop: 14 }}>
            <div><h3>No diagnosis</h3><p className="meta">The system suggests which type of professional to see. It does not name diseases, prescribe medicine, or give doses.</p></div>
            <div><h3>Emergency stop</h3><p className="meta">Chest pain, breathing difficulty and other red flags trigger an emergency warning instead of a routine booking flow.</p></div>
            <div><h3>Verified data only</h3><p className="meta">Directory entries come from official hospital sources and PM&amp;DC checks. Pending records stay hidden from patients.</p></div>
            <div><h3>Honest AI mode</h3><p className="meta">AI currently runs in disclosed Mock Mode — deterministic keyword analysis with the same safety rules, no paid service required.</p></div>
          </div>
          <div className="form-actions">
            <Link href="/hospitals" className="btn secondary">Explore hospitals</Link>
            <Link href="/rag" className="btn secondary">Read health information</Link>
          </div>
        </div>
      </section>
    </div>
  );
}
