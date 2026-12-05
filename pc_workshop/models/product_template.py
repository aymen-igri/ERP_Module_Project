from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    pc_category = fields.Selection(
        [
            ("cpu", "CPU"),
            ("motherboard", "Motherboard"),
            ("ram", "RAM"),
            ("gpu", "GPU"),
            ("psu", "Power Supply"),
            ("case", "Case"),
            ("storage", "Storage"),
            ("other", "Other"),
        ],
        string="PC Category",
    )
    socket = fields.Char(string="CPU Socket")
    ram_type = fields.Selection([("ddr4", "DDR4"), ("ddr5", "DDR5")])
    form_factor = fields.Selection(
        [("atx", "ATX"), ("micro_atx", "Micro-ATX"), ("mini_itx", "Mini-ITX")]
    )
    tdp = fields.Integer(string="TDP (W)")
    psu_wattage = fields.Integer(string="PSU Wattage (W)")