# -*- coding:utf-8 -*-
# modulos importados de python

# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.addons.vehicle_toll_admin.scripts import utils

class TeamTurn(models.Model):
    _name = "vta.team.turn"
    _description = "Management of the turns available tu work." 
    _rec_name = 'display_name'
    
    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------    
    @api.model
    def create(self, values):
        if not values.get('token'):
            values['token'] = utils.default_hash()
        return super(TeamTurn, self).create(values) 
       
    #-------------- Onchanges ---------------- 

    #-------------- Actions -----------
    def next(self, current):
        domain = [('check_in', '>=', current.check_out)]
        return self.search(domain, limit=1, order='check_in asc')
    
    #-------------- Metodos auxiliares Varios ---------
    
    #-------------- Métodos default para campos ----------
    def _compute_display_name(self):
        for record in self:
            record.display_name = '{name} ({check_in} - {check_out})'.format(name=record.name, check_in=record.display_check_in, check_out=record.display_check_out)

    def _compute_check_in_out(self):
        for record in self:
            record.display_check_in = utils.float_to_time(record.check_in, '12')
            record.display_check_out = utils.float_to_time(record.check_out, '12')
        
    def _compute_default_token(self):
        for record in self:
            record.token = utils.default_hash()
    
    #-------------- Definición de columnas ----------
    name = fields.Char(
        string='Name',
        required=True
    )

    display_name = fields.Char(
        string='Display name',
        compute=_compute_display_name
    )

    check_in = fields.Float(
        name='Check in',
        required=True,
        help='A float number that represent hour and middle minutes. Example 6.5 = 6:30 am'
    )

    display_check_in = fields.Char(
        name='Check in',
        compute=_compute_check_in_out
    )
    
    check_out = fields.Float(
        name='Check in',
        required=True,
        help='A float number that represent hour and middle minutes. Example 14.0 = 2:00 pm'
    )

    display_check_out = fields.Char(
        name='Check out',
        compute=_compute_check_in_out
    )
            
    token = fields.Char(
        string='Token',
        compute=_compute_default_token,
        store=True,
        readonly=True,
        force_save=True,
        required=True,
    )

    company_id = fields.Many2one(
        'res.company',
    )

    active = fields.Boolean(string="Active", default=True)

    #-------------- Constrains --------------
