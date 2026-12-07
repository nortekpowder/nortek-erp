# CLAUDE.md: Nortek Order Desk on ERPNext

These are the project conventions for any future session. Read DECISIONS.md before you change direction.

## What this is
This repo replaces Nortek Powder Coating's old Digit (Sutton) ERP and its Excel sales order workbook with ERPNext v16 on Frappe Cloud (site `nortekpowder.v.frappe.cloud`).
The work is standard ERPNext configuration plus one thin custom Frappe app, `nortek_erp`. Accounting and invoicing stay in QuickBooks Online.

## Hard rules
- Never modify Frappe or ERPNext core. All changes go in `nortek_erp`.
- Every customization ships as code or fixtures in git. Never hand-edit Customize Form on prod.
- Secrets live in `.env` (gitignored) and never go in git, fixtures or logs.
- Nortek formulas are trade secrets. Don't ask for them, infer them or import them. The project doesn't track BOM components, and none get pulled from Digit.
- Treat Digit and the Excel workbook as read-only sources. Never write to Digit. Never modify, lock or restyle the workbook.
- Never run migration or data scripts against prod without Tom's explicit go-ahead in the thread. Scripts must refuse a prod target unless they get `--i-have-toms-go-ahead` and the site name typed twice.
- Work one phase at a time. Each phase ends with tests passing, a click-through demo script, and a stop for Tom's sign-off.

## Layout
- `nortek_erp/`: the Frappe app. Each concern is a module (`modules.txt`):
  - `nortek_product`: product code parsing (chemistry, gloss, surface, color, match number) and quick item creation.
  - `nortek_selling`: required customer PO and PO PDF, order history shortcut, credit holds.
  - `nortek_stock`: committed-to-orders report, BarTender label data export.
  - `nortek_production`: Batch Ticket (department start/stop and weight). Not ERPNext Work Orders, because those need a BOM.
  - `nortek_shipping`: tracking-number rule, BOL print format and versions, Shipped Today report.
  - `nortek_migration`: Shipment Log doctype and `digit_id` fields used by the migration.
- `tools/migration/`: scripts that run outside the app (Digit GraphQL extract, workbook import, reconciliation). They're idempotent and keyed on Digit IDs and SO numbers.
- `tools/backup/`: weekly download of the Frappe Cloud backup into Nortek's SharePoint/OneDrive, plus restore steps.

## Conventions
- Units are pounds everywhere; the UOM is named `lbs` (Tom, Dec 7). Item code = product code (e.g. `S0SW23`). No item variants.
- Lot (Batch) numbers keep the existing format: `SD` + YY + day of year + letter, e.g. `SD26106D`.
- Historical orders are imported as submitted and Closed, with no Delivery Notes, so they never touch stock or the ledger.
- Tests: `bench --site <dev-site> run-tests --app nortek_erp`. Every module gets tests for its doctypes and hooks.
- Commit style: short imperative subject. Each phase merges to `main` by PR.

## Product code rule
Positions: chemistry, gloss, surface, color, then the match sequence number. Example: `S0SW23` = super durable, 5 ± 3 gloss, smooth, white, 23rd white matched.
- Chemistry: S super durable, P polyester, H hybrid, E epoxy, Q Q-series, U urethane.
- Gloss: 0 = 5 ± 3, 2 = 25 ± 5, 6 = 65 ± 5, 9 = 95+. The other digits are assumed to follow digit × 10 + 5 ± 5, but this isn't confirmed by Tom yet.
- Surface: S smooth, T fine texture, R river texture, V vein texture, X multicolor, W wrinkle, M metallic.
- Color: A silver/aluminum, B black, C clear, D copper/bronze, G green, H bronze, K gray, O orange, P pink/purple, R red, T tan, U blue, W white, Y yellow.
- Legacy codes: chemistry `M` was a typo; color `BU` = old blue (now `U`); color `KA` = old gray/silver (now `K` or `A`). Tom (Dec 4): keep these codes as they are and enabled.
- Codes that don't match (suffixes like `-N`, customer codes like `PPC-…`, service codes like `CUSTOM`) load with the parsed fields left blank. Never guess.
