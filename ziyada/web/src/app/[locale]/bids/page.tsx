"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { BuyerChrome, href, useLocale } from "@/components/Chrome";
import { LotGrid, type LotCard } from "@/components/Lots";
import { api, sar } from "@/lib/api";

type Row = LotCard & { relation: string; me?: { awardId?: string; leading?: boolean } };

export default function BidsPage() {
  const locale = useLocale();
  const [lots, setLots] = useState<Row[]>([]);
  useEffect(() => { api<{ items: Row[] }>("/api/v1/my/bids").then((data) => setLots(data.items)).catch(() => setLots([])); }, []);
  const label: Record<string, string> = locale === "ar"
    ? { leading: "في الصدارة", outbid: "تم تجاوزك", won: "فُزت", lost: "لم تفز", watching: "متابعة" }
    : { leading: "Leading", outbid: "Outbid", won: "Won", lost: "Lost", watching: "Watching" };
  return (
    <BuyerChrome>
      <h1 className="mb-4 text-3xl font-semibold text-navy">{locale === "ar" ? "مزايداتي" : "My bids"}</h1>
      {lots.length === 0 ? <p className="text-mute">{locale === "ar" ? "لا توجد مزايدات بعد." : "No bids yet."}</p> : (
        <>
          <ul className="mb-6 space-y-2">
            {lots.map((lot) => (
              <li key={lot.id} className="flex items-center justify-between rounded-xl border border-line bg-white px-4 py-3 text-sm">
                <span>{lot.vehicle.model} · {label[lot.relation] || lot.relation}</span>
                <span className="flex items-center gap-3">
                  <span className="num">{sar(lot.currentPrice || lot.minimumBid)}</span>
                  {lot.me?.awardId && <Link className="font-medium text-navy underline" href={href(locale, `/awards/${lot.me.awardId}`)}>{locale === "ar" ? "الترسية" : "Award"}</Link>}
                </span>
              </li>
            ))}
          </ul>
          <LotGrid lots={lots} />
        </>
      )}
    </BuyerChrome>
  );
}
