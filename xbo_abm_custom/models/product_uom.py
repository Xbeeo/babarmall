# -*- coding: utf-8 -*-

from odoo import fields, models, api, _
from odoo.exceptions import ValidationError

class ProductUom(models.Model):
    _inherit = 'product.uom'

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('barcode'):
                vals['barcode'] = self.env['ir.sequence'].next_by_code('bmp.sequence')
        return super().create(vals_list)

    last_purchase_order = fields.Char(string='Last Purchase Order', compute='_compute_last_purchase')
    # Date of that purchase order
    last_purchase_date = fields.Datetime(string='Last Purchase Date', compute='_compute_last_purchase')

    def _compute_last_purchase(self):
        PurchaseLine = self.env[
            'purchase.order.line'].sudo()  # sudo so label printing works even without purchase access
        for rec in self:
            # Latest confirmed/done purchase order line of this product
            line = PurchaseLine.search([
                ('product_id', '=', rec.product_id.id),
                ('order_id.state', 'in', ('purchase', 'done')),  # Ignore draft and cancelled orders
            ], order='date_order desc, id desc', limit=1)  # Newest first, take only one
            # Assign both fields; False if the product was never purchased
            rec.last_purchase_order = line.order_id.name if line else False
            rec.last_purchase_date = line.order_id.date_order if line else False

