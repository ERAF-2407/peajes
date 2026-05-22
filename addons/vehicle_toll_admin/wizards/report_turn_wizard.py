import logging
import json
from datetime import datetime
from dateutil.relativedelta import relativedelta

from odoo import models, fields, _, api
from odoo.exceptions import UserError
from datetime import datetime, time, timedelta
from odoo.addons.vehicle_toll_admin.scripts import utils

_logger = logging.getLogger(__name__)


class TurnReportWizard(models.TransientModel):
    _name = 'vta.turn.report.wizard'
    _inherit = 'vta.base.report.wizard'
    _description = 'Asistente de Reporte por Turnos'

    by_date = fields.Boolean(default=True)
    date_from = fields.Date(string="Dia")
    turn_ids = fields.Many2many('vta.team.turn', string="Turnos")
    detailed = fields.Boolean(default=False, string="Detallado")

    def print_report(self):
        if self.detailed:
            return self.print_report_detailed()
        return self.print_report_summary()

    def print_report_summary(self):
        pages = []

        day_group = list(utils.get_session_by_turns(self, self.turn_ids, self.date_from, None, True).values())[0]

        for data in day_group['turns']:
            turn = data['turn']
            rows = []

            sessions = data['sessions']

            orders = sessions.order_ids
            cash_total = 0
            cash_total_loaded = 0
            bank_total = 0
            bank_total_loaded = 0
            cashier_total_turn = 0

            cashiers = list(set(orders.mapped('employee_id')))
            sorted(cashiers, key=lambda c: c.name)

            for cashier in cashiers:
                cashier_orders = orders.filtered(lambda o: o.employee_id.id == cashier.id)
                #  and o.amount_total != 0
                advances = cashier_orders.mapped('pos_advance_id')

                cash = sum(advances.mapped('amount_cash'))
                cash_loaded = sum(advances.mapped('amount_subtotal'))
                bank = sum(advances.mapped('amount_bank'))
                bank_loaded = sum(advances.mapped('banks_amount'))
                cashier_turn = sum(cashier_orders.mapped('amount_total'))

                # avances con multiples cajeros 
                # (FIX ERROR administrativo)
                for advance in advances:
                    advance_orders = advance.order_ids
                    if advance_orders:
                        orders_to_exclude = advance_orders.filtered(lambda o: o.employee_id.id != cashier.id)
                        payments = orders_to_exclude.payment_ids

                        payment_cash = payments.filtered(lambda p: p.payment_method_id.is_cash_count)
                        payment_bank = (payments - payment_cash).filtered(lambda p: p.payment_method_id.name == 'Banco')
                        
                        cash_to_exclude = sum(payment_cash.mapped('amount'))
                        bank_to_exclude = sum(payment_bank.mapped('amount'))

                        cash -= cash_to_exclude
                        cash_loaded -= cash_to_exclude
                        bank -= bank_to_exclude
                        bank_loaded -= bank_to_exclude

                        diff_cash = sum(advance.mapped('difference_amount'))
                        diff_bank = sum(advance.mapped('difference_amount_bank'))

                        impliends_cahiers = list(set(advance.order_ids.mapped('employee_id.name')))
                        
                        cash_loaded -= diff_cash
                        bank_loaded -= diff_bank

                        cash_loaded += (diff_cash / len(impliends_cahiers))
                        bank_loaded += (diff_bank / len(impliends_cahiers))

                rows.append({
                    'cashier': cashier.name,
                    'cashier_turn': cashier_turn,
                    'cash': cash,
                    'cash_loaded': cash_loaded,
                    'cash_dif': cash_loaded - cash,
                    'cash_percent': 0,
                    'bank': bank,
                    'bank_loaded': bank_loaded,
                    'bank_dif':  bank_loaded - bank,
                    'bank_percent': 0,
                })

                cash_total += cash
                cash_total_loaded += cash_loaded
                bank_total += bank
                bank_total_loaded += bank_loaded
                cashier_total_turn += cashier_turn

            if not rows:
                continue

            page = {
                'turn': turn.name,
                'rows': rows,
                'cash_total': cash_total,
                'cash_loaded_total': cash_total_loaded,
                'cash_dif_total': cash_total_loaded - cash_total,
                'cash_percent_total': 0,
                'bank_total': bank_total,
                'bank_loaded_total': bank_total_loaded,
                'bank_dif_total': bank_total_loaded - bank_total,
                'bank_percent_total': 0,
                'cashier_total_turn': cashier_total_turn
            }

            pages.append(page)

        if not pages:
            self.validated_data(False)
        document = {
            'start_date': self.date_from,
            'generated_by': f'{self.env.user.name} {self.env.user.last_name or ""}',
            'state_name': self.env.company.state_id.name,
            'pages': pages,
        }   

        report = self.env.ref('vehicle_toll_admin.action_report_by_turn')
        return report.report_action(self, data=document)              
    
    def print_report_detailed(self):
        pages = []
        denominations = self.env['pos.denomination'].search([])
        denominations_defs = {}
        valited = False
        for denomination in denominations:
            denominations_defs[denomination.id] = denomination.name
            
        day_group = list(utils.get_session_by_turns(self, self.turn_ids, self.date_from, None, False).values())[0]

        for data in day_group['turns']:
            turn = data['turn']
            rows = []
            sessions = data['sessions']
            orders = sessions.mapped('order_ids')
            
            total_cash = 0
            total_bank = 0
            denominations_totals = {}
            for denomination in denominations:
                denominations_totals[denomination.id] = 0

            cashiers = list(set(orders.mapped('employee_id')))
            sorted(cashiers, key=lambda c: c.name)            

            for cashier in cashiers:
                total_cashier_cash = 0
                total_cashier_bank = 0
                total_cashier_denominations = {}
                for denomination in denominations:
                    total_cashier_denominations[denomination.id] = 0

                cashier_orders = orders.filtered(lambda o: o.employee_id.id == cashier.id)
                advances = cashier_orders.mapped('pos_advance_id')
                for advance in advances:                    
                    row = {
                        'cashier': '', 
                        'advance': advance.correlative,
                        'cash': advance.amount_subtotal,
                        'bank': advance.banks_amount,
                        'total': advance.amount_subtotal + advance.banks_amount,
                        'denominations': []
                    }

                    i = 0
                    for id, name in denominations_defs.items():
                        current_line = advance.denomination_line_ids.filtered(lambda l: l.denomination_id.id == id)
                        row['denominations'].append( current_line.qty )
                        denominations_totals[current_line.denomination_id.id] += current_line.qty
                        total_cashier_denominations[current_line.denomination_id.id] += current_line.qty
                    
                    rows.append(row)

                    total_cash += row['cash']
                    total_bank += row['bank']

                    total_cashier_cash += row['cash']
                    total_cashier_bank += row['bank']

                rows.append({
                    'cashier': '',
                    'advance': '',
                    'cash': total_cashier_cash,
                    'bank': total_cashier_bank,
                    'total': total_cashier_cash + total_cashier_bank,
                    'denominations': list(total_cashier_denominations.values()),
                })

                rows.append({
                    'cashier': cashier.name,
                    'advance': '',
                    'cash': 0,
                    'bank': 0,
                    'total': 0,
                    'denominations': []
                })

            page = {
                'turn': turn.name,
                'rows': rows,
                'totals': {
                    'cash': total_cash,
                    'bank': total_bank,
                    'denominations': denominations_totals,
                    'total': total_bank + total_cash,
                }
            }
            if page['totals']['total']:
                valited = True
            pages.append(page)

        if not valited:
            self.validated_data(valited)
        document = {
            'start_date': self.date_from,
            'generated_by': f'{self.env.user.name} {self.env.user.last_name or ""}',
            'state_name': self.env.company.state_id.name,
            'pages': pages,
            'denominations': denominations_defs
        } 
        report = self.env.ref('vehicle_toll_admin.action_report_by_turn_detailed')
        return report.report_action(self, data=document)           