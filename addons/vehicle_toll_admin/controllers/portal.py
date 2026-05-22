# -*- coding: utf-8 -*-
import json
import mimetypes

from odoo import http, _
from odoo.http import request, route
from odoo.addons.portal.controllers.portal import CustomerPortal
from odoo.addons.vehicle_toll_admin import controllers
from odoo.addons.vehicle_toll_admin.scripts.utils import Form, try_action


import logging
import base64 #add

_logger = logging.getLogger(__name__)

class InheritCustomerPortal(CustomerPortal):

    @route(['/my', '/my/home'], type='http', auth="user", website=True)
    def home(self, **post):
        if not request.env.user.is_validated and request.env.user.is_driver():
            return http.redirect_with_hash(controllers.login.URL_VALIDATION_VIEW)
        if request.env.uid > 2 and request.env.user.group_id != request.env.ref('vehicle_toll_admin.vta_group_driver') and request.env.user.group_id != request.env.ref('vehicle_toll_admin.vta_group_administrador'):
            return http.redirect_with_hash('/web')
            
        values = self._prepare_home_portal_values()
        return request.render("vehicle_toll_admin.vta_profile_template", values)
    
    @route('/my/ajax/personal', type='json', auth='user', website=True)
    def get_personal_data(self, **post):
        data = request.env.user.partner_id.read(['id', 'name', 'last_name', 'identification', 'email'])[0]
        for k, v in data.items():
            data[k] = v if v else ''
        
        return {
            'editable': post.get('editable', '0'),
            'data': data
        }

    @route('/my/ajax/update/<model("res.partner"):record>', methods=['POST'], type='json', auth='user', website=True)
    def update_personal_data(self, record, **post):
        def callback():
            cedula = post.get('identification', '').strip().upper()
            if cedula:
                duplicate = request.env['res.partner'].sudo().search([
                    ('id', '!=', record.id),
                    ('identification', '=', cedula)
                ], limit=1)
                if duplicate:
                    raise ValueError(_('Ya existe una billetera asociada a esta cedula.'))
                    
            Form(request.env, record).filter_fields(post).write()
            return {
                'message': _('Profile data has been update correctly.'),
                'refresh': 'profile_info',
            }
        return try_action(callback, record)

    @route('/vehicle/ajax', type='json', auth='user', website=True)
    def get_vehicles_data(self):
        def callback():
            return {
                'status': 'ok',
                'data': self._read_vehicles(request.env['vta.vehicle'].search([('owner_id', '=', request.env.user.id)])),
                'completed': request.env.user.is_profile_completed(),
            }
        return try_action(callback)
    
    # Prepara la data de opciones que se mostraran en el el formulario.
    @route('/vehicle/wizard/open', type='json', auth='user', website=True)
    def get_vehicle_data_for_wizard(self):
        toll_pos_category = request.env.ref('vehicle_toll_admin.vta_pos_category_vehicle')        
        return {
            'action': '/vehicle/ajax/add',
            'types': request.env['vta.vehicle.category'].search_read([], ['id', 'name']),
            'brands': request.env['vta.vehicle.brand'].search_read([], ['id', 'name']),
            'colors': request.env['vta.vehicle']._COLORS,
            'uses': request.env['vta.vehicle']._USES,
            'max_size': request.env['res.config.settings'].sudo().last_config()['vehicle_img_max_size'],
            'products': request.env['product.template'].sudo().search_read([('vehicle_categ_id', '!=', False)], ['id', 'name']),
        }

    # @route('/vehicle/wizard/products/load', type='json', auth='user', website=True)
    # def get_product_data_for_wizard(self,categ_id):
    #     toll_pos_category = request.env.ref('vehicle_toll_admin.vta_pos_category_vehicle')
    #     products = request.env['product.template'].sudo().search_read([('vehicle_categ_id', '=', int(categ_id)),('pos_categ_id', '=', toll_pos_category.id)],['id','name','list_price'])
    #     return products

    @route('/vehicle/ajax/add', type='json', auth='user', website=True)
    def save_vehicle_data(self, **post):
        def callback():
            post['wallet_id'] = request.env.user.get_wallet().id
            record = Form(request.env, 'vta.vehicle').filter_fields(post).create()
            img = post.get('attachment')
            if img:
                del post['attachment']
            if img:
                record.write({
                    'photo_id': self.add_attachment(img, record)
                })
            # reconstruccion de valores en formato [camp1, camp2, c3, c4, c5] para las columnas del datatable
            return {
                'message': _('Vehicle has been added.'),
                'data': [ self._get_ajax_vehicle_table_columns(record)[1:] ], # datos a agregar - id,
                'refresh': 'table.vehicle', # nombre de la tabla a buscar],
                'refresh_type': 'add',
                'clear': False,
            }
        return try_action(callback)

    # Preparar datos para los detalles del vehiculos
    @route('/vehicle/wizard/open/details/<model("vta.vehicle"):record>', type='json', auth='user', website=True)
    def get_vehicle_data_for_wizard_details(self, record):
        data = self._read_vehicles([record])[0]
        data.update( self.get_vehicle_data_for_wizard() )
        data['color'] = [option for option in record._COLORS if option[1] == data['color']][0] # extract (key, value) desde selections
        data['vehicle_use'] = [use for use in record._USES if use[1] == data['vehicle_use']][0] # extract (key, value) desde selections
        data['action'] = '/vehicle/ajax/update/' + str(record.id)
        data['readonly_plate'] = True
        return data
        
    @route('/vehicle/ajax/update/<model("vta.vehicle"):record>', methods=['POST'], type='json', auth='user', website=True)
    def update_vehicle_data(self, record, **post):
        def callback():
            img = post.get('attachment')
            if img:
                del post['attachment']
                post['photo_id'] = self.add_attachment(img, record).id

            Form(request.env, record).filter_fields(post).write()
            return {
                'message': _('Vehicle data has been upated!.'),
                'data': [ self._get_ajax_vehicle_table_columns(record)[1:] ],
                'refresh': 'table.vehicle',
                'refresh_type': 'update',
                'clear': False,
            }
        return try_action(callback, record)
    
    # remover un vehiculo
    @route('/vehicle/wizard/open/delete/confirm/<model("vta.vehicle"):record>', type='json', auth='user', website=True, methods=['POST'])
    def vehicle_delete(self, record, **post):
        if post.get('modal'):
            return record.read(['id', 'plate'])[0]
    
        def callback():
            record.unlink()
            return {
                'message': _('Vehicle has been removed!.'),
                'refresh': 'table.vehicle',
                'refresh_type': 'remove',
                'clear': False,
            }
        return try_action(callback, record.id)

    # AUX    
    # Recibo un registro de vehiculos y procesa campos para mostrar en el website.
    def _read_vehicles(self, records, fields=[]):
        vehicles = []
        for vehicle in records:
            vehicles.append(vehicle.read(fields)[0])
            vehicles[-1]['color'] = dict(vehicle.fields_get(allfields=['color'])['color']['selection'])[vehicle.color]
            vehicles[-1]['vehicle_use'] = dict(vehicle.fields_get(allfields=['vehicle_use'])['vehicle_use']['selection'])[vehicle.vehicle_use]
        return vehicles
    
    # Prepara la data para generar linea de registro para un vehiculo en la tabla.
    def _get_ajax_vehicle_table_columns(self, record):
        fields = ['id', 'img_datas', 'plate', 'brand_id', 'model', 'product_id', 'vehicle_type_id', 'vehicle_use'] #add 'attachment'
        table_columns = list(self._read_vehicles([record], fields=fields)[0].values())
        for i, v in enumerate(table_columns):
            if isinstance(v, tuple):
                table_columns[i] = v[1]
        # formato para crear botones en las columnas.
        table_columns[1] = {
            'template_ids': ['vehicle_image'],
            'data': {
                'img_datas': table_columns[1]
            }
        }
        table_columns[-1] = {
            'template_ids': ['vehicle_actions', ], # templates a cargar
            'data': {
                'vehicle_id': record.id, # data para los templates
            }
        }
        return table_columns

    def add_attachment(self, img, record):
        attachment = request.env['ir.attachment'].sudo().create({
            'name': img['filename'],
            'datas': img['data'],
            'res_model': record._name,
            'res_id': record.id,
            'mimetype': img['mimetype'],
        })
        return attachment