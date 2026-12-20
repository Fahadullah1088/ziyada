"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { BuyerChrome, Chip, href, useLocale } from "@/components/Chrome";
import { Countdown } from "@/components/Lots";
import { api, sar, type Money } from "@/lib/api";
import { carArt } from "@/lib/cars";
import { statusLabel } from "@/lib/labels";

type Award = {
  id: string; state: string; rank: number; price: Money; deposit: Money; securityApplied: Money; payNow: Money; deadlineAt: string;
  priceBuild: { grand: Money }; orderId: string | null;
  lot: { code: string; vehicle: { model: string; modelEn?: string; modelYear: number; colour: string } };
};

export default function AwardPage() {
  const { id } = useParams<{ id: string }>();
  const locale = useLocale();
  const [award, setAward] = useState<Award | null>(null);
  const [error, setError] = useState("");
  const load = () => api<Award>(`/api/v1/my/awards/${id}`).then(setAward).catch(() => setError(locale === "ar" ? "تعذر تحميل الترسية." : "The award could not be loaded."));
  useEffect(() => { load(); }, [id]);
  if (!award) return <BuyerChrome><p>{error || "…"}</p></BuyerChrome>;
  async function pay() {
    setError("");
    try {
      const payment = await api<{ checkoutPath?: string; status?: string }>(`/api/v1/my/awards/${id}/deposit-payments`, { method: "POST" });
      if (payment.checkoutPath) window.location.href = payment.checkoutPath;
      else load();
    } catch {
      setError(locale === "ar" ? "تعذر بدء دفع العربون." : "The deposit payment could not start.");
    }
  }
  async function decline() {
    setError("");
    try {
      await api(`/api/v1/my/awards/${id}/decline`, { method: "POST", json: { decision: "DECLINE", reason: "Buyer declined" } });
      load();
    } catch {
      setError(locale === "ar" ? "تعذر تسجيل الاعتذار." : "The decline could not be saved.");
    }
  }
  return (
    <BuyerChrome>
      <div className="grid gap-6 lg:grid-cols-[1.2fr_0.8fr]">
        <div className="overflow-hidden rounded-3xl border border-line bg-white">
          <img src={carArt(award.lot.vehicle.modelEn).shots[0]} alt="" className="aspect-[16/9] w-full object-cover" />
          <div className="p-5">
            <Chip tone={award.state === "OFFERED" ? "amber" : award.state === "ACCEPTED" ? "green" : "red"}>{statusLabel(locale, award.state)}</Chip>
            <h1 className="mt-3 text-3xl font-semibold text-navy">{award.lot.vehicle.model} {award.lot.vehicle.modelYear}</h1>
            <p className="text-mute">{award.lot.code} · {locale === "ar" ? "المرتبة" : "Rank"} {award.rank}</p>
          </div>
        </div>
        <aside className="h-fit rounded-3xl border border-line bg-white p-5">
          <div className="text-xs text-mute">{locale === "ar" ? "سعر الترسية" : "Award price"}</div>
          <div className="num text-4xl font-semibold text-navy">{sar(award.price)} <span className="text-base text-mute">SAR</span></div>
          <p className="mt-3">{locale === "ar" ? "المتبقي للعربون" : "Deposit still to pay"}: <span className="num font-semibold">{sar(award.payNow)}</span></p>
          <p className="text-sm text-mute">{locale === "ar" ? "خُصم من الضمان" : "Security applied"} {sar(award.securityApplied)}</p>
          <p className="mt-2 text-sm text-mute">{locale === "ar" ? "ينتهي خلال" : "Window"} <Countdown endAt={award.deadlineAt} /></p>
          <p className="mt-4 text-sm">{locale === "ar" ? "الإجمالي شامل الضريبة" : "Total incl. VAT"} <span className="num font-semibold">{sar(award.priceBuild.grand)}</span></p>
          {award.state === "OFFERED" && (
            <div className="mt-4 flex gap-2">
              <button type="button" onClick={pay} className="h-12 flex-1 rounded-lg bg-navy text-white">{locale === "ar" ? "ادفع العربون" : "Pay the deposit"}</button>
              <button type="button" onClick={decline} className="h-12 rounded-lg border border-line px-4">{locale === "ar" ? "اعتذر" : "Decline"}</button>
            </div>
          )}
          {award.orderId && <Link href={href(locale, `/orders/${award.orderId}`)} className="mt-4 flex h-12 items-center justify-center rounded-lg bg-signal font-semibold text-navy">{locale === "ar" ? "تابع الطلب" : "Track the order"}</Link>}
          {error && <p className="mt-2 text-sm text-alert-text">{error}</p>}
        </aside>
      </div>
    </BuyerChrome>
  );
}
