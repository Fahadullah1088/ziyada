"use client";

import { useState } from "react";
import { BuyerChrome, useLocale } from "@/components/Chrome";
import { api, sar, type Money } from "@/lib/api";

export default function FinancePage() {
  const locale = useLocale();
  const [amount, setAmount] = useState("150000");
  const [result, setResult] = useState("");
  async function ask() {
    try {
      const row = await api<{ status: string; amount: Money }>("/api/v1/finance/preapprovals", { method: "POST", json: { amountHalalas: String(Number(amount) * 100) } });
      setResult(`${row.status === "APPROVED" ? (locale === "ar" ? "موافق عليه" : "Approved") : row.status} · ${sar(row.amount)} SAR`);
    } catch {
      setResult(locale === "ar" ? "سجّل الدخول بحساب موثّق لطلب الموافقة." : "Sign in with a verified account to request approval.");
    }
  }
  return (
    <BuyerChrome>
      <h1 className="text-3xl font-semibold text-navy">{locale === "ar" ? "موافقة تمويل تجريبية" : "Demo finance pre-approval"}</h1>
      <p className="mt-2 text-sm text-mute">{locale === "ar" ? "الشريك وهمي. المبالغ حتى ٤٠٠٬٠٠٠ تُقبل." : "The partner is mocked. Amounts up to 400,000 are approved."}</p>
      <input className="num mt-4 h-12 rounded-lg border border-line px-3" value={amount} onChange={(event) => setAmount(event.target.value)} />
      <button type="button" onClick={ask} className="ms-2 h-12 rounded-lg bg-navy px-4 text-white">{locale === "ar" ? "اطلب" : "Request"}</button>
      {result && <p className="mt-4 font-medium">{result}</p>}
    </BuyerChrome>
  );
}
