# -*- coding:utf-8 -*-
# modulos importados de python

# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.exceptions import UserError, Warning
from odoo.addons.vehicle_toll_admin.scripts import utils

import logging
_logger = logging.getLogger(__name__)

class deposits(models.Model):
    _name = "vta.deposits"
    _description = "modelo para el control de depositos"

    name = fields.Char(compute='_compute_name', string='name')
    
    sessions_ids = fields.One2many('pos.session', 'deposit_id', string='sessions')
    bank_id = fields.Many2one('res.bank', string='bank')
    date_deposit = fields.Date('date deposit')
    amount = fields.Float(string='Monto recaudado', compute='_compute_amount_total')
    amount_system = fields.Float('Monto total', compute='_compute_amount_system_total')
    code = fields.Char('code')
    date_start = fields.Date('date start')
    date_end = fields.Date('date end')
    turn_start_id = fields.Many2one('vta.team.turn', string='turn start')
    turn_end_id = fields.Many2one('vta.team.turn', string='turn end')
    state = fields.Selection([
        ('draft', 'Draft'),
        ('validated', 'Validated')
    ], string='state', default='draft')

    attachment_ids = fields.Many2many( 'ir.attachment', string='Attachments')
    order_count = fields.Integer(compute='_compute_order_count', string="Cobros")
    payments_count = fields.Integer(compute='_compute_payments_count', string='Pagos')
    advance_count = fields.Integer(compute='_compute_advances_count', string='Avances')


    @api.depends('code', 'bank_id')
    def _compute_name(self):
        for record in self:
            bank = "" if not record.bank_id else record.bank_id.bic
            record.name = "DPT/" + bank + record.code if record.code else ""

    @api.depends('sessions_ids')
    def _compute_amount_system_total(self):
        for record in self:
            record.amount_system = sum(record.sessions_ids.mapped('advance_ids').mapped('amount_cash'))

    @api.depends('sessions_ids')
    def _compute_amount_total(self):
        for record in self:
            record.amount = sum(record.sessions_ids.mapped('advance_ids').mapped('amount_subtotal'))
    def action_validate(self):
        if not self.code:
            raise UserError(_('Debe indicar el numero de comprobante del Deposito'))
        self.state = 'validated'

    def action_draft(self):
        self.state = 'draft'
    
    @api.onchange('date_start', 'date_end', 'turn_start_id', 'turn_end_id')
    def _onchange_dates(self):
        field = [self.date_start, self.date_end, self.turn_start_id, self.turn_end_id]
        if any(not val for val in field):
            return
        self.action_search_sessions()

    def drop_sessesions(self, data, date):
        sessions = self.env['pos.session']
        for session in data:
            if date == self.date_start.strftime('%d/%m/%Y') and self.turn_start_id.check_in > session.turn_id.check_in:
                continue
            if date == self.date_end.strftime('%d/%m/%Y') and self.turn_end_id.check_in < session.turn_id.check_in:
                continue
            else:
                sessions += session
        return sessions
    
    def action_search_sessions(self):
        turns = self.env['vta.team.turn'].search([('check_in', '!=', 0), ('check_out', '!=', 0)], order='id asc')
        data = []
        for date_key, grp in utils.get_session_by_turns(self, turns, self.date_start, self.date_end).items():
            sessions = grp['sessions']
            if date_key in [self.date_start.strftime('%d/%m/%Y'), self.date_end.strftime('%d/%m/%Y')]:
                sessions = self.drop_sessesions(sessions, date=date_key)
            data += sessions.ids
        self.sessions_ids = data
    
    @api.depends('sessions_ids')
    def _compute_order_count(self):
        for record in self:
            record.order_count = len(self.env['pos.order'].search([('deposit_id', '=', record.id)]))

    @api.depends('sessions_ids')
    def _compute_payments_count(self):
        for record in self:
            record.payments_count = len(self.env['pos.payment'].search([('deposit_id', '=', record.id)]))
    
    @api.depends('sessions_ids')
    def _compute_advances_count(self):
        for record in self:
            # advances_data = self.env['pos.advance'].search([('deposit_id', '=', record.id)])
            # if not advances_data:
            #     return
            # record.advance_count = len(advances_data)
            record.advance_count = len(record.sessions_ids.mapped('advance_ids'))

    def action_view_order(self):
        return {
            'name': 'Cobros',
            'res_model': 'pos.order',
            'view_mode': 'tree,form',
            'views': [
                (self.env.ref('point_of_sale.view_pos_order_tree_no_session_id').id, 'tree'),
                (self.env.ref('point_of_sale.view_pos_pos_form').id, 'form'),
                ],
            'type': 'ir.actions.act_window',
            'domain': [('deposit_id', 'in', self.ids)],
        }

    def action_show_payments_list(self):
        return {
            'name': 'Pagos',
            'type': 'ir.actions.act_window',
            'res_model': 'pos.payment',
            'view_mode': 'tree,form',
            'domain': [('deposit_id', '=', self.id)],
            'context': {'search_default_group_by_payment_method': 1}
        }
    
    def action_show_advances_list(self):
        return {
            'name': 'Avances',
            'type': 'ir.actions.act_window',
            'res_model': 'pos.advance',
            'view_mode': 'tree,form',
            'domain': [('deposit_id', '=', self.id)],
            'limit': 30
        }