# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models
from odoo.osv import expression

 
class IrHttp(models.AbstractModel):
    _inherit = 'ir.http'

    # @classmethod
    def _get_translation_frontend_modules_domain(cls):
        domain = super(IrHttp, cls)._get_translation_frontend_modules_domain()
        return expression.OR([domain, [('name', '=', 'vehicle_toll_admin')]])
    
    def session_info(self):
        info = super().session_info()
        info.update({
            'knight_mode': self.env.user.knight_mode
        })
        return info
