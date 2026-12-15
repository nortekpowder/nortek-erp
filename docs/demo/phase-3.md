# Phase 3 demo: inventory and lots

Site: nortek-dev.frappe.cloud. Everything here is on dev only.

## 1. Lots on hand
1. Open **Order Desk**. The **Inventory (lbs)** tile should read 171,943.1 (the Inventory tab total in the workbook copy on dev: 171,943.15).
2. Click **Lots**. Every lot from the Inventory tab is there by lot number (550 lots; lots at 0 lb skipped; 7 rows with no usable location sit in the UNASSIGNED shelf location).
3. Open lot **SD26068A** (P9SA4 Sparkle Silver): box size 50, 9 full boxes, 48.4 lb partial, 498.4 lb in bin B3-4.
4. Open lot **SD25024L**: its workbook location was "B3-4/R6 FLOOR", so it sits at shelf location B3-4 and the notes keep the full text.
5. Lots whose workbook "Reserved For" had a name show it in **Lot Notes** (e.g. "Reserved For: GUNDERLIN").
6. Shared lot numbers: SD26309E is P3RB91, and P3SB34's lot is **SD26309E-P3SB34**.

## 2. Committed to Orders
1. Click **Committed to Orders**. Per product: lb on hand, lb on open orders, lb available, number of lots.
2. Tick **Only short** to see products where open orders need more than is on hand.

## 3. A new order
1. Create and submit a sales order for 100 lb of P9SA4. No tax appears anywhere on the order.
2. Committed to Orders: P9SA4's On Open Orders goes up by 100 and Available drops.
3. **Order Lines**: the line shows **In Stock** (green). Change the qty to more than is on hand: **Out of Stock** (red).

## 4. Oldest lot first
1. Make a Delivery Note from that order. The lot picked for P9SA4 is the oldest lot with stock (SD25024L before SD26068A).

## 5. Empty lots
1. Ship a whole lot (e.g. all 25.8 lb of SD25024L). The **Empty Lots** tile goes to 1.
2. Open **Empty Lots** and click **Delete these empty lots**. The lot leaves the lot lists; its history stays.

## Sign-off questions
- Do the shelf locations look right for the lots with two locations?
- Anything else you need on Committed to Orders?
