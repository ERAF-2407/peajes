# -*- coding:utf-8 -*-
# modulos importados de python
import tqdm, logging

# modulos importados de odoo
from odoo import fields, models, api, _
from odoo.exceptions import UserError, Warning
_logger = logging.getLogger(__name__)


class BaseSynchroObjAvoid(models.Model):
    _name = 'base.synchro.obj.avoid_massive'
    _inherit = 'base.synchro.obj.avoid'
    _description = 'Inherited Synchro Avoid models to massive avoid fields.'


class BaseSynchroObj(models.Model):
    _inherit = 'base.synchro.obj'
    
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
    massive = fields.Boolean(string='In massive sync', default=True, help='In a massive execution, this indicated that this object is active.')
    register = fields.Boolean(string='Register', default=True, help='If this record need be created.')
    update = fields.Boolean(string='Update', default=True, help='After created into remote server, if this is active this record can be updated.')
    update_date_in_massive = fields.Boolean(string='Update date in massive sync', default=True, help='If this is active, the synchronize date of object can be updated in massive sync.')
    massive_avoid_ids = fields.One2many('base.synchro.obj.avoid_massive', 'obj_id')
    
    #-------------- Constrains --------------


class BaseSynchroServer(models.Model):
    _inherit = "base.synchro.server"
  
    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------     
       
    #-------------- Onchanges ---------------- 

    #-------------- Actions -----------

    def action_synchronize_company(self):
        '''
            Realizar sincronizacion de los datos de la compania hacia la compania remota
            @return {dict} result
        '''
        company = self.env.user.company_id
        if not company:
            raise UserError(_('The user is not associated with a company.'))
        if not company.municipality_id or not company.parish_id:
            raise UserError(_('Please Complete the Location info of the Company.'))

        def _extract(synchro, object, ref):
            '''
                Realizar extracto de los datos y campos sincronizables
                @param {BaseSynchro} synchro
                @param {Model} object : Instancia del modelo res.partner|res.company
                @param {string} external_id ref
                @return {dict}
            '''
            synchro._synchronizable_models = ['res.partner'] if object._name == 'res.company' else ['res.country', 'res.country.state', 'res.country.state.municipality', 'res.country.state.municipality.parish']
            return synchro._filter_values( object.read( [ r['name'] for r in synchro._prepare_synchronizable_fields( object._name, ref.avoid_ids.mapped('name') )] )[0] )

        sync_company_object = self.env.ref('vehicle_toll_admin.synchro_object_company_u')
        sync_partner_object = self.env.ref('vehicle_toll_admin.synchro_object_partner_u')

        synchro = self.env['base.synchro'].new()
        synchro.server_url = self.env.ref('vehicle_toll_admin.base_remote_synchro_server').id
        company_data = _extract(synchro, company, sync_company_object)
        partner_data = _extract(synchro, company.partner_id, sync_partner_object)

        partner_data['parish_id'] = company.partner_id.parish_id.code_v2

        # for field in ['country_id', 'state_id', 'municipality_id', 'parish_id']:
        #     company_data[field] = partner_data[field]

        response = synchro.rpc().get('res.company').proccess_sync(company_data, partner_data)
        if response.get('status') == 'fail':
            raise Warning(_(response['message']))

        if response.get('status') == 'create':
            company.write({
                'name': "%s-('%s')"%(company.name, response['id']),
                'prefix': response['id'],
            })

        dt = fields.Datetime.now()
        sync_company_object.write({'synchronize_date': dt})
        sync_partner_object.write({'synchronize_date': dt})

        return {
            'warning':{
                'title': response.get('status').upper(),
                'message': response.get('message')
            }
        }
    
    
    def action_synchronize_company_warehouse(self):
        '''
            Realizar sincronizacion de los datos de la compania hacia el warehouse
            @return {dict} result
        '''
        synchro = self.env['base.synchro'].new()
        synchro.server_url = self.env.ref('vehicle_toll_admin.data_warehouse').id

        company = self.env.company
        data = {
            'name': company.partner_id.name,
            'state': company.state_id.name,
            'token': company.token,
        }

        response = synchro.rpc().get('data.warehouse.toll').sync_toll(data)

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': response.get('status').upper(),
                'message': response.get('message'),
                'type': 'success',
                'sticky': False,
            },
            'next' : {
                'type': 'ir.actions.act_window_close',
            }
        }
        
    #-------------- Metodos auxiliares Varios ---------
    
    #-------------- Métodos default para campos ----------
    
    #-------------- Definición de columnas ----------
    type = fields.Selection([('master', 'Master'), ('warehouse', 'Warehouse')], default='master', string="Type")
    
    #-------------- Constrains --------------
