 # -*- coding:utf-8 -*-
# modulos importados de python

# modulos importados de odoo
from odoo import fields, models, api, _
from odoo.exceptions import UserError

class ReportPaymentCategoryWizard(models.TransientModel):
    _name = "vta.base.report.wizard"
    _description = "Wizard to report of categorized payments"
    
    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------
    def print_report(self):
        '''
            Heredar y reescribir
        '''
        return

    def validated_data(self, record):
        if not record:
            raise UserError("No se encontro registros para mostrar")
        return True
    #-------------- Onchanges ----------------
    @api.onchange('date_from', 'date_to')
    def _onchange_dates(self):
        '''
            Evaluar las fechas indicadas al momento de realizar campos sobre estas,
            la fecha "hasta" no debe ser inferior a la fecha "desde".
            @return {mixed} : dict si se cumple la validacion
        '''
        if self.date_from and self.date_to:
            if self.date_to < self.date_from:
                self.date_to = False
                return {
                    'source': [],
                    'warning': {
                        'title': _('Invalid dates'),
                        'message': _('Date to not be less than date from.'),
                    }
                }

    #-------------- Actions -----------
    
    #-------------- Metodos auxiliares Varios ---------
    
    #-------------- Métodos default para campos ----------
    
    #-------------- Definición de columnas ----------
    by_company = fields.Boolean(string='Filter Companies', default=False)
    company_ids = fields.Many2many('res.company')
    by_date = fields.Boolean(string='Filter by dates', default=False)
    date_from = fields.Datetime(string='From')
    date_to = fields.Datetime(string='To')

    #-------------- Constrains -------------