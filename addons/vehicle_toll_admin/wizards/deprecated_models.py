 # -*- coding:utf-8 -*-
# modulos importados de python


# modulos importados de odoo
from odoo import fields, models, api, tools, _

from logging import warning


class TurnManagement(models.Model):
    _name = 'vta.turn.management.wizard'
    _description = "Asistente de Manejo y Cambio de Turnos (En desuso)"


class ChannelMovementsWizard(models.Model):
    _name = "vta.channel.movements.wizard"
    _inherit = 'vta.base.report.wizard'
    _description = "Asistente Reporte de movimientos (En desuso)"


class ReportPaymentMethodWizard(models.Model):
    _name = "vta.report.payment.method.wizard"
    _inherit = 'vta.base.report.wizard'
    _description = "Asistente por metodo de pago (En desuso)"


class ReportPaymentTurnWizard(models.Model):
    _name = "vta.report.payment.turn.wizard"
    _inherit = 'vta.base.report.wizard'
    _description = "Asistente de pagos por turnos (En desuso)"


class ChannelConfirmation(models.Model):
    _name = "vta.channel.confirmation.wizard"
    _description = "Channel Management"


class StockPickingType(models.Model):
    _inherit = "stock.picking.type"
    # fields
    company_id = fields.Many2one('res.company', ondelete='cascade')


class StockWareHouse(models.Model):
    _inherit = "stock.warehouse"
    
    # fields
    company_id = fields.Many2one('res.company', ondelete='cascade')


class StockRule(models.Model):
    _inherit = "stock.rule"

    # fields
    picking_type_id = fields.Many2one('stock.picking.type', ondelete='cascade')


class ReportVehicularFlowWizard(models.TransientModel):
    _name = 'vta.report.vehicular.flow.wizard'


class PosSessionReportWizard(models.TransientModel):
    _name = 'pos.session.report.wizard'
    _description = "Asiste de reporte por sesion (En desuso)"

class ReportPaymentCategoryWizard(models.TransientModel):
    _name = "vta.report.payment.category.wizard"
    _description = "Reporte por categoria de pago (En desuso)"