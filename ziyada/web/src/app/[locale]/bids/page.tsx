"use client";

import { useEffect, useState } from "react";
import { BuyerChrome, useLocale } from "@/components/Chrome";
import { LotGrid, type LotCard } from "@/components/Lots";
import { api } from "@/lib/api";

export default function BidsPage() {
  const locale = useLocale();
  const [lots, setLots] = useState<LotCard[]>([]);
  useEffect(() => { api<{ items: LotCard[] }>("/api/v1/my/bids").then((data) => setLots(data.items)).catch(() => setLots([])); }, []);
  return (
    <BuyerChrome>
      <h1 className="mb-4 text-3xl font-semibold text-navy">{locale === "ar" ? "مزايداتي" : "My bids"}</h1>
      {lots.length === 0 ? <p className="text-mute">{locale === "ar" ? "لا توجد مزايدات بعد." : "No bids yet."}</p> : <LotGrid lots={lots} />}
    </BuyerChrome>
  );
}
