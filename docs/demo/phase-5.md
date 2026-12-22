# Phase 5 demo: shipping, BOL, packing slip and Shipped Today

Site: nortek-dev.frappe.cloud. Everything here is on dev only.

## 1. Ship an order
1. Open a submitted sales order with lines still to ship (for example test order **SO2932**).
2. Click **Ship** at the top. A new shipment opens with the lines still to ship.
3. Click **Save**. Each line gets the **oldest lot with stock** and the shelf that holds it. A custom line made by a batch ticket gets that ticket's lot first. If one lot doesn't have enough, the line is split over the next lots.
4. Check the **Lot** and **Boxes** columns. To use another lot, type it in the line and save again: the shelf follows the lot. Change **Boxes** or **Pkg Size** if the count is different.
5. Under **Shipping**: the **BOL #** is the order number plus a count (SO2932-1, then SO2932-2 for the next shipment). **Ship Via** comes from the order. Type **Est. Delivery**, the **Gross Weight** (skids only, default 50) and any **BOL Notes**.
6. Click **Submit** to mark it shipped. Expect the lot's lbs and boxes to go down (check **Inventory**). A past-due customer can't be shipped.

## 2. Print the BOL and packing slip
1. On the shipment, open **Print** at the top and click **BOL**. Expect the workbook's layout: Nortek header, SO #, customer, PO, order date, contact, ship to, ship via, ship date, the lines with lot, boxes, pkg size and lbs, net weight, gross weight, Class 85, NMFC 149980-01, terms, FOB Rome NY, sales rep, notes, CHEMTREC and the warranty text.
2. **Print > Packing Slip** prints the packing slip (no prices).
3. After shipping, a PDF of the BOL is saved on the shipment as **SO2932-1-v1.pdf** (see attachments on the left).

## 3. Edit and redo the BOL after it shipped
1. On the shipped shipment, change **Ship Via**, **Ship Date (on BOL)**, **Est. Delivery**, **Gross Weight**, **BOL Notes**, or a line's **Boxes** or **Pkg Size**. Click **Update**.
2. Click **Print > Save BOL PDF**. Expect **SO2932-1-v2.pdf** next to v1. The shipment's activity at the bottom shows what changed.
3. For a bigger redo (different lots or lbs), click **Cancel** and then **Amend**. The redo keeps the same BOL #.

## 4. Tracking # and freight
1. On a shipped shipment, type the **Tracking #** and **Freight Cost** under Shipping and click **Update**. Both are optional.
2. A UPS or FedEx shipment with no tracking # shows an orange reminder. Nothing blocks it.
3. Freight Cost is what the carrier charges. No markup is added.

## 5. Shipped Today
1. On the Order Desk, click **Shipped Today**. Expect one row per product line shipped today, with SO #, customer, code, lot, lbs, price, ship method, tracking #, BOL # and freight cost (once per shipment). Totals are at the top.
2. Change **From** and **To** to look at other days.
3. Click **Shipping Settings** on the Order Desk. Put the email addresses under **Send To**. Each weekday at 4 PM the day's shipments are emailed there. This needs the admin@nortekpowder.com mail account to be connected first.
