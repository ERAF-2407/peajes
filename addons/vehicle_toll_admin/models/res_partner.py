# -*- coding:utf-8 -*-
# modulos importados de python
import re
# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.exceptions import UserError, Warning
from odoo.addons.vehicle_toll_admin.scripts import utils

class ResPartner(models.Model):
    _inherit = "res.partner"
    _rec_name = 'display_name'
    
    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------
    @api.model
    def create(self, values):
        if values.get('email'):
            self._validate_email(values['email'])
        if values.get('identification'):
            self._validate_id(values['identification'])
            self._unique_identification(values['identification'])
        if not values.get('token'):
            values['token'] = utils.default_hash()
        if self._context.get('website_id'):
            values['synchronizable'] = True
        return super(ResPartner, self).create(values)
       
    def write(self,values):
        if values.get('identification'):
            self._validate_id(values['identification'])
        if values.get('email'):
            self._validate_email(values['email'])
        return super(ResPartner, self).write(values)
    #-------------- Onchanges ---------------- 

    #-------------- Actions -----------
    
    #-------------- Metodos auxiliares Varios ---------
    
    #-------------- Métodos default para campos ----------
    def _compute_synchronizable(self):
        for record in self:
            record.synchronizable = record._default_synchronizable()

    def _default_synchronizable(self, id=None):
        id = self.id if self.id else 0
        group_driver = self.env.ref('vehicle_toll_admin.vta_group_driver', raise_if_not_found=False)
        if id and group_driver:
            self._cr.execute("SELECT group_id FROM res_users WHERE partner_id = %s" % id or 0)
            user = self._cr.dictfetchone()
            return user and user['group_id'] == group_driver.id

    def _compute_default_token(self):
        for record in self:
            record.token = utils.default_hash()

    #-------------- Definición de columnas ----------

    last_name = fields.Char(
        string='Last Name'
    )

    identification = fields.Char(
        string='Identification',
        size=10,
        default=False
    )
            
    token = fields.Char(
        string='Token',
        compute=_compute_default_token,
        store=True,
        readonly=True,
        force_save=True,
        required=True,
    )

    synchronizable = fields.Boolean(
        string='Synchronizable?',
        compute=_compute_synchronizable,
        default=_default_synchronizable,
        store=True,
        readonly=True,
        force_save=True,
        required=True,
    )

    signup_token = fields.Char(copy=False, groups=False)
    signup_type = fields.Char(string='Signup Token Type', copy=False, groups=False)
    signup_expiration = fields.Datetime(copy=False, groups=False)
    
    readonly_token = fields.Boolean(
        default= lambda self: self.env['ir.config_parameter'].sudo().get_param('vehicle_toll_admin.main_instance'),
        store=False,
        readonly=True,
    )

    #-------------- Constrains --------------
    @api.constrains('identification')
    def _constrain_unique_identification(self):
        if self.email:
            self._validate_email(self.email)
        if self.identification:
            self._validate_id(self.identification)
            self._unique_identification(self.identification, 1)

    def _unique_identification(self, identification, count=0):
        if self.search_count([('identification', '=', identification)]) > count:
            raise Warning(_('Unique identification!'))
    
    def _validate_id(self, ci):
        if not re.match("(V|E|J)-[0-9]{6,8}", ci):
            raise UserError(_("Please set a valid ID format!."))

    def _validate_email(self, email):
        if not re.match('^[_a-z0-9-]+(\.[_a-z0-9-]+)*@[a-z0-9-]+(\.[a-z0-9-]+)*(\.[a-z]{2,4})$', email):
            raise UserError(_('Please enter a valid E-mail'))
