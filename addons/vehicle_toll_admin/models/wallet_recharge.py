# -*- coding:utf-8 -*-
# modulos importados de python
import logging
from datetime import date

# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.addons.vehicle_toll_admin.scripts import utils

_logger = logging.getLogger(__name__)


class WalletRecharge(models.Model):
    _name = "vta.wallet.recharge"
    _description = "Wallet recharge movements"
    
    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------
    @api.model
    def create(self, values):
        if not values.get('token'):
            values['token'] = utils.default_hash()
        return super(WalletRecharge, self).create(values)
       
    #-------------- Onchanges ---------------- 

    #-------------- Actions -----------
    def action_button_draft(self):
        self.write({
            'state': 'draft'
        })

    def action_button_conciled(self):
        balance = self.wallet_id.balance
        total_balance = self.wallet_id.total_balance
        self.wallet_id.write({
            'balance': balance + self.amount,
        })
        self.env['vta.wallet.movement'].create({
            'amount': self.amount,
            'balance': self.wallet_id.balance,
            'reference': self.reference,
            'payment_date': self.payment_date,
            'wallet_id': self.wallet_id.id,    
            'recharge_id': self.id,
        })
        self.write({'state' : 'conciled'})
        self._send_email()

    def action_button_canceled(self):
        self.write({
            'state' : 'canceled' 
        })
        self._send_email()

    def _send_email(self):
        if self.env['res.config.settings'].sudo().last_config()['send_emails']:
            if not self._context.get('send_mail'):
                return False 
            template = self.sudo().env.ref('vehicle_toll_admin.vta_recharge_info_mail')
            if template:
                template.send_mail(self.id, force_send=True, raise_exception=True)
    
    #-------------- Metodos auxiliares Varios ---------
    
    #-------------- Métodos default para campos ----------
    def _compute_name(self):
        for record in self:
            record.name = '{} ({})'.format(record.user_id.display_name, record.method_id.short_name)

    def _compute_default_token(self):
        for record in self:
            record.token = utils.default_hash()
    
    #-------------- Definición de columnas ----------
    name = fields.Char(
        string='Name',
        compute=_compute_name,
    )

    phone = fields.Char(
        string='Phone',
        help='Asociate phone with the bank',
    )

    email = fields.Char(
        string='Email',
        required=True,
        default=lambda self: self.env.user.email,
    )

    amount = fields.Float(
        string='Amount',
        digits=(20, 2),
        required=True,
        help='Amount of payment'
    )

    reference = fields.Char(
        string='Reference',        
        help='Reference of the payment'
    )

    payment_date = fields.Date(
        string='Payment Date',
        required=True,
        help='Date into the payment has been realized.'
    )

    method_id = fields.Many2one(
        comodel_name='vta.wallet.recharge.method',
        string='Metodo de Recarga',
    )

    wallet_id = fields.Many2one(
        comodel_name='vta.wallet',
        string='Wallet',
        help='Wallet linked to the recharge.'
    )

    user_id = fields.Many2one(
        related='wallet_id.user_id',
        readonly=True,
    )

    state = fields.Selection([
        ('draft', _('To Confirm')),
        ('conciled', _('Conciled')),
        ('canceled', _('Canceled')),
    ],  string='State',
        default='draft',
        required=True,
        help='Actual state of the recharge process'
    )

    company_id = fields.Many2one(
        related='user_id.company_id'
    )

    parent_id = fields.Many2one(
        comodel_name='vta.wallet.recharge.method',
        string='Bank Method',
        help='The payment bank method asociated.'
    ) 

    payment_id = fields.Many2one(
        comodel_name='account.payment'
    )

    token = fields.Char(
        string='Token',
        compute=_compute_default_token,
        store=True,
        readonly=True,
        force_save=True,
        required=True,
    )
    
    #-------------- Constrains --------------
