# -*- coding:utf-8 -*-
# modulos importados de python
import logging
from datetime import timedelta, date, datetime
from dateutil.relativedelta import relativedelta

# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.addons.vehicle_toll_admin.scripts import utils
from odoo.exceptions import UserError
from odoo.tests.common import Form

_logger = logging.getLogger(__name__)

class PosSession(models.Model):
	_inherit = "pos.session"


	#-------------- Fields_view_get ----------

	#-------------- default_get ----------

	#-------------- name_get ----------

	#-------------- name_search ----------

	def turn_asignment(self):
		turns = self.env['vta.team.turn'].search([('check_in', '>', 0), ('check_out', '>', 0)], order='check_in asc')
		sessions = self.search([('start_at', '<=', '2025-04-05 23:59:59'), ('turn_reassigned', '=', False)], order='start_at asc')

		# for turn in turns:
		# 	hours_dif = turn.check_out - turn.check_in
		# 	if turn.check_in > turn.check_out:
		# 		hours_dif = (24 - turn.check_in) + turn.check_out

		# 	for session in sessions:
		# 		start_at = utils.format_tz(self, session.start_at)
		# 		# if session.turn_id:
		# 		# 	continue
		# 		turn_start = start_at.replace(hour=int(turn.check_in), minute=0, second=0) - relativedelta(minutes=30)
		# 		turn_stop = turn_start + relativedelta(hours=hours_dif, minutes=30)

		# 		if start_at >= turn_start and start_at <= turn_stop:
		# 			session.turn_id = turn
		# 			continue

		# sessions = self.search([('turn_id', '=', False)], order='start_at asc')
		# sessions.write({'turn_id': turns.filtered(lambda t: t.check_in == 22).id})

		# turno 1

		# turno1 = turns[0]
		# for session in sessions:
		# 	start_at = utils.format_tz(self, session.start_at)
		# 	turn_start = start_at.replace(hour=int(turno1.check_in), minute=0, second=0) - relativedelta(minutes=20)
		# 	turn_stop = turn_start + relativedelta(hours=8, minutes=20)
			
		# 	if start_at >= turn_start and start_at <= turn_stop:
		# 		session.turn_id = turno1.id
		# 		session.turn_asignment = True

		# turno2 = turns[1]
		# for session in sessions.filtered(lambda s: not s.turn_reassigned):
		# 	start_at = utils.format_tz(self, session.start_at)
		# 	turn_start = start_at.replace(hour=int(turno2.check_in), minute=0, second=0) - relativedelta(minutes=20)
		# 	turn_stop = turn_start + relativedelta(hours=8, minutes=20)
			
		# 	if start_at >= turn_start and start_at <= turn_stop:
		# 		session.turn_id = turno2.id
		# 		session.turn_asignment = True

		# turno3 = turns[2]
		# for session in sessions.filtered(lambda s: not s.turn_reassigned):
		# 	start_at = utils.format_tz(self, session.start_at)
		# 	turn_start = start_at.replace(hour=int(turno3.check_in), minute=0, second=0) - relativedelta(minutes=20)
		# 	turn_stop = turn_start + relativedelta(hours=8, minutes=20)
			
		# 	if start_at >= turn_start and start_at <= turn_stop:
		# 		session.turn_id = turno3.id
		# 		session.turn_asignment = True			

	#-------------- CRUD ----------
	@api.model
	def create(self, values):
		values['no_updateable'] = True
		record = super().create(values)
		record.start_at = record.create_date
		record.denomination_line_ids._create_lines('session_id', record.id)
		record.turn_id = record.config_id.turn_id
		record.asigne_date_session()
		return record
	
	def write(self, values):
		result = super().write(values)
		if values.get('state') == 'closed':
			record = self.browse([self.id])
			record.stop_at = record.stop_at + timedelta(hours=4)
		return result
	   
	#-------------- Onchanges ---------------- 

	#-------------- Actions -----------
	def action_pos_session_closing_control_with_wizard(self):
		WizardObject = self.env['pos.auto.config.wizard'].with_context(
			default_session_id=self.id,
			default_turn_id=self.config_id.next_turn_id.id,
			default_user_id=self.env.uid,
			default_valited=True
		)	
		return WizardObject.action_open_self()

	def action_pos_session_closing_control(self):
		'''
			@override: Se crean las facturas de todas las cobros que seran cerradas si estas
			no poseen facturas.
		'''
		self._check_closing_permission()

		res = super().action_pos_session_closing_control()
		partner_id = self.env.ref('vehicle_toll_admin.res_partner_data').id
		if res:
			orders = self.env['pos.order'].search([('session_id', 'in', self.ids)])
			verify_advance_order = orders.filtered(lambda x: not x.pos_advance_id)
			if verify_advance_order:
				raise UserError(_('Tienes %s cobros sin avance. Por favor realiza el avance para continuar.' % len(verify_advance_order)))
			for order in orders:
				if not order.partner_id:
					order.partner_id = partner_id
					order.to_invoice = True
		return res
	
	def _check_closing_permission(self):
		_throw = self._context.get('throw_exception', True)
		if not self.env.user.has_group('vehicle_toll_admin.vta_group_closing_daily_collection'):
			if _throw:
				raise UserError(_('Only users with function %s have permission to do this action!.' % self.env.ref('vehicle_toll_admin.vta_group_closing_daily_collection').name ))
			return False
		
		_logger.info(self.env.user.login)
		return True
		

	#-------------- Metodos auxiliares Varios ---------
	
	#-------------- Métodos default para campos ----------
	
	#-------------- Definición de columnas ----------
	old_start_at = fields.Datetime()
	old_stop_at = fields.Datetime()
	no_updateable = fields.Boolean()
	denomination_line_ids = fields.One2many('pos.session.denomination.line', 'session_id', string="Denominations")
	amount_subtotal = fields.Float(string="Amount subtotal", compute='_compute_amount_subtotal')
	difference_amount = fields.Float(string="Differential amount", compute='_compute_difference_amount')
	totalization_ids = fields.One2many('pos.payment.method.totalization', 'session_id', string='totalization')
	turn_id = fields.Many2one('vta.team.turn', string="Turno")
	advance_ids = fields.One2many('pos.advance', 'session_id')
	banks_amount = fields.Float(string="Bank's Amount")
	reason = fields.Text(string="Reason")
	difference_amount_bank = fields.Float(string="Diferencia PDV", compute='_compute_difference_amount_bank')
	total_dif_amount = fields.Float(string="Diferencia General", compute='_compute_total_dif_amount')
	turn_reassigned = fields.Boolean(default=False)
	open_counter = fields.Integer(string='Contador Aperturas', default=0)
	close_counter = fields.Integer(string='Contador Cierres', default=0)
	responsible_user_id = fields.Many2one('res.users', string='responsible user')
	deposit_id = fields.Many2one('vta.deposits', string='Deposito')
	date_session = fields.Date('Fecha Turno')

	@api.depends('denomination_line_ids')
	def _compute_amount_subtotal(self):
		for record in self:
			record.amount_subtotal = sum(record.denomination_line_ids.mapped('amount_total'))
   
	@api.depends('amount_subtotal','order_ids')
	def _compute_difference_amount(self):
		for session in self:
			cash_payments = session.order_ids.mapped("payment_ids").filtered(lambda p: p.payment_method_id.is_cash_count)
			session.difference_amount = session.amount_subtotal - sum(cash_payments.mapped('amount'))

	@api.depends('banks_amount', 'order_ids')
	def _compute_difference_amount_bank(self):
		for session in self:
			bank_payments = session.order_ids.mapped("payment_ids").filtered(lambda p: not p.payment_method_id.is_cash_count and p.payment_method_id.method_type != 'prepaid')
			total_bank_payments = sum(bank_payments.mapped('amount'))
			session.difference_amount_bank = session.banks_amount - total_bank_payments

	@api.depends('difference_amount', 'difference_amount_bank')
	def _compute_total_dif_amount(self):
		for session in self:
			session.total_dif_amount = session.difference_amount + session.difference_amount_bank

	def action_pos_session_open(self):
		self._create_totalizations()
		return super().action_pos_session_open()


	#-------------- Constrains --------------
	def _create_totalizations(self):
		for payment_method in self.payment_method_ids:
			self.env['pos.payment.method.totalization'].create({
				'payment_method_id': payment_method.id,
				'session_id': self.id
			})
	
	def action_totalize_advances(self):
		for session in self:
			denomination_data = {}
			
			session.banks_amount = sum(session.advance_ids.mapped('banks_amount'))
			
			for advance in session.advance_ids:
				for denomination in advance.denomination_line_ids:
					deno_id = denomination.denomination_id.id
					if deno_id in denomination_data:
						denomination_data[deno_id]['qty'] += denomination.qty
						denomination_data[deno_id]['amount_total'] += denomination.amount_total
					else:
						denomination_data[deno_id] = {
							'session_id': session.id,
							'denomination_id': deno_id,
							'qty': denomination.qty,
							'amount_total': denomination.amount_total,
						}
			existing_lines = {line.denomination_id.id: line for line in session.denomination_line_ids}
			to_create = []
			for deno_id, data in denomination_data.items():
				if deno_id in existing_lines:
					existing_lines[deno_id].write(data) 
				else:
					to_create.append(data) 
			if to_create:
				self.env['pos.session.denomination.line'].create(to_create)
	

	@api.model
	def update_counter(self, session_id, counter_type):
		session = self.browse(session_id)
		if not session.exists():
			return {"error": "Sesión no encontrada"}
		session.write({
			f"{counter_type}_counter": session[f"{counter_type}_counter"] + 1
		})
		
		return {
			"open_counter": session.open_counter,
			"close_counter": session.close_counter
		}

	@api.model
	def reset_counters(self, session_id):
		session = self.browse(session_id)
		if not session.exists():
			return {"error": "Sesión no encontrada"}
		session.write({
			'open_counter': 0,
			'close_counter': 0
		})
		return {"status": "counters reset"}

	def print_report_total_shift_closure(self):
		self.ensure_one()
		session = self
		
		if not session.exists():
			raise UserError(_("La sesión no existe o no se puede acceder a ella"))
		
		# 1. Obtener datos básicos de la sesión
		session_data = {
			'id': session.id,
			'name': session.name,
			'user': session.user_id.name if session.user_id else "No asignado",
			'user_dni': session.user_id.identification,
			'start_at': session.start_at,
			'stop_at': session.stop_at if session.state == 'closed' else False,
			'state': session.state,
			'config_name': session.config_id.name if session.config_id else "Sin configuración",
			'banks_amount': session.banks_amount or 0,
			'cash_amount': session.amount_subtotal,
			'difference_amount': session.difference_amount or 0,
			'difference_amount_bank': session.difference_amount_bank or 0,
			'reason': session.reason or "Ninguna",
			'shift_type': session.config_id.turn_id.name if session.config_id and session.config_id.turn_id else "Sin turno",
			'shift_id': session.config_id.turn_id.id if session.config_id and session.config_id.turn_id else False
		}
		
		payments = self.env['pos.payment'].search([
			('session_id', '=', session.id)
		])
		
		cash_revenue = sum(
			p.amount for p in payments 
			if p.payment_method_id and p.payment_method_id.is_cash_count
		)
		
		bank_revenue = sum(
			p.amount for p in payments 
			if p.payment_method_id and not p.payment_method_id.is_cash_count
		)
				
		cash_treasury = 0
		if hasattr(session, 'payment_method_ids'):
			cash_treasury = sum(
				pm.amount for pm in session.payment_method_ids 
				if pm.is_cash_count and hasattr(pm, 'amount')
			)
				
		denominations = []
		if hasattr(session, 'denomination_line_ids'):
			denominations = session.denomination_line_ids.read([
				'denomination_id', 'qty', 'amount_total'
			])
		
		rows = [
			{
				'payment_method': 'Efectivo',
				'revenue': cash_revenue,
				'treasury': session_data['cash_amount'],
				'difference': session_data['difference_amount'],
				'percentage': (session_data['difference_amount'] * 100) / cash_revenue if cash_revenue > 0 else 0
			},
			{
				'payment_method': 'Banco',
				'revenue': bank_revenue,
				'treasury': session_data['banks_amount'],
				'difference': session_data['difference_amount_bank'],
				'percentage': (session_data['difference_amount_bank'] * 100) / bank_revenue if bank_revenue > 0 else 0
			}
		]
		report_data = {
			'session': session_data,
			'rows': rows,
			'denominations': denominations,
			'cash_revenue': cash_revenue,
			'bank_revenue': bank_revenue,
			'cash_treasury': cash_treasury,
			'total_revenue': cash_revenue + bank_revenue,
			'today': fields.Date.context_today(self),
			'current_time': fields.Datetime.now().strftime('%H:%M:%S')
		}

		report = self.env.ref('vehicle_toll_admin.report_total_shift_closure')
		return report.report_action(self, data={'data': report_data})

	def get_responsible_user_sessions(self):
		turns = self.env['vta.team.turn'].search([('check_in', '!=', 0), ('check_out', '!=', 0)], order='id asc')
		for date_key, grp in utils.get_session_by_turns(self, turns, date(2025, 4, 1), fields.Date.today()).items():
			for turn in grp['turns']:
				if not turn['sessions']:
					continue
				sessions = turn['sessions']
				advences = sessions.mapped('advance_ids')
				if not advences:
					continue
				users = self.get_responsable_session(advences=advences)
				if users['status']:
					responsible = max(users['data'], key=users['data'].get)
					sessions.responsible_user_id = responsible.id
	def get_responsable_session(self, advences):
		if not advences:
			return {'status': False, 'data': []}
		users = {}
		for advance in advences:
			users[advance.request_user_id] = users[advance.request_user_id] + 1 if users.get(advance.request_user_id, False) else 1
		return {'status': True, 'data': users}
	
	def asigne_date_session(self):
		for date_key, grp in utils.get_session_by_turns(self, [self.turn_id], self.start_at - timedelta(days=1), self.start_at).items():
			date_session = date_key if self.id in grp['sessions'].ids else None
			if date_session:
				self.date_session = datetime.strptime(date_session, '%d/%m/%Y').date()
				break
			if not date_session:
				self.date_session = date.today().strftime('%Y-%m-%d')
				break

	def set_date_session(self):
		start_date = datetime.strptime('01/04/2025', '%d/%m/%Y').date()
		end_date = datetime.now().date()

		turns = self.env['vta.team.turn'].search([('check_in', '!=', 0), ('check_out', '!=', 0)], order='id asc')
		for date_key, grp in utils.get_session_by_turns(self, turns, start_date, end_date).items():
			sessions = grp['sessions'].filtered(lambda s: not s.date_session)
			date_session = datetime.strptime(date_key, '%d/%m/%Y').date()
			sessions.write({'date_session': date_session})


	def action_upload_advances(self):
		if not self.user_id.employee_id:
			raise UserError("No se encontro un responsable para la session.")
		
		advance_wizard = self.env['vta.advance.wizard'].create(
			{
				'session_id': self.id,
				'cashier_id': self.user_id.employee_id.id,
				'request_user_id': self.env.user.id,
			}
		)
		# if advance_wizard.order_ids:
		advance_wizard._onchage_session()
		advance_wizard.generate_advance()
		# return {
		# 	'name': 'Cargar Avance por Incidencia',
		# 	'type': 'ir.actions.act_window',
		# 	'res_model': 'vta.advance.wizard',
		# 	'view_mode': 'form',
		# 	'target': 'new',
		# 	'context': {
		# 		'default_session_id': self.id,
		# 		'default_cashier_id': self.user_id.employee_id.id,
		# 		'default_request_user_id': self.env.user.id,
		# 	}
		# }


class PosSessionDenominationLine(models.Model):
	_inherit = 'pos.denomination.load.mixing'
	_name = "pos.session.denomination.line"
	_description = "Pos Denomination lines"

	session_id = fields.Many2one('pos.session', string="Pos session")

	@api.depends('session_id', 'qty')
	def _compute_amount_total(self):
		super()._compute_amount_total()