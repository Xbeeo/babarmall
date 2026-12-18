# -*- coding: utf-8 -*-

from odoo import fields, models, api, _
from odoo.exceptions import UserError


class PdcTransfered(models.Model):
    _name = "pdc.transfered"
    _description = "PDC Transfered"
    _rec_name = "transfer_to_id"
    _inherit = ['mail.thread', 'mail.activity.mixin']

    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('transfered', 'Transfered'),
            ('cancel', 'Cancel')
        ],
        string="Status",
        default='draft',
        required=True,
        copy=False, tracking=True

    )

    issuer_id = fields.Many2one(
        comodel_name='res.partner',
        string="Current PDC Issuer",
        required=True, tracking=True
    )

    pdc_ids = fields.Many2many(
        comodel_name='pdc.wizard',
        string="PDC Check" , tracking=True,
        domain="[('pdc_type', '=', 'customer'), "
               "('state', '=', 'deposited'), "
               "('partner_id', '=', issuer_id)]",
    )

    transfer_to_id = fields.Many2one(
        comodel_name='res.partner',
        string="Transfer To",
        required=True, tracking=True
    )

    date = fields.Date(
        string="Date",
        default=fields.Date.context_today,
        required=True, tracking=True
    )

    memo = fields.Char(string="Memo" , tracking=True)

    # Journal Entry
    move_id = fields.Many2one(
        'account.move',
        string="Journal Entry",
        readonly=True,
        copy=False , tracking=True
    )

    move_count = fields.Integer(
        string="Journal Entries",
        compute="_compute_move_count"
    )

    @api.depends('move_id')
    def _compute_move_count(self):
        for rec in self:
            rec.move_count = 1 if rec.move_id else 0

    def action_transfer(self):
        for rec in self:
            if not rec.pdc_ids:
                raise UserError(_("Please select at least one PDC."))

            if rec.move_id and rec.move_id.state != 'cancel':
                raise UserError(_("Journal Entry already exists."))

            # Calculate total PDC amount
            amount = sum(rec.pdc_ids.mapped('payment_amount'))

            if amount <= 0:
                raise UserError(_("PDC amount must be greater than zero."))

            company = self.env.company

            # Get default accounts of both partners
            issuer = rec.issuer_id.with_company(company)
            transfer_to = rec.transfer_to_id.with_company(company)

            receivable_account = company.pdc_customer
            payable_account = transfer_to.property_account_payable_id

            if not receivable_account:
                raise UserError(
                    _("Please Set PDC Customer Account!")
                )

            if not payable_account:
                raise UserError(
                    _("Payable account is not configured for Transfer To.")
                )

            # Get default General Journal
            journal = self.env['account.journal'].search([
                ('type', '=', 'general'),
                ('company_id', '=', company.id)
            ], limit=1)

            if not journal:
                raise UserError(
                    _("Please configure a General Journal for this company.")
                )

            # Create Journal Entry
            move = self.env['account.move'].create({
                'move_type': 'entry',
                'journal_id': journal.id,
                'date': rec.date,
                'ref': rec.memo or _('PDC Transfer'),
                'line_ids': [
                    # Debit: Transfer To - Payable Account
                    (0, 0, {
                        'name': rec.memo or _('PDC Transfer'),
                        'partner_id': rec.transfer_to_id.id,
                        'account_id': payable_account.id,
                        'debit': amount,
                        'credit': 0.0,
                    }),

                    # Credit: Issuer - Receivable Account
                    (0, 0, {
                        'name': rec.memo or _('PDC Transfer'),
                        'account_id': receivable_account.id,
                        'debit': 0.0,
                        'credit': amount,
                    }),
                ]
            })

            # Post Journal Entry
            move.action_post()

            # Save Journal Entry and update state
            rec.write({
                'move_id': move.id,
                'state': 'transfered'
            })
            rec.pdc_ids.write({
                'state': 'transfered'
            })

    def action_cancel(self):
        for rec in self:
            if rec.move_id and rec.move_id.state != 'cancel':
                rec.move_id.button_cancel()

            # PDC state back to Deposited
            rec.pdc_ids.write({
                'state': 'deposited'
            })

            rec.state = 'cancel'

    def action_reset_to_draft(self):
        for rec in self:
            rec.state = 'draft'

    def action_view_journal_entry(self):
        self.ensure_one()

        if not self.move_id:
            return False

        return {
            'type': 'ir.actions.act_window',
            'name': _('Journal Entry'),
            'res_model': 'account.move',
            'view_mode': 'form',
            'res_id': self.move_id.id,
            'target': 'current',
        }

    @api.onchange('issuer_id')
    def _onchange_issuer_id(self):
        self.pdc_ids = False
