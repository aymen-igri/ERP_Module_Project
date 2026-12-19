from decimal import Decimal
from math import ceil, isfinite

from odoo import Command, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import float_round


class PcAssembly(models.Model):
    _name = "pc.assembly"
    _description = "PC Assembly Order"
    _inherit = ["mail.thread", "mail.activity.mixin"]

    name = fields.Char(string="Assembly Number", required=True, readonly=True, copy=False, default="New")
    partner_id = fields.Many2one("res.partner", string="Customer", required=True)
    technician_id = fields.Many2one("res.users", string="Technician")

    date_order = fields.Datetime(string="Order Date", default=fields.Datetime.now)
    date_start = fields.Datetime(string="Start Date", copy=False)
    date_end = fields.Datetime(string="Delivery Date", copy=False)

    state = fields.Selection(
        [
            ("draft", "Received"),
            ("assembling", "Assembling"),
            ("testing", "Testing"),
            ("ready", "Ready"),
            ("delivered", "Delivered"),
            ("cancelled", "Cancelled"),
        ],
        default="draft",
        required=True,
        copy=False,
        tracking=True,
    )

    line_ids = fields.One2many(
        "pc.assembly.line", "assembly_id", string="Components"
    )
    sale_order_id = fields.Many2one(
        "sale.order", string="Quotation", readonly=True, copy=False,
        ondelete="restrict",
    )

    notes = fields.Text()
    test_boot_ok = fields.Boolean(string="Boot Test Passed", copy=False)
    test_stress_ok = fields.Boolean(string="Stress Test Passed", copy=False)
    test_temperature = fields.Float(string="Test Temperature (°C)", copy=False)
    test_notes = fields.Text(copy=False)

    total_cost = fields.Float(string="Component Total", compute="_compute_total_cost")
    assembly_duration = fields.Float(
        string="Assembly Duration (Hours)",
        compute="_compute_assembly_duration",
        store=True,
    )

    total_tdp = fields.Float(string="Total TDP (W)", compute="_compute_compatibility")
    recommended_psu_wattage = fields.Integer(
        string="Recommended PSU (W)", compute="_compute_compatibility"
    )
    compatibility_message = fields.Text(compute="_compute_compatibility")
    can_print_certificate = fields.Boolean(compute="_compute_can_print_certificate")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.setdefault("sale_order_id", False):
                raise ValidationError(self.env._("Use Create Quotation to link a quotation."))
            if vals.setdefault("state", "draft") != "draft":
                raise UserError(self.env._("Create the assembly in Received status first."))
            if not vals.get("name") or vals["name"] == "New":
                number = self.env["ir.sequence"].next_by_code("pc.assembly")
                if not number:
                    raise UserError(
                        self.env._("Configure the PC assembly sequence before creating an order.")
                    )
                vals["name"] = number
        return super().create(vals_list)

    def write(self, vals):
        if "sale_order_id" in vals:
            raise ValidationError(self.env._("Use Create Quotation to link a quotation."))
        if "partner_id" in vals:
            self._lock_quotation_fields()
            if any(
                assembly.sale_order_id and assembly.partner_id.id != vals["partner_id"]
                for assembly in self
            ):
                raise ValidationError(
                    self.env._("You cannot change the customer after creating the quotation.")
                )

        if "state" not in vals:
            return super().write(vals)

        target_state = vals["state"]
        changed = self.filtered(lambda assembly: assembly.state != target_state)
        if not changed:
            return super().write(vals)

        allowed_transitions = {
            "draft": {"assembling", "cancelled"},
            "assembling": {"testing", "cancelled"},
            "testing": {"ready"},
            "ready": {"delivered"},
            "delivered": set(),
            "cancelled": {"draft"},
        }
        for assembly in changed:
            if target_state not in allowed_transitions[assembly.state]:
                raise UserError(
                    self.env._("Use the next available workflow action for %s.", assembly.display_name)
                )

        leaving_assembly = changed.filtered(lambda assembly: assembly.state == "assembling")
        updated_vals = dict(vals)
        if target_state == "assembling":
            updated_vals["date_start"] = fields.Datetime.now()
        elif target_state == "delivered":
            updated_vals["date_end"] = fields.Datetime.now()
        elif target_state == "draft":
            updated_vals.update(
                date_start=False, date_end=False, test_boot_ok=False,
                test_stress_ok=False, test_temperature=0.0, test_notes=False,
            )

        # Validate the resulting lines and tests, including edits in this same write.
        with self.env.cr.savepoint():
            result = super(PcAssembly, changed).write(updated_vals)
            leaving_assembly._check_serial_numbers()
            changed._check_workflow_transition(target_state)
            unchanged = self - changed
            if unchanged:
                super(PcAssembly, unchanged).write(vals)
        return result

    def _check_serial_numbers(self):
        for assembly in self:
            missing = assembly.line_ids.filtered(lambda line: not (line.serial_number or "").strip())
            if missing:
                products = ", ".join(missing.mapped("product_id.display_name"))
                raise UserError(self.env._("Enter serial numbers for these components: %s.", products))

    def _check_workflow_transition(self, target_state):
        for assembly in self:
            if target_state == "assembling" and not assembly.line_ids:
                raise UserError(self.env._("Add at least one component before starting assembly."))
            if target_state == "assembling":
                _, _, issues = assembly._evaluate_compatibility(require_parts=True)
                if issues:
                    raise ValidationError("\n".join(issues))
            if target_state == "ready" and not (assembly.test_boot_ok and assembly.test_stress_ok):
                raise UserError(self.env._("Mark both the boot test and the stress test as passed before validating."))

    def action_start_assembly(self):
        self.write({"state": "assembling"})

    def action_move_to_testing(self):
        self.write({"state": "testing"})

    def action_validate_tests(self):
        self.write({"state": "ready"})

    def action_mark_delivered(self):
        self.write({"state": "delivered"})

    def action_cancel(self):
        self.write({"state": "cancelled"})

    def action_reset_to_draft(self):
        self.write({"state": "draft"})

    def _lock_quotation_fields(self):
        self.check_access("write")
        if self.try_lock_for_update(allow_referencing=True) != self:
            raise UserError(
                self.env._("This assembly is being updated. Reload it and try again.")
            )
        self.invalidate_recordset(["partner_id", "sale_order_id"])

    def action_create_quotation(self):
        self.ensure_one()
        self._lock_quotation_fields()
        if self.sale_order_id:
            raise UserError(
                self.env._("A quotation already exists. Open it with the Quotation button.")
            )
        if not self.line_ids:
            raise UserError(self.env._("Add at least one component before creating a quotation."))

        precision = self.env["decimal.precision"].precision_get("Product Unit")
        for line in self.line_ids:
            if line.quantity != float_round(line.quantity, precision_digits=precision):
                raise ValidationError(
                    self.env._(
                        "Adjust the quantity for %s to at most %s decimal places before quoting.",
                        line.product_id.display_name, precision,
                    )
                )

        with self.env.cr.savepoint():
            order = self.env["sale.order"].create({
                "partner_id": self.partner_id.id,
                "user_id": self.env.uid,
                "origin": self.name,
                "state": "draft",
            })
            order.write({
                "order_line": [
                    Command.create({
                        "product_id": line.product_id.id,
                        "product_uom_id": line.product_id.uom_id.id,
                        "product_uom_qty": line.quantity,
                        "price_unit": line.product_id.currency_id._convert(
                            line.unit_price,
                            order.currency_id,
                            order.company_id,
                            order.date_order.date(),
                            round=False,
                        ),
                        "discount": 0.0,
                    })
                    for line in self.line_ids
                ],
            })
            # Only this action sets the link; the parent write still checks access.
            super().write({"sale_order_id": order.id})
            return self.action_open_quotation()

    def action_open_quotation(self):
        self.ensure_one()
        self.check_access("read")
        order = self.sale_order_id
        if not order:
            raise UserError(self.env._("Create a quotation before opening it."))
        order.check_access("read")
        return {
            "type": "ir.actions.act_window",
            "name": self.env._("Quotation"),
            "res_model": "sale.order",
            "res_id": order.id,
            "view_mode": "form",
            "target": "current",
        }

    @api.depends("state", "test_boot_ok", "test_stress_ok")
    def _compute_can_print_certificate(self):
        for assembly in self:
            assembly.can_print_certificate = (
                assembly.state in ("ready", "delivered")
                and assembly.test_boot_ok
                and assembly.test_stress_ok
            )

    def action_print_assembly_sheet(self):
        self.ensure_one()
        self.check_access("read")
        if not self.can_print_certificate:
            raise UserError(
                self.env._(
                    "Print the certificate from a Ready or Delivered order "
                    "with both tests marked as passed."
                )
            )
        return self.env.ref("pc_workshop.action_report_pc_assembly").report_action(self)

    @api.depends("line_ids.subtotal")
    def _compute_total_cost(self):
        for assembly in self:
            assembly.total_cost = sum(assembly.line_ids.mapped("subtotal"))

    @api.depends("date_start", "date_end")
    def _compute_assembly_duration(self):
        for assembly in self:
            if assembly.date_start and assembly.date_end:
                elapsed = assembly.date_end - assembly.date_start
                assembly.assembly_duration = elapsed.total_seconds() / 3600
            else:
                assembly.assembly_duration = 0.0

    @api.depends(
        "line_ids.quantity",
        "line_ids.product_id",
        "line_ids.product_id.display_name",
        "line_ids.product_id.product_tmpl_id.pc_category",
        "line_ids.product_id.product_tmpl_id.socket",
        "line_ids.product_id.product_tmpl_id.ram_type",
        "line_ids.product_id.product_tmpl_id.form_factor",
        "line_ids.product_id.product_tmpl_id.tdp",
        "line_ids.product_id.product_tmpl_id.psu_wattage",
    )
    def _compute_compatibility(self):
        for assembly in self:
            total_tdp, recommended_watts, issues = assembly._evaluate_compatibility()
            assembly.total_tdp = total_tdp
            assembly.recommended_psu_wattage = recommended_watts
            assembly.compatibility_message = "\n".join(issues)

    def _evaluate_compatibility(self, require_parts=False):
        self.ensure_one()
        translate = self.env._
        parts = {
            category: []
            for category in ("cpu", "motherboard", "ram", "psu", "case")
        }
        issues = []
        total_tdp = Decimal(0)

        for line in self.line_ids:
            product = line.product_id
            if not product:
                continue

            quantity = line.quantity
            template = product.product_tmpl_id
            name = product.display_name
            if not isfinite(quantity) or quantity <= 0:
                issues.append(translate("Enter a finite quantity greater than zero for %s.", name))
                continue

            units = Decimal(str(quantity))
            if template.tdp < 0:
                issues.append(translate("Set a non-negative TDP for %s.", name))
            elif template.pc_category in ("cpu", "gpu") and template.tdp == 0:
                issues.append(translate("Set a TDP greater than zero for %s.", name))
            else:
                total_tdp += template.tdp * units

            if template.pc_category in parts:
                parts[template.pc_category].append((name, template, units))

        required = {
            "cpu": translate("CPU"),
            "motherboard": translate("Motherboard"),
            "ram": translate("RAM"),
            "psu": translate("Power Supply"),
        }
        for category, label in required.items():
            selected = parts[category]
            units = sum(quantity for _, _, quantity in selected)
            if require_parts and units < 1:
                issues.append(translate("Add at least one unit of this component: %s.", label))
            if category in ("cpu", "motherboard") and units > 1:
                names = ", ".join(name for name, _, _ in selected)
                issues.append(
                    translate("Keep at most one unit of %s. Check: %s.", label, names)
                )

        form_factor_size = {"mini_itx": 1, "micro_atx": 2, "atx": 3}
        for board_name, board, _ in parts["motherboard"]:
            for cpu_name, cpu, _ in parts["cpu"]:
                cpu_socket = (cpu.socket or "").strip().casefold()
                board_socket = (board.socket or "").strip().casefold()
                if not cpu_socket or not board_socket:
                    issues.append(
                        translate("Set the CPU socket on both %s and %s.", cpu_name, board_name)
                    )
                elif cpu_socket != board_socket:
                    issues.append(
                        translate(
                            "Choose matching sockets: %s uses %s, but %s uses %s.",
                            cpu_name, cpu.socket, board_name, board.socket,
                        )
                    )

            for ram_name, ram, _ in parts["ram"]:
                if not ram.ram_type or not board.ram_type:
                    issues.append(
                        translate("Set the RAM type on both %s and %s.", ram_name, board_name)
                    )
                elif ram.ram_type != board.ram_type:
                    issues.append(
                        translate(
                            "Choose matching RAM: %s uses %s, but %s requires %s.",
                            ram_name, ram.ram_type.upper(),
                            board_name, board.ram_type.upper(),
                        )
                    )

            for case_name, case, _ in parts["case"]:
                if not board.form_factor or not case.form_factor:
                    issues.append(
                        translate("Set the form factor on both %s and %s.", board_name, case_name)
                    )
                elif form_factor_size[board.form_factor] > form_factor_size[case.form_factor]:
                    issues.append(
                        translate("Choose a larger case: %s does not fit in %s.", board_name, case_name)
                    )

        if not isfinite(float(total_tdp)):
            issues.append(
                translate("Reduce component quantities: the total TDP is too large to calculate.")
            )
            return 0.0, 0, issues

        recommended_watts = ceil(total_tdp * Decimal("1.3"))
        for psu_name, psu, _ in parts["psu"]:
            if psu.psu_wattage <= 0:
                issues.append(translate("Set a positive wattage for %s.", psu_name))
            elif psu.psu_wattage < recommended_watts:
                issues.append(
                    translate(
                        "Replace %s (%s W) with a power supply rated for at least %s W.",
                        psu_name, psu.psu_wattage, recommended_watts,
                    )
                )

        return float(total_tdp), recommended_watts, issues
