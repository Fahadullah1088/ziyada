"use client";

import { useEffect, useState } from "react";
import { BuyerChrome, useLocale } from "@/components/Chrome";
import { api } from "@/lib/api";

type Note = { id: string; titleAr: string; titleEn: string; bodyAr: string; bodyEn: string; at: string };

export default function NotificationsPage() {
  const locale = useLocale();
  const [items, setItems] = useState<Note[]>([]);
  useEffect(() => { api<{ items: Note[] }>("/api/v1/notifications").then((data) => setItems(data.items)).catch(() => setItems([])); }, []);
  return (
    <BuyerChrome>
      <h1 className="mb-4 text-3xl font-semibold text-navy">{locale === "ar" ? "الإشعارات" : "Notifications"}</h1>
      <ul className="space-y-2">
        {items.map((item) => (
          <li key={item.id} className="rounded-xl border border-line bg-white p-4">
            <div className="font-medium">{locale === "ar" ? item.titleAr : item.titleEn}</div>
            <p className="text-sm text-mute">{locale === "ar" ? item.bodyAr : item.bodyEn}</p>
          </li>
        ))}
        {items.length === 0 && <li className="text-mute">{locale === "ar" ? "لا إشعارات" : "No notifications"}</li>}
      </ul>
    </BuyerChrome>
  );
}
