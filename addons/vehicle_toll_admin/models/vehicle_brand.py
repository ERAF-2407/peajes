# -*- coding:utf-8 -*-
# modulos importados de python

# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.exceptions import UserError
from odoo.addons.vehicle_toll_admin.scripts import utils

class VehicleBrand(models.Model):
    _name = 'vta.vehicle.brand'
    _description = 'All availables brands registereds'
    
    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------     
    @api.model
    def create(self, values):
        if not values.get('token'):
            values['token'] = utils.default_hash()
        return super(VehicleBrand, self).create(values)
       
    #-------------- Onchanges ---------------- 

    #-------------- Actions -----------
    
    #-------------- Metodos auxiliares Varios ---------
    # @api.model
    # def get_import_templates(self):
    #     return [{
    #         'label': _('Import template for Vehicle Brand'),
    #         'template': '/vehicle_toll_admin/static/src/xls/vehicle_brand.xls'
    #     }]
    
    #-------------- Métodos default para campos ----------
    def _compute_default_token(self):
        for record in self:
            record.token = utils.default_hash()
    
    #-------------- Definición de columnas ----------
    name = fields.Char(
        string='Brand',
        required=True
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

