# -*- coding: utf-8 -*-
from odoo import fields, models, api

class AccountJournal(models.Model):
    _inherit = 'account.journal'

    rate_type = fields.Selection([
        ('buy', 'Buys'),
        ('sale', 'Sales'),
    ], string='Rate type', default='sale')
