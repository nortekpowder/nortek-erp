# Decisions log

Newest first. Each entry gives the date, the decision, why, and who decided it.

## 2026-12-04
- **Backups: Frappe Cloud automatic backups plus a weekly copy to SharePoint/OneDrive** (Tom; replaces the office NAS idea, since there's no NAS). Plan: a small script on an office PC, run weekly by Task Scheduler, downloads the latest Frappe Cloud backup into the OneDrive-synced SharePoint folder.
- **Outgoing mail via admin@nortekpowder.com** (Tom). Assumed Microsoft 365 SMTP (smtp.office365.com:587); Tom enters the password himself.
- **Two-factor login for all users via authenticator app** (Tom). The site is on the open internet. Enforced in code on the Desk User and System Manager roles.
- **Site defaults in code** (Claude): New York time zone, US date format, Pound as stock UOM, perpetual inventory off. The dev site's wizard had set Adak time zone, Nos and perpetual inventory on.
- **Platform: ERPNext v16 on Frappe Cloud** (Tom). Tom moved off the earlier Odoo options. v16 is the current stable line (v16.50, Oct 2026), and ERPNext is fully open source with no Enterprise split.
- **One Frappe app, `nortek_erp`, with a module per concern** (Claude, in the plan). This follows Frappe convention. Separate apps would multiply deploy steps on Frappe Cloud for no gain.
- **Repo in Tom's personal GitHub account** (Tom).
- **Everyone sees pricing** (Tom). No pricing roles or permission-level work. Roles still separate edit rights; maintenance is read-only.
- **No card fee, invoicing or sales tax in ERPNext** (Tom). QuickBooks handles them. A minimal chart of accounts is loaded only because ERPNext requires one, and perpetual inventory is off.
- **No BOM components; Batch Ticket instead of Work Orders** (Tom: no components. Claude: Batch Ticket). ERPNext Work Orders require a BOM, and fake BOMs across 2,000+ codes would be clutter. The Batch Ticket tracks department start/stop and weight, and completing it receives the lot.
- **Historical orders submitted and Closed, shipments in a Shipment Log doctype** (Claude, in the plan). Importing past Delivery Notes would drain stock and post ledger entries.
- **Migration sources: Digit plus the workbook** (Claude, from the workbook contents). Digit stopped being used around late Nov 2026. The workbook holds orders entered after that (SO2586 onward), the 2026 shipment log with tracking, and current lot inventory. Orders are matched across the two by SO number.
- **No WorldShip integration for now** (Tom). They use WorldShip but don't import into it. Tracking is entered by hand.
- **Box labels stay in BarTender** (Tom). ERPNext provides a data export for BarTender to read.
- **Archived Digit customers come over as active; no quotes; Digit price lists aren't migrated** (Tom).
- **Phase 1 feedback, Dec 7** (Tom):
  - Item list shows Item Code first, then Item Name.
  - The UOM is called "lbs" (renamed from ERPNext's "Pound").
  - "Payment in Advance" and "ACH" aren't payment terms of their own (see the Dec 7 sign-off below for where those customers go).
  - Payment terms are managed in the UI. The import only seeds templates on an empty site and never recreates one that was deleted.
  - Digit's loose locations (FLOOR, LAB, Production, and so on) sit under Main Warehouse, not a separate "Other Locations" group.
- **"Customer - Location" rows fold into the parent customer** (Tom, Dec 7). Each of the 85 rows becomes an extra ship-to address on the parent, titled with the location part of the name (for example "Utica"). The location's contacts and notes move to the parent; its bill-to, payment terms and sales rep are dropped. No customer is created for it, and the import deletes location customers left by earlier loads (one with transactions is kept and reported). History orders placed under a location row go under the parent, shipping to that address (`report["location_map"]`).
- **Companies with divisions (Tom, Dec 7):** Mid-West Innovators, Inc. has divisions (Husky Products, Coating Concepts, Garison Coatings, Pike MFG, Summit MFG). Each division stays its own customer, in the customer group "Mid-West Innovators", and a parent customer "Mid-West Innovators, Inc." is added with the shared bill-to, terms and rep. A contact listed on several divisions is one contact linked to all of them. "Mid-West Innovators" in order history means the parent. Configured in `CUSTOMER_FAMILIES` in `workbook.py`. Aluminox Manufacturing and Armstrong World Industries are single customers with several ship-tos, on hold for now.
- **Payment terms (Tom, Dec 7):** ACH customers get Net 30 and Payment in Advance customers get Due on Receipt. Neither is a template.

## Phase 2: sales orders (Tom, Dec 8)
- Customer PO number and PO PDF are optional (some orders have no PO).
- New orders continue the workbook numbering: SO2931, SO2932, ... (`setup/selling.py`; the counter never moves backwards).
- Ship via and sales rep live on the customer and fill in when an order is started. The requested ship date is typed on each line.
- Past-due accounts (Customer → Past Due Account, loaded from the workbook's Past Due tab): a warning on new sales orders, and Delivery Notes can't be submitted until the flag is cleared. Returns are exempt.
- New product codes are typed in from the order ("New Product Code" on the items table) and go into the item catalog: patterned codes become lot-tracked Custom Color items with the code fields filled in; other codes go to Other, not stocked.
- Order History report, opened from a customer or a product: date, SO #, customer, PO, code, description, lot, qty, price, total, shipped, status.
- Prices: the Stock Price tab's 50 lb per-lb price is the `Standard Selling` list price. Pricing Rules on Stock Color add +$1.50/lb for 25–43.999 lb and +$11/lb under 25 lb (the workbook's adders and breaks). Custom Color prices are typed on the order. After the first load, rules are edited in the UI.
- Returns: `Return Claim` replaces the workbook's Returns tab. Claims keep their RMA numbers; a claim closes when Date Closed is entered.
- Order Desk workspace (inspired by Tom's own ERP, not copied): tiles for open lines, backlog lbs and $, lines older than 14 days, past-due lines, lbs shipped this month and open returns, plus shortcuts. The Order Lines report is the line-level orders screen: a View filter (Open, Past Due, Drafts, Shipped, Cancelled, All) works like tabs, and one search box matches SO #, customer, PO, code or lot. Built in `setup/workspace.py` and rebuilt on every migrate.

## No sales tax on orders (Tom, Dec 10)
"Remove everything tax related from the sales orders", for sales orders and delivery notes (Tom picked both).
`setup/selling.py` hides the tax fields, taxes table, tax totals and tax breakup on both forms and their lines,
and turns off every Sales Taxes and Charges Template (ERPNext's US setup had made "US ST 6%" the default).
Any tax is handled in QuickBooks.
## Phase 3: inventory and lots (Tom, Dec 10)
- The Inventory tab's lots load as opening stock on the day of the load, at $0 cost (QuickBooks does the accounting).
  Each lot keeps its lot number, box size, full boxes and partial lb. Code: `nortek_stock/opening.py`.
- Product types (Stock / Blanket / Custom Stock / Delete When Empty) are dropped completely: they came from an old
  audit project. The `nortek_product_type` field is removed.
- Locations: a lot goes in the first bin its Location names. Near-misses are mapped in `LOCATION_ALIASES`, places
  that aren't Digit bins become new bins (`NEW_BINS`), and anything else goes to UNASSIGNED. The workbook text is
  kept in the lot's notes whenever it wasn't exactly one bin.
- Lot numbers are unique in ERPNext. When two products share one, the second product's lot gets "-<code>" added
  (7 lots on Dec 10). Lots at 0 lb are skipped.
- "Reserved For" is only a note on the lot: no hold.
- Oldest lot first: Stock Settings picks FIFO, and each lot is dated from its lot number (SD + YY + day of year).
- A lot that reaches 0 lb is flagged Empty. The Empty Lots report asks to delete it, which turns the lot off
  (lots with history can't be removed outright).
- Committed to Orders shows lb on hand, lb on open orders and lb available per product. Order Lines shows
  In Stock / Out of Stock / Shipped like the workbook's Availability column.
- No BarTender export for now.

## Phase 4: batch tickets and the production board (Tom, Dec 15)
- One `Batch Ticket` per batch, for one product code. It can list the sales orders it's for, or none (made for stock).
  Not an ERPNext Work Order, since those need a BOM and formulas never go in the ERP.
- Lot numbers are assigned in Nortek's lot program, outside the ERP. They are typed in by hand (uppercased, one
  ticket per lot) and never generated.
- Steps run in order: Planned → Mixing → QC → Extruding → Grinding → Complete. Start Step / Stop Step record the start
  and stop time, who worked it, notes, and the starting and finish weight of each step. A new step's starting weight
  defaults to the last step's finish weight. Status only moves through these buttons; dragging a card on the board
  is refused so no step is skipped.
- QC: Pass/Fail, notes, and a scanned QC sheet uploaded as a private attachment. Nothing reads or parses the sheet
  (formula rule). A QC Fail does not block completing the batch (Tom, Dec 17).
- Complete needs the lot number, a shelf location and the Grinding finish weight. It creates the lot if needed
  (dated the mixing day) and receives the finished lb into that shelf location at $0 with a Material Receipt.
- Production Board: a Kanban board on status with a column per step; cards show product, lot, rush, due date,
  days since mixing and planned lbs. Days since mixing is refreshed daily. Order Desk tiles: batches in production,
  rush batches, overdue batches.
- No history from the Order Tracker: production starts fresh.
- Custom orders without a lot (Tom, Dec 17): an open Custom Color order line with no lot yet shows orange in Order
  Lines ("No lot yet" / "No batch ticket"). It clears automatically once a batch ticket for that product lists the order
  and has its lot number typed in. Order Lines has a "Needs Batch Ticket" view of these lines.

## Inventory like the STOCK sheet (Tom, Dec 17)
- Product Code columns in the Nortek reports show the code only; the description is in its own column.
- Inventory report: one row per lot and shelf, in the STOCK tab's order: Code, Description, Lot No, Qty Stock,
  Box Size, Full Box, Partial, Shelf Location, Customer (the lot's "Reserved For" note), Notes.
- Box counts live on the lot and move with the stock (`nortek_stock/boxes.py`): whole boxes come off Full Box, the
  rest off Partial, opening a box when Partial runs short. Shelf moves don't change them. If the counts stop adding
  up to the lbs on hand they're rebuilt from the lbs. They can also be edited by hand on the lot.
- Completing a batch ticket asks the box size (default 50) and sets the lot's boxes from the finished lbs.
- `refresh_inventory(file_name)` sets every lot to match the STOCK tab of an uploaded inventory file: lbs per shelf
  (Stock Reconciliation at $0) and box counts. Lots not in the file go to 0, except lots made by batch tickets.
- The prod guard now checks Frappe Cloud's internal site name too (erpnext-ekc-hlx.v.frappe.cloud).

## Send order lines to production (Tom, Dec 17)
- Sales order numbers keep the SO series (SO2931 next); a new, unsaved order shows which number it will get.
- "Send to Production" is under the order's items table and works per line: a dialog lists the lines without a batch
  ticket (custom colors, or the lines ticked in the table, are pre-selected). Each picked line gets its own Planned
  batch ticket: same product, planned lbs = line qty, due date = line's requested ship date, linked to the order
  line. The lot stays blank until someone types it and starts Mixing.
- A line is never sent twice (the line keeps its Batch Ticket). The same color can have several batches at once.
  Deleting a ticket frees the line.

## Phase 5: Shipping (Tom, Dec 22)
- A shipment is an ERPNext Delivery Note. A submitted sales order has a **Ship** button that starts one with the
  lines still to ship. Past-due customers stay blocked (Phase 2).
- Lots: when a shipment is saved, each line without a lot gets the oldest lot with stock (by lot date), and a custom
  line gets its batch ticket's lot first. A line bigger than one lot is split over the next lots; anything over
  what's on hand stays on a line with no lot. The lot and shelf can be changed before submitting; a lot typed in by
  hand moves the line to the shelf that holds it. Boxes come off the lot on submit (Phase 3 box tracking).
- BOL: one per shipment, numbered like the workbook (`SO2932-1`, `SO2932-2`, ...; a redo/amend keeps its number).
  Print format "Nortek BOL" follows the workbook's BOL tab (Class 85, NMFC 149980-01, FOB Rome NY, CHEMTREC and
  warranty text). Ship via, BOL ship date, est. delivery, gross weight (default 50, skids only), notes and each line's
  box count and package size can be edited after shipping (Update). A PDF of the BOL is saved on the shipment when it
  ships (`SO2932-1-v1.pdf`) and again with "Save BOL PDF" after an edit (`-v2`, ...); the shipment's own version
  history records every field change.
- Packing slip: print format "Nortek Packing Slip", one per shipment, no prices.
- Tracking # and freight cost are typed by hand, optional, and editable after shipping. Freight is the carrier's
  cost only; the shipping team marks it up (the workbook's 1.2 markup is not applied).
- Shipped Today: report like the Shipments tab (one row per product line; freight once per shipment), defaulting to
  today. Emailed each weekday at 4 PM New York time to the addresses in Nortek Shipping Settings. Sending needs the
  outgoing mail account (admin@nortekpowder.com) to be set up.

## Phase 6: order history from the workbook (Tom, Dec 28)
- Tom sent the Dec 28 workbook and picked "load these orders into the ERP". `import_order_history(file_name)`
  loads it in the background (prod needs the site name typed twice); `history_status` reports progress.
- Every order keeps its workbook number. Orders whose lines are all Fulfilled or Cancelled are loaded submitted and
  Closed. Orders with an Unfulfilled, Partially Fulfilled or Requested line stay open; each line's shipped lbs (the
  workbook's Shipped column) are counted on the line, so Ship only offers what's left. Fulfilled lines count as fully
  shipped. Cancelled lines of an open order and zero-lb lines are left out and reported. No Delivery Notes: history
  never touches stock (CLAUDE.md). Line notes go in Line Note; orders are flagged "Loaded from Workbook".
- Customers match by exact name, then letter case, then the customer families and the folded "Customer - Location"
  rows (those orders ship to the location's address). Anything else is reported with the closest customers and left
  out until Tom confirms a match (`history.CUSTOMER_MATCHES` or the `matches` argument). Never guessed.
- The Shipments tab becomes Shipment Log records (lot, tracking #, BOL #, freight cost and billed, notes), linked to
  the order line with the same SO and product. Order History shows their lots; Shipped Today shows them for past dates.
- Re-running with a newer file adds new orders, updates shipped lbs, and closes orders that finished. An order number
  that already exists as a real ERP order is never touched (a cancelled one is renamed <SO>-CANCELLED so the
  workbook order can load). The SO counter moves up to the highest number loaded.
