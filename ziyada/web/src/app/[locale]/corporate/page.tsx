"use client";

import { BuyerChrome, useLocale } from "@/components/Chrome";

export default function CorporatePage() {
  const locale = useLocale();
  return (
    <BuyerChrome>
      <h1 className="text-3xl font-semibold text-navy">{locale === "ar" ? "حساب الأسطول" : "Fleet account"}</h1>
      <p className="mt-3 max-w-xl text-mute">{locale === "ar" ? "حساب شركة الأسطول التجريبي جاهز في بيانات العرض. المزايدات المغلقة تظهر في الكتالوج تحت ZY-SEAL-01. إدارة مستخدمي الشركة تأتي مع النسخة التشغيلية." : "Demo Fleet Co is seeded. The sealed lot is ZY-SEAL-01 in the catalogue. Corporate user management arrives with the pilot."}</p>
    </BuyerChrome>
  );
}
