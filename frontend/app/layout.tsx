import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "MediConnect AI",
  description: "AI-Powered Smart Doctor Recommendation & Appointment Booking System",
};

const DISCLAIMER =
  "MediConnect AI is not a medical diagnosis tool. It guides you toward qualified medical professionals; final diagnosis and treatment always rest with doctors.";

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <header className="header">
          <Link href="/" className="logo">
            🏥 MediConnect <span>AI</span>
          </Link>
          <nav>
            <Link href="/symptoms">Symptom Checker</Link>
            <Link href="/doctors">Find Doctors</Link>
            <Link href="/appointments">My Appointments</Link>
            <Link href="/rag">Health Info</Link>
          <Link href="/login">Login</Link>
          </nav>
        </header>
        <main className="main">{children}</main>
        <footer className="footer">{DISCLAIMER}</footer>
      </body>
    </html>
  );
}
