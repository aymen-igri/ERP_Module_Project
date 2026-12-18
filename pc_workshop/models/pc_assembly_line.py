from odoo import api, fields, models


class PcAssemblyLine(models.Model):
    _name = "pc.assembly.line"
    _description = "PC Assembly Component Line"

    assembly_id = fields.Many2one(
        "pc.assembly", string="Assembly Order", required=True, ondelete="cascade"
    )
    product_id = fields.Many2one("product.product", string="Component", required=True)
    quantity = fields.Float(default=1.0, required=True)
    unit_price = fields.Float(related="product_id.lst_price", readonly=True)
    serial_number = fields.Char(copy=False)
    subtotal = fields.Float(compute="_compute_subtotal")

    _positive_quantity = models.Constraint(
        "CHECK (quantity > 0 AND quantity < 'Infinity'::double precision)",
        "Enter a finite component quantity greater than zero.",
    )

    @api.depends("quantity", "unit_price")
    def _compute_subtotal(self):
        for line in self:
            line.subtotal = line.quantity * line.unit_price
