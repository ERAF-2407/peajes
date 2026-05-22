# -*- coding: utf-8 -*-
# Part of BrowseInfo. See LICENSE file for full copyright and licensing details.

from collections import defaultdict

from odoo import models,fields,api,_
from odoo.exceptions import AccessError, UserError, ValidationError
from datetime import datetime,timedelta,date
from odoo.tools import float_is_zero


class PosConfigInherit(models.Model):
	_inherit = "pos.config"

	multi_currency = fields.Boolean(string="Enable Multi Currency")
	curr_conv = fields.Boolean(string="Enable Multi Currency Conversation")
	selected_currency = fields.Many2many("res.currency",string= "pos")
	force_currency_move = fields.Boolean(string= "POS move Currency")
	force_move_currency_id = fields.Many2one("res.currency",string= "POS move Currency")


class CurrencyInherit(models.Model):
	_inherit = "res.currency"

	rate_in_company_currency = fields.Float(compute='_compute_company_currency_rate', string='Company Currency Rate', digits=0)

	def _compute_company_currency_rate(self):
		company = self.env['res.company'].browse(self._context.get('company_id')) or self.env.company
		company_currency = company.currency_id
		for currency in self:
			price = currency.rate
			if company_currency.id != currency.id:
				new_rate = (price) * (company_currency.rate/currency.rate)
				price = round(new_rate,6)
			else:
				price = 1
			currency.rate_in_company_currency = price

class ExchangeRate(models.Model):
	_name="currency.rate"

	currency_id = fields.Many2one("res.currency",string="Currency")
	symbol = fields.Char(related="currency_id.symbol", string="currency symbol")
	date = fields.Datetime(string="current Date",default =datetime.today())
	rate = fields.Float(related="currency_id.rate",string="Exchange Rate")
	pos = fields.Many2one("pos.config")

class ExchangeRate(models.Model):
	_inherit="pos.payment"

	account_currency = fields.Float("Amount currency")
	currency = fields.Char("currency")
	currency_payment_id = fields.Many2one('res.currency', string='Currency')

class ExchangeRate(models.Model):
	_inherit="account.bank.statement.line"

	account_currency = fields.Monetary("Amount currency")
	currency = fields.Char("currency")

class PosOrder(models.Model):
	_inherit = "pos.order"

	cur_id = fields.Many2one("res.currency")

	@api.model
	def _payment_fields(self, order, ui_paymentline):
		res = super(PosOrder, self)._payment_fields(order, ui_paymentline)
		res.update({
				'currency_payment_id': ui_paymentline['currency_id'] or False,
				'amount': ui_paymentline['amount'] or 0.0,
				'account_currency': ui_paymentline['currency_amount'] or 0.0,
				'currency' : ui_paymentline['currency_name'] or '',
			})
		return res

	def _process_payment_lines(self, pos_order, order, pos_session, draft):
		"""Create account.bank.statement.lines from the dictionary given to the parent function.

		If the payment_line is an updated version of an existing one, the existing payment_line will first be
		removed before making a new one.
		:param pos_order: dictionary representing the order.
		:type pos_order: dict.
		:param order: Order object the payment lines should belong to.
		:type order: pos.order
		:param pos_session: PoS session the order was created in.
		:type pos_session: pos.session
		:param draft: Indicate that the pos_order is not validated yet.
		:type draft: bool.
		"""
		prec_acc = order.pricelist_id.currency_id.decimal_places

		order_bank_statement_lines= self.env['pos.payment'].search([('pos_order_id', '=', order.id)])
		order_bank_statement_lines.unlink()
		for payments in pos_order['statement_ids']:
			if not float_is_zero(payments[2]['amount'], precision_digits=prec_acc):
				order.add_payment(self._payment_fields(order, payments[2]))

		order.amount_paid = sum(order.payment_ids.mapped('amount'))

		if not draft and not float_is_zero(pos_order['amount_return'], prec_acc):
			cash_payment_method = pos_session.payment_method_ids.filtered('is_cash_count')[:1]
			if not cash_payment_method:
				raise UserError(_("No cash statement found for this session. Unable to record returned cash."))
			
			return_amount = 0
			if pos_order['currency_amount'] and  pos_order['currency_symbol']:
				session_currency = order.pricelist_id.currency_id
				ordr_currency = self.env['res.currency'].search([('name','=',pos_order['currency_name'])])
				if ordr_currency  != session_currency:
					return_amount = session_currency._convert(pos_order['amount_return'], ordr_currency, order.company_id, order.date_order)
			

			return_payment_vals = {
				'name': _('return'),
				'pos_order_id': order.id,
				'amount': -pos_order['amount_return'],
				'payment_date': fields.Date.context_today(self),
				'payment_method_id': cash_payment_method.id,
				'account_currency': -return_amount or 0.0,
				'currency' : pos_order['currency_name'] or '',
			}
			order.add_payment(return_payment_vals)


