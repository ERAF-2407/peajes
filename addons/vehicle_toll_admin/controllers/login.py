# -*- coding: utf-8 -*-
# python
import logging
from datetime import datetime

# odoo
from odoo import http
from odoo.http import request
from odoo.addons.web.controllers.main import Home

URL_VALIDATION_VIEW = '/validation/view'

_logger = logging.getLogger(__name__)


class HomeVta(Home):

    @http.route()
    def web_login(self, redirect=None,*args, **kw):
        response = super(HomeVta, self).web_login(*args, **kw)
        user = request.env['res.users'].browse(request.uid)
        if not redirect and request.params['login_success']:
            user = request.env['res.users'].browse(request.uid)
            if not user.is_validated and user.is_driver():
                redirect = URL_VALIDATION_VIEW
            else:
                redirect = '/web'
            
            max_dued_days = request.env['ir.config_parameter'].sudo().get_param('vehicle_toll_admin.password_expiration_days')
            max_dued_time = (60 * 60 * 24) * int(max_dued_days)
            timestamp = datetime.timestamp(datetime.now())
            timestamp_last_update = datetime.timestamp(user.password_last_update)

            if timestamp - timestamp_last_update >= max_dued_time:
                user.update({'password_is_dued': True})

            return http.redirect_with_hash(redirect)
        return response


    @http.route("/validation/view", website=True, crsf=False, methods=["GET"], type="http")
    def return_validation_view(self):
        return request.render("vehicle_toll_admin.login_layout_vta17", {
            'user':request.env['res.users'].browse(request.uid)
        })

    @http.route('/send/validation/token', type='json', auth='user', website=True)
    def _send_email(self):
        uid = request.uid
        user_obj = request.env['res.users'].browse(uid)
        user_obj.sudo()._send_validation_token(uid)
        return True

    @http.route('/validate/token', auth='user', website=True, type='json')
    def validate_token_email(self,token, **post):
        cr, uid, context = request.cr, request.uid, request.context
        user = request.env['res.users'].browse(uid)
        if user.validation_token == token:
            user.sudo()._update_to_real_groups()
            return '/web'
        return False
