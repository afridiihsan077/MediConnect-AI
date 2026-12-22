"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { api, getToken, type UserRead } from "@/lib/api";

const LINKS = [
  { href: "/symptoms", label: "Symptom Checker" },
  { href: "/doctors", label: "Doctors" },
  { href: "/hospitals", label: "Hospitals" },
  { href: "/rag", label: "Health Info" },
  { href: "/appointments", label: "Appointments" },
  { href: "/dashboard", label: "Dashboard" },
];

export default function Header() {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<UserRead | null>(null);
  const [checked, setChecked] = useState(false);

  const refresh = useCallback(() => {
    if (!getToken()) { setUser(null); setChecked(true); return; }
    api.me().then(setUser).catch(() => setUser(null)).finally(() => setChecked(true));
  }, []);

  useEffect(() => {
    refresh();
    window.addEventListener("mc-auth-changed", refresh);
    return () => window.removeEventListener("mc-auth-changed", refresh);
  }, [refresh, pathname]);

  function logout() {
    api.logout();
    setUser(null);
    router.push("/");
  }

  return (
    <header className="header">
      <div className="header-inner">
        <Link href="/" className="logo" aria-label="MediConnect AI home">
          <span className="logo-mark" aria-hidden="true">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round">
              <path d="M12 4v16M4 12h16" />
            </svg>
          </span>
          MediConnect <span>AI</span>
        </Link>
        <nav className="nav" aria-label="Main navigation">
          {LINKS.map((l) => (
            <Link key={l.href} href={l.href} className={pathname.startsWith(l.href) ? "active" : undefined}
              aria-current={pathname.startsWith(l.href) ? "page" : undefined}>
              {l.label}
            </Link>
          ))}
          {checked && user ? (
            <>
              <span className="who" title={`${user.full_name} (${user.role.replace("_", " ")})`}>{user.full_name}</span>
              <button type="button" className="btn-nav ghost" onClick={logout}>Log out</button>
            </>
          ) : checked ? (
            <>
              <Link href="/login">Log in</Link>
              <Link href="/register" className="btn-nav">Register</Link>
            </>
          ) : null}
        </nav>
      </div>
    </header>
  );
}
