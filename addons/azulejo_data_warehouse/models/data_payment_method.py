# -*- coding:utf-8 -*-
# modulos importados de python
import logging


# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.addons.azulejo_data_warehouse.scripts import utils

_logger = logging.getLogger(__name__)

class DataPaymentMethod(models.Model):
    _name = 'data.payment.method'
    _description="Modelo para los diferentes metodos de pago"
    
    
    name = fields.Char()
    code = fields.Char() 