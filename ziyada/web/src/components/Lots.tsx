"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Chip, href, useLocale } from "./Chrome";
import { sar, type Money } from "@/lib/api";
import { t } from "@/lib/i18n";
import { lotStateLabel } from "@/lib/labels";
import { carArt } from "@/lib/cars";

export type LotCard = {
  id: string;
  code: string;
  state: string;
  format: string;
  audience?: string;
  endAt: string | null;
  bidCount: number;
  reserveStatus: string;
  currentPrice: Money | null;
  minimumBid: Money;
  extensionCount: number;
  vehicle: {
    brand: string;
    model: string;
    modelEn?: string;
    trim: string;
    modelYear: number;
    bodyType: string;
    colour: string;
    daysInStock: number;
    laneLabel: string;
    swatch: string;
    city: string;
  };
};

export function Countdown({ endAt }: { endAt: string | null }) {
  const [label, setLabel] = useState("—");
  const [soon, setSoon] = useState(false);
  useEffect(() => {
    if (!endAt) return;
    const tick = () => {
      const ms = new Date(endAt).getTime() - Date.now();
      if (ms <= 0) {
        setLabel("00:00");
        setSoon(true);
        return;
      }
      const total = Math.floor(ms / 1000);
      const h = Math.floor(total / 3600);
      const m = Math.floor((total % 3600) / 60);
      const s = total % 60;
      setSoon(total < 600);
      setLabel(h > 0 ? `${h}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}` : `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`);
    };
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, [endAt]);
  return <span className={`num text-sm font-semibold ${soon ? "text-amber-text" : "text-navy"}`}>{label}</span>;
}

export function reserveChip(status: string, locale: string) {
  if (status === "RESERVE_MET") return <Chip tone="green">{t(locale, "reserveMet")}</Chip>;
  if (status === "RESERVE_NOT_MET") return <Chip tone="neutral">{t(locale, "reserveNot")}</Chip>;
  return <Chip tone="neutral">{t(locale, "noReserve")}</Chip>;
}

export function LotGrid({ lots }: { lots: LotCard[] }) {
  const locale = useLocale();
  return (
    <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
      {lots.map((lot) => {
        const art = carArt(lot.vehicle.modelEn);
        const photo = art.shots[0];
        return (
          <Link key={lot.id} href={href(locale, `/lots/${lot.code}`)} className="group overflow-hidden rounded-2xl border border-line bg-white transition hover:-translate-y-0.5 hover:shadow-bar">
            <div className="relative aspect-[16/10] overflow-hidden bg-[#101820]">
              <img src={photo} alt="" style={{ objectPosition: art.position || "center" }} className="h-full w-full object-cover transition duration-500 group-hover:scale-[1.04]" />
              <div className="absolute inset-x-0 top-0 flex items-start justify-between gap-2 p-3">
                <Chip tone={lot.state === "CLOSING" ? "amber" : lot.state === "OPEN" ? "green" : "neutral"}>
                  {lot.format === "SEALED" && (lot.state === "OPEN" || lot.state === "CLOSING")
                    ? (locale === "ar" ? "مزايدة مغلقة" : "Sealed bid")
                    : lotStateLabel(locale, lot.state)}
                </Chip>
                <span className="rounded-full bg-white/95 px-2.5 py-1 shadow-sm"><Countdown endAt={lot.endAt} /></span>
              </div>
            </div>
            <div className="space-y-2 p-4">
              <p className="text-xs text-mute">{lot.vehicle.brand} · {lot.vehicle.laneLabel}</p>
              <h3 className="text-lg font-semibold leading-tight text-navy">
                <span className="ltr-nums">{lot.vehicle.model}</span>
                <span className="ms-2 font-medium text-mute">{lot.vehicle.modelYear}</span>
              </h3>
              <p className="text-sm text-mute">{lot.vehicle.trim} · {lot.vehicle.colour}</p>
              <div className="flex items-end justify-between pt-1">
                <div>
                  <div className="text-xs text-mute">{t(locale, "current")}</div>
                  <div className="num text-2xl font-semibold text-navy">{sar(lot.currentPrice || lot.minimumBid)}</div>
                </div>
                {reserveChip(lot.reserveStatus, locale)}
              </div>
              <p className="text-xs text-mute">{lot.vehicle.daysInStock} {locale === "ar" ? "يومًا في المخزون" : "days in stock"} · {lot.bidCount} {locale === "ar" ? "مزايدة" : "bids"}</p>
            </div>
          </Link>
        );
      })}
    </div>
  );
}
