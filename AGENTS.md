# Project: pc_workshop (Odoo 20 Community custom module)

## Context
University project (ENSA Khouribga, module "ERP et processus métiers").
Fictional company: sells PC components AND offers a PC assembly service.
Selling components uses standard Odoo (Sales, Inventory), already configured.
This module covers ONLY the workshop side: following the assembly of a PC
from order to delivery. Used by staff in the back-office, never by customers.
No customer-facing website, no online PC configurator.

## Environment
- Odoo 20.0 Community, Windows installer, http://localhost:8069
- Odoo core code: C:\Program Files\Odoo 20.0.20260929\server\odoo\addons
  (read-only reference: check the real Odoo 20 syntax there, do not guess)
- The repo root contains the folder pc_workshop/ (this is the module)
- Module technical name: pc_workshop
- Depends only on Community apps: base, mail, contacts, product, sale_management, stock
- NEVER depend on Enterprise modules

## Main flow
Assembly first: Customer -> Assembly -> Create quotation.
- The assembly stores its OWN customer (partner_id), because the quotation
  does not exist yet when the assembly is created.
- The button "Créer le devis" creates a sale.order whose partner_id is copied
  from the assembly, and stores it in sale_order_id.
- Once sale_order_id is set, partner_id must not be changed (raise an error).

## What to build

### Models
1. pc.assembly (assembly order, inherits mail.thread and mail.activity.mixin)
    - name (sequence, e.g. ASM/0001)
    - partner_id (Many2one res.partner, required, the customer)
    - technician_id (Many2one res.users)
    - date_order, date_start, date_end
    - state (see workflow)
    - line_ids (One2many pc.assembly.line)
    - sale_order_id (Many2one sale.order, readonly, copy=False)
    - notes
    - test_boot_ok, test_stress_ok (booleans), test_temperature (float), test_notes
    - total_cost (computed), assembly_duration (computed, hours)
    - total_tdp, recommended_psu_wattage, compatibility_message (computed, see Compatibility)
2. pc.assembly.line (one component per line)
    - assembly_id (Many2one, required, ondelete cascade)
    - product_id (Many2one product.product, required)
    - quantity, unit_price, subtotal (computed), serial_number
3. Extend product.template (technical fields, shown on the product form):
    - pc_category (selection: cpu, motherboard, ram, gpu, psu, case, storage, other)
    - socket (char), ram_type (selection: ddr4, ddr5)
    - form_factor (selection: atx, micro_atx, mini_itx)
    - tdp (int, watts), psu_wattage (int, watts)

### Workflow (statusbar + buttons)
draft "Reçu" -> assembling "En assemblage" -> testing "Test" -> ready "Prêt"
-> delivered "Livré". Also "Annulé" (cancel), reachable from draft and assembling.
Buttons:
- Démarrer l'assemblage (draft -> assembling, sets date_start)
- Passer au test (assembling -> testing)
- Valider le test (testing -> ready)
- Marquer comme livré (ready -> delivered, sets date_end)
- Annuler (from draft or assembling)
- Remettre en brouillon (from cancelled)
- Créer le devis (creates the sale.order, see Integration)

### Constraints and computed fields
- Computed: total_cost, line subtotal, assembly_duration
- Block "Démarrer" if there is no component line
- Block leaving "En assemblage" if a line has no serial number
- Block "Prêt" unless test_boot_ok and test_stress_ok are checked
- quantity must be > 0
- Every error message is in English and says what to fix

### Compatibility (checked on the assembly, back-office only)
Fields on product.template, by category:
- cpu: socket, tdp
- motherboard: socket, ram_type, form_factor
- ram: ram_type
- gpu: tdp
- psu: psu_wattage
- case: form_factor (= the largest motherboard size it supports)
- storage, other: none

Computed fields on pc.assembly:
- total_tdp: sum of tdp of all lines (times quantity)
- recommended_psu_wattage: total_tdp * 1.3, rounded up
- compatibility_message: text listing every problem found (empty if all OK)

Rules (each one raises ValidationError in English, naming the parts):
1. CPU socket == motherboard socket
2. RAM ram_type == motherboard ram_type
3. PSU psu_wattage >= recommended_psu_wattage
4. Motherboard form factor fits the case (only if both are present)
5. At most one CPU and one motherboard per assembly

When the checks run:
- Show compatibility_message live on the form (warning banner).
- Block the button "Démarrer l'assemblage" if any rule fails.
- A rule is skipped if the needed part is missing (e.g. no PSU yet), but
  "Démarrer l'assemblage" requires at least one CPU, one motherboard,
  one RAM and one PSU.
- To read a field from a line, go through the template:
  line.product_id.product_tmpl_id.socket

### Integration with standard Odoo
- Customer: res.partner. Components: product.product (technical fields on
  product.template). Quotation: sale.order.
- Button "Créer le devis" creates a sale.order with partner_id from the
  assembly and one order line per component (product, quantity, price),
  stores it in sale_order_id, then opens it. It can only be used once per assembly.
- Add a smart button on the assembly form to open the linked quotation.

### Views
- Form: statusbar, header buttons, warning banner for compatibility_message,
  notebook (components, tests, notes), chatter.
- List, search (by customer, technician, state), kanban grouped by state.
- Menu: Atelier PC > Ordres d'assemblage.
- Use Odoo 20 syntax (check the core addons when unsure): <list> not <tree>,
  direct invisible/readonly attributes, no attrs.
- Add the technical fields to the product form (a "PC" tab or group).

### Security
- Groups: Technicien, Responsable atelier (implies Technicien)
- security/ir.model.access.csv for both models and both groups
- Responsable can delete, Technicien cannot

### Report
- QWeb PDF "Fiche d'assemblage et certificat de test": customer, technician,
  dates, component table with serial numbers, test results, signature area.
- Print button on the assembly form.

### Demo data
- 15 to 20 products with technical fields (CPUs on AM5 and LGA1700, motherboards,
  DDR4 and DDR5 RAM, GPUs, PSUs, a case, an SSD), 3 customers, 3 assemblies:
  one ready, one in progress, one that fails rule 1 or 3 to show the error.

## Suggested file layout
    pc_workshop/
      __init__.py, __manifest__.py
      models/    __init__.py, pc_assembly.py, pc_assembly_line.py, product_template.py
      views/     pc_assembly_views.xml, product_views.xml, menus.xml
      security/  security.xml, ir.model.access.csv
      report/    pc_assembly_report.xml, pc_assembly_templates.xml
      data/      sequence.xml, demo.xml

## Rules for the agent
- Work step by step and wait for my confirmation between steps:
  1 models, 2 views and menus, 3 security, 4 workflow and constraints,
  5 compatibility rules, 6 quotation integration, 7 report, 8 demo data, 9 README.
- Every file must be listed in __manifest__.py in the right load order
  (security first, then data, views, report). Demo files go under 'demo'.
- Comments and user-facing labels in English; code identifiers in English.
- After each step, tell me exactly how to test it in Odoo.
- Do not invent Odoo 20 syntax: check existing core modules when unsure.
- The module must install cleanly on an empty database.
- Keep it simple: this is a student project, not a production module.

## Not in scope
Customer-facing website, online PC configurator, manufacturing orders,
stock reservation, accounting entries.