"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { BuyerChrome, href, useLocale } from "@/components/Chrome";
import { Countdown, LotGrid, reserveChip, type LotCard } from "@/components/Lots";
import { api, loadSession, sar } from "@/lib/api";
import { carArt } from "@/lib/cars";
import { t } from "@/lib/i18n";

export default function HomePage() {
  const locale = useLocale();
  const [lots, setLots] = useState<LotCard[]>([]);
  const [signedIn, setSignedIn] = useState(false);
  useEffect(() => {
    setSignedIn(Boolean(loadSession()));
    api<{ items: LotCard[] }>("/api/v1/catalogue/lots").then((data) => setLots(data.items.filter((lot) => lot.state === "OPEN" || lot.state === "CLOSING" || lot.state === "SCHEDULED"))).catch(() => setLots([]));
  }, []);
  const live = lots.filter((lot) => lot.state === "OPEN" || lot.state === "CLOSING");
  const upcoming = lots.filter((lot) => lot.state === "SCHEDULED");
  const featured = [...live].sort((a, b) => new Date(a.endAt || 0).getTime() - new Date(b.endAt || 0).getTime())[0];
  const rest = featured ? live.filter((lot) => lot.id !== featured.id) : live;
  return (
    <BuyerChrome>
      <section className="mb-8 overflow-hidden rounded-3xl bg-navy text-white lg:grid lg:grid-cols-[1.05fr_0.95fr]">
        <div className="flex flex-col justify-center px-6 py-10 md:px-10 md:py-14">
          <p className="text-sm text-white/70">{locale === "ar" ? "هيونداي · رينو · جيلي" : "Hyundai · Renault · Geely"}</p>
          <h1 className="mt-3 max-w-xl text-4xl font-semibold leading-tight md:text-5xl">{t(locale, "tagline")}</h1>
          <p className="mt-4 max-w-xl text-white/80">{t(locale, "pitch")}</p>
          <div className="mt-6 flex flex-wrap gap-3">
            <Link href={href(locale, "/catalogue")} className="inline-flex h-12 items-center rounded-full bg-white px-5 font-medium text-navy">{t(locale, "browse")}</Link>
            <Link href={href(locale, signedIn ? "/account" : "/sign-in")} className="inline-flex h-12 items-center rounded-full border border-white/30 px-5 text-white">{signedIn ? t(locale, "account") : t(locale, "signIn")}</Link>
          </div>
        </div>
        <div className="relative min-h-[280px] lg:min-h-[420px]">
          <img src="/cars/hyundai-tucson.jpg" alt={locale === "ar" ? "هيونداي توسان" : "Hyundai Tucson"} className="absolute inset-0 h-full w-full object-cover" />
        </div>
      </section>
      {featured && (
        <Link href={href(locale, `/lots/${featured.code}`)} className="mb-8 grid overflow-hidden rounded-3xl border border-line bg-white md:grid-cols-2">
          <img src={carArt(featured.vehicle.modelEn).shots[0]} alt="" className="h-72 w-full object-cover md:h-full" />
          <div className="flex flex-col justify-center gap-3 p-6 md:p-8">
            <div className="flex items-center justify-between">
              <span className="text-sm text-mute">{featured.vehicle.brand} · {featured.vehicle.laneLabel}</span>
              <Countdown endAt={featured.endAt} />
            </div>
            <h2 className="text-3xl font-semibold text-navy"><span className="ltr-nums">{featured.vehicle.model}</span> {featured.vehicle.modelYear}</h2>
            <p className="text-mute">{featured.vehicle.trim} · {featured.vehicle.colour}</p>
            <div className="num text-4xl font-semibold text-navy">{sar(featured.currentPrice || featured.minimumBid)} <span className="text-base font-medium text-mute">SAR</span></div>
            <div>{reserveChip(featured.reserveStatus, locale)}</div>
          </div>
        </Link>
      )}
      <section className="mb-8 grid gap-3 md:grid-cols-3">
        {[t(locale, "step1"), t(locale, "step2"), t(locale, "step3")].map((step, index) => (
          <div key={step} className="rounded-2xl border border-line bg-white p-4">
            <div className="num text-sm text-signal-text">0{index + 1}</div>
            <p className="mt-1 font-medium">{step}</p>
          </div>
        ))}
      </section>
      <h2 className="mb-4 text-2xl font-semibold text-navy">{t(locale, "live")}</h2>
      <LotGrid lots={rest} />
      {upcoming.length > 0 && (
        <>
          <h2 className="mb-4 mt-10 text-2xl font-semibold text-navy">{t(locale, "upcoming")}</h2>
          <LotGrid lots={upcoming} />
        </>
      )}
      <p className="mt-8 text-sm text-mute">{t(locale, "trust")}</p>
      <p className="mt-1 text-xs text-mute">{locale === "ar" ? "صور السيارات من مواقع هيونداي الوعلان، رينو السعودية، وجيلي." : "Car photographs from the Hyundai Wallan, Renault Saudi Arabia, and Geely sites."}</p>
    </BuyerChrome>
  );
}
