# PC Assembly Workshop

An Odoo 20 Community add-on for tracking PC assembly orders from intake
to delivery. Built for the ERP et processus métiers course at ENSA Khouribga.

Staff record a customer and the parts already chosen for the build. The workshop
checks compatibility, tracks assembly and testing, and can generate a Sales
quotation and a test certificate. It does not choose parts for customers or
manage stock reservations, manufacturing, or accounting.

## Install on Odoo 20 Community

1. Add the repository root (the folder containing `pc_workshop/`) to
   `addons_path` in your Odoo configuration.
2. Restart Odoo. On this project's Windows setup, the service is
   `odoo-server-20.0`.
3. In Odoo, enable developer mode, open **Apps**, and click
   **Update Apps List** if the module isn't listed.
4. Find and install **PC Assembly Workshop**. If it's already installed and
   you pulled new changes, restart Odoo first, then click **Upgrade**.

## Assign staff permissions

As Administrator, go to **Settings → Users & Companies → Users**. Open an
internal user, then go to **Access Rights → Services → PC Workshop**:

| Role | Permissions |
|---|---|
| Technician | View, create, and edit assembly orders and component lines. Cannot delete saved orders or lines. |
| Workshop Manager | Same access as Technician, plus deletion of saved orders and lines. |

To create a quotation, the user also needs standard **Sales** access, such as
**User: Own Documents Only**. A workshop role by itself doesn't grant Sales access.

## Run an assembly

1. In **Sales → Products → Products**, open a component and fill in its
   **PC Specs**. For a minimal test build, use an AM5 CPU with a positive TDP,
   an AM5 motherboard that supports DDR5, DDR5 RAM, and an adequately rated PSU.
2. Open **PC Workshop → Assembly Orders → New**. Pick a customer and add the
   components. The component prices come from the product catalog.
3. Save the order. To create a quote, click **Create Quotation**. Odoo copies
   the customer, products, quantities, and prices into a draft quote.
   **Quotation** reopens it. Once linked, the assembly's customer is locked.
   Sending or confirming the quote is not required for this walkthrough.
4. Click **Start Assembly**. Odoo blocks incomplete or incompatible builds.
   Add a serial number to every component line, then click **Move to Testing**.
5. Record the boot and stress test results. When both have passed, click
   **Validate Tests**. On the **Ready** order, click **Print Assembly Sheet**.
6. Click **Mark as Delivered** when the PC is handed over. You can still
   reprint the certificate, now with the delivery date.

## Try the demo data

Create a separate database with **Demo Data** checked, then install
**PC Assembly Workshop** and assign a workshop role. This keeps your
existing database unchanged.

- In **Products**, search for `DEMO-PC-` to find the 16 sample components.
- In **Assembly Orders**, look for customers whose names begin with
  **Demo Customer**. The orders themselves use normal `ASM/` numbers.

| Sample order | Expected result |
|---|---|
| Ready Build | Print the certificate and check the serial numbers, passed tests, and sample temperature of 68 °C. |
| Build in Progress | **Move to Testing** refuses until every component line has a serial number. |
| Incompatible Build | The draft shows an AM5/LGA1700 socket mismatch and **Start Assembly** refuses. |

## Project files

- [`pc_workshop/`](pc_workshop/) — Odoo add-on source
- [`docs/pc-workshop-process.drawio`](docs/pc-workshop-process.drawio) — editable business process diagram

The add-on is licensed under LGPL-3.
