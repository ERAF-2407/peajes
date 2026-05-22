import logging
from datetime import timedelta

from odoo import models, fields, api, _
from odoo.exceptions import UserError
from odoo.addons.vehicle_toll_admin.scripts import utils

_logger = logging.getLogger(__name__)

class WalletPrepaidRecharge(models.Model):
    _name = "vta.wallet.prepaid.recharge"
    _description = "Wallet Prepaid Recharges"
    _rec_name = "correlative"
    
    wallet_prepaid_id = fields.Many2one(
        comodel_name='vta.wallet.prepaid',
        string='Wallet Prepaid',
        help='The prepaid wallet linked to the recharge.'
    )

    recharge_method_id = fields.Many2one(
        comodel_name='vta.wallet.recharge.method',
        string='Recharge Method',
        default=lambda self: self.env.ref('vehicle_toll_admin.vta_wallet_method_transfer', raise_if_not_found=False)
    )

    identification = fields.Char(
        string='Identification',
        help='Identification of the user making the recharge.'
    )
    
    amount = fields.Float(
        string='Amount',
        required=True,
        digits=(20, 2)
    )
    
    date = fields.Date(
        string='Date',
        default=fields.Datetime.now,
        required=True
    )
    
    reference = fields.Char(
        string='Reference',
        required=False,
        index=True,
    )

    state = fields.Selection(
        selection=[
            ('draft', 'Por confirmar'),
            ('confirmed', 'Confirmado'),
            ('cancelled', 'Cancelado')
        ],
        string='Status',
        default='draft'
    )

    card_name = fields.Char(
        string="Nombre de la Tarjeta",
        compute="_compute_card_name",
        store=True
    )
    user_conciliator = fields.Char(
        string="Conciliador",
        help="Usuario que concilia la recarga"
    )

    correlative = fields.Char(string="Correlativo", compute='_compute_correlative')

    company_id = fields.Many2one('res.company', string="Peaje")

    @api.depends('recharge_method_id')
    def _compute_correlative(self):
        for record in self:
            record.correlative = f"{record.recharge_method_id.short_name}-{str(record.id).rjust(5, '0')}"
    
    @api.model
    def create(self, values):
        record = super(WalletPrepaidRecharge, self).create(values)
        if values.get('state') == 'confirmed':
            record.action_confirm()
        return record
    
    def action_confirm(self):
        for recharge in self:
            if recharge.state == 'draft' or recharge.state == 'confirmed':
                wallet = recharge.wallet_prepaid_id
                try:
                    wallet.amount += recharge.amount
                    
                    move_vals = {
                        'wallet_prepaid_id': wallet.id,
                        'amount': recharge.amount,  
                        'balance': wallet.amount - wallet.pivot_balance,
                        'type': 'recharge',
                        'reference': recharge.reference or f"RECH-{fields.Datetime.now()}",
                        'payment_date': recharge.date or fields.Datetime.now(),
                        'company_id': recharge.company_id.id
                    }
                    
                    self.env['vta.wallet.movement'].create(move_vals)
                    recharge.state = 'confirmed'

                except Exception as e:
                    _logger.error(f"Error confirming recharge {recharge.id}: {str(e)}")
                    raise Warning("Error al crear movimiento")

    def action_cancel(self):
        self.write({'state': 'cancelled'})

    @api.depends('identification')
    def _compute_card_name(self):
        for record in self:
            if record.identification:
                identification = record.identification.strip().replace('-', '')
                wallet = None
                if identification[0].isalpha():
                    wallet = self.env['vta.wallet.prepaid'].sudo().search([
                        ('identification', '=', identification)
                    ])
                elif identification.isdigit():
                    if len(identification) < 9:
                        card = self.env['vta.wallet.prepaid.card'].sudo().search([
                            ('card', '=', identification)
                        ])
                        wallet = card.wallet_prepaid_id if card else None
                    else:
                        barcode = self.env['vta.wallet.prepaid.card'].sudo().search([
                            ('barcode', '=', identification)
                        ])
                        wallet = barcode.wallet_prepaid_id if barcode else None

                if wallet:
                    record.card_name = wallet.name
                else:
                    record.card_name = _('No se encontró tarjeta asociada')
            else:
                record.card_name = False

    @api.model
    def action_proccess_recharge(self, data):
        wallet = self.env['vta.wallet.prepaid'].search([('identification', '=', data['identification'])])       
        if not wallet:
            return {
                'status': False,
                'message': _('No se encontró esa tarjeta en el sistema principal.')
            }

        recharge_method = self.env['vta.wallet.recharge.method'].search([('token', '=', data['recharge_method_token'])])
        if recharge_method.short_name != 'EFEC':
            reference_equal = self.search([('reference', '=', data['reference'])])
            if reference_equal:
                return {
                    'status': False,
                    'message': _('Ya existe un pago con la referencia.'),
                }
        
        company = self.env['res.company'].search([('token', '=', data['company_token'])])

        # evitar transaccion duplicada
        duplicated = self.search([
            ('recharge_method_id', '=', recharge_method.id),
            ('identification', '=', data['identification']),
            ('amount', '=', data['amount']),
            ('date', '=', data['date']),
            ('wallet_prepaid_id', '=', wallet.id),
            ('user_conciliator', '=', data['user_conciliator']),
            ('company_id', '=', company.id)
        ], order='create_date desc', limit=1)

        if duplicated:
            seconds_diff = ((fields.Datetime.now() + timedelta(hours=4) ) - duplicated.create_date).total_seconds()
            minutes_to_wait = float(self.env.ref('vehicle_toll_admin.vta_minutes_for_duplicated_recharge').value)
            if seconds_diff < (minutes_to_wait * 60):
                return {
                    'status': False,
                    'message': _('Transaccion duplicada, por favor espere al menos %s minutos' % minutes_to_wait)
                } 

        self.create({
            'recharge_method_id': recharge_method.id,
            'identification': data['identification'],
            'amount': data['amount'],
            'reference': data['reference'],
            'date': data['date'],
            'wallet_prepaid_id': wallet.id,
            'user_conciliator': data['user_conciliator'],
            'state': 'confirmed',
            'company_id': company.id
        })
        return {
            'status': True,
            'amount': wallet.amount,
        }
