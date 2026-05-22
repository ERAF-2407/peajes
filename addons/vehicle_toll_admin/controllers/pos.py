# -*- coding: utf-8 -*-
import json
from datetime import datetime, date, timedelta

from odoo import http
from odoo.http import request
from odoo import _
from odoo.exceptions import AccessError, UserError, ValidationError

import logging
_logger = logging.getLogger(__name__)

class PosController(http.Controller):    
    
    @http.route(['/autopay/process/poll'], type="json", auth="public")
    def payment_status_poll(self, **post):
        source = request.env['vta.detected.vehicle.await'].await_resource(post.get('ip'))
        if not source:
            return {
                'status': False,
                'message': _('Without result')
            }

        return {
            'data': source,
            'status': True,
            'message': _('Finded record')
        }

    @http.route(['/treasurer/validation'], type="json",auth="public")
    def advance_cash_treasurer(self, **post):
        validate_type = post['validate_type']

        user_advance = request.env['res.users'].check_user_credentials(post['login'], post['passw'], validate_type, True)

        if isinstance(user_advance, dict):
            return user_advance
            
        if validate_type == 'exonerated':
            return {
                'status': True
            }
        if validate_type == 'reprintadvance':
            advence_id = request.env['pos.advance'].sudo().search([('request_user_id', '=', user_advance.id),('session_id', '=', post['session_id'])], order='id DESC', limit=1)
            if not advence_id:
                return{
                    'status': False,
                    'message': _('No hay Avances para reimprimir.')
                }
            if advence_id:
                difference_in_minutes = (datetime.now() - (advence_id.create_date - timedelta(hours=4))).total_seconds() / 60
                if difference_in_minutes > 30 or difference_in_minutes < 0:
                    return {
                        'status': False,
                        'message': _('El tiempo transcurrido desde la creación es mayor a 30 minutos.')
                    }
                amount_dict = json.loads(advence_id.amount_json)
                values = list(amount_dict.values())
                data = [{
                    'session_id': advence_id.session_id.id,
                    'session': advence_id.session_id.config_id.name,
                    'cashier': advence_id.cashier,
                    'request_user': user_advance.name,
                    'request_user_id': user_advance.id,
                    'amount_json': json.dumps(advence_id.amount_json),
                    'amount_total': advence_id.amount_total,
                    'order_ids': advence_id.order_ids,
                    'amounts': values,  
                    'correlative': advence_id.correlative,
                }]
                return{
                    'status': True,
                    'data': data
                }
                
        session = request.env['pos.session'].browse([post['session_id']])
        exonerated_id = request.env.ref('vehicle_toll_admin.vta_exonerated_payment_method').id
        prepaid_id = request.env.ref('vehicle_toll_admin.vta_wallet_prepaid_method').id
        datas = []
        
        order_ids = session.order_ids.filtered(lambda order: order.processed == False)
        
        if not order_ids:
            return {
                'status': False,
                'message': _('No hay cobros pendientes por avance.')
            }
    
        _order_ids = ', '.join([str(id) for id in order_ids.ids])
        request._cr.execute(f"SELECT json_agg(DISTINCT(cashier)) cashiers FROM pos_order WHERE id IN ({_order_ids})")
        cashiers = request._cr.dictfetchone()['cashiers']

        for cashier in cashiers:
            amounts = {}
            for method in request.env['pos.payment.method'].search([('show_in_advances', '=', True)], order='name asc'):
                amounts.setdefault(method.name, [method.name, 0.00])
            orders = session.order_ids.filtered(lambda order: order.processed == False and order.cashier == cashier)
            payments = orders.mapped('payment_ids')
            amount_total = 0
            for payment in payments:
                current_method = payment.payment_method_id
                if not current_method.show_in_advances:
                    continue
                amounts.setdefault(current_method.name, [current_method.name, 0.00])
                amounts[current_method.name][1] += payment.amount if exonerated_id != current_method.id else payment.amount_exonerated
                if prepaid_id == current_method.id:
                    amounts[current_method.name][1] += payment.amount_prepaid
                if current_method.method_type == 'payable':
                    amount_total += payment.amount
            
            monetary_cone = [denomination.display_name for denomination in request.env['pos.denomination'].get_current()]

            data = {
                'session_id': session.id,
                'session': session.config_id.name,
                'cashier': cashier,
                'request_user': user_advance.name,
                'request_user_id': user_advance.id,
                'amount_json': json.dumps(amounts),
                'amount_total': amount_total,
                'order_ids': [(6,0,orders.ids)] if orders else []
            }
            advence_id = request.env['pos.advance'].sudo().create(data)
            data['amounts'] = list(amounts.values())
            data['cone'] = monetary_cone
            data['correlative'] = advence_id.correlative
            datas.append(data)
        
        order_ids._onchange_pos_advance_id()
        return{
            'status': True,
            'data': datas            
        } 
        
    @http.route(['/wallet/prepaid/barcode/validate'], type="json", auth="public")
    def wallet_prepaid_validate(self, **post):
        barcode = post['barcode']
        amount = float(post['amount'])

        card = request.env['vta.wallet.prepaid.card'].search([('barcode', '=', barcode)])
        
        if not card:
            return {
                'status': False,
                'message': _('Esta tarjeta no se encuentra registrada.')
            }
        
        wallet_prepaid = card.wallet_prepaid_id
        
        if amount > wallet_prepaid.amount:
            return {
                'status': False,
                'message': _('Saldo insuficiente.')
            }
        
        wallet_prepaid.write({
            'amount': wallet_prepaid.amount - amount,
            'pivot_balance': wallet_prepaid.pivot_balance + amount,
        })

        request.env['vta.wallet.movement'].create({
            'amount': amount * (-1),
            'balance': wallet_prepaid.amount,
            'payment_date': date.today(),
            'wallet_prepaid_id': wallet_prepaid.id,    
            'order_id': False,
            'document': barcode,
            'reference': request.env['ir.sequence'].next_by_code('vta.wallet.movement') or _('New'),
            'company_id': request.env.company.id
        })
        
        return {
            'status': True,
            'barcode': barcode,
        }
    
    @http.route(['/server-time'], type="json", auth="public")
    def check_server_time(self, **post):
        session_id = request.env['pos.session'].browse([post['session']])
        limit_date = datetime.now()
        hora_en_float_datetime = float(limit_date.hour) + (float(limit_date.minute) / 60.0)
        _logger.info(hora_en_float_datetime)
        _logger.info(session_id.turn_id.check_in)
        _logger.info(session_id.turn_id.check_out)
        if hora_en_float_datetime >= session_id.turn_id.check_in and hora_en_float_datetime <= session_id.turn_id.check_out:
            return {'status': True,}
        return {'status': False,}

    @http.route(['/consult-card-prepaid'], type="json", auth="public")
    def consult_card_prepaid(self, **post):
        barcode = post.get('barcode', False)
        if not barcode:
            return {
                'status': False,
                'message': ('Ingrese el codigo de barras')
            }
        card_id = request.env['vta.wallet.prepaid.card'].search([('barcode', '=', barcode)], limit=1) if len(barcode) > 4 else request.env['vta.wallet.prepaid.card'].search([('card', 'ilike', '%' + barcode)], limit=1)
        if not card_id:
            return {
                'status': False,
                'message': _('Esta tarjeta no se encuentra registrada.')
            }
        data = {
            'id': card_id.id,
            'number': card_id.card if card_id.card else '',
            'client': card_id.wallet_prepaid_id.client if card_id.wallet_prepaid_id.client else '',
            'identification': card_id.wallet_prepaid_id.identification if card_id.wallet_prepaid_id.identification else '',
            'amount': card_id.wallet_prepaid_id.amount if card_id.wallet_prepaid_id.amount else 0.00,
            'wallet_id': card_id.wallet_prepaid_id.id

        }
        return {
                'status': True,
                'message': 'Información de tarjeta',
                'data': data
            }

# class Action(action_contoller.Action):
    
#     @http.route()
#     def load(self, action_id, additional_context=None):
#         value = super().load(action_id, additional_context=additional_context)

#         if value and request.env.user.has_group('vehicle_toll_admin.vta_group_collector'):
#             if value.get('id') == request.env.ref('point_of_sale.action_pos_config_kanban').id:
#                 session = request.env['pos.session'].search([('user_id', '=', request.env.uid), ('state', '=', 'opened')], limit=1)
#                 _logger.info(session.read(['state', 'name', 'user_id']))
#                 if session:
#                     return session.config_id.open_ui()
#         return value

