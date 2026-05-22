 # -*- coding:utf-8 -*-
# modulos importados de python
import logging, base64
import xlsxwriter
from datetime import date, datetime
from dateutil.relativedelta import relativedelta
from collections import defaultdict
from io import BytesIO
from base64 import encodebytes

# modulos importados de odoo
from odoo import fields, models, api, tools, _
from datetime import datetime, time, timedelta
from odoo.addons.vehicle_toll_admin.scripts import utils
_logger = logging.getLogger(__name__)

class ReportDepositWizard(models.TransientModel):
    _name = "vta.report.deposit.wizard"
    _inherit = 'vta.base.report.wizard'
    _description = "Reporte de Deposito"

    by_date = fields.Boolean(default=True)
    date_from = fields.Date(string='From')
    date_to = fields.Date(string='To')

    def print_report(self):
        valited = False
        def generate_data_denominations(lines):
            denomination_ids = self.env['pos.denomination'].search([])
            data = {}
            for denomination in denomination_ids:
                data[str(denomination.name)] = 0
            for line in lines:
                if not line.denomination_id:
                    continue
                data[str(line.denomination_id.name)] += line.amount_total
            data['denominations'] = denomination_ids.mapped('name')
            return data
        turns = self.env['vta.team.turn'].search([('check_in', '!=', 0), ('check_out', '!=', 0)], order='id asc')
        dates_all = []
        lines_ids = []
        for date_key, grp in utils.get_session_by_turns(self, turns, self.date_from, self.date_to, True).items():
            for turn in grp['turns']:
                dates_group = {'amount_total_day': 0, 'label': date_key, 'turn': None, 'deposit': 0, 'user': None}
                sessions = turn['sessions']
                advance_ids = sessions.mapped('advance_ids')
                lines_ids.extend(advance_ids.mapped('denomination_line_ids'))
                dates_group['amount_total_day'] += sum(advance_ids.mapped('amount_subtotal'))
                dates_group['turn'] = turn['turn'].name
                user = sessions.mapped('responsible_user_id')
                dates_group['user'] = user.partner_id.name
                if dates_group['amount_total_day']:
                    valited = True
                dates_all.append(dates_group)
        data_denominations = generate_data_denominations(lines_ids)
        now = fields.Datetime.now()
        if not valited:
            self.validated_data(valited)
        data = {
            'data': dates_all,
            'start_date': self.date_from,
            'denominations': data_denominations,
            'today': now.strftime('%d-%m-%Y'),
            'hours': now.strftime('%I:%M') + ' ' + ( 'AM' if now.hour < 12 else 'PM' ),
            'filtered': (self.date_from, self.date_to),
            'state_name': self.env.company.state_id.name,
        }
        report = self.env.ref('vehicle_toll_admin.action_report_deposit')
        return report.report_action(self, data=data)