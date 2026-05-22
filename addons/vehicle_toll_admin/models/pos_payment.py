# -*- coding:utf-8 -*-
# modulos importados de python
import logging

# modulos importados de odoo
from odoo import fields, models, api, tools, _

_logger = logging.getLogger(__name__)


class PosPayment(models.Model):
    _inherit = "pos.payment"
    
    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------     
    @api.model
    def create(self, values):
        values['no_updateable'] = True

        exonerated_method = self.env.ref('vehicle_toll_admin.vta_exonerated_payment_method')
        if values.get('payment_method_id') == exonerated_method.id:
            values['amount_exonerated'] = values['amount']
            values['amount'] = 0.00

        prepaid_method = self.env.ref('vehicle_toll_admin.vta_wallet_prepaid_method')
        if values.get('payment_method_id') == prepaid_method.id:
            values['amount_prepaid'] = values['amount']
            values['amount'] = 0.00
        record = super().create(values)        
        record.payment_date = record.create_date

        # if record.amount < 0:
        # # importe negativo, devolver o reembolso aplicar create_date
        #     record.payment_date = record.create_date

        if record.payment_method_id.id == exonerated_method.id or record.payment_method_id.id == prepaid_method.id:
            record.pos_order_id.lines.write({
                'price_unit': 0.00,
                'price_subtotal': 0.00,
                'price_subtotal_incl': 0.00,
            })
            record.pos_order_id._onchange_amount_all()
            if record.payment_method_id.id == exonerated_method.id:
                record.pos_order_id.write({
                    'amount_exonerated': values['amount_exonerated']
                })
            elif record.payment_method_id.id == prepaid_method.id:
                record.pos_order_id.write({
                    'amount_prepaid': values['amount_prepaid']
                })

                # movement = self.env['vta.wallet.movement'].search([('document', '=')])

        return record
       
    #-------------- Onchanges ---------------- 

    #-------------- Actions -----------
    
    #-------------- Metodos auxiliares Varios ---------

    #-------------- Métodos default para campos ----------
    
    #-------------- Definición de columnas ----------
    channel_id = fields.Many2one(related='pos_order_id.channel_id', store=True)
    team_id = fields.Many2one(related='pos_order_id.team_id', store=True)
    turn_id = fields.Many2one(related='pos_order_id.turn_id', store=True)
    automatic = fields.Boolean(related='pos_order_id.automatic', store=True)
    loaded = fields.Boolean(string='Loaded')
    cashier = fields.Char(related='pos_order_id.cashier', store=True, string="Cajero")
    old_payment_date = fields.Datetime()
    no_updateable = fields.Boolean()
    amount_exonerated = fields.Float(string="Amount exonerated", default=0.00)
    amount_prepaid = fields.Float(string="Monto prepagado", default=0.00)
    amount_digital_wallet = fields.Float(string="Monto billetera digital", default=0.00)
    deposit_id = fields.Many2one(related='pos_order_id.deposit_id', store=True)
    date_session = fields.Date(related='pos_order_id.date_session', store=True)
    pos_advance_id = fields.Many2one(related='pos_order_id.pos_advance_id', store=True)

    pos_order_name = fields.Char(related='pos_order_id.name', string="Orden", store=True)
    payment_method_name = fields.Char(string="Método", compute="_compute_payment_method_name", store=False)

    amount_tax = fields.Float(string='Impuestos', digits=0, readonly=True, required=False)
    amount_total = fields.Float(string='Total', digits=0, readonly=True, required=False)
    amount_paid = fields.Float(string='Paid', states={'draft': [('readonly', False)]}, readonly=True, digits=0, required=False)  
    amount_paid_rounded = fields.Float(string="Total Pagado (con redondeo)", store=True, default=0.0)
    description = fields.Text(string="Descripción")

    #-------------- Constrains --------------
    @api.constrains('payment_method_id')
    def _check_payment_method_id(self):
        digital_wallet_method = self.env.ref('vehicle_toll_admin.vta_wallet_payment_method').id
        self = self.filtered(lambda p: p.payment_method_id.id != digital_wallet_method)
        super(PosPayment, self)._check_payment_method_id()


    @api.depends('payment_method_id.name')
    def _compute_payment_method_name(self):
        for record in self:
            record.payment_method_name = record.payment_method_id.name or ''
