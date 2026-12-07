# Phase 1 demo: products, customers and warehouses

**Site:** https://nortek-dev.frappe.cloud (dev only; prod is untouched).
**Time:** about 10 minutes.

## 0. How the data got there (done on dev)
The workbook was uploaded once (Files > + Add File, private), then `nortek_erp.nortek_migration.api.import_workbook` ran with that File's name; `import_status` shows progress. Re-running updates in place. Warehouses come from the 106 Digit bins (read-only).

## 1. Product codes fill themselves in
1. Go to **Item > + Add Item**. Type `S0SW999` as the Item Code, give it any name, pick item group **Stock Color**, and save.
2. Expect the Product Code section to show: Chemistry *Super Durable*, Gloss *5* (min 2, max 8), Surface *Smooth*, Color Family *White*, Match Number *999*, and **Code Follows Pattern** ticked.
3. Change the code to `S0SW23-N` (Rename) or create `PPC-TEST`. The parsed fields stay blank and the box is unticked. Nothing is guessed.
4. Delete the test item afterwards.

## 2. Find products by their parts
1. Open the **Item** list. Use the sidebar or filter bar to filter Chemistry = *Polyester* and Color Family = *Black*.
2. Expect every polyester black code from the workbook. Add the **Gloss** filter to narrow it further.
3. Search `A004` in the list search. The short codes from the workbook are searchable.
4. Open item group **Other**. It lists the 106 codes that don't follow the pattern (CUSTOM, BLENDING FEE, suffix codes like `-N`, and so on). These are for you to re-group or disable.

## 3. Customers
1. Open the **Customer** list. Expect 1,521 customers (1,520 until PR 3 lands), all enabled. The archived ones came over active, as you asked.
2. Open **4-M Precision Stamping, Inc.** Expect the address, the contact Al Morin with phone and email, and the sales rep if one was set.
3. Open a customer that had a bill-to with no city (for example **A & E Powder Coating**). The PO Box line is in the customer's details/notes rather than a half-filled address.
4. Payment terms: open **Payment Terms Template**. Expect Net 15, Net 30, Net 45, Due on Receipt. ACH customers show Net 30; Payment in Advance customers show Due on Receipt.

## 4. Warehouses
1. Open **Warehouse > Tree view**. Expect the Digit areas (Main Warehouse, Back Warehouse, Break Room, Shipping Area, Raw Materials (New Warehouse), and so on) with the 106 Digit bins under them.

## 5. Settings from Phase 0
1. **System Settings:** time zone America/New_York, two-factor login on (authenticator app).
2. **Stock Settings:** default unit Pound.

## Sign-off questions
- Are the item groups right (Stock Color = on the 2026 Stock Price tab, Custom Color = every other patterned code)?
- ACH customers moved to Net 30, Payment in Advance to Due on Receipt (Tom, Dec 7).
- The 85 "Customer - Location" rows are folded into the parent as ship-to addresses (Tom, Dec 7).
