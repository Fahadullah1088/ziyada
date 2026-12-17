"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { BuyerChrome, href, useLocale } from "@/components/Chrome";
import { api, saveSession } from "@/lib/api";

export default function AccountPage() {
  const locale = useLocale();
  const [me, setMe] = useState<Record<string, string> | null>(null);
  useEffect(() => { api<Record<string, string>>("/api/v1/me").then(setMe).catch(() => setMe(null)); }, []);
  if (!me) return <BuyerChrome><Link href={href(locale, "/sign-in")}>{locale === "ar" ? "تسجيل الدخول" : "Sign in"}</Link></BuyerChrome>;
  return (
    <BuyerChrome>
      <h1 className="text-3xl font-semibold text-navy">{me.nameAr || me.nameEn || me.email}</h1>
      <p className="mt-2 text-mute">{me.status || (me.roles || "")}</p>
      <div className="mt-4 flex flex-wrap gap-3 text-sm">
        <Link className="underline" href={href(locale, "/notifications")}>{locale === "ar" ? "الإشعارات" : "Notifications"}</Link>
        <Link className="underline" href={href(locale, "/finance")}>{locale === "ar" ? "التمويل" : "Finance"}</Link>
        <Link className="underline" href={href(locale, "/legal/how")}>{locale === "ar" ? "كيف تعمل" : "How it works"}</Link>
        <Link className="underline" href={href(locale, "/ops")}>{locale === "ar" ? "لوحة التشغيل" : "Operations"}</Link>
        <Link className="underline" href={href(locale, "/demo")}>{locale === "ar" ? "لوحة العرض" : "Demo panel"}</Link>
        <button type="button" className="underline" onClick={() => { saveSession(null); location.href = href(locale, "/"); }}>{locale === "ar" ? "خروج" : "Sign out"}</button>
      </div>
    </BuyerChrome>
  );
}
