# -*- coding:utf-8 -*-
# modulos importados de python
import base64, logging

# modulos importados de odoo
from odoo import fields, models, api, _
from odoo.exceptions import UserError
from odoo.addons.vehicle_toll_admin.scripts import utils

_logger = logging.getLogger(__name__)

class InheritPosOrder(models.Model):
    _inherit='pos.order'

    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------
    @api.model
    def create(self, values):
        session = self.env['pos.session'].browse(values.get('session_id'))
        if session:
            # channel = self.env['vta.channel'].search([('team_id', '=', session.config_id.team_id.id)], limit=1)
            values.update({
                'channel_id': session.config_id.channel_id.id,
                # 'team_id': session.config_id.id,
                # 'turn_id': session.config_id.turn_id.id,
                # 'treasure_id': session.config_id.user_id.id,
                # 'assigned_user_id': session.config_id.user_id.id,
            })
        if not values.get('token'):
            values['token'] = utils.default_hash()
        values['no_updateable'] = True
        record = super(InheritPosOrder, self).create(values) 
        record.date_order = record.create_date

        if record.amount_total < 0:
            # importe negativo, devolver o reembolso aplicar create_date
            record.date_order = record.create_date
        return record

    @api.model
    def _process_order(self, order, draft, existing_order):
        lines = order.get('data', {}).get('lines', [])
        total = 0.0

        for line in lines:
            if len(line) >= 3 and isinstance(line[2], dict):
                line_data = line[2]
                product_id = line_data.get('product_id')
                if not product_id:
                    continue

                product = self.env['product.product'].browse(product_id)
                if not product.exists():
                    continue

                pos_session_id = order['data'].get('pos_session_id')
                session = self.env['pos.session'].browse(pos_session_id) if pos_session_id else False
                pricelist = session.config_id.pricelist_id if session and session.config_id.pricelist_id else self.env.user.company_id.currency_id

                qty = line_data.get('qty', 1)
                original_price = product.with_context(pricelist=pricelist.id).price

                line_data['discount'] = 0.0
                line_data['price_unit'] = original_price

                subtotal = original_price * qty
                line_data['price_subtotal'] = subtotal
                line_data['price_subtotal_incl'] = subtotal  

                total += subtotal

        order['data']['amount_total'] = total
        order['data']['amount_paid'] = total

        # obtengo lineas de pago   
        # if order['data'].get('statement_ids'):
        #     first_statement = order['data']['statement_ids'][0]
        #     if len(first_statement) >= 3 and isinstance(first_statement[2], dict):
        #         first_statement[2]['amount'] = total
        #         order['data']['statement_ids'] = [first_statement]
            
        order_id = super()._process_order(order, draft, existing_order)
        order = order['data']
        if order.get('barcode'):
            prepaid_method = self.env.ref('vehicle_toll_admin.vta_wallet_prepaid_method')
            created_order = self.browse([order_id])
            if created_order.payment_ids.filtered(lambda p: p.payment_method_id.id == prepaid_method.id):
                domain = [('document', '=', order['barcode'])]
                movement = self.env['vta.wallet.movement'].search(domain, limit=1, order='id desc')
                movement.write({'order_id': created_order.id})
        return order_id
        
    #-------------- Onchanges ---------------- 

    #-------------- Actions -----------
    # Opcion custom al envio de correo original de pos.order
    def action_receipt_to_customer_safed(self, name=''):
        if self.env['res.config.settings'].sudo().last_config()['send_emails']:
            report = self.env.ref('point_of_sale.pos_invoice_report').render_qweb_pdf(self.id)
            attachment = self.env['ir.attachment'].create({
                'name': name + '.pdf',
                'type': 'binary',
                'datas': base64.b64encode(report[0]),
                'res_model': self._name,
                'res_id': self.id,
                'mimetype': 'application/x-pdf'
            })

            template = self.env.ref('vehicle_toll_admin.pos_ticket_mail_template')
            template.attachment_ids = [(6, 0, [attachment.id])]
            template.send_mail(self.id, force_send=False)
            template.attachment_ids = [(6, 0, [])]

    # @override: fix journal_id en la configuracion si no esta definida en la session.
    def _prepare_invoice_vals(self):
        vals = super(InheritPosOrder, self)._prepare_invoice_vals()
        if not vals['journal_id']:
            vals['journal_id'] = self.config_id.journal_id.id
        return vals
    
    #-------------- Metodos auxiliares Varios ---------
    #-------------- Métodos default para campos ----------
    def _compute_default_token(self):
        for record in self:
            record.token = utils.default_hash()
    
    #-------------- Definición de columnas ----------
    team_id = fields.Many2one(
        comodel_name='vta.team',
        help='Active team that is taked in this moment.'
    )

    turn_id = fields.Many2one(related='session_id.turn_id', store=True)

    channel_id = fields.Many2one(
        comodel_name='vta.channel',
        help='Channel of the order.'
    )

    treasure_id = fields.Many2one(
        comodel_name='res.users',
        help='Active asigned user that is taked (Treasure generally)',
    )

    token = fields.Char(
        string='Token',
        compute=_compute_default_token,
        store=True,
        readonly=True,
        force_save=True,
        required=True,
    )
    assigned_user_id = fields.Many2one(
        comodel_name='res.users',
        string='Assigned user'
    )
    
    automatic = fields.Boolean(string='Automatic Pay', default=False)
    amount_exonerated = fields.Float(string="Amount exonerated", default=0.00)
    amount_prepaid = fields.Float(string="Monto prepagado", default=0.00)
    amount_digital_wallet = fields.Float(string="Monto billetera digital", default=0.00)
    old_date_order = fields.Datetime()
    no_updateable = fields.Boolean()
    pos_advance_id = fields.Many2one('pos.advance', string='Advance')
    processed = fields.Boolean('Processed', default=False)
    deposit_id = fields.Many2one(related='session_id.deposit_id', store=True)
    date_session = fields.Date(related='session_id.date_session', store=True)
    payment_method_selection = fields.Selection(selection=lambda self: self._get_payment_selection(), compute='_compute_payment_method_selection', store=True, default=False)

    def _get_payment_selection(self):
        return [
            ('bank', 'Banco'),
            ('cash', 'Efectivo'),
            ('mixed', 'Mixto'),
            ('prepaid', 'Prepagado'),
            ('exonerate', 'Exonerado'),
            ('digital', 'Billetera Digial'),
        ]

    @api.depends('payment_ids')
    def _compute_payment_method_selection(self):
        if 'module' in self.env.context:
            for order in self:          
                if order.payment_method_selection:
                    order.payment_method_selection = order.payment_method_selection
                else:
                    order.payment_method_selection = False
        else:
            self._apply_payment_method_selection()

    def _apply_payment_method_selection(self, compute=True):
        self.env.cr.execute("""
            SELECT 
                DISTINCT pay.pos_order_id order_id,
                ARRAY_AGG(pm.is_cash_count) is_cash_count,
                MIN(pm.method_type) method_types
            FROM pos_payment pay
            JOIN pos_payment_method pm ON pm.id = pay.payment_method_id
            WHERE pay.pos_order_id IN (%s)
            GROUP BY pay.pos_order_id
            ORDER BY pay.pos_order_id ASC
        """ % (','.join(map(str, self.ids or [0])))
        )

        default_dict = {}
        for row in self.env.cr.fetchall():
            method_type = False
            if len(row[1]) == 1:
                if row[1][0] == True: # cash count
                    method_type = 'cash'
                elif row[2] == 'payable':
                    method_type = 'bank'
                else:
                    method_type = row[2]
            else:
                if all(row[1]):
                    method_type = 'cash'
                else:
                    method_type = 'mixed'
            if compute:
                default_dict[str(row[0])] = method_type
            else:
                default_dict.setdefault(method_type, [])
                default_dict[method_type].append(str(row[0]))
        
        if not compute:
            for method_type, ids in default_dict.items():
                self.env.cr.execute("""
                    UPDATE %s SET payment_method_selection = '%s' WHERE id in (%s)
                """ % (self._table, method_type, ','.join(ids or [0]) )
                )
        else:
            for order in self:
                order.payment_method_selection = default_dict.get(str(order.id))

    #-------------- Constrains --------------

    @api.onchange('pos_advance_id')
    def _onchange_pos_advance_id(self):
        for record in self:
            if not record.pos_advance_id or record.processed == True:
                return
            record.processed = True