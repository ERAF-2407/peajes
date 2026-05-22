import logging

from optparse import Values
from odoo import _, api, fields, models
from odoo.exceptions import Warning
from odoo.addons.vehicle_toll_admin.scripts import barcode_generator

_logger = logging.getLogger(__name__)

class UsersAdministratorCard(models.Model):
    _name = 'vta.users.administrator.card'
    _description = 'Asignación de tarjeta de administracion a usuarios'
    # _rec_name = 'barcode'

    user_id = fields.Many2one('res.users', string='user')
    name = fields.Char('name', related='user_id.name', store=True)
    barcode = fields.Char('barcode')
    barcode_id = fields.Many2one('ir.attachment', string='attachemnt')
    barcode_datas = fields.Binary(related='barcode_id.datas', string="Barcode Image")


    _sql_constraints = [
        ('barcode_uniq', 'unique (barcode)', 'El código debe ser único')
    ]
    # @api.onchange('user_id')
    def asigne_card_user_id(self):
        if not self.user_id:
            raise Warning('Debe seleccionar un usuario')
        old_partner = self.env['res.partner'].search([('barcode', '=', self.barcode)])
        old_user = self.env['res.users'].search([('partner_id', '=', old_partner.id)])
        if old_partner:
            old_partner.barcode = None
            old_user.user_barcode = None
            old_user.barcode_id = None
        self.generate_access_barcode()
        self.user_id.barcode_id = self.barcode_id

    def generate_access_barcode(self):
        BC = barcode_generator.Barcode(self)
        BC.set_basic_code(self.barcode)
        BC.generate().as_attachment('barcode_id')
        self.user_id.partner_id.barcode = BC.get_code()
        return True
    
    @api.model
    def create(self, vals):
        record = super().create(vals)
        record.asigne_card_user_id()
        return record
    
    def write(self, vals):
        record = super().write(vals)
        if vals.get('user_id', None) and vals['user_id']:
            self.asigne_card_user_id()
        return record
        