# # -*- coding:utf-8 -*-
# # modulos importados de python
# from datetime import date, datetime
# from dateutil.relativedelta import relativedelta
# import logging
# from collections import defaultdict

# # modulos importados de odoo
# from odoo import fields, models, api, tools, _
# from datetime import datetime, time, timedelta
# from odoo.addons.vehicle_toll_admin.scripts import utils

# _logger = logging.getLogger(__name__)

# class ConsolidatedPaymentMethodWizard(models.TransientModel):
#     _name = "vta.consolidated.payment.method.wizard"
#     _inherit = 'vta.base.report.wizard'
#     _description = "Consolidado por metodo de pago"


#     date_from = fields.Date(string='From')
#     date_to = fields.Date(string='To')

#     def print_report(self):

#         turns = self.env['vta.team.turn'].search([('check_in', '!=', 0), ('check_out', '!=', 0)], order='id asc')

#         dates_all = []
#         methods = self.env['pos.payment.method'].search([]).mapped('name')
#         for date_key, grp in utils.get_session_by_turns(self, turns, self.date_from, self.date_to).items():
#             for method in methods:
#                 dates_group = {'amount_total_day': 0, 'label': date_key, 'method': method, 'vehicles': 0, 'company':self.env.company.partner_id.name, 'state': self.env.company.state_id.name}
#                 for turn in grp['turns']:
#                     sessions = turn['sessions']
#                     totalization = sessions.mapped('totalization_ids').filtered(lambda tota: tota.name == method and tota.amount and not tota.search([('id', '!=', tota.id), ('session_id', '=', tota.session_id.id), ('payment_method_id', '=', tota.payment_method_id.id),('id', '<', tota.id)]))
#                     amount_total = sum(totalization.mapped('amount'))
#                     vehicles = len(totalization.mapped('payment_ids'))
#                     dates_group['amount_total_day'] += amount_total
#                     dates_group['vehicles'] += vehicles
            
#                 dates_all.append(dates_group)

#         now = fields.Datetime.now()

#         data = {
#             'dates': dates_all,
#             'today': now.strftime('%d-%m-%Y'),
#             'hours': now.strftime('%I:%M') + ' ' + ( 'AM' if now.hour < 12 else 'PM' ),
#             'filtered': (self.date_from, self.date_to),
#         }
#         report = self.env.ref('vehicle_toll_admin.consolidated_payment_method_report')
#         return report.report_action(self, data=data)


# -*- coding:utf-8 -*-
# modulos importados de python
from datetime import date, datetime
from dateutil.relativedelta import relativedelta
import logging, tqdm
from collections import defaultdict

# modulos importados de odoo
from odoo import fields, models, api, tools, _
from datetime import datetime, time, timedelta
from odoo.addons.vehicle_toll_admin.scripts import utils

_logger = logging.getLogger(__name__)

