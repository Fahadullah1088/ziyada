"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { BuyerChrome, Chip, useLocale } from "@/components/Chrome";
import { api, sar, type Money } from "@/lib/api";
import { statusLabel } from "@/lib/labels";

const GATES = ["DEPOSIT", "BALANCE", "FINANCE", "INSURANCE", "PDI", "REGISTRATION", "HANDOVER"];

export default function OrderPage() {
  const { id } = useParams<{ id: string }>();
  const locale = useLocale();
  const [order, setOrder] = useState<{ code: string; status: string; total: Money; gates: { gate: string; status: string }[]; invoicePdf: string | null } | null>(null);
  const [missing, setMissing] = useState(false);
  useEffect(() => { api<typeof order>(`/api/v1/my/orders/${id}`).then(setOrder).catch(() => setMissing(true)); }, [id]);
  if (!order) return <BuyerChrome><p>{missing ? (locale === "ar" ? "تعذر تحميل الطلب." : "The order could not be loaded.") : "…"}</p></BuyerChrome>;
  return (
    <BuyerChrome>
      <h1 className="text-3xl font-semibold text-navy">{order.code}</h1>
      <p className="mt-2 num">{sar(order.total)} SAR</p>
      <ol className="mt-6 space-y-3">
        {GATES.map((gate) => {
          const row = order.gates.find((item) => item.gate === gate);
          return <li key={gate} className="flex items-center justify-between rounded-xl border border-line bg-white px-4 py-3"><span>{statusLabel(locale, gate)}</span><Chip tone={row?.status === "DONE" ? "green" : "neutral"}>{statusLabel(locale, row?.status || "PENDING")}</Chip></li>;
        })}
      </ol>
      {order.invoicePdf && <a className="mt-4 inline-flex text-navy underline" href={order.invoicePdf}>{locale === "ar" ? "فاتورة تجريبية" : "Demo invoice PDF"}</a>}
    </BuyerChrome>
  );
}
