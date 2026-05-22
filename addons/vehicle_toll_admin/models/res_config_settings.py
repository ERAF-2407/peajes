# -*- coding:utf-8 -*-
# imports desde python
from datetime import datetime

# imports desde odoo
from odoo import models, fields, api, _

class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'
    _description = 'Relational model with res.config.settings'

    #-------------- fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------
    def last_config(self):
        '''
            Obtener las ultimas configuraciones pertinentes al modulo.
            @return {dict}
        '''
        return {
            'send_emails': self.env['ir.config_parameter'].sudo().get_param('vehicle_toll_admin.send_emails'),
            'work_remote': self.env['ir.config_parameter'].sudo().get_param('vehicle_toll_admin.work_remote'),
            'vehicle_img_max_size': float(self.env['ir.config_parameter'].sudo().get_param('vehicle_toll_admin.vehicle_img_max_size')),
        }

    def remote_mode(self):
        '''
            Obtener el valor de la configuracion para "work_remote" o "Trabajo remoto"
            @return {bool}
        '''
        return self.last_config()['work_remote']

    #-------------- Onchanges ----------------    
   
    #-------------- Actions -----------
    
    #-------------- Metodos auxiliares Varios -----

    @api.model
    def get_values(self):
        param = self.env['ir.config_parameter'].sudo()
        res = super(ResConfigSettings, self).get_values()
        res.update(
            send_emails=param.get_param('vehicle_toll_admin.send_emails'),
            work_remote=param.get_param('vehicle_toll_admin.work_remote'),
            vehicle_img_max_size=float(param.get_param('vehicle_toll_admin.vehicle_img_max_size')),
            main_instance=param.get_param('vehicle_toll_admin.main_instance'),
        )
        
        return res
     
    def set_values(self):
        super(ResConfigSettings, self).set_values()
        param = self.env['ir.config_parameter'].sudo()
        param.set_param('vehicle_toll_admin.send_emails', self.send_emails)
        param.set_param('vehicle_toll_admin.work_remote', self.work_remote)
        param.set_param('vehicle_toll_admin.vehicle_img_max_size', self.vehicle_img_max_size)
        param.set_param('vehicle_toll_admin.main_instance', self.main_instance)

    #-------------- Métodos default para campos ----------

    #-------------- Definición de columnas ----------  
    send_emails = fields.Boolean()
    work_remote = fields.Boolean(string='Remote Instance')
    vehicle_img_max_size = fields.Float(string='Size (MB)', digits=(3, 10))
    main_instance = fields.Boolean(string='Instancia Principal')
    

    #-------------- Constrains ----------
