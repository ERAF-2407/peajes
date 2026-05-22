# -*- coding:utf-8 -*-
# modulos importados de python
import logging
import xml.etree.ElementTree as ET
from lxml import etree
from datetime import timedelta,datetime

# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.addons.vehicle_toll_admin.scripts import utils
from odoo.exceptions import UserError
from odoo.tests.common import Form

_logger = logging.getLogger(__name__)


class InheritPosConfig(models.Model):
    _inherit='pos.config'

    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------     
    @api.model
    def create(self, values):
        if not values.get('token'):
            values['token'] = utils.default_hash()

        channel = self.env['vta.channel'].create({
            'channel': values['name'],
        })

        values['channel_id'] = channel.id

        return super(InheritPosConfig, self).create(values)
    
    def write(self, values):
        res = super().write(values)
        
        if 'name' in values:
            record = self.browse([self.id])
            if not record.channel_id:
                channel = self.env['vta.channel'].create({
                    'channel': values['name'],
                })
                record.channel_id = channel.id
            else:  
                record.channel_id.write({ 
                    'channel': values['name']
                })
        return res        
    
    def search(self, domain, offset=0, limit=None, order=None):
        '''
            Aplicar filtro para mostrar solo las terminales a los grupos indicados en el
            context "filter_employees_over".
        '''

        if self._context.get('filter_employees') and not self.env.user.has_group('base.group_system'):
            groups_not = [
                'vehicle_toll_admin.vta_group_administrador', 
                'vehicle_toll_admin.vta_group_treasurer',
                'vehicle_toll_admin.vta_group_manager_1',
                'vehicle_toll_admin.vta_group_manager_2'
            ]

            apply_for = True
            for group_id in groups_not:
                if self.env.user.has_group(group_id):
                    apply_for = False
                    break
            
            if apply_for:
                apply = False
                for group_id in self._context.get('filter_employees_over', []):
                    if self.env.user.has_group(group_id):
                        apply = True
                        break
                if apply:
                    domain = [('employee_ids.user_id', '=', self.env.uid)]
        return super().search(domain, offset=offset, limit=limit, order=order)
    
    def current(self):
        domain = []
        if not self.env.user.has_group('base.group_system'):
            domain.append(('employee_ids.user_id', '=', self.env.uid))

        configs = self.search(domain)
        active_sessions = configs.mapped('session_ids').filtered(lambda s: s.user_id.id == self.env.uid)
        if active_sessions:
            return active_sessions[0].config_id
        if configs:
            return configs[0]
        return
       
    #-------------- Onchanges ----------------     
    # @api.onchange('channel_id', 'team_id')
    # def _onchange_channel_set_employee(self):
    #     if self.channel_id and self.team_id:
    #         employees = self.team_id.member_ids.filtered(lambda u: u.employee_id.id).mapped('employee_id')
    #         self.employee_ids = [(6, 0, employees.ids)]
    #         return {'domain': {'employee_ids': [('id', 'in', employees.ids)]}}

    #     elif not self._context.get('install_mode', False):
    #         if self.employee_ids:
    #             self.employee_ids = []
        
    #     self.employee_ids = [(6, 0, [])]
    #     return {'domain': {'employee_ids': [('id', '=', 0)]}}

    #-------------- Actions -----------
    
    #-------------- Metodos auxiliares Varios ---------
    
    #-------------- Métodos default para campos ----------
    def _compute_default_token(self):
        for record in self:
            record.token = utils.default_hash()

    # def _get_channel_domain(self):
    #     return [
    #         ('state', '=', 'validated'),
    #         ('status', '=', 'open'),
    #         ('id', 'not in', self.search([('channel_id', '!=', False)]).mapped('channel_id').ids)
    #     ]
    
    def _compute_readonly_channel(self):
        for record in self:
            record.readonly_channel = not self.env.user.has_group('base.group_system')

    @api.depends('turn_id')
    def _compute_next_turn(self):
        for record in self:
            record.next_turn_id = self.env['vta.team.turn'].next(record.turn_id)
            
    #-------------- Definición de columnas ----------    
    channel_id = fields.Many2one('vta.channel', string='Channel')
    channel_address = fields.Char(related='channel_id.channel_address', readonly=False)
    detector_ids = fields.Many2many(related='channel_id.detector_ids', readonly=False)
    readonly_channel = fields.Boolean(compute=_compute_readonly_channel)
    turn_id = fields.Many2one(comodel_name='vta.team.turn', string='Turn')
    next_turn_id = fields.Many2one(comodel_name='vta.team.turn', string='Next turn', compute='_compute_next_turn')
    check_in = fields.Float(related='turn_id.check_in')
    check_out = fields.Float(related='turn_id.check_out')
    team_id = fields.Many2one(comodel_name='vta.team', related='channel_id.team_id', store=True, readonly=False)

    user_id = fields.Many2one(
        comodel_name='res.users',
        related='channel_id.team_member_id',
        readonly=False,
        store=True,
    )
    
    autopayment = fields.Boolean(string='Activate autopayment', default=True)
    ip_listen = fields.Char(string='Ip Detection Listening', required=False)
    autopayment_autostart = fields.Boolean(string='Start automatically', default=True)
    show_credentials_exonerate = fields.Boolean(string='Mostrar credenciales para exonerar vehicuos', default=False)
    show_barrier_buttons = fields.Boolean('Show barrier buttons', default=True)
            
    token = fields.Char(
        string='Token',
        compute=_compute_default_token,
        store=True,
        readonly=True,
        force_save=True,
        required=True,
    )
    
    module_pos_hr = fields.Boolean(default=True)
    
    name_picking_type = fields.Char(
        related='picking_type_id.name'
    )
    
    #-------------- Constrains --------------
    @api.constrains('turn_id')
    def _constrain_turn_disapoint(self):
        for config in self:
            turn = config.turn_id

            if turn.check_in == 0 and turn.check_out == 0:
                continue

            if not config.channel_id:
                continue

            now = datetime.now()
            check_in_hour = int(turn.check_in)
            check_in_minute = int((turn.check_in - check_in_hour) * 60)

            check_in_time = now.replace(hour=check_in_hour, minute=check_in_minute, second=0, microsecond=0)

            if now >= check_in_time:
                continue

            shift_gap_min = int(self.env.ref('vehicle_toll_admin.vta_start_of_shift_gap').value)
            earliest_allowed = check_in_time - timedelta(minutes=shift_gap_min)

            # if now < earliest_allowed:
            #     raise UserError(_(
            #         "You cannot configure this shift because it starts in more than %d minutes (%s)."
            #     ) % (shift_gap_min, check_in_time.strftime('%H:%M')))


        # time_float = utils.time_to_float( fields.Datetime.now() - timedelta(hours=0))
        # _logger.info( [time_float, turn.check_in, turn.check_out] )

        # holgura = int(self.sudo().env.ref('vehicle_toll_admin.vta_start_of_shift_gap').value) # minutos
        # decimal_holgura = holgura / 60

        # # case (suplente) horarios en 0
        # if turn.check_in == 0 and turn.check_out == 0:
        #     return

        # if turn.check_in < turn.check_out:
        #     if time_float > (turn.check_in - decimal_holgura) and time_float < turn.check_out:
        #         return
        # elif turn.check_in > turn.check_out:
        #     if time_float > (turn.check_in - decimal_holgura) or time_float < turn.check_out:
        #         return
        
        # raise UserError(_('Shift entry and exit time is out of range'))
    
    def _open_session(self, session_id):
        res = super()._open_session(session_id)

        if self._context.get('want_open'):
            return res
        
        cashier_group = self.env.ref('vehicle_toll_admin.vta_group_collector')

        WizardObject = self.env['pos.auto.config.wizard'].with_context(default_session_id=session_id, default_turn_id=self.next_turn_id.id)

        if not self.env.user.group_id.id == cashier_group.id:
            WizardObject = WizardObject.with_context(no_validate=True)
            WizardForm = Form(WizardObject, view='vehicle_toll_admin.pos_auto_config_wizard_form')
            wizard = WizardForm.save()
            return wizard.action_validated_user()

        self._check_pricelists()

        return WizardObject.action_open_self()
