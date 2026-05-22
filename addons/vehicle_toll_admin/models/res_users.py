# -*- coding:utf-8 -*-
# modulos importados de python
import logging, re, random
from ast import literal_eval

# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.addons.vehicle_toll_admin.scripts import barcode_generator
from odoo.exceptions import UserError
from odoo.http import request


_logger = logging.getLogger(__name__)

def mail_validate_token():
    # the token has an entropy of about 120 bits (6 bits/char * 20 chars)
    chars = 'ABCDEFGHJKLMNPQRSTUVWXYZ123456789'
    return ''.join(random.SystemRandom().choice(chars) for i in range(6))


class ResUsers(models.Model):
    _inherit = "res.users"
    
    #-------------- Fields_view_get ----------

    def action_archive(self):
        self.write({'active': False})

    def action_unarchive(self):
        self.write({'active': True})

    #-------------- default_get ----------
    def session_toggle_mode(self, mode_on):
        return self.write({
            'knight_mode': mode_on,
        })

    #-------------- name_get ----------

    #-------------- name_search ----------
    def _get_full_name(self):
        if not self.last_name:
            return self.name
        return "{} {}".format(self.name, self.last_name)

    @api.model
    def name_search(self, name='', args=None, operator='ilike', limit=100):
        res = super().name_search(name=name, args=args, operator=operator, limit=limit)
        if self._context.get('display_using_lastname'):
            ids = [r[0] for r in res]
            for user in self.search([('id', 'in', ids), ('group_id', '!=', False)]):
                for i, r in enumerate(res):
                    if r[0] == user.id:
                        res[i] = (r[0], user._get_full_name())
                        break
        return res

    #-------------- CRUD ----------
    def recursive_implied_ids(self, group, ids):
        '''
            Aplicar grupos de manera recursiva
            @param {res.groups} group
            @param {list} ids: Resource to append
        '''
        ids.append(group.id)
        if group.implied_ids:
            for gr in group.implied_ids:
                if gr.id in ids:
                    continue
                self.recursive_implied_ids(gr, ids)

    @api.model
    def create(self, values):
        '''
            @override: Cuando un nuevo usuario es creado se agregan los grupos necesarios en el
            context de toll_users. Y en el caso del website se agregan automaticamente los
            permisos de conductor.
        '''
        if self._context.get('mode_toll_users'):
            values.update({
                'password_is_default': True,
                'password': values['identification'],
            })
        record = super(ResUsers, self).create(values)
        self._update_groups(record)
        record._generate_employee()
        if 'user_barcode' in values:
            self.with_context(user_barcode = values.get('user_barcode')).generate_access_barcode()
        return record

    def write(self, values):
        if 'password' in values:
            record = self.browse(self.id)
            if record.password_is_default:
                values['password_is_default'] = False
            values['password_last_update'] = fields.Datetime.now()

        res = super(ResUsers, self).write(values)
        if 'group_id' in values and not self._context.get('website_id'):
            record = self.browse(self.id)
            record._generate_employee()
            self._update_groups(record)
        if 'user_barcode' in values:
            self.with_context(user_barcode = values.get('user_barcode')).generate_access_barcode()
        return res

    def unlink(self):
        partners = self.env['res.partner']
        employees = self.env['hr.employee']

        for user in self:
            partners += user.partner_id
            employee = self.env['hr.employee'].search([('user_id', '=', user.id)])
            if employee:
                employees += employee

        super().unlink()

        partners.unlink()
        employees.unlink()

    @api.model
    def search(self, args, offset=0, limit=None, order=None, count=False):
        if self.env.context.get('filter_users_by_hierarchy') and not self.env.user.has_group('base.group_system'):
            args = [('group_id.toll_hierarchy', '>', self.env.user.group_id.toll_hierarchy)]

        if self._context.get('no_driver'):
            args.extend([
                ('group_id.id', 'not in', self.env['res.groups'].with_context(no_driver=True).get_discartable_groups() )
            ])

        return super().search(args, offset=offset, limit=limit, order=order, count=count)

    def _default_groups(self):
        default_user = self.env.ref('vehicle_toll_admin.vta_group_initial_state', raise_if_not_found=False)
        return (default_user or self.env['res.users']).sudo().groups_id

    def _update_groups(self, record):
        record.groups_id = [(6, 0, [])]
        if self._context.get('mode_toll_users', False):
            ids = []
            self.recursive_implied_ids(record.group_id, ids)
            company_id = record.company_id or self.env.user.company_id.id
            record.write({ 
                'groups_id': [(6, 0, record.groups_id.ids + ids)],
                'company_id': company_id,
            })
        
        if self._context.get('website_id'):
            # todos los usuarios de registro gratuitos seran conductores.
            portal_group = self.env.ref('base.group_portal').id
            group_driver = self.env.ref('vehicle_toll_admin.vta_group_driver')
            record.write({
                'group_id': group_driver.id,
                'groups_id': [(6, 0, [portal_group])],
            })
            record.get_wallet()
        record._generate_employee()
        return record

    def _update_to_real_groups(self):
        ids = []
        self.recursive_implied_ids(self.group_id, ids)
        self.write({
            'groups_id':[(6, 0, [self.group_id.id] + ids)],
            'is_validated':True
        })
        return True

    def _generate_employee(self):
        if self._need_employee_profile():
            # crear empleado de usuarios recaudadores
            employee = self._get_employee()
            if employee:
                employee.write({'active': True})
            else:
                self.env['hr.employee'].create({
                    'name': self.name + ' ' + self.last_name,
                    'user_id': self.id,
                    'mobile_phone': self.phone,
                    'gender': False,
                    'department_id': self.env.ref('hr.dep_administration').id,
                })
        else:
            employee = self._get_employee(True)
            if employee:
                employee.write({'active': False})

    def _allow_groups_vta(self):
        return (
            self.env.ref('vehicle_toll_admin.vta_group_administrador').id, 
            self.env.ref('vehicle_toll_admin.vta_group_manager_1').id, 
            self.env.ref('vehicle_toll_admin.vta_group_manager_2').id, 
            self.env.ref('vehicle_toll_admin.vta_group_treasurer').id, 
            self.env.ref('vehicle_toll_admin.vta_group_collector').id, 
        )
    def _need_employee_profile(self):
        return self.group_id.id in self._allow_groups_vta()

    def _get_employee(self, active=False):
        actives = [True]
        if not active:
            actives.append(False)
        return self.env['hr.employee'].search(['&', ('user_id', '=', self.id), ('active', 'in', actives)])
    
    def check_user_credentials(self, username, password='',  validate_type=None, return_finded=False):
        Users = request.env['res.users']        
        if username and not password:
            finded_user = Users.search([('partner_id.barcode', '=', username.upper() )])
            valid = True if finded_user else False
        else:
            finded_user = Users.search(Users._get_login_domain(username),order=Users._get_login_order(), limit=1)
        
            if not finded_user:
                return {
                    'status': False,
                    'message': _('Invalid username')
                }

            request.env.cr.execute(
                "SELECT COALESCE(password, '') FROM res_users WHERE id=%s",
                [finded_user.id]
            )
            [hashed] = request.env.cr.fetchone()
            valid, replacement = Users._crypt_context().verify_and_update( password, hashed)

        if not valid:
            return {
                'status': False,
                'message': _('Authentication Failed')
            }        

        allowed = finded_user.has_group('base.group_system')
        if not allowed:
            allowed = finded_user._need_employee_profile() and finded_user.group_id != request.env.ref('vehicle_toll_admin.vta_group_collector')
            # if validate_type == 'exonerated':
            #     allowed = finded_user.has_group('vehicle_toll_admin.show_validate_exoneration')
            # elif validate_type in ('advance', 'reprintadvance'):
            #     allowed = finded_user.has_group('vehicle_toll_admin.show_validate_advances')
            # elif validate_type == 'closing':
            #     allowed = finded_user.has_group('vehicle_toll_admin.vta_group_closing_daily_collection')

        if not allowed:
            return {
                'status': False,
                'message': _('Permission denied')
            }
        
        return finded_user if return_finded else True

    #-------------- Onchanges ---------------- 
    @api.onchange('login')
    def onchange_validate_mail(self):
        '''
            Validar correo del login al evaluar cambio.
        '''
        if self.login:
            if self._context.get('mode_toll_users'):
                valid_length = re.match(r".{3,15}", self.login)
                if valid_length == None:
                    raise UserError(_('Please enter a valid username between 3 and 15 characters'))
            else:
                valid_chars = re.match(
                    '^[_a-z0-9-]+(\.[_a-z0-9-]+)*@[a-z0-9-]+(\.[a-z0-9-]+)*(\.[a-z]{2,4})$', self.login)
                if valid_chars == None:
                    raise UserError(_('Please enter a valid E-mail'))
            
    @api.onchange('identification')
    def onchange_identity(self):
        '''
            Validar el numero de identificacion.
        '''
        if self.identification:
            self.identification = self.eval_identity(self.identification)
    #-------------- Actions -----------
    def set_session_token(self):
        tokenmail = mail_validate_token()
        _logger.info( 'tokenmail ' + tokenmail )
        return tokenmail

    # Metodo para enviar el token al correo
    def send_mail_token(self, tokenmail):
        template = self.sudo().env.ref('vehicle_toll_admin.set_token_email')
        user = request.env.user
        if not self.email:
            raise UserError(
                _("Cannot send email: user %s has no email address.") % user.name)
        try:
            with self.env.cr.savepoint():
                template.with_context(token=tokenmail).send_mail(
                    self.id, force_send=True, raise_exception=True)
        except:
            _logger.info("No se envío el correo <%s> to <%s>",
                         user.name, user.email)
            pass
        _logger.info("Token email sent for user <%s> to <%s>",
                     user.name, user.email)
        return

    def _send_validation_token(self,uid):
        user = self.browse(uid)
        tokenmail = self.set_session_token()
        user.write({'validation_token':tokenmail})
        self.send_mail_token(tokenmail)

    def generate_access_barcode(self):
        BC = barcode_generator.Barcode(self)
        barcode = self.env.context.get('user_barcode')
        if not barcode:
            BC.set_code( 'U' + str(self.id).rjust(5, '0'), 4)
        else:
            BC.set_basic_code(barcode)
        BC.generate().as_attachment('barcode_id')
        self.partner_id.barcode = BC.get_code()
        return True

    #-------------- Metodos auxiliares Varios ---------
    def preference_change_password(self):
        action = super().preference_change_password()
        action.setdefault('context', {})
        action['context'].update({
            'no_apply_user_rule': True,
        })
        return action

    def is_driver(self):
        return self.group_id == self.env.ref('vehicle_toll_admin.vta_group_driver')

    def is_profile_completed(self):
        '''
            Evaluar si el perfil esta completamente.
            @TODO: Se deberan agregar mas parametros a evaluar ?
            @return {bool}
        '''
        return all([
            self.identification
        ])

    def eval_identity(self, identification):
        '''
            Evaluar un numero de indentificacion
            @param {string} identification
            @return {string} identificacion formateada.
        '''
        char = identification[0]
        try:
            char = int(char)
            identification = 'V-' + identification
            return identification
        except ValueError:
            char = char.upper()
            identification = identification.replace('-', '')
            identification = (char if char in ('E', 'V') else 'V') + '-' + identification[1:]
        return identification
    
    @api.model
    def change_password(self, old_passwd, new_passwd):
        self = self.with_context(no_apply_user_rule=True)
        self._check_password_validity(new_passwd)
        return super(ResUsers, self).change_password(old_passwd, new_passwd)

    # obtener o crear billetera para el usuario.
    def get_wallet(self):
        '''
            Obtener o crear billetera para el usuario
            @return {vta.wallet} Wallet
        '''
        wallet = self.env['vta.wallet'].search([('user_id', '=', self.id)])
        if not wallet:
            wallet = self.env['vta.wallet'].create({'user_id': self.id })
        if not self.wallet_id:
            self.write({'wallet_id': wallet.id,})
        return wallet
    
    #-------------- Métodos default para campos ----------
    def _get_group_domain(self):
        '''
            Obtener domain para los groups que pertenecen al modulo.
            @return {list} domain
        '''
        if self._context.get('install_mode'):
            return []
        ResGroups = self.env['res.groups'].with_context(no_driver=True)
        if self.env.user.has_group('base.group_system'):
            domain = [('category_id', '=', ResGroups.get_toll_category('groups').id), ('id', 'not in', ResGroups.get_discartable_groups())]
        else:
            toll_groups = ResGroups.get_toll_groups()
            session_group = self.env.user.group_id
            if session_group.id in toll_groups.ids:
                domain = [('id', 'in', [gr.id for gr in toll_groups if gr.toll_hierarchy > session_group.toll_hierarchy])]
            else:
                domain = [('id', '=', 0)]
        return domain

    @api.depends('group_id')
    def _compute_is_toll_user(self):
        '''
            Realizar computo para evaluar si un usuario es un usuario del modulo particular.
        '''
        toll_group_category_id = self.env['res.groups'].get_toll_category('groups').id
        for record in self:
            record.is_toll_user = record.group_id.category_id == toll_group_category_id

    # @api.depends('group_id')
    # def _compute_toll_hierarchy(self):
    #     for record in self:
    #         toll_hierarchy = 0
    #         if record.is_toll_user:
    #             toll_hierarchy = record.group_id.toll_hierarchy
    #         record.toll_hierarchy = toll_hierarchy                

    #-------------- Definición de columnas ----------
    group_id = fields.Many2one(
        'res.groups',
        string='Group',
        domain=_get_group_domain,
        help='Unique group of Management Toll Categories, only available of the toll context.'
    )

    # toll_hierarchy = fields.Integer(compute=_compute_toll_hierarchy, store=True)

    is_toll_user = fields.Boolean(
        string='Toll user',
        compute=_compute_is_toll_user
    )

    wallet_id = fields.Many2one(
        'vta.wallet',
        string='Wallet',
        help='Asociated wallet to user.'
    )

    validation_token = fields.Char()

    is_validated = fields.Boolean(default=False)
    employee_pin = fields.Char(
        related='employee_id.pin',
        readonly=False
    )
    password_is_default = fields.Boolean(default=False, string='Password is default?')
    password_is_dued = fields.Boolean(default=False, string='Password is dued?')
    password_last_update = fields.Datetime(default=fields.Datetime.now)
    knight_mode = fields.Boolean(string="Knight mode")
    user_barcode = fields.Char(string="Codigo de barra")
    barcode = fields.Char(related='partner_id.barcode', readonly=False)
    barcode_id = fields.Many2one('ir.attachment', string="Barcode")
    barcode_name = fields.Char(related='barcode_id.name', string="Barcode Download")
    barcode_datas = fields.Binary(related='barcode_id.datas', string="Barcode Image")
    barcode_datas_download = fields.Binary(related='barcode_id.datas', string="Barcode Download")

    group_display_name = fields.Char(string='Grupo', compute='_compute_group_display_name', 
        store=False, help="Nombre del grupo sin la categoría")


    #-------------- Constrains --------------
    def _check_password_validity(self, password):
        if self._context.get('no_apply_user_rule'):
            valid_length = re.match(r".{3,15}", password)
            if valid_length == None:
                raise UserError(_('Please enter a valid password between 3 and 15 characters'))
            return
                 
        rules = [
            (r"[0-9]{1,}", _('Must contain at least one numeric character!')),
            (r"[a-z]{1,}", _('Must contain at least one lowercase!')),
            (r"[A-Z]{1,}", _('Must contain at least one uppercase!')),
            (r"\W{1,}", _('Must contain at least one special character!')),
            (r".{8,15}", _('Must contain between 8 to 15 characters!')),
        ]

        results = []
        for rule in rules:
            res = re.search(rule[0], password)
            results.append(res)

        if not all(results):
            raise UserError(_('It must contain at least one numeric character, one lowercase, one uppercase, a special character and a length of between 8 to 15 characters'))

    @api.depends('group_id')
    def _compute_group_display_name(self):
        for user in self:
            user.group_display_name = user.group_id.name if user.group_id else ''