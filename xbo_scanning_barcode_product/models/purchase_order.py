# -*- coding: utf-8 -*-

from odoo import models, api


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    @api.model
    def add_product_by_barcode(self, order_id, barcode):
        order = self.browse(order_id).exists()

        if not order:
            return {
                "success": False,
                "message": "Purchase Order not found.",
            }

        product_uom = self.env["product.uom"].search([
            ("barcode", "=", barcode)
        ], limit=1)

        if not product_uom:
            return {
                "success": False,
                "message": "Product not found for barcode: %s" % barcode,
            }

        product = product_uom.product_id
        template = product.product_tmpl_id

        # Same product AND same unit, only the first matching line
        line = order.order_line.filtered(
            lambda l:
                l.product_id == product
                and l.product_uom_id == product_uom.uom_id
        )[:1]

        if line:
            line.product_qty += 1
            line_id = line.id
            quantity = line.product_qty

        else:
            new_line = self.env["purchase.order.line"].create({
                "order_id": order.id,
                "product_id": product.id,
                "name": " - ".join(filter(None, [
                    template.brand_id.name if template.brand_id else "",
                    template.color_id.name if template.color_id else "",
                    template.size_id.name if template.size_id else "",
                    template.seasons_id.name if template.seasons_id else "",
                ])),
                "product_qty": 1,
                "custom_unit_price": product.standard_price,
                "product_uom_id": product_uom.uom_id.id,
            })

            line_id = new_line.id
            quantity = 1

        return {
            "success": True,
            "product_id": product.id,
            "name": product.display_name,
            "line_id": line_id,
            "quantity": quantity,
        }