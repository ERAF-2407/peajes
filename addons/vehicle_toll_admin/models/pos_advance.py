# -*- coding:utf-8 -*-
# modulos importados de python
import json
import logging
import xlsxwriter
import base64
from io import BytesIO
from decimal import Decimal

_logger = logging.getLogger(__name__)

# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.exceptions import UserError
from odoo.addons.vehicle_toll_admin.scripts import utils


class PosAdvance(models.Model):
    _name = "pos.advance"
    _description = "Pos advances register"
    _rec_name = 'display_name'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    #-------------- Definición de columnas ----------
    display_name = fields.Char(compute='_compute_display_name')
    cashier = fields.Char(string="Cajero")
    request_user = fields.Char(string="Solicitado por")
    session_id = fields.Many2one('pos.session')
    session = fields.Char(string="Canal")
    turn_id = fields.Many2one(related='session_id.turn_id', store=True)
    order_ids = fields.One2many('pos.order', 'pos_advance_id', string='Orders')
    payment_ids = fields.Many2many('pos.payment', compute='_compute_payments')
    amount_json = fields.Char(string='Monto agrupado')
    amount_total = fields.Float(string="Amount total", tracking=False, digits=(20, 2))
    denomination_line_ids = fields.One2many('pos.advance.denomination.line', 'pos_advance_id', string="Denominaciones")
    amount_subtotal = fields.Float(compute='_compute_amount_subtotal', tracking=True, digits=(20, 2), store=True)
    difference_amount = fields.Float(string="Differential amount",  compute='_compute_difference_amount', tracking=True, digits=(20, 2), store=True)
    batch_number = fields.Char('Numero de Lote', tracking=True)
    banks_amount = fields.Float(string="Monto PDV", tracking=True, digits=(20, 2))
    difference_amount_bank = fields.Float(string="Diferencia PDV", compute='_compute_difference_amount_bank', tracking=True, digits=(20, 2), store=True)
    amount_cash = fields.Float(string="Efectivo", compute="_compute_payment_methods", tracking=False, digits=(20, 2), store=True)
    amount_bank = fields.Float(string="PDV", compute="_compute_payment_methods", tracking=False, digits=(20, 2), store=True)
    total_dif_amount = fields.Float(string="Diferencia General", compute='_compute_total_dif_amount', digits=(20, 2), store=True)
    deposit_id = fields.Many2one(related='session_id.deposit_id', store=True)
    date_session = fields.Date(related='session_id.date_session', store=True)
    
    state = fields.Selection([
    ('draft', 'Draft'),
    ('validated', 'Validated')
    ], default='draft', string="Status", tracking=True)
    request_user_id = fields.Many2one('res.users', string='request user')
    correlative = fields.Char(compute='_compute_correlative', string='correlative', store=True)
    reason = fields.Text(string="Reason")
    by_incidence = fields.Boolean(string="Por incidencia", default=False)
    
    @api.depends('request_user_id')
    def _compute_correlative(self):
        for record in self:
            correlative = "AV/" + str(self.request_user_id.id).rjust(2, "0") + str(record.id).rjust(3, "0")
            record.correlative = correlative

    @api.depends('banks_amount', 'order_ids')
    def _compute_difference_amount_bank(self):
        for advance in self:
            bank_payments = advance.order_ids.mapped("payment_ids").filtered(lambda p: not p.payment_method_id.is_cash_count and p.payment_method_id.method_type != 'prepaid')
            total_bank_payments = sum(bank_payments.mapped('amount'))
            advance.difference_amount_bank = advance.banks_amount - total_bank_payments

    @api.depends('denomination_line_ids')
    def _compute_amount_subtotal(self):
        for advance in self:
            advance.amount_subtotal = sum(advance.denomination_line_ids.mapped('amount_total'))

    @api.depends('cashier', 'request_user', 'amount_total')
    def _compute_display_name(self):
        for advance in self:
            advance.display_name = f"{advance.request_user} ({advance.amount_total})"
        
    @api.depends('amount_total','amount_subtotal')
    def _compute_difference_amount(self):
        for advance in self:
            cash = 0
            if advance.amount_json:
                cash = json.loads(advance.amount_json).get('Efectivo')[1]
            advance.difference_amount =  advance.amount_subtotal - cash

    @api.depends('difference_amount', 'difference_amount_bank')
    def _compute_total_dif_amount(self):
        for advance in self:
            advance.total_dif_amount = advance.difference_amount + advance.difference_amount_bank

    @api.depends('order_ids')
    def _compute_payments(self):
        for advance in self:
            advance.payment_ids = [(6, 0, advance.order_ids.mapped('payment_ids').ids)]
            
    @api.model
    def create(self, values):
        advance = super().create(values)
        advance.denomination_line_ids._create_lines('pos_advance_id', advance.id)
        return advance       
    
    def write(self, values):
        advance = super().write(values)
        self.session_id.action_totalize_advances()
        return advance
    
    @api.depends('amount_json')
    def _compute_payment_methods(self):
        for advance in self:
            try:
                amount_data = json.loads(advance.amount_json) if advance.amount_json and isinstance(advance.amount_json, str) else {}
            except json.JSONDecodeError:
                amount_data = {} 

            advance.amount_cash = amount_data.get('Efectivo', [0, 0])[1]
            advance.amount_bank = amount_data.get('Banco', [0, 0])[1]

    def action_validate(self):
        if self.amount_cash > 0 and sum(self.denomination_line_ids.mapped('qty')) == 0:
            raise UserError(_('You want validate without denominations loadeds'))
        
        self.write({'state': 'validated'})

    def action_draft(self):
        if self.session_id.state == 'closed':
            raise UserError(_('A preview cannot be converted to draft when its corresponding session has already been fully closed.'))
            
        self.write({'state': 'draft'})

    xlsx_file = fields.Binary(string="XLSX File", readonly=True, attachment=True)
    xlsx_filename = fields.Char(string="XLSX Filename", readonly=True)

    def export_to_xlsx(self):
        output = BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        worksheet = workbook.add_worksheet("Pos Advances")

        headers = [
            "DENOMINACIÓN", "CANTIDAD", "PACAS DE 100", "CANTIDAD DE BILLETES", 
            "MONTO EN BS"
        ]
    
        # title_format = workbook.add_format({'bold': True, 'align': 'center', 'font_size': 12})
        border_format = workbook.add_format({'border': 1})  # Formato con bordes
        header_format = workbook.add_format({'bold': True, 'align': 'center', 'border': 2})  # Encabezados con bordes


        worksheet.merge_range('A1:E1', 'RECAUDACIÓN POR PACAS DE 100', header_format)  
        # worksheet.merge_range('A2:E2', 'POR PACAS DE 100', header_format)
        # worksheet.write_row(3, 0, headers, header_format)

        row = 4
        # for line in self.denomination_line_ids:
        #     worksheet.write(row, 0, line.denomination_id.name, border_format)  
        #     worksheet.write(row, 1, line.qty, border_format) 
        #     worksheet.write(row, 2, "100", border_format)  
        #     worksheet.write(row, 3, line.qty * 100, border_format)  
        #     worksheet.write(row, 4, line.amount_total, border_format)  
        #     row += 1
        
        
        # total = ["TOTAL",
        #     sum(line.denomination_id.name for line in self.denomination_line_ids),
        #     (row - 4) * 100,
        #     sum(line.qty for line in self.denomination_line_ids) * 100,
        #     sum(line.amount_total for line in self.denomination_line_ids) 
        # ]

        # worksheet.write_row('A1:E1', total, header_format)

        worksheet.merge_range('A2:E2', 'DIGITALES', header_format)

        # row = 17
        worksheet.write_row(3, 0, headers, header_format)

        # digital_denom = ['5', '10', '20', '50', '100']
        # pacas = ["100", "100", "100", "100", "100"]

        # cantidad_billetes = [int(Decimal(paca)) for paca in pacas]
        # montobs = [Decimal(denom) * cantidad for denom, cantidad in zip(digital_denom, cantidad_billetes)]

        for line in self.denomination_line_ids:
            worksheet.write(row, 0, line.denomination_id.name, border_format)  
            worksheet.write(row, 1, line.qty, border_format) 
            worksheet.write(row, 2, "100", border_format)  
            worksheet.write(row, 3, line.qty * 100, border_format)  
            worksheet.write(row, 4, line.amount_total, border_format)  
            row += 1

        fecha = self.session_id.stop_at
        worksheet.merge_range('A13:D13', f'TOTAL EFECTIVO HASTA {fecha}', header_format)
        worksheet.write('E13', sum(line.amount_total for line in self.denomination_line_ids), header_format)
        total_amount = sum(line.amount_total for line in self.denomination_line_ids)
        convert_bs = sum(line.amount_total for line in self.denomination_line_ids) / 500

        # worksheet.merge_range('A16:B16', 'SOBERANOS RECONVERTIDOS', border_format)
        # worksheet.merge_range('A17:A17', 'DIGITALES', border_format)
        # worksheet.write('C16', convert_bs, border_format)
        # worksheet.write('C17', total_amount, border_format)

        # worksheet.merge_range('A18:B18', 'TOTAL EFECTIVO HASTA: ', border_format)
        # worksheet.merge_range('A19:B19', fecha, border_format)
        # worksheet.write('C19', total_amount, border_format)

        # worksheet.write_row(22, 0,["DENOMINACIÓN", "CANTIDAD", "TOTAL"], header_format)  
        rows = 15
        # for line in self.denomination_line_ids:
        #     worksheet.write(rows, 0, line.denomination_id.name, border_format)  
        #     worksheet.write(rows, 1, line.qty, border_format) 
        #     worksheet.write(rows, 2, line.qty * line.amount_total, border_format)  
        #     rows += 1

        # total_cash = sum(line.amount_total for line in self.denomination_line_ids)
        # worksheet.write(rows, 2, total_cash, header_format)
        # worksheet.merge_range('A45:B45', 'SALDO RECONVERTIDO', header_format)
        # worksheet.write('C45', total_cash/100, header_format)

        worksheet.write_row(rows + 3, 0, ["DENOMINACIÓN", "MONEDA", "TOTAL"], header_format)
        denom_lines = self.denomination_line_ids
        for line in denom_lines:
            worksheet.write(rows + 4, 0, float(line.denomination_id.name), border_format)
            worksheet.write(rows + 4, 1, line.qty, border_format)
            worksheet.write(rows + 4, 2, float(line.qty * line.denomination_id.name), border_format)
            rows += 1
        worksheet.merge_range('A27:B27', 'TOTAL ', header_format)
        worksheet.write('C27', sum(line.qty * line.denomination_id.name for line in denom_lines), header_format)

        rows = 33  
        worksheet.merge_range("A34:B34", 'ARQUEO DE CAJA', header_format)
        total_arqueo_caja = sum(line.qty * line.denomination_id.name for line in denom_lines)
        worksheet.write(rows, 2, total_arqueo_caja, header_format)  
        rows += 1

        worksheet.merge_range("A35:B35", 'CIERRE DE TESORERÍA', header_format)
        worksheet.write(rows, 2, self.amount_cash, header_format)  
        rows += 1

        worksheet.merge_range("A36:B36", 'TOTAL', header_format)  
        worksheet.write(rows, 2, total_arqueo_caja - self.amount_cash, header_format)  


        column_widths = [len(header) for header in headers] 
        for col_num, width in enumerate(column_widths):
                worksheet.set_column(col_num, col_num, width + 2) 
        workbook.close()
        output.seek(0)
        xlsx_data = output.getvalue()
        output.close()

        attachment = self.env['ir.attachment'].create({
            'name': 'pos_advances.xlsx',
            'type': 'binary',
            'datas': base64.b64encode(xlsx_data).decode('utf-8'),
            'res_model': self._name,
            'res_id': self.id,
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        })

        download_url = f'/web/content/{attachment.id}?download=true'

        return {
            'type': 'ir.actions.act_url',
            'url': download_url,
            'target': 'download',
        }


class PosAdvanceDenominationLine(models.Model):
    _inherit = 'pos.denomination.load.mixing'
    _name = "pos.advance.denomination.line"
    _description = "Pos advances lines"

    pos_advance_id = fields.Many2one('pos.advance', string="Pos advance")

    @api.depends('pos_advance_id', 'qty')
    def _compute_amount_total(self):
        super()._compute_amount_total()
