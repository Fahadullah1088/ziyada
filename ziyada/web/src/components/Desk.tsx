"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Mark } from "./Mark";
import { href, useLocale } from "./Chrome";
import { api, idem, loadSession, sar, saveSession, type Money } from "@/lib/api";
import { auditLabel, lotStateLabel, statusLabel } from "@/lib/labels";

const OPS_ROLES = ["R-OPR", "R-PRC", "R-APR", "R-FIN", "R-OPS", "R-CMP", "R-ADM", "R-DEMO"];
const MANAGE_ROLES = ["R-MGT", "R-PRC", "R-ADM"];
const CONSIGNOR_ROLES = ["R-CSG"];

const OPS: [string, string, string][] = [
  ["", "لوحة", "Dashboard"],
  ["inventory", "المخزون", "Inventory"],
  ["builder", "إنشاء مزاد", "Builder"],
  ["approvals", "الاعتمادات", "Approvals"],
  ["awards", "الترسية", "Awards"],
  ["orders", "الطلبات", "Orders"],
  ["bidders", "المزايدون", "Bidders"],
  ["disputes", "النزاعات", "Disputes"],
  ["audit", "السجل", "Audit"],
  ["settings", "الإعدادات", "Settings"],
];

function copy(locale: string, ar: string, en: string) {
  return locale === "ar" ? ar : en;
}

export function OpsDesk({ screen }: { screen: string }) {
  const locale = useLocale();
  return (
    <StaffFrame title={copy(locale, "التشغيل", "Operations")} roles={OPS_ROLES} items={OPS.map(([path, ar, en]) => [path ? `/ops/${path}` : "/ops", locale === "ar" ? ar : en])}>
      {screen === "inventory" ? <Inventory /> : screen === "builder" ? <Builder /> : screen === "approvals" ? <Approvals /> : screen === "awards" ? <Awards /> : screen === "orders" ? <Orders /> : screen === "bidders" ? <Bidders /> : screen === "disputes" ? <Disputes /> : screen === "audit" ? <Audit /> : screen === "settings" ? <Settings /> : <Dashboard />}
    </StaffFrame>
  );
}

function StaffFrame({ title, items, children, open, roles }: { title: string; items: string[][]; children: React.ReactNode; open?: boolean; roles?: string[] }) {
  const locale = useLocale();
  const [gate, setGate] = useState<"loading" | "ok" | "anon" | "role">(open ? "ok" : "loading");
  useEffect(() => {
    if (open) return;
    if (!loadSession()) {
      setGate("anon");
      return;
    }
    api<{ kind?: string; roles?: string[] }>("/api/v1/me").then((me) => {
      if (me.kind === "buyer") {
        setGate("anon");
        return;
      }
      if (roles && !(me.roles || []).some((role) => roles.includes(role))) {
        setGate("role");
        return;
      }
      setGate("ok");
    }).catch(() => setGate("anon"));
  }, [open, roles]);
  if (gate === "loading") return <p className="p-6">…</p>;
  if (gate === "role") {
    return (
      <div className="mx-auto max-w-md p-8">
        <h1 className="text-2xl font-semibold text-navy">{copy(locale, "هذا الدور لا يفتح هذه الشاشة", "This role cannot open this screen")}</h1>
        <p className="mt-2 text-sm text-mute">{copy(locale, "بدّل الشخصية من لوحة العرض، أو سجّل الدخول بالحساب المناسب.", "Switch persona from the demo panel, or sign in with the matching account.")}</p>
        <div className="mt-4 flex gap-3 text-sm">
          <Link className="rounded-lg bg-navy px-4 py-2 text-white" href={href(locale, "/demo")}>{copy(locale, "لوحة العرض", "Demo panel")}</Link>
          <Link className="rounded-lg border border-line px-4 py-2" href={href(locale, "/staff")}>{copy(locale, "دخول الموظفين", "Staff sign-in")}</Link>
        </div>
      </div>
    );
  }
  if (gate === "anon") {
    return (
      <div className="mx-auto max-w-md p-8">
        <h1 className="text-2xl font-semibold text-navy">{copy(locale, "يلزم دخول الموظفين", "Staff sign-in required")}</h1>
        <p className="mt-2 text-sm text-mute">{copy(locale, "هذه الشاشة للموظفين. سجّل الدخول أو استخدم لوحة العرض.", "This screen is for staff. Sign in, or use the demo panel.")}</p>
        <div className="mt-4 flex gap-3 text-sm">
          <Link className="rounded-lg bg-navy px-4 py-2 text-white" href={href(locale, "/staff")}>{copy(locale, "دخول الموظفين", "Staff sign-in")}</Link>
          <Link className="rounded-lg border border-line px-4 py-2" href={href(locale, "/demo")}>{copy(locale, "لوحة العرض", "Demo panel")}</Link>
        </div>
      </div>
    );
  }
  return (
    <div className="min-h-screen bg-paper md:grid md:grid-cols-[240px_1fr]">
      <aside className="bg-navy p-4 text-white">
        <Link href={href(locale, "/")} className="mb-6 flex items-center gap-2"><Mark className="h-7 w-7" /><span className="font-semibold">Ziyada</span></Link>
        <p className="mb-3 text-xs uppercase tracking-wide text-white/60">{title}</p>
        <nav className="space-y-1 text-sm">
          {items.map(([path, label]) => <Link key={path} href={href(locale, path)} className="block rounded-lg px-2 py-2 hover:bg-white/10">{label}</Link>)}
        </nav>
      </aside>
      <div className="p-6">{children}</div>
    </div>
  );
}

