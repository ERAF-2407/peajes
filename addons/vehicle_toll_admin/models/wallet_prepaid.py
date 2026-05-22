# -*- coding:utf-8 -*-
# modulos importados de python
import logging, tqdm
from datetime import date

# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.addons.vehicle_toll_admin.scripts import utils
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)


class WalletPrepaid(models.Model):
    _name = "vta.wallet.prepaid"
    _rec_name = "client"

    name = fields.Char(string='Name', compute='_compute_name')
    client = fields.Char(string='Client')
    identification = fields.Char(string='Identification')
    amount = fields.Float(string='Amount', default=0.00)
    pivot_balance = fields.Float(string='Local Consume', default=0.00, digits=(20, 2))
    card_ids = fields.One2many('vta.wallet.prepaid.card', 'wallet_prepaid_id', string='Tarjetas Asociadas')
    token = fields.Char(string='Token', compute='_compute_default_token', store=True, readonly=True, force_save=True)

    recharge_ids = fields.One2many(
        'vta.wallet.prepaid.recharge',  
        'wallet_prepaid_id',             
        string='Recargas'
    )
    
    movement_ids = fields.One2many(
        'vta.wallet.movement',          
        'wallet_prepaid_id',            
        string='Movimientos'
    )
    have_passes = fields.Boolean(string="Have passes ?", compute='_compute_have_passes')

    # defauls & compute
    def _compute_default_token(self):
        for wallet in self:
            wallet.token = utils.default_hash()
    
    @api.depends('client', 'amount')
    def _compute_name(self):
        for wallet in self:
            wallet.name = f"{wallet.client}({wallet.amount})"

    @api.depends('amount')
    def _compute_have_passes(self):
        min_amount = self.env.ref('vehicle_toll_admin.vta_product_light_vehicle').list_price
        for wallet in self:
            wallet.have_passes = min_amount <= wallet.amount

    # crud
    @api.model
    def create(self, values):
        if not values.get('token'):
            values['token'] = utils.default_hash()
        return super().create(values)

    # actions    
    def action_cron_sync(self):
        '''
            Cron para actualizacion de las billeteras prepagadas
        '''
        if self.env['res.config.settings'].remote_mode():
            # No ejecutable en entorno remoto
            return False
        
        context = {
            'not_apply_upload': True,
            'download_all_data': True,
        }

        synchro = self.env['base.synchro'].with_context(context).new()
        synchro.server_url = self.env.ref('vehicle_toll_admin.base_remote_synchro_server').id
        synchro.user_id = self.env.uid
        
        sync_actions = [
            self.env.ref('vehicle_toll_admin.synchro_object_wallet_prepaid'),
            self.env.ref('vehicle_toll_admin.synchro_object_wallet_prepaid_card_d'),
            self.env.ref('vehicle_toll_admin.synchro_object_wallet_prepaid_card_u'),
            # self.env.ref('vehicle_toll_admin.synchro_object_wallet_recharge'),
            self.env.ref('vehicle_toll_admin.synchro_object_wallet_movements_d'),
            self.env.ref('vehicle_toll_admin.synchro_object_wallet_movements_u'),   
        ]
        synchro._action_sync([('id', 'in', [a.id for a in sync_actions])])
        
        if synchro.downloaded_data:
            updateds = []
            tqdm_iter = tqdm.tqdm(synchro.downloaded_data['vta.wallet.prepaid']['records'])
            for record in tqdm_iter:
                wallet_prepaid = self.env['vta.wallet.prepaid'].search([('token', '=', record['token'])])
                tqdm_iter.set_description('Updating vta.wallet.prepaid(%s,)' % str(wallet_prepaid.id) )
                new_amount = record['amount'] - wallet_prepaid.pivot_balance
                wallet_prepaid.write({
                    'amount': new_amount,
                    'pivot_balance': 0.00,
                })
                updateds.append({
                    'token': record['token'], 
                    'amount': new_amount,
                })
            if updateds:
                synchro.rpc().get('vta.wallet.prepaid').update_remote_wallets_prepaid(updateds)

        dt = fields.Datetime.now()
        for action in sync_actions:
            action.write({
                'synchronize_date': dt,
            })

    @api.model
    def update_remote_wallets_prepaid(self, wallet_list):
        '''
            Actualizar billetera prepagada remota (en el proceso en este punto) esta en la billetera 
            prepagada remota
            @param {list} wallet_list
            @return {bool}
        '''
        if not self.env['res.config.settings'].remote_mode():
            # No ejecutable en entorno remoto
            return False

        tqdm_iter = tqdm.tqdm(wallet_list)
        for row in tqdm_iter:
            wallet_prepaid = self.search([('token', '=', row['token'])])
            tqdm_iter.set_description('Updating vta.wallet.prepaid(%s,)' % str(wallet_prepaid.id) )
            if wallet_prepaid:
                wallet_prepaid.write({'pivot_balance': 0.00, 'amount': row['amount']})
        return True
    
    @api.constrains('identification')
    def _check_unique_identification(self):
        for wallet in self:
            if wallet.identification:
                normalized_id = wallet.identification.strip().replace('-', '')
                duplicate = self.search([
                    ('id', '!=', wallet.id),
                    ('identification', '=', normalized_id)
                ])
                if duplicate:
                    raise ValidationError(f"La cédula ya se encuentra registrada en otra billetera.")