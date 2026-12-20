# Ziyada — usage guide

Arabic-first prototype of the new-car bidding marketplace. English is the same app with the language toggle. Nafath, the card gateway, ZATCA, and the dealer system are mocks. Nothing here moves real money or submits a real invoice.

The source is this `ziyada/` folder. The database, invoices, and Python environment stay in `~/.local/share/ziyada` so OneDrive does not sync them. `web/node_modules` and `web/.next` stay beside the app.

## Start

Two terminals. Put both of these on `PATH` first if the commands are not found:

```bash
export PATH="$HOME/.local/bin:$HOME/.local/node/bin:$PATH"
```

API:

```bash
cd backend
export UV_PROJECT_ENVIRONMENT="$HOME/.local/share/ziyada/venv"
uv run uvicorn ziyada.main:app --reload --port 8000
```

Web:

```bash
cd web
npm run dev
```

Open http://localhost:3000/ar

The pitch hosts are https://ziyada-pitch.netlify.app/ar and https://ziyada.onrender.com. The free Render service sleeps when idle and rebuilds the demo database when it wakes, so reset the board if the lots look closed.

The home page, catalogue, and lot page work without an account. Bidding, the wallet, and awards need a buyer session. Operations need a staff session.

## Who you can be

The demo panel at http://localhost:3000/ar/demo switches identity without a password. Each switch is stored in that browser tab, so two tabs can be two buyers at once.

| Who | How |
|---|---|
| Sara, Omar | Demo panel. Each already holds SAR 10,000 security and can bid. |
| Fleet buyer | Phone `+966511110099` on the sign-in page. |
| Fresh buyer | Any other `+9665XXXXXXXX` number. The one-time code is printed on the sign-in page. |
| Staff | http://localhost:3000/ar/staff or the demo panel. |

Staff password for every demo account is `ZiyadaDemo!2026`. Emails are `{role}@demo.ziyada`: `operator`, `pricing`, `approver`, `finance`, `fulfilment`, `compliance`, `management`, `admin`, `demo`, `consignor`.

Staff sign-in also asks for a 30-second code. On the staff page, **Show the demo code** fills it. The same code is at http://localhost:8000/api/v1/auth/demo-totp

National ID rules on the Nafath mock:

- Most IDs approve after about 5 seconds and the account becomes verified.
- An ID ending in `0000` is rejected.
- An ID ending in `9999` times out.
- An ID ending in `1111` is treated as under 18.

## Money on the card page

The gateway is a local page. No card data leaves the machine.

| Card | Result |
|---|---|
| Any number except the two below | Succeeds |
| Ending `0002` | Declined |
| Ending `0119` | Pending for 30 seconds |

Security top-ups return to the wallet. A deposit payment returns to that award.

## The live board

Open lots are Hyundai, Renault, and Geely models. The photographs come from those brands’ Saudi sites, and the credit line on the home page names them. Ziyada’s own mark stays on the product.

After **Reset** on the demo panel, the board is rebuilt from the seed:

| Lot | What it is for | Window after reset |
|---|---|---|
| ZY-DEMO-01 | The pitch car. Hyundai Tucson, minimum SAR 95,000, reserve set | 45 minutes |
| ZY-DEMO-10 | Renault Arkana, closing sooner, for the soft-close demo | 25 minutes |
| ZY-DEMO-04, ZY-DEMO-09 | Scheduled, not open yet | Starts in 3 hours |
| ZY-SEAL-01 | One sealed bid per bidder. Amounts stay hidden until close | 5 hours |
| ZY-DRAFT-01 | Draft the operator and pricing finish together | Not published |

The other open lots run for the rest of the walkthrough. Reset wipes bids, awards, and wallet movements and rebuilds this board. Do that at the start of a pitch. A board left running will close on its own; Reset brings it back.

The reserve amount is visible to **pricing** only. The operator sees “Reserve set” and an empty amount. Public pages never show it.

## Walk the product

**1. Sign in and qualify.** Sign in as a new number, enter the code on the page, then complete Nafath. Add SAR 10,000 from the wallet (pick 10,000 and pay with any card that does not end in 0002). Accept the auction terms on the lot page. The account becomes qualified and the bidding limit is twenty times the security, capped at SAR 1,000,000 for a retail buyer.

**2. Bid with two people.** Tab one: Sara. Tab two: Omar, from the demo panel in that tab. Open ZY-DEMO-01 in both. A manual bid steps up the ladder (SAR 500 between 50,000 and 99,999). A proxy is a ceiling only you can see; the room shows the smallest bid that keeps you ahead. A manual bid more than one and a half times the current price asks you to confirm. In the last two minutes a new high bid adds two minutes, up to a hard ceiling of thirty extra minutes.

**3. Win, pay, or let it lapse.** When a lot closes above reserve, rank 1 is offered the car. The award page shows the photo, the deposit still to pay, and the VAT-inclusive total. Pay the deposit, or decline. The security already posted is applied first; the card covers the rest. The order page then lists the gates (delivery choice, finance, documents). Fulfilment, signed in as `fulfilment@demo.ziyada`, marks a gate done from Operations → Orders. The invoice PDF on the order is a ZATCA-shaped mock. It is not submitted.

**4. Non-payment.** On Operations → Awards, **Force lapse** (it uses the demo control) drops an unpaid offer. Rank 1 who lets the window expire loses the applied security and takes a strike. Rank 2 is offered the same car with the deposit reversed and no strike. The chain stops at rank 3.

**5. Below reserve.** If the high bid misses the reserve, the lot waits for review. On the operations dashboard, **Accept top** asks an approver to take the high bid. Sign in as `approver@demo.ziyada` and approve it under Approvals. The person who asked cannot approve their own request.

**6. Build a lot.** Operations → Inventory, then Builder. The operator creates a draft from a free vehicle. Switch to pricing to set the minimum and the reserve. The operator then checks the publication gate and requests publish. The approver accepts that request. Pricing cannot publish a lot whose reserve they just set.

**7. Consignor.** The demo panel’s consignor button opens the partner desk. Submit the form (a 17-character VIN, odometer of 100 km or less). The list shows stock state and bid count, never the bidder. **Draft settlement** builds a partner statement for completed lane B orders.

**8. Management.** The management persona opens the Monday view: sell-through, price versus list, and the floorplan figure. History is seeded so the page is not empty.

**9. Dispute and withdrawal.** The account page lists awards and orders and can open a dispute. Compliance resolves it under Operations → Disputes. The wallet can withdraw an amount up to SAR 20,000; the mock completes it immediately.

**10. Sealed lot.** ZY-SEAL-01 is for the fleet account. Sign in with `+966511110099`, or use the Fleet button on the demo panel. It accepts one bid per bidder. You may raise your own bid. Nobody sees the number until the lot closes, and there is no proxy and no soft close. A retail account sees the car and cannot bid.

## What is mocked on purpose

Identity approval, card charging, tax submission, email and SMS delivery, the dealer stock system, and corporate multi-unit lots. The bid engine, the fee maths, the reserve separation, the award cascade, and the hash-chained bid log are real inside this process. Bids are stored in SQLite at `~/.local/share/ziyada/ziyada.db`. Invoices land in `~/.local/share/ziyada/invoices`.

Tests:

```bash
cd backend
export PATH="$HOME/.local/bin:$PATH"
export UV_PROJECT_ENVIRONMENT="$HOME/.local/share/ziyada/venv"
uv run pytest -q
```
