# Phase 2 demo: sales orders

Site: nortek-dev.frappe.cloud. Everything here is on dev only.

## 1. Order Desk
1. Open **Order Desk** in the sidebar.
2. Expect tiles for Open Lines, Backlog (lbs), Backlog ($), Lines Older Than 14 Days, Past Due Lines, Shipped This Month (lbs) and Open Returns. They read 0 until orders exist (history loads in Phase 6).
3. Click a tile. It opens **Order Lines** on the matching view.

## 2. A new order
1. Click **New Sales Order**. The number shows as SO2931 once saved (then SO2932, ...).
2. Pick a customer that has a Preferred Ship Via. **Ship Via** and the sales rep fill in from the customer.
3. Add a line with a Stock Color code, for example `P9SA4` (Sparkle Silver, $12.00/lb list).
   - Qty 50 lb: price $12.00.
   - Qty 30 lb: price $13.50 (25 lb tier).
   - Qty 10 lb: price $23.00 (5 lb tier).
4. Type the **Requested Ship Date** on the line.
5. The Customer PO is optional. Save and submit.

## 3. A code that doesn't exist yet
1. On a draft order, click **New Product Code** under the items table.
2. Enter `S0SW999` and a description. Expect "Created S0SW999: Super Durable, Smooth, White" and a new line on the order.
3. Open the item: group Custom Color, lbs, lot-tracked, chemistry/gloss/surface/color filled in.

## 4. Past-due accounts
1. Open customer **APC Premium Services**. **Past Due Account** is ticked (from the workbook's Past Due tab).
2. Start a sales order for them. Expect an orange "Past due account" warning; the order can still be saved.
3. A Delivery Note for them can't be submitted ("Do not ship"). Untick Past Due Account to release it.

## 5. Order history
1. On any customer or product, click **Order History**.
2. Filter by customer, product, lot, PO, SO # or dates. Columns: date, SO #, customer, PO, code, description, lot, qty, price, total, shipped, status.

## 6. Order lines
1. Open **Order Lines**. Switch **View** between Open, Past Due, Drafts, Shipped, Cancelled and All.
2. Type in the search box: an SO #, customer, PO, code or lot.

## 7. Returns
1. Open **Returns** (Return Claim). The workbook's 11 claims are there with their RMA numbers.
2. Open RMA-2026-001: Wheel Technologies, S9SB15, lot SD26149D.
3. Create a claim. It gets the next number. Enter a Date Closed: it turns Closed and Days Open stops counting.

## Sign-off questions
- Do the tier prices match how you quote today?
- Any columns missing from Order History or Order Lines?
- Is RMA-2026-004 (Pro Powder Coating) a customer under another name?
