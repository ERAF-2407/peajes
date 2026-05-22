# -*- coding:utf-8 -*-
# modulos importados de python

# modulos importados de odoo
from odoo import fields, models, api


class PosAdvanceLine(models.AbstractModel):
    _name = "pos.denomination.load.mixing"
    _rec_name = "denomination_id"

    denomination_id = fields.Many2one('pos.denomination', string="Denomination")
    qty = fields.Integer(string="Quantity", default=0)
    amount_total = fields.Float(compute='_compute_amount_total')
    observation = fields.Char("Observation")

    @api.depends('qty')
    def _compute_amount_total(self):
        for line in self:
            line.amount_total = line.denomination_id.name * line.qty

    def _create_lines(self, inverse_field, inverse_record_id):
        denominations = self.env[self.denomination_id._name].get_current()
        for denomination in denominations:
            self.create({
                inverse_field: inverse_record_id,
                'denomination_id': denomination.id,
                'qty': 0,
            })
    
    @api.depends('qty', 'denomination_id')
    def _compute_amount_total(self):
        for line in self:
            line.amount_total = (line.denomination_id.name or 0) * line.qty
