# -*- coding:utf-8 -*-
# modulos importados de python
import logging

# modulos importados de odoo
from odoo import fields, models, api, _
from odoo.exceptions import Warning
from odoo.addons.vehicle_toll_admin.scripts import utils

_logger = logging.getLogger(__name__)

class WalletRechargeMethod(models.Model):
    _name = "vta.wallet.recharge.method"
    _description = "Payment recharge category options."
    
    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------
    @api.model
    def create(self, values):
        if not values.get('token'):
            values['token'] = utils.default_hash()
        return super(WalletRechargeMethod, self).create(values)

    #-------------- Onchanges ---------------- 

    #-------------- Actions -----------
    
    #-------------- Metodos auxiliares Varios ---------
    
    #-------------- Métodos default para campos ----------
    def _compute_primary_logo_id(self):
        for record in self:
            record.primary_logo_id = record.attachment_ids.filtered(lambda a: a.mode == 'primary').id
    
    def _compute_default_token(self):
        for record in self:
            record.token = utils.default_hash()
    
    #-------------- Definición de columnas ----------
    name = fields.Char(
        string='Name',
        required=True,
    )

    short_name = fields.Char(
        string='Short Name',
        required=True,
    )

    code = fields.Char(
        string='Code',
        required=True,
    )

    attachment_ids = fields.Many2many(
        comodel_name='vta.wallet.attachment'
    )

    primary_logo_id = fields.Many2one(
        comodel_name='vta.wallet.attachment',
        compute=_compute_primary_logo_id,
    )

    primary_logo_datas = fields.Binary(
        related='primary_logo_id.datas',
    )

    primary_logo_url = fields.Char(
        related='primary_logo_id.url',
    )

    parent_id = fields.Many2one(
        'vta.wallet.recharge.method',
        string='Bank Method',
        help='The payment bank method asociated.'
    )

    active = fields.Boolean(
        string='Active',
        default=True,
        help='Is this active ?'
    )
            
    token = fields.Char(
        string='Token',
        compute=_compute_default_token,
        store=True,
        readonly=True,
        force_save=True,
        required=True,
    )
    available_in_prepaid_recharge = fields.Boolean(string="Disponible para recarga prepagada?", default=True)
    
    #-------------- Constrains --------------
    @api.constrains('attachment_ids')
    def _constrain_unique_type_for_method(self):
        res = {}
        for attachment in self.attachment_ids:
            res.setdefault(attachment.mode, [])
            res[attachment.mode].append(attachment.id)
            if len(res[attachment.mode]) > 1:
                raise Warning(_('Only a mode %s for wallet method!' % attachment.mode))

