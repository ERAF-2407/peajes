# -*- coding:utf-8 -*-
# modulos importados de python

# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.exceptions import UserError
from odoo.addons.vehicle_toll_admin.scripts import utils

class DetectorConfig(models.Model):
    _name = "vta.detector.config"
    _description = "All configs detector option."
    
    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------
    @api.model
    def create(self, values):
        '''
            @override: Se agrega el token por defecto al crear un registro.
        '''
        if not values.get('token'):
            values['token'] = utils.default_hash()
        return super(DetectorConfig, self).create(values)
       
    #-------------- Onchanges ---------------- 

    #-------------- Actions -----------
    
    #-------------- Metodos auxiliares Varios ---------

    #-------------- Métodos default para campos ----------
    def _compute_default_token(self):
        '''
            Realizar computo del token.
        '''
        for record in self:
            record.token = utils.default_hash()
    
    #-------------- Definición de columnas ----------
    g = fields.Integer(
        string="g",
        default=80,
        required=True,
        help='G field coordinate.'
    )
    
    yi = fields.Integer(
        string="yi",
        default=300,
        required=True,
        help='YI field coordinate.'
    )

    xi = fields.Integer(
        string="xi",
        default=1100,
        required=True,
        help='XI field coordinate.'
    )

    xf = fields.Integer(
        string="xf",
        default=2800,
        required=True,
        help='XF field coordinate.'
    )

    yf = fields.Integer(
        string="yf",
        default=1180,
        required=True,
        help='YF field coordinate.'
    )

    lateral = fields.Integer(
        string="Lateral",
        default=400,
        required=True,
        help='Lateral field info.'
    )    
    
    umbral = fields.Float(
        string="Umbral",
        default=0.15,
        required=True,
        help='Umbral field info.'
    )

    brecha = fields.Float(
        string="Brecha",
        default=1.5,
        required=True,
        help='Gap field info.'
    )

    precision = fields.Float(
        string="Precision",
        default=0.2,
        required=True,
        help='Precisition field info.'
    )

    objetos = fields.Selection([
        ("lw", "Lightweight"),
        ("bus", "Bus"),
        ("wv", "Weight Vehicle")
    ],  string="Objetos",
        default='lw',
        help='Objects field info.'
    )

    XI = fields.Integer(
        string="XI",
        default=1000,
        required=True,
        help='XI field coordinate.'
    )

    YI = fields.Integer(
        string="YI",
        default=200,
        required=True,
        help='YI field coordinate.'
    )

    XF = fields.Integer(
        string="XF",
        default=3000,
        required=True,
        help='XF field coordinate.'
    )

    YF = fields.Integer(
        string="YF",
        default=1850,
        required=True,
        help='YF field coordinate.'
    )

    detector_id = fields.Many2one(
        comodel_name="vta.detector",
        help='XF field coordinate.',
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

    company_id = fields.Many2one(related='detector_id.company_id')
    
    #-------------- Constrains --------------
