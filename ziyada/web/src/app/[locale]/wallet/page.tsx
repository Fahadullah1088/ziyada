"use client";

import { useEffect, useState } from "react";
import { BuyerChrome, useLocale } from "@/components/Chrome";
import { api, sar, type Money } from "@/lib/api";
import { statusLabel } from "@/lib/labels";

type Wallet = {
  status: string;
  security: Money;
  locked: Money;
  available: Money;
  limit: Money;
  exposure: Money;
  headroom: Money;
  payments: { id: string; purpose: string; amount: Money; status: string }[];
  refunds: { id: string; amount: Money; status: string; reason: string }[];
};

export default function WalletPage() {
  const locale = useLocale();
  const [wallet, setWallet] = useState<Wallet | null>(null);
  const [tier, setTier] = useState("10000");
  const load = () => api<Wallet>("/api/v1/wallet").then(setWallet).catch(() => setWallet(null));
  useEffect(() => { load(); }, []);
  const [note, setNote] = useState("");
  async function topUp() {
    setNote("");
    try {
      const payment = await api<{ checkoutPath: string }>("/api/v1/wallet/security-payments", { method: "POST", json: { amountHalalas: String(Number(tier) * 100) } });
      window.location.href = payment.checkoutPath;
    } catch {
      setNote(locale === "ar" ? "تعذر بدء الدفع. أكمل التوثيق ثم حاول مرة أخرى." : "Payment could not start. Finish verification and try again.");
    }
  }
  if (!wallet) return <BuyerChrome><p>{locale === "ar" ? "سجل الدخول لترى المحفظة." : "Sign in to see your wallet."}</p></BuyerChrome>;
  const rows = [
    [locale === "ar" ? "الضمان" : "Security", wallet.security],
    [locale === "ar" ? "المحبوس" : "Locked", wallet.locked],
    [locale === "ar" ? "المتاح للسحب" : "Available", wallet.available],
    [locale === "ar" ? "حد المزايدة" : "Bidding limit", wallet.limit],
    [locale === "ar" ? "التعرض" : "Exposure", wallet.exposure],
    [locale === "ar" ? "المتبقي" : "Headroom", wallet.headroom],
  ] as const;
  return (
    <BuyerChrome>
      <h1 className="mb-4 text-3xl font-semibold text-navy">{locale === "ar" ? "المحفظة" : "Wallet"}</h1>
      <p className="mb-4 text-sm text-mute">{locale === "ar" ? "الحالة" : "Status"}: {statusLabel(locale, wallet.status)}</p>
      <div className="grid gap-3 sm:grid-cols-3">
        {rows.map(([label, value]) => (
          <div key={label} className="rounded-xl border border-line bg-white p-4">
            <div className="text-xs text-mute">{label}</div>
            <div className="num text-2xl font-semibold text-navy">{sar(value)}</div>
          </div>
        ))}
      </div>
      <div className="mt-6 rounded-xl border border-line bg-white p-4">
        <h2 className="font-semibold">{locale === "ar" ? "إضافة ضمان" : "Add bid security"}</h2>
        <div className="mt-3 flex flex-wrap gap-2">
          {["5000", "10000", "20000", "50000"].map((item) => (
            <button key={item} type="button" onClick={() => setTier(item)} className={`h-11 rounded-full border px-4 ${tier === item ? "border-navy bg-navy text-white" : "border-line"}`}>{item}</button>
          ))}
        </div>
        <button type="button" onClick={topUp} className="mt-4 h-12 rounded-lg bg-navy px-5 text-white">{locale === "ar" ? "الدفع عبر البوابة التجريبية" : "Pay on the demo gateway"}</button>
        <button type="button" className="ms-2 mt-4 h-12 rounded-lg border border-line px-5" onClick={async () => {
          setNote("");
          try {
            await api("/api/v1/wallet/withdrawals", { method: "POST", json: { amountHalalas: String(Number(tier) * 100) } });
            load();
          } catch {
            setNote(locale === "ar" ? "تعذر السحب. المبلغ المتاح قد يكون أقل أو محبوسًا في مزايدة." : "Withdrawal failed. The available amount may be lower or locked in a bid.");
          }
        }}>{locale === "ar" ? "سحب المبلغ المتاح" : "Withdraw this amount"}</button>
        {note && <p className="mt-3 text-sm text-alert-text">{note}</p>}
      </div>
      <ul className="mt-4 space-y-2 text-sm">
        {wallet.payments.map((payment) => <li key={payment.id} className="flex justify-between rounded-lg border border-line bg-white px-3 py-2"><span>{statusLabel(locale, payment.purpose)}</span><span className="num">{sar(payment.amount)} · {statusLabel(locale, payment.status)}</span></li>)}
      </ul>
    </BuyerChrome>
  );
}
