 # -*- coding:utf-8 -*-
# modulos importados de python

# modulos importados de odoo
from odoo import fields, models, api, _
import json
from odoo.exceptions import UserError

class AdvanceWizard(models.TransientModel):
    _name = "vta.advance.wizard"
    _description = "Asistente para Registrar Avances"

    request_user_id = fields.Many2one('res.users', string="Solicitante", default=lambda self: self.env.uid)
    session_id = fields.Many2one('pos.session')
    cashier_id = fields.Many2one('hr.employee')
    order_ids = fields.Many2many('pos.order')
    
    @api.onchange('session_id', 'cashier_id')
    def _onchage_session(self):
        if not self.session_id or not self.cashier_id:
            self.order_ids = [(6, 0, [])]
            return

        orders = self.session_id.mapped('order_ids').\
            filtered(lambda o: o.employee_id.id == self.cashier_id.id and not o.pos_advance_id)
        self.order_ids = [(6, 0, orders.ids)]

    def generate_advance(self):
        #validaciones
        if not self.session_id:
            raise UserError(_('Debe seleccionar una sesión'))
        if not self.cashier_id:
            raise UserError(_('Debe seleccionar un recaudador'))
        if not self.order_ids:
            raise UserError(_('Debe tener cobros sin avances'))
        #seteo varaibles a usa
        exonerated_id = self.env.ref('vehicle_toll_admin.vta_exonerated_payment_method').id
        amounts = {}
        amount_total = 0

        #Este for permite consultar todos los metods de pagos disponibles para un avance
        for method in self.env['pos.payment.method'].search([('show_in_advances', '=', True)], order='name asc'):
            amounts.setdefault(method.name, [method.name, 0.00])

        #obtengo todos los registros de pago asociados a las cobros seleccionadas
        payments = self.order_ids.mapped('payment_ids')
            
        
        for payment in payments:
            current_method = payment.payment_method_id
            if not current_method.show_in_advances:
                continue
            amounts.setdefault(current_method.name, [current_method.name, 0.00])           
            amounts[current_method.name][1] += payment.amount if exonerated_id != current_method.id else payment.amount_exonerated
            if current_method.method_type == 'payable':
                amount_total += payment.amount

        data = {
            'session_id': self.session_id.id,
            'session': self.session_id.config_id.name,
            'cashier': self.session_id.user_id.name,
            'request_user': f'{self.request_user_id.name} {self.request_user_id.last_name}',
            'request_user_id': self.request_user_id.id,
            'amount_json': json.dumps(amounts),
            'amount_total': amount_total,
            'order_ids': [(6,0,self.order_ids.ids)] if self.order_ids else [],
            'by_incidence': True,
        }
        
        self.env['pos.advance'].sudo().create(data)
        self.order_ids._onchange_pos_advance_id()
        