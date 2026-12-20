"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { BuyerChrome, Chip, href, useLocale } from "./Chrome";
import { Countdown, reserveChip, type LotCard } from "./Lots";
import { ApiError, api, idem, loadSession, sar, type Money } from "@/lib/api";
import { carArt } from "@/lib/cars";
import { t } from "@/lib/i18n";
import { bidError, lotStateLabel, specLabel } from "@/lib/labels";

type Detail = LotCard & {
  minNext: Money | null;
  history: { seq: number; handle: number; amount: Money; kind: string; serverTs: string }[];
  me: { authenticated?: boolean; leading?: boolean; myTopBid?: Money | null; proxyMax?: Money | null; awardId?: string; awardState?: string };
  priceBuild: { lines: { code: string; amount: Money; vat: Money }[]; grand: Money; vat: Money } | null;
  deposit: Money;
  securityRequired: Money;
  extensionsFinal: boolean;
  vehicle: LotCard["vehicle"] & { vin: string; odometerKm: number; warranty: { months?: number; km?: number; start?: string }; options: string[]; city: string; yard: string; fuel: string; transmission: string };
};

const LINE: Record<string, { ar: string; en: string }> = {
  vehicle: { ar: "سعر المزايدة", en: "Bid price" },
  premium: { ar: "عمولة المشتري", en: "Buyer premium" },
  documentation: { ar: "رسوم التوثيق", en: "Documentation" },
  delivery: { ar: "التسليم", en: "Delivery" },
  government: { ar: "رسوم حكومية تقديرية", en: "Government fees (estimate)" },
};

