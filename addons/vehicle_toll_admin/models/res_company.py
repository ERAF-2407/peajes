# -*- coding:utf-8 -*-
# modulos importados de python
import logging
from datetime import date, datetime

# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo import _, api, fields, models
from odoo.exceptions import UserError 
from odoo.addons.vehicle_toll_admin.scripts import utils


_logger = logging.getLogger(__name__)
class Company(models.Model):
    _inherit = "res.company"
    _description = "Relational model with res.company"

    #-------------- Fields_view_get ----------

    #-------------- default_get --------------

    #-------------- name_get -----------------

    #-------------- name_search --------------

    #-------------- CRUD ---------------------
    @api.model
    def create(self, values):
        if not values.get('token'):
            values['token'] = utils.default_hash()
        return super(Company, self).create(values)

    @api.model
    def proccess_sync(self, company_data, partner_data):
        '''
            Api para crear la compania en una primera instancia, utilizando el prefijo y la informacion
            de compania (res.company) y perfil (res.parter) asociado. En caso de un prefijo (prefix)
            existente, estos datos se actualizan
        '''
        def _get_values(data):
            values = {}
            for field, value in data.items():                
                if isinstance(value, list) or isinstance(value, tuple):
                    value = value[0] if value else False
                values[field] = value
            return values
        
        parish = self.env['res.country.state.municipality.parish'].search([('code_v2', '=', partner_data['parish_id'])])
        location_ids = {
            'country_id': parish.state_id.country_id.id,
            'state_id': parish.state_id.id,
            'municipality_id': parish.municipality_id.id,
            'parish_id': parish.id,
        }

        company_data.update(location_ids)
        partner_data.update(location_ids)

        company_values = _get_values(company_data)        
        partner_values = _get_values(partner_data)
 
        existing_prefix = company_values.get('prefix')        
        if existing_prefix not in (None, False, 0):
            record = self.search([('prefix', '=', existing_prefix)])
            if not record:
                return {
                    'status': 'fail',
                    'message': _('Fail: The Prefix does not exist or was removed in the main instance.')
                }

            synchro = self.env['base.synchro'].new()

            partner = self.env['res.partner'].search([('token', '=', partner_values['token'])])
            partner_values = synchro._get_changes(partner, partner_values)
            if partner_values:
                partner.write(partner_values)

            if record.name == company_values.get('name'):
                del company_values['name']

            company_values['partner_id'] = partner.id
            company_values = synchro._get_changes(record, company_values)
        
            if company_values:
                record.write(company_values)

            return {
                'id': record.prefix,
                'status': 'update',
                'message': _('Update: The information has been successfully updated.')
            }
        else:
            partner = self.env["res.partner"].create(partner_values)
            prefix = self._generate_situr_code(company_values.get('parish_id'))
            name = "%s-('%s')" % (company_values.get('name'), prefix)
            company_values.update({"partner_id": partner.id, 'prefix': prefix,'name': name })
            record = self.create(company_values)
            record.write({'external_company_id': record.id})
            return {
                'id': prefix,
                'status': 'create',
                'message': _('Data synchronized successfully, a new record has been created for this company.')
            }
    
    #-------------- Onchanges ---------------- 
 
    @api.onchange('phone')
    def _onchange_validate_phone(self):
        if self.phone :
            self.phone = utils.phone_format(self.phone, self.country_id or self.env.user.company_id.country_id)
  
    #-------------- Actions ------------------

    def _action_sync_payments(self):
        if self.env['res.config.settings'].remote_mode():
            # No ejecutable en entorno remoto
            return False        

        toll_token = self.env.company.token
        turns = self.env['vta.team.turn'].search([('check_in', '!=', 0), ('check_out', '!=', 0)], order='id asc')
        date_from = date(2025, 5, 1)
        date_to = date.today()

        dayly_collection = []
        payment_collection = []
        payment_method_keys = ['EFEC', 'BANC', 'BD', 'PREP', 'EXO', 'MIX']
        payment_method_bd_id = self.env.ref('vehicle_toll_admin.vta_wallet_payment_method').id
        payment_method_prepaid_id = self.env.ref('vehicle_toll_admin.vta_wallet_prepaid_method').id
        payment_method_exonerated_id = self.env.ref('vehicle_toll_admin.vta_exonerated_payment_method').id

        def query_call_payments(self, ids):
            if not ids:
                return {
                    'qty': 0,
                    'amount': 0.00,
                    'amount_digital': 0.00,
                    'amount_exonerated': 0.00,
                    'amount_prepaid': 0.00,
                }
        
            self._cr.execute("""
                select
                m.id method_id,
                m.name method_name,
                count(p.id) qty,
                sum(p.amount) amount,
                sum(p.amount_exonerated) amount_exonerated,
                sum(p.amount_prepaid) amount_prepaid,
                sum(p.amount_digital_wallet) amount_digital
                from pos_order o
                join pos_order_line l on l.order_id = o.id
                join pos_payment p on p.pos_order_id = o.id
                join pos_payment_method m on m.id = p.payment_method_id
                where p.id in (%s)
                group by m.id, m.name
            """ % ','.join([str(id) for id in ids]) 
            )
            return self._cr.dictfetchone()
        
        def count_mixeds(orders):
            qty = 0
            for o in orders:
                if len(o.payment_ids.mapped('payment_method_id')) > 1:
                    qty += 1
            return qty

        for date_key, grp in utils.get_session_by_turns(self, turns, date_from, date_to, True).items():
            advances = grp['sessions'].mapped('advance_ids')
            orders = grp['sessions'].mapped('order_ids')
            cash = sum(advances.mapped('amount_cash'))
            bank = sum(advances.mapped('amount_bank'))
            cash_treasury = sum(advances.mapped('amount_subtotal'))
            bank_treasury = sum(advances.mapped('banks_amount'))
            day = datetime.strptime(date_key, '%d/%m/%Y').date()

            dayly_collection.append({
                'day': day,
                'amount_cash': cash,
                'amount_bank': bank,
                'amount_total': cash + bank,
                'amount_cash_treasury': cash_treasury,
                'amount_bank_treasury': bank_treasury,
                'amount_total_treasury': cash_treasury + bank_treasury,
                'warehouse_toll_id': False,
            })

            for pm_key in payment_method_keys:
                if pm_key == 'MIX':
                    qty = count_mixeds(orders)
                    payment_collection.append({
                        'day': day,
                        'payment_method_id': pm_key,
                        'warehouse_toll_id': False,
                        'qty': qty,
                        'amount': 0.00,
                        'amount_digital': 0.00,
                        'amount_prepaid': 0.00,
                        'amount_exonerated': 0.00,
                    })
                    continue

                payments = {
                    'qty': 0,
                    'amount': 0.00,
                    'amount_digital': 0.00,
                    'amount_prepaid': 0.00,
                    'amount_exonerated': 0.00,
                }

                ids = []
                if pm_key == 'EFEC':             
                    ids = orders.mapped('payment_ids').filtered(lambda p: p.payment_method_id.is_cash_count).ids
                    payments['amount'] = cash_treasury
                    # payments = query_call_payments(self, ids)
                    payments['qty'] = len(ids) - count_mixeds(orders)                
                elif pm_key == 'BANC':
                    ids = orders.mapped('payment_ids').filtered(lambda p: p.payment_method_id.name.lower() == 'banco').ids
                    # payments = query_call_payments(self, ids)
                    payments['amount'] = bank_treasury
                    payments['qty'] = len(ids) - count_mixeds(orders)        
                elif pm_key == 'BD':
                    ids = orders.mapped('payment_ids').filtered(lambda p: p.payment_method_id.id == payment_method_bd_id).ids
                    payments = query_call_payments(self, ids)
                elif pm_key == 'PREP':
                    ids = orders.mapped('payment_ids').filtered(lambda p: p.payment_method_id.id == payment_method_prepaid_id).ids
                    payments = query_call_payments(self, ids)
                elif pm_key == 'EXO':
                    ids = orders.mapped('payment_ids').filtered(lambda p: p.payment_method_id.id == payment_method_exonerated_id).ids
                    payments = query_call_payments(self, ids)

                payment_collection.append({
                    'day': day,
                    'payment_method_id': pm_key,
                    'warehouse_toll_id': False,
                    'qty': payments['qty'],
                    'amount': payments['amount'],
                    'amount_digital': payments['amount_digital'],
                    'amount_prepaid': payments['amount_prepaid'],
                    'amount_exonerated': payments['amount_exonerated'],
                })

        synchro = self.env['base.synchro'].new()
        synchro.server_url = self.env.ref('vehicle_toll_admin.data_warehouse').id
        synchro.rpc().get('dc.dayly.collections').process_daily_collections(toll_token, dayly_collection, payment_collection)
    
    #------------Metodos auxiliares Varios ---
    def _generate_situr_code(self, parish_id):
        parish_id = self.env['res.country.state.municipality.parish'].search([('id', '=', parish_id)])
        sequence = self.env['ir.sequence'].next_by_code('res.company') 
        return '%s%s'% (parish_id.code_v2, sequence)

    def _format_amount(self, amount):
        return utils.format_currency(float(amount or 0))

    #------------Métodos default para campos -
    @api.depends("channel_ids")
    def quanty_channels(self):
        for record in self:
            record.channel_qty = len(record.channel_ids)

    def _compute_default_token(self):
        for record in self:
            record.token = utils.default_hash()
    
    #------------Definición de columnas -------
    name = fields.Char(
        related=False,
        store=True
    )

    toll_description = fields.Text(
        string='Toll Description',
        help='Indicate the Administrative Description of the toll'
    )

    channel_ids = fields.One2many(
        comodel_name='vta.channel',
        inverse_name='company_id',
        string='Vehicle Toll Admin Channel',
    )   

    channel_qty = fields.Integer(
        string="Number of Channels",
        compute=quanty_channels,
    )

    latitude = fields.Char( 
        string='Latitude',
        help='Indicate the territorial latitude of the toll.'
    )

    longitude = fields.Char(
        string='Longitude',
        help='Indicate the territorial length of the toll.'
    )

    internet_connectivity = fields.Boolean(
        string='Internet Connectivity',
        help='Boolean to check if there is internet connection or no.'
    )

    # automatic_payment = fields.Boolean(
    #     string='Automatic Payment',
    #     help='If this is checked, you are making available automatic payments.'
    # )

    # manual_payment = fields.Boolean(
    #     string='Manual Payment',
    #     help='If this is checked, you are making available manual payments.'
    # )

    detector_ids = fields.One2many(
        comodel_name='vta.detector',
        inverse_name='company_id',
        help='Detectors asociateds with this Toll/Company'
    )

    prefix = fields.Char(
        string='Toll Prefix' ,
        help="Prefix to register an identification code.",
        readonly=False,
    )
    
    architecture_type = fields.Selection([
        ('simple', 'Simple'),
        ('shared', 'Shared'),
        ('mixed', 'Mixed'),
    ],  string='Detection Architecture Type' 
    )

    external_company_id = fields.Integer(
        string="Company External ID",
        help="External ID to identify the company"
    )
            
    token = fields.Char(
        string='Token',
        compute=_compute_default_token,
        store=True,
        readonly=True,
        force_save=True,
        required=True,
    )

    active_from = fields.Date(string='Active from')
    
    # _sql_constraints = [
    #     ('name_uniq', 'check(1=1)', 'The company name must be unique !')
    # ]
    slogan = fields.Char('slogan')
    #-------------- Constrains ----------
    # Restriccion para que los datos territoriales sean unicos
    @api.constrains('longitude', 'latitude')
    def constrains_unique_territorial_data(self):
        if len(self.search([('latitude', '=', self.latitude), ('longitude', '=', self.longitude)])) > 1:
            raise UserError(_('The territorial data entered already exists!'))


