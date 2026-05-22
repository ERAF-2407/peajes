# -*- coding:utf-8 -*-
# modulos importados de python
import logging, tqdm
from datetime import date

# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.addons.vehicle_toll_admin.scripts import utils
from odoo.exceptions import ValidationError


_logger = logging.getLogger(__name__)


class WalletPrepaidCard(models.Model):
    _name = "vta.wallet.prepaid.card"
    _rec_name = 'card'
    
    barcode = fields.Char(string='Barcode')
    card = fields.Char(string='Card number')
    token = fields.Char(string='Token', compute='_compute_default_token', store=True, readonly=True, force_save=True, required=True)
    wallet_prepaid_id = fields.Many2one('vta.wallet.prepaid', string="Billetera Prepagada")
    wallet_prepaid_client = fields.Char(related='wallet_prepaid_id.client')
    state = fields.Selection([('active', 'Activa'), ('suspended', 'Suspendida')], string='State', default='active')
    identification = fields.Char(string="Identificacion", help="Elemento Auxiliar para asociar un tarjeta prepagada a traves del RIF")
    is_selled = fields.Boolean(string="Vendida", default=False)
    is_migrated = fields.Boolean("Es migrada", default=True)

    # defauls & compute
    def _compute_default_token(self):
        for wallet in self:
            wallet.token = utils.default_hash(wallet.barcode)
    
    # crud
    @api.model
    def create(self, values):
        if not values.get('token'):
            values['token'] = utils.default_hash(values['barcode'])
        
        if not values.get('wallet_prepaid_id') and values.get('identification'):
            identification = values['identification'].strip().replace('-', '')
            wallet_prepaid = self.env['vta.wallet.prepaid'].search([('identification', '=', identification)], limit=1)
            if wallet_prepaid:
                values['wallet_prepaid_id'] = wallet_prepaid.id
        return super().create(values)
    

    @api.constrains('card', 'barcode')
    def _check_unique_card_and_barcode(self):
            error_messages = {
                'card': "El numero de la tarjeta ya está registrada en otra billetera.",
                'barcode': "El código de barras ya está asignado a otra tarjeta."
            }

            for record in self:
                check_unique = {
                    'card': record.card,
                    'barcode': record.barcode
                }
                for field_name, value in check_unique.items():
                    if value:
                        normalized = value.strip().replace('-', '').replace(' ', '')
                        domain = [
                            ('id', '!=', record.id),
                            (field_name, '=', normalized)
                        ]
                        if self.search_count(domain):
                            raise ValidationError(error_messages[field_name].format(value=value))