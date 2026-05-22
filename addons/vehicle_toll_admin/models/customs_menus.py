# python
import logging
import xml.etree.ElementTree as ET

# odoo
from odoo import fields, models, api, _
from odoo.addons.vehicle_toll_admin.scripts import utils
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class CustomMenu(models.Model):
	_inherit = 'base.custom.menu'

	# computes
	@api.depends('groups')
	def _compute_visible(self):
		''' Compute when a menu is visible or not base his groups and actions.visible
			elements.
		'''
		res = super()._compute_visible()
		if self.env['res.config.settings'].remote_mode():
			menu_hiddes = [
				self.env.ref('vehicle_toll_admin.custom_menu_treasury').id,
				self.env.ref('vehicle_toll_admin.custom_menu_pos').id,
				self.env.ref('vehicle_toll_admin.custom_menu_report').id,
				self.env.ref('vehicle_toll_admin.custom_menu_sync').id,
				self.env.ref('vehicle_toll_admin.custom_menu_pos_analytic').id,
			]
			for menu in self.filtered(lambda m: m.visible):
				if menu.id in menu_hiddes:
					menu.visible = False
		return res

	def action_form_create_user(self):
		return self.action_form('vehicle_toll_admin.vta_res_users_act_window', 'vehicle_toll_admin.vta_res_users_form_view')

	def action_pos_order_today(self):
		action = self.action_read('point_of_sale.action_pos_pos_form')
		action['name'] = _(f'Cobros del dia {fields.Date.today()}')
		action['domain'] = utils.get_today_domain(self, 'date_order')
		action['context'] = {}
		return action

	def action_pos_order_user_filtered(self):
		action = self.action_read('point_of_sale.action_pos_pos_form')
		user = self.env.user
		if user.has_group("vehicle_toll_admin.show_all_data"):
			return action
		action['name'] = _(f'Cobros del usuario {user.name}')
		action['domain'] = [('pos_advance_id.request_user_id', '=', user.id)]
		return action
	
	def action_pos_payment_today(self):
		action = self.action_read('point_of_sale.action_pos_payment_form')
		action['name'] = _(f'Pagos del dia {fields.Date.today()}')
		action['domain'] = utils.get_today_domain(self, 'payment_date')
		action['context'] = {'search_default_group_by_payment_method': 1}
		return action
	
	def action_pos_payment_user_filtered(self):
		action = self.action_read('vehicle_toll_admin.vta_pos_payment_sql_action')
		user = self.env.user
		if user.has_group("vehicle_toll_admin.show_all_data"):
			return action
		action['name'] = _(f'Pagos del usuario {user.name}')
		action['domain'] = [('request_user_id', '=', user.id)]
		action['context'] = {
            'search_default_grp_date': 1,
            'search_default_group_by_payment_method': 1,
			'search_default_current_month': 1,
        }
		return action
	
	def action_pos_payment_today_exonerated(self):
		exonerated = self.env.ref('vehicle_toll_admin.vta_exonerated_payment_method')
		action = self.action_pos_payment_today()
		action['name'] = _(f'Exoneraciones del dia {fields.Date.today()}')
		action['domain'].append(('payment_method_id', '=', exonerated.id))
		action['context'] = {}
		return action

	def action_pos_payment_today_advances(self):
		action = self.action_read('vehicle_toll_admin.pos_advance_action_window')
		action['name'] = _(f'Avances del dia {fields.Date.today()}')
		action['domain'] = utils.get_today_domain(self, 'create_date')
		action['context'] = {}
		return action

	def action_pos_payment_users_advances(self):
		action = self.action_read('vehicle_toll_admin.pos_advance_action_window')
		user = self.env.user
		if user.has_group("vehicle_toll_admin.show_all_data"):
			return action
		action['name'] = _(f'Advances solicitados por {user.name}')
		action['domain'] = [('request_user_id', '=', user.id)]
		action['context'] = {}
		return action
	
	def action_pos_session_today_closures(self):
		action = self.action_read('point_of_sale.action_pos_session')
		action['name'] = _(f'Cierres del dia {fields.Date.today()}')
		action['domain'] = utils.get_today_domain(self, 'create_date')
		action['context'] = {}
		return action
		
	def action_pos_session_users_filter(self):
		action = self.action_read('point_of_sale.action_pos_session')
		return action	
	
		user = self.env.user
		if user.has_group("vehicle_toll_admin.show_all_data"):
			return action
		action['name'] = _(f'Sessiones por {user.name}')
		action['domain'] = [('responsible_user_id', '=', user.id)]
		action['context'] = {}
		return action
	
	def action_res_bank_views(self):
		action = self.action_read('base.action_res_bank_form')
		return action
	
	def action_form_master_server(self):
		return self.action_form('base_synchro.action_base_synchro_server_tree', 'base_synchro.view_base_synchro_server_form', 'vehicle_toll_admin.base_remote_synchro_server')

	def action_form_data_warehouse(self):
		return self.action_form('base_synchro.action_base_synchro_server_tree', 'base_synchro.view_base_synchro_server_form', 'vehicle_toll_admin.data_warehouse')

	def action_form_company(self):
		if self.env['res.config.settings'].remote_mode():
			return self.action_read('base.action_res_company_form')
		return self.action_form('base.action_res_company_form', 'base.view_company_form', self.env.company.id)			

	def action_form_cron_sync_all(self):
		return self.action_form('base.ir_cron_act', 'base.ir_cron_view_form', 'vehicle_toll_admin.cron_all_data_sync')

	def action_form_cron_sync_wallet(self):
		return self.action_form('base.ir_cron_act', 'base.ir_cron_view_form', 'vehicle_toll_admin.cron_wallets_sync')
	
	def action_form_cron_sync_wallet_prepaid(self):
		return self.action_form('base.ir_cron_act', 'base.ir_cron_view_form', 'vehicle_toll_admin.cron_wallets_prepaid_sync')

	def action_form_cron_sync_send_follow(self):
		return self.action_form('base.ir_cron_act', 'base.ir_cron_view_form', 'vehicle_toll_admin.cron_payment_follow_send_sync')
	
	def action_custom_open_ui(self):
		current = self.env['pos.config'].current()
		if not current:
			raise UserError(_('Not session active'))
		
		# open_session_cb # nueva
		# open_ui # reanudar
		current = current.with_context(want_open=True)
		if current.current_session_id and current.current_session_id.state == 'opened':
			return current.open_ui()
		return current.open_session_cb()


