"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Mark } from "./Mark";
import { href, useLocale } from "./Chrome";
import { api, idem, loadSession, sar, saveSession, type Money } from "@/lib/api";

const OPS = [
  ["", "لوحة"],
  ["inventory", "المخزون"],
  ["builder", "إنشاء مزاد"],
  ["approvals", "الاعتمادات"],
  ["awards", "الترسية"],
  ["orders", "الطلبات"],
  ["bidders", "المزايدون"],
  ["disputes", "النزاعات"],
  ["audit", "السجل"],
  ["settings", "الإعدادات"],
];

export function OpsDesk({ screen }: { screen: string }) {
  const locale = useLocale();
  return (
    <StaffFrame title={locale === "ar" ? "التشغيل" : "Operations"} items={OPS.map(([path, label]) => [path ? `/ops/${path}` : "/ops", locale === "ar" ? label : path || "dashboard"])}>
      {screen === "inventory" ? <Inventory /> : screen === "builder" ? <Builder /> : screen === "approvals" ? <Approvals /> : screen === "awards" ? <Awards /> : screen === "orders" ? <Orders /> : screen === "bidders" ? <Bidders /> : screen === "disputes" ? <Disputes /> : screen === "audit" ? <Audit /> : screen === "settings" ? <Settings /> : <Dashboard />}
    </StaffFrame>
  );
}

