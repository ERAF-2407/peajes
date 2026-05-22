 # -*- coding:utf-8 -*-
# modulos importados de python
from datetime import date, datetime
from dateutil.relativedelta import relativedelta
import logging
from collections import defaultdict
import time
import xlsxwriter
import base64


# modulos importados de odoo
from odoo import fields, models, api, tools, _
from datetime import datetime, timedelta
from odoo.addons.vehicle_toll_admin.scripts import utils
from io import BytesIO

_logger = logging.getLogger(__name__)

class ReportTrafficIncomeWizard(models.TransientModel):
    _name = "vta.report.traffic.income.wizard"
    _inherit = 'vta.base.report.wizard'
    _description = "Reporte de Trafico Vehicular e Ingresos Brutos"

    by_date = fields.Boolean(default=True)
    date_from = fields.Date(string='From')
    date_to = fields.Date(string='To')
    check_xls = fields.Boolean(string="Exportar en formato xls", default=False)
    
    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------
    def print_report(self):     
        if self.check_xls:
            return self._generate_xls_report()
        s = time.time()

        products = self.env['product.template'].search([
            ('pos_categ_id', '=', self.env.ref('vehicle_toll_admin.vta_pos_category_vehicle').id),
            ('available_in_pos', '=', True)
        ], order="list_price asc")

        s = time.time()
        valited = False
        products_groups = {}
        for product in products:
            products_groups[str(product.id)] = {
                'product': product.display_name,
                'qty': 0,
                'total_amount': 0,
            }

        # products_groups['exonerated'] = {
        #     'product': 'Exonerados',
        #     'qty': 0,
        #     'total_amount': 0.00
        # }

        date_start = datetime.combine(self.date_from, datetime.min.time()).strftime('%Y-%m-%d')
        date_end = datetime.combine(self.date_to, datetime.max.time()).strftime('%Y-%m-%d')

        # Lineas por categoria de vehiculo.
        self._cr.execute(f"""
            SELECT
            line.product_id product_id,
            COUNT(line.id) qty,
            SUM(line.price_unit) total_amount
            FROM pos_order ord
            JOIN pos_order_line line ON line.order_id = ord.id
            WHERE ord.date_session >= '{date_start}' AND ord.date_session <= '{date_end}' AND line.price_unit > 0 AND ord.id IN (
                SELECT pos_order_id FROM pos_payment WHERE amount > 0
            )
            GROUP BY product_id
        """)
        
        for row in self._cr.dictfetchall():
            products_groups[str(row['product_id'])].update({
                'qty': row['qty'],
                'total_amount': row['total_amount'],
            })

        payment_method_exonerated = self.env.ref('vehicle_toll_admin.vta_exonerated_payment_method')
        payment_method_prepaid = self.env.ref('vehicle_toll_admin.vta_wallet_prepaid_method')

        self._cr.execute(f"""
            SELECT
            COUNT(line.id) qty
            FROM pos_order ord
            JOIN pos_order_line line ON line.order_id = ord.id
            WHERE ord.date_session >= '{date_start}' AND ord.date_session <= '{date_end}' and ord.id in (
                select pos_order_id from pos_payment where amount_exonerated > 0 and payment_method_id = {payment_method_exonerated.id}
            )
        """)

        result = self._cr.dictfetchone()

        products_groups['exonerated'] = {
            'product': 'Exonerados',
            'qty': result['qty'],
            'total_amount': 0.00,
        }
        
        # self._cr.execute(f"""
        #     SELECT
        #     COUNT(line.id) qty, SUM(ord.amount_prepaid) amount
        #     FROM pos_order ord
        #     JOIN pos_order_line line ON line.order_id = ord.id
        #     WHERE ord.date_session >= '{date_start}' AND ord.date_session <= '{date_end}' and ord.id in (
        #         select pos_order_id from pos_payment where amount_prepaid > 0 and payment_method_id = {payment_method_prepaid.id}
        #     )
        # """)

        # result = self._cr.dictfetchone()

        # products_groups['prepaid'] = {
        #     'product': 'Prepagados',
        #     'qty': result['qty'],
        #     'total_amount': result['amount'],
        # }        
        
        # Lineas totales por fecha
        date_zero = self.date_from
        dates_group = {}
        while date_zero <= self.date_to:
            date_key = date_zero.strftime('%d/%m/%Y')
            dates_group[date_key] = {'amount_loaded': 0, 'dif': 0, 'amount_total': 0, 'amount_total_day': 0, 'label': date_key}
            date_zero += relativedelta(days=1)

        self._cr.execute(f"""
            SELECT
            pa.date_session date_key,
            SUM(pa.amount_cash) + SUM(pa.amount_bank) amount_total,
            SUM(pa.amount_subtotal) + SUM(pa.banks_amount) amount_loaded,
            (SUM(pa.amount_subtotal) + SUM(pa.banks_amount)) - (SUM(pa.amount_cash) + SUM(pa.amount_bank)) dif
            FROM pos_advance pa
            WHERE pa.date_session >= '{date_start}' AND pa.date_session <= '{date_end}'
            GROUP BY pa.date_session
            ORDER BY pa.date_session ASC
        """)

        for row in self._cr.dictfetchall():
            date_key = datetime.combine(row['date_key'], datetime.min.time()).strftime('%d/%m/%Y')
            dates_group[date_key] = {
                'label': date_key,
                'amount_total': row['amount_total'],
                'amount_loaded': row['amount_loaded'],
                'dif': row['dif'],
            }
            if row['amount_total']:
                valited = True

        now = fields.Datetime.now()
        
        turn = self.env['vta.team.turn'].search([('check_in', '!=', 0), ('check_out', '!=', 0)], order='id asc', limit=1)
        open_turn = utils.float_to_time(turn.check_in, '12')
        if not valited:
            self.validated_data(valited)
        data = {
            'categories': products_groups,
            'dates': dates_group,
            'today': now.strftime('%d-%m-%Y'),
            'hours': now.strftime('%I:%M') + ' ' + ( 'AM' if now.hour < 12 else 'PM' ),
            'filtered': (self.date_from, self.date_to),
            'open_turn': open_turn,
        }
        report = self.env.ref('vehicle_toll_admin.traffic_income_report')
        return report.report_action(self, data=data)

    def _generate_xls_report(self):

        date_start = datetime.combine(self.date_from, datetime.min.time()).strftime('%Y-%m-%d')
        date_end = datetime.combine(self.date_to, datetime.max.time()).strftime('%Y-%m-%d')
        peaje_name = self.env.company.name.split('-')[0].strip().upper()

        output = BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})

        # === Formatos ===
        fmt = {
            'bold': workbook.add_format({'bold': True, 'font_name': 'Times New Roman', 'font_size': 12}),
            'header_bg': workbook.add_format({'bold': True, 'font_name': 'Times New Roman', 'font_size': 12, 'bg_color': '#D9D9D9', 'align': 'center'}),
            'row_bg': workbook.add_format({'bold': True, 'font_name': 'Times New Roman', 'font_size': 12, 'bg_color': '#C7C5C5'}),
            'total_right': workbook.add_format({'bold': False, 'font_name': 'Times New Roman', 'align': 'right', 'num_format': '#,##0.00'}),
            'int_right': workbook.add_format({'bold': False, 'font_name': 'Times New Roman', 'align': 'right', 'num_format': '#,##0'}),
            'int_total': workbook.add_format({'bold': True, 'font_name': 'Times New Roman', 'align': 'right', 'bg_color': '#C7C5C5', 'num_format': '#,##0'}),
            'float_total': workbook.add_format({'bold': True, 'font_name': 'Times New Roman', 'align': 'right', 'bg_color': '#C7C5C5', 'num_format': '#,##0.00'}),
            'bold_left': workbook.add_format({'bold': True, 'font_name': 'Times New Roman', 'font_size': 12}),
        }

        worksheet = workbook.add_worksheet(f"Detallado {peaje_name}")

        col_widths = {"A:A": 20, "B:B": 35, "C:C": 30, "D:D": 22, "E:E": 40, "F:F": 28, "G:G": 28}
        for col, width in col_widths.items():
            worksheet.set_column(col, width)

        vehicle_category = self.env.ref('vehicle_toll_admin.vta_pos_category_vehicle')
        product_variants = self.env['product.product'].search([
            ('product_tmpl_id.pos_categ_id', '=', vehicle_category.id),
            ('product_tmpl_id.available_in_pos', '=', True)
        ], order="list_price asc, name asc, id asc")

        products_groups = {
            str(p.id): {'product': p.display_name, 'qty': 0, 'total_amount': 0.0}
            for p in product_variants
        }

        self._cr.execute("""
            SELECT product_id, COUNT(id) AS qty, SUM(price_unit) AS total_amount
            FROM pos_order_line
            WHERE order_id IN (
                SELECT ord.id
                FROM pos_order ord
                WHERE ord.date_session >= %s AND ord.date_session <= %s
                AND ord.id IN (SELECT pos_order_id FROM pos_payment WHERE amount > 0)
            ) AND price_unit > 0
            GROUP BY product_id
        """, (date_start, date_end))

        for row in self._cr.dictfetchall():
            key = str(row['product_id'])
            if key in products_groups:
                products_groups[key].update({
                    'qty': row['qty'],
                    'total_amount': row['total_amount'] or 0.0
                })

        # === Exonerados ===
        exonerated_method = self.env.ref('vehicle_toll_admin.vta_exonerated_payment_method')
        self._cr.execute("""
            SELECT COUNT(line.id) AS qty
            FROM pos_order_line line
            WHERE line.order_id IN (
                SELECT ord.id
                FROM pos_order ord
                WHERE ord.date_session >= %s AND ord.date_session <= %s
                AND ord.id IN (
                    SELECT pos_order_id
                    FROM pos_payment
                    WHERE amount_exonerated > 0 AND payment_method_id = %s
                )
            )
        """, (date_start, date_end, exonerated_method.id))

        exonerated_qty = self._cr.fetchone()[0] or 0
        products_groups['exonerated'] = {
            'product': 'Exonerados',
            'qty': exonerated_qty,
            'total_amount': 0.0
        }

        # === Prepagados ===
        prepaid_method = self.env.ref('vehicle_toll_admin.vta_wallet_prepaid_method')
        self._cr.execute("""
            SELECT SUM(ord.amount_prepaid) AS amount
            FROM pos_order ord
            WHERE ord.date_session >= %s AND ord.date_session <= %s
            AND ord.id IN (
                SELECT pos_order_id
                FROM pos_payment
                WHERE amount_prepaid > 0 AND payment_method_id = %s
            )
        """, (date_start, date_end, prepaid_method.id))

        tarjetas_prepagadas = float(self._cr.fetchone()[0] or 0.0)
        total_qty = sum(p['qty'] for p in products_groups.values())
        total_amount = sum(p['total_amount'] for p in products_groups.values())

        self._cr.execute("""
            select
            sum(banks_amount) pdv,
            sum(amount_subtotal) efectivo,
            sum(banks_amount) + sum(amount_subtotal) amount_total
            from pos_advance
            where date_session >= %s and date_session <= %s;
        """, (date_start, date_end))

        payment_row = self._cr.fetchone()
        efectivo = float(payment_row[0]) if payment_row else 0.0
        pdv = float(payment_row[1]) if payment_row else 0.0

        total_sin_prepagado = efectivo + pdv
        total_con_prepagado = total_sin_prepagado + tarjetas_prepagadas

        current_date = self.date_from
        date_structure = {}
        while current_date <= self.date_to:
            date_key = current_date.strftime('%d/%m/%Y')
            date_structure[date_key] = {'amount_total_treasury': 0}
            current_date += relativedelta(days=1)

        self._cr.execute("""
            SELECT date_session, SUM(amount_subtotal) + SUM(banks_amount) AS amount_loaded
            FROM pos_advance
            WHERE date_session >= %s AND date_session <= %s
            GROUP BY date_session
            ORDER BY date_session
        """, (date_start, date_end))

        total_loaded = 0.0
        for row in self._cr.fetchall():
            date_key = row[0].strftime('%d/%m/%Y')
            amount = float(row[1] or 0)
            if date_key in date_structure:
                date_structure[date_key]['amount_total_treasury'] = amount
                total_loaded += amount

        # ===  Excel ===
        period_text = self._format_period_label(self.date_from, self.date_to)
        audit_year = self._format_audit_title_year(self.date_from, self.date_to)

        worksheet.write(0, 0, period_text, fmt['bold'])
        worksheet.merge_range(1, 0, 1, 1, 'Gobernacion de Guarico', fmt['header_bg'])
        worksheet.merge_range(2, 0, 2, 1, f'RESUMEN GENERAL DE AUDITORIA DEL PERIODO {audit_year}', fmt['header_bg'])

        worksheet.write(4, 0, 'FECHA', fmt['row_bg'])
        worksheet.write(4, 1, peaje_name, fmt['row_bg'])

        row_index = 5
        current_date = self.date_from
        while current_date <= self.date_to:
            date_str = current_date.strftime('%d/%m/%Y')
            worksheet.write(row_index, 0, date_str, fmt['total_right'])
            worksheet.write(row_index, 1, date_structure[date_str]['amount_total_treasury'], fmt['total_right'])
            current_date += relativedelta(days=1)
            row_index += 1

        worksheet.write(row_index, 0, '', fmt['float_total'])
        worksheet.write(row_index, 1, total_loaded, fmt['float_total'])
        row_index += 3

        worksheet.write(row_index, 0, "Categoria", fmt['header_bg'])
        worksheet.write(row_index, 1, "Transito Vehicular", fmt['header_bg'])
        worksheet.write(row_index, 2, "Ingresos Brutos por Categoria", fmt['header_bg'])
        row_index += 1

        for variant in product_variants:
            data = products_groups[str(variant.id)]
            worksheet.write(row_index, 0, data['product'], fmt['total_right'])
            worksheet.write(row_index, 1, data['qty'], fmt['int_right'])
            worksheet.write(row_index, 2, data['total_amount'], fmt['total_right'])
            row_index += 1

        ex_data = products_groups['exonerated']
        worksheet.write(row_index, 0, ex_data['product'], fmt['total_right'])
        worksheet.write(row_index, 1, ex_data['qty'], fmt['int_right'])
        worksheet.write(row_index, 2, ex_data['total_amount'], fmt['total_right'])
        row_index += 1

        worksheet.write(row_index, 0, "Totales", fmt['float_total'])
        worksheet.write(row_index, 1, total_qty, fmt['int_total'])
        worksheet.write(row_index, 2, total_amount, fmt['float_total'])
        row_index += 3

        worksheet.write(row_index, 0, "Método de Pago", fmt['header_bg'])
        worksheet.write(row_index, 1, "Monto", fmt['header_bg'])
        row_index += 1

        payment_data = [
            ("Efectivo", efectivo, fmt['bold_left']),
            ("PDV", pdv, fmt['bold_left']),
            ("Total Sin Prepagado", total_sin_prepagado, fmt['header_bg']),
            ("Tarjetas Prepagadas", tarjetas_prepagadas, fmt['bold_left']),
            ("Total con Prepagado", total_con_prepagado, fmt['header_bg']),
        ]

        for concept, amount, cell_fmt in payment_data:
            worksheet.write(row_index, 0, concept, cell_fmt)
            style = fmt['total_right']
            if concept in ['Total Sin Prepagado', 'Total con Prepagado']:
                style = fmt['float_total']
            worksheet.write(row_index, 1, amount, style)
            row_index += 1

        # === Cierre y descarga ===
        workbook.close()
        output.seek(0)
        xlsx_data = output.getvalue()
        output.close()

        attachment = self.env['ir.attachment'].create({
            'name': f'Reporte Detallado {peaje_name}.xlsx',
            'type': 'binary',
            'datas': base64.b64encode(xlsx_data).decode('utf-8'),
            'res_model': self._name,
            'res_id': self.id,
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{attachment.id}?download=true',
            'target': 'download',
        }


    def _format_period_label(self, date_from, date_to):
        meses = [
            'enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio',
            'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'
        ]
        
        def mes(d):
            return meses[d.month - 1] if 1 <= d.month <= 12 else d.strftime('%B').lower()
        if date_from.replace(day=1) == date_to.replace(day=1):
            return f'Periodo: {mes(date_from).capitalize()} {date_from.year}'
        return f'Desde: {date_from.day} de {mes(date_from)} hasta {date_to.day} de {mes(date_to)} {date_to.year}'

    def _format_audit_title_year(self, date_from, date_to):
        return str(date_from.year) if date_from.year == date_to.year else f"{date_from.year} - {date_to.year}"


    #-------------- Onchanges ----------------

    #-------------- Actions -----------
    
    #-------------- Metodos auxiliares Varios ---------
    
    #-------------- Métodos default para campos ----------
    
    #-------------- Definición de columnas ----------

    #-------------- Constrains -------------
