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
            if not vals.get("name"):
                if not vals.get("name") or vals["name"] == "New":
                    number = self.env["ir.sequence"].next_by_code("pc.assembly")
                if not number:
                    raise UserError(
                        self.env._("Configure the PC assembly sequence before creating an order.")
                    )
                vals["name"] = number
        return super().create(vals_list)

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