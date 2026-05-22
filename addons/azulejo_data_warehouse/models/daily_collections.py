# -*- coding:utf-8 -*-
# modulos importados de python
import logging
from datetime import date, datetime


# modulos importados de odoo
from odoo import fields, models, api, tools, _
from odoo.addons.azulejo_data_warehouse.scripts import utils


_logger = logging.getLogger(__name__)


class PosPaymentFollowUp(models.Model):
    _name = 'dc.dayly.collections'
    _description = 'Recoleccion Diaria por peajes'
    
    day = fields.Date(string="Dia")
    amount_cash = fields.Float(string="Monto Efectivo")
    amount_bank = fields.Float(string="Monto Banco")
    amount_total = fields.Float(string="Total")
    warehouse_toll_id = fields.Many2one('data.warehouse.toll', string="Peaje")
    state = fields.Char(related="warehouse_toll_id.state", store=True)
    token = fields.Char()
    amount_cash_treasury = fields.Float(string="Monto en efectivo por Tesoreria")
    amount_bank_treasury = fields.Float(string="Monto Banco por Tesoreria")
    amount_total_treasury = fields.Float(string="Monto Total por Tesoreria")
    
    @api.model
    def create(self, values):
        '''
            @override: Agregar token al momento de crear un nuevo registro.
        '''
        values['token'] = utils.default_hash(values['day'] + str(values['warehouse_toll_id']))
        return super(PosPaymentFollowUp, self).create(values)
    
    @api.model
    def process_daily_collections(self, toll_token, collections, collection_pm):
        result = {}
        
        warehouse_toll = self.env['data.warehouse.toll'].search([('token', '=', toll_token)])               
        
        for col in collections:
            record = self.search([('day','=', col['day']), ('warehouse_toll_id', '=',warehouse_toll.id )])
            if record:
                record.write({
                    'amount_cash': col['amount_cash'],
                    'amount_bank': col['amount_bank'],
                    'amount_total': col['amount_total'],
                    'amount_cash_treasury': col['amount_cash_treasury'],
                    'amount_bank_treasury': col['amount_bank_treasury'],
                    'amount_total_treasury': col['amount_total_treasury'],
                })
            else:
                col['warehouse_toll_id'] = warehouse_toll.id
                self.create(col)
        
        for col_pm in collection_pm:
            domain = [
                ('day','=', col_pm['day']), 
                ('warehouse_toll_id', '=',warehouse_toll.id ),
                ('payment_method_id.code', '=', col_pm['payment_method_id'])
            ]
            record = self.env['flow.payment.method'].search(domain)
            
            if record:
                record.write({
                    'qty': col_pm['qty'],
                    'amount': col_pm['amount'],
                    'amount_digital' : col_pm['amount_digital'],
                    'amount_prepaid' : col_pm['amount_prepaid'],
                    'amount_exonerated' : col_pm['amount_exonerated'],
                })
            else:
                payment_method_id = self.env['data.payment.method'].search([('code', '=', col_pm['payment_method_id'])])
                col_pm['payment_method_id'] = payment_method_id.id
                col_pm['warehouse_toll_id'] = warehouse_toll.id
                self.env['flow.payment.method'].create(col_pm)       
            
        return result
    
    @api.model
    def get_daily_collections(self,date_from, date_to):
        result = {}

        domain = [
            ('day', '>=', date_from),
            ('day', '<=', date_to),
        ]
        collections = self.search(domain)
        
        for col in collections:
            result.setdefault(col.warehouse_toll_id.token, {
                'name': col.warehouse_toll_id.name, 
                'lines': {}
            })
            
            date_formated = datetime.combine(col.day, datetime.min.time()).strftime('%d/%m/%Y')
            
            result[col.warehouse_toll_id.token]['lines'][date_formated] = {
                'day': date_formated,
                'amount_bank_treasury': col.amount_bank_treasury, 
                'amount_cash_treasury': col.amount_cash_treasury,
                'amount_total_treasury': col.amount_total_treasury,    
            }
        return result
    
    
    
        
        
    