import logging
# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.addons.vehicle_toll_admin.scripts import utils

_logger = logging.getLogger(__name__)
from odoo import models, fields
from odoo.exceptions import UserError


class WalletPrepaidSale(models.Model):
    _name = "vta.wallet.prepaid.sale"
    _description = "Venta de Tarjetas Prepagadas"
    _order = "date desc"

    name = fields.Char(
        string="Referencia",
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: self.env['ir.sequence'].next_by_code('vta.wallet.prepaid.sale')
    )

    card_id = fields.Many2one(
        'vta.wallet.prepaid.card',
        string='Tarjeta',
        required=True
    )

    customer_id = fields.Char(
        related='card_id.wallet_prepaid_id.client',
        store=True,
        string='Cliente'
    )

    pricelist_id = fields.Many2one(
        'vta.prepaid.card.pricelist',
        string="Lista de Precios Usada",
        readonly=True,
        required=True
    )

    transaction_type = fields.Selection([
        ('deduction', 'Deducción de Saldo'),
        ('transfer', 'Transferencia'),
        ('cash', 'Efectivo'),
        ('movil', 'Pago Movil'),
        ('pdv', 'Punto de Venta'),
    ], string="Tipo de Transacción", required=False)

    movement_id = fields.Many2one('vta.wallet.movement', string="Movimiento")
    date = fields.Date(string="Fecha de pago")
    reference = fields.Char(string="Referencia")

    @api.depends('card_id')
    def _compute_pricelist_id(self):
        for record in self:
            if record.card_id:
                pricelist = self.env['vta.prepaid.card.pricelist'].search([
                    ('type', '=', 'prepaid'),
                ], order='date desc', limit=1)
                record.pricelist_id = pricelist.id
            else:
                record.pricelist_id = False


class PrepaidCardPricelist(models.Model):
    _name = "vta.prepaid.card.pricelist"
    _description = "Catálogo de Tarjetas Prepagadas (como producto)"
    _rec_name = 'display_name'
    _order = 'date desc, create_date asc'

    date = fields.Date(string="Fecha")
    type = fields.Selection([('prepaid', 'Tarjeta prepagada')])

    list_price = fields.Float(
        string="Precio Base",
        digits=(12, 2),
        required=True,
        default=0.0,
        help="Precio de venta por defecto"
    )

    display_name = fields.Char(
        string="Nombre a Mostrar",
        compute="_compute_display_name",
        store=True
    )

    active = fields.Boolean(default=True)
    
    @api.depends('date', 'type', 'list_price')
    def _compute_display_name(self):
        for record in self:
            record.display_name = f"{record.date}/{record.type} ({record.list_price})"

    @api.constrains('date', 'type')
    def _unique_pricelist_by_type(self):
        if self.date and self.type:
            if self.search_count([('date', '=', self.date), ('type', '=', self.type)]) > 1:
                raise UserError('Ya existe un registro para este tipo en esta fecha.')
