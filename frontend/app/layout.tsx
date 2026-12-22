import type { Metadata } from "next";
import Link from "next/link";
import Header from "./components/Header";
import "./globals.css";

export const metadata: Metadata = {
  title: "MediConnect AI — Find a verified doctor in Peshawar",
  description:
    "Describe symptoms in English or Roman Urdu, get a probable-specialty suggestion (not a diagnosis), and book a PM&DC-verified doctor in Peshawar.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <a className="skip-link" href="#main-content">Skip to main content</a>
        <Header />
        <main className="main" id="main-content">{children}</main>
        <footer className="footer">
          <div className="footer-inner">
            <nav aria-label="Footer navigation">
              <Link href="/symptoms">Symptom Checker</Link>
              <Link href="/doctors">Doctors</Link>
              <Link href="/hospitals">Hospitals</Link>
              <Link href="/rag">Health Info</Link>
              <Link href="/appointments">Appointments</Link>
            </nav>
            <p>
              <strong>MediConnect AI is not a medical diagnosis tool.</strong> It suggests a probable
              specialty and helps you reach qualified professionals; diagnosis and treatment always
              rest with doctors. If you have emergency symptoms — chest pain, severe breathing
              difficulty, uncontrolled bleeding, signs of stroke — seek emergency care immediately
              instead of booking a routine appointment.
            </p>
            <p>
              Final Year Project · BS Software Engineering · Peshawar. Directory data comes from
              official hospital sources with PM&amp;DC verification checks; demo appointment slots
              are synthetic and labelled as such. AI currently runs in disclosed Mock Mode.
            </p>
          </div>
        </footer>
      </body>
    </html>
  );
}
