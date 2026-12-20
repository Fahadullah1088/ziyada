"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { BuyerChrome, href, useLocale } from "@/components/Chrome";
import { api, saveSession } from "@/lib/api";

export default function StaffPage() {
  const locale = useLocale();
  const router = useRouter();
  const [email, setEmail] = useState("operator@demo.ziyada");
  const [password, setPassword] = useState("ZiyadaDemo!2026");
  const [totp, setTotp] = useState("");
  const [error, setError] = useState("");
  async function fillCode() {
    setError("");
    try {
      const row = await api<{ code: string }>("/api/v1/auth/demo-totp");
      setTotp(row.code);
    } catch {
      setError(locale === "ar" ? "رمز التجربة غير متاح." : "The demo code is not available.");
    }
  }
  async function login() {
    setError("");
    try {
      const session = await api<{ accessToken: string; refreshToken: string; roles: string[] }>("/api/v1/auth/staff/login", { method: "POST", json: { email, password, totp } });
      saveSession(session);
      const roles = session.roles || [];
      const path = roles.includes("R-CSG") ? "/consignor" : roles.includes("R-MGT") ? "/manage" : "/ops";
      router.push(href(locale, path));
    } catch {
      setError(locale === "ar" ? "تعذر الدخول. تحقق من الرمز." : "Sign-in failed. Check the rotating code.");
    }
  }
  return (
    <BuyerChrome>
      <div className="mx-auto max-w-md rounded-2xl border border-line bg-white p-6">
        <h1 className="text-2xl font-semibold text-navy">{locale === "ar" ? "دخول الموظفين" : "Staff sign-in"}</h1>
        <label className="mt-4 block text-sm">{locale === "ar" ? "البريد" : "Email"}
          <input className="mt-1 h-12 w-full rounded-lg border border-line px-3" value={email} onChange={(event) => setEmail(event.target.value)} />
        </label>
        <label className="mt-3 block text-sm">{locale === "ar" ? "كلمة المرور" : "Password"}
          <input type="password" className="mt-1 h-12 w-full rounded-lg border border-line px-3" value={password} onChange={(event) => setPassword(event.target.value)} />
        </label>
        <label className="mt-3 block text-sm">{locale === "ar" ? "الرمز الدوار" : "Rotating code"}
          <input className="num mt-1 h-12 w-full rounded-lg border border-line px-3 tracking-[0.3em]" value={totp} onChange={(event) => setTotp(event.target.value)} />
        </label>
        <button type="button" onClick={fillCode} className="mt-3 text-sm underline">{locale === "ar" ? "أظهر رمز التجربة" : "Show the demo code"}</button>
        <button type="button" onClick={login} className="mt-4 h-12 w-full rounded-lg bg-navy text-white">{locale === "ar" ? "دخول" : "Sign in"}</button>
        {error && <p className="mt-2 text-sm text-alert-text">{error}</p>}
      </div>
    </BuyerChrome>
  );
}
