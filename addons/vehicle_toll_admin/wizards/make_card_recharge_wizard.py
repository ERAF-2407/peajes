import logging
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

class MakeRechargeModal(models.TransientModel):
    _name = 'vta.make.recharge.wizard'
    _description = 'Wizard to make a recharge'

    #-------------- Definición de columnas ----------
    wallet_recharge_id = fields.Many2one(
        comodel_name='vta.wallet.recharge',
        string="Relacion con el metodo de Wallet Recharge"
    )

    wallet_payment_methods_id = fields.Many2one(
        comodel_name='vta.wallet.recharge.method',
        string='Metodo de Recarga',
    )
    wallet_payment_method_shortname = fields.Char(related='wallet_payment_methods_id.short_name')

    identification = fields.Char(
        string="Identificación",
        help="Cédula o RIF, número de tarjeta o código de barras de la tarjeta",
    )

    card_name = fields.Char(
        string="Nombre de la Tarjeta",
        compute="_compute_card_name",
        store=True
    )

    amount = fields.Float(
        string="Monto"
    )

    reference = fields.Char(
        string="Referencia"
    )

    payment_date = fields.Date(
        string="Fecha de Pago",
        default=fields.Date.context_today
    )

    status = fields.Selection([('draft', 'Borrador'), ('ok', 'Ok'), ('fail', 'Fail')], default='draft', string="Estatus")

    wallet_id = fields.Many2one('vta.wallet.prepaid', string='wallet')

    #-------------- Definición de métodos ----------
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
                    if len(identification) < 4:
                        raise UserError(_('Debe proporcionar una identificación válida o mayor a tres dígitos.'))
                    if len(identification) < 9:
                        card = record.get_card_prepaid()
                        wallet = card.wallet_prepaid_id if card else None
                    else:
                        barcode = self.env['vta.wallet.prepaid.card'].sudo().search([
                            ('barcode', '=', identification)
                        ])
                        wallet = barcode.wallet_prepaid_id if barcode else None
                        if not barcode:
                            card_num = record.get_card_prepaid()
                            wallet = card_num.wallet_prepaid_id if card_num else None
                        
                if wallet:
                    if len(wallet) > 1:
                        record.card_name = wallet[0].name
                        record.wallet_id = wallet[0].id
                    else:
                        record.card_name = wallet.name
                        record.wallet_id = wallet.id
                else:
                    record.card_name = _('No se encontró tarjeta asociada')
            else:
                record.card_name = False

    def action_load_recharge(self):

        
        identification = self.identification.strip().replace('-', '') if self.identification else ''
        
        if not identification:
            raise UserError(_('Debe proporcionar una identificación válida.'))

        wallet = self.wallet_id

        if not wallet:
            raise UserError(_('No se encontró tarjeta prepagada con esa identificación: %s') % identification)

        if not self.amount or self.amount <= 0:
            raise UserError(_('Debe proporcionar un monto válido.'))
        
        if self.wallet_payment_methods_id and self.wallet_payment_methods_id.short_name != 'EFEC':
            if not self.reference or len(self.reference) < 6:
                raise UserError(_('La referencia debe tener al menos 6 caracteres.'))
            if self.env['vta.wallet.instance.recharge'].search_count([('reference', '=', self.reference)]) > 0:
                raise UserError(_('Ya existe una recarga registrada bajo este numero de referencia.'))
        
        context = {
            'not_apply_upload': True,
            'download_all_data': False,
        }

        synchro = self.env['base.synchro'].with_context(context).new()
        synchro.server_url = self.env.ref('vehicle_toll_admin.base_remote_synchro_server').id
        
        payment_data = {
            'recharge_method_token': self.wallet_payment_methods_id.token,
            'identification': wallet.identification,
            'amount': self.amount,
            'reference': self.reference,
            'date': self.payment_date,
            'user_conciliator': self.env.user.name,
            'company_token': self.env.company.token,
        }

        response = synchro.rpc().get('vta.wallet.prepaid.recharge').action_proccess_recharge(payment_data)

        if response.get('status', False):
            self.env['vta.wallet.instance.recharge'].create({
                'company_id': self.env.company.id,
                'amount': self.amount,
                'payment_method_id': self.wallet_payment_methods_id.id,
                'reference': self.reference,
                'payment_date': self.payment_date,
                'wallet_id': wallet.id,
            })

            self.status = 'ok'

            wallet.write({'amount': response['amount']})
            action = self.env.ref('vehicle_toll_admin.action_vta_prepaid_cards_make_recharge_wizard').read()[0]
            action['res_id'] = self.id
            return action
        else:       
            self.status = 'fail'
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('No se pudo procesar'),
                    'message': response['message'],
                    'type': 'error',
                    'sticky': False,
                },
                'next' : {
                    'type': 'ir.actions.act_window_close',
                }
            }
    def get_card_prepaid(self):
        sql_query = """
            SELECT id
            FROM vta_wallet_prepaid_card
            WHERE card LIKE %s;
        """
        search_term = '%' + self.identification
        self.env.cr.execute(sql_query, (search_term,))
        results = self.env.cr.fetchone()
        cards = self.env['vta.wallet.prepaid.card'].sudo().browse(results)

        return cards
