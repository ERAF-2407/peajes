import logging
from datetime import datetime, timedelta
from optparse import Values
from odoo import _, api, fields, models
from odoo.exceptions import Warning, UserError
_logger = logging.getLogger(__name__)


class PosAutoConfigWizard(models.TransientModel):
    _name = 'pos.auto.config.wizard'
    _description = "Asistente para Configuracion de Cierre de Sesion"

    employee_ids = fields.Many2many('hr.employee', string='Employee')
    allowed_user_ids = fields.Many2many('res.users', compute='_compute_allowed_user_ids')
    confirm = fields.Boolean('confirm', default=False)
    session_id = fields.Many2one('pos.session', string='session')
    totalization_ids = fields.One2many(related='session_id.totalization_ids', string='Totalizations', readonly=True)
    turn_id = fields.Many2one('vta.team.turn')
    valited = fields.Boolean('valited', default=False)
    login = fields.Char('login')
    password = fields.Char('password')
    user_id = fields.Many2one('res.users')
    allow_shift_change = fields.Boolean('Allow shift change', default=False)
    expected_turn_id = fields.Many2one('vta.team.turn', string='expected turn', compute='_compute_expected_turn', store=True)
    is_expected_turn = fields.Boolean(string='Expected shift selected?', compute='_compute_is_expected_turn')

    @api.depends('turn_id', 'expected_turn_id')
    def _compute_is_expected_turn(self):
        for turn in self:
            is_night_to_morning = (
                turn.session_id.turn_id.id == 3  
                and turn.turn_id.id == 1  
            )
            turn.is_expected_turn = is_night_to_morning or (turn.turn_id.id == turn.expected_turn_id.id)

    @api.depends('session_id')
    def _compute_expected_turn(self):
        for rec in self:
            next_turn = rec._get_next_turn()
            rec.expected_turn_id = next_turn.id if next_turn else False

    def _get_next_turn(self):
        turns = self.env['vta.team.turn'].search([], order="check_in asc")
        if self.session_id.turn_id:
            for i, turn in enumerate(turns):
                if turn.id == self.session_id.turn_id.id and i + 1 < len(turns):
                    return turns[i + 1]
        return turns[0] if turns else False
    
    @api.onchange('confirm')
    def _onchange_confirm(self):
        if self.confirm:
            self.allow_shift_change = True
            return
        self.allow_shift_change = False
    
    def _compute_allowed_user_ids(self):
        groups_allow = [
            self.env.ref('vehicle_toll_admin.vta_group_administrador').id, 
            self.env.ref('vehicle_toll_admin.vta_group_manager_1').id, 
            self.env.ref('vehicle_toll_admin.vta_group_manager_2').id, 
            self.env.ref('vehicle_toll_admin.vta_group_treasurer').id,
        ]
        user_ids = self.env['res.users'].sudo().search([('group_id', 'in', groups_allow)])
        for record in self:        
            record.allowed_user_ids = user_ids
    
    def action_open_self(self):
        return {
            'name': _('Session Closing'),
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'view_mode': 'form',
            'view_id': self.env.ref('vehicle_toll_admin.pos_auto_config_wizard_form').id,
            'context': self._context,
            'target': 'new',
        }
    
    def action_validated_user(self):
        user = self.valited_user()
        self.valited = True if user else False
        self.user_id = user

        return {
            'name': _('Session Closing'),
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'view_mode': 'form',
            'res_id': self.id,
            'view_id': self.env.ref('vehicle_toll_admin.pos_auto_config_wizard_form').id,
            'target': 'new',
        }
    
    # def get_employee_start_session(self):
    #     groups_allow = [
    #         self.env.ref('vehicle_toll_admin.vta_group_administrador').id, 
    #         self.env.ref('vehicle_toll_admin.vta_group_manager_1').id, 
    #         self.env.ref('vehicle_toll_admin.vta_group_manager_2').id, 
    #         self.env.ref('vehicle_toll_admin.vta_group_treasurer').id,
    #     ]
        
    #     user_ids = self.env['res.users'].sudo().search([('group_id', '!=', False)])
    #     domain = f"[('user_id.group_id', '!=', False)]"
    #     _logger.info(domain)
    #     return domain
    
    def action_confirm_change_session(self):
        session = self.session_id.with_user(self.user_id)
        if not session:
            return
                
        try:
            # hacer check para cortar el flujo y evitar que la sesion
            # se cierre.
            permission = session._check_closing_permission()
            if permission:
                session.action_pos_session_closing_control()
                config = session.config_id
                if self.confirm:
                    next_turn = config.next_turn_id
                    if next_turn and next_turn.check_in:
                        now = datetime.now()

                        shift_gap_min = int(self.sudo().env.ref('vehicle_toll_admin.vta_start_of_shift_gap').value)

                        check_in_hour = int(next_turn.check_in)
                        check_in_minute = int((next_turn.check_in - check_in_hour) * 60)

                        check_in_time = now.replace(hour=check_in_hour, minute=check_in_minute, second=0, microsecond=0)
                        earliest_allowed = check_in_time - timedelta(minutes=shift_gap_min)

                        if now < earliest_allowed:
                            hours = shift_gap_min // 60
                            minutes = shift_gap_min % 60

                            if hours > 0 and minutes > 0:
                                time_str = f"{hours} hora{'s' if hours != 1 else ''} y {minutes} minuto{'s' if minutes != 1 else ''}"
                            elif hours > 0:
                                time_str = f"{hours} hora{'s' if hours != 1 else ''}"
                            else:
                                time_str = f"{minutes} minuto{'s' if minutes != 1 else ''}"

                            # raise UserError(_(
                            #     "No puedes abrir este turno hasta %s antes de su hora de entrada (%s)."
                            # ) % (time_str, check_in_time.strftime('%H:%M')))

                    #     check_in_time = datetime.now().replace(hour=(int(next_turn.check_in) - 1), minute=(60 - int(self.sudo().env.ref('vehicle_toll_admin.vta_start_of_shift_gap').value)))
                    #     current_time = datetime.now()
                    #     time_difference = check_in_time - current_time
                    #     if time_difference > timedelta(minutes=float(self.sudo().env.ref('vehicle_toll_admin.vta_start_of_shift_gap').value)):
                    #         raise UserError(_("No puedes abrir el turno antes de 10 minutos de la hora de entrada del siguiente turno."))
                    config.write({
                        'turn_id': self.turn_id.id,
                        'employee_ids': [(6, 0, self.employee_ids.ids)]
                    })
                    # config.with_user(self.employee_id.user_id).open_session_cb()

                if self.allow_shift_change:
                    config.write({
                        'employee_ids': [(6, 0, self.employee_ids.ids)]
                    })
                    # config.with_user(self.employee_id.user_id).open_session_cb()
                if self.env.user.group_id == self.env.ref('vehicle_toll_admin.vta_group_collector'):
                    # Cuando el usuario en sesion es un recaudador se reenva a la pestana de 
                    # azulejo (menu principal)
                    return self.env.ref('base_custom_view.base_custom_menu_action').read()[0]

                return {
                    'name': _('Session'),
                    'view_mode': 'form,tree',
                    'res_model': 'pos.session',
                    'res_id': session.id,
                    'view_id': False,
                    'type': 'ir.actions.act_window',
                }            
        except Exception as e:
            raise UserError(e)

    def valited_user(self):
        if self._context.get('no_validate'):
            return self.env.user
        try:
            result = self.env['res.users'].check_user_credentials(self.login, self.password, 'closing', return_finded=True)
            if isinstance(result, dict):
                raise UserError(result['message'])
            return result        
        except Exception as e:
            raise UserError(e)

    def action_shif_report(self):
        return {
        'name': _('POS Session Report Wizard'),
        'type': 'ir.actions.act_window',
        'res_model': 'pos.session.report.wizard',
        'view_mode': 'form',
        'target': 'new',
        'context':{
            'default_sessions_id': self.session_id
        }
    }