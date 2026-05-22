# -*- coding:utf-8 -*-
# modulos importados de python

# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.exceptions import UserError
from odoo.addons.vehicle_toll_admin.scripts import utils

class VehicleCategory(models.Model):
    _name = 'vta.vehicle.category'
    _description = 'Vehicle Categorys'
    
    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------     
    @api.model
    def create(self, values):
        if not values.get('token'):
            values['token'] = utils.default_hash()
        return super(VehicleCategory, self).create(values)
       
    #-------------- Onchanges ---------------- 

    #-------------- Actions -----------
    
    #-------------- Metodos auxiliares Varios ---------
    
    #-------------- Métodos default para campos ----------
    def _compute_default_token(self):
        for record in self:
            record.token = utils.default_hash()
    
    #-------------- Definición de columnas ----------
    name = fields.Char(
        string="Name",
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

    products_ids = fields.One2many('product.template','vehicle_categ_id')
    #-------------- Constrains --------------
