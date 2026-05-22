# -*- coding: utf-8 -*-
from odoo import http, fields, _
from odoo.http import request, Response, content_disposition
from odoo.addons.vehicle_toll_admin.scripts import utils
from odoo.addons.vehicle_toll_admin import controllers
from datetime import datetime
import base64
import json
import os
import requests
import time
from dotenv import load_dotenv


import logging
_logger = logging.getLogger(__name__)

class WalletController(http.Controller):

    def _get_my_wallet(self):
        return request.env.user.get_wallet().read()[0]

    @http.route("/wallet", website=True, crsf=False, methods=["GET"], type="http")
    def index(self):
        if not request.env.user.is_validated and request.env.user.is_driver():
            return http.redirect_with_hash(controllers.login.URL_VALIDATION_VIEW)

        return request.render("vehicle_toll_admin.vta_wallet_template", {
            'wallet': self._get_my_wallet()
        })

    @http.route('/wallet/boxes/amounts', type='json', auth='user', website=True)
    def get_wallet_data(self, **post):
        return {
            'wallet': self.get_wallet_balances(),
            'carousels': self.get_recharge_payment_methods_data()['methods'],
        }

    @http.route('/wallet/ajax/balances', type='json', auth='user', website=True)
    def get_wallet_balance_data(self, **post):
        return {
            'wallet': self.get_wallet_balances(),
            'popup': {
                'message': _('Amounts has been updated!')
            }
        }

    @http.route('/wallet/boxes/payment_method', type='json', auth='user', website=True)
    def get_recharge_payment_methods_data(self, **post):
        methods = request.env['vta.wallet.recharge.method'].search_read([('parent_id', '=', post.get('method_id'))], ['id', 'name', 'primary_logo_datas', 'parent_id'])
        return {
            'methods': methods,
            'methods_count': len(methods),
        }

    @http.route('/wallet/boxes/recharge/form', type='json', auth='user', website=True)
    def get_payment_form_data(self, **post):
        return {
            'methods': request.env['vta.wallet.recharge.method'].search_read([('parent_id', '=', False)]),
            'email': request.env.user.email,
        }

    @http.route('/wallet/recharge/add', type='json', auth='user', website=True)
    def save_payment_data(self, **post):
        def callback():
            # post.update({'child_method_id': method.id})
            if post.get('amount'):
                post['amount'] = float(post['amount'].replace('.','').replace(',','.'))
            record = utils.Form(request.env, 'vta.wallet.recharge').filter_fields(post).create()
            return {
                'message': 'The recharge is being processed..',
                'refresh': 'wallet_bank_form',
            }
        return utils.try_action(callback)

    @http.route('/wallet/boxes/movements', type='json', auth='user', website=True)
    def get_movements_data(self, **post):
        WalletMovement = request.env['vta.wallet.movement']
        date_from = post.get('date_from', False)
        date_to = post.get('date_to', False)
        domain = [('wallet_id', '=', request.env.user.wallet_id.id)]
        if date_from:
            domain.append(('create_date', '>=', date_from))
        if date_to:
            domain.append(('create_date', '<=', date_to))

        movements = []
        records = WalletMovement.search_read(domain, ['id', 'reference', 'create_date', 'type', 'amount', 'balance'], order='create_date desc')
        for i, record in enumerate(records):
            records[i]['create_date'] = record['create_date'].strftime("%d/%m/%Y %H:%M")
            records[i]['type'] = [ ttype for ttype in WalletMovement._TYPES if ttype[0] == record['type']][0]
        return {
            'movements': records,
        }

    @http.route('/wallet/boxes/movement_detail/<model("vta.wallet.movement"):record>', type='json', auth='user', website=True)
    def get_movement_detail_data_for_wizard(self, record):
        data = record.read()[0]
        data['type'] = [ ttype for ttype in record._TYPES if ttype[0] == data['type']][0][1]
        return data

    @http.route('/wallet/wizard/methods', type='json', auth='user', website=True)
    def get_methods_data_for_wizard(self):
        dic = {}
        for method in request.env['vta.wallet.recharge.method'].search([], order='parent_id asc'):
            parent = method.parent_id or method
            dic.setdefault(str(parent.id), {'items': [{'name': parent.name, 'sub_name': ''}] })
            if method.parent_id:
                dic[str(method.parent_id.id)]['items'].append({'name': '-', 'sub_name': method.name})
        # reordering
        res = []
        for k, row in dic.items():
            for method in row['items']:
                res.append(method)
        return {
            'methods': res
        }

    # aux
    # Obtener los valores formateados de la billetera.
    def get_wallet_balances(self):
        wallet = self._get_my_wallet()
        local = {}
        local['balance'] = utils.format_currency(wallet['balance'])
        local['deferred_balance'] = utils.format_currency(wallet['deferred_balance'])
        local['total_balance'] = utils.format_currency(wallet['total_balance'])
        return local

    @http.route('/wallet/reports/movement', auth='user', methods=['GET'], type='http', website=True)
    def get_wallet_movement_report(self, **kw):
        ids = [ int(id) for id in kw.get('ids').split(',') ]
        movements = request.env['vta.wallet.movement'].browse(ids)
        wallet = movements.mapped('wallet_id').sudo()
        report = movements._prepare_pdf_data()
        pdf_content = report['report'].render([wallet.id], report['data'])
        return request.make_response(
            pdf_content,
            headers=[
                ('Content-Disposition', content_disposition(report['name'])),
                ('Content-Type', 'application/pdf;charset=utf8\n\n'),
                ('Content-Length', len(pdf_content))
            ]
        )

    ##### TARJETAS PREPAGADAS #####
    @http.route('/submit/payment', type='json', methods=['POST'], auth="public", csrf=False)
    def submit_payment(self, **post):

        try:
            # voucher_file = post.get('voucher')
            # voucher_data = voucher_file.read() if hasattr(voucher_file, 'read') else voucher_file
            # voucher_base64 = base64.b64encode(voucher_data)

            methods = post.get('method')
            identification = post.get('rif_ci')
            amount = post.get('amount')
            reference = post.get('reference')
            date = post.get('payment_date')
           
            identification = identification.strip().replace('-', '') if identification else ''

            # Se valida la identificacion, si es un rif, cédula, un código de barra o un número de tarjeta
            try:
                # Para el caso en que sea alfa númerico, es porque entonces sería un Rif o cédula
                if identification and identification[0].isalpha():
                    wallet = request.env['vta.wallet.prepaid'].sudo().search([
                        ('identification', '=', identification)
                    ])
                # Para los casos en que sea numero, se valida si es un número de tarjeta o un código de barra
                elif identification.isdigit():
                    # Si tiene menos de 9 digitos es una tarjeta
                    if len(identification) < 9:
                        card = request.env['vta.wallet.prepaid.card'].sudo().search([
                            ('card', '=', identification)
                        ])
                        wallet = card.wallet_prepaid_id if card else None
                    # Caso contrario sería un codigo de barra
                    else:
                        barcode = request.env['vta.wallet.prepaid.card'].sudo().search([
                            ('barcode', '=', identification)
                        ])
                        wallet = barcode.wallet_prepaid_id if barcode else None
            
            except Exception as e:
                _logger.error("Error al buscar la tarjeta prepagada: %s", str(e))
                wallet = None

            reference_equal = request.env['vta.wallet.prepaid.recharge'].sudo().search([
                ('reference', '=', reference)
            ])

            if not wallet:
                return {
                    'status': 'failed',
                    'message': _('No se encontró tarjeta prepagada con ese RIF ó Cédula: %s') % identification
                }
            
            if not amount or int(amount) <= 0:
                return {
                    'status': 'failed',
                    'message': _('Monto inválido')
                }

            if not date:
                return {
                    'status': 'failed',
                    'message': _('Fecha inválida')
                }
            if reference_equal:
                return {
                    'status': 'failed',
                    'message': _('Ya existe un pago con la referencia')
                }
            if len(reference) < 6:
                return {
                    'status': 'failed',
                    'message': _('La referencia debe tener al menos 6 caracteres')
                }
            
            payment_methods = request.env['vta.wallet.recharge.method'].sudo().search_read(
                [('short_name', '=', methods)],
                ['name'], limit=1
            )
            
            payment_data = {
                'recharge_method_id': payment_methods[0]['id'],
                'identification': identification,
                'amount': amount,
                'reference': reference,
                'date': date,
                'wallet_prepaid_id': wallet.id,
            }

            payment_record = request.env['vta.wallet.prepaid.recharge'].sudo().create(payment_data)

            return json.dumps(payment_data, sort_keys=True)


        except Exception as e:

            return {
                'status': 'failed',
                'message': "Error al procesar el pago %s" % str(e)
            }


    @http.route('/prepaid/balances', type='json', methods=['POST'], auth="public", csrf=False)
    def prepaid_balance(self, **post):
        try:

            identification = post.get('rif_ci')
            
            wallet = request.env['vta.wallet.prepaid'].sudo().search([
            ('identification', '=', identification)
            ])


            movements = request.env['vta.wallet.prepaid.recharge'].sudo().search([
                ('identification','=',identification)
            ])
            prepaid_movements =[]

            if len(movements):
                for  move in movements:

                    prepaid_movements.append( {
                        'amount':move.amount,
                        'state':move.state,
                        'reference':move.reference,
                        'date':move.date,
                    })


            data = {
                'client': wallet.client,
                'amount': wallet.amount,
                'identification': wallet.identification,
                'movements':prepaid_movements if prepaid_movements != [] else None
            }

            return data


        except Exception as e:

            return {
                'status': 'failed',
                'message': "Error en consulta %s" % str(e)
            }

    @http.route('/wallet/chinchin', type='json', methods=['POST'], auth="user", csrf=False, website=True)
    def chinchin_payment(self, **post):
        try:
            # Extracción de parámetros del request POST
            identification = post.get('identity_number')
            phone = post.get('phone')
            amount = post.get('amount')
            reference = post.get('reference')

            # Validación de los datos
            if not identification or not phone or not amount or not reference:
                return {
                    'status': 'failed',
                    'message': 'Todos los campos son obligatorios.'
                }
            if float(amount) <= 0:
                return {
                    'status': 'failed', 
                    'message': 'El monto debe ser mayor a cero.'
                }
            
            # Diccionario con los datos
            data = {
                'identity_number': identification,
                'phone': phone,
                'amount': amount,
                'reference': reference
            }

            # Se busca la billetera correspondiente a la identificación recibida y se valida
            wallet = request.env['vta.wallet'].sudo().search([
                ('user_id.partner_id.identification', '=', identification)
            ], limit=1)
        

            if not wallet:
                return {
                    'status': 'failed',
                    'message': 'No se encontró la billetera.'
                }
            
            # Validaciones para el monto
            try:
                if data['amount'] is None or str(data['amount']).strip() == '':
                    return {
                        'status': 'failed',
                        'message': 'El monto es obligatorio.'
                    }
                if float(data['amount']) <= 0:
                    return {
                        'status': 'failed',
                        'message': 'El monto debe ser mayor a cero.'
                    }
            
            except ValueError:
                return {
                    'status': 'failed',
                    'message': 'El monto debe ser un número.'
                }
            
            # Se busca un método de recarga y se trae el primero que consiga 
            recharge_method = request.env['vta.wallet.recharge.method'].sudo().search([], limit=1)
            if not recharge_method:
                return {
                    'status': 'failed',
                    'message': 'No se encontró el método de recarga.'
                }
            # Se busca en usuarios al que corresponda la identificación recibida
            driver = request.env['res.users'].sudo().search([('identification', '=', identification)], limit=1)
            name = driver.name
            email = driver.login
            order = 1

            # Se cargan las variables de entorno
            load_dotenv()
            url = os.getenv('CHINCHIN_URL')

            # Ésta es la estructura que espera la API para crear orden de ChinChin
            body = {
                "jsonrpc": "2.0",
                "id": None,
                "params": {
                    "code": os.getenv('CHINCHIN_CODE'), 
                    "order":{
                    "externalReference": f"ORDEN-{reference}",
                    "currency": "BS",
                    "amount": int(amount), 
                    "expirationMs": 600000, 
                    "payingUser": {
                        "firstName": str(name),
                        "email": str(email),
                        "phoneNumber": str(phone),
                        "documentId": str(identification),
                    },
                    "showItems": False,
                    "successUrl": "https://miweb.com/success",
                    "errorUrl": "https://miweb.com/error"
                    }
                    
                }
            }

            # Se hace la petición a la API
            response = requests.post(url=url, json=body)
            # Se procesa la respuesta
            resp_json = response.json()

            """
            Si no hay error en la respuesta, entonces retorna los datos al JS para que continue el proceso
            el JS luego de que tiene el url, lanza en el modal la vista para terminar de realizar el pago,
            luego de que se concrete el pago envía una petición de consulta a Chinchin para corroborar el pago
            """
            
            if not resp_json['result']['error']:
                idOrder = resp_json['result']['responseData']['idOrder']
      
                responseUrl = resp_json['result']['responseUrl']
                return {
                    'status': 'Success',
                    'message': _('Orden generada correctamente'),
                    'data': {
                        'idOrder': idOrder,
                        'url': responseUrl,
                        'reference': reference,
                        'amount': amount,
                        'identification': identification,
                        'phone': phone,
                    }
                }
            else:
                return {
                    'status': 'failed',
                    'message': resp_json['result']['error']
                }
        except Exception as e:
            return {
                'status': 'failed',
                'message': "Error al procesar el pago %s" % str(e)
            }
    @http.route('/wallet/chinchin/confirm', type='json', methods=['POST'], auth="user", csrf=False, website=True)
    def chinchin_confirm(self, **post):
        try:
            if not post:
                post = request.jsonrequest

            idOrder = post.get('idOrder')
            reference = post.get('reference')
            amount = post.get('amount')
            identification = post.get('identification')
            phone = post.get('phone')

            load_dotenv()
            consult_url = os.getenv('CHINCHIN_CONSULT_URL')
            code = os.getenv('CHINCHIN_CODE')
            
            # Estructura que espera la API para la consulta
            body_consult = {
                "jsonrpc": "2.0",
                "id": None,
                "params": {
                    "code": code,
                    "order": {"idOrder": idOrder}
                }
            }

            """ 
                Despues que el JS recibe los datos del primer controlador, que sería la creación orden, lanza el modal y se concreta.
                Al cerrarse el modal, hace una consulta con el idOrder que arrojó /wallet/chinchin. Esto puede arrojar 3 STATUS:
                PAGADA/ACTIVA/EXPIRADA
                Cuando es ACTIVA, es que aún no se realiza el reporte de la orden, al hacerse pasa a PAGADA y si no EXPIRADA.
            """

            consult_response = requests.post(url=consult_url, json=body_consult)
            consult_json = consult_response.json()
            status = consult_json['result']['status']
            recharge_method = request.env['vta.wallet.recharge.method'].sudo().search([], limit=1)
            wallet = request.env['vta.wallet'].sudo().search([
                    ('user_id.partner_id.identification', '=', identification)
                ], limit=1)
                

            """
                Si se recibe el status PAGADA o reverso_exitoso entonces ahí es donde se llaman los métodos para acreditar la recarga en Azulejo.

                El reverso_exitoso es cuando se reporta en la orden menos de lo que llegó en el pagomovil, por lo que se solicita a Chinchin una
                devolución automatica del restante.

                El status con faltante, es el caso contrario; en la orden se reporta más de lo que llegó en el pagomovil, por que Chinchin exige que se pague el 
                faltante, en caso de que no se pague, se recarga lo que si se confirmó
            """
            if status == "ACTIVA":
                return {
                    'status': 'pending',
                    'message': _('La orden está activa, por favor espere a que se confirme el pago.'),
                }
            if status == "EXPIRADA":
                return {
                    'status': 'failed',
                    'message': _('La orden ha expirado, por favor intente nuevamente.'),
                }
            if status == 'PAGADA' or status == 'reverso_exitoso' or status == 'monto_reverso_supera_orden':
                
                recharge = request.env['vta.wallet.recharge'].sudo().create({
                    'wallet_id': wallet.id,
                    'phone': phone,
                    'amount': amount,
                    'method_id': recharge_method.id,
                    'reference': reference,
                    'payment_date': fields.Date.today(),
                    'email': wallet.user_id.email or '',
                })

                recharge.action_button_conciled()

                return {
                    'status': 'Success',
                    'message': _('Recarga completada exitosamente'),
                    'data': {
                        'recharge_id': recharge.id,
                        'wallet_id': wallet.id,
                        'user': wallet.user_id.display_name,
                        'new_balance': wallet.balance,
                        'reference': recharge.reference,
                        'transaction_date': recharge.payment_date.strftime('%Y-%m-%d'),
                    }
                }

       
            elif status == "PAGADA CON FALTANTE":
                response_data = consult_json['result'].get('responseData')
                if response_data:
                    response_data_json = json.loads(response_data)
                    amount = response_data_json["data"]["paymentAttempts"][0]["amount"]
                    
                recharge = request.env['vta.wallet.recharge'].sudo().create({
                    'wallet_id': wallet.id,
                    'phone': phone,
                    'amount': amount,
                    'method_id': recharge_method.id,
                    'reference': reference,
                    'payment_date': fields.Date.today(),
                    'email': wallet.user_id.email or '',
                })

                recharge.action_button_conciled()

                return {
                    'status': 'Success',
                    'message': _('Recarga completada exitosamente'),
                    'data': {
                        'recharge_id': recharge.id,
                        'wallet_id': wallet.id,
                        'user': wallet.user_id.display_name,
                        'new_balance': wallet.balance,
                        'reference': recharge.reference,
                        'transaction_date': recharge.payment_date.strftime('%Y-%m-%d'),
                    }
                }

            else:
                return {
                    'status': 'failed',
                    'message': _('El pago no fue realizado.') 
                }
        except Exception as e:
            return {
                'status': 'failed',
                'message': "Error al confirmar el pago %s" % str(e)
            }
