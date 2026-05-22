# -*- coding:utf-8 -*-
# modulos importados de python
import logging
from datetime import date, datetime

# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.addons.vehicle_toll_admin.scripts import utils

_logger = logging.getLogger(__name__)

class WalletMovement(models.Model):
    _name = "vta.wallet.movement"
    _description = "Wallet recharge movements"

    _TYPES = [
        ('recharge', _('Recharge')),
        ('payment', _('Payment')),
        ('buy_card', _('Compra Tarjeta'))
    ]
    
    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------
    @api.model
    def create(self, values):
        if not values.get('reference'):
            values['reference'] = self.env['ir.sequence'].next_by_code(self._name) or _('New')
        if not values.get('token'):
            values['token'] = utils.default_hash()

        if 'wallet_id' in values:
            values['wallet_type'] = 'digital'
        elif 'wallet_prepaid_id' in values:
            values['wallet_type'] = 'prepaid'

        return super(WalletMovement, self).create(values)

    #-------------- Onchanges ---------------- 

    #-------------- Actions -----------

    def action_report(self):
        report = self._prepare_pdf_data()
        return report['report'].report_action(self, data=report['data'])

    #-------------- Metodos auxiliares Varios ---------
    # Preparar datos para el pdf
    def _prepare_pdf_data(self):
        data = {
            'data': {
                'lines': [],
            },
            'report': self.env.ref('vehicle_toll_admin.wallet_movements_report'),
		}
        for rec in self:
            data['data']['lines'].append({
                'reference': rec.reference,
                'payment_date': rec.payment_date,
                'amount': rec.amount,
                'type': dict(rec.fields_get(allfields=['type'])['type']['selection'])[rec.type],
            })
        data['name'] = "movement_report_%s.pdf" % datetime.now().strftime('%Y-%m-%d_%H:%M')
        return data
    
    #-------------- Metodos auxiliares Varios ---------
    
    #-------------- Métodos default para campos ----------
    def _compute_name(self):
        for record in self:
            record.name = '{} ({})'.format(record.reference, str(record.amount))

    @api.depends('order_id', 'recharge_id')
    def _compute_type(self):
        for record in self:
            if record.type:
                continue
            if record.order_id or record.reference and record.wallet_prepaid_id:
                record.type = 'payment'
            elif record.recharge_id:
                record.type = 'recharge'

    # @api.depends('recharge_id', 'order_id')
    # def _compute_display_type(self):
    #     types = dict(self._TYPES)
    #     for record in self:
    #         display_type = types[record.type]
    #         if record.recharge_id and record.recharge_id.state == 'draft':
    #             display_type += ' - ({})'.format('Pending')
    #         record.display_type = display_type
    
    def _compute_default_token(self):
        for record in self:
            record.token = utils.default_hash()

    #-------------- Definición de columnas ----------
    name = fields.Char(
        string='Name',
        compute=_compute_name,
    )

    amount = fields.Float(
        string='Amount',
        digits=(20, 2),
        required=True,
        help='Amount of payment'
    )
    
    balance = fields.Float(
        string='Balance',
        digits=(20, 2),
        required=True,
        help='Balance that have the wallet in the moment.'
    )

    reference = fields.Char(
        string='Reference',
        required=True,
        help='Reference of the payment'
    )

    payment_date = fields.Date(
        string='Payment Date',
        required=True,
        help='Date into the payment has been realized.'
    )

    wallet_id = fields.Many2one(
        'vta.wallet',
        string='Wallet',
        help='Wallet linked to the recharge.'
    )
    
    user_id = fields.Many2one(
        related='wallet_id.user_id'
    )

    phone = fields.Char(
        related='user_id.phone',
    )

    company_id = fields.Many2one('res.company', string="Peaje")
    
    recharge_id = fields.Many2one(
        comodel_name='vta.wallet.recharge',
        string='Recharge',
        help='The recharge asosiated if this is a movement from recharge.'
    )

    recharge_phone = fields.Char(
        related='recharge_id.phone',
        string='Recharge Phone',
        store=True
    )
    
    order_id = fields.Many2one(
        comodel_name='pos.order',
        string='Order',
        help='The payment order generated.'
    )

    type = fields.Selection(
        _TYPES,
        string='Type',
        compute=_compute_type,
        store=True,   
    )

    token = fields.Char(
        string='Token',
        compute=_compute_default_token,
        store=True,
        readonly=True,
        force_save=True,
        required=True,
    )
    
    wallet_prepaid_id = fields.Many2one(
        comodel_name='vta.wallet.prepaid',
        string='Wallet prepaid',
        required=False,
        ondelete='cascade'
    )

    document = fields.Char(string="Placa/Codigo de Barras", default=False)
    wallet_type = fields.Selection([('digital', 'Billetera Digital'), ('prepaid', 'Billetera Prepagada')], string='Tipo de Billetera')

    #-------------- Constrains --------------