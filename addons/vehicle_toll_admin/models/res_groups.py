# -*- coding:utf-8 -*-
# modulos importados de python
import logging, hashlib

# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.exceptions import UserError, Warning
from odoo.addons.vehicle_toll_admin.scripts import utils

_logger = logging.getLogger(__name__)


class ResGroups(models.Model):
    _inherit = "res.groups"
    _order = 'toll_hierarchy, name'

    _TOLL_CATEGORIES_TYPES = ('groups', 'functions', 'both')
    
    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------
    @api.model
    def create(self, values):
        record = super(ResGroups, self).create(values)
        if not record.token:
            record.write({
                'token': record._default_token()
            })
        return record

    # obtener lista de groups del modulo
    def get_toll_groups(self):
        groups = self.__toll_group_search(self._TOLL_CATEGORIES_TYPES[0])
        if self._context.get('no_driver'):
            driver_group_id = self.env.ref('vehicle_toll_admin.vta_group_driver', raise_if_not_found=True).id
            groups = groups.filtered(lambda gr: gr.id != driver_group_id)
        return groups
    
    # obtener lista de funcionalidates del modulo
    def get_toll_functionalities(self):
        return self.__toll_group_search(self._TOLL_CATEGORIES_TYPES[1])

    # Grupos que no seran mostrados al momento de crear usuarios
    def get_discartable_groups(self):
        return (
            self.env.ref('vehicle_toll_admin.vta_group_driver').id,
            self.env.ref('vehicle_toll_admin.vta_group_initial_state').id,
        )

    def __toll_group_search(self, ttype):
        if ttype not in self._TOLL_CATEGORIES_TYPES:
            raise Warning(_('Invalid type of Toll category %s to search.' % ttype))

        res = self.with_context(inself=True).get_toll_category(ttype)
        if  isinstance(ttype, list):
            ids = [r.id for r in res]
        else:
            ids = [res.id]
        return self.search([('category_id', 'in', ids)])

    # Obtener lista de categorias pertenecientes al modulo.
    # @return tuple : (groups, functionalities)
    def get_toll_category(self, key=None):
        res = {
            self._TOLL_CATEGORIES_TYPES[0]: self.env.ref('vehicle_toll_admin.vta_module_category_groups'),
            self._TOLL_CATEGORIES_TYPES[1]: self.env.ref('vehicle_toll_admin.vta_module_category_function')
        }
        if self._context.get('inself'):
            res[self._TOLL_CATEGORIES_TYPES[2]] = list(res.values())
        return res if not key else res.get(key)

    #-------------- Onchanges ---------------- 

    #-------------- Actions -----------
    
    #-------------- Metodos auxiliares Varios ---------
    
    #-------------- Métodos default para campos ----------
    @api.depends('name', 'category_id')
    def _compute_default_token(self):
        for record in self:
            record.token = record._default_token()

    def _default_token(self):
        return utils.default_hash(self.name.replace(' ', '').lower() + (self.category_id.name or '').replace(' ', '').lower() )
    
    #-------------- Definición de columnas ----------
    toll_hierarchy = fields.Integer(
        string='Toll Category Hierarchy',
        help='Allows you to define which users can create users with subordinate groups.'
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