class ConsolidatedPaymentMethodWizard(models.TransientModel):
    _name = "vta.consolidated.payment.method.wizard"
    _inherit = 'vta.base.report.wizard'
    _description = "Consolidado por metodo de pago"


    date_from = fields.Date(string='From')
    date_to = fields.Date(string='To')

    def print_report(self):

        turns = self.env['vta.team.turn'].search([('check_in', '!=', 0), ('check_out', '!=', 0)], order='id asc')

        # dates_all = []
        # methods = self.env['pos.payment.method'].search([]).mapped('name')
        # for date_key, grp in utils.get_session_by_turns(self, turns, self.date_from, self.date_to).items():
        #     for method in methods:
        #         dates_group = {'amount_total_day': 0, 'label': date_key, 'method': method, 'vehicles': 0, 'company':self.env.company.partner_id.name, 'state': self.env.company.state_id.name}
        #         for turn in grp['turns']:
        #             sessions = turn['sessions']
        #             totalization = sessions.mapped('totalization_ids').filtered(lambda tota: tota.name == method and tota.amount and not tota.search([('id', '!=', tota.id), ('session_id', '=', tota.session_id.id), ('payment_method_id', '=', tota.payment_method_id.id),('id', '<', tota.id)]))
        #             amount_total = sum(totalization.mapped('amount'))
        #             vehicles = len(totalization.mapped('payment_ids'))
        #             dates_group['amount_total_day'] += amount_total
        #             dates_group['vehicles'] += vehicles
            
        #         dates_all.append(dates_group)

        # now = fields.Datetime.now()

        # data = {
        #     'dates': dates_all,
        #     'today': now.strftime('%d-%m-%Y'),
        #     'hours': now.strftime('%I:%M') + ' ' + ( 'AM' if now.hour < 12 else 'PM' ),
        #     'filtered': (self.date_from, self.date_to),
        # }
        # report = self.env.ref('vehicle_toll_admin.consolidated_payment_method_report')
        # return report.report_action(self, data=data)


        methods = self.env['pos.payment.method'].search([])
        methods_dict = []
        for method in methods:
            methods_dict.append({'id': method.id, 'name': method.name})

        methods_dict.append({'id': 0, 'name': 'Mixto'})

        method_cash = methods.filtered(lambda m: m.is_cash_count)
        method_bank = methods.filtered(lambda m: m.name == 'Banco')
        
        state = self.env.company.state_id.name
        company = self.env.company.partner_id.name

        method_totals = {}
        for method in methods_dict:
            method_totals[str(method['id'])] = {'method': method['name'], 'amount': 0, 'vehicles': 0}

        dates_all = []

        for date_key, grp in tqdm.tqdm(utils.get_session_by_turns(self, turns, self.date_from, self.date_to).items()):
            row = {}
            for method in methods_dict:
                row[str(method['id'])] = {
                    'label': date_key,
                    'state': state,
                    'company': company,
                    'method': method['name'],
                    'amount_total_day': 0,
                    'vehicles': 0,
                }

            sessions = grp['sessions']
            advances = sessions.mapped('advance_ids')

            date_amount_cash = sum(advances.mapped('amount_subtotal'))
            date_amount_bank = sum(advances.mapped('banks_amount'))

            method_totals[str(method_cash.id)]['amount'] += date_amount_cash
            method_totals[str(method_bank.id)]['amount'] += date_amount_bank
            row[str(method_cash.id)]['amount_total_day'] = date_amount_cash
            row[str(method_cash.id)]['vehicles'] = date_amount_cash

            for advance in advances:
                orders = advance.mapped('order_ids')
                for order in orders:
                    payment_key = None
                    payments = order.payment_ids

                    if not payments:
                        continue

                    order_methods = payments.mapped('payment_method_id')

                    if len(list(set(order_methods))) > 1:
                        payment_key = 0
                        for payment in payments:
                            method_totals[str(payment.payment_method_id.id)]['amount'] -= payment.amount
                            method_totals[str(payment.payment_method_id.id)]['vehicles'] -= sum(order.lines.mapped('qty'))
                    else:
                        m_cash = order_methods.filtered(lambda m: m.id == method_cash.id)
                        m_bank = order_methods.filtered(lambda m: m.id == method_bank.id)
                        if m_cash:
                            method_totals[str(m_cash.id)]['vehicles'] += sum(order.lines.mapped('qty'))
                            continue
                        elif m_bank:
                            method_totals[str(m_bank.id)]['vehicles'] += sum(order.lines.mapped('qty'))
                            continue

                        # if m_cash:
                        #     payment_key = m_cash.ids[0]
                        # elif m_bank:
                        #     payment_key = m_bank.ids[0]

                    if payment_key == None:
                        payment_key = payments.mapped('payment_method_id').ids[0]

                    payment_key = str(payment_key)
                    amount_paid = sum(payments.mapped('amount'))
                    
                    row[payment_key]['amount_total_day'] += amount_paid
                    row[payment_key]['vehicles'] += sum(order.lines.mapped('qty'))

                    method_totals[payment_key]['amount'] += amount_paid
                    method_totals[payment_key]['vehicles'] += sum(order.lines.mapped('qty'))

            dates_all.append(row)

        now = fields.Datetime.now()

        for k, v in method_totals.items():
            _logger.info([k, v])

        return

        data = {
            'dates': dates_all,
            'totals': method_totals,
            'today': now.strftime('%d-%m-%Y'),
            'hours': now.strftime('%I:%M') + ' ' + ( 'AM' if now.hour < 12 else 'PM' ),
            'filtered': (self.date_from, self.date_to),
        }
        report = self.env.ref('vehicle_toll_admin.consolidated_payment_method_report')
        return report.report_action(self, data=data)
                