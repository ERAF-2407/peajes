# -*- coding:utf-8 -*-
# modulos importados de python
import logging


# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.addons.azulejo_data_warehouse.scripts import utils

_logger = logging.getLogger(__name__)

class FlowPaymentMethod(models.Model):
    _name = 'flow.payment.method'
    _description="Modelo de seguimiento para el flujo por metodo de pago"
    
    
    warehouse_toll_id = fields.Many2one('data.warehouse.toll', string="Peaje")
    state = fields.Char(related="warehouse_toll_id.state", store=True)
    day = fields.Date(string="Dia")
    payment_method_id = fields.Many2one("data.payment.method")
    qty = fields.Float()
    amount = fields.Float()
    amount_digital = fields.Float()
    amount_prepaid = fields.Float()
    amount_exonerated = fields.Float()
    