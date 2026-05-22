# -*- coding: utf-8 -*-
from odoo import models, fields, api
from odoo.exceptions import ValidationError
import logging
logging.basicConfig(filename="std.log", format='%(asctime)s %(message)s', filemode='w')
logger=logging.getLogger()

class AccountMoveExt(models.Model):
    _inherit = "account.move"

    show_update_pricelist = fields.Boolean(string='show update prices', default=False)
    show_update_pricelist_force = fields.Boolean(string='show update prices Force', default=False)
    exchange_rate = fields.Float(digits=(12, 4), compute=False)

    @api.onchange('date', 'invoice_date', 'currency_id', 'journal_id')
    def _onchange_rate_fields(self):
        date = self.invoice_date or self.date

        if not self.currency_id:
            return
        rate = self.env['res.currency.rate'].search([('currency_id', '=', self.currency_id.id), ('name', '=', date)], limit=1)

        if self.journal_id and self.journal_id.rate_type == 'sale':
            self.exchange_rate = rate.sell_rate
        elif self.journal_id and self.journal_id.rate_type == 'buy':
            self.exchange_rate = rate.buy_rate

        if self.is_invoice(include_receipts=True):
            company_currency = self.company_id.currency_id
            has_foreign_currency = self.currency_id and self.currency_id != company_currency

            for line in self._get_lines_onchange_currency():
                new_currency = has_foreign_currency and self.currency_id
                line.currency_id = new_currency
                line.rate = self.exchange_rate
                line._onchange_currency()
        else:
            self.line_ids.write({'rate': self.exchange_rate})
            self.line_ids._onchange_currency()

    def update_prices(self):
        for line in self.invoice_line_ids:
            line.with_context(check_move_validity=False).update_balnce(currency=self.currency_id, company=self.company_id)

        self.with_context(check_move_validity=False)._onchange_invoice_line_ids()
        for line in self.line_ids:
            line.with_context(check_move_validity=False)._onchange_currency()

        self.show_update_pricelist = False

    @api.onchange('invoice_line_ids')
    def _onchange_invoice_line_ids_ext(self):
        self.show_update_pricelist = True

    @api.onchange('currency_id')
    def _onchange_currency_id(self):
        if self.invoice_line_ids and self.currency_id and self._origin.currency_id != self.currency_id:
            self.show_update_pricelist = True
        else:
            self.show_update_pricelist = False

    @api.onchange('date', 'currency_id')
    def _onchange_currency(self):
        pass

    def action_invoice_register_payment(self):
        return self.env['account.payment']\
            .with_context(active_ids=self.ids, active_model='account.move', active_id=self.id, default_rate=self.exchange_rate)\
            .action_register_payment()

    @api.onchange('exchange_rate')
    def _onchange_exchange_rate(self):
        if not self.currency_id:
            return
        if self.is_invoice(include_receipts=True):
            company_currency = self.company_id.currency_id
            has_foreign_currency = self.currency_id and self.currency_id != company_currency

            for line in self._get_lines_onchange_currency():
                new_currency = has_foreign_currency and self.currency_id
                line.currency_id = new_currency
                line.rate = self.exchange_rate
                logger.info(line.rate)
                logger.info(line.rate)
                logger.info(line.rate)
                line._onchange_currency()
        else:
            self.line_ids._onchange_currency()

