# -*- coding:utf-8 -*-
# modulos importados de python
import logging
from dateutil.relativedelta import relativedelta

# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.exceptions import UserError
from odoo.addons.vehicle_toll_admin.scripts import utils

_logger = logging.getLogger(__name__)


class PosPaymentFollowUp(models.Model):
    _name = 'vta.pos.payment.follow.up'
    _description = 'All orders records follow-up'

    def _compute_default_token(self):
        for record in self:
            record.token = utils.default_hash()

    product_id = fields.Many2one('product.template', string='Product')
    pos_payment_method_id = fields.Many2one('pos.payment.method')
    count = fields.Integer(string='Total')
    amount = fields.Float(string='Amount')
    date = fields.Date(string='Date')
    company_id = fields.Many2one('res.company', string="Company")
    synchronized = fields.Boolean(string='Synchronized')
    token = fields.Char(string='Token', compute=_compute_default_token, store=True, readonly=True, force_save=True, required=True)

    @api.model
    def create(self, values):
        '''
            @override: Agregar token al momento de crear un nuevo registro.
        '''
        if not values.get('token'):
            values['token'] = utils.default_hash()
        return super(PosPaymentFollowUp, self).create(values)

    def _create_records(self):
        '''     Crea los registros de seguimiento (Follow-Up) a partir de los pagos
            registrados desde el POS agrupandolos por Producto - Billetera en cada
            linea de registro.
        '''
        main_instance = self.env['ir.config_parameter'].sudo().get_param('vehicle_toll_admin.main_instance')
        if not main_instance:
            _logger.info(_('This instance not apply for local follow up'))
            return

        days_back = int(self.env['ir.config_parameter'].sudo().get_param('vehicle_toll_admin.days_payment_follow_back'))
        date_start = fields.Datetime.now().replace(hour=0, minute=0, second=0) - relativedelta(days=days_back)
        domain = [
            ('create_date', '>=', date_start),
            ('create_date', '<=', fields.Datetime.now()),
        ]

        payments = self.env['pos.payment'].search(domain)

        vta_category = self.env.ref('vehicle_toll_admin.vta_pos_category_vehicle')
        products = self.env['product.template'].search([('pos_categ_id', '=', vta_category.id)])
        pos_payment_methods = self.env['pos.payment.method'].search([])
        group_dict = {}
        
        def default_dict(date_key, product, pos_payment_method):
            # Se genera un dict con codigo de producto. id del metodo de pago con el
            # fin de definir claves unicas para cada linea de conteo.
            date_key = str(date_key).split(' ')[0]
            key = '{date_key}.{product}.{method_id}'.format(date_key=date_key, product=product.default_code, method_id=pos_payment_method.id)
            defaults = {
                'product_id': product.id,
                'pos_payment_method_id': pos_payment_method.id,
                'count': 0,
                'amount': 0.00,
                'date': date_key,
            }
            return key, defaults

        # Se define todo el diccionario en 0 a partir de los productos y
        # metodos de pagos cargados.
        for d in range(0, days_back + 1):
            date_st = date_start + relativedelta(days=d)
            for product in products:
                for pos_payment_method in pos_payment_methods:
                    group_key, defaults = default_dict(date_st, product, pos_payment_method)
                    group_dict.setdefault(group_key, defaults)

        # Se actualizan los contadores
        for payment in payments:
            product = payment.pos_order_id.lines[0].product_id
            pos_payment_method = payment.payment_method_id
            payment_date_st = payment.create_date

            group_key, defaults = default_dict(payment_date_st, product, pos_payment_method)
            group_dict.setdefault(group_key, defaults)

            group_dict[group_key]['count'] += 1
            group_dict[group_key]['amount'] += payment.amount

        for vals in group_dict.values():
            record = self.search([
                ('date', '=', vals['date']), 
                ('product_id', '=', vals['product_id']),
                ('pos_payment_method_id', '=', vals['pos_payment_method_id']),
            ])
            vals['company_id'] = self.env.company.id
            if record:
                record.write(vals)
            else:
                self.create(vals)
    
    def _send_records(self):
        """ Reutiliza el synchro para cargar los registros de seguimiento
        en la instancia remota, para esto requiere de objetos de carga (upload) no
        actualizables para los enlaces con los productos y metodos de pago.
        """
        main_instance = self.env['ir.config_parameter'].sudo().get_param('vehicle_toll_admin.main_instance')
        if not main_instance:
            _logger.info(_('This instance not apply for local follow up'))
            return
        
        objects = self.env.ref('vehicle_toll_admin.synchro_object_pos_payment_follow_up') \
                + self.env.ref('vehicle_toll_admin.synchro_object_products_u') \
                + self.env.ref('vehicle_toll_admin.synchro_object_payment_method_u')

        BaseSynchro = self.env['base.synchro'].new({})
        BaseSynchro.server_url = objects[0].server_id
        BaseSynchro.user_id = self.env.uid
        BaseSynchro._action_sync([('id', 'in', objects.ids)])
