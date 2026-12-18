from odoo import api, fields, models
from odoo.exceptions import UserError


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
        "sale.order", string="Quotation", readonly=True, copy=False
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

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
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
