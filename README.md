# Nortek Order Desk (ERPNext)

This repo holds the custom ERPNext app `nortek_erp` and the migration tools for Nortek Powder Coating.
CLAUDE.md has the conventions and DECISIONS.md has the reasoning behind each choice.

## Deploy on Frappe Cloud
1. In the Frappe Cloud dashboard, open the private bench that hosts `nortekpowder.v.frappe.cloud`.
2. Under Apps, choose Add App, then GitHub, and pick `nortek-erp` on branch `main`.
3. Deploy the bench, then install `nortek_erp` on the site (dev site first).
4. Fixtures (roles, custom fields, property setters, print formats) load on install and on every migrate.

## Local development
```bash
bench get-app <repo-url>
bench --site dev.localhost install-app nortek_erp
bench --site dev.localhost run-tests --app nortek_erp
```

## Backups and restore
Frappe Cloud takes automatic backups. A weekly copy also goes to the office NAS. The script and the tested restore steps get added to `tools/backup/` in Phase 0.

## Phases
0 setup, 1 products and customers, 2 sales, 3 inventory and lots, 4 batch tracking, 5 shipping/BOL/tracking/daily summary, 6 migration, 7 cutover.
See the plan doc linked in the project thread.
