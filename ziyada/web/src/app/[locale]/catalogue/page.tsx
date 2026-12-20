"use client";

import { useEffect, useState } from "react";
import { BuyerChrome, useLocale } from "@/components/Chrome";
import { LotGrid, type LotCard } from "@/components/Lots";
import { api } from "@/lib/api";
import { MODEL_ORDER } from "@/lib/cars";

export default function CataloguePage() {
  const locale = useLocale();
  const [lots, setLots] = useState<LotCard[]>([]);
  const [model, setModel] = useState("");
  const [lane, setLane] = useState("");
  const [view, setView] = useState<"live" | "sold" | "all">("live");
  const [q, setQ] = useState("");
  const [ready, setReady] = useState(false);
  useEffect(() => {
    const params = new URLSearchParams();
    if (lane) params.set("lane", lane);
    if (q) params.set("q", q);
    setReady(false);
    api<{ items: LotCard[] }>(`/api/v1/catalogue/lots?${params}`).then((data) => setLots(data.items)).catch(() => setLots([])).finally(() => setReady(true));
  }, [lane, q]);
  const shown = lots.filter((lot) => {
    if (model && lot.vehicle.modelEn !== model) return false;
    if (view === "live") return lot.state === "OPEN" || lot.state === "CLOSING" || lot.state === "SCHEDULED";
    if (view === "sold") return lot.state === "SOLD";
    return true;
  });
  const pill = (active: boolean) => `h-10 rounded-full border px-4 text-sm ${active ? "border-navy bg-navy text-white" : "border-line bg-white"}`;
  return (
    <BuyerChrome>
      <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-sm text-mute">{locale === "ar" ? "هيونداي · رينو · جيلي" : "Hyundai · Renault · Geely"}</p>
          <h1 className="text-3xl font-semibold text-navy">{locale === "ar" ? "السيارات" : "Cars"}</h1>
        </div>
        <input value={q} onChange={(event) => setQ(event.target.value)} placeholder={locale === "ar" ? "ابحث عن طراز" : "Search a model"} className="h-11 w-full rounded-full border border-line bg-white px-4 sm:w-64" />
      </div>
      <div className="mb-3 flex flex-wrap gap-2">
        {([["live", locale === "ar" ? "المباشر" : "Live"], ["sold", locale === "ar" ? "المباع" : "Sold"], ["all", locale === "ar" ? "الكل" : "All"]] as const).map(([id, label]) => (
          <button key={id} type="button" onClick={() => setView(id)} className={pill(view === id)}>{label}</button>
        ))}
        {["", "A", "B"].map((item) => (
          <button key={item || "lanes"} type="button" onClick={() => setLane(item)} className={pill(lane === item)}>
            {item === "A" ? (locale === "ar" ? "مخزون الوكيل" : "Distributor") : item === "B" ? (locale === "ar" ? "مخزون الشركاء" : "Partner") : (locale === "ar" ? "كل المسارات" : "All lanes")}
          </button>
        ))}
      </div>
      <div className="mb-5 flex gap-2 overflow-auto pb-1">
        <button type="button" onClick={() => setModel("")} className={pill(model === "")}>{locale === "ar" ? "كل الطرازات" : "All models"}</button>
        {MODEL_ORDER.map((item) => (
          <button key={item} type="button" onClick={() => setModel(item)} className={`${pill(model === item)} shrink-0`}>{item}</button>
        ))}
      </div>
      {!ready ? <p className="text-mute">…</p> : shown.length === 0 ? <p className="text-mute">{locale === "ar" ? "لا توجد سيارات بهذا الاختيار." : "No cars match this view."}</p> : <LotGrid lots={shown} />}
    </BuyerChrome>
  );
}