export function LotRoom({ code }: { code: string }) {
  const locale = useLocale();
  const [lot, setLot] = useState<Detail | null>(null);
  const [amount, setAmount] = useState("");
  const [proxy, setProxy] = useState(false);
  const [accepted, setAccepted] = useState(false);
  const [confirmJump, setConfirmJump] = useState(false);
  const [message, setMessage] = useState("");
  const [shot, setShot] = useState(0);
  const [live, setLive] = useState<"live" | "reconnecting">("reconnecting");
  const [buyerType, setBuyerType] = useState<string | null>(null);
  const [missing, setMissing] = useState(false);

  const load = useCallback(() => {
    api<Detail>(`/api/v1/catalogue/lots/${code}`).then((data) => {
      setMissing(false);
      setLot(data);
      setAmount((current) => {
        const next = data.minNext ? String(Number(data.minNext.amountHalalas) / 100) : "";
        const sealedMin = data.format === "SEALED" ? String(Number(data.minimumBid.amountHalalas) / 100) : next;
        if (!current || (sealedMin && Number(current) < Number(sealedMin))) return sealedMin || next;
        return current;
      });
    }).catch(() => { setLot(null); setMissing(true); });
  }, [code]);

  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (!loadSession()) return;
    api<{ type?: string; kind?: string }>("/api/v1/me").then((me) => setBuyerType(me.type || "UNKNOWN")).catch(() => setBuyerType("UNKNOWN"));
  }, []);

  useEffect(() => {
    if (!lot) return;
    const socket = new WebSocket(`${process.env.NEXT_PUBLIC_WS_ORIGIN || "ws://127.0.0.1:8000"}/ws/v1`);
    socket.onopen = () => {
      setLive("live");
      socket.send(JSON.stringify({ type: "subscribe", channel: `lot:${lot.id}` }));
    };
    socket.onmessage = (event) => {
      const message = JSON.parse(event.data);
      if (message.type === "bid" || message.type === "extended" || message.type === "state" || message.type === "closed") load();
    };
    socket.onclose = () => setLive("reconnecting");
    const poll = setInterval(load, 4000);
    return () => { socket.close(); clearInterval(poll); };
  }, [lot?.id, load]);

  async function submit() {
    if (!lot) return;
    setMessage("");
    const halalas = String(Math.round(Number(amount) * 100));
    try {
      const result = await api<{ leading: boolean; extended: boolean }>(`/api/v1/lots/${lot.id}/bids`, {
        method: "POST",
        headers: { "Idempotency-Key": idem() },
        json: { kind: proxy ? "PROXY" : "MANUAL", amountHalalas: halalas, acceptTerms: accepted, confirmLargeJump: confirmJump },
      });
      setConfirmJump(false);
      setMessage(result.leading ? t(locale, "leading") : t(locale, "outbid"));
      if (result.extended) setMessage(t(locale, "extended"));
      load();
    } catch (error) {
      if (error instanceof ApiError && error.code === "CONFIRM_LARGE_JUMP") {
        setConfirmJump(true);
        setMessage(locale === "ar" ? "المبلغ أعلى بكثير من السعر الحالي. أكّد مرة أخرى." : "That jump is large. Confirm again.");
        return;
      }
      const code = error instanceof ApiError ? error.code : "ERROR";
      setMessage(bidError(locale, code));
    }
  }

  if (!lot) {
    return <BuyerChrome><p>{missing ? (locale === "ar" ? "تعذر تحميل هذه السيارة." : "This car could not be loaded.") : (locale === "ar" ? "جاري تحميل السيارة…" : "Loading the car…")}</p></BuyerChrome>;
  }
  const session = typeof window !== "undefined" ? loadSession() : null;
  const sealed = lot.format === "SEALED";
  const corporateOnly = Boolean(session) && lot.audience === "CORPORATE" && buyerType !== null && buyerType !== "CORPORATE";
  const checkingAudience = Boolean(session) && lot.audience === "CORPORATE" && buyerType === null;
  const price = sealed ? lot.minimumBid : (lot.currentPrice || lot.minimumBid);
  const shots = carArt(lot.vehicle.modelEn).shots;
  const active = shots[Math.min(shot, shots.length - 1)];
  return (
    <BuyerChrome>
      <div className="grid gap-6 lg:grid-cols-[1.45fr_0.75fr]">
        <div className="space-y-4">
          <div className="overflow-hidden rounded-3xl border border-line bg-white">
            <div className="bg-[#101820]">
              <img src={active} alt={`${lot.vehicle.brand} ${lot.vehicle.model}`} style={{ objectPosition: carArt(lot.vehicle.modelEn).position || "center" }} className="aspect-[16/9] w-full object-cover" />
            </div>
            {shots.length > 1 && (
              <div className="flex gap-2 overflow-auto p-3">
                {shots.map((src, index) => (
                  <button key={src} type="button" onClick={() => setShot(index)} className={`h-16 w-24 shrink-0 overflow-hidden rounded-lg border ${index === shot ? "border-navy" : "border-line"}`}>
                    <img src={src} alt="" className="h-full w-full object-cover" />
                  </button>
                ))}
              </div>
            )}
            <div className="space-y-3 p-5">
              <div className="flex flex-wrap items-center gap-2">
                <Chip tone={lot.state === "CLOSING" ? "amber" : lot.state === "OPEN" ? "green" : "neutral"}>{sealed && (lot.state === "OPEN" || lot.state === "CLOSING") ? (locale === "ar" ? "مزايدة مغلقة" : "Sealed bid") : lotStateLabel(locale, lot.state)}</Chip>
                {sealed ? <Chip tone="navy">{locale === "ar" ? "للشركات" : "Corporate"}</Chip> : reserveChip(lot.reserveStatus, locale)}
                <span className="text-xs text-mute">{lot.vehicle.laneLabel}</span>
                <span className={`ms-auto text-xs ${live === "live" ? "text-signal-text" : "text-amber-text"}`}>{live === "live" ? (locale === "ar" ? "متصل" : "Live") : (locale === "ar" ? "يعيد الاتصال" : "Reconnecting")}</span>
              </div>
              <h1 className="text-3xl font-semibold text-navy"><span className="ltr-nums">{lot.vehicle.brand} {lot.vehicle.model}</span> {lot.vehicle.modelYear}</h1>
              <p className="text-mute">{lot.vehicle.trim} · {lot.vehicle.colour} · {specLabel(locale, lot.vehicle.city)}</p>
              <dl className="grid grid-cols-2 gap-3 text-sm md:grid-cols-3">
                <Spec k={locale === "ar" ? "رقم الهيكل" : "VIN"} v={lot.vehicle.vin} />
                <Spec k={locale === "ar" ? "العداد" : "Odometer"} v={`${lot.vehicle.odometerKm} ${locale === "ar" ? "كم" : "km"}`} />
                <Spec k={locale === "ar" ? "الضمان" : "Warranty"} v={`${lot.vehicle.warranty?.months || "—"} ${locale === "ar" ? "شهرًا" : "mo"}`} />
                <Spec k={locale === "ar" ? "الوقود" : "Fuel"} v={specLabel(locale, lot.vehicle.fuel)} />
                <Spec k={locale === "ar" ? "ناقل الحركة" : "Transmission"} v={specLabel(locale, lot.vehicle.transmission)} />
                <Spec k={locale === "ar" ? "أيام المخزون" : "Days in stock"} v={String(lot.vehicle.daysInStock)} />
              </dl>
            </div>
          </div>
          {lot.priceBuild && !sealed && (
            <section className="rounded-2xl border border-line bg-white p-5">
              <h2 className="mb-3 font-semibold text-navy">{locale === "ar" ? "تفاصيل السعر" : "Price build-up"}</h2>
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-xs text-mute">
                    <th className="pb-2 text-start font-medium">{locale === "ar" ? "البند" : "Item"}</th>
                    <th className="pb-2 text-end font-medium">{locale === "ar" ? "المبلغ" : "Amount"}</th>
                    <th className="pb-2 text-end font-medium">{locale === "ar" ? "الضريبة" : "VAT"}</th>
                  </tr>
                </thead>
                <tbody>
                  {lot.priceBuild.lines.map((line) => (
                    <tr key={line.code} className="border-t border-line">
                      <td className="py-2">{LINE[line.code]?.[locale === "en" ? "en" : "ar"] || line.code}</td>
                      <td className="num py-2 text-end">{sar(line.amount)}</td>
                      <td className="num py-2 text-end text-mute">{Number(line.vat.amountHalalas) ? sar(line.vat) : ""}</td>
                    </tr>
                  ))}
                  <tr className="border-t border-navy font-semibold">
                    <td className="py-2">{locale === "ar" ? "الإجمالي شامل الضريبة" : "Total incl. VAT"}</td>
                    <td className="num py-2 text-end" colSpan={2}>{sar(lot.priceBuild.grand)}</td>
                  </tr>
                </tbody>
              </table>
              <p className="mt-2 text-xs text-mute">{t(locale, "vatNote")}</p>
            </section>
          )}
          <section className="rounded-2xl border border-line bg-white p-5">
            <h2 className="mb-3 font-semibold text-navy">{locale === "ar" ? "سجل المزايدات" : "Bid history"}</h2>
            {sealed && <p className="mb-3 text-sm text-mute">{locale === "ar" ? "مبالغ العطاءات مخفية حتى إغلاق المزاد. كل شركة تقدّم عرضًا واحدًا ويمكنها رفعه فقط." : "Sealed amounts stay hidden until close. Each company submits one bid and may only raise it."}</p>}
            <ul className="space-y-2">
              {lot.history.slice().reverse().map((row) => (
                <li key={row.seq} className="flex items-center justify-between text-sm">
                  <span>{locale === "ar" ? "مزايد" : "Bidder"} <span className="num">{row.handle}</span> · {row.kind === "MANUAL" ? t(locale, "manual") : t(locale, "auto")}</span>
                  <span className="num font-medium">{sar(row.amount)}</span>
                </li>
              ))}
              {lot.history.length === 0 && <li className="text-sm text-mute">{locale === "ar" ? "لا مزايدات بعد" : "No bids yet"}</li>}
            </ul>
          </section>
        </div>
        <aside className="h-fit rounded-2xl border border-line bg-white p-5 lg:sticky lg:top-24">
          <div className="text-xs text-mute">{sealed ? (locale === "ar" ? "الحد الأدنى" : "Minimum bid") : t(locale, "current")}</div>
          <div className="num text-4xl font-semibold text-navy">{sar(price)} <span className="text-base font-medium text-mute">SAR</span></div>
          <div className="mt-2 flex items-center justify-between">
            <span className="text-sm text-mute">{locale === "ar" ? "الوقت المتبقي" : "Time left"}</span>
            <Countdown endAt={lot.endAt} />
          </div>
          {lot.extensionCount > 0 && <p className="mt-2 rounded-lg bg-amber-tint px-3 py-2 text-sm text-amber-text">{t(locale, "extended")} +2:00</p>}
          {lot.extensionsFinal && <p className="mt-2 text-sm text-amber-text">{t(locale, "final")}</p>}
          {lot.me?.leading && <p className="mt-3"><Chip tone="green">{t(locale, "leading")}</Chip></p>}
          {lot.me?.myTopBid && !lot.me.leading && lot.state !== "SOLD" && <p className="mt-3"><Chip tone="red">{t(locale, "outbid")}</Chip></p>}
          {lot.me?.awardId && (
            <Link href={href(locale, `/awards/${lot.me.awardId}`)} className="mt-4 flex h-12 items-center justify-center rounded-lg bg-navy font-medium text-white">
              {locale === "ar" ? "عرض الترسية" : "View award"}
            </Link>
          )}
          {!session && <Link href={href(locale, "/sign-in")} className="mt-4 flex h-12 items-center justify-center rounded-lg bg-navy font-medium text-white">{t(locale, "signIn")}</Link>}
          {checkingAudience && <p className="mt-4 text-sm text-mute">{locale === "ar" ? "جاري التحقق من أهلية الحساب…" : "Checking whether this account can bid…"}</p>}
          {session && corporateOnly && (lot.state === "OPEN" || lot.state === "CLOSING") && (
            <p className="mt-4 rounded-lg bg-paper p-3 text-sm">{locale === "ar" ? "هذه السيارة لحسابات الشركات. سجّل الدخول برقم الأسطول التجريبي +966511110099." : "This car is for corporate accounts. Sign in with the demo fleet number +966511110099."}</p>
          )}
          {session && !corporateOnly && !checkingAudience && !lot.me?.awardId && (lot.state === "OPEN" || lot.state === "CLOSING") && (
            <div className="mt-4 space-y-3">
              <label className="block text-sm">
                {sealed ? (locale === "ar" ? "مبلغ العطاء المغلق" : "Sealed amount") : proxy ? (locale === "ar" ? "الحد الأقصى" : "Your maximum") : t(locale, "bid")}
                <input className="num mt-1 h-12 w-full rounded-lg border border-line px-3 text-lg" value={amount} onChange={(event) => setAmount(event.target.value)} inputMode="decimal" />
              </label>
              <p className="text-xs text-mute">{sealed ? (locale === "ar" ? "الحد الأدنى" : "Minimum") : t(locale, "minNext")}: <span className="num">{sar(lot.minNext || lot.minimumBid)}</span></p>
              {!sealed && <label className="flex items-start gap-2 text-sm"><input type="checkbox" checked={proxy} onChange={(event) => setProxy(event.target.checked)} /> {t(locale, "proxy")}</label>}
              <label className="flex items-start gap-2 text-sm"><input type="checkbox" checked={accepted} onChange={(event) => setAccepted(event.target.checked)} /> {t(locale, "terms")}</label>
              <button type="button" onClick={submit} className="h-12 w-full rounded-lg bg-signal font-semibold text-navy">{confirmJump ? (locale === "ar" ? "تأكيد القفزة" : "Confirm jump") : sealed ? (locale === "ar" ? "تأكيد العطاء المغلق" : "Confirm sealed bid") : t(locale, "place")} · {amount || "—"} SAR</button>
              {lot.me?.proxyMax && <p className="text-xs text-mute">{locale === "ar" ? "حدّك الأقصى" : "Your maximum"}: <span className="num">{sar(lot.me.proxyMax)}</span></p>}
              {sealed && lot.me?.myTopBid && <p className="text-xs text-mute">{locale === "ar" ? "عطاؤك المغلق" : "Your sealed bid"}: <span className="num">{sar(lot.me.myTopBid)}</span></p>}
            </div>
          )}
          {message && <p className="mt-3 text-sm font-medium text-navy" role="status">{message}</p>}
          <p className="mt-4 text-xs text-mute">{locale === "ar" ? "العربون" : "Deposit"} <span className="num">{sar(lot.deposit)}</span> · {locale === "ar" ? "الضمان المطلوب" : "Security"} <span className="num">{sar(lot.securityRequired)}</span></p>
        </aside>
      </div>
    </BuyerChrome>
  );
}

function Spec({ k, v }: { k: string; v: string }) {
  return <div className="rounded-lg bg-paper p-3"><dt className="text-xs text-mute">{k}</dt><dd className="num font-medium">{v}</dd></div>;
}
