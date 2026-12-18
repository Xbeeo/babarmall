from odoo import models


class ReportPartnerLedger(models.AbstractModel):
    _inherit = 'report.accounting_pdf_reports.report_partnerledger'

    def _lines(self, data, partner):
        lines = super()._lines(data, partner)
        created = {l.id: l.create_date for l in
                   self.env['account.move.line'].browse([r['id'] for r in lines])}
        lines.sort(key=lambda r: (r['date'], created[r['id']], r['id']))
        balance = 0.0
        for r in lines:
            balance += r['debit'] - r['credit']
            r['progress'] = balance

            # Collect the non-empty parts of the reference
            parts = []
            for field_name in ('move_name', 'ref', 'name'):
                value = r.get(field_name)
                if value and value != '/' and value not in parts:
                    parts.append(value)
            # Drop any part that is already contained inside a longer part
            parts = [p for p in parts
                     if not any(p != other and p in other for other in parts)]
            r['displayed_name'] = '-'.join(parts)
        return lines