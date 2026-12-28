# Phase 6 demo: order history

Site: nortek-dev.frappe.cloud. Loaded from the Dec 28 workbook (SO2 to SO3128).

## 1. Look up history
1. Order Desk > **Order History**. Filter by **Customer** (e.g. Bull Metal Products, Inc.) or **Product Code**.
2. Expect SO #, date, customer PO, code, lot, lbs, price and total for each line. Lots come from the workbook's Shipments tab.
3. Open an old order, e.g. **SO2**. Expect it **Closed**, ticked **Loaded from Workbook**, with any line notes under **Line Note**.

## 2. Open orders
1. Order Desk > **Order Lines**, **Open** tab. Expect the workbook's open lines (Unfulfilled, Partially Fulfilled, Requested).
2. Open a partly shipped order, e.g. **SO2594**: the line shows 6,000 lb ordered and 1,800 lb already shipped.
3. Click **Ship**: the shipment offers only the 4,200 lb still to ship.

## 3. Old shipments
1. Search **Shipment Log** for a tracking #, lot or SO #.
2. **Shipped Today**: set From/To to an old date, e.g. 12-01-2026, to see that day's shipments from the workbook.

## 4. Numbering
1. New Sales Order: expect "This order will be SO3129 when you save it."
