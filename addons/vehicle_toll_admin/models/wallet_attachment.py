# -*- coding:utf-8 -*-
# modulos importados de python

# modulos importados de odoo
from email.policy import default, strict
from odoo import fields, models, api, tools, _
from odoo.addons.vehicle_toll_admin.scripts import utils

class WalletAttachment(models.Model):
    _name = "vta.wallet.attachment"
    _description = "Wallet attachment dinamic info."

    _MODES = [
        ('primary', 'Primary'),
        ('title', 'Title'),
    ]

    _DESCRIPTIONS = {
        'primary': _('Use for all primary info to show'),
        'title': _('Visible on title headers forms'),
    }
    
    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------   
    @api.model
    def create(self, values):
        if not values.get('token'):
            values['token'] = utils.default_hash()
        return super(WalletAttachment, self).create(values)  
       
    #-------------- Onchanges ---------------- 

    #-------------- Actions -----------
    
    #-------------- Metodos auxiliares Varios ---------
    
    #-------------- Métodos default para campos ----------
    @api.depends('mode')
    def _compute_description(self):
        for record in self:
            record.description = self._DESCRIPTIONS[record.mode]
    
    def _compute_default_token(self):
        for record in self:
            record.token = utils.default_hash()

    #-------------- Definición de columnas ----------
    mode = fields.Selection([
        ('primary', 'Primary'),
        ('title', 'Title'),
    ],  string='Mode',
        help='Mode of show for this attachment'
    )

    description = fields.Char(
        string='Description',
        compute=_compute_description,
    )

    attachment_id = fields.Many2one(
        comodel_name='ir.attachment',
    )

    name = fields.Char(
        related='attachment_id.name',
    )

    url = fields.Char(
        related='attachment_id.url',
    )

    datas = fields.Binary(
        related='attachment_id.datas',
    )
            
    token = fields.Char(
        string='Token',
        compute=_compute_default_token,
        store=True,
        readonly=True,
        force_save=True,
        required=True,
    )
    
    #-------------- Constrains --------------
