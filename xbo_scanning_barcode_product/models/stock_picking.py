# -*- coding: utf-8 -*-

from odoo import api, models


class StockPicking(models.Model):
    _inherit = "stock.picking"

    @api.model
    def add_product_by_barcode(self, picking_id, barcode):

        picking = self.browse(picking_id).exists()
        if not picking:
            return {"success": False, "message": "Picking not found."}

        product_uom = self.env["product.uom"].search([
            ("barcode", "=", barcode)
        ], limit=1)

        if not product_uom:
            return {
                "success": False,
                "message": "Product not found for barcode: %s" % barcode,
            }

        product = product_uom.product_id

        # Same product AND same unit, a different unit stays a separate move
        move = picking.move_ids.filtered(
            lambda m:
                m.product_id == product
                and m.product_uom == product_uom.uom_id
        )[:1]

        # Quantity is counted in the unit itself, so one scan = +1
        new_qty = move.product_uom_qty + 1 if move else 1

        # Stock check only when stock goes out (delivery / internal transfer)
        if picking.picking_type_code in ("outgoing", "internal"):
            # Pcs already on the other moves of this product (other units)
            other_moves = picking.move_ids.filtered(
                lambda m: m.product_id == product and m != move
            )
            other_pcs = sum(other_moves.mapped("total_pcs"))

            total_pcs = other_pcs + new_qty * product_uom.uom_id.relative_factor
            qty_available = product.qty_available

            if total_pcs > qty_available:
                return {
                    "success": False,
                    "message": (
                        "Cannot add product.\n\n"
                        "Product: %s\n"
                        "Required Pcs: %s\n"
                        "Available Pcs: %s"
                    ) % (product.display_name, total_pcs, qty_available),
                }

        if move:
            move.product_uom_qty = new_qty
            line_id = move.id
        else:
            new_move = self.env["stock.move"].create({
                "picking_id": picking.id,
                "product_id": product.id,
                "product_uom": product_uom.uom_id.id,
                "product_uom_qty": 1,
            })
            line_id = new_move.id

        return {
            "success": True,
            "product_id": product.id,
            "name": product.display_name,
            "line_id": line_id,
            "quantity": new_qty,
        }