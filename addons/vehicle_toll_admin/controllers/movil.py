from odoo import http, fields
from odoo.http import request, Response
from odoo import _
from datetime import datetime, timedelta
from dotenv import load_dotenv, dotenv_values 
import json
import uuid
import requests
import os
import base64
RECOVERY_TOKENS = {}

class MovilController(http.Controller):
    
    @http.route('/login', type='json', auth="none")
    def login(self):
        data = request.jsonrequest
        email = data.get('email')
        password = data.get('password')

        if not email or not password:
            return {
                'status': False,
                'message': _("Correo electrónico y contraseña son obligatorios."),
                'data': None
            }

        try:
            db = request.session.db or request.env.cr.dbname
            request.session.authenticate(db, email, password)
            session_info = request.env['ir.http'].session_info()
            filtered_session_info = {
                'uid': session_info['uid'],
                'username': session_info['username'],
                'user_context': session_info['user_context'],
                'company_id': session_info['company_id'],
                'name': session_info['name'],
            }
            return {
                'status': True,
                'message': _("Autenticación exitosa."),
                'data': {
                    'user_id': request.session.uid,
                    'session_info': filtered_session_info,
                }
            }
        except Exception as e:
            return {
                'status': False,
                'message': _("Correo electrónico o contraseña inválidos."),
                'data': None
            }    
        
    @http.route('/wallet_recharge', type='json', auth='user', methods=['POST'], csrf=False)
    def wallet_recharge_method(self, **post):
        try:
            if not post:
                post = request.jsonrequest

            identity_number = post.get('identity_number')
            phone = post.get('phone')
            amount = post.get('amount')
            fake_payment = post.get('fake_payment')
            
            data = {
                'identity_number': identity_number,
                'phone': phone,
                'amount': amount,  
                'fake_payment' : fake_payment,              
            }           
            # Validar parámetros obligatorios
            required_fields = ['identity_number', 'phone', 'amount', 'fake_payment']
            missing_fields = [field for field in required_fields if field not in data]
            
            if missing_fields:
                return {
                    'status': False,
                    'message': _('Faltan campos requeridos'),
                    'data': {
                        'error': missing_fields
                    }
                    
                }          

            # Buscar la billetera asociada al número de identidad
            wallet = request.env['vta.wallet'].sudo().search([
                ('user_id.identification', '=', data['identity_number'])
            ], limit=1)
            
            if not wallet:
                return {
                    'status': False,
                    'message': _('No se encontro una billetera relacionada a esta identificación'),
                    'data': None
                }
            # Validar el monto
            try:
                amount = float(data['amount'])
                if amount <= 0:
                    return {
                        'status': False,
                        'message': _('El monto debe ser mayor a 0'),
                        'data': None
                    }
            except ValueError:
                return {
                    'status': False,
                    'message': _('Formato de monto incorrecto'),
                    'data': None
                }
            # Buscar un método de recarga predeterminado
            recharge_method = request.env['vta.wallet.recharge.method'].sudo().search([], limit=1)
            if not recharge_method:
                return {
                    'status': False,
                    'message': _('No hay método de recarga configurado'),
                    'data': None
                }
            driver = request.env['res.users'].sudo().search([('identification', '=', identity_number)])
            name = driver.name
            email = driver.login
            order = 1

            load_dotenv()
            consult_url = os.getenv('CHINCHIN_URL')
            code = os.getenv('CHINCHIN_CODE')           
            
            # Estructura que espera la API para la consulta
            body_consult = {
                "jsonrpc": "2.0",
                "id": None,
                "params": {
                    "code": code, 
                    "order":{
                        "idMembership": os.getenv("CHINCHIN_MEMBERSHIP"),
                    "externalReference": "ORDEN-1004",
                    "currency": "BS",
                    "amount": int(amount),
                    "expirationMs": 600000, 
                    "payingUser": {
                        "firstName": str(name),
                        "email": str(email),
                        "phoneNumber": str(phone),
                        "documentId": str(identity_number),
                    },
                    "items": [{
                        "name": "Producto X",
                        "quantity": 10,
                        "price": int(amount),
                        "totalPrice": int(amount),
                    }],
                    
                    "successUrl": "https://miweb.com/success",
                    "errorUrl": "https://miweb.com/error"
                    }
                    
                }
            } 
            consult_response = requests.post(url=consult_url, json=body_consult)
            consult_json = consult_response.json()            
            if not consult_json["result"]["error"]:
                url_chinchin = consult_json["result"]["responseUrl"]                  
                response_data = consult_json['result'].get('responseData')
                
                if data['fake_payment'] == True:
                    data_fake_payment = {
                        "jsonrpc": "2.0",
                        "id": None,
                        "params": {
                            "code": code,
                            "bank": {
                            "amount": data['amount'],
                            "bankName": "Banco de Venezuela",
                            "phoneNumber": data['phone']
                            }
                        }                    
                    }
                    url_fake_payment = os.getenv('CHINCHIN_FAKE_PAYMENT') 
                    fake_payment_response = requests.post(url=url_fake_payment, json=data_fake_payment)
                    fake_payment_json = fake_payment_response.json()
                    if fake_payment_json["result"]["error"] == True:
                        return {
                            'status': False,
                            'message': _('No se pudo ejecutar el pago movil ficticio')
                        }
                return {
                    'status': True,
                    'message': _('La orden mercante fue creada con éxito'),
                    'data': {                        
                        'wallet_id': wallet.id,
                        'balance': wallet.balance,
                        'user': wallet.user_id.display_name,                                                                        
                        'url': url_chinchin,
                        'idOrder' :  response_data['idOrder'],                        
                    }
                }            

            else:
                return {
                    'status': False,
                    'message': _('Ha ocurrido un error en la consulta')
                }

        except Exception as e:
            return {
                'status': False,
                'message': _('Internal server error'),
                'data': {
                    'error':_(str(e))
                }
            }
    
    @http.route('/confirm_recharge', type='json', auth='user', methods=['POST'], csrf=False)
    def chinchin_recharge(self, **post):
        try:
            if not post:
                post = request.jsonrequest

            idOrder = post.get('idOrder')
            #reference = post.get('reference')
            amount = post.get('amount')
            identification = post.get('identification')
            phone = post.get('phone')

            data = {
                'idOrder': idOrder,
                'amount': amount, 
                'identification' : identification,
                'phone': phone,
            }            
            # Validar parámetros obligatorios
            required_fields = ['idOrder', 'phone', 'amount', 'identification']
            missing_fields = [field for field in required_fields if field not in data]
            
            if missing_fields:
                return {
                    'status': False,
                    'message': _('Faltan campos requeridos'),
                    'data': {
                        'error': missing_fields
                    }
                    
                }           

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

            if status == 'PAGADA' or status == 'reverso_exitoso' :
                
                recharge = request.env['vta.wallet.recharge'].sudo().create({
                    'wallet_id': wallet.id,
                    'phone': phone,
                    'amount': amount,
                    'method_id': recharge_method.id,                    
                    'payment_date': fields.Date.today(),
                    'email': wallet.user_id.email or '',
                })

                recharge.action_button_conciled()

                return {
                    'status': True,
                    'message': _('Recarga completada exitosamente'),
                    'data': {
                        'recharge_id': recharge.id,
                        'wallet_id': wallet.id,
                        'user': wallet.user_id.display_name,
                        'new_balance': wallet.balance,                        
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
                    'payment_date': fields.Date.today(),
                    'email': wallet.user_id.email or '',
                })

                recharge.action_button_conciled()

                return {
                    'status': True,
                    'message': _('Recarga completada exitosamente'),
                    'data': {
                        'recharge_id': recharge.id,
                        'wallet_id': wallet.id,
                        'user': wallet.user_id.display_name,
                        'new_balance': wallet.balance,                        
                        'transaction_date': recharge.payment_date.strftime('%Y-%m-%d'),
                    }
                }

            else:
                return {
                    'status': False,
                    'message': _('El pago no fue realizado. Estado: %s') % status
                }

        except Exception as e:
            return {
                'status': False,
                'message': _('Internal server error'),
                'data': {
                    'error':_(str(e))
                }
            }
    
    @http.route('/recharge_amount', type='json', auth='public', methods=['POST'], csrf=False, website=True)
    def wallet_recharge_amount(self, **kwargs):

        # Obtener todos los registros con list_price
        domain = [('active', '=', True)]  # Solo registros activos
        products = request.env['product.template'].sudo().search_read(domain, ['list_price'])
        # Extraer solo los valores de list_price
        montos = [r['list_price'] for r in products]
        # Extraer valores únicos y filtrar 0 y 1
        montos = list(set([r['list_price'] for r in products if r['list_price'] not in [0, 1]]))
        # Ordenar los montos
        montos.sort()
        # Devolver como JSON
        return {
            'status': True,
            'message':_('Montos de recarga'),
            'data': montos
        }
   
    @http.route(['/create_driver'], type='json', auth='public', csrf=False)
    def create_user_endpoint(self, **kw):           
        portal_group = http.request.env.ref('base.group_portal').id
        group_driver = http.request.env.ref('vehicle_toll_admin.vta_group_driver') 
        data = request.jsonrequest               
        name = data.get('name')
        last_name = data.get('lastname')
        mail = data.get('mail')
        password = data.get('password')
        driver = http.request.env['res.users'].sudo().search([('login', '=', mail)]) 
        if driver:
            return {'status': False, 'message': _('¡Ya existe un usuario con este correo electrónico!'), 'data': None}
        if not name or not last_name or not mail or not password:
            return {'status': False, 'message': _('Faltan datos requeridos: "nombre, apellido, correo o contraseña"'), 'data': None}
        try:            
            data_ = {
                'name' : name.upper(),
                'last_name' : last_name.upper(),   
                'login' : mail, 
                'email' : mail,                     
            }            
            user_created = http.request.env['res.users'].sudo().create(data_)            
            if user_created: 
                wallet = http.request.env['vta.wallet'].sudo().create({'user_id': user_created.id })               
                user_created.write({
                    'group_id': group_driver.id,
                    'groups_id': [(6, 0, [portal_group])],
                    'password' : password,
                    'password_is_default' : True,
                    'lang' : "es_VE",
                    'tz' : "America/Caracas"
                }) 
                
                if not user_created.wallet_id:
                    user_created.sudo().write({'wallet_id': wallet.id,})

                return {
                    'status': True, 
                    'message': _('Usuario creado con éxito!'), 
                    'data' : data_
                }
        except Exception as e:
            return {
                'status': False,
                'message': _(e),
                'data': None
            }
            
    @http.route('/recoveryPassword', type='json', auth='none', csrf=False)
    def recovery_password(self):
        data = request.jsonrequest
        email = data.get('email')
        password = data.get('password')
        token_param = data.get('token')
        smtp_server = request.env['ir.mail_server'].sudo().search([], limit=1)
        
        if token_param:
            token_data = RECOVERY_TOKENS.get(token_param)
            if not token_data:
                return {
                    'status': False,
                    'message': _("El enlace para restablecer tu contraseña no es válido o ha expirado. Por favor, solicita uno nuevo."),
                    'data': {
                        "tokenVerified": False, 
                        "emailSent": False    
                    }
                }

            if datetime.utcnow() > token_data['expires_at']:
                return {
                    'status': False,
                    'message': _("El enlace para restablecer tu contraseña no es válido o ha expirado. Por favor, solicita uno nuevo."),
                    'data': {
                        "tokenVerified": False, 
                        "emailSent": False    
                    }
                }

            user = request.env['res.users'].sudo().browse(token_data['user_id'])
            user.write({'password': token_data['password']})
            
            del RECOVERY_TOKENS[token_param]
            return {
                "status": True,
                "message": _("Tu contraseña ha sido restablecida correctamente."),
                "data": {
                    "tokenVerified": True,
                    "emailSent": False
                }
            }
            
        if not email or not password:
            return {
                'status': False,
                'message': _("Correo electrónico y contraseña son obligatorios."),
                'data': None
            }
            
        user = request.env['res.users'].sudo().search([('login', '=', email)], limit=1)
        if not user:
            return {
                'status': False,
                'message': _("Usuario no encontrado."),
                'data': None
            }
        token = str(uuid.uuid4())
        RECOVERY_TOKENS[token] = {
            'user_id': user.id,
            'password': password,
            'expires_at': datetime.utcnow() + timedelta(hours=1)
        }

        # base_url = request.httprequest.host_url.rstrip('/')
        confirmation_link = f"https://qa-master-dev.alcaravan.com.ve/resetPassword?verify=true&token={token}"
        html_body = f"""
        <html>
            <body>
                <p>Hola {user.name},</p>
                <p>Haz clic en el siguiente botón para confirmar el cambio de contraseña:</p>
                <a href="{confirmation_link}" style="display:inline-block;padding:10px 20px;background-color:#007bff;color:white;text-decoration:none;border-radius:5px;">Confirmar Cambio</a>
                <p>Este enlace expirará en 1 hora.</p>
            </body>
        </html>
        """
        try:
            request.env['mail.mail'].sudo().create({
                'subject': "Recuperación de contraseña",
                'email_to': email,
                'email_from': smtp_server.smtp_user,
                'body_html': html_body,
            }).send()

            return {
                'status': True,
                'message': _("Hemos enviado un correo electrónico con el enlace para restablecer tu contraseña. Revisa tu bandeja de entrada, incluyendo la carpeta de spam."),
                'data': {
                    'tokenVerified': False,
                    'emailSent': True
                }
            }
        except Exception as e:
            return {
                'status': False,
                'message': _("Error al enviar el correo electrónico" ),
                'data': None
            }
        
    @http.route('/resetPassword', type='http', auth='public', csrf=False)
    def reset_password_endpoint(self, token=None):
        if not token or token not in RECOVERY_TOKENS:
            return Response(json.dumps({
                "status": False,
                "message": _("El enlace para restablecer tu contraseña no es válido o ha expirado. Por favor, solicita uno nuevo."),
                "data": {
                    "tokenVerified": False,
                    "emailSent": False
                }
            }, ensure_ascii=False), content_type='application/json; charset=utf-8')

        token_data = RECOVERY_TOKENS[token]
        if datetime.utcnow() > token_data['expires_at']:
            return Response(json.dumps({
                "status": False,
                "message": _("El enlace para restablecer tu contraseña no es válido o ha expirado. Por favor, solicita uno nuevo."),
                "data": {
                    "tokenVerified": False,
                    "emailSent": False
                }
            }, ensure_ascii=False), content_type='application/json; charset=utf-8')

        try:
            user = request.env['res.users'].sudo().browse(token_data['user_id'])
            user.write({'password': token_data['password']})
            return Response(json.dumps({
                    "status": True,
                    "message": _("Tu contraseña ha sido restablecida correctamente."),
                    "data": {
                        "tokenVerified": True,
                        "emailSent": False
                    }
                }, ensure_ascii=False), content_type='application/json; charset=utf-8')

        except Exception as e:
            return Response(json.dumps({
                "status": False,
                "message": _("Error al restablecer la contraseña"),
                "data": {
                    "tokenVerified": False,
                    "emailSent": False
                }
            }, ensure_ascii=False), content_type='application/json; charset=utf-8')
   
    @http.route(['/edit_driver_info'], type='json', auth='user', csrf=False)
    def edit_driver_info(self, **kw):                          
        data = request.jsonrequest
        id = http.request.session.uid           
        name = data.get('name')
        last_name = data.get('lastname')
        identification = data.get('identification')
        phone = data.get('phone')
        company = data.get('company_name') 
        count=0       
        if not id:
            return {'status': False, 'message': _('No hay datos de inicio de sesión'), 'data': None}
        try:   
            driver = http.request.env['res.users'].sudo().search([('id', '=', id)])  
            if not driver:
                return {'status': False, 'message': _('El conductor no existe'), 'data': None}            
            data_ = {
                'name': name.upper() if name else "",
                'last_name': last_name.upper() if last_name else "",
                'phone': phone if phone else "",
                'company_name': company if company else "",
            }
            if identification:                                
                """ if http.request.env['res.partner'].sudo().search_count([('identification', '=', identification)]) > count:
                    return {'status': False, 'message': _('La cédula de identidad ingresada ya se encuentra registrada en el sistema'), 'data': None} """                
                data_['identification'] = identification.upper()
            else:
                data_['identification'] = ""            
            driver.sudo().write(data_) 
            session_info = request.env['ir.http'].session_info()            
            filtered_session_info = {
                'uid': session_info['uid'],
                'username': session_info['username'],
                'email' :  driver.email if driver.email else "",                              
                'name': session_info['name'],
                'last_name' : driver.last_name if driver.last_name else "",
                'phone' : driver.phone if driver.phone else "",
                'identification' : driver.identification if driver.identification else "",                
                'company_name' : driver.company_name if driver.company_name else ""
            }                        
            return {
                'status': True, 
                'message': _('Perfil editado con éxito!'),
                'data' : filtered_session_info, 
                }
        except Exception as e:
            return {
                'status': False,
                'message': _(e),  
                'data': None             
            }
    
    @http.route(['/driver_info'], type='json', auth='user', csrf=False)
    def get_driver_info(self, **kw):                    
        data = request.jsonrequest
        id = http.request.session.uid                   
        if not id:
            return {'status': False, 'message': _('No hay datos de inicio de sesión'), 'data': None}
        try:   
            driver = http.request.env['res.users'].sudo().search([('id', '=', id)])  
            if not driver:
                return {'status': False, 'message': _('El conductor no existe'), 'data': None}                        
            session_info = request.env['ir.http'].session_info()
            filtered_session_info = {
                'uid': session_info['uid'],
                'username': session_info['username'],
                'email' :  driver.email if driver.email else "",                              
                'name': session_info['name'],
                'last_name' : driver.last_name if driver.last_name else "",
                'phone' : driver.phone if driver.phone else "",
                'identification' : driver.identification if driver.identification else "",                
                'company_name' : driver.company_name if driver.company_name else ""
            }                    
            return {
                'status': True, 
                'message': _('Información de usuario solicitada con éxito!'), 
                'data' : filtered_session_info
                }
        except Exception as e:
            return {
                'status': False,
                'message': _(e),
                'data': None
            }
   
    def add_attachment(self, img):
        filename = img.filename
        mimetype = img.mimetype        
        file_content_bytes = img.read()
        datas_base64 = base64.b64encode(file_content_bytes).decode('utf-8')
        attachment = request.env['ir.attachment'].sudo().create({
            'name': filename,
            'datas': datas_base64,
            #'res_model': record._name,
            #'res_id': record.id,
            'mimetype': mimetype,
            'public' : True,
        })
        return attachment
        
    @http.route(['/create_vehicle'], type='http', auth='user', csrf=False)
    def vehicle_register(self, **post):        
        id = http.request.session.uid 
        vehicle_type_id = ""
        if not id:
            return Response(json.dumps({"jsonrpc": "2.0","id": "","result": {'status': False, 'message': 'No hay datos de inicio de sesión', 'data': None}},ensure_ascii=False), content_type='application/json; charset=utf-8')
        driver = http.request.env['res.users'].sudo().search([('id', '=', id)])
        if not driver:
            return Response(json.dumps({"jsonrpc": "2.0","id": "","result": {'status': False, 'message': _('El conductor no existe'), 'data': None}},ensure_ascii=False), content_type='application/json; charset=utf-8') 
        session_info = request.env['ir.http'].session_info()
        if not 'vehicle_id' in post:
            plate = post.get('plate')
        if 'default_code' in post:
            vehicle_type = post.get('default_code') 
            vehicle_type_id = http.request.env['product.template'].sudo().search([('default_code', '=', vehicle_type)])       
            if not vehicle_type_id:
                return Response(json.dumps({"jsonrpc": "2.0","id": "","result": {'status': False, 'message': _('El tipo de vehículo no existe'), 'data': None}},ensure_ascii=False), content_type='application/json; charset=utf-8') 
        count = 0
        vehicle_model = http.request.env['vta.vehicle'] 
        
        if 'vehicle_id' in post:
            try:
                vehicle_id = post.get('vehicle_id')
                vehicle = vehicle_model.sudo().search([('id', '=', vehicle_id)])      
                if not vehicle:                    
                    return Response(json.dumps({"jsonrpc": "2.0","id": "","result": {'status': False, 'message': _('El vehículo no existe'), 'data': None}},ensure_ascii=False), content_type='application/json; charset=utf-8')
                data_ = {                                                                             
                    'owner_id' : driver.id,                                                            
                    'owner_lastname' : driver.last_name,
                    'wallet_id' : driver.wallet_id.id,                                                
                }
                
                if vehicle_type_id:
                    data_['product_id'] = vehicle_type_id.id
                    data_['vehicle_type_id'] = vehicle_type_id.vehicle_categ_id.id                    
                if 'brand' in post:
                    brand = post.get('brand')                 
                    brand = brand.upper()
                    brand_search = http.request.env['vta.vehicle.brand'].sudo().search([('name', '=', brand)])
                    if brand_search:
                        data_['brand_id'] = brand_search.id                        
                    else:
                        return Response(json.dumps({"jsonrpc": "2.0","id": "","result": {'status': False, 'message': _('La marca de vehículo no existe'), 'data': None}},ensure_ascii=False), content_type='application/json; charset=utf-8')                                     
                if 'model' in post:
                    model = post.get('model')  
                    data_['model'] = model                                                       
                if 'color' in post: 
                    color = post.get('color')               
                    data_['color'] = color                                         
                if 'use' in post:
                    use_vehicle = post.get('use')                
                    data_['vehicle_use'] = use_vehicle                                                     
                if 'photo' in post:
                    photo = post.get('photo')
                    data_['photo_id'] = self.add_attachment(photo).id                                     
                vehicle.sudo().write(data_) 
                data_complete = {
                    'username': session_info['username'],
                    'email' :  driver.email if driver.email else "",                                              
                    'owner_id' : driver.id,                                            
                    'name': session_info['name'],
                    'owner_lastname' : driver.last_name,
                    'wallet_id' : driver.wallet_id.id,  
                    'plate' :  vehicle.plate, 
                    'product_id' : vehicle.product_id.name, 
                    'vehicle_type_id' : vehicle.vehicle_type_id.id,
                    'brand_id' :  vehicle.brand_id.name,
                    'model' : vehicle.model,
                    'color' : vehicle.color,
                    'vehicle_use': vehicle.vehicle_use,
                    'photo' : vehicle.photo_id.local_url,                                           
                }                 
                return Response(json.dumps({
                "jsonrpc": "2.0",
                "id": "",
                "result": {
                    'status': True, 
                    'message': _('¡Los datos del vehículo se editaron con éxito!'), 
                    'data' : data_complete
                }
                },ensure_ascii=False), content_type='application/json; charset=utf-8')
            except Exception as e:
                return Response(json.dumps({
                    "jsonrpc": "2.0",
                    "id": "",
                    "result": {
                        'status': False,
                        'message': _(e),
                        'data': None
                        }
                },ensure_ascii=False), content_type='application/json; charset=utf-8')     
        else: 
            try:
                if not plate or not vehicle_type:
                    return Response(json.dumps({"jsonrpc": "2.0","id": "","result": {'status': False, 'message' : _('Faltan datos requeridos: placa o tipo de vehiculo'), 'data': None}}, ensure_ascii=False), content_type='application/json; charset=utf-8')
                if vehicle_model.sudo().search_count([('plate', '=', plate)]) > count:
                    return Response(json.dumps({"jsonrpc": "2.0","id": "","result": {'status' : False, 'message' : 'Este número de placa '+str(plate) +' ya existe', 'data': None}},ensure_ascii=False), content_type='application/json; charset=utf-8')
                plate = plate.upper().replace('-', '')
                if len(plate) not in (6, 7):
                    return Response(json.dumps({"jsonrpc": "2.0","id": "","result": {'status' : False, 'message': _('¡Formato incorrecto para la placa!. Se espera un formato de 6 o 7 caracteres!'), 'data': None}},ensure_ascii=False), content_type='application/json; charset=utf-8')                        
                data_ = {                                                                             
                    'owner_id' : driver.id,                                                            
                    'owner_lastname' : driver.last_name,
                    'wallet_id' : driver.wallet_id.id,
                    'plate' : plate,
                    'product_id' : vehicle_type_id.id,
                    'vehicle_type_id' : vehicle_type_id.vehicle_categ_id.id,                                           
                }
                data_complete = {
                    'username': session_info['username'],
                    'email' :  driver.email if driver.email else "",                                              
                    'owner_id' : driver.id,                                            
                    'name': session_info['name'],
                    'owner_lastname' : driver.last_name,
                    'wallet_id' : driver.wallet_id.id,
                    'plate' : plate,
                    'product_id' : vehicle_type_id.id,
                    'vehicle_type_id' : vehicle_type_id.vehicle_categ_id.id,
                }           
                if 'brand' in post:
                    brand = post.get('brand')                 
                    brand = brand.upper()
                    brand_search = http.request.env['vta.vehicle.brand'].sudo().search([('name', '=', brand)])
                    if brand_search:
                        data_['brand_id'] = brand_search.id
                        data_complete['brand_id'] = brand_search.id
                    else:
                        return Response(json.dumps({"jsonrpc": "2.0","id": "","result": {'status': False, 'message': _('La marca de vehículo no existe'), 'data': None}},ensure_ascii=False), content_type='application/json; charset=utf-8')
                else:
                    data_['brand_id'] = ""
                    data_complete['brand_id'] = "" 
                if 'model' in post:
                    model = post.get('model')  
                    data_['model'] = model
                    data_complete['model'] = model
                else:
                    data_['model'] = ""
                    data_['model'] = ""
                if 'color' in post: 
                    color = post.get('color')               
                    data_['color'] = color 
                    data_complete['color'] = color 
                else:
                    data_['color'] = ""
                    data_complete['color'] = ""
                if 'use' in post:
                    use_vehicle = post.get('use')                
                    data_['vehicle_use'] = use_vehicle 
                    data_complete['vehicle_use'] = use_vehicle
                else:
                    data_['vehicle_use'] = ""
                    data_complete['vehicle_use'] = ""              
                if 'photo' in post:
                    photo = post.get('photo')
                    data_['photo_id'] = self.add_attachment(photo).id 
                    data_complete['photo_id'] = self.add_attachment(photo).id  
                else:
                    data_['photo_id'] = ""
                    data_complete['photo_id'] = ""            
                vehicle_created = http.request.env['vta.vehicle'].sudo().create(data_)
                if vehicle_created:
                    data_['vehicle_id'] = vehicle_created.id
                    data_complete['vehicle_id'] = vehicle_created.id
                    return Response(json.dumps({
                        "jsonrpc": "2.0",
                        "id": "",
                        "result": {
                            'status': True, 
                            'message': _('¡El vehiculo ha sido registrado con éxito!'), 
                            'data' : data_complete
                        }
                        },ensure_ascii=False), content_type='application/json; charset=utf-8')
            except Exception as e:
                return Response(json.dumps({
                    "jsonrpc": "2.0",
                    "id": "",
                    "result": {
                        'status': False,
                        'message': _(e),
                        'data': None
                        }
                },ensure_ascii=False), content_type='application/json; charset=utf-8')
        
    @http.route(['/vehicles'], type='json', auth='user', csrf=False)
    def get_vehicles(self, **kw):                            
        id = http.request.session.uid                   
        if not id:
            return {'status': False, 'message': _('No hay datos de inicio de sesión'), 'data': None}
        try:   
            driver = http.request.env['res.users'].sudo().search([('id', '=', id)])  
            if not driver:
                return {'status': False, 'message': _('El conductor no existe'), 'data': None}              
            vehicles_arr = []
            vehicles = http.request.env['vta.vehicle'].sudo().search([('owner_id', '=', driver.id)])  
            if not vehicles:
                pass 
            else:     
                for vehicle in vehicles:
                    data_ = {
                        'id' : vehicle.id,
                        'placa' : vehicle.plate,
                        'tipo_vehiculo' : vehicle.vehicle_type_id.name, 
                        'nombre_tipo_vehiculo' : vehicle.product_id.name,                                                
                    }
                    vehicles_arr.append(data_)                    
            return {
                'status': True, 
                'message': _('Información de vehículos solicitada con éxito!'), 
                'data' : vehicles_arr
                }
        except Exception as e:
            return {
                'status': False,
                'message': _(e),
                'data': None
            }
        
    @http.route(['/unlink_vehicle'], type='json', auth='user', csrf=False, methods=['POST'])
    def unlink_vehicle(self, **post):                            
        try: 
            if not post:
                post = request.jsonrequest
            vehicle_id = post.get('vehicle_id')
            if not vehicle_id:
                return {'status': False,'message': _('Debe indicar el identificador del vehículo'),'data': None}
            id = http.request.session.uid                   
            if not id:
                return {'status': False, 'message': _('No hay datos de inicio de sesión'), 'data': None}
            driver = http.request.env['res.users'].sudo().search([('id', '=', id)])  
            if not driver:
                return {'status': False, 'message': _('El conductor no existe'), 'data': None}              
            vehicle = http.request.env['vta.vehicle'].sudo().search([('id', '=', vehicle_id), ('owner_id' , '=' , driver.id)])   
            if not vehicle:
                return {'status': False,'message': _('No existe un vehículo asociado a este conductor con este identificador.'),'data': None}            
            vehicle.sudo().write({
                    'owner_id': None,
                    'owner_lastname': False,
                    'owner' : False,
                    'wallet_id' : False                  
                })
            return {
                'status': True, 
                'message': _('El Vehículo de placa ') +str(vehicle.plate)+ (' se ha desvinculado con éxito!'), 
                'data' : None
                }
        except Exception as e:
            return {
                'status': False,
                'message': _(e),
                'data': None
            }
    
    @http.route(['/vehicle_detail'], type='json', auth='user', csrf=False)
    def vehicle_detail(self, **kw): 
        data = request.jsonrequest
        vehicle_id = data.get('vehicle_id')                           
        id = http.request.session.uid                   
        if not id:
            return {'status': False, 'message': _('No hay datos de inicio de sesión'), 'data': None}
        if not vehicle_id:
            return {'status': False, 'message': _('Falta el identificador del vehículo'), 'data': None}
        try:   
            driver = http.request.env['res.users'].sudo().search([('id', '=', id)])  
            if not driver:
                return {'status': False, 'message': _('El conductor no existe'), 'data': None}                         
            vehicle = http.request.env['vta.vehicle'].sudo().search([('owner_id', '=', driver.id), ('id' , '=' , vehicle_id)])  
            if not vehicle:
                return {'status': False, 'message': _('No existe un vehículo asociado a este identificador para este conductor'), 'data': None}   
            vehicle_use_state = dict(vehicle._fields['vehicle_use'].selection).get(
                    vehicle.vehicle_use) 
            vehicle_color_state = dict(vehicle._fields['color'].selection).get(
                    vehicle.color)  
            data_= {
                'placa' : vehicle.plate,
                'default_code' : vehicle.product_id.default_code,
                'tipo' : vehicle.vehicle_type_id.name,
                'nombre_tipo_vehiculo' : vehicle.product_id.name,
                'marca' : vehicle.brand_id.name,
                'modelo' : vehicle.model,
                'color' : vehicle.color,
                'color_name' : vehicle_color_state,
                'tipo_uso' : vehicle.vehicle_use,
                'tipo_uso_name': vehicle_use_state,
                'foto' : vehicle.photo_id.local_url,                
            }                   
            return {
                'status': True, 
                'message': _('Información del vehículo solicitada con éxito!'), 
                'data' : data_
                }
        except Exception as e:
            return {
                'status': False,
                'message': _(e),
                'data': None
            }
        
    @http.route(['/type_vehicles'], type='json', auth='public', csrf=False)
    def get_type_vehicles(self, **kw):                            
        try:   
            type_vehicles = http.request.env['product.template'].sudo().search([])  
            if not type_vehicles:
                return {'status': False, 'message': _('No existen tipos de vehículo'), 'data': None} 
            #retornar informacion de vehiculo 
            vehicles_arr = []                        
            for vehicle in type_vehicles:
                if vehicle.vehicle_categ_id.name != False:
                    data_ = {                        
                        'name' : vehicle.name,
                        'vehicle_category' : vehicle.vehicle_categ_id.name, 
                        'default_code' : vehicle.default_code,
                        'list_price' : vehicle.list_price,
                        'id' : vehicle.id,
                        'type_id' : vehicle.vehicle_categ_id.id                                                
                    }
                    vehicles_arr.append(data_)                    
            return {
                'status': True, 
                'message': _('Información de tipos de vehículo solicitada con éxito!'), 
                'data' : vehicles_arr
                }
        except Exception as e:
            return {
                'status': False,
                'message': _(e),
                'data': None
            }
    
    @http.route(['/brands'], type='json', auth='public', csrf=False)
    def get_brands(self, **kw):                            
        try:                            
            brands_arr = [] 
            brands = http.request.env['vta.vehicle.brand'].sudo().search([]) 
            if not brands:
                return {'status': False, 'message': 'No existen marcas de vehículo'}                 
            for brand in brands:                
                    data_ = {                        
                        'name' : brand.name,                                                                        
                    }
                    brands_arr.append(data_)                    
            return {
                'status': True, 
                'message': _('Información de marcas solicitada con éxito!'), 
                'data' : brands_arr
                }
        except Exception as e:
            return {
                'status': False,
                'message': _(e),
                'data': None
            }
    
    @http.route(['/use_type'], type='json', auth='public', csrf=False)
    def get_use_types(self, **kw):                            
        try:                            
            uses_arr = [] 
            use_type = request.env['vta.vehicle']._USES                      
            for use in use_type:                                    
                uses_arr.append(use) 
            array_de_diccionarios = [{"code": sub_array[0], "description": _(sub_array[1])} for sub_array in uses_arr]                   
            return {
                'status': True, 
                'message': _('Información de tipos de uso de vehículo solicitada con éxito!'), 
                'data' : array_de_diccionarios
                }
        except Exception as e:
            return {
                'status': False,
                'message': _(e),
                'data': None
            }
        
    @http.route(['/vehicle_colors'], type='json', auth='public', csrf=False)
    def get_colors(self, **kw):                            
        try:                            
            colors_arr = [] 
            vehicle_colors = request.env['vta.vehicle']._COLORS                      
            for color in vehicle_colors:                                    
                colors_arr.append(color) 
            array_de_diccionarios = [{"code": sub_array[0], "description": _(sub_array[1])} for sub_array in colors_arr]                   
            return {
                'status': True, 
                'message': _('Información de tipos de uso solicitada con éxito!'), 
                'data' : array_de_diccionarios
                }
        except Exception as e:
            return {
                'status': False,
                'message': _(e),
                'data': None
            }
    
    """ @http.route(['/.well-known/assetlinks.json'], type='http', auth='public', csrf=False)
    def get_assetlinks(self, **kw):                            
        try:                            
            asset_links = request.env['ir.config_parameter'].sudo().get_param('vehicle_toll_admin.assetslinks')                      
            if asset_links: 
                asset_links_json = json.loads(asset_links)               
                return json.dumps(asset_links_json, separators=(',', ':'), ensure_ascii=False)
            else:
                return {'status': False, 'message': _('No se ha encontrado el archivo JSON assets links de configuración')}  
        except Exception as e:
            return {
                'status': False,
                'message': _(e),
                'data': None
            }
 """
    @http.route(['/.well-known/assetlinks.json'], type='http', auth='public', csrf=False, website=True)
    def get_assetlinks(self, **kw):        
        asset_links_data = []        
        try:
            asset_links_str = request.env['ir.config_parameter'].sudo().get_param('vehicle_toll_admin.assetslinks')
            
            if asset_links_str:                
                asset_links_data = json.loads(asset_links_str)                        
        except Exception as e:            
            return json.dumps({"status": 400,"response": "¡Bad request!"})                                       
        final_json_output = json.dumps(asset_links_data, separators=(',', ':'), ensure_ascii=False)        
        return request.make_response(final_json_output, [('Content-Type', 'application/json')])
    
    @http.route('/check_balance', type='json', auth='user', csrf=False)
    def check_balance(self, **kw):                            
        try:       
            user = request.env.user
            
            if not user:
                return {'status': False, 'message': _('No hay datos de inicio de sesión'), 'data': {'balance': None}}
            
            wallet = request.env['vta.wallet'].sudo().search([('user_id', '=', user.id)], limit=1)
            
            if not wallet:
                return {'status': False, 'message': _('No se encontró la billetera para el usuario'), 'data': {'balance': None}}
            
            return {'status': True, 'message': _('Saldo disponible'), 'data': {'balance': wallet.balance}}
        except Exception as e:
            return {'status': False, 'message': _('No se puede consultar en este momento el saldo'), 'data': {'balance': None}}

    @http.route('/historical', type='json', auth='user', csrf=False)
    def get_wallet_movements(self):
        data = request.jsonrequest
        vehicle_type = data.get('vehicle_type')
        transaction_type = data.get('transaction_type')
        offset = data.get('offset', 1) 
        limit = data.get('limit', 10)
        search = data.get('search', None)
        
        try:   
            user = http.request.env['res.users'].sudo().search([('id', '=', http.request.session.uid )])  
            if not user:
                return {
                    'status': False, 
                    'message': _('El usuario no existe'), 
                    'data': {
                    'vehiculos': [],
                    'movimientos': [],
                    'paginacion': {
                        'pagina_actual': 0,
                        'total_paginas': 0
                    }
                }
            }      
            
            page = (offset - 1) * limit
            wallet_queryset = [('wallet_id.user_id', '=', user.id)]
            vehicle_queryset = [('owner_id', '=', user.id)]
            
            if transaction_type:
                wallet_queryset.append(('type', '=', transaction_type))
                
            if vehicle_type:
                wallet_queryset.append(('document', '=', vehicle_type))
                wallet_queryset.append(('type', '!=', 'recharge'))
                
            if search:
                search_fields = ['reference', 'amount', 'balance', 'type', 'document', 'wallet_type', 'company_id']
                search_conditions = [(field, 'ilike', search) for field in search_fields]

                or_domain = []
                for condition in search_conditions:
                    or_domain.append('|')
                or_domain = or_domain[:len(search_conditions)-1] + search_conditions

                wallet_queryset = ['&'] + wallet_queryset + or_domain
                            
            vehicles = http.request.env['vta.vehicle'].sudo().search(vehicle_queryset)
            transactions = http.request.env['vta.wallet.movement'].sudo().search(
                wallet_queryset,
                order='payment_date desc',
                limit=limit,
                offset=page
            )
            
            total_records = http.request.env['vta.wallet.movement'].sudo().search_count(wallet_queryset)
            total_pages = (total_records + limit - 1) // limit if total_records > 0 else 0
            categorized_transactions = []
            
            for t in transactions:
                document = None if t.type == 'recharge' else (t.document or None)
                
                if t.type == 'payment' and document is None:
                    continue
                
                transaction_data = {
                    'reference': t.reference or None,
                    'amount': t.amount or None,
                    'balance': t.balance or None,
                    'type': t.type or None,
                    'payment_date': t.payment_date.strftime('%Y-%m-%d') if t.payment_date else None,
                    'document': document,
                    'company': t.company_id.name or None, 
                    'wallet_type': t.wallet_type or None,
                }
                categorized_transactions.append(transaction_data)
            
            vehicles_data = [{
                'plate': v.plate or None,
                'brand': v.brand_id.name or None,
                'model': v.model or None,
                'color': v.color or None,
                'vehicle_type': v.vehicle_type_id.name or None
            } for v in vehicles]
            
            if offset > total_pages:
                return {
                    'status': False,
                    'message': _('Página solicitada fuera de rango'),
                    'data': {
                        'vehiculos': [],
                        'movimientos': [],
                        'paginacion': {
                            'pagina_actual': offset,
                            'total_paginas': total_pages
                        }
                    }
                }
                
            return {
                'status': True,
                'message': _('Consulta exitosa'),
                'data': {
                    'vehiculos': vehicles_data,
                    'movimientos': categorized_transactions,
                    'paginacion': {
                        'pagina_actual': offset,
                        'total_paginas': total_pages
                    }
                }
            }
        
        except Exception as e:
            return {
                'status': False,
                'message': _('Error al procesar la solicitud: %s') % str(e),
                'data':  {
                    'vehiculos': [],
                    'movimientos': [],
                    'paginacion': {
                        'pagina_actual': 0,
                        'total_paginas': 0
                    }
                }
            }
