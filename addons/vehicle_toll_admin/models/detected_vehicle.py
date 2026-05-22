# -*- coding:utf-8 -*-
# modulos importados de python

# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.addons.vehicle_toll_admin.scripts import utils
# from odoo.addons.bus.models import bus
from odoo.addons.bus.controllers.main import BusController

class DetectedVehicle(models.Model):
    _name = "detected.vehicle"
    _description = "Management of detected vehicles"
    _rec_name = 'plate'
    
    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    # ------------- name_search ----------

    #-------------- CRUD ----------     
    @api.model
    def create(self, values):
        '''
            @override: Agregar token al momento de crear un nuevo registro.
        '''
        if not values.get('token'):
            values['token'] = utils.default_hash()
        return super(DetectedVehicle, self).create(values)
       
    #-------------- Onchanges ---------------- 

    #-------------- Actions -----------
    
    #-------------- Metodos auxiliares Varios ---------
    @api.model
    def automatic_pay(self, params):
        '''
            Devuelve el resultado de la operacion de busqueda realizada, este resultado se guarda en la de 
            registros en espera (vta.detected.vehicle.await) a ser evaluado posteriormente.
            @params {dict} params
            @params {string} params.type
            @params {string} params.plate
            @params {int} params.vehicle_id
            @return {dict}
        '''
        self = self.sudo()
        detection_await = self.env['vta.detected.vehicle.await']
        vehicle = self.env['vta.vehicle'].search([('plate', '=', params['plate'])])
        ip_address = params.get('ip_address')
        del params['ip_address']

        # self.env['bus.bus'].sendone('detection_channel', {'plate_detected': True})
        notifation = []

        product = self.env['product.template'].search([('default_code', '=', params['type'])])
        if not product:
            vehicle_await = detection_await.create({
                'status': '001',
                'ip_address': ip_address,
                'plate': params['plate'],
                'message': _('Finded vehicle plate %s but the product for this type code (%s) not has been found.' % (params['plate'], params['type']) )
            }).read(['status', 'message'])[0]
            vehicle_await['plate'] = params['plate']
            notifation.append([ip_address, vehicle_await])
            self.env['bus.bus'].sendmany(notifation)
            return vehicle_await

        # if not product.is_exonered:
        if not vehicle:
            vehicle_await = detection_await.create({
                'status': '002',
                'ip_address': ip_address,
                'product_id': product.id,
                'plate': params['plate'],
                'message': _('The vehicle not with plate %s not has been registered.' % params['plate']),
            }).read(['status', 'message'])[0]
            vehicle_await['plate'] = params['plate']
            notifation.append([ip_address, vehicle_await])
            self.env['bus.bus'].sendmany(notifation)
            return vehicle_await

        if not vehicle.product_id:  
            vehicle.write({
                "product_id": product.id,
                "min_amount" : product.min_amount,
            })

        if vehicle.product_id.id != product.id:
            vehicle_await = detection_await.create({
                'status': '003',
                'vehicle_id': vehicle.id,
                'plate': params['plate'],
                'product_id': product.id,
                'ip_address': ip_address,
                'message': _('The detected vehicle type does not match the registered vehicle type. Registered (%s) and finded (%s)' % (vehicle.product_id.default_code, product.default_code))
            }).read(['status', 'message'])[0]
            vehicle_await['plate'] = params['plate']
            notifation.append([ip_address, vehicle_await])
            self.env['bus.bus'].sendmany(notifation)
            return vehicle_await
        
        wallet = self.env['vta.wallet'].search([('user_id', '=', vehicle.owner_id.id)])
        if wallet.balance <= vehicle.min_amount:
            vehicle_await = detection_await.create({
                'status': '007',
                'vehicle_id': vehicle.id,
                'plate': params['plate'],
                'product_id': product.id,
                'ip_address': ip_address,
                'message': _('Wallet for detecte vehicle (%s) not have credit available.' % vehicle.plate)
            }).read(['status', 'message'])[0]
            vehicle_await['plate'] = params['plate']
            notifation.append([ip_address, vehicle_await])
            self.env['bus.bus'].sendmany(notifation)
            return vehicle_await
        
        del params['type']
        params['vehicle_id'] = vehicle.id
        record = self.create(params)

        result = detection_await.create({
            'detection_id': record.id,
            'status': '200',
            'vehicle_id': vehicle.id,
            'plate': params['plate'],
            'product_id': product.id,
            'message': _('Vehicle detected and ready to pay: plate is %s and price: %s' % (params['plate'], str(product.list_price)) ),
            'ip_address': ip_address,
        }).read(['status', 'message'])[0]
        result['plate'] = params['plate']
        notifation.append([ip_address, result])
        self.env['bus.bus'].sendmany(notifation)
        return result
    
    #-------------- Métodos default para campos ----------
    @api.depends('plate', 'vehicle_type')
    def _compute_name(self):
        '''
            Realizar compute del name del registro.
        '''
        for record in self:
            record.name = '{}, {}'.format( record.date_detection, record.plate or '//')
     
    def _compute_default_token(self):
        '''
            Realizar compute del token por defecto.
        '''
        for record in self:
            record.token = utils.default_hash()
     
    #-------------- Definición de columnas ----------
    name = fields.Char(
        string='Name',
        compute=_compute_name,
        recompute=True,
        help='Name of the record.',
    )

    date_detection = fields.Datetime(
    	string="Date detection",
    	format='%Y-%m-%d %H:%M:%S',
    	help="Date of the vehicle is detected."
    )

    vehicle_type = fields.Selection([
        ('light_vehicle', _("Light Vehicle")),  #'liviano' = CCP0001
        ('microbus', _("Microbus")),            #'microbus' = CCP0002
        ('bus', _("Bus")),                      #'bus' = CCP0003
        ('c350', _("C350")),                    #'c350' = CCP0004
        ('c750', _("C750")),                    #'c750' = CCP0005
        ('truck', _("Truck")),                  #'camion' = CCP0006, CCP0007, CCP0008, CCP0009, CCP0010
    ],string="Vehicle Type",
      help="Vehicle type that has been detected."
    )
    
    scorev = fields.Float(
        string='Score-V',
        help='Score float field',
    )

    plate = fields.Char(
        string='Plate',
        help='Plate detected.'
    )

    company_id = fields.Many2one(
        comodel_name='res.company',
        string='Company',
        help='Company asocciated to this record.'
    )

    vehicle_id = fields.Many2one(
        comodel_name='vta.vehicle',
        string='Vehicle Found',
        help='Finded vehicle after plate detected.'
    )
            
    token = fields.Char(
        string='Token',
        compute=_compute_default_token,
        store=True,
        readonly=True,
        force_save=True,
        required=True,
        help='Unique token for this record.'
    )
    

    #-------------- Constrains --------------
