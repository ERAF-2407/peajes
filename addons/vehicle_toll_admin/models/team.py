# -*- coding:utf-8 -*-
# modulos importados de python

# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.exceptions import UserError, Warning
from odoo.addons.vehicle_toll_admin.scripts import utils

import logging
_logger = logging.getLogger(__name__)

class Team(models.Model):
    _name = "vta.team"
    _description = "Working groups or teams for the sales."
    
    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------
    def write(self, values):
        user_id = values.get('user_id')
        if user_id:
            self.limited_user_types(user_id)
        return super(Team, self).write(values)

    @api.model
    def create(self, values):
        if not values.get('token'):
            values['token'] = utils.default_hash()
        return super(Team, self).create(values)
    
    #-------------- Onchanges ---------------- 

    #-------------- Actions -----------
    def action_button_open(self):
        self.write({
            'status':'open' 
        })

    def action_button_close(self):
        self.write({
            'status':'close' 
        })
    
    #-------------- Metodos auxiliares Varios ---------
    
    #-------------- Métodos default para campos ----------
    def _compute_default_token(self):
        for record in self:
            record.token = utils.default_hash()

    def _get_users_domain(self):
        return [
            ('group_id', 'not in', (False, self.env.ref('vehicle_toll_admin.vta_group_driver').id)),
        ]
    
    #-------------- Definición de columnas ----------
    name = fields.Char(
        string='Name',
        required=True,
        help='Name for the team'
    )

    member_ids = fields.Many2many(
        'res.users',
        string='Members',
        domain=_get_users_domain,
        help='Member of the teams.'
    )

    turn_id = fields.Many2one(
        'vta.team.turn',
        required=False
    )

    check_in = fields.Char(
        related='turn_id.display_check_in'
    )
    
    check_out = fields.Char(
        related='turn_id.display_check_out'
    )

    user_id = fields.Many2one(
        'res.users',
        string='Asgined to',
        help='The user that is asigned to the team'
    )

    status = fields.Selection([
        ('open' ,'Open'),
        ('close' , 'Close')], 
        default='close',
        string = 'Current status of the group'
    )
    
    channel_id = fields.Many2one('vta.channel')
        
    token = fields.Char(
        string='Token',
        compute=_compute_default_token,
        store=True,
        readonly=True,
        force_save=True,
        required=True,
    )
    
    active = fields.Boolean(string="Active", default=True)

    #-------------- Constrains --------------
    def limited_user_types(self, user, count=0):
        if isinstance(user, int):
            user = self.env['res.users'].browse(user)
        groups = [
            # self.env.ref('vehicle_toll_admin.vta_group_treasurer'),
            # self.env.ref('vehicle_toll_admin.vta_group_auditor'),
            self.env.ref('vehicle_toll_admin.vta_group_collector'),
        ]
        if user.group_id.id in [gr.id for gr in groups] :
            if self.search_count([('user_id', '=', user.id)]) > count:
                raise Warning(_('Users of type %s not allow asigned in multiples teams.') % ', '.join( [gr.name for gr in groups]) )

    @api.constrains('user_id')
    def _contrains_limite_user_type(self):
        self.limited_user_types(self.user_id, 1)
        
