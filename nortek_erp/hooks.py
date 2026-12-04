app_name = "nortek_erp"
app_title = "Nortek ERP"
app_publisher = "Nortek Powder Coating LLC"
app_description = "Nortek Order Desk: thin customizations on ERPNext"
app_email = "info@nortekpowder.com"
app_license = "proprietary"
required_apps = ["erpnext"]

# Customizations ship as fixtures so they live in git, never as hand edits on prod.
# Filled in phase by phase; each entry is filtered to Nortek-owned records only.
fixtures = [
    {"dt": "Role", "filters": [["name", "like", "Nortek%"]]},
    {"dt": "Custom Field", "filters": [["module", "like", "Nortek%"]]},
    {"dt": "Property Setter", "filters": [["module", "like", "Nortek%"]]},
]

after_install = "nortek_erp.setup.defaults.apply"
after_migrate = "nortek_erp.setup.defaults.apply"

# doc_events, scheduler_events and override hooks are added in later phases.
