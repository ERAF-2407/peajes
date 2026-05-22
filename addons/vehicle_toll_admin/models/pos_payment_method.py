# -*- coding:utf-8 -*-
# modulos importados de python
import logging

# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.addons.vehicle_toll_admin.scripts import utils

_logger = logging.getLogger(__name__)

class PosPaymentMethod(models.Model):
    _inherit = "pos.payment.method"
    _order = 'sequence asc, name asc'

    METHOD_TYPES = [('payable', _('Payable')), ('exonerate', _('Exonerate')), ('prepaid', _('Prepaid'))]
    
    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------     
    @api.model
    def create(self, values):
        if not values.get('token'):
            values['token'] = utils.default_hash(values['name'])
        return super(PosPaymentMethod, self).create(values)
          
    #-------------- Onchanges ---------------- 

    #-------------- Actions -----------
    
    #-------------- Metodos auxiliares Varios ---------
    
    #-------------- Métodos default para campos ----------
    @api.depends('name')
    def _compute_default_token(self):
        for record in self:
            record.token = utils.default_hash(record.name)
    
    #-------------- Definición de columnas ----------
    receivable_account_id = fields.Many2one('account.account',
        required=False,
    )
            
    token = fields.Char(
        string='Token',
        compute=_compute_default_token,
        store=True,
        readonly=True,
        force_save=True,
        required=True,
    )

    active = fields.Boolean(string='Active', default=True)
    method_type = fields.Selection(METHOD_TYPES, string="Method type", default='payable')
    show_in_advances = fields.Boolean(string='Show in advances', default=True)
    sequence = fields.Integer(string="Sequence", default=0)
    
    #-------------- Constrains --------------