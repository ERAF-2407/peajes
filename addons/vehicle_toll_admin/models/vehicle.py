# -*- coding:utf-8 -*-
# modulos importados de python
import logging
import base64, sys

# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.exceptions import UserError, Warning
from odoo.addons.vehicle_toll_admin.scripts import utils

_logger = logging.getLogger(__name__)


class Vehicle(models.Model):
    _name = 'vta.vehicle'
    # _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'plate'
    _description = 'All availables and registereds vehicles into.'

    _USES = [
        ('my', _('Vehicle of my property')),
        ('family', _('Family member\'s vehicle')),
        ('asigned', _('Assigned work vehicle')),
    ]

    _COLORS = [
        ('yellow', _('Yellow')),
        ('blue', _('Blue')),
        ('white', _('White')),
        ('gold', _('Golden')),
        ('gray', _('Gray')),
        ('orange', _('Orange')),
        ('black', _('Black')),
        ('brown', _('Brown')),
        ('purple', _('Purple')),
        ('red', _('Red')),
        ('pink', _('Pink')),
        ('green', _('Green')),
    ]
    
    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------     
    @api.model
    def create(self, values):
        '''
            @override: Se agrega el token nuevo al momento de crear un registro
            a demas de evaluar la placa y actualizar los registros dependecia.
        '''
        values['plate'] = self.validate_plate_format(values['plate'])
        self.unique_plate(values['plate'])
        if not values.get('token'):
            values['token'] = utils.default_hash()
        record = super(Vehicle, self).create(values)
        record.update_dependendies()
        return record

    def write(self, values):
        '''
            @override: Se actualizan las dependencias al actualizar
            las placas.
        '''
        res = super(Vehicle, self).write(values)
        self.browse(self.id).update_dependendies()
        return res

    def update_dependendies(self):
        '''
            Actualizar objetos dependecias.
            @description: Cuando se crea/actualiza algun registro, a los objetos dependencia se debe actualizar
            la fecha de edicion (write_date) para que ese objeto este disponible en los registros
            que seran enviados en el mapa de sincronizacion.
        '''
        self.wallet_id.write({
            'write_date': fields.Datetime.now()
        })

    #-------------- Onchanges ---------------- 
    @api.onchange('photo_id')
    def _onchange_photo_id(self):
        '''
            Se evalua el tamano del archivo a ser cargado en funcion de la configuracion maxima indicada.
            @throws: Warning si la foto no tiene el tamano adecuado.
        '''
        if self.photo_id:
            img = base64.b64decode(self.img_datas)
            mb = (sys.getsizeof(img) / 1024) / 1024
            limitMB = self.env['res.config.settings'].last_config()['vehicle_img_max_size'] or 5
            if mb >= limitMB:
                self.photo_id = False
                return {
                    'source': [],
                    'warning':{
                        'title': _('Photo Limit Exceeds'),
                        'message': _('The file weight exceeds the limit of {} MB.'.format(limitMB) )
                    }
                }

    #-------------- Actions -----------
    
    #-------------- Metodos auxiliares Varios ---------
    
    #-------------- Métodos default para campos ----------
    @api.depends('owner_id')
    def _compute_owner(self):
        '''
            Realizar concatenacion del nombre del dueno del vehiculo, nombre + apellido
        '''
        for record in self:
            record.owner = "{} {}".format(record.owner_id.name, record.owner_lastname)
    
    def _compute_default_token(self):
        '''
            Realizar computo del token por default para el registro.
        '''
        for record in self:
            record.token = utils.default_hash()
    
    #-------------- Definición de columnas ----------
    wallet_id = fields.Many2one(
        comodel_name='vta.wallet',
    )

    owner_id = fields.Many2one(
        related='wallet_id.user_id',
    )

    owner_lastname = fields.Char(
        related='wallet_id.user_id.last_name',
        store=True
    )

    owner = fields.Char(
        compute=_compute_owner,
        store=True,
    )

    plate = fields.Char(
        string="Plate",
        required=True
    )

    vehicle_type_id = fields.Many2one(
        related='product_id.vehicle_categ_id',
        store=True
    )
    
    brand_id = fields.Many2one(
        'vta.vehicle.brand',
        string='Brand',
        
    )

    model = fields.Char(
        string='Model',
        
    )

    color = fields.Selection(
        _COLORS,  
        string="Color",
        
    )

    vehicle_use = fields.Selection(
        _USES,
        string='Use',
        default='my'
    )

    product_id = fields.Many2one(
        comodel_name="product.template"
    )

    min_amount = fields.Float(
        string = "Minimum amount"
    )
    
    token = fields.Char(
        string='Token',
        compute=_compute_default_token,
        store=True,
        readonly=True,
        force_save=True,
        required=True,
    )

    photo_id = fields.Many2one(
        'ir.attachment', 
        string = "Attachment", 
        help = "Upload an image", 
    )

    img_name = fields.Char(
        related = 'photo_id.name',
    )

    img_url = fields.Char(
        related = 'photo_id.url',
    )

    img_datas = fields.Binary(
        related = 'photo_id.datas',
    )

    #-------------- Constrains --------------
    def validate_plate_format(self, plate):
        '''
            Constrain para validacion del formato y longitud de la placa
        '''
        plate = plate.upper().replace('-', '')
        if len(plate) not in (6, 7):
            raise Warning(_('Invalid format for plate!. Spected six or seven digits format!.'))
        return plate

    def unique_plate(self, plate, count=0):
        '''
            Evaluar numeros de placa unicos.
        '''
        if self.search_count([('plate', '=', plate)]) > count:
            raise Warning(_('This license plate %s already exists!.' % plate))
