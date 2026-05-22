# -*- coding:utf-8 -*-
# modulos importados de python
import logging
from datetime import datetime
from calendar import (monthrange)

# modulos importados de odoo
from odoo import fields, models, api, tools, _

_logger = logging.getLogger(__name__)


class PosOrderReportSql(models.Model):
    _name = "vta.pos.order.report.sql"
    _auto = False
    _order = "date_session asc"
    
    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------     
       
    #-------------- Onchanges ---------------- 

    #-------------- Actions -----------
    
    #-------------- Metodos auxiliares Varios ---------

    #-------------- Métodos default para campos ----------
    
    #-------------- Definición de columnas ----------
    date_session = fields.Date(string="Fecha")
    turn_id = fields.Many2one('vta.team.turn', string="Turno")
    pos_config_id = fields.Many2one('pos.config', string="Canal")
    product_name = fields.Char(string="Categoria")
    payment_method = fields.Char(string="Metodo de pago")
    amount = fields.Float(string="Ingreso Bs")
    cashier = fields.Char(string="Cajero")
    quantity = fields.Integer(string="Cant.")
    amount_exonerated = fields.Float(string="Exo. Bs")
    count_exonerate = fields.Integer(string="Cant. Exo")
    amount_prepaid = fields.Float(string="Pre. Bs")
    count_prepaid = fields.Integer(string="Cant. Prep.")
    count_total = fields.Integer('Total')
    
    #-------------- Constrains --------------
    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)

        self.env.cr.execute("""CREATE or REPLACE VIEW %s as (
            SELECT
                ord.id id,
                ord.date_session,
                ord.turn_id,
                sess.config_id pos_config_id,
                (tmp.default_code || ' - ' || tmp.display_name) product_name,
                ord.amount_total amount,
                ord.cashier,
                (CASE WHEN ord.amount_total > 0 THEN 1 ELSE 0 END) quantity,
                ord.amount_exonerated,
                (CASE WHEN ord.amount_exonerated > 0 THEN 1 ELSE 0 END) count_exonerate,
                ord.amount_prepaid,
                (CASE WHEN ord.amount_prepaid > 0 THEN 1 ELSE 0 END) count_prepaid,
                (CASE
                    WHEN ord.payment_method_selection = 'cash' THEN 'Efectivo'
                    WHEN ord.payment_method_selection = 'bank' THEN 'Banco'
                    WHEN ord.payment_method_selection = 'mixed' THEN 'Mixto'
                    WHEN ord.payment_method_selection = 'prepaid' THEN 'Prepagado'
                    WHEN ord.payment_method_selection = 'exonerate' THEN 'Exonerado'
                    WHEN ord.payment_method_selection = 'digital' THEN 'Billetera Digital'
                    ELSE '' END
                ) payment_method,
                1 count_total
            FROM pos_order ord
            JOIN pos_order_line line ON line.order_id = ord.id
            JOIN pos_session sess ON sess.id = ord.session_id
            JOIN product_product prod ON prod.id = line.product_id
            JOIN product_template tmp ON tmp.id = prod.product_tmpl_id
            GROUP BY ord.id, sess.config_id, line.product_id, tmp.default_code, tmp.display_name, prod.id
            ORDER BY prod.id ASC, ord.date_session ASC
        )""" % (self._table))


class WizardPeriodSelector(models.TransientModel):
    _name = 'vta.wizard.period.selector'

    go_today = fields.Boolean(string="Mostrar registros de hoy", default=True)
    year = fields.Selection(selection=lambda self: self._get_year_selection(), default=lambda self: str(fields.Date.today().year))
    month = fields.Selection([
        ('01', 'Enero'),
        ('02', 'Febrero'),
        ('03', 'Marzo'),
        ('04', 'Abril'),
        ('05', 'Mayo'),
        ('06', 'Junio'),
        ('07', 'Julio'),
        ('08', 'Agosto'),
        ('09', 'Septiembre'),
        ('10', 'Octubre'),
        ('11', 'Noviembre'),
        ('12', 'Diciembre'),
    ])

    def _get_year_selection(self):
        selection = []
        starting = 2025
        current_year = fields.Date.today().year
        while starting <= current_year:
            selection.append((str(starting), str(starting)))
            starting += 1
        return selection
    
    def action_go_to(self):
        domain = []
        date_label = ''
        if self.go_today:
            date_cal = datetime.combine(fields.Date.today(), datetime.min.time())
            domain.append(
                ('date_session', '=', date_cal.date())
            )
            date_label = f'del {date_cal.strftime("%Y-%m-%d")}'
        else:
            date_from = datetime.strptime(f'{self.year}-{self.month}-01', '%Y-%m-%d')
            date_to = date_from.replace(
                day=monthrange(int(self.year), int(self.month))[1]
            )
            date_label = f'desde el {date_from.strftime("%Y-%m-%d")} hasta el {date_to.strftime("%Y-%m-%d")}'

            domain.extend([
                ('date_session', '>=', date_from.date()),
                ('date_session', '<=', date_to.date()),
            ])

        logging.info(domain)
        
        action = self.env.ref('vehicle_toll_admin.vta_pos_order_report_sql_views').read()[0]
        action['name'] = _(f'Transito {date_label}')
        action['domain'] = domain
        # action['context'] = {
        #     'search_default_grp_date': 1,
        #     'search_default_group_by_payment_method': 1,
		# 	'search_default_current_month': 1,
        # }
        return action         

