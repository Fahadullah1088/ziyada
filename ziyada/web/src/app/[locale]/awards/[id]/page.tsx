"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { BuyerChrome, Chip, href, useLocale } from "@/components/Chrome";
import { Countdown } from "@/components/Lots";
import { api, sar, type Money } from "@/lib/api";

type Award = {
  id: string; state: string; rank: number; price: Money; deposit: Money; securityApplied: Money; payNow: Money; deadlineAt: string;
  priceBuild: { grand: Money; lines: { code: string; amount: Money }[] };
  lot: { code: string };
};

export default function AwardPage() {
  const { id } = useParams<{ id: string }>();
  const locale = useLocale();
  const [award, setAward] = useState<Award | null>(null);
  const load = () => api<Award>(`/api/v1/my/awards/${id}`).then(setAward);
  useEffect(() => { load(); }, [id]);
  if (!award) return <BuyerChrome><p>…</p></BuyerChrome>;
  async function pay() {
    const payment = await api<{ checkoutPath?: string; status?: string }>(`/api/v1/my/awards/${id}/deposit-payments`, { method: "POST" });
    if (payment.checkoutPath) window.location.href = payment.checkoutPath;
    else load();
  }
  return (
    <BuyerChrome>
      <Chip tone={award.state === "OFFERED" ? "amber" : award.state === "ACCEPTED" ? "navy" : "red"}>{award.state}</Chip>
      <h1 className="mt-3 text-3xl font-semibold text-navy">{locale === "ar" ? "الترسية" : "Award"} · {award.lot.code}</h1>
      <p className="mt-2 text-mute">{locale === "ar" ? "المرتبة" : "Rank"} {award.rank}</p>
      <div className="mt-4 text-4xl font-semibold text-navy num">{sar(award.price)} SAR</div>
      <p className="mt-2">{locale === "ar" ? "المتبقي للعربون" : "Deposit still to pay"}: <span className="num font-semibold">{sar(award.payNow)}</span></p>
      <p className="text-sm text-mute">{locale === "ar" ? "خُصم من الضمان" : "Security applied"} {sar(award.securityApplied)} · {locale === "ar" ? "ينتهي خلال" : "Window"} <Countdown endAt={award.deadlineAt} /></p>
      <p className="mt-4 text-sm">{locale === "ar" ? "الإجمالي شامل الضريبة" : "Total incl. VAT"} <span className="num font-semibold">{sar(award.priceBuild.grand)}</span></p>
      {award.state === "OFFERED" && <button type="button" onClick={pay} className="mt-4 h-12 rounded-lg bg-navy px-5 text-white">{locale === "ar" ? "ادفع العربون" : "Pay the deposit"}</button>}
      {award.state === "ACCEPTED" && <Link href={href(locale, "/account")} className="mt-4 inline-flex text-navy underline">{locale === "ar" ? "تابع الطلب من الحساب" : "Track the order from your account"}</Link>}
    </BuyerChrome>
  );
}
