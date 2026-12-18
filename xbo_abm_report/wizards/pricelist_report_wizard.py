from odoo import api, fields, models
from odoo.exceptions import UserError


class PricelistReportWizard(models.TransientModel):   # Transient = wizard, records are auto-deleted after a while
    _name = 'pricelist.report.wizard'
    _description = 'Pricelist Report Wizard'

    # Pricelist is required, the report always prints items of one pricelist
    pricelist_id = fields.Many2one('product.pricelist', string='Pricelist', required=True)
    # Optional filter: only products of these brands (empty = all brands)
    brand_ids = fields.Many2many('brand.brand', string='Brands')
    # Optional filter: only products of these categories (empty = all categories)
    categ_ids = fields.Many2many('product.category', string='Product Categories', required=True)

    def action_print(self):
        self.ensure_one()   # Make sure we are working on exactly one wizard record
        # Open the PDF report action defined in the XML file, passing this wizard as the document
        return self.env.ref('xbo_abm_report.action_report_pricelist_items').report_action(self)


class ReportPricelistItems(models.AbstractModel):
    # Name must be 'report.' + report_name of the report action
    _name = 'report.xbo_abm_report.report_pricelist_items'
    _description = 'Pricelist Items Report'

    @api.model
    def _get_report_values(self, docids, data=None):
        wiz = self.env['pricelist.report.wizard'].browse(docids)  # The wizard record the user filled in

        # Only the stored field pricelist_id is used in the domain (non-stored fields cannot be searched)
        items = self.env['product.pricelist.item'].search(
            [('pricelist_id', '=', wiz.pricelist_id.id)], order='id')

        # Brand filter (optional): keep a line if any of its products belongs to ANY selected brand
        if wiz.brand_ids:
            items = items.filtered(
                lambda l: wiz.brand_ids & self._get_line_templates(l).mapped('brand_id')
                          or wiz.brand_ids & l.product_id.mapped('brand_id'))

        # Category filter (optional): keep a line if the line itself or any of its products is in ANY selected category
        if wiz.categ_ids:
            items = items.filtered(
                lambda l: l.categ_id in wiz.categ_ids
                          or wiz.categ_ids & self._get_line_templates(l).mapped('categ_id'))

        if not items:
            raise UserError("No pricelist lines found for the selected criteria.")

        return {
            'doc_ids': docids,
            'doc_model': 'pricelist.report.wizard',
            'docs': wiz,
            'groups': self._group_items(items),  # Category -> Brand -> lines
            'company': self.env.company,
        }

    def _group_items(self, items):
        Item = self.env['product.pricelist.item']
        grouped = {}

        for line in items:
            template = self._get_line_templates(line)[:1]
            categ = template.categ_id or line.categ_id
            brand = template.brand_id

            grouped.setdefault(categ, {}).setdefault(brand, Item)
            grouped[categ][brand] |= line

        result = []

        for categ in sorted(grouped, key=lambda c: c.complete_name or ''):
            brands = []
            category_count = 0

            for brand in sorted(grouped[categ], key=lambda b: b.name or ''):
                brand_items = grouped[categ][brand].sorted(
                    lambda l: l.name or ''
                )

                # Product count for this brand
                product_count = sum(
                    len(self._get_line_templates(line))
                    for line in brand_items
                )

                category_count += product_count

                brands.append({
                    'brand': brand,
                    'items': brand_items,
                    'product_count': product_count,
                })

            result.append({
                'categ': categ,
                'brands': brands,
                'product_count': category_count,
            })

        return result

    def _get_line_templates(self, line):
        # Collect every product template related to a pricelist line:
        # the standard template, the template of the variant, and the custom many2many templates
        return line.product_tmpl_id | line.product_id.product_tmpl_id | line.product_tmpl_ids