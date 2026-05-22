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

class ReportTrafficIncomeWizard(models.TransientModel):
    _name = "vta.report.detailed.traffic.wizard"
    _inherit = 'vta.base.report.wizard'
    _description = "Reporte de Transito Detallado"

    by_date = fields.Boolean(default=True)
    date_from = fields.Date(string='From')
    date_to = fields.Date(string='To')
    
    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------

    def print_report(self):
        # TODO: Separar el xls del pdf
        return self.print_report_xls()

    def print_report_xls(self):
        # company = self.env['res.company']
        company_name = self.env.company.name.split('-')[0]

        products = self.env['product.template'].search([
            ('pos_categ_id', '=', self.env.ref('vehicle_toll_admin.vta_pos_category_vehicle').id),
            ('available_in_pos', '=', True)
        ], order="list_price asc")

        channels = self.env['pos.config'].search([])
        turns = self.env['vta.team.turn'].search([('check_in', '!=', 0), ('check_out', '!=', 0)], order='id asc')

        output = BytesIO()

        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        
        bold_format = workbook.add_format({'bold': True})
        
        worksheet = workbook.add_worksheet(f"Detallado {company_name}")
        worksheet.set_default_row(25)

        worksheet.set_column("A:A", 20)
        worksheet.set_column("B:B", 30)
        worksheet.set_column("C:C", 10)
        worksheet.set_column("D:D", 30)
        worksheet.set_column("E:E", 15)

        headers = ['Fecha', 'Peaje', 'Canal', 'Categoría', 'Monto Bs']
        for col_num, data in enumerate(headers):
            worksheet.write(0, col_num, data, bold_format)

        row_index = 1
        
        worksheet.set_default_row(18)
        amount_total = 0
        for date_key, grp in utils.get_session_by_turns(self, turns, self.date_from, self.date_to, True).items():
            sessions = self.env['pos.session']
            for turn in grp['turns']:
                sessions += turn['sessions']
            
            day_amount_total = 0

            for channel in channels:
                channel_sessions = sessions.filtered(lambda s: s.config_id.id == channel.id)
                channel_advances = channel_sessions.mapped('advance_ids')
                channel_orders = channel_advances.mapped('order_ids')

                for product in products:
                    lines = channel_orders.mapped('lines').filtered(lambda l: l.product_id.id == product.id)
                    amount = 0
                    for line in lines:
                        amount += line.qty * line.price_unit

                    day_amount_total += amount
                    amount_total += amount

                    worksheet.write(row_index, 0, date_key)
                    worksheet.write(row_index, 1, company_name)
                    worksheet.write(row_index, 2, channel.name)
                    worksheet.write(row_index, 3, product.display_name)
                    worksheet.write_number(row_index, 4, amount)

                    row_index += 1

            worksheet.write_number(row_index - 1, 5, day_amount_total)

        total_format = workbook.add_format({'top': 2, 'bold': True, 'align': 'right'})
        worksheet.write(row_index, 0, '', total_format)
        worksheet.write(row_index, 1, '', total_format)
        worksheet.write(row_index, 2, '', total_format)
        worksheet.write(row_index, 3, '', total_format)
        worksheet.write_number(row_index, 4, amount_total, total_format)
        
        workbook.close()
        if not amount_total:
            self.validated_data(False)
        output.seek(0)
        xlsx_data = output.getvalue()
        output.close()

        attachment = self.env['ir.attachment'].create({
            'name': f'Reporte Detallado {company_name}.xlsx',
            'type': 'binary',
            'datas': base64.b64encode(xlsx_data).decode('utf-8'),
            'res_model': self._name,
            'res_id': self.id,
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        })

        download_url = f'/web/content/{attachment.id}?download=true'

        return {
            'type': 'ir.actions.act_url',
            'url': download_url,
            'target': 'download',
        }