"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { BuyerChrome, href, useLocale } from "@/components/Chrome";
import { api, sar, saveSession, type Money } from "@/lib/api";
import { statusLabel } from "@/lib/labels";

type Award = { id: string; state: string; rank: number; price: Money; lotCode: string };
type Order = { id: string; code: string; status: string; total: Money };

export default function AccountPage() {
  const locale = useLocale();
  const [me, setMe] = useState<Record<string, string> | null>(null);
  const [awards, setAwards] = useState<Award[]>([]);
  const [orders, setOrders] = useState<Order[]>([]);
  const [dispute, setDispute] = useState("");
  const [note, setNote] = useState("");
  const [ready, setReady] = useState(false);
  useEffect(() => {
    api<Record<string, string>>("/api/v1/me").then(setMe).catch(() => setMe(null)).finally(() => setReady(true));
    api<{ items: Award[] }>("/api/v1/my/awards").then((data) => setAwards(data.items)).catch(() => setAwards([]));
    api<{ items: Order[] }>("/api/v1/my/orders").then((data) => setOrders(data.items)).catch(() => setOrders([]));
  }, []);
  if (!ready) return <BuyerChrome><p>…</p></BuyerChrome>;
  if (!me) return <BuyerChrome><Link href={href(locale, "/sign-in")}>{locale === "ar" ? "تسجيل الدخول" : "Sign in"}</Link></BuyerChrome>;
  return (
    <BuyerChrome>
      <h1 className="text-3xl font-semibold text-navy">{me.nameAr || me.nameEn || me.email}</h1>
      <p className="mt-2 text-mute">{me.mobile} · {statusLabel(locale, me.status || me.kind)}</p>
      <section className="mt-6">
        <h2 className="mb-2 font-semibold text-navy">{locale === "ar" ? "الترسيات" : "Awards"}</h2>
        {awards.length === 0 && <p className="text-sm text-mute">{locale === "ar" ? "لا ترسية بعد." : "No awards yet."}</p>}
        <ul className="space-y-2">
          {awards.map((award) => (
            <li key={award.id}><Link className="flex justify-between rounded-xl border border-line bg-white px-4 py-3" href={href(locale, `/awards/${award.id}`)}><span>{award.lotCode} · {statusLabel(locale, award.state)}</span><span className="num">{sar(award.price)}</span></Link></li>
          ))}
        </ul>
      </section>
      <section className="mt-6">
        <h2 className="mb-2 font-semibold text-navy">{locale === "ar" ? "الطلبات" : "Orders"}</h2>
        {orders.length === 0 && <p className="text-sm text-mute">{locale === "ar" ? "لا طلب بعد." : "No orders yet."}</p>}
        <ul className="space-y-2">
          {orders.map((order) => (
            <li key={order.id}><Link className="flex justify-between rounded-xl border border-line bg-white px-4 py-3" href={href(locale, `/orders/${order.id}`)}><span>{order.code} · {statusLabel(locale, order.status)}</span><span className="num">{sar(order.total)}</span></Link></li>
          ))}
        </ul>
      </section>
      <section className="mt-6 rounded-2xl border border-line bg-white p-4">
        <h2 className="font-semibold text-navy">{locale === "ar" ? "نزاع" : "Open a dispute"}</h2>
        <textarea className="mt-2 h-24 w-full rounded-lg border border-line p-3" value={dispute} onChange={(event) => setDispute(event.target.value)} />
        <button type="button" className="mt-2 h-11 rounded-lg bg-navy px-4 text-white" onClick={async () => {
          if (!dispute.trim()) {
            setNote(locale === "ar" ? "اكتب وصف النزاع أولاً." : "Describe the dispute first.");
            return;
          }
          try {
            const row = await api<{ code: string }>("/api/v1/disputes", { method: "POST", json: { entityType: "bidder", entityId: me.id, category: "OTHER", description: dispute } });
            setNote(row.code);
            setDispute("");
          } catch {
            setNote(locale === "ar" ? "تعذر إرسال النزاع." : "The dispute could not be sent.");
          }
        }}>{locale === "ar" ? "إرسال" : "Send"}</button>
        {note && <p className="mt-2 text-sm">{note}</p>}
      </section>
      <div className="mt-6 flex flex-wrap gap-3 text-sm">
        <Link className="underline" href={href(locale, "/notifications")}>{locale === "ar" ? "الإشعارات" : "Notifications"}</Link>
        <Link className="underline" href={href(locale, "/finance")}>{locale === "ar" ? "التمويل" : "Finance"}</Link>
        <Link className="underline" href={href(locale, "/legal/how")}>{locale === "ar" ? "كيف تعمل" : "How it works"}</Link>
        <Link className="underline" href={href(locale, "/staff")}>{locale === "ar" ? "دخول الموظفين" : "Staff sign-in"}</Link>
        <Link className="underline" href={href(locale, "/demo")}>{locale === "ar" ? "لوحة العرض" : "Demo panel"}</Link>
        <button type="button" className="underline" onClick={() => { saveSession(null); location.href = href(locale, "/"); }}>{locale === "ar" ? "خروج" : "Sign out"}</button>
      </div>
    </BuyerChrome>
  );
}