function Card({ title, children }: { title: string; children: React.ReactNode }) {
  return <section className="rounded-xl border border-line bg-white p-4"><h2 className="mb-3 font-semibold text-navy">{title}</h2>{children}</section>;
}

function LoadError({ message }: { message: string }) {
  return <p className="text-sm text-alert-text">{message}</p>;
}

function Dashboard() {
  const locale = useLocale();
  const [data, setData] = useState<{ live: number; closingSoon: number; awards: number; review: number; stuck: string[]; lots: { id: string; code: string; state: string; reserveSet: boolean; currentPrice: Money | null; minimumBid: Money; proxyActive: number; reserve?: Money }[] } | null>(null);
  const [error, setError] = useState("");
  const load = () => api<typeof data>("/api/v1/admin/dashboard").then(setData).catch(() => setError(copy(locale, "تعذر تحميل لوحة التشغيل.", "The operations dashboard could not be loaded.")));
  useEffect(() => { load(); }, []);
  if (error) return <LoadError message={error} />;
  if (!data) return <p>…</p>;
  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-4">
        {[[copy(locale, "مباشر", "Live"), data.live], [copy(locale, "يغلق قريبًا", "Closing"), data.closingSoon], [copy(locale, "الترسيات", "Awards"), data.awards], [copy(locale, "مراجعة", "Review"), data.review]].map(([label, value]) => (
          <div key={String(label)} className="rounded-xl bg-white p-4"><div className="text-xs text-mute">{label}</div><div className="num text-3xl font-semibold text-navy">{value}</div></div>
        ))}
      </div>
      {data.stuck.length > 0 && <p className="rounded-lg bg-alert-tint p-3 text-alert-text">{copy(locale, "متأخر", "Stuck")}: {data.stuck.join(", ")}</p>}
      <Card title={copy(locale, "المزادات الجارية", "Live lots")}>
        <table className="w-full text-sm">
          <tbody>
            {data.lots.map((lot) => (
              <tr key={lot.code} className="border-t border-line">
                <td className="py-2 font-medium">{lot.code}</td>
                <td>{lotStateLabel(locale, lot.state)}</td>
                <td className="num">{sar(lot.currentPrice || lot.minimumBid)}</td>
                <td>{lot.reserveSet ? copy(locale, "السعر الأدنى مضبوط", "Reserve set") : copy(locale, "بدون سعر أدنى", "No reserve")}</td>
                <td>{lot.reserve ? sar(lot.reserve) : ""}</td>
                <td>{copy(locale, "تلقائي", "proxy")} {lot.proxyActive}</td>
                <td>{lot.state === "PENDING_REVIEW" && (
                  <button type="button" className="rounded-lg bg-navy px-2 py-1 text-xs text-white" onClick={async () => { await api(`/api/v1/admin/lots/${lot.id}/review`, { method: "POST", json: { decision: "ACCEPT_TOP_BID", reason: "Accept the top bid" } }); load(); }}>{copy(locale, "قبول أعلى عرض", "Accept top")}</button>
                )}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  );
}

function Inventory() {
  const locale = useLocale();
  const [items, setItems] = useState<{ id: string; vin: string; brand: string; model: string; modelYear: number; daysInStock: number; status: string; lane: string }[]>([]);
  const [error, setError] = useState("");
  useEffect(() => { api<{ items: typeof items }>("/api/v1/admin/vehicles").then((data) => setItems(data.items)).catch(() => setError(copy(locale, "هذا الدور لا يرى المخزون.", "This role cannot open inventory."))); }, [locale]);
  if (error) return <LoadError message={error} />;
  return <Card title={copy(locale, "المخزون", "Inventory")}><table className="w-full text-sm"><tbody>{items.slice(0, 40).map((row) => <tr key={row.id} className="border-t border-line"><td className="py-1">{row.brand} {row.model} {row.modelYear}</td><td>{row.lane === "A" ? copy(locale, "مخزون الوكيل", "Distributor") : copy(locale, "مخزون الشركاء", "Partner")}</td><td>{row.daysInStock}{copy(locale, " يوم", "d")}</td><td>{statusLabel(locale, row.status)}</td><td className="num text-xs">{row.vin}</td></tr>)}</tbody></table></Card>;
}

function Builder() {
  const locale = useLocale();
  const [vehicles, setVehicles] = useState<{ id: string; brand: string; model: string; status: string }[]>([]);
  const [vehicleId, setVehicleId] = useState("");
  const [minimum, setMinimum] = useState("90000");
  const [reserve, setReserve] = useState("100000");
  const [lotId, setLotId] = useState("");
  const [checks, setChecks] = useState<string>("");
  const [error, setError] = useState("");
  useEffect(() => { api<{ items: typeof vehicles }>("/api/v1/admin/vehicles").then((data) => setVehicles(data.items.filter((row) => row.status === "AVAILABLE" || row.status === "HELD"))).catch(() => setError(copy(locale, "إنشاء المزاد يحتاج دور المشغّل أو التسعير.", "Lot building needs the operator or pricing role."))); }, [locale]);
  async function run(action: () => Promise<unknown>) {
    setError("");
    try {
      const result = await action();
      if (typeof result === "string") setChecks(result);
      else if (result) setChecks(JSON.stringify(result));
    } catch {
      setError(copy(locale, "تعذر تنفيذ الخطوة. التسعير لدور التسعير فقط، والنشر لدور المشغّل.", "That step failed. Pricing is limited to the pricing role, and publishing to the operator."));
    }
  }
  return (
    <Card title={copy(locale, "إنشاء المزاد والتسعير", "Lot builder and pricing")}>
      <p className="mb-3 text-sm text-mute">{copy(locale, "المشغّل ينشئ المسودة. دور التسعير وحده يضع الحد الأدنى والسعر الاحتياطي، وشاشة المشغّل لا تستلم قيمة السعر الاحتياطي.", "The operator creates the lot. Only the pricing role can set the minimum and the reserve, and the operator's screen never receives the reserve value.")}</p>
      <select className="h-11 w-full rounded-lg border border-line px-2" value={vehicleId} onChange={(event) => setVehicleId(event.target.value)}>
        <option value="">{copy(locale, "السيارة", "Vehicle")}</option>
        {vehicles.map((row) => <option key={row.id} value={row.id}>{row.brand} {row.model}</option>)}
      </select>
      <button type="button" className="mt-3 h-11 rounded-lg bg-navy px-4 text-white" onClick={() => run(async () => {
        if (!vehicleId) throw new Error("vehicle");
        const start = new Date(Date.now() + 2 * 3600 * 1000).toISOString();
        const end = new Date(Date.now() + 8 * 3600 * 1000).toISOString();
        const lot = await api<{ id: string; code: string }>("/api/v1/admin/lots", { method: "POST", headers: { "Idempotency-Key": idem() }, json: { vehicleId, format: "TIMED_ASCENDING", audience: "BOTH", startAt: start, endAt: end } });
        setLotId(lot.id);
        return lot.code;
      })}>{copy(locale, "إنشاء مسودة", "Create draft")}</button>
      {lotId && (
        <div className="mt-4 space-y-2">
          <label className="block text-xs text-mute">{copy(locale, "الحد الأدنى بالريال", "Minimum bid, SAR")}</label>
          <input className="num h-11 rounded-lg border border-line px-3" value={minimum} onChange={(e) => setMinimum(e.target.value)} />
          <label className="ms-2 text-xs text-mute">{copy(locale, "السعر الاحتياطي بالريال", "Reserve, SAR")}</label>
          <input className="num ms-2 h-11 rounded-lg border border-line px-3" value={reserve} onChange={(e) => setReserve(e.target.value)} />
          <button type="button" className="ms-2 h-11 rounded-lg bg-signal px-4 font-semibold text-navy" onClick={() => run(() => api("/api/v1/admin/lots/" + lotId + "/pricing", { method: "PUT", json: { minimumBidHalalas: String(Number(minimum) * 100), reserveHalalas: String(Number(reserve) * 100) } }))}>{copy(locale, "حفظ السعر (دور التسعير)", "Set price (pricing role)")}</button>
          <button type="button" className="ms-2 h-11 rounded-lg border border-line px-4" onClick={() => run(() => api("/api/v1/admin/lots/" + lotId + "/publication-check"))}>{copy(locale, "فحص النشر", "Check gate")}</button>
          <button type="button" className="ms-2 h-11 rounded-lg bg-navy px-4 text-white" onClick={() => run(() => api("/api/v1/admin/lots/" + lotId + "/publish", { method: "POST", headers: { "Idempotency-Key": idem() } }))}>{copy(locale, "طلب النشر", "Request publish")}</button>
          <pre className="overflow-auto rounded-lg bg-paper p-3 text-xs">{checks}</pre>
        </div>
      )}
      {error && <p className="mt-3 text-sm text-alert-text">{error}</p>}
    </Card>
  );
}

function Approvals() {
  const locale = useLocale();
  const [items, setItems] = useState<{ id: string; type: string; status: string; reason: string }[]>([]);
  const [error, setError] = useState("");
  const load = () => api<{ items: typeof items }>("/api/v1/admin/approvals").then((data) => setItems(data.items)).catch(() => setError(copy(locale, "الاعتمادات لدور المعتمد أو المشغّل.", "Approvals are for the approver or operator role.")));
  useEffect(() => { load(); }, []);
  if (error) return <LoadError message={error} />;
  return <Card title={copy(locale, "الاعتماد الرباعي", "Four-eyes")}>{items.length === 0 && <p className="text-sm text-mute">{copy(locale, "لا طلبات اعتماد.", "No approval requests.")}</p>}{items.map((row) => <div key={row.id} className="flex items-center justify-between border-t border-line py-2 text-sm"><span>{statusLabel(locale, row.type)} · {statusLabel(locale, row.status)}</span>{row.status === "PENDING" && <button type="button" className="rounded-lg bg-navy px-3 py-1 text-white" onClick={async () => { await api(`/api/v1/admin/approvals/${row.id}/decide`, { method: "POST", json: { decision: "APPROVE", reason: "Approved in the demo" } }); load(); }}>{copy(locale, "اعتماد", "Approve")}</button>}</div>)}</Card>;
}

function Awards() {
  const locale = useLocale();
  const [items, setItems] = useState<{ id: string; lotCode: string; state: string; rank: number; price: Money; deadlineAt: string }[]>([]);
  const [error, setError] = useState("");
  const load = () => api<{ items: typeof items }>("/api/v1/admin/awards").then((data) => setItems(data.items)).catch(() => setError(copy(locale, "تعذر تحميل الترسيات.", "Awards could not be loaded.")));
  useEffect(() => { load(); }, []);
  if (error) return <LoadError message={error} />;
  return <Card title={copy(locale, "الترسية والانتقال", "Awards and cascade")}><table className="w-full text-sm"><tbody>{items.map((row) => <tr key={row.id} className="border-t border-line"><td>{row.lotCode}</td><td>#{row.rank}</td><td>{statusLabel(locale, row.state)}</td><td className="num">{sar(row.price)}</td><td>{row.state === "OFFERED" && <button type="button" className="text-xs underline" onClick={async () => { await ensureDemo(); await api(`/api/v1/demo/awards/${row.id}/force-lapse`, { method: "POST" }); load(); }}>{copy(locale, "إنهاء المهلة", "Force lapse")}</button>}</td></tr>)}</tbody></table></Card>;
}

function Orders() {
  const locale = useLocale();
  const [items, setItems] = useState<{ id: string; code: string; lotCode: string; status: string; gates: { gate: string; status: string }[] }[]>([]);
  const [error, setError] = useState("");
  const load = () => api<{ items: typeof items }>("/api/v1/admin/orders").then((data) => setItems(data.items.slice(0, 12))).catch(() => setError(copy(locale, "الطلبات لدور التنفيذ أو المالية أو المشغّل.", "Orders are for fulfilment, finance, or the operator.")));
  useEffect(() => { load(); }, []);
  if (error) return <LoadError message={error} />;
  return <Card title={copy(locale, "بوابات التنفيذ", "Fulfilment gates")}>{items.length === 0 && <p className="text-sm text-mute">{copy(locale, "لا طلبات بعد.", "No orders yet.")}</p>}{items.map((order) => <div key={order.id} className="border-t border-line py-3"><div className="font-medium">{order.code} · {order.lotCode} · {statusLabel(locale, order.status)}</div><div className="mt-2 flex flex-wrap gap-2">{order.gates.map((gate) => <button key={gate.gate} type="button" className="rounded-full border border-line px-2 py-1 text-xs" onClick={async () => { await api(`/api/v1/admin/orders/${order.id}/gates/${gate.gate}`, { method: "POST", json: { status: "DONE", note: "Demo gate" } }); load(); }}>{statusLabel(locale, gate.gate)}: {statusLabel(locale, gate.status)}</button>)}</div></div>)}</Card>;
}

function Bidders() {
  const locale = useLocale();
  const [items, setItems] = useState<{ id: string; name: string; status: string; strikes: number; limit: Money }[]>([]);
  const [note, setNote] = useState("");
  const load = () => api<{ items: typeof items }>("/api/v1/admin/bidders").then((data) => setItems(data.items)).catch(() => setNote(copy(locale, "تعذر تحميل المزايدين.", "Bidders could not be loaded.")));
  useEffect(() => { load(); }, []);
  return <Card title={copy(locale, "المزايدون", "Bidders")}>{note && <p className="mb-2 text-sm text-alert-text">{note}</p>}<table className="w-full text-sm"><tbody>{items.map((row) => <tr key={row.id} className="border-t border-line"><td>{row.name}</td><td>{statusLabel(locale, row.status)}</td><td>{copy(locale, "مخالفات", "strikes")} {row.strikes}</td><td className="num">{sar(row.limit)}</td><td><button type="button" className="text-xs underline" onClick={async () => { try { await api(`/api/v1/admin/bidders/${row.id}/suspend`, { method: "POST", json: { decision: row.status === "SUSPENDED" ? "UNSUSPEND" : "SUSPEND", reason: "Demo action" } }); setNote(""); load(); } catch { setNote(copy(locale, "الإيقاف لدور المدير أو المعتمد فقط.", "Only an admin or approver can suspend a bidder.")); } }}>{row.status === "SUSPENDED" ? copy(locale, "إلغاء الإيقاف", "Unsuspend") : copy(locale, "إيقاف", "Suspend")}</button></td></tr>)}</tbody></table></Card>;
}

function Disputes() {
  const locale = useLocale();
  const [items, setItems] = useState<{ id: string; code: string; status: string; description: string }[]>([]);
  const [error, setError] = useState("");
  const load = () => api<{ items: typeof items }>("/api/v1/admin/disputes").then((data) => setItems(data.items)).catch(() => setError(copy(locale, "النزاعات لدور الامتثال أو المعتمد.", "Disputes are for compliance or the approver.")));
  useEffect(() => { load(); }, []);
  if (error) return <LoadError message={error} />;
  return <Card title={copy(locale, "النزاعات", "Disputes")}>{items.map((row) => <div key={row.id} className="flex justify-between border-t border-line py-2 text-sm"><span>{row.code} · {row.description} · {statusLabel(locale, row.status)}</span>{row.status !== "RESOLVED" && <button type="button" onClick={async () => { await api(`/api/v1/admin/disputes/${row.id}/decision`, { method: "POST", json: { decision: "RESOLVED", reason: "Reviewed" } }); load(); }}>{copy(locale, "إغلاق", "Resolve")}</button>}</div>)}{items.length === 0 && <p className="text-sm text-mute">{copy(locale, "لا نزاعات مفتوحة.", "No open disputes.")}</p>}</Card>;
}

function Audit() {
  const locale = useLocale();
  const [items, setItems] = useState<{ id: string; action: string; hash: string; at: string }[]>([]);
  const [error, setError] = useState("");
  useEffect(() => { api<{ items: typeof items }>("/api/v1/admin/audit-events").then((data) => setItems(data.items)).catch(() => setError(copy(locale, "تعذر تحميل السجل.", "The audit chain could not be loaded."))); }, [locale]);
  if (error) return <LoadError message={error} />;
  return <Card title={copy(locale, "سلسلة التدقيق", "Audit chain")}>{items.map((row) => <div key={row.id} className="border-t border-line py-2 text-xs"><div>{auditLabel(locale, row.action)}</div><div className="num text-mute">{row.hash.slice(0, 16)}</div></div>)}</Card>;
}

function Settings() {
  const locale = useLocale();
  const [data, setData] = useState<{ terms: string; privacy: string; auctionTerms: string; ladder: { from: number; to: number | null; increment: number }[]; premiumBp: number; docFee: Money; vatBp: number; securityRequired: Money; softCloseSeconds: number } | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { api<NonNullable<typeof data>>("/api/v1/admin/settings").then(setData).catch(() => setError(copy(locale, "تعذر تحميل الإعدادات.", "Settings could not be loaded."))); }, [locale]);
  if (error) return <LoadError message={error} />;
  if (!data) return <p>…</p>;
  const rows: [string, string][] = [
    [copy(locale, "شروط المنصة", "Platform terms"), data.terms],
    [copy(locale, "إشعار الخصوصية", "Privacy notice"), data.privacy],
    [copy(locale, "شروط المزاد", "Auction terms"), data.auctionTerms],
    [copy(locale, "عمولة المشتري", "Buyer premium"), `${data.premiumBp / 100}%`],
    [copy(locale, "رسوم التوثيق", "Documentation fee"), `${sar(data.docFee)} SAR`],
    [copy(locale, "ضريبة القيمة المضافة", "VAT"), `${data.vatBp / 100}%`],
    [copy(locale, "ضمان المزايدة", "Bid security"), `${sar(data.securityRequired)} SAR`],
    [copy(locale, "الإغلاق المرن", "Soft close"), `${data.softCloseSeconds} ${copy(locale, "ثانية", "seconds")}`],
  ];
  return (
    <Card title={copy(locale, "الإعدادات السارية", "Effective settings")}>
      <dl className="space-y-2 text-sm">
        {rows.map(([label, value]) => <div key={label} className="flex justify-between gap-4 border-t border-line py-2"><dt className="text-mute">{label}</dt><dd className="num font-medium text-navy">{value}</dd></div>)}
      </dl>
      <h3 className="mb-2 mt-4 text-sm font-semibold text-navy">{copy(locale, "سلّم الزيادة", "Bid ladder")}</h3>
      <ul className="space-y-1 text-sm">
        {data.ladder.map((step) => <li key={`${step.from}-${step.increment}`} className="num">{step.from.toLocaleString("en-US")} – {step.to == null ? copy(locale, "فأعلى", "and above") : step.to.toLocaleString("en-US")} · {copy(locale, "زيادة", "increment")} {step.increment.toLocaleString("en-US")}</li>)}
      </ul>
    </Card>
  );
}

export function ManageDesk() {
  const locale = useLocale();
  const [data, setData] = useState<{ realisedVsList: number; upliftVsBaseline: number; floorplanSaved: Money; sellThroughFinal: number; medianDays: number; biddersPerLot: number; forfeitureRate: number; sold: number; brands: { brand: string; list: Money; baseline: Money; realised: Money }[] } | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { api<typeof data>("/api/v1/admin/reports/kpis").then(setData).catch(() => setError(copy(locale, "نتائج الإدارة لدور الإدارة.", "Management results need the management role."))); }, [locale]);
  return (
    <StaffFrame title={copy(locale, "الإدارة", "Management")} roles={MANAGE_ROLES} items={[["/manage", copy(locale, "النتائج", "Results")], ["/demo", copy(locale, "العرض", "Demo")]]}>
      <div className="mb-3 inline-flex rounded-full bg-demo/10 px-3 py-1 text-xs font-medium text-demo">{copy(locale, "بيانات عرض", "Demo data")}</div>
      {error && <LoadError message={error} />}
      {data && (
        <>
          <h1 className="text-4xl font-semibold text-navy">{(data.upliftVsBaseline * 100).toFixed(1)}%</h1>
          <p className="text-mute">{locale === "ar" ? "ارتفاع السعر المحقق عن خط الخصم المعتاد" : "Realised price above the usual discount baseline"}</p>
          <div className="mt-4 grid gap-3 sm:grid-cols-3">
            <Stat label={locale === "ar" ? "مقابل السعر المعلن" : "Versus list"} value={`${(data.realisedVsList * 100).toFixed(1)}%`} />
            <Stat label={locale === "ar" ? "نسبة البيع" : "Sell-through"} value={`${(data.sellThroughFinal * 100).toFixed(0)}%`} />
            <Stat label={locale === "ar" ? "توفير التمويل" : "Floorplan saved"} value={`${sar(data.floorplanSaved)} SAR`} />
            <Stat label={locale === "ar" ? "أيام المخزون" : "Median days"} value={String(data.medianDays)} />
            <Stat label={locale === "ar" ? "مزايدون لكل سيارة" : "Bidders / lot"} value={data.biddersPerLot.toFixed(1)} />
            <Stat label={locale === "ar" ? "تعثر العربون" : "Forfeiture"} value={`${(data.forfeitureRate * 100).toFixed(1)}%`} />
          </div>
          <div className="mt-6 space-y-3">
            {data.brands.map((brand) => {
              const list = Number(brand.list.amountHalalas);
              const base = Number(brand.baseline.amountHalalas);
              const realised = Number(brand.realised.amountHalalas);
              const width = (value: number) => `${Math.max(8, (value / list) * 100)}%`;
              return (
                <div key={brand.brand} className="rounded-xl border border-line bg-white p-4">
                  <div className="mb-2 font-medium">{locale === "ar" ? ({ Hyundai: "هيونداي", Renault: "رينو", Geely: "جيلي" }[brand.brand] || brand.brand) : brand.brand}</div>
                  <Bar label={copy(locale, "المعلن", "List")} width="100%" tone="bg-navy" />
                  <Bar label={copy(locale, "الأساس", "Baseline")} width={width(base)} tone="bg-amber" />
                  <Bar label={copy(locale, "المحقق", "Realised")} width={width(realised)} tone="bg-signal" />
                </div>
              );
            })}
          </div>
        </>
      )}
    </StaffFrame>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return <div className="rounded-xl border border-line bg-white p-4"><div className="text-xs text-mute">{label}</div><div className="num text-2xl font-semibold text-navy">{value}</div></div>;
}
function Bar({ label, width, tone }: { label: string; width: string; tone: string }) {
  return <div className="mt-1 flex items-center gap-2 text-xs"><span className="w-16 text-mute">{label}</span><span className={`h-3 rounded-full ${tone}`} style={{ width }} /></div>;
}

export function ConsignorDesk() {
  const locale = useLocale();
  const [data, setData] = useState<{ units: number; lots: { code: string; state: string; bidCount: number; currentPrice: Money | null }[]; agreement: { commissionBp: number } | null } | null>(null);
  const [vin, setVin] = useState("ZDNEWUNIT00000001");
  const [note, setNote] = useState("");
  const load = () => api<typeof data>("/api/v1/consignor/dashboard").then(setData).catch(() => setNote(copy(locale, "هذه الشاشة لحساب المُودِع.", "This screen is for the consignor account.")));
  useEffect(() => { load(); }, []);
  return (
    <StaffFrame title={locale === "ar" ? "المُودِع" : "Consignor"} roles={CONSIGNOR_ROLES} items={[["/consignor", locale === "ar" ? "وحداتي" : "My units"]]}>
      <p className="mb-4 text-sm text-mute">{locale === "ar" ? "ترى المزايدات، ولا ترى هوية المزايد." : "You see bids. You never see who is bidding."}</p>
      {data && <p className="mb-3 text-sm">{locale === "ar" ? "الوحدات" : "Units"} {data.units} · {locale === "ar" ? "العمولة" : "Commission"} {data.agreement ? data.agreement.commissionBp / 100 : 0}%</p>}
      <ul className="space-y-2">{data?.lots.map((lot) => <li key={lot.code} className="rounded-xl border border-line bg-white p-3 text-sm">{lot.code} · {lotStateLabel(locale, lot.state)} · {lot.bidCount} {copy(locale, "مزايدة", "bids")} · {sar(lot.currentPrice)}</li>)}</ul>
      <div className="mt-4 rounded-xl border border-line bg-white p-4">
        <h2 className="font-semibold">{locale === "ar" ? "إرسال سيارة" : "Submit a car"}</h2>
        <input className="num mt-2 h-11 w-full rounded-lg border border-line px-3" value={vin} onChange={(e) => setVin(e.target.value)} />
        <button type="button" className="mt-2 h-11 rounded-lg bg-navy px-4 text-white" onClick={async () => {
          try {
            const result = await api<{ status: string; rejectionCodes?: string[] }>("/api/v1/consignor/submissions", { method: "POST", json: { vin, brandEn: "Geely", modelEn: "Cityray", modelYear: 2026, listPriceHalalas: "9000000", floorHalalas: "7500000", odometerKm: 12 } });
            setNote(result.rejectionCodes?.length ? `${statusLabel(locale, result.status)}: ${result.rejectionCodes.join(", ")}` : statusLabel(locale, result.status));
            load();
          } catch {
            setNote(copy(locale, "تعذر إرسال السيارة.", "The car could not be submitted."));
          }
        }}>{locale === "ar" ? "إرسال" : "Submit"}</button>
        <button type="button" className="ms-2 mt-2 h-11 rounded-lg border border-line px-4" onClick={async () => {
          try {
            const result = await api<{ net: Money; status: string }>("/api/v1/consignor/settlements", { method: "POST" });
            setNote(`${statusLabel(locale, result.status)} · ${sar(result.net)}`);
          } catch {
            setNote(copy(locale, "تعذر إعداد مسودة التسوية.", "The settlement draft could not be created."));
          }
        }}>{locale === "ar" ? "مسودة تسوية" : "Draft settlement"}</button>
        {note && <p className="mt-2 text-sm">{note}</p>}
      </div>
    </StaffFrame>
  );
}

export function DemoDesk() {
  const locale = useLocale();
  const [lots, setLots] = useState<{ id: string; code: string }[]>([]);
  const [lotId, setLotId] = useState("");
  const [note, setNote] = useState("");
  useEffect(() => { api<{ items: { id: string; code: string }[] }>("/api/v1/catalogue/lots").then((data) => { setLots(data.items); setLotId(data.items.find((lot) => lot.code === "ZY-DEMO-01")?.id || data.items[0]?.id || ""); }); }, []);
  async function persona(name: string, path: string) {
    const session = await api<{ accessToken: string; refreshToken: string; roles?: string[] }>(`/api/v1/demo/personas/${name}/session`, { method: "POST" });
    saveSession(session);
    window.location.href = href(locale, path);
  }
  async function control(action: () => Promise<unknown>) {
    setNote("");
    try {
      await ensureDemo();
      setNote(JSON.stringify(await action()));
    } catch {
      setNote(copy(locale, "تعذر تنفيذ أمر العرض.", "The demo control failed."));
    }
  }
  return (
    <StaffFrame open title={copy(locale, "العرض", "Demo")} items={[["/demo", copy(locale, "التحكم", "Control")]]}>
      <div className="mb-4 rounded-xl bg-demo px-4 py-3 text-sm text-white">{copy(locale, "وضع العرض · أدوات المقدّم ليست جزءًا من المنتج", "DEMO MODE · Presenter tools are not part of the product")}</div>
      <div className="grid gap-3 md:grid-cols-2">
        <Card title={locale === "ar" ? "تبديل الشخصية" : "Switch persona"}>
          <div className="flex flex-wrap gap-2">
            <button className="rounded-full bg-navy px-3 py-2 text-sm text-white" type="button" onClick={() => persona("sara", "/")}>{copy(locale, "سارة", "Sara")}</button>
            <button className="rounded-full bg-navy px-3 py-2 text-sm text-white" type="button" onClick={() => persona("omar", "/")}>{copy(locale, "عمر", "Omar")}</button>
            <button className="rounded-full bg-navy px-3 py-2 text-sm text-white" type="button" onClick={() => persona("fleet", "/lots/ZY-SEAL-01")}>{copy(locale, "الأسطول", "Fleet")}</button>
            <button className="rounded-full border border-line px-3 py-2 text-sm" type="button" onClick={() => persona("operator", "/ops")}>{copy(locale, "المشغّل", "Operator")}</button>
            <button className="rounded-full border border-line px-3 py-2 text-sm" type="button" onClick={() => persona("pricing", "/ops")}>{copy(locale, "التسعير", "Pricing")}</button>
            <button className="rounded-full border border-line px-3 py-2 text-sm" type="button" onClick={() => persona("approver", "/ops/approvals")}>{copy(locale, "المعتمد", "Approver")}</button>
            <button className="rounded-full border border-line px-3 py-2 text-sm" type="button" onClick={() => persona("fulfilment", "/ops/orders")}>{copy(locale, "التنفيذ", "Fulfilment")}</button>
            <button className="rounded-full border border-line px-3 py-2 text-sm" type="button" onClick={() => persona("consignor", "/consignor")}>{copy(locale, "المُودِع", "Consignor")}</button>
            <button className="rounded-full border border-line px-3 py-2 text-sm" type="button" onClick={() => persona("management", "/manage")}>{copy(locale, "الإدارة", "Management")}</button>
          </div>
        </Card>
        <Card title={locale === "ar" ? "سيناريو العرض" : "Pitch controls"}>
          <select className="h-11 w-full rounded-lg border border-line" value={lotId} onChange={(e) => setLotId(e.target.value)}>{lots.map((lot) => <option key={lot.id} value={lot.id}>{lot.code}</option>)}</select>
          <div className="mt-3 flex flex-wrap gap-2">
            <button type="button" className="rounded-lg border border-line px-3 py-2 text-sm" onClick={() => control(() => api("/api/v1/demo/reset", { method: "POST" }))}>{copy(locale, "إعادة الضبط", "Reset")}</button>
            <button type="button" className="rounded-lg border border-line px-3 py-2 text-sm" onClick={() => control(() => api(`/api/v1/demo/lots/${lotId}/bots`, { method: "POST", json: { count: 4, strategy: "AGGRESSIVE" } }))}>{copy(locale, "٤ روبوتات نشطة", "4 aggressive bots")}</button>
            <button type="button" className="rounded-lg border border-line px-3 py-2 text-sm" onClick={() => control(() => api(`/api/v1/demo/lots/${lotId}/bots`, { method: "POST", json: { count: 1, strategy: "SNIPER" } }))}>{copy(locale, "قناص", "Sniper")}</button>
            <button type="button" className="rounded-lg border border-line px-3 py-2 text-sm" onClick={() => control(() => api(`/api/v1/demo/lots/${lotId}/jump`, { method: "POST", json: { minutesRemaining: 2 } }))}>{copy(locale, "القفز إلى دقيقتين", "Jump to 2 min")}</button>
            <button type="button" className="rounded-lg border border-line px-3 py-2 text-sm" onClick={() => control(() => api("/api/v1/demo/clock", { method: "PUT", json: { factor: 60 } }))}>{copy(locale, "الساعة ×٦٠", "Clock ×60")}</button>
          </div>
          {note && <pre className="mt-3 overflow-auto text-xs">{note}</pre>}
        </Card>
      </div>
    </StaffFrame>
  );
}

async function ensureDemo() {
  if (!loadSession()?.roles?.includes("R-DEMO")) {
    const session = await api<{ accessToken: string; refreshToken: string; roles?: string[] }>("/api/v1/demo/personas/demo/session", { method: "POST" });
    saveSession(session);
  }
}
