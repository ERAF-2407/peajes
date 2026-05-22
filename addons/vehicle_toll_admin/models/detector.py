# -*- coding:utf-8 -*-
# modulos importados de python
import re
import logging

# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.exceptions import UserError
from odoo.addons.vehicle_toll_admin.scripts import utils

_logger = logging.getLogger(__name__)


class Detectors(models.Model):
    _name = "vta.detector"
    _description = "Create detectors for tolls"
    _rec_name = "name"

    _SELECTION = [
        ("camera", _("Camera")),
        ("cpu", _("Cpu")),
        ("telecomunication", _("Telecomunication")),
    ]
    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------
    @api.model
    def create(self, values):
        '''
            @override: Se valida la mac del dispositivo, se agrega el token por defecto, y se agrega
            la configuracion si esta no existe aun.
        '''
        self._validate_register()
        values['name'] = self._name_detector(values)
        if not values.get('token'):
            values['token'] = utils.default_hash() 
        record = super(Detectors, self).create(values)
        self._add_config(record.type_device, record.id)
        return record

    def write(self, values):
        '''
            @override: Se valida la direccion mac
        '''
        self._validate_register()
        self._constrains_mac(values=values)
        return super(Detectors, self).write(values)

    def _add_config(self, ttype, id):
        '''
            Se agrega la configuracion al detector si es de tipo cpu y no posee una.
            @param {string} ttype
            @param {int} id
        '''
        if self._context.get('synchronizing'):
            return
        if ttype == "cpu" and not self.detector_config_ids:
            self.env["vta.detector.config"].create({"detector_id": id})
       
    #-------------- Onchanges ---------------- 

    #-------------- Actions -----------
    # def action_detector_config(self):
    #     '''
    #         Returna una configuracion de accion de ventana para el llamado 
    #     '''
    #     return { 
    #         'name': "Detector Config",
    #         'view_type': 'form',
    #         'view_mode': 'form',
    #         'view_id': self.env.ref('vehicle_toll_admin.vta_detector_config_form_view').id,
    #         'res_model': 'vta.detector.config',
    #         'type': 'ir.actions.act_window',
    #         'target': 'new',
    #     }
    
    #-------------- Metodos auxiliares Varios ---------
    def _validate_register(self):
        '''
            Validar registro de la mac
            @throws : Si no es un usuario admin el que intenta crear/modificar un registro.
        '''
        if self.env.user.id > 2 and not self.env.user.has_group('vehicle_toll_admin.vta_group_create_detector'):
            raise UserError(_("Only administrator can create a register!"))

    # Procesar direccion mac a mostrar
    def _proccess_mac(self, raise_on_fail=True):
        '''
            Validar y reprocesar direccion mac de un detector.
            @throws : Si raise_on_fail es True y hay algun error.
            @return {string}
        '''
        if self.mac:
            msg = None
            mac = self.mac.upper()
            if len(mac) < 12:
                msg = _("Address MAC ( %s ) should have a 12 digits!" % mac)
            elif not re.search(r'[0-9A-F]{12,12}', mac):
                msg = _("Invalid MAC format! ( %s )" % mac)

            if msg:
                if raise_on_fail:
                    raise UserError(msg)
                else:
                    _logger.info(msg)
                    return
            return ':'.join(mac[i - 1] + mac[i] for i in range(1, len(mac), 2))
    
    
    def _name_detector(self, values):
        '''
            Determina el nombre del dispositivo basandose en el prefijo de la compania.
            @params {dict} values
            @throws : Si no existe un prefijo para la compania.
            @return {string}
        '''
        prefix = self.env['res.company'].browse(int(values.get('company_id') or self.env.user.company_id.id)).prefix
        if not prefix:
            raise UserError(_('A prefix for company has not been indicated, please synchronize all data first!.'))
        type_device = values['type_device']
        for tup in self._SELECTION:
            if tup[0] == type_device:
                name = tup[0][0:3].upper()
                break
        count = self.search_count([("type_device", "=", type_device)]) + 1
        return prefix.upper() + "-" + name + '-' + str(count).rjust(4, '0')

    #-------------- Métodos default para campos ----------
    def compute_channel_ids(self):
        '''
            Realizar computo para agregar los valores de los canales enlazados
        '''
        for record in self:
            channels = self.env['vta.channel'].search([('detector_ids', 'in', record.id)])
            record.channel_ids = [(6, 0, channels.ids)]
    
    @api.depends('mac')
    def compute_display_mac(self):
        '''
            Computo para la direccion mac.
        '''
        for record in self:
            record.display_mac = record._proccess_mac(raise_on_fail=False)

    def _compute_default_token(self):
        '''
            Realizar computo para el token por defecto.
        '''
        for record in self:
            record.token = utils.default_hash()

    #-------------- Definición de columnas ----------
    name = fields.Char(
        string="Name",
        readonly=True,
        help='Added sequential to identify the device.'
    )
    
    channel_ids = fields.Many2many(
        comodel_name='vta.channel',
        string="Channels",
        compute=compute_channel_ids,
        readonly=True,
        help='When a device is added to a channel, this is recalculated.'
    )

    mac = fields.Char(
        string="MAC Address",
        required=True,
        size=12,
        help='MAC address original.'
    )

    display_mac = fields.Char(
        string="MAC Address",
        compute=compute_display_mac,
        help='MAC address computed to show.'
    )

    type_device = fields.Selection(
        lambda self: self._SELECTION,
        string="Type Device",
        required=True,
        help='One of the various types of devices availables.'
    )

    company_id = fields.Many2one(
        comodel_name="res.company",
        string="Company",
        default=lambda self: self.env.user.company_id.id,
        help='Asociated company',
    )

    type_net = fields.Selection([
        ("tensorFlow","TensorFlow"),
        ("pytorch","Pytorch"),
        ("darknet","Darknet"),
        ("mixto","Mixto"),
    ],  string='Type Net',
        help='Type of the net.'
    )

    detector_config_ids = fields.One2many(
        comodel_name='vta.detector.config',
        inverse_name='detector_id',
        string="Config",
        help='Config to the detector.',
    )
            
    token = fields.Char(
        string='Token',
        compute=_compute_default_token,
        store=True,
        readonly=True,
        force_save=True,
        required=True,
        help='Unique token for this record.',
    )
    
    #-------------- Constrains --------------
    @api.constrains('mac')
    def _constrains_mac(self, values=None):
        '''
            Restriccion para que solo exista una sola mac
            @param {dict} values
            @throws: Si la mac ya existe.
        '''
        mac = values.get('mac') if values != None and values.get('mac') else self.mac
        if self.search_count([('mac','=',mac)]) > 1:
            raise UserError(_("MAC Address already in use."))