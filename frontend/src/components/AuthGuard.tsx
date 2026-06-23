"use client";

import { useIsAuthenticated, useMsal } from "@azure/msal-react";
import { loginRequest } from "@/lib/msal";
import s from "./AuthGuard.module.css";

export default function AuthGuard({ children }: { children: React.ReactNode }) {
  const isAuthenticated = useIsAuthenticated();
  const { instance } = useMsal();

  if (!isAuthenticated) {
    return (
      <div className={s.page}>
        <div className={s.card}>
          <div className={s.wordmark}>
            <span className={s.wordmarkBind}>bind</span>
            <span className={s.wordmarkAi}>AI</span>
          </div>
          <p className={s.tagline}>Log in met je bind Microsoft account om verder te gaan.</p>
          <button className={s.button} onClick={() => instance.loginPopup(loginRequest)}>
            Inloggen met Microsoft
          </button>
          <p className={s.footer}>Alleen toegankelijk voor bind medewerkers</p>
        </div>
      </div>
    );
  }

  return <>{children}</>;
}
