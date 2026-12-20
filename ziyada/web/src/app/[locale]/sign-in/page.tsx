"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { BuyerChrome, href, useLocale } from "@/components/Chrome";
import { ApiError, api, saveSession } from "@/lib/api";

export default function SignInPage() {
  const locale = useLocale();
  const router = useRouter();
  const [mobile, setMobile] = useState("+9665");
  const [code, setCode] = useState("");
  const [demo, setDemo] = useState("");
  const [terms, setTerms] = useState(false);
  const [privacy, setPrivacy] = useState(false);
  const [marketing, setMarketing] = useState(false);
  const [error, setError] = useState("");

  async function send() {
    setError("");
    setDemo("");
    if (!/^\+9665\d{8}$/.test(mobile)) {
      setError(locale === "ar" ? "أدخل رقم جوال سعودي يبدأ بـ +9665." : "Enter a Saudi mobile number starting with +9665.");
      return;
    }
    if (!terms || !privacy) {
      setError(locale === "ar" ? "وافق على الشروط وإشعار الخصوصية قبل إرسال الرمز." : "Accept the terms and the privacy notice before sending the code.");
      return;
    }
    try {
      const result = await api<{ demoCode?: string }>("/api/v1/auth/otp", { method: "POST", json: { mobile, termsAccepted: terms, privacyAccepted: privacy, marketingConsent: marketing } });
      setDemo(result.demoCode || "");
    } catch (error) {
      const code = error instanceof ApiError ? error.code : "";
      setError(code === "OTP_RATE_LIMITED"
        ? (locale === "ar" ? "طُلب الرمز مرات كثيرة. انتظر ثم حاول مرة أخرى." : "Too many codes were requested. Wait and try again.")
        : (locale === "ar" ? "تعذر إرسال الرمز. تحقق من الرقم ثم حاول مرة أخرى." : "The code could not be sent. Check the number and try again."));
    }
  }
  async function verify() {
    try {
      const session = await api<{ accessToken: string; refreshToken: string; status: string }>("/api/v1/auth/otp/verify", { method: "POST", json: { mobile, code } });
      saveSession(session);
      router.push(href(locale, session.status === "REGISTERED" ? "/verify" : "/"));
    } catch {
      setError(locale === "ar" ? "رمز غير صحيح" : "That code is not valid");
    }
  }
  return (
    <BuyerChrome>
      <div className="mx-auto max-w-md rounded-2xl border border-line bg-white p-6">
        <h1 className="text-2xl font-semibold text-navy">{locale === "ar" ? "الدخول برقم الجوال" : "Sign in with your mobile"}</h1>
        <label className="mt-4 block text-sm">{locale === "ar" ? "الجوال" : "Mobile"}
          <input dir="ltr" className="mt-1 h-12 w-full rounded-lg border border-line px-3" value={mobile} onChange={(event) => setMobile(event.target.value)} />
        </label>
        <label className="mt-3 flex gap-2 text-sm"><input type="checkbox" checked={terms} onChange={(e) => setTerms(e.target.checked)} /> {locale === "ar" ? "أوافق على شروط المنصة" : "I accept the platform terms"}</label>
        <label className="mt-2 flex gap-2 text-sm"><input type="checkbox" checked={privacy} onChange={(e) => setPrivacy(e.target.checked)} /> {locale === "ar" ? "أوافق على إشعار الخصوصية" : "I accept the privacy notice"}</label>
        <label className="mt-2 flex gap-2 text-sm"><input type="checkbox" checked={marketing} onChange={(e) => setMarketing(e.target.checked)} /> {locale === "ar" ? "أرغب في رسائل تسويقية (اختياري)" : "Send me marketing messages (optional)"}</label>
        <button type="button" onClick={send} className="mt-4 h-12 w-full rounded-lg bg-navy text-white">{locale === "ar" ? "إرسال الرمز" : "Send code"}</button>
        {demo && <p className="mt-3 rounded-lg bg-paper p-3 text-sm">{locale === "ar" ? "رمز التجربة" : "Demo code"}: <span className="num font-semibold">{demo}</span></p>}
        <label className="mt-4 block text-sm">{locale === "ar" ? "الرمز" : "Code"}
          <input dir="ltr" className="num mt-1 h-12 w-full rounded-lg border border-line px-3 tracking-[0.4em]" value={code} onChange={(event) => setCode(event.target.value)} />
        </label>
        <button type="button" onClick={verify} className="mt-3 h-12 w-full rounded-lg bg-signal font-semibold text-navy">{locale === "ar" ? "تأكيد" : "Verify"}</button>
        {error && <p className="mt-2 text-sm text-alert-text">{error}</p>}
      </div>
    </BuyerChrome>
  );
}
