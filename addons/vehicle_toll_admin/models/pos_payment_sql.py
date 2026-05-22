# -*- coding:utf-8 -*-
# modulos importados de python
import logging

# modulos importados de odoo
from odoo import fields, models, api, tools, _

_logger = logging.getLogger(__name__)


class VtaPosPaymentSql(models.Model):
    _name = "vta.pos.payment.sql"
    _auto = False
    _order = "id desc"
    
    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------     
       
    #-------------- Onchanges ---------------- 

    #-------------- Actions -----------
    
    #-------------- Metodos auxiliares Varios ---------

    #-------------- Métodos default para campos ----------
    
    #-------------- Definición de columnas ----------
    channel_id = fields.Many2one(related='pos_order_id.channel_id', store=True)
    team_id = fields.Many2one(related='pos_order_id.team_id', store=True)
    turn_id = fields.Many2one(related='pos_order_id.turn_id', store=True)
    automatic = fields.Boolean(related='pos_order_id.automatic', store=True)
    loaded = fields.Boolean(string='Loaded')
    cashier = fields.Char(related='pos_order_id.cashier', store=True, string="Cajero")
    old_payment_date = fields.Datetime()
    no_updateable = fields.Boolean()
    amount_exonerated = fields.Float(string="Amount exonerated", default=0.00)
    amount_prepaid = fields.Float(string="Monto prepagado", default=0.00)
    amount_digital_wallet = fields.Float(string="Monto billetera digital", default=0.00)
    deposit_id = fields.Many2one(related='pos_order_id.deposit_id', store=True)
    date_session = fields.Date(related='pos_order_id.date_session', store=True)
    pos_advance_id = fields.Many2one(related='pos_order_id.pos_advance_id', store=True)
    payment_method_id = fields.Many2one('pos.payment.method', string='Payment Method', required=True)
    pos_order_id = fields.Many2one('pos.order', string='Order', required=True)
    amount = fields.Monetary(string='Amount', required=True, currency_field='currency_id', readonly=True, help="Total amount of the payment.")
    currency_id = fields.Many2one('res.currency', string='Currency', related='pos_order_id.currency_id')
    session_id = fields.Many2one('pos.session', string='Session', related='pos_order_id.session_id', store=True)

    pos_order_name = fields.Char(related='pos_order_id.name', string="Orden", store=True)
    payment_method_name = fields.Char(string="Método", compute="_compute_payment_method_name", store=False)

    amount_tax = fields.Float(string='Impuestos', digits=0, readonly=True, required=False)
    amount_total = fields.Float(string='Total', digits=0, readonly=True, required=False)
    amount_paid = fields.Float(string='Paid', states={'draft': [('readonly', False)]}, readonly=True, digits=0, required=False)  
    amount_paid_rounded = fields.Float(string="Total Pagado (con redondeo)", store=True)
    description = fields.Text(string="Descripción")

    request_user_id = fields.Many2one('res.users', string='Usuario solicitante', related='pos_order_id.pos_advance_id.request_user_id')
    
    #-------------- Constrains --------------
    @api.model
    def _get_fields(self):
        return ','.join('emp.%s' % name for name, field in self._fields.items() if field.store and field.type not in ['many2many', 'one2many'])

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""CREATE or REPLACE VIEW %s as (
            SELECT
                %s
            FROM pos_payment emp
        )""" % (self._table, self._get_fields()))
    
    @api.depends('payment_method_id.name')
    def _compute_payment_method_name(self):
        for record in self:
            record.payment_method_name = record.payment_method_id.name or ''