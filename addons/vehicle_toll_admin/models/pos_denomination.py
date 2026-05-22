# -*- coding:utf-8 -*-
# modulos importados de python

# modulos importados de odoo
from odoo import fields, models, api
from odoo.addons.vehicle_toll_admin.scripts import utils


class PosDenomination(models.Model):
    _name = "pos.denomination"
    _description = "Pos Denomination"
    _rec_name = 'display_name'
    _order = 'name asc'

    name = fields.Float(string="Denomination")
    display_name = fields.Char(string="Display name", compute='_compute_display_name')
    in_circulation = fields.Boolean(string="In circulation?")
    currency_id = fields.Many2one('res.currency', default=lambda self: self.env.ref('base.VEF'))

    @api.depends('name')
    def _compute_display_name(self):
        for denomination in self:
            denomination.display_name = f'{utils.format_currency(denomination.name)} {denomination.currency_id.symbol}'

    def get_current(self):
        return self.search([('in_circulation', '=', True)])