class AccountMoveLineExt(models.Model):
    _inherit = "account.move.line"

    def update_balnce(self, currency, company):
        for line in self:
            if not line.product_id or line.display_type in ('line_section', 'line_note'):
                continue
            line.price_unit = line.product_id.currency_id._convert(line.product_id.lst_price, currency, company, fields.Date.context_today(self))

    @api.model
    def _get_fields_onchange_subtotal_model(self, price_subtotal, move_type, currency, company, date):
        ''' This method is used to recompute the values of 'amount_currency', 'debit', 'credit' due to a change made
        in some business fields (affecting the 'price_subtotal' field).

        :param price_subtotal:  The untaxed amount.
        :param move_type:       The type of the move.
        :param currency:        The line's currency.
        :param company:         The move's company.
        :param date:            The move's date.
        :return:                A dictionary containing 'debit', 'credit', 'amount_currency'.
        '''
        if move_type in self.move_id.get_outbound_types():
            sign = 1
        elif move_type in self.move_id.get_inbound_types():
            sign = -1
        else:
            sign = 1
        price_subtotal *= sign

        if self.move_id.exchange_rate != 0.0 and round(1/self.move_id.exchange_rate, 10) != round(currency.rate, 10):
            balance = company.currency_id.rate * price_subtotal / (1/self.move_id.exchange_rate)
            logger.info("Necesito Descansar")
            logger.info("Necesito Descansar")
            logger.info("Necesito Descansar")
            logger.info("Necesito Descansar")
            logger.info("Necesito Descansar")
            return {
                'amount_currency': price_subtotal,
                'debit': balance > 0.0 and balance or 0.0,
                'credit': balance < 0.0 and -balance or 0.0,
            }
        else:
            if currency and currency != company.currency_id:
                # Multi-currencies.
                balance = currency._convert(price_subtotal, company.currency_id, company, date)
                return {
                    'amount_currency': price_subtotal,
                    'debit': balance > 0.0 and balance or 0.0,
                    'credit': balance < 0.0 and -balance or 0.0,
                }
            else:
                # Single-currency.
                return {
                    'amount_currency': 0.0,
                    'debit': price_subtotal > 0.0 and price_subtotal or 0.0,
                    'credit': price_subtotal < 0.0 and -price_subtotal or 0.0,
                }

    @api.onchange('quantity', 'discount', 'price_unit', 'tax_ids')
    def _onchange_price_subtotal(self):
        for line in self:
            if not line.move_id.is_invoice(include_receipts=True):
                continue

            line.update(line._get_price_total_and_subtotal())
            # line.update(line._get_fields_onchange_subtotal())

    def update_balnce(self, currency, company):
        for line in self:
            if not line.product_id or line.display_type in ('line_section', 'line_note'):
                continue
            line.price_unit = line.product_id.currency_id._convert(line.product_id.lst_price, currency, company, fields.Date.context_today(self))

    def _recompute_debit_credit_from_amount_currency(self):
        for line in self:
            # Recompute the debit/credit based on amount_currency/currency_id and date.

            company_currency = line.account_id.company_id.currency_id
            balance = line.amount_currency
            if line.currency_id and company_currency and line.currency_id != company_currency:
                if line.move_id.exchange_rate != 0.0 and round(1 / line.move_id.exchange_rate, 10) != round(line.currency_id.rate, 10):
                    balance = company_currency.rate * balance * line.move_id.exchange_rate
                else:
                    balance = line.currency_id._convert(balance, company_currency, line.account_id.company_id, line.move_id.date or fields.Date.today())
                line.debit = balance > 0 and balance or 0.0
                line.credit = balance < 0 and -balance or 0.0

    @api.onchange('product_uom_id')
    def _onchange_uom_id(self):
        ''' Recompute the 'price_unit' depending of the unit of measure. '''
        price_unit = self._get_computed_price_unit()

        # See '_onchange_product_id' for details.
        taxes = self._get_computed_taxes()
        if taxes and self.move_id.fiscal_position_id:
            price_subtotal = self._get_price_total_and_subtotal(price_unit=price_unit, taxes=taxes)['price_subtotal']
            accounting_vals = self._get_fields_onchange_subtotal(price_subtotal=price_subtotal,
                                                                 currency=self.move_id.company_currency_id)
            balance = accounting_vals['debit'] - accounting_vals['credit']
            price_unit = self._get_fields_onchange_balance(balance=balance, force_computation=True).get('price_unit',
                                                                                                        price_unit)

        # Convert the unit price to the invoice's currency.
        company = self.move_id.company_id
        if self.move_id.exchange_rate != 0.0 and round(1 / self.move_id.exchange_rate, 10) != round(self.currency_id.rate, 10):
            self.price_unit = price_unit * (1/self.move_id.exchange_rate) / company.currency_id.rate
        else:
            self.price_unit = company.currency_id._convert(price_unit, self.move_id.currency_id, company, self.move_id.date)

class ResCurrencyRate(models.Model):
    _inherit = 'res.currency.rate'

    sell_rate = fields.Float(string='Sell rate', digits=(12, 4))
    buy_rate = fields.Float(string='Buy rate', digits=(12, 4))
