"use client";

import { useParams } from "next/navigation";
import { BuyerChrome, useLocale } from "@/components/Chrome";

const COPY: Record<string, { ar: string; en: string; bodyAr: string; bodyEn: string }> = {
  how: {
    ar: "كيف تعمل", en: "How it works",
    bodyAr: "تسجّل برقم جوالك، تتحقق عبر نفاذ، تضيف ضمان مزايدة، ثم تزايد. الفوز يعني دفع عربون خلال ٤٨ ساعة. إذا لم يُدفع ينتقل العرض إلى المزايد التالي.",
    bodyEn: "Register with your mobile, verify with Nafath, post bid security, then bid. Winning means paying a deposit within 48 hours. If it is not paid, the car is offered to the next bidder.",
  },
  terms: {
    ar: "شروط المزاد", en: "Auction terms",
    bodyAr: "المزايدة ملزمة. الشروط تُثبَّت عند النشر. عدم سداد العربون من صاحب المرتبة الأولى قد يؤدي إلى مصادرة الضمان المتفق عليه كتعويض وإلى تسجيل مخالفة.",
    bodyEn: "A bid is binding. Terms freeze at publication. A rank-1 winner who does not pay the deposit may forfeit the agreed security and receive a strike.",
  },
  privacy: {
    ar: "الخصوصية", en: "Privacy",
    bodyAr: "النسخة التجريبية لا تحفظ هويات حقيقية. بيانات العرض مصطنعة. في النسخة التشغيلية تُعالَج البيانات داخل المملكة وفق نظام حماية البيانات.",
    bodyEn: "This prototype stores no real identities. Demo data is synthetic. The live service will process personal data in the Kingdom under the PDPL.",
  },
  faq: {
    ar: "أسئلة", en: "FAQ",
    bodyAr: "هل السعر يشمل الضريبة؟ المزايدة بدون ضريبة، والإجمالي بجانبها يشمل ١٥٪. هل أرى هوية المنافس؟ لا، ترى رقمًا مقنّعًا فقط.",
    bodyEn: "Does the price include VAT? You bid excluding VAT, and the total beside it includes 15%. Can I see who else is bidding? No. You see a masked number.",
  },
  contact: {
    ar: "تواصل", en: "Contact",
    bodyAr: "للعرض التجريبي: demo@ziyada.local. هذه ليست قناة دعم إنتاجية.",
    bodyEn: "For the demo: demo@ziyada.local. This is not a production support channel.",
  },
};

export default function LegalPage() {
  const { slug } = useParams<{ slug: string }>();
  const locale = useLocale();
  const page = COPY[slug] || COPY.how;
  return (
    <BuyerChrome>
      <h1 className="text-3xl font-semibold text-navy">{locale === "ar" ? page.ar : page.en}</h1>
      <p className="mt-4 max-w-2xl leading-8">{locale === "ar" ? page.bodyAr : page.bodyEn}</p>
    </BuyerChrome>
  );
}
