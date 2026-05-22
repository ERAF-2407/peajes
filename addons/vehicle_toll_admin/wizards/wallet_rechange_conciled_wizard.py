import logging

from optparse import Values
from odoo import _, api, fields, models
from odoo.exceptions import Warning

_logger = logging.getLogger(__name__)

class RechargePayments(models.TransientModel):
    _name = 'vta.recharge.payments.wizard'
    _description = 'Wizar para mostrar si el pago es conciliado'

    #Evaluar estado del pago
    @api.model
    def create(self, values):
        recharge = self.env['vta.wallet.recharge'].with_context(send_mail=values.get('confirmation_email')).browse(values.get('wallet_recharge_id'))
        if values['action'] == '1': 
            recharge.action_button_conciled()
        else:
            recharge.action_button_canceled()
        return super(RechargePayments, self).create(values)

    #-------------- Definición de columnas ----------
    wallet_recharge_id = fields.Many2one(
        comodel_name='vta.wallet.recharge',
        default=lambda self: self.env.context.get('active_id'),
        string="Relacion con el metodo de Wallet Recharge"
    )

    method_id = fields.Many2one(
        related='wallet_recharge_id.method_id'
    )

    amount = fields.Float(
        related='wallet_recharge_id.amount'
    )

    reference = fields.Char(
        related='wallet_recharge_id.reference'
    )

    payment_date = fields.Date(
        related='wallet_recharge_id.payment_date'
    )

    reason = fields.Text(
        string='Reason',
        help='enter the reason for your cancellation'
    )

    action = fields.Selection([
        ('1', 'Concile'),
        ('2', 'Cancel')
    ],  strin="Action",
        default='1'
    )

    confirm  = fields.Boolean(
        string='Confirm',
        default=False,
        help='Is this active ?'
    )

    confirmation_email = fields.Boolean(
        string = 'Want to send an email?',
        default=lambda self: self.env['res.config.settings'].sudo().last_config()['send_emails'],
    )
    
    @api.constrains('confirm')
    def validate_confirmation(self):
        if not self.confirm:
            raise Warning(_('Please enable the confirm field to complete the action'))
