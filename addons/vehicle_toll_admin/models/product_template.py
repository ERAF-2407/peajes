# -*- coding:utf-8 -*-
# modulos importados de python
import logging

# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.addons.vehicle_toll_admin.scripts import utils

_logger = logging.getLogger(__name__)


class ProductProduct(models.Model):
    _inherit = 'product.product'
    _rec_name = "display_name"
    _order = 'list_price, id'
    
    display_name = fields.Char(related='product_tmpl_id.display_name', store=True)


class ProductTemplate(models.Model):
    _inherit = "product.template"
    _order = 'list_price, id'
    _rec_name = 'display_name'
    
    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------
    @api.model
    def create(self, values):
        if not values.get('token'):
            values['token'] = self._default_token(values['name'], values['default_code'])
        return super(ProductTemplate, self).create(values)
       
    #-------------- Onchanges ---------------- 

    #-------------- Actions -----------
    
    #-------------- Metodos auxiliares Varios ---------
    
    #-------------- Métodos default para campos ----------
    def _compute_default_token(self):
        for record in self:
            record.token = record._default_token()

    def _default_token(self, name=None, code=None):
        name = name or self.name
        code = code or self.default_code
        if name and code:
            return utils.default_hash( name + code )
        else:
            return utils.default_hash()

    #-------------- Definición de columnas ----------
    display_name = fields.Char('Producto')

    min_amount = fields.Float(
        string="Min Amount"
    )

    is_exonered = fields.Boolean(
        string="Exonered",
        default=False,
    )
            
    token = fields.Char(
        string='Token',
        compute=_compute_default_token,
        store=True,
        readonly=True,
        force_save=True,
        required=True,
    )
    vehicle_categ_id = fields.Many2one('vta.vehicle.category')

    #-------------- Constrains --------------
