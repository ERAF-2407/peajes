# -*- coding: utf-8 -*-

import uuid
import logging

from odoo import api, fields, models
from odoo.tools import config, ormcache, mute_logger

_logger = logging.getLogger(__name__)

class IrConfigParameter(models.Model):
    _inherit = 'ir.config_parameter'

    @api.model
    def set_param(self, key, value):
        if key == 'web.base.url' and not self.env.context.get('reset'):
            return False
        return super(IrConfigParameter, self).set_param(key, value)