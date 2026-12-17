# Phase 4 demo: batch tickets and the production board

Site: nortek-dev.frappe.cloud. Everything here is on dev only.

## 1. Start a batch ticket
1. Open **Order Desk** and click **New Batch Ticket**.
2. Pick a product, for example `P9SB34`. Type **Planned lbs** (say 500), a **Due Date**, and tick **Rush** if it is one.
3. Optional: under **Orders**, add the sales order(s) this batch is for. Leave it empty for a stock batch.
4. Leave **Lot Number** empty for now, or type it in if the lot program has given you one. Nothing fills it in for you.
5. Save. The ticket gets a BT-26-#### number and sits in **Planned**.

## 2. Run the steps
1. Click **Start Mixing**. Enter who worked it. The starting weight fills in from Planned lbs; change it if needed.
2. Click **Stop Mixing**. Enter the finish weight and any notes. The step's hours are worked out.
3. Click **Start QC**. The starting weight is the Mixing finish weight. Stop it with the finish weight and pick **Pass** or **Fail**.
4. Under **QC**, click **Attach** on **QC Sheet** and upload the scanned written sheet (additions and adjustments). It is stored privately and nothing reads it.
5. Do the same for **Extruding** and **Grinding**. Each row in **Steps** shows start, stop, worked by, starting weight, finish weight, hours and notes.
6. **Days Since Mixing** counts from the day Mixing started.

## 3. Complete
1. After Grinding is stopped, click **Complete and put into stock**.
2. Type the **Lot Number** from the lot program and pick the **Shelf Location**.
3. Expect the ticket to show **Complete**, **Finished lbs** = the Grinding finish weight, and a link to the stock entry.
4. Open **Lots** and find the lot: it has the finished lbs at that shelf location, at $0. **Committed to Orders** includes it.
5. Try completing with a lot number that another product already has: expect an error.

## 4. Production board
1. Click **Production Board** on the Order Desk.
2. Expect columns Planned, Mixing, QC, Extruding, Grinding, Complete. Each card shows product, lot, rush, due date, days since mixing and planned lbs.
3. Dragging a card to another column is refused: open the ticket and use the buttons, so no step gets skipped.
4. The Order Desk tiles **Batches in Production**, **Rush Batches** and **Overdue Batches** count the open tickets.

## 5. Custom orders waiting on a batch
1. Open **Order Lines** and pick the view **Needs Batch Ticket**.
2. Open Custom Color lines with no lot show in orange: "No lot yet", and "No batch ticket" until a ticket lists the order.
3. Make a batch ticket for that product and add the order under **Orders**. The line shows the ticket and its step, still orange.
4. Type the lot number on the ticket. The line turns normal, shows the lot, and drops off the Needs Batch Ticket view.

A QC Fail doesn't block completing a batch.

## 6. Send an order to production
1. Start a **New Sales Order**. The blue note says which number it will get (e.g. SO2931).
2. Add a custom color line and a stock color line, save.
3. Click **Send to Production** under the items table. The custom line is ticked; untick or tick lines as needed.
4. Click **Make batch tickets**. Each line now shows its **Batch Ticket**, and the ticket is in **Planned** with no lot.
5. Click Send to Production again: lines that already have a ticket aren't offered.

## Questions for sign-off
- Anything else on the ticket or the board cards?
