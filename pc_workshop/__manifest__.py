{
    "name": "PC Assembly Workshop",
    "version": "1.0",
    "summary": "Track PC assembly orders in the workshop",
    "depends": ["base", "mail", "contacts", "product", "sale_management", "stock"],
    "data": [
        "security/security.xml",
        "security/ir.access.csv",
        "data/sequence.xml",
        "views/pc_assembly_views.xml",
        "views/product_views.xml",
        "views/menus.xml",
        "report/pc_assembly_templates.xml",
        "report/pc_assembly_report.xml",
    ],
    "demo": [
        "data/product.product-demo.csv",
        "data/res.partner-demo.csv",
        "data/demo.xml",
    ],
    "installable": True,
    "application": True,
    "license": "LGPL-3",
}