class CustomAction(models.Model):
	_inherit = 'base.custom.action'
	
	
	# computes
	@api.depends('groups')
	def _compute_visible(self):
		''' Compute when a action is visible or not base his groups and actions.visible
			elements.
		'''
		res = super()._compute_visible()
		if self.env['res.config.settings'].remote_mode():
			action_hide = [
				self.env.ref('vehicle_toll_admin.custom_menu_wallet_recharge').id,
				self.env.ref('vehicle_toll_admin.custom_menu_wallet_instance_list').id,
				self.env.ref('vehicle_toll_admin.custom_menu_users_administrator_card').id,
				self.env.ref('vehicle_toll_admin.custom_menu_pos_turn').id,
				self.env.ref('vehicle_toll_admin.custom_menu_vta_deposits').id,
				self.env.ref('vehicle_toll_admin.custom_menu_prepaid_card_sales').id,
				self.env.ref('vehicle_toll_admin.custom_menu_view_prepaid_card_sales').id,
				self.env.ref('vehicle_toll_admin.custom_menu_admin_user_create').id,
			]
		else:
			action_hide = [
				self.env.ref('vehicle_toll_admin.custom_menu_wallet_prepaid_recharge').id,
				self.env.ref('vehicle_toll_admin.custom_menu_masive_payments').id,
			]

		if action_hide:
			for action in self.filtered(lambda a: a.visible):
				if action.id in action_hide:
					action.visible = False		
		return res

	def compute_preference_text(self):
		return f'<span>{self.env.user._get_full_name()}</span>'
	
	def compute_today_amount_text(self):
		domain = utils.get_today_domain(self, 'payment_date')
		amount = utils.format_currency(
			sum(self.env['pos.payment'].search(domain).mapped('amount'))
		)
		currency = self.env.ref('base.VEF').symbol
		text = _('Hoy')
		return f'''
			<span>
				<span>{amount} {currency}</span>
				<span style="text-transform:none;font-size:14px;">({text})</span>
			</span>
		'''

	def compute_analytic_text(self):
		domain = [('payment_date', 'like', fields.Datetime.now().strftime('%Y-%m'))]
		amount = utils.format_currency(
			sum(self.env['pos.payment'].search(domain).mapped('amount'))
		)
		currency = self.env.ref('base.VEF').symbol
		text = _('Este mes')
		return f'''
			<span>
				<span>{amount} {currency}</span>
				<span style="text-transform:none;font-size:14px;">({text})</span>
			</span>
		'''
	
	def compute_toll_text(self):
		if self.env['res.config.settings'].remote_mode():
			text = 'Peajes'
		else:
			text = self.env.company.partner_id.name.lower().replace('peaje', '').strip()

		parent = ET.Element('span')

		props = self.read(['icon', 'role_icon'])[0]
		props.update({'type': 'object', 'call': 'action_form_company', 'classes': 'bg-white'})
		button = self.render_button(props, False)
		parent.append(button)

		p = ET.Element('p')
		p.text = text
		parent.append(p)
		
		return ET.tostring(parent, encoding='utf-8')

	# def get_my_active_channel(self):
	# 	current = self.env['pos.config'].current()
	# 	if not current:
	# 		return f'<span>{_("No has sido asignado a ningun canal")}</span>'

	# 	parent = ET.Element('span')

	# 	props = self.read(['icon', 'role_icon'])[0]
	# 	props.update({'type': 'object', 'call': 'action_custom_open_ui', 'classes': 'bg-white'})
	# 	button = self.render_button(props, False)
	# 	parent.append(button)

	# 	p = ET.Element('p')
	# 	p.text = current.name
	# 	parent.append(p)
		
	# 	return ET.tostring(parent, encoding='utf-8')