class PosSession(models.Model):
	_inherit = "pos.session"


	def action_pos_session_closing_control(self):
		'''
		Este metodo se usa para cambiar el comportamiento del cierre de la sesión y enviar el monto de importe moneda
		y la moneda para los asientos contables de la sesión.
		:return:
		'''
		res = super(PosSession, self).action_pos_session_closing_control()
		return res

	# def _create_account_move(self):
		""" Create account.move and account.move.line records for this session.

        Side-effects include:
            - setting self.move_id to the created account.move record
            - creating and validating account.bank.statement for cash payments
            - reconciling cash receivable lines, invoice receivable lines and stock output lines
        """
		# journal = self.config_id.journal_id
		# # Passing default_journal_id for the calculation of default currency of account move
		# # See _get_default_currency in the account/account_move.py.
		# account_move = self.env['account.move'].with_context(default_journal_id=journal.id).create({
		# 	'journal_id': journal.id,
		# 	'date': fields.Date.context_today(self),
		# 	'ref': self.name,
		# })
		# self.write({'move_id': account_move.id})
		#
		# data = {}
		# data = self._accumulate_amounts(data)
		# print ('_accumulate_amounts')
		# print (data)
		# data = self._create_non_reconciliable_move_lines(data)
		# print ('_create_non_reconciliable_move_lines')
		# print(data)
		# data = self._create_cash_statement_lines_and_cash_move_lines(data)
		# print('_create_cash_statement_lines_and_cash_move_lines')
		# print(data)
		# data = self._create_invoice_receivable_lines(data)
		# print('_create_invoice_receivable_lines')
		# print(data)
		# data = self._create_stock_output_lines(data)
		# print('_create_stock_output_lines')
		# print(data)
		# data = self._create_extra_move_lines(data)
		# print('_create_extra_move_lines')
		# print(data)
		# data = self._create_balancing_line(data)
		# print('_create_balancing_line')
		# print(data)
		# data = self._reconcile_account_move_lines(data)
		# print('_reconcile_account_move_lines')
		# print(data)
		# # print (x)

	def _accumulate_amounts(self, data):
		# Accumulate the amounts for each accounting lines group
		# Each dict maps `key` -> `amounts`, where `key` is the group key.
		# E.g. `combine_receivables` is derived from pos.payment records
		# in the self.order_ids with group key of the `payment_method_id`
		# field of the pos.payment record.
		amounts = lambda: {'amount': 0.0, 'amount_converted': 0.0}
		tax_amounts = lambda: {'amount': 0.0, 'amount_converted': 0.0, 'base_amount': 0.0,
							   'base_amount_converted': 0.0}
		split_receivables = defaultdict(amounts)
		split_receivables_cash = defaultdict(amounts)
		combine_receivables = defaultdict(amounts)
		combine_receivables_cash = defaultdict(amounts)
		invoice_receivables = defaultdict(amounts)
		sales = defaultdict(amounts)
		taxes = defaultdict(tax_amounts)
		stock_expense = defaultdict(amounts)
		stock_output = defaultdict(amounts)
		# Track the receivable lines of the invoiced orders' account moves for reconciliation
		# These receivable lines are reconciled to the corresponding invoice receivable lines
		# of this session's move_id.
		order_account_move_receivable_lines = defaultdict(lambda: self.env['account.move.line'])
		rounded_globally = self.company_id.tax_calculation_rounding_method == 'round_globally'
		for order in self.order_ids:
			# Combine pos receivable lines
			# Separate cash payments for cash reconciliation later.
			for payment in order.payment_ids:
				if payment.currency_payment_id:
					amount, date = payment.account_currency, payment.payment_date
				else:
					amount, date = payment.amount, payment.payment_date
				if payment.payment_method_id.split_transactions:
					if payment.payment_method_id.is_cash_count:
						if payment.currency_payment_id and payment.currency_payment_id != self.currency_id:
							split_receivables_cash[payment] = self._update_amounts_payment_currency(split_receivables_cash[payment],
																				   {'amount': amount}, date, payment.currency_payment_id)
						else:
							split_receivables_cash[payment] = self._update_amounts(split_receivables_cash[payment],
																			   {'amount': amount}, date)
					else:
						if payment.currency_payment_id and payment.currency_payment_id != self.currency_id:
							split_receivables[payment] = self._update_amounts_payment_currency(split_receivables[payment],
																			  {'amount': amount}, date, payment.currency_payment_id)
						else:
							split_receivables[payment] = self._update_amounts(split_receivables[payment],
																		  {'amount': amount}, date)
				else:
					key = payment.payment_method_id
					if payment.payment_method_id.is_cash_count:
						if payment.currency_payment_id and payment.currency_payment_id != self.currency_id:
							combine_receivables_cash[key] = self._update_amounts_payment_currency(combine_receivables_cash[key],
																				 {'amount': amount}, date, payment.currency_payment_id)
						else:
							combine_receivables_cash[key] = self._update_amounts(combine_receivables_cash[key],
																				 {'amount': amount}, date)
					else:
						if payment.currency_payment_id and payment.currency_payment_id != self.currency_id:
							combine_receivables[key] = self._update_amounts_payment_currency(combine_receivables[key],
																			{'amount': amount}, date, payment.currency_payment_id)
						else:
							combine_receivables[key] = self._update_amounts(combine_receivables[key],
																							 {'amount': amount}, date, False)
			if order.is_invoiced:
				# Combine invoice receivable lines
				key = order.partner_id
				invoice_receivables[key] = self._update_amounts(invoice_receivables[key],
																{'amount': order._get_amount_receivable()},
																order.date_order)
				# side loop to gather receivable lines by account for reconciliation
				for move_line in order.account_move.line_ids.filtered(
						lambda aml: aml.account_id.internal_type == 'receivable' and not aml.reconciled):
					order_account_move_receivable_lines[move_line.account_id.id] |= move_line
			else:
				order_taxes = defaultdict(tax_amounts)
				for order_line in order.lines:
					line = self._prepare_line(order_line)
					# Combine sales/refund lines
					sale_key = (
						# account
						line['income_account_id'],
						# sign
						-1 if line['amount'] < 0 else 1,
						# for taxes
						tuple((tax['id'], tax['account_id'], tax['tax_repartition_line_id']) for tax in
							  line['taxes']),
						line['base_tags'],
					)
					sales[sale_key] = self._update_amounts(sales[sale_key], {'amount': line['amount']},
														   line['date_order'])
					# Combine tax lines
					for tax in line['taxes']:
						tax_key = (
						tax['account_id'], tax['tax_repartition_line_id'], tax['id'], tuple(tax['tag_ids']))
						order_taxes[tax_key] = self._update_amounts(
							order_taxes[tax_key],
							{'amount': tax['amount'], 'base_amount': tax['base']},
							tax['date_order'],
							round=not rounded_globally
						)
				for tax_key, amounts in order_taxes.items():
					if rounded_globally:
						amounts = self._round_amounts(amounts)
					for amount_key, amount in amounts.items():
						taxes[tax_key][amount_key] += amount

				if self.company_id.anglo_saxon_accounting and order.picking_id.id:
					# Combine stock lines
					order_pickings = self.env['stock.picking'].search([
						'|',
						('origin', '=', '%s - %s' % (self.name, order.name)),
						('id', '=', order.picking_id.id)
					])
					stock_moves = self.env['stock.move'].search([
						('picking_id', 'in', order_pickings.ids),
						('company_id.anglo_saxon_accounting', '=', True),
						('product_id.categ_id.property_valuation', '=', 'real_time')
					])
					for move in stock_moves:
						exp_key = move.product_id.property_account_expense_id or move.product_id.categ_id.property_account_expense_categ_id
						out_key = move.product_id.categ_id.property_stock_account_output_categ_id
						amount = -sum(move.sudo().stock_valuation_layer_ids.mapped('value'))
						stock_expense[exp_key] = self._update_amounts(stock_expense[exp_key], {'amount': amount},
																	  move.picking_id.date,
																	  force_company_currency=True)
						stock_output[out_key] = self._update_amounts(stock_output[out_key], {'amount': amount},
																	 move.picking_id.date,
																	 force_company_currency=True)

				# Increasing current partner's customer_rank
				partners = (order.partner_id | order.partner_id.commercial_partner_id)
				partners._increase_rank('customer_rank')

		MoveLine = self.env['account.move.line'].with_context(check_move_validity=False)

		data.update({
			'taxes': taxes,
			'sales': sales,
			'stock_expense': stock_expense,
			'split_receivables': split_receivables,
			'combine_receivables': combine_receivables,
			'split_receivables_cash': split_receivables_cash,
			'combine_receivables_cash': combine_receivables_cash,
			'invoice_receivables': invoice_receivables,
			'stock_output': stock_output,
			'order_account_move_receivable_lines': order_account_move_receivable_lines,
			'MoveLine': MoveLine
		})
		return data

	def _update_amounts(self, old_amounts, amounts_to_add, date, round=True, force_company_currency=False):
		"""Responsible for adding `amounts_to_add` to `old_amounts` considering the currency of the session.

            old_amounts {                                                       new_amounts {
                amount                         amounts_to_add {                     amount
                amount_converted        +          amount               ->          amount_converted
               [base_amount                       [base_amount]                    [base_amount
                base_amount_converted]        }                                     base_amount_converted]
            }                                                                   }

        NOTE:
            - Notice that `amounts_to_add` does not have `amount_converted` field.
                This function is responsible in calculating the `amount_converted` from the
                `amount` of `amounts_to_add` which is used to update the values of `old_amounts`.
            - Values of `amount` and/or `base_amount` should always be in session's currency [1].
            - Value of `amount_converted` should be in company's currency

        [1] Except when `force_company_currency` = True. It means that values in `amounts_to_add`
            is in company currency.

        :params old_amounts dict:
            Amounts to update
        :params amounts_to_add dict:
            Amounts used to update the old_amounts
        :params date date:
            Date used for conversion
        :params round bool:
            Same as round parameter of `res.currency._convert`.
            Defaults to True because that is the default of `res.currency._convert`.
            We put it to False if we want to round globally.
        :params force_company_currency bool:
            If True, the values in amounts_to_add are in company's currency.
            Defaults to False because it is only used to anglo-saxon lines.

        :return dict: new amounts combining the values of `old_amounts` and `amounts_to_add`.
        """
		# make a copy of the old amounts
		if self.config_id.force_currency_move:
			new_amounts = {**old_amounts}
			# print ('amounts_to_add')
			# print (amounts_to_add)
			amount_converted = amounts_to_add.get('amount')
			amount = self.company_id.currency_id._convert(amount_converted, self.config_id.force_move_currency_id, self.company_id, date,
														  round=round)
			# print ('Bs')
			# print (amount_converted)
			# print ('$')
			# print (amount)

			# update amount and amount converted
			new_amounts['amount'] += amount
			new_amounts['amount_converted'] += amount_converted

			# consider base_amount if present
			if not amounts_to_add.get('base_amount') == None:
				base_amount_converted = amounts_to_add.get('base_amount')
				base_amount = self.company_id.currency_id._convert(base_amount_converted, self.config_id.force_move_currency_id, self.company_id,
																   date, round=round)

				# update base_amount and base_amount_converted
				new_amounts['base_amount'] += base_amount
				new_amounts['base_amount_converted'] += base_amount_converted
			# print ('new_amounts')
			# print (new_amounts)
			return new_amounts
		else:
			return super(PosSession, self)._update_amounts(old_amounts, amounts_to_add, date, round, force_company_currency)

	def _update_amounts_payment_currency(self, old_amounts, amounts_to_add, date, currency_id, round=True, force_company_currency=False):
		"""Responsible for adding `amounts_to_add` to `old_amounts` considering the currency of the session.

            old_amounts {                                                       new_amounts {
                amount                         amounts_to_add {                     amount
                amount_converted        +          amount               ->          amount_converted
               [base_amount                       [base_amount]                    [base_amount
                base_amount_converted]        }                                     base_amount_converted]
            }                                                                   }

        NOTE:
            - Notice that `amounts_to_add` does not have `amount_converted` field.
                This function is responsible in calculating the `amount_converted` from the
                `amount` of `amounts_to_add` which is used to update the values of `old_amounts`.
            - Values of `amount` and/or `base_amount` should always be in session's currency [1].
            - Value of `amount_converted` should be in company's currency

        [1] Except when `force_company_currency` = True. It means that values in `amounts_to_add`
            is in company currency.

        :params old_amounts dict:
            Amounts to update
        :params amounts_to_add dict:
            Amounts used to update the old_amounts
        :params date date:
            Date used for conversion
        :params round bool:
            Same as round parameter of `res.currency._convert`.
            Defaults to True because that is the default of `res.currency._convert`.
            We put it to False if we want to round globally.
        :params force_company_currency bool:
            If True, the values in amounts_to_add are in company's currency.
            Defaults to False because it is only used to anglo-saxon lines.

        :return dict: new amounts combining the values of `old_amounts` and `amounts_to_add`.
        """
		# make a copy of the old amounts
		new_amounts = {**old_amounts}

		amount = amounts_to_add.get('amount')
		amount_converted = currency_id._convert(amount, self.company_id.currency_id, self.company_id, date, round=round)

		# update amount and amount converted
		new_amounts['amount'] += amount
		new_amounts['amount_converted'] += amount_converted

		# consider base_amount if present
		if not amounts_to_add.get('base_amount') == None:
			base_amount = amounts_to_add.get('base_amount')
			base_amount_converted = currency_id._convert(base_amount, self.company_id.currency_id, self.company_id, date, round=round)

			# update base_amount and base_amount_converted
			new_amounts['base_amount'] += base_amount
			new_amounts['base_amount_converted'] += base_amount_converted

		return new_amounts

	def _validate_session(self):
		self.ensure_one()
		if self.state == 'closed':
			raise UserError(_('This session is already closed.'))
		self._check_if_no_draft_orders()
		# Users without any accounting rights won't be able to create the journal entry. If this
		# case, switch to sudo for creation and posting.
		sudo = False
		try:
			self._create_account_move()
		except AccessError as e:
			if self.user_has_groups('point_of_sale.group_pos_user'):
				sudo = True
				self.sudo()._create_account_move()
			else:
				raise e
		if self.move_id.line_ids:
			self.move_id.post() if not sudo else self.move_id.sudo().post()
			# Set the uninvoiced orders' state to 'done'
			self.env['pos.order'].search([('session_id', '=', self.id), ('state', '=', 'paid')]).write(
				{'state': 'done'})
		else:
			# The cash register needs to be confirmed for cash diffs
			# made thru cash in/out when sesion is in cash_control.
			if self.config_id.cash_control:
				self.cash_register_id.button_confirm_bank()
			self.move_id.unlink() if not sudo else self.move_id.sudo().unlink()
		
		self.write({'state': 'closed'})
		return {
			'type': 'ir.actions.client',
			'name': 'Point of Sale Menu',
			'tag': 'reload',
			'params': {'menu_id': self.env.ref('point_of_sale.menu_point_root').id},
		}

	def _debit_amounts(self, partial_move_line_vals, amount, amount_converted, force_company_currency=False):
		""" `partial_move_line_vals` is completed by `debit`ing the given amounts.

        See _credit_amounts docs for more details.
        """
		if self.config_id.force_currency_move:
			print ('acaaaaaaa')
			print ('acaaaaaaa')
			additional_field = {
				'amount_currency': amount,
				'currency_id': self.config_id.force_move_currency_id.id,
			}
		elif self.is_in_company_currency or force_company_currency:
			additional_field = {}
		else:
			additional_field = {
				'amount_currency': amount,
				'currency_id': self.currency_id.id,
			}
		return {
			'debit': amount_converted if amount_converted > 0.0 else 0.0,
			'credit': -amount_converted if amount_converted < 0.0 else 0.0,
			**partial_move_line_vals,
			**additional_field,
		}

	def _credit_amounts(self, partial_move_line_vals, amount, amount_converted, force_company_currency=False):
		""" `partial_move_line_vals` is completed by `credit`ing the given amounts.

        NOTE Amounts in PoS are in the currency of journal_id in the session.config_id.
        This means that amount fields in any pos record are actually equivalent to amount_currency
        in account module. Understanding this basic is important in correctly assigning values for
        'amount' and 'amount_currency' in the account.move.line record.

        :param partial_move_line_vals dict:
            initial values in creating account.move.line
        :param amount float:
            amount derived from pos.payment, pos.order, or pos.order.line records
        :param amount_converted float:
            converted value of `amount` from the given `session_currency` to company currency

        :return dict: complete values for creating 'amount.move.line' record
        """
		if self.config_id.force_currency_move:
			print('acaaaaaaa')
			print('acaaaaaaa')
			additional_field = {
				'amount_currency': -amount,
				'currency_id': self.config_id.force_move_currency_id.id,
			}
		elif self.is_in_company_currency or force_company_currency:
			additional_field = {}
		else:
			additional_field = {
				'amount_currency': -amount,
				'currency_id': self.currency_id.id,
			}
		return {
			'debit': -amount_converted if amount_converted < 0.0 else 0.0,
			'credit': amount_converted if amount_converted > 0.0 else 0.0,
			**partial_move_line_vals,
			**additional_field,
		}


class PosPaymentMethod(models.Model):
	_inherit='pos.payment.method'

	#fields
	currency_id = fields.Many2one(string='Currency', comodel_name='res.currency', default=lambda self: self.receivable_account_id.currency_id)