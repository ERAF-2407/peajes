# -*- coding:utf-8 -*-
# modulos importados de python
import logging, tqdm

# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.addons.vehicle_toll_admin.scripts import utils
from odoo.addons.vehicle_toll_admin.wizards.base_synchro_wizard import BaseSynchro

_logger = logging.getLogger(__name__)

class Wallet(models.Model):
    _name = "vta.wallet"
    _description = "Model for wallet users management."
    
    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------    
    @api.model
    def create(self, values):
        if not values.get('token'):
            values['token'] = utils.default_hash()
        return super(Wallet, self).create(values)
       
    #-------------- Onchanges ---------------- 

    #-------------- Actions -----------
    def action_view_movements(self):
        action = self.env.ref('vehicle_toll_admin.vta_wallet_movement_act_window').read()[0]
        action.update({ 
            'type': 'ir.actions.act_window',
            'res_model': 'vta.wallet.movement',
            'view_mode': 'tree',
            'target': 'current',
            'domain': [('wallet_id', '=', self.id)],
            'view_id': self.env.ref('vehicle_toll_admin.vta_wallet_movement_tree_view').id,
        })
        return action

    def action_cron_sync(self):
        '''
            Cron para actualizacion de las billeteras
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
            self.env.ref('vehicle_toll_admin.synchro_object_wallet'),
            self.env.ref('vehicle_toll_admin.synchro_object_wallet_recharge'),
            self.env.ref('vehicle_toll_admin.synchro_object_wallet_movements_d'),
            self.env.ref('vehicle_toll_admin.synchro_object_wallet_movements_u'),
            self.env.ref('vehicle_toll_admin.synchro_object_users'),
        ]
        synchro._action_sync([('id', 'in', [a.id for a in sync_actions])])
        
        if synchro.downloaded_data:
            updateds = []
            tqdm_iter = tqdm.tqdm(synchro.downloaded_data['vta.wallet']['records'])
            for record in tqdm_iter:
                wallet = self.env['vta.wallet'].search([('token', '=', record['token'])])
                tqdm_iter.set_description('Updating vta.wallet(%s,)' % str(wallet.id) )
                new_balance = record['balance'] - wallet.pivot_balance
                wallet.write({
                    'balance': new_balance,
                    'pivot_balance': 0.00
                })
                updateds.append({
                    'token': record['token'], 
                    'balance': new_balance 
                })
            if updateds:
                synchro.rpc().get('vta.wallet').update_remote_wallets(updateds)

        dt = fields.Datetime.now()
        for action in sync_actions:
            action.write({
                'synchronize_date': dt,
            })

    @api.model
    def update_remote_wallets(self, wallet_list):
        '''
            Actualizar billetera remota (en el proceso en este punto) esta en la billetera remota
            @param {list} wallet_list
            @return {bool}
        '''
        if not self.env['res.config.settings'].remote_mode():
            # No ejecutable en entorno remoto
            return False

        tqdm_iter = tqdm.tqdm(wallet_list)
        for row in tqdm_iter:
            wallet = self.search([('token', '=', row['token'])])
            tqdm_iter.set_description('Updating vta.wallet(%s,)' % str(wallet.id) )
            if wallet:
                wallet.write({'pivot_balance': 0.00, 'balance': row['balance']})
        return True        

    #-------------- Metodos auxiliares Varios ---------
    
    #-------------- Métodos default para campos ----------
    def _compute_name(self):
        for record in self:
            record.name = '{} ({})'.format(record.user_id.display_name, str(record.balance))

    @api.depends('movement_ids')
    def _compute_movements(self):
        for record in self:
            record.movement_count = len(record.movement_ids)

    @api.depends('movement_ids', 'balance')
    def _compute_balances(self):
        '''
            Realiza compute de los balances basandose en los montos de recarga en borrador para el diferido
            y el balance total como el diferido + el balance
        '''
        WalletRecharge = self.env['vta.wallet.recharge']
        for record in self:
            deferred = sum( WalletRecharge.search([('state', '=', 'draft'), ('wallet_id', '=', record.id)]).mapped('amount') )
            record.deferred_balance = deferred
            record.total_balance = deferred + record.balance

    def _default_currency_id(self):
        return self.env['res.currency'].search([('name', '=', 'VEF')]).id
    
    def _compute_default_token(self):
        for record in self:
            record.token = utils.default_hash()
    
    #-------------- Definición de columnas ----------
    name = fields.Char(
        string='Name',
        compute=_compute_name
    )

    user_id = fields.Many2one(
        comodel_name='res.users',
        string='User',
        required=True,
        default=lambda self: self.env.user.id,
        help='External user afiliated to this wallet.'
    )

    balance = fields.Float(
        string='Balance',
        default=0.00,
        digits=(20, 2),
        required=True,
        help='Real balance amount usable by the user.'
    )

    deferred_balance = fields.Float(
        string='Deferred',
        default=0.00,
        digits=(20, 2),
        compute=_compute_balances,
        # required=True,
        help='Balance that not has been confirmeds.'
    )

    total_balance = fields.Float(
        string='Total',
        default=0.00,
        digits=(20, 2),
        compute=_compute_balances,
        # required=True
        help='Total Balance of the user.'
    )

    pivot_balance = fields.Float(
        string='Local Consume',
        default=0.00,
        digits=(20, 2),
    )

    vehicle_ids = fields.One2many(
        comodel_name='vta.vehicle',
        inverse_name='wallet_id',
        string='Afiliated Vehicles',
        help='Vehicles afiliated to this wallet.'
    )

    movement_ids = fields.One2many(
        comodel_name='vta.wallet.movement',
        inverse_name='wallet_id',
        string='Movements',
    )

    movement_count = fields.Integer(
        compute=_compute_movements,
    )

    currency_id = fields.Many2one(
        comodel_name='res.currency',
        default=_default_currency_id,
        required=True,
        readonly=True,
        store=True,
        force_save=True,
        help='Currency of wallet',
    )

    symbol = fields.Char(related='currency_id.symbol')
                
    token = fields.Char(
        string='Token',
        compute=_compute_default_token,
        store=True,
        readonly=True,
        force_save=True,
        required=True,
    )
    
    #-------------- Constrains --------------
    # TODO: unique wallet by user