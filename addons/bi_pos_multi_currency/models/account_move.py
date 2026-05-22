# -*- coding: utf-8 -*-
# Part of BrowseInfo. See LICENSE file for full copyright and licensing details.

from collections import defaultdict

from odoo import models,fields,api,_
from odoo.exceptions import AccessError, UserError, ValidationError
from datetime import datetime,timedelta,date
from odoo.tools import float_is_zero


class AccountMoveLine(models.Model):
	_inherit = "account.move.line"

	@api.constrains('currency_id', 'account_id')
	def _check_account_currency(self):
		for line in self:
			print (line.name)
			print (line.currency_id.name)
			print (line.account_id.name)
			print (line.account_id.currency_id.name)
			account_currency = line.account_id.currency_id
			# if account_currency and account_currency != line.company_currency_id and account_currency != line.currency_id:
			# 	raise UserError(
			# 		_('The account selected on your journal entry forces to provide a secondary currency. You should remove the secondary currency on the account.'))
