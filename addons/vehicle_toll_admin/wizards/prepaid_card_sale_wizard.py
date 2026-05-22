import logging
from odoo import models, fields, api, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

class CardSaleTransactionWizard(models.TransientModel):
    _name = "vta.card.sale.transaction.wizard"
    _description = "Venta de Tarjetas Prepagadas"

    date = fields.Date(string="Fecha", default=fields.Date.today, required=True)
    wallet_id = fields.Many2one(
        'vta.wallet.prepaid',
        string='Cliente',
        required=True,
        ondelete='restrict'
    )
    wallet_amount = fields.Float(related='wallet_id.amount', string="Saldo")

    transaction_type = fields.Selection([
        ('deduction', 'Deducción de Saldo'),
        ('transfer', 'Transferencia'),
        ('movil', 'Pago Movil'),
        ('pdv', 'Punto de Venta'),
        ('cash', 'Efectivo') 
    ], string="Tipo de Transacción", required=True)
    reference = fields.Char(string="Referencia")

    card_ids = fields.Many2many(
        'vta.wallet.prepaid.card',
        # 'vta.card.sale.transaction.line.wizard',
        # 'wizard_id',
        string="Tarjetas",
        # default=lambda self: self._default_cards()
    )

    available_card_ids = fields.Many2many('vta.wallet.prepaid.card', compute='_compute_available_card_ids')
    
    pricelist_id = fields.Many2one(
        'vta.prepaid.card.pricelist',
        string="Lista de Precios",
        required=True,
        domain=lambda self: self._get_latest_pricelist_domain(),
    )
 
    latest_pricelist_id = fields.Many2one(
        'vta.prepaid.card.pricelist',
        compute='_compute_latest_pricelist',
        store=True
    )

    list_price = fields.Float(
        string="Precio Unitario",
        related='pricelist_id.list_price',
        readonly=True
    )

    show_cards = fields.Boolean(
        string="Mostrar Tarjetas",
        compute="_compute_show_cards"
    )

    total_consumption = fields.Float(
        string="Monto Total",
        compute="_compute_total_consumption",
        store=True,
        readonly=True,
        help="Monto total a descontar"
    )
    
    price = fields.Float(
        string="Precio Unitario",
        compute="_compute_price",
        readonly=True
    )

    status = fields.Selection([('draft', 'Borrador'), ('ok', 'Ok'), ('fail', 'Fail')], default='draft', string="Estatus")

    # def _default_cards(self):
    #     cards = self.env['vta.wallet.prepaid.card'].search([('wallet_prepaid_id', '=', False)])
    #     return [
    #         (0, 0, {'card': c.card, 'barcode': c.barcode}) for c in cards
    #     ]

    @api.depends('wallet_id')
    def _compute_available_card_ids(self):
        for record in self:
            record.available_card_ids = self.wallet_id.card_ids.filtered(lambda c: not c.is_selled)

    @api.depends('pricelist_id')
    def _compute_price(self):
        for record in self:
            record.price = record.pricelist_id.list_price if record.pricelist_id else 0.0

    @api.depends("card_ids", "pricelist_id")
    def _compute_total_consumption(self):
        for record in self:
            if record.pricelist_id:
                record.total_consumption = len(record.card_ids) * record.price
            else:
                record.total_consumption = 0.0
    @api.model
    def _get_latest_pricelist_domain(self):
        latest_pricelist = self.env['vta.prepaid.card.pricelist'].search(
            [('active', '=', True)],
            order='id DESC', 
            limit=1
        )
        return [('id', '=', latest_pricelist.id)] if latest_pricelist else []
        

    @api.depends("wallet_id")
    def _compute_show_cards(self):
        for record in self:
            record.show_cards = bool(record.wallet_id)

    def action_create_sales(self):
        if not self.wallet_id:
            raise UserError(_("Debe seleccionar un cliente."))
        if not self.card_ids:
            raise UserError(_("No se han seleccionado tarjetas para vender."))
        
        for wcard in self.card_ids:
            if not wcard.barcode:
                raise UserError(_("El campo 'barcode' es obligatorio en todas las tarjetas."))

        PrepaidCard = self.env['vta.wallet.prepaid.card']
        for card in self.card_ids: 
            existing_card = PrepaidCard.search([
                '|',
                ('card', '=', card.card),
                ('barcode', '=', card.barcode),
                ('wallet_prepaid_id', 'not in', [False, self.wallet_id.id])
            ], limit=1)

            if existing_card: raise UserError(_("La tarjeta ya se encuentra registrada con otro usuario, verifique su número o código de barra."))

        Sale = self.env["vta.wallet.prepaid.sale"]
        Movements = self.env['vta.wallet.movement']
        price = self.pricelist_id.list_price
        wallet = self.wallet_id

        if self.transaction_type == 'deduction':
            if self.total_consumption > wallet.amount:
                raise UserError('No cuenta con fondos suficientes.')

        for card in self.card_ids:
            # card = PrepaidCard.search(['|', ('barcode', '=', wcard.barcode), ('card', '=', wcard.card)])
            # if not card:
            #     card = PrepaidCard.create({
            #         'wallet_prepaid_id': wallet.id,
            #         'card': wcard.card,
            #         'barcode': wcard.barcode,
            #     })
            # else:
            #     card.write({'wallet_prepaid_id': wallet.id})
            card.write({'is_selled': True})
            if self.transaction_type == 'deduction':            
                wallet.write({
                    'amount': wallet.amount - price
                })
                movement_id = Movements.create({
                    'wallet_prepaid_id': wallet.id,
                    'type': 'buy_card',
                    'amount': -price,
                    'balance': wallet.amount,
                    'reference': self.reference or '',
                    'payment_date': self.date,
                    'document': card.barcode,
                    'company_id': self.env.company.id,
                }).id
            else:
                movement_id = False

            Sale.create({
                "card_id": card.id,
                "transaction_type": self.transaction_type,
                "pricelist_id": self.pricelist_id.id,
                'movement_id': movement_id,
                'date': self.date,
                'reference': self.reference,
            })

        if self.transaction_type == 'deduction':
            wallet.write({'pivot_balance': wallet.pivot_balance + self.total_consumption})

        self.status = 'ok'

        action = self.env.ref('vehicle_toll_admin.action_vta_prepaid_card_sale_transaction_wizard').read()[0]
        action['res_id'] = self.id
        return action
    
    def action_open_card_selector(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Seleccionar Tarjetas'),
            'res_model': 'vta.wallet.prepaid.card',
            'view_mode': 'tree',
            'target': 'new',
            'domain': [('wallet_prepaid_id', 'in', [False, self.wallet_id.id])],
            'context': {
                'default_wallet_prepaid_id': self.wallet_id.id,
                'active_test': False,
                'select_multiple': True,
                'selected_ids': self.card_ids.ids
            },
            'multi': True
        }


class CardSaleTransactionLineWizard(models.TransientModel):
    _name = "vta.card.sale.transaction.line.wizard"
    _description = "Venta de Tarjetas Prepagadas Lineas"

    card = fields.Char(string="Numero de tarjeta")
    barcode = fields.Char(string="Codigo de barras", required=True)
    wizard_id = fields.Many2one('vta.card.sale.transaction.wizard')