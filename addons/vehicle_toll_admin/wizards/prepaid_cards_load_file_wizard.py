# -*- coding: utf-8 -*-
import base64
import logging
import csv 
from io import StringIO
from datetime import datetime
from odoo import fields, models, api, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

class LoadFileToPrepaidCards(models.TransientModel):
    _name = "vta.prepaid.cards.load.file"
    _description = "Load file to prepaid cards"

    file = fields.Binary(string="Archivo", required=True)
    file_name = fields.Char(string="Nombre del Archivo")

    def action_load_file(self):
        self.ensure_one()
        self.file_name = self.file_name or "archivo.csv"
        
        if not self.file:
            raise UserError(_("Debe cargar un archivo."))
        
        try:
            file_content = base64.b64decode(self.file)
            file_content_str = file_content.decode("utf-8")
            csv_reader = csv.reader(StringIO(file_content_str))
            headers = next(csv_reader)

            data_list = []
            self.env.cr.execute("""
                SELECT reference, amount, date
                FROM vta_wallet_prepaid_recharge
                WHERE state = 'draft'
            """)
            query_results = self.env.cr.fetchall()
            db_data = {ref: (amt, date) for ref, amt, date in query_results}

            for row in csv_reader:
                if len(row) < 3:
                    raise UserError(_("Fila inválida: debe contener referencia, monto y fecha. Fila: %s") % row)
                
                try:
                    referencia = row[0]
                    monto = float(row[1])
                    fecha_str = row[2]
                    
                    try:
                        fecha_dt = datetime.strptime(fecha_str, '%d/%m/%Y')  
                        fecha_archivo = fecha_dt.strftime('%Y-%m-%d') 
                        fecha_archivo = fields.Date.from_string(fecha_archivo)
                    except ValueError:
                        fecha_archivo = fields.Date.from_string(fecha_str)
                    
                    data_list.append((referencia, monto, fecha_archivo))
                except ValueError as ve:
                    raise UserError(_("Formato incorrecto en fila: %s. Error: %s") % (row, str(ve)))

            confirmed_cases = []
            failed_cases = []
            reference_failed = []
            amount_failed = []
            date_failed = []
            
            for referencia, monto, fecha_archivo in data_list:
                if referencia in db_data:
                    monto_db, fecha_db = db_data[referencia]
                    errors = []
                    
                    if monto != monto_db:
                        amount_failed.append(referencia)
                    
                    if fecha_archivo != fecha_db:
                        date_failed.append(referencia)
                    
                    if not amount_failed and not date_failed:
                        confirmed_cases.append(referencia)
                else:
                    reference_failed.append(referencia)
            
            # Construcción de mensajes de error
            if reference_failed:
                failed_cases.append(_("Referencias no encontradas: %s") % ", ".join(reference_failed))
            if amount_failed:
                failed_cases.append(_("Montos incorrectos: %s") % ", ".join(amount_failed))
            if date_failed:
                failed_cases.append(_("Fechas incorrectas: %s") % ", ".join(date_failed))
        
            if confirmed_cases:
                self.env['vta.wallet.prepaid.recharge'].search([
                    ('reference', 'in', confirmed_cases),
                    ('state', '=', 'draft')
                ]).action_confirm()
            
            message = ""
            if confirmed_cases:
                message += _("Recargas confirmadas (%d): %s<br/>") % (
                    len(confirmed_cases), ", ".join(confirmed_cases))
            
            if failed_cases:
                message += _("Recargas fallidas:<br/>%s<br/>") % "<br/>".join(failed_cases)
            
            if confirmed_cases or failed_cases:
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _("Resultado del proceso"),
                        'message': message,
                        'sticky': True,
                        'type': 'success' if confirmed_cases and not failed_cases else 'warning',
                    }
                }
            else:
                raise UserError(_("No se procesó ningún registro."))
                
        except Exception as e:
            _logger.error("Error al cargar archivo: %s", str(e))
            raise UserError(_("Error al procesar el archivo: %s") % str(e))