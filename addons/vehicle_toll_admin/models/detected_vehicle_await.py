# -*- coding:utf-8 -*-
# modulos importados de python
from datetime import datetime
import time
import logging
import psycopg2
import json

# modulos importados de odoo
from odoo import fields, models, api, tools, _, registry
from odoo.exceptions import UserError
from odoo import sql_db
from odoo.addons.vehicle_toll_admin.scripts import utils

_logger = logging.getLogger(__name__)

class DetectedVehicleAwait(models.Model):
    _name = "vta.detected.vehicle.await"
    _description = "Management of detected vehicles that wait for the payment."
    
    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------
    @api.model
    def create(self, values):
        '''
            @override: Se agrega el token al crear un registro.
        '''
        if not values.get('token'):
            values['token'] = utils.default_hash()
        return super(DetectedVehicleAwait, self).create(values)
    
    @api.model
    def await_resource(self, ip):
        '''
            A la escucha de nuevos registros para la direccion ip de la session indicada via xmlrpc y devuelve
            el siguiente registro en base de datos si este existe para la ip indicada.
            @param {int} ip
            @return {dict}
        '''
        conection_data = sql_db.connection_info_for(self._cr.dbname)[1]
        try:
            con = psycopg2.connect(**conection_data)
            cr = con.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
            cr.execute("SELECT * FROM vta_detected_vehicle_await WHERE ip_address='%s' AND processed=false" % ip)
            res = cr.fetchone() or False
            cr.close()
            con.close()
            return res
        except Exception as e:
            _logger.info(e)
            return

    # Realizar procesamiento del pago
    @api.model
    def proccess_detection(self, id, session_id, reference):
        '''
            Realizar procesamiento de pago de los vehiculos detectados a partir de un id y
            un session_id proporcionado desde la sesion del pos, creando el registro para orden de
            venta (pos.order), agregando el pago y creando los movimientos de la billetera por
            cobro. Posteriormente se envia el ticket por correo electronico.
            @param {int} id : id instancia del registro que esta siendo evaluado
            @param {int} session_id : id de la session (pos.session) obtenida desde el pos
            @return {dict}
        '''
        record = self.browse(id)
        if record.status != '200':
            record.write({'processed': True})
            return {
                'status': 'ok',
                'message': _('Detection error has been proccessed.')
            }

        vehicle = record.vehicle_id
        wallet = self.env['vta.wallet'].search([('user_id', '=', vehicle.owner_id.id)])
        product = record.product_id
        wallet.write({
            'balance': wallet.balance - product.list_price,
            'total_balance': wallet.total_balance - product.list_price,
            'pivot_balance': wallet.pivot_balance + product.list_price,
        })
        _logger.info('Proccessed payment into wallet for %s' % wallet.user_id.name)
        # crear orden de pago en pos
        order = self.env['pos.order'].create({
            'session_id': session_id,
            'state': 'paid',
            'partner_id': wallet.user_id.partner_id.id,
            'amount_tax': 0.00,
            'amount_total': 0.00,
            'amount_paid': 0.00,
            'amount_digital_wallet': product.list_price,
            'pos_reference': _("Order") + " " + reference,
            'amount_return': 0.00,
            'automatic': True,
            'lines': [(0, 0, {
                'product_id': product.id,
                'qty': 1,
                'price_unit': 0.00,
                'price_subtotal': 0.00,
                'price_subtotal_incl': 0.00,                
            })],
        })
        order.write({
            'date_order': order.create_date,
        })
        order.add_payment({
          'pos_order_id': order.id,
          'payment_method_id': self.env.ref('vehicle_toll_admin.vta_wallet_payment_method').id,
          'amount': 0.00,
          'amount_digital_wallet': product.list_price,
        })
        
        # order.action_pos_order_invoice()

        _logger.info('Proccessed payment into pos session %s' % order.session_id.name)

        # crear registro de movimiento de la billetera
        self.env['vta.wallet.movement'].create({
            'amount': product.list_price * (-1),
            'balance': wallet.balance,
            'payment_date': datetime.today(),
            'wallet_id': wallet.id,
            'order_id': order.id,
            'document': vehicle.plate,
            'company_id': self.env.company.id,
        })

        record.write({
            'processed': True,
            'status': '201',
        })

        # enviar email
        # order.action_receipt_to_customer_safed('ticket-test')

        _logger.info('Proccessed movement and record.')

        return {
            'status': 'ok',
            'balance': wallet.balance,
            'price': product.list_price,
            # 'order_id' : order.id,
            'message': _('Payment of %s %s from vehicle %s has been proccesed.' % (product.list_price, wallet.currency_id.symbol, vehicle.plate) )
        }
       
    #-------------- Onchanges ---------------- 

    #-------------- Actions -----------
    
    #-------------- Metodos auxiliares Varios ---------
    
    #-------------- Métodos default para campos ----------
    def _compute_default_token(self):
        '''
            Realizar computo de los tokens para cada registro.
        '''
        for record in self:
            record.token = utils.default_hash()
            
    #-------------- Definición de columnas ----------
    date_detection = fields.Datetime(
    	string="Date detection",
    	format='%Y-%m-%d %H:%M:%S',
        default=lambda self: datetime.now(),
    	help="Date of the vehicle is detected."
    )

    status = fields.Selection([
        ('001', 'Product not found'),
        ('002', 'Vehicle not found'),
        ('003', 'Different types'),
        ('007', 'Without credit'),
        ('200', 'Ready to pay'),
        ('201', 'Success'),
    ],  default=False,
        string='Status',
        help='Defferent status that be worked with codes number.'
    )

    detection_id = fields.Many2one(
        comodel_name='detected.vehicle',
        string='Detection',
        help='Detection record associated with this record.',
    )

    vehicle_id = fields.Many2one(
        comodel_name='vta.vehicle',
        string='Vehicle',
        help='Vehicle associated after search by plate.'
    )

    plate = fields.Char(string="Placa detectada")

    product_id = fields.Many2one(
        comodel_name='product.template',
        string='Product',
        help='Product finded into search by code.'
    )

    message = fields.Text(
        string="Message",
        help='Message string text to show into pos result.'
    )

    ip_address = fields.Char(
        string="IP Address",
        help='Associated IP address to be wanted from a pos session.'
    )

    processed = fields.Boolean(
        string='Proccessed',
        default=False,
        help='If the detection has been processed.'
    )

    token = fields.Char(
        string='Token',
        compute=_compute_default_token,
        store=True,
        readonly=True,
        force_save=True,
        required=True,
        help='Unique token by record.'
    )
    
    #-------------- Constrains --------------
