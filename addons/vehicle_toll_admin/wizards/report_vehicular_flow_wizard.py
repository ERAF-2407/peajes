 # -*- coding:utf-8 -*-
# modulos importados de python
from datetime import date, datetime, timedelta
import logging
from collections import defaultdict 
from dateutil.relativedelta import relativedelta
import tqdm
import time


# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.addons.vehicle_toll_admin.scripts import utils

_logger = logging.getLogger(__name__)

class ReportVehicularFlowWizard(models.TransientModel):
    _name = "vta.report.vehicular.flow.wizard"
    _inherit = 'vta.base.report.wizard'
    _description = "Wizard to report of vehicular flow"
    
    by_date = fields.Boolean(default=True)
    date_from = fields.Date(string='From')
    date_to = fields.Date(string='To')

    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------

    def print_report(self):
        '''
        Imprime el reporte PDF de pagos realizados agrupando por compañía y productos.
        @return {dict} Acción de reporte
        '''        
        s = time.time()
        valited = False
        products = self.env['product.template'].search([
            ('pos_categ_id', '=', self.env.ref('vehicle_toll_admin.vta_pos_category_vehicle').id),
            ('available_in_pos', '=', True)
        ], order="sequence asc")

        payment_methods = self.env['pos.payment.method'].sudo().search([])

        payment_names = defaultdict(list)
        method_names = []
        for method in payment_methods:
            name_normalized = method.name.strip().lower()
            payment_names[method.id] = name_normalized
            method_names.append(name_normalized)

        flow_dict = {}
        for product in products:
            key = product.display_name
            flow_dict[key] = {
                **{name: 0 for name in method_names},  # Usar nombres normalizados
                'total': 0,
                'mixto': 0,  
                'transito vehicular': 0, 
                'price': product.list_price,
                'type': key
            }

        turns = self.env['vta.team.turn'].search([('check_in', '!=', 0), ('check_out', '!=', 0)])
        orders = self.env['pos.order']

        payments_by_order = defaultdict(list)
        for date_key, grp in utils.get_session_by_turns(self, turns, self.date_from, self.date_to, True).items():
            for turn in grp['turns']:
                orders += turn['sessions'].mapped('order_ids')
        
        valited = True if orders  else False
        if not valited:
            self.validated_data(valited)
        self.env.cr.execute( "select pos_order_id, payment_method_id from pos_payment where pos_order_id in (%s) " % ','.join([ str(o.id) for o in orders ]) )
        payments = self.env.cr.dictfetchall()

        for p in payments:
            payments_by_order[p['pos_order_id']].append(payment_names[p['payment_method_id']])

        total_exonerated = 0

        for line in orders.mapped('lines'):
            product = line.product_id.product_tmpl_id
            key = product.display_name

            order = line.order_id
            payment_methods = payments_by_order.get(order.id, [])
            method = 'mixto' if len(payment_methods) > 1 else (payment_methods[0] if payment_methods else 'desconocido')

            if method not in flow_dict[key]:
                continue

            flow_dict[key][method] += line.qty
            flow_dict[key]['total'] += line.qty

            # Excluir "Exonerado" y "Tarjeta prepagada" del tránsito vehicular
            excluded_methods = {'exonerado', 'tarjeta prepagada'}  # Nombres normalizados
            if method not in excluded_methods:
                flow_dict[key]['transito vehicular'] += line.qty

            # Se suma los exonerados con el monto total de transito vehicular
            if method == 'exonerado':
                total_exonerated += line.qty
                _logger.debug("Acumulando vehículo exonerado: Producto=%s, Cantidad=%s", key, line.qty)

        vehicule_flow = list(flow_dict.values())

        totals = {key: 0 for key in method_names}
        totals.update({'total': 0, 'mixto': 0, 'transito vehicular': 0})
        for item in vehicule_flow:
            for key in totals:
                totals[key] += item.get(key, 0)

        now = fields.Datetime.now()

        data = {
            'rows': vehicule_flow,
            'totals': totals,
            'today': now.strftime('%d-%m-%Y'),
            'hours': now.strftime('%I:%M %p'),
            'filtered': (self.date_from, self.date_to),
        }

        _logger.info(['Ended', time.time() - s])

        # Ended < 10

        report = self.env.ref('vehicle_toll_admin.vehicle_flow_report')
        return report.report_action(self, data=data)


    #-------------- Onchanges ----------------

    #-------------- Actions -----------
    
    #-------------- Metodos auxiliares Varios ---------
    
    #-------------- Métodos default para campos ----------
    
    #-------------- Definición de columnas ----------

    #-------------- Constrains -------------
