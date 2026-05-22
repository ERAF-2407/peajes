# -*- coding:utf-8 -*-
# modulos importados de python
import logging
from datetime import date

# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.addons.vehicle_toll_admin.scripts import utils

_logger = logging.getLogger(__name__)

class WalletInstanceRecharge(models.Model):

    _name = "vta.wallet.instance.recharge"
    _description = "Wallet Instance Recharge"
    _rec_name = "correlative"

    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------

    #-------------- Onchanges ---------------- 

    #-------------- Actions -----------

    #-------------- Definición de columnas ----------

    company_id = fields.Many2one('res.company', string="Peaje")

    amount = fields.Float(
        string='Amount',
        digits=(20, 2),
        required=True,
        help='Amount of payment'
    )

    payment_method_id = fields.Many2one('vta.wallet.recharge.method', string="Método de pago")

    reference = fields.Char(
        string='Reference',
        required=False,
        help='Reference of the payment'
    )

    payment_date = fields.Date(
        string='Payment Date',
        required=True,
        help='Date into the payment has been realized.'
    )

    wallet_id = fields.Many2one(
        comodel_name='vta.wallet.prepaid',
        string='Wallet',
        help='Wallet linked to the recharge.'
    )

    correlative = fields.Char(string="Correlativo", compute='_compute_correlative')

    @api.depends('company_id', 'payment_method_id')
    def _compute_correlative(self):
        for recharge in self:
            recharge.correlative = f"L-{recharge.payment_method_id.short_name}-{str(recharge.id).rjust(5, '0')}"
