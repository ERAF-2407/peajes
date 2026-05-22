import logging
import json
from datetime import datetime
from dateutil.relativedelta import relativedelta

from odoo import models, fields, _, api
from odoo.exceptions import UserError
from datetime import datetime, time, timedelta
from odoo.addons.vehicle_toll_admin.scripts import utils

_logger = logging.getLogger(__name__)


class ReportGeneralWizard(models.TransientModel):
    _name = "vta.report.general.wizard"
    _inherit = 'vta.base.report.wizard'
    _description = "report for general collection (all income)"
    
    
    
    def print_report(self):
        valited = False
        turns = self.env['vta.team.turn'].search([('check_in', '!=', 0), ('check_out', '!=', 0)], order='id asc')
        dates_group = {}
        for date_key, grp in utils.get_session_by_turns(self, turns, self.date_from, self.date_to, True).items():
            dates_group[date_key] = {'vehicles': 0, 'amount_total': 0,'label': date_key, 'company':self.env.company.partner_id.name, 'state': self.env.company.state_id.name,}

            for turn in grp['turns']:
                sessions = turn['sessions']
                advances = sessions.mapped('advance_ids')
                orders = advances.mapped('order_ids')

                amount_total = sum(advances.mapped('amount_cash')) + sum(advances.mapped('amount_bank'))
                qty_vehicles = sum(orders.mapped('lines').mapped('qty'))
                if amount_total:
                    valited = True
                dates_group[date_key]['amount_total'] += amount_total 
                dates_group[date_key]['vehicles'] += qty_vehicles            

        now = fields.Datetime.now()
        
        open_turn = utils.float_to_time(turns[0].check_in, '12')
        if not valited:
            self.validated_data(valited)
        data = {
            'dates': dates_group,
            'today': now.strftime('%d-%m-%Y'),
            'hours': now.strftime('%I:%M') + ' ' + ( 'AM' if now.hour < 12 else 'PM' ),
            'filtered': (self.date_from, self.date_to),
            'open_turn': open_turn,
            'state_name': self.env.company.state_id.name,
            
        }
        report = self.env.ref('vehicle_toll_admin.vta_report_general')
        return report.report_action(self, data=data)   
    
    by_date = fields.Boolean(default=True)
    date_from = fields.Date(string='From',required=True)
    date_to = fields.Date(string='To',required=True)
    
    