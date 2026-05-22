# -*- coding:utf-8 -*-
# modulos importados de python

# modulos importados de odoo
from odoo import fields, models

class ChannelMovement(models.Model):
    _name = "vta.channel.movement"
    _description = "channel closure moves"

    #-------------- Definición de columnas ----------
    channel_id = fields.Many2one(
        comodel_name="vta.channel",
        help='Linked channel',
    )

    status = fields.Char(
        string='Status', 
        help='On saved movement status',
    )

    user_id = fields.Many2one(
        comodel_name="res.users",
        help='Linked user',
    )

    reason = fields.Selection(
        [],  # TODO: remover
        string='Reason',
        default='ext_request',
        help='Reason to the movement.',
    )
