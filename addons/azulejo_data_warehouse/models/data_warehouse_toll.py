# -*- coding:utf-8 -*-
# modulos importados de python
import logging


# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.addons.azulejo_data_warehouse.scripts import utils

_logger = logging.getLogger(__name__)

class DataWarehouseObj(models.Model):
    _name = 'data.warehouse.toll'
    
    
    name = fields.Char()
    state = fields.Char()
    token = fields.Char()
    
    # Metodo para syncronizar la data del peaje, Nombre y token
    @api.model
    def sync_toll(self, data):
        toll = self.search([('token', '=', data['token'])])
        if toll:
            toll.write({
                'name': data['name'],
                'state': data['state'],
            })

            return {
                    'status':'exists',
                    'message': _('Ya existe el registro.')
            }
            
        self.create({
            'name': data['name'],
            'token': data['token'],
            'state': data['state'],
        })
            
        return {
                'status':'create',
                'message': _('Sincronizacion exitosa')
        }