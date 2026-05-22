# -*- coding: utf-8 -*-
from . import models
from . import controllers
from . import wizards
from . import reports

def _auto_install(cr, registry):
    env = api.Environment(cr, SUPERUSER_ID, {})
    module_list = ['vehicle_toll_admin', 'bi_pos_currency', 'show_dual_currency', 'base_synchro']
    module_ids = env['ir.module.module'].search([('name', 'in', module_list), ('state', '=', 'to install')])
    if module_ids:
        module_ids.sudo().button_install()