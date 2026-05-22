# -*- coding:utf-8 -*-
# modulos importados de python
import logging, base64
import xlsxwriter
from datetime import date, datetime
from dateutil.relativedelta import relativedelta
from collections import defaultdict
from io import BytesIO
from base64 import encodebytes

import xlwt

# modulos importados de odoo
from odoo import fields, models, api, tools, _
from datetime import datetime, time, timedelta
from odoo.addons.vehicle_toll_admin.scripts import utils
_logger = logging.getLogger(__name__)

class ReportGlobalWizard(models.TransientModel):
    _name = "vta.report.global.wizard"
    _inherit = 'vta.base.report.wizard'
    _description = "Reporte de Global"

    by_date = fields.Boolean(default=True)
    date_from = fields.Date(string='From')
    date_to = fields.Date(string='To')

   
   
    def print_report(self):
        data = self.get_warehouse_report_details()
        return self.print_report_xls(data)
    
    
    
     
    def get_warehouse_report_details(self):
        data = {}
        synchro = self.env['base.synchro'].new()
        synchro.server_url = self.env.ref('vehicle_toll_admin.data_warehouse').id

        rpc = synchro.rpc().get('dc.dayly.collections')
        data = rpc.get_daily_collections(self.date_from, self.date_to)      
        return data
    
        

    def print_report_xls(self, collections):
        # company = self.env['res.company']
        
        company_name = self.env.company.name.split('-')[0]

        output = BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
    
        # Estilos de tipografia en cabeceras 
        bold_format = workbook.add_format({'bold': False})
        bold_format.set_font_name('Times New Roman')
        bold_format.set_bold()
        bold_format.set_font_size(12)
        
        # Estilos para pintar la celda
        # bg_celdas = bold_format.set_bg_color('#808080')
                                             
        bg_format = workbook.add_format({'bold': False})
        bg_format.set_font_name('Times New Roman')
        bg_format.set_bold()
        bg_format.set_font_size(12)
        bg_format.set_bg_color('#C7C5C5')
        
        # Estilos para numeros
        
        total_format = workbook.add_format({'bold': False})
        total_format.set_font_name('Times New Roman')
        total_format.set_align('right')
        total_format.set_num_format('#,##0.00')
        
        
        # total_format =  worksheet.set_row(0, 70)
        # total_format = worksheet.set_column('A:A', 30)
        
        # total de los peaje
        total_toll = workbook.add_format({'bold': False})
        total_toll.set_font_name('Times New Roman')
        total_toll.set_align('right')
        total_toll.set_bold()
        total_toll.set_bg_color('#C7C5C5')
        total_toll.set_num_format('#,##0.00')
        
                                             
        
        # Primera hoja de excel
        worksheet = workbook.add_worksheet(f"Detallado {company_name}")

        worksheet.set_default_row(25)

        worksheet.set_column("A:A", 50)
        worksheet.set_column("B:B", 20)
        worksheet.set_column("C:C", 20)
        worksheet.set_column("D:D", 20)
        worksheet.set_column("E:E", 20)
        worksheet.set_column("F:F", 20)
        worksheet.set_column("G:G", 20)
        worksheet.set_column("H:H", 30)
        
        
        worksheet.write(0,0,'Periodo: Mayo 2025',bold_format)
        worksheet.set_column('A:D', 20, bold_format)
        worksheet.write(0,3,'Gobernacion de Guarico',bold_format)
        worksheet.write(2,2,'RESUMEN GENERAL DE AUDITORIA DEL MES DE MAYO 2025',bold_format)
        
        
        headers = ['FECHA']
        rows = ['']
        for token, collection in collections.items():
            total_cash = 0
            total_bank = 0
            total = 0
            
            for key, line in collection['lines'].items():
                total_cash += line['amount_cash_treasury']
                total_bank += line['amount_bank_treasury']
                total += line['amount_total_treasury']
            
            collection['total_cash'] = total_cash
            collection['total_bank'] = total_bank
            collection['total'] = total
            headers.append(collection['name'])
            rows.append(collection)
                        
        headers.append('RECAUDACION TOTAL')
                    
        for col_num, header in enumerate(headers):
            worksheet.write(4, col_num, header, bg_format)

        row_index = 5
        
        worksheet.set_default_row(18) 
               
        # total_format = workbook.add_format({'bold': False, 'align': 'right'})
    
        date_from = datetime.combine(self.date_from, datetime.min.time())
        date_to = datetime.combine(self.date_to, datetime.max.time())
        
        
        while date_from <= date_to:
            col_amount_total = 0
            d = date_from.strftime('%d/%m/%Y')
            worksheet.write(row_index, 0, d, total_format)
            for col_index, toll in enumerate(rows[1:]):
                amount = toll['lines'].get(d, {}).get('amount_total_treasury', 0) 
                worksheet.write(row_index, col_index + 1, amount, total_format)
                col_amount_total += amount
            worksheet.write(row_index, len(rows), col_amount_total, total_format)
            
            date_from += relativedelta(days=1)
            row_index += 1 
        
        cash_total = 0
        bank_total = 0
        total_amount = 0
        
        worksheet.write(row_index, 0, '', total_toll)
        for col_index, toll in enumerate(rows[1:]):      
            # Pintar este total d engro          
            worksheet.write(row_index, col_index + 1, toll['total'], total_toll)
            total_amount += toll['total']
            cash_total += toll['total_cash']
            bank_total += toll['total_bank']
            
        worksheet.write(row_index, len(rows), total_amount, total_toll)
        
        row_index += 3
        
        #  2do CUADRO METODOS DE PAGO
        
        # Estilos de tipografia en cabeceras 
        bold_format_2_Ttable = workbook.add_format()
        bold_format_2_Ttable.set_font_name('Times New Roman')
        bold_format_2_Ttable.set_font_size(12)
        bold_format_2_Ttable.set_num_format('#,##0.00')
    
        
                
        # Escribir encabezados
        worksheet.write(row_index, 2, "Metodo de Pago", bold_format_2_Ttable)
        worksheet.write(row_index, 3, "Monto", bold_format_2_Ttable)
        
        report_data = [
            ("Efectivo", cash_total),
            ("Punto de Venta", bank_total),
            ("Transferencia", 0.00),
            ("Ventas Punto de Venta", 0.00),
            ("Ventas Transferencias", 0.00),
        ]
        
        
        total = 0
        # Escribir datos
        for concept, amount in report_data:
            worksheet.write(row_index, 2, concept, bold_format_2_Ttable)
            worksheet.write(row_index, 3, amount, bold_format_2_Ttable)
            total += amount
            row_index += 1
        
        worksheet.write(row_index, 2, "Total", total_toll)
        worksheet.write(row_index, 3, total, total_toll)
        
        row_index += 2
        
        
        # ------------------------------        
        worksheet.write(row_index, 0, "Efectivo", bold_format_2_Ttable)
        worksheet.write(row_index + 1, 0, "PDV", bold_format_2_Ttable)
        worksheet.write(row_index + 2, 0, "", total_toll)
        
      
        
        total = 0
        # Escribir datos
        for col_index, toll in enumerate(rows[1:]):
            amount_cash = toll['total_cash']
            amount_bank = toll['total_bank']
            amount_total = amount_cash + amount_bank
            worksheet.write(row_index, col_index + 1, amount_cash, bold_format_2_Ttable)
            worksheet.write(row_index + 1, col_index + 1, amount_bank, bold_format_2_Ttable)
            worksheet.write(row_index + 2, col_index + 1, amount_total, total_toll )

        
        worksheet.write(row_index, len(rows), cash_total, bold_format_2_Ttable)
        worksheet.write(row_index + 1, len(rows), bank_total, bold_format_2_Ttable)   
        worksheet.write(row_index + 2, len(rows), cash_total + bank_total, total_toll)

        
        row_index += 2
        
          
        text_format = workbook.add_format({'bold': False})
        text_format.set_font_name('Times New Roman')
        text_format.set_bold()
        text_format.set_font_size(12)
        text_format.set_bg_color('#EFF5C9')
        
        worksheet.write(row_index + 2, 0, "No incluye tarjetas prepagadas *", text_format)
        
        
    
        
        # --------------------------------------------------
        
        
        
        
        
        
        # TOTALES
        
     
       
        
        # ----------------------------------------------#
        #               CONSOLIDADO GENERAL             #
        # ----------------------------------------------#
        
        
        worksheet2 = workbook.add_worksheet(f"Consolidado General{company_name}")
        worksheet2.set_default_row(25)

        worksheet2.set_column("A:A", 15)
        worksheet2.set_column("B:B", 20)
        worksheet2.set_column("C:C", 20)
        worksheet2.set_column("D:D", 20)
        worksheet2.set_column("E:E", 20)
        
        
        # 3. Título del reporte
        title_report =  workbook.add_format()
        # title_report.merge_range('A3:E3')
        title_report.set_align('center')
        title_report.set_font_name('Times New Roman')
        title_report.set_bold()
        title_report.set_font_size(12)
        
        # Formato de celdas9
        cell_format = workbook.add_format()
        cell_format.set_align('center')
        cell_format.set_font_name('Times New Roman')
        cell_format.set_bold()
        cell_format.set_font_size(12)
        cell_format.set_bg_color('#C7C5C5')
        
        # Formato de monto total
        total_consolidado = workbook.add_format()
        total_consolidado.set_align('center')
        total_consolidado.set_font_name('Times New Roman')
        total_consolidado.set_bold()
        total_consolidado.set_font_size(12)
        total_consolidado.set_bg_color('#C7C5C5')
        total_consolidado.set_num_format('#,##0.00')
        total_consolidado.set_border('Continuous')
        
        row_index2 = 2
        
        worksheet2.write(row_index2, 2, 'CONSOLIDADO GENERAL', title_report)    
        worksheet2.write(row_index2, 2, 'MES DE MAAYO', title_report)
        
        row_index2 += 2
    
        headers2 = ['FECHA', 'ESTADO', 'PEAJE', 'VEHICULOS', 'INGRESOS BS.']
        rows = ['']
        
        # _logger.info(collection_pm)
        # _logger.info("MPPPPPPPPPPPPPPPPPPPPPPP")
        # for token, collection in collection_pm.items():
        #     day = ""
        #     name = 0
            
        #     for key, line in collection['lines'].items():
        #         day += line['day']
            
        #     collection['day'] = day
        #     headers2.append(collection['name'])
        #     rows.append(collection)
                        
        headers2.append('RECAUDACION TOTAL')
        
        
        
        for col_num, data in enumerate(headers2):
            worksheet2.write(row_index2, col_num, data, cell_format)

        
        row_index2 += 1
        
        worksheet2.set_default_row(18)
        amount_total = 0
        
        total_format = workbook.add_format()
        worksheet2.write(row_index2, 0, '', total_format)
        worksheet2.write(row_index2, 1, '', total_format)
        worksheet2.write(row_index2, 2, '', total_format)
        worksheet2.write(row_index2, 3, '', total_format)
        worksheet2.write_number(row_index2, 4, amount_total,total_format)
        
        # ------------------------------
        # CONSOLIDADO POR METODO DE PAGO
        # ------------------------------
        
        
        worksheet3 = workbook.add_worksheet(f"Consolidado por Metodo de Pago{company_name}")
        worksheet3.set_default_row(25)

        # Ajusta el ancho de la columna
        worksheet3.set_column("A:A", 15)
        worksheet3.set_column("B:B", 20)
        worksheet3.set_column("C:C", 20)
        worksheet3.set_column("D:D", 20)
        worksheet3.set_column("E:E", 20)
        worksheet3.set_column("F:F")
        
        

        headers = ['FECHA', 'ESTADO', 'PEAJE', 'VEHICULOS', 'INGRESOS BS.']
        for col_num, data in enumerate(headers):
            worksheet3.write(4, col_num, data, bold_format)

        row_index = 5
        
        worksheet3.set_default_row(18)
        amount_total = 0
        
        
        
        header_format = workbook.add_format({'bold': False, 'italic': True})
        worksheet3.write(0,0,'Periodo: Mayo 2025',header_format) 
        
        data1 = worksheet3.set_row(0, 2, header_format)
        data2 = worksheet3.set_column('A:D', 20, header_format)
        worksheet3.write(0,0,'Periodo: Mayo 2025',header_format) 
        
        
           
        worksheet3.write(0,2,'Gobernacion de Guarico',header_format) 
        worksheet3.write(3,2,'CONSOLIDADO POR METODO DE PAGO',header_format)
        
        # worksheet3.write()
        
        total_format = workbook.add_format({'top': 2, 'bold': True, 'align': 'right'})
        
        
        worksheet3.write(row_index, 0 , 'A4', total_format)
        worksheet3.write(row_index, 1, 'B4', total_format)
        worksheet3.write(row_index, 2, 'C4', total_format)
        worksheet3.write(row_index, 3, 'D4', total_format)
        worksheet3.write_number(row_index, 4, amount_total, total_format)
          
        
        workbook.close()
        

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