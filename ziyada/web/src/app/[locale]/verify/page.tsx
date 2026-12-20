"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { BuyerChrome, href, useLocale } from "@/components/Chrome";
import { api } from "@/lib/api";
import { statusLabel } from "@/lib/labels";

export default function VerifyPage() {
  const locale = useLocale();
  const router = useRouter();
  const [nationalId, setNationalId] = useState("");
  const [txn, setTxn] = useState<{ transactionId: string; randomNumber: string } | null>(null);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");

  async function start() {
    setError("");
    setStatus("");
    if (!/^\d{10}$/.test(nationalId)) {
      setError(locale === "ar" ? "أدخل رقم هوية من ١٠ أرقام." : "Enter a 10-digit national ID.");
      return;
    }
    try {
      const result = await api<{ transactionId: string; randomNumber: string }>("/api/v1/identity/nafath", { method: "POST", json: { nationalId } });
      setTxn(result);
      const timer = setInterval(async () => {
        try {
          const polled = await api<{ status: string; bidderStatus: string }>(`/api/v1/identity/nafath/${result.transactionId}`);
          setStatus(polled.status);
          if (polled.bidderStatus === "VERIFIED" || polled.bidderStatus === "QUALIFIED") {
            clearInterval(timer);
            router.push(href(locale, "/wallet"));
          }
          if (polled.status === "REJECTED" || polled.status === "EXPIRED") clearInterval(timer);
        } catch {
          clearInterval(timer);
          setError(locale === "ar" ? "تعذر متابعة التحقق." : "Verification could not be checked.");
        }
      }, 2000);
    } catch {
      setError(locale === "ar" ? "تعذر بدء التحقق. سجّل الدخول ثم حاول مرة أخرى." : "Verification could not start. Sign in and try again.");
    }
  }
  return (
    <BuyerChrome>
      <div className="mx-auto max-w-md rounded-2xl border border-line bg-white p-6">
        <h1 className="text-2xl font-semibold text-navy">{locale === "ar" ? "التحقق عبر نفاذ" : "Verify with Nafath"}</h1>
        <p className="mt-2 text-sm text-mute">{locale === "ar" ? "هذه شاشة تجريبية. الموافقة تتم بعد ٥ ثوانٍ. الرقم المنتهي بـ 0000 يُرفض، و9999 ينتهي وقته، و1111 يُرفض لسن أقل من ١٨." : "Demo screen. Approval lands after 5 seconds. IDs ending 0000 are rejected, 9999 time out, 1111 are under 18."}</p>
        <input dir="ltr" className="num mt-4 h-12 w-full rounded-lg border border-line px-3" value={nationalId} onChange={(event) => setNationalId(event.target.value)} placeholder="2012345678" />
        <button type="button" onClick={start} className="mt-3 h-12 w-full rounded-lg bg-navy text-white">{locale === "ar" ? "ابدأ التحقق" : "Start verification"}</button>
        {txn && <p className="mt-4 text-center text-4xl font-semibold text-navy num">{txn.randomNumber}</p>}
        {status && <p className="mt-2 text-center text-sm">{statusLabel(locale, status)}</p>}
        {error && <p className="mt-2 text-center text-sm text-alert-text">{error}</p>}
      </div>
    </BuyerChrome>
  );
}
