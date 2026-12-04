# Project: pc_workshop (Odoo 20 Community custom module)

## Context
University project (ENSA Khouribga, module "ERP et processus métiers").
Fictional company: sells PC components AND offers a PC assembly service.
Selling components uses standard Odoo (Sales, Inventory), already configured.
This module covers ONLY the workshop side: following the assembly of a PC
from order to delivery. Used by staff in the back-office, never by customers.

## Environment
- Odoo 20.0 Community, Windows installer, http://localhost:8069
- Odoo core code: C:\Program Files\Odoo 20.0.20260929\server\odoo\addons
  (read-only reference: check real syntax of Odoo 20 there, do not guess)
- Repo root contains the folder pc_workshop/ (this is the module)
- Module technical name: pc_workshop
- Depends only on Community apps: base, mail, contacts, product, sale_management, stock
- NEVER depend on Enterprise modules

## What to build

### Models
1. pc.assembly (assembly order, inherits mail.thread and mail.activity.mixin)
    - name (sequence, e.g. ASM/0001), partner_id (res.partner, customer),
      technician_id (res.users), date_order, date_start, date_end,
      state, line_ids (One2many to pc.assembly.line),
      sale_order_id (sale.order), notes,
      test_boot_ok, test_stress_ok (booleans), test_temperature (float),
      test_notes, total_cost (computed), assembly_duration (computed, hours)
2. pc.assembly.line (one component per line)
    - assembly_id (Many2one, ondelete cascade), product_id (product.product),
      quantity, unit_price, subtotal (computed), serial_number
3. Extend product.template with: pc_category (selection: cpu, motherboard, ram,
   gpu, psu, case, storage, other), socket, ram_type, tdp (int), psu_wattage (int)

### Workflow (statusbar + buttons)
draft "Reçu" -> assembling "En assemblage" -> testing "Test" -> ready "Prêt"
-> delivered "Livré". Also "Annulé" (cancel) reachable from draft/assembling.
Buttons: Démarrer l'assemblage (sets date_start), Passer au test,
Valider le test, Marquer comme livré (sets date_end or delivery date), Annuler,
Remettre en brouillon.

### Constraints and computed fields
- Computed: total_cost, line subtotal, assembly_duration
- Block "Démarrer" if there is no component line
- Block leaving "En assemblage" if a line has no serial number
- Block "Prêt" unless boot test and stress test are checked
- quantity must be > 0
- Compatibility (bonus): CPU socket must match motherboard socket; RAM type
  must match motherboard ram_type. Raise ValidationError with a clear French message.

### Integration with standard Odoo
- Customer: res.partner. Components: product.product.
- Button "Créer le devis" creates a sale.order with one line per component.

### Views
- Form (statusbar, buttons, notebook for lines and tests, chatter), list, search,
  kanban grouped by state. Menu: Atelier PC > Ordres d'assemblage.
- Use Odoo 20 syntax (check the core addons): <list> not <tree>, direct
  invisible/readonly attributes, no attrs.

### Security
- Groups: Technicien, Responsable atelier (inherits Technicien)
- security/ir.model.access.csv for both models and both groups
- Responsable can delete, Technicien cannot

### Report
- QWeb PDF "Fiche d'assemblage et certificat de test": customer, technician,
  dates, component table with serial numbers, test results, signature area.

### Demo data
- 15 to 20 products (CPU AM5 and LGA1700, motherboards, DDR4/DDR5 RAM, GPUs,
  PSUs, case, SSD), 3 customers, 3 assemblies (one ready, one in progress,
  one that would fail the compatibility check if validated).

## Suggested file layout
pc_workshop/
__init__.py, __manifest__.py
models/ (__init__.py, pc_assembly.py, pc_assembly_line.py, product_template.py)
views/ (pc_assembly_views.xml, product_views.xml, menus.xml)
security/ (security.xml, ir.model.access.csv)
report/ (pc_assembly_report.xml, pc_assembly_templates.xml)
data/ (sequence.xml, demo.xml)

## Rules for the agent
- Work step by step and wait for my confirmation between steps:
  1 models, 2 views and menus, 3 security, 4 workflow and constraints,
  5 sale order integration, 6 report, 7 demo data, 8 README.
- Every file must be listed in __manifest__.py in the right load order
  (security first, then data, views, report).
- Comments and user-facing labels in French; code identifiers in English.
- After each step, tell me exactly how to test it in Odoo.
- Do not invent Odoo 20 syntax: check existing core modules when unsure.
- The module must install cleanly on an empty database.
- Keep it simple: this is a student project, not a production module.

## Not in scope
Customer-facing website, online PC configurator, manufacturing orders,
stock reservation, accounting entries.