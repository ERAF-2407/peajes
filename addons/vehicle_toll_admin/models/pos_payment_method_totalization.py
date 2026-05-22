# -*- coding:utf-8 -*-
# modulos importados de python

# modulos importados de odoo
from odoo import fields, models, api
import logging

class PosPaymentMethodTotalization(models.Model):
    _name = 'pos.payment.method.totalization'
    _description = 'model for totalization of session'

    name = fields.Char(compute='_compute_name', string='name')
    session_id = fields.Many2one('pos.session', string='session')
    payment_method_id = fields.Many2one('pos.payment.method', string='payment method')
    payment_ids = fields.Many2many('pos.payment', string='payment', domian="[('payment_method_id', '=', payment_method_id), ('session_id', '=', session_id)]", compute="_compute_payment_ids")
    amount = fields.Float(compute='_compute_amount', string='amount', store=True)
    

    @api.depends('session_id.order_ids')
    def _compute_payment_ids(self):
        for record in self:
            payments = record.session_id.order_ids.mapped('payment_ids').filtered(lambda payment: payment.payment_method_id == record.payment_method_id)
            record.payment_ids = [(6,0,payments.ids)] if payments else []
    
    @api.depends('payment_ids')
    def _compute_amount(self):
        for record in self:
            amount = 0
            others_pm = [self.env.ref("vehicle_toll_admin.vta_exonerated_payment_method").id, self.env.ref("vehicle_toll_admin.vta_wallet_prepaid_method").id]
            for payment in record.payment_ids:
                if record.payment_method_id.id not in others_pm:
                    amount += payment.amount
                if record.payment_method_id.id == others_pm[0]:
                    amount += payment.amount_exonerated
                if record.payment_method_id.id == others_pm[1]:
                    amount += payment.amount_prepaid
            record.amount = amount
    
    @api.depends('payment_method_id')
    def _compute_name(self):
        for record in self:
            record.name = record.payment_method_id.name if record.payment_method_id else ""
