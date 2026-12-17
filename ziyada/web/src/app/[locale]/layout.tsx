"use client";

import { useEffect } from "react";
import { useParams } from "next/navigation";

export default function LocaleLayout({ children }: { children: React.ReactNode }) {
  const params = useParams<{ locale: string }>();
  const locale = params.locale === "en" ? "en" : "ar";
  useEffect(() => {
    document.documentElement.lang = locale;
    document.documentElement.dir = locale === "ar" ? "rtl" : "ltr";
  }, [locale]);
  return <div lang={locale} dir={locale === "ar" ? "rtl" : "ltr"}>{children}</div>;
}
