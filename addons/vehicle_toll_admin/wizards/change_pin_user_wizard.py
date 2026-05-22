 # -*- coding:utf-8 -*-
# modulos importados de python

# modulos importados de odoo
from odoo import fields, models, api, _
from odoo.exceptions import UserError

class ChangeUserPinWizard(models.TransientModel):
    _inherit = 'change.password.wizard'
    _name = 'vta.change.user.pin.wizard'
    _description = 'Change User Pin Wizard'

    #-------------- Fields_view_get ----------

    #-------------- default_get ----------

    #-------------- name_get ----------

    #-------------- name_search ----------

    #-------------- CRUD ----------
    def change_pin(self):
        for user in self.user_ids:
            employee = self.env['hr.employee'].search([('user_id', '=', user.user_id.id)])
            # if not employee:
            #     collector_group = self.env.ref('vehicle_toll_admin.vta_group_collector')
            #     raise UserError(_('The selected user (%s) not have employee associated!, only the %s user have employees profiles.' % (user.user_id.login, collector_group.name)) )
            employee.write({'pin': user.pin})

    #-------------- Onchanges ----------------
    
    #-------------- Actions -----------
    
    #-------------- Metodos auxiliares Varios ---------
    
    #-------------- Métodos default para campos ----------
    
    #-------------- Definición de columnas ----------
    user_ids = fields.One2many('vta.change.user.pin.pivot.wizard', 'wizard_id')

    #-------------- Constrains -------------


class ChangePasswordUser(models.TransientModel):
    """ A model to configure users in the change password wizard. """
    _inherit = 'change.password.user'

    def change_password_button(self):
        Users = self.env['res.users']
        for line in self:
            Users._check_password_validity(line.new_passwd)
        return super().change_password_button()


class ChangeUserPinWizardPivot(models.TransientModel):
    _inherit = 'change.password.user'
    _name = 'vta.change.user.pin.pivot.wizard'
    _description = 'Change User Pin Pivot Wizard'

    wizard_id = fields.Many2one('vta.change.user.pin.wizard', string='Wizard', required=True, ondelete='cascade')
    pin = fields.Integer(string='New Pin')