function StaffFrame({ title, items, children }: { title: string; items: string[][]; children: React.ReactNode }) {
  const locale = useLocale();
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

function Dashboard() {
  const [data, setData] = useState<{ live: number; closingSoon: number; awards: number; review: number; stuck: string[]; lots: { id: string; code: string; state: string; reserveSet: boolean; currentPrice: Money | null; minimumBid: Money; proxyActive: number; reserve?: Money }[] } | null>(null);
  useEffect(() => { api<typeof data>("/api/v1/admin/dashboard").then(setData); }, []);
  if (!data) return <p>…</p>;
  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-4">
        {[["Live", data.live], ["Closing", data.closingSoon], ["Awards", data.awards], ["Review", data.review]].map(([label, value]) => (
          <div key={String(label)} className="rounded-xl bg-white p-4"><div className="text-xs text-mute">{label}</div><div className="num text-3xl font-semibold text-navy">{value}</div></div>
        ))}
      </div>
      {data.stuck.length > 0 && <p className="rounded-lg bg-alert-tint p-3 text-alert-text">Stuck: {data.stuck.join(", ")}</p>}
      <Card title="Live lots">
        <table className="w-full text-sm">
          <tbody>
            {data.lots.map((lot) => (
              <tr key={lot.code} className="border-t border-line">
                <td className="py-2 font-medium">{lot.code}</td>
                <td>{lot.state}</td>
                <td className="num">{sar(lot.currentPrice || lot.minimumBid)}</td>
                <td>{lot.reserveSet ? "Reserve set" : "No reserve"}</td>
                <td>{lot.reserve ? sar(lot.reserve) : ""}</td>
                <td>proxy {lot.proxyActive}</td>
                <td>{lot.state === "PENDING_REVIEW" && (
                  <button type="button" className="rounded-lg bg-navy px-2 py-1 text-xs text-white" onClick={async () => { await api(`/api/v1/admin/lots/${lot.id}/review`, { method: "POST", json: { decision: "ACCEPT_TOP_BID", reason: "Accept the top bid" } }); }}>Accept top</button>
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
  const [items, setItems] = useState<{ id: string; vin: string; brand: string; model: string; modelYear: number; daysInStock: number; status: string; lane: string }[]>([]);
  useEffect(() => { api<{ items: typeof items }>("/api/v1/admin/vehicles").then((data) => setItems(data.items)); }, []);
  return <Card title="Inventory"><table className="w-full text-sm"><tbody>{items.slice(0, 40).map((row) => <tr key={row.id} className="border-t border-line"><td className="py-1">{row.brand} {row.model} {row.modelYear}</td><td>{row.lane}</td><td>{row.daysInStock}d</td><td>{row.status}</td><td className="num text-xs">{row.vin}</td></tr>)}</tbody></table></Card>;
}

function Builder() {
  const [vehicles, setVehicles] = useState<{ id: string; brand: string; model: string; status: string }[]>([]);
  const [vehicleId, setVehicleId] = useState("");
  const [minimum, setMinimum] = useState("90000");
  const [reserve, setReserve] = useState("100000");
  const [lotId, setLotId] = useState("");
  const [checks, setChecks] = useState<string>("");
  useEffect(() => { api<{ items: typeof vehicles }>("/api/v1/admin/vehicles").then((data) => setVehicles(data.items.filter((row) => row.status === "AVAILABLE" || row.status === "HELD"))); }, []);
  return (
    <Card title="Lot builder and pricing">
      <p className="mb-3 text-sm text-mute">The operator creates the lot. Only the pricing role can set the minimum and the reserve, and the operator&apos;s screen never receives the reserve value.</p>
      <select className="h-11 w-full rounded-lg border border-line px-2" value={vehicleId} onChange={(event) => setVehicleId(event.target.value)}>
        <option value="">Vehicle</option>
        {vehicles.map((row) => <option key={row.id} value={row.id}>{row.brand} {row.model}</option>)}
      </select>
      <button type="button" className="mt-3 h-11 rounded-lg bg-navy px-4 text-white" onClick={async () => {
        const start = new Date(Date.now() + 2 * 3600 * 1000).toISOString();
        const end = new Date(Date.now() + 8 * 3600 * 1000).toISOString();
        const lot = await api<{ id: string; code: string }>("/api/v1/admin/lots", { method: "POST", headers: { "Idempotency-Key": idem() }, json: { vehicleId, format: "TIMED_ASCENDING", audience: "BOTH", startAt: start, endAt: end } });
        setLotId(lot.id);
        setChecks(lot.code);
      }}>Create draft</button>
      {lotId && (
        <div className="mt-4 space-y-2">
          <input className="num h-11 rounded-lg border border-line px-3" value={minimum} onChange={(e) => setMinimum(e.target.value)} />
          <input className="num ms-2 h-11 rounded-lg border border-line px-3" value={reserve} onChange={(e) => setReserve(e.target.value)} />
          <button type="button" className="ms-2 h-11 rounded-lg bg-signal px-4 font-semibold text-navy" onClick={async () => {
            const priced = await api("/api/v1/admin/lots/" + lotId + "/pricing", { method: "PUT", json: { minimumBidHalalas: String(Number(minimum) * 100), reserveHalalas: String(Number(reserve) * 100) } });
            setChecks(JSON.stringify(priced));
          }}>Set price (pricing role)</button>
          <button type="button" className="ms-2 h-11 rounded-lg border border-line px-4" onClick={async () => {
            const gate = await api("/api/v1/admin/lots/" + lotId + "/publication-check");
            setChecks(JSON.stringify(gate));
          }}>Check gate</button>
          <button type="button" className="ms-2 h-11 rounded-lg bg-navy px-4 text-white" onClick={async () => {
            const result = await api("/api/v1/admin/lots/" + lotId + "/publish", { method: "POST", headers: { "Idempotency-Key": idem() } });
            setChecks(JSON.stringify(result));
          }}>Request publish</button>
          <pre className="overflow-auto rounded-lg bg-paper p-3 text-xs">{checks}</pre>
        </div>
      )}
    </Card>
  );
}

function Approvals() {
  const [items, setItems] = useState<{ id: string; type: string; status: string; reason: string }[]>([]);
  const load = () => api<{ items: typeof items }>("/api/v1/admin/approvals").then((data) => setItems(data.items));
  useEffect(() => { load(); }, []);
  return <Card title="Four-eyes">{items.map((row) => <div key={row.id} className="flex items-center justify-between border-t border-line py-2 text-sm"><span>{row.type} · {row.status}</span>{row.status === "PENDING" && <button type="button" className="rounded-lg bg-navy px-3 py-1 text-white" onClick={async () => { await api(`/api/v1/admin/approvals/${row.id}/decide`, { method: "POST", json: { decision: "APPROVE", reason: "Approved in the demo" } }); load(); }}>Approve</button>}</div>)}</Card>;
}

function Awards() {
  const [items, setItems] = useState<{ id: string; lotCode: string; state: string; rank: number; price: Money; deadlineAt: string }[]>([]);
  const load = () => api<{ items: typeof items }>("/api/v1/admin/awards").then((data) => setItems(data.items));
  useEffect(() => { load(); }, []);
  return <Card title="Awards and cascade"><table className="w-full text-sm"><tbody>{items.map((row) => <tr key={row.id} className="border-t border-line"><td>{row.lotCode}</td><td>#{row.rank}</td><td>{row.state}</td><td className="num">{sar(row.price)}</td>{row.state === "OFFERED" && <td><button type="button" className="text-xs underline" onClick={async () => { await ensureDemo(); await api(`/api/v1/demo/awards/${row.id}/force-lapse`, { method: "POST" }); load(); }}>Force lapse</button></td>}</tr>)}</tbody></table></Card>;
}

function Orders() {
  const [items, setItems] = useState<{ id: string; code: string; lotCode: string; status: string; gates: { gate: string; status: string }[] }[]>([]);
  const load = () => api<{ items: typeof items }>("/api/v1/admin/orders").then((data) => setItems(data.items.slice(0, 12)));
  useEffect(() => { load(); }, []);
  return <Card title="Fulfilment gates">{items.map((order) => <div key={order.id} className="border-t border-line py-3"><div className="font-medium">{order.code} · {order.lotCode} · {order.status}</div><div className="mt-2 flex flex-wrap gap-2">{order.gates.map((gate) => <button key={gate.gate} type="button" className="rounded-full border border-line px-2 py-1 text-xs" onClick={async () => { await api(`/api/v1/admin/orders/${order.id}/gates/${gate.gate}`, { method: "POST", json: { status: "DONE", note: "Demo gate" } }); load(); }}>{gate.gate}: {gate.status}</button>)}</div></div>)}</Card>;
}

function Bidders() {
  const [items, setItems] = useState<{ id: string; name: string; status: string; strikes: number; limit: Money }[]>([]);
  const [note, setNote] = useState("");
  const load = () => api<{ items: typeof items }>("/api/v1/admin/bidders").then((data) => setItems(data.items));
  useEffect(() => { load(); }, []);
  return <Card title="Bidders">{note && <p className="mb-2 text-sm text-alert-text">{note}</p>}<table className="w-full text-sm"><tbody>{items.map((row) => <tr key={row.id} className="border-t border-line"><td>{row.name}</td><td>{row.status}</td><td>strikes {row.strikes}</td><td className="num">{sar(row.limit)}</td><td><button type="button" className="text-xs underline" onClick={async () => { try { await api(`/api/v1/admin/bidders/${row.id}/suspend`, { method: "POST", json: { decision: row.status === "SUSPENDED" ? "UNSUSPEND" : "SUSPEND", reason: "Demo action" } }); setNote(""); load(); } catch { setNote("Only an admin or approver can suspend a bidder."); } }}>{row.status === "SUSPENDED" ? "Unsuspend" : "Suspend"}</button></td></tr>)}</tbody></table></Card>;
}

function Disputes() {
  const [items, setItems] = useState<{ id: string; code: string; status: string; description: string }[]>([]);
  const load = () => api<{ items: typeof items }>("/api/v1/admin/disputes").then((data) => setItems(data.items));
  useEffect(() => { load(); }, []);
  return <Card title="Disputes">{items.map((row) => <div key={row.id} className="flex justify-between border-t border-line py-2 text-sm"><span>{row.code} · {row.description}</span>{row.status !== "RESOLVED" && <button type="button" onClick={async () => { await api(`/api/v1/admin/disputes/${row.id}/decision`, { method: "POST", json: { decision: "RESOLVED", reason: "Reviewed" } }); load(); }}>Resolve</button>}</div>)}{items.length === 0 && <p className="text-sm text-mute">No open disputes.</p>}</Card>;
}

function Audit() {
  const [items, setItems] = useState<{ id: string; action: string; hash: string; at: string }[]>([]);
  useEffect(() => { api<{ items: typeof items }>("/api/v1/admin/audit-events").then((data) => setItems(data.items)); }, []);
  return <Card title="Audit chain">{items.map((row) => <div key={row.id} className="border-t border-line py-2 text-xs"><div>{row.action}</div><div className="num text-mute">{row.hash.slice(0, 16)}</div></div>)}</Card>;
}

function Settings() {
  const [data, setData] = useState<Record<string, unknown> | null>(null);
  useEffect(() => { api<Record<string, unknown>>("/api/v1/admin/settings").then(setData); }, []);
  return <Card title="Effective settings"><pre className="overflow-auto text-xs">{JSON.stringify(data, null, 2)}</pre></Card>;
}

export function ManageDesk() {
  const locale = useLocale();
  const [data, setData] = useState<{ realisedVsList: number; upliftVsBaseline: number; floorplanSaved: Money; sellThroughFinal: number; medianDays: number; biddersPerLot: number; forfeitureRate: number; sold: number; brands: { brand: string; list: Money; baseline: Money; realised: Money }[] } | null>(null);
  useEffect(() => { api<typeof data>("/api/v1/admin/reports/kpis").then(setData); }, []);
  return (
    <StaffFrame title={locale === "ar" ? "الإدارة" : "Management"} items={[["/manage", locale === "ar" ? "النتائج" : "Results"], ["/demo", "Demo"]]}>
      <div className="mb-3 inline-flex rounded-full bg-demo/10 px-3 py-1 text-xs font-medium text-demo">Demo data</div>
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
                  <div className="mb-2 font-medium">{brand.brand}</div>
                  <Bar label="List" width="100%" tone="bg-navy" />
                  <Bar label="Baseline" width={width(base)} tone="bg-amber" />
                  <Bar label="Realised" width={width(realised)} tone="bg-signal" />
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
  const load = () => api<typeof data>("/api/v1/consignor/dashboard").then(setData);
  useEffect(() => { load(); }, []);
  return (
    <StaffFrame title={locale === "ar" ? "المُودِع" : "Consignor"} items={[["/consignor", locale === "ar" ? "وحداتي" : "My units"]]}>
      <p className="mb-4 text-sm text-mute">{locale === "ar" ? "ترى المزايدات، ولا ترى هوية المزايد." : "You see bids. You never see who is bidding."}</p>
      {data && <p className="mb-3 text-sm">{locale === "ar" ? "الوحدات" : "Units"} {data.units} · {locale === "ar" ? "العمولة" : "Commission"} {data.agreement ? data.agreement.commissionBp / 100 : 0}%</p>}
      <ul className="space-y-2">{data?.lots.map((lot) => <li key={lot.code} className="rounded-xl border border-line bg-white p-3 text-sm">{lot.code} · {lot.state} · {lot.bidCount} bids · {sar(lot.currentPrice)}</li>)}</ul>
      <div className="mt-4 rounded-xl border border-line bg-white p-4">
        <h2 className="font-semibold">{locale === "ar" ? "إرسال سيارة" : "Submit a car"}</h2>
        <input className="num mt-2 h-11 w-full rounded-lg border border-line px-3" value={vin} onChange={(e) => setVin(e.target.value)} />
        <button type="button" className="mt-2 h-11 rounded-lg bg-navy px-4 text-white" onClick={async () => {
          const result = await api<{ status: string; rejectionCodes?: string[] }>("/api/v1/consignor/submissions", { method: "POST", json: { vin, brandEn: "Geely", modelEn: "Cityray", modelYear: 2026, listPriceHalalas: "9000000", floorHalalas: "7500000", odometerKm: 12 } });
          setNote(result.rejectionCodes?.length ? `${result.status}: ${result.rejectionCodes.join(", ")}` : result.status);
          load();
        }}>{locale === "ar" ? "إرسال" : "Submit"}</button>
        <button type="button" className="ms-2 mt-2 h-11 rounded-lg border border-line px-4" onClick={async () => {
          const result = await api<{ net: Money; status: string }>("/api/v1/consignor/settlements", { method: "POST" });
          setNote(`${result.status} · ${sar(result.net)}`);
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
  return (
    <StaffFrame title="Demo" items={[["/demo", "Control"]]}>
      <div className="mb-4 rounded-xl bg-demo px-4 py-3 text-sm text-white">DEMO MODE · {locale === "ar" ? "أدوات المقدّم ليست جزءًا من المنتج" : "Presenter tools are not part of the product"}</div>
      <div className="grid gap-3 md:grid-cols-2">
        <Card title={locale === "ar" ? "تبديل الشخصية" : "Switch persona"}>
          <div className="flex flex-wrap gap-2">
            <button className="rounded-full bg-navy px-3 py-2 text-sm text-white" type="button" onClick={() => persona("sara", "/")}>Sara</button>
            <button className="rounded-full bg-navy px-3 py-2 text-sm text-white" type="button" onClick={() => persona("omar", "/")}>Omar</button>
            <button className="rounded-full border border-line px-3 py-2 text-sm" type="button" onClick={() => persona("operator", "/ops")}>Operator</button>
            <button className="rounded-full border border-line px-3 py-2 text-sm" type="button" onClick={() => persona("pricing", "/ops")}>Pricing</button>
            <button className="rounded-full border border-line px-3 py-2 text-sm" type="button" onClick={() => persona("approver", "/ops/approvals")}>Approver</button>
            <button className="rounded-full border border-line px-3 py-2 text-sm" type="button" onClick={() => persona("fulfilment", "/ops/orders")}>Fulfilment</button>
            <button className="rounded-full border border-line px-3 py-2 text-sm" type="button" onClick={() => persona("consignor", "/consignor")}>Consignor</button>
            <button className="rounded-full border border-line px-3 py-2 text-sm" type="button" onClick={() => persona("management", "/manage")}>Management</button>
          </div>
        </Card>
        <Card title={locale === "ar" ? "سيناريو العرض" : "Pitch controls"}>
          <select className="h-11 w-full rounded-lg border border-line" value={lotId} onChange={(e) => setLotId(e.target.value)}>{lots.map((lot) => <option key={lot.id} value={lot.id}>{lot.code}</option>)}</select>
          <div className="mt-3 flex flex-wrap gap-2">
            <button type="button" className="rounded-lg border border-line px-3 py-2 text-sm" onClick={async () => { await ensureDemo(); const result = await api("/api/v1/demo/reset", { method: "POST" }); setNote(JSON.stringify(result)); }}>Reset</button>
            <button type="button" className="rounded-lg border border-line px-3 py-2 text-sm" onClick={async () => { await ensureDemo(); setNote(JSON.stringify(await api(`/api/v1/demo/lots/${lotId}/bots`, { method: "POST", json: { count: 4, strategy: "AGGRESSIVE" } }))); }}>4 aggressive bots</button>
            <button type="button" className="rounded-lg border border-line px-3 py-2 text-sm" onClick={async () => { await ensureDemo(); setNote(JSON.stringify(await api(`/api/v1/demo/lots/${lotId}/bots`, { method: "POST", json: { count: 1, strategy: "SNIPER" } }))); }}>Sniper</button>
            <button type="button" className="rounded-lg border border-line px-3 py-2 text-sm" onClick={async () => { await ensureDemo(); setNote(JSON.stringify(await api(`/api/v1/demo/lots/${lotId}/jump`, { method: "POST", json: { minutesRemaining: 2 } }))); }}>Jump to 2 min</button>
            <button type="button" className="rounded-lg border border-line px-3 py-2 text-sm" onClick={async () => { await ensureDemo(); setNote(JSON.stringify(await api("/api/v1/demo/clock", { method: "PUT", json: { factor: 60 } }))); }}>Clock ×60</button>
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
