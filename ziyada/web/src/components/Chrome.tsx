"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { Bell, Wallet } from "lucide-react";
import { Mark } from "./Mark";
import { loadSession, type Session } from "@/lib/api";
import { otherLocale, t, type Locale } from "@/lib/i18n";

export function useLocale(): Locale {
  const pathname = usePathname();
  return pathname.startsWith("/en") ? "en" : "ar";
}

export function href(locale: string, path: string) {
  return `/${locale}${path}`;
}

export function BuyerChrome({ children }: { children: React.ReactNode }) {
  const locale = useLocale();
  const pathname = usePathname();
  const router = useRouter();
  const [session, setSession] = useState<Session | null>(null);
  useEffect(() => {
    const sync = () => setSession(loadSession());
    sync();
    window.addEventListener("ziyada-session", sync);
    return () => window.removeEventListener("ziyada-session", sync);
  }, []);
  const switchLang = () => {
    const next = otherLocale(locale);
    const rest = pathname.replace(/^\/(ar|en)/, "") || "/";
    router.push(`/${next}${rest}`);
  };
  const item = (path: string, label: string) => (
    <Link href={href(locale, path)} className={`grid min-h-11 place-items-center text-xs font-medium ${pathname.includes(path) ? "text-navy" : "text-mute"}`}>
      {label}
    </Link>
  );
  return (
    <div className="min-h-screen pb-20 md:pb-8">
      <header className="sticky top-0 z-20 border-b border-line bg-white/95 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-7xl items-center gap-4 px-4">
          <Link href={href(locale, "/")} className="flex items-center gap-2 text-navy">
            <Mark />
            <span className="text-lg font-semibold">{t(locale, "brand")}</span>
          </Link>
          <span className="hidden text-sm text-mute md:block">{locale === "ar" ? "زيادة × الوكيل التجريبي" : "Ziyada × Demo Distributor"}</span>
          <nav className="ms-auto hidden items-center gap-5 text-sm md:flex">
            <Link href={href(locale, "/catalogue")}>{t(locale, "browse")}</Link>
            <Link href={href(locale, "/bids")}>{t(locale, "myBids")}</Link>
            <Link href={href(locale, "/wallet")} className="inline-flex items-center gap-1"><Wallet size={16} /> {t(locale, "wallet")}</Link>
            <Link href={href(locale, "/notifications")} aria-label={locale === "ar" ? "الإشعارات" : "Notifications"}><Bell size={18} /></Link>
            <button type="button" onClick={switchLang} className="rounded-full border border-line px-3 py-1">{locale === "ar" ? "EN" : "عربي"}</button>
            {session ? (
              <Link href={href(locale, "/account")} className="rounded-full bg-navy px-3 py-1.5 text-white">{t(locale, "account")}</Link>
            ) : (
              <Link href={href(locale, "/sign-in")} className="rounded-full bg-navy px-3 py-1.5 text-white">{t(locale, "signIn")}</Link>
            )}
          </nav>
          <button type="button" onClick={switchLang} className="ms-auto rounded-full border border-line px-3 py-1 md:hidden">{locale === "ar" ? "EN" : "عربي"}</button>
        </div>
      </header>
      <main className="mx-auto max-w-7xl px-4 py-6">{children}</main>
      <nav className="fixed inset-x-0 bottom-0 z-20 grid grid-cols-5 border-t border-line bg-white md:hidden">
        {item("/", t(locale, "home"))}
        {item("/catalogue", t(locale, "browse"))}
        {item("/bids", t(locale, "myBids"))}
        {item("/wallet", t(locale, "wallet"))}
        {item("/account", t(locale, "account"))}
      </nav>
    </div>
  );
}

export function Chip({ tone, children }: { tone: "green" | "amber" | "red" | "neutral" | "navy"; children: React.ReactNode }) {
  const styles = {
    green: "bg-signal-tint text-signal-text border-signal",
    amber: "bg-amber-tint text-amber-text border-amber",
    red: "bg-alert-tint text-alert-text border-alert",
    neutral: "bg-paper text-ink border-line",
    navy: "bg-navy text-white border-navy",
  };
  return <span className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium ${styles[tone]}`}>{children}</span>;
}
