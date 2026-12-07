from odoo import api, fields, models
from odoo.exceptions import UserError


class PricelistReportWizard(models.TransientModel):   # Transient = wizard, records are auto-deleted after a while
    _name = 'pricelist.report.wizard'
    _description = 'Pricelist Report Wizard'

    # Pricelist is required, the report always prints items of one pricelist
    pricelist_id = fields.Many2one('product.pricelist', string='Pricelist', required=True)
    # Optional filter: only products of this brand
    brand_id = fields.Many2one('brand.brand', string='Brand')
    # Optional filter: only products of this category
    categ_id = fields.Many2one('product.category', string='Product Category')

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
        wiz = self.env['pricelist.report.wizard'].browse(docids)   # The wizard record the user filled in

        # Only the stored field pricelist_id is used in the domain (non-stored fields cannot be searched)
        items = self.env['product.pricelist.item'].search(
            [('pricelist_id', '=', wiz.pricelist_id.id)], order='id')

        # Brand filter (optional), done in Python on the fetched lines
        if wiz.brand_id:
            # Keep a line if any product linked to it belongs to the selected brand
            items = items.filtered(
                lambda l: wiz.brand_id in self._get_line_templates(l).mapped('brand_id')
                or wiz.brand_id in l.product_id.mapped('brand_id'))

        # Category filter (optional), done in Python on the fetched lines
        if wiz.categ_id:
            # Keep a line if the line itself is for this category, or any linked product is in it
            items = items.filtered(
                lambda l: l.categ_id == wiz.categ_id
                or wiz.categ_id in self._get_line_templates(l).mapped('categ_id'))

        if not items:
            raise UserError("No pricelist lines found for the selected criteria.")

        return {
            'doc_ids': docids,
            'doc_model': 'pricelist.report.wizard',
            'docs': wiz,          # Available in the template as docs
            'items': items,       # Filtered pricelist lines
            'company': self.env.company,
        }

    def _get_line_templates(self, line):
        # Collect every product template related to a pricelist line:
        # the standard template, the template of the variant, and the custom many2many templates
        return line.product_tmpl_id | line.product_id.product_tmpl_id | line.product_tmpl_ids