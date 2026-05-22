from odoo import http
from odoo.http import request
from odoo.addons.portal.controllers.web import Home
from odoo.addons.vehicle_toll_admin import controllers

import logging

_logger = logging.getLogger(__name__)

class Home(Home):
    
    @http.route()
    def index(self, *args, **kw):
        super(Home, self).index(*args, **kw)
        if request.session.uid and not request.env.user.is_validated and request.env.user.is_driver():
            return http.redirect_with_hash(controllers.login.URL_VALIDATION_VIEW)

        return request.render('vehicle_toll_admin.vta_home_template', {
        	'active_session': request.session.uid,
        })
    
    @http.route("/privacy/policy", website=True, crsf=False, methods=["GET"], type="http" ,auth="public")
    def privacy_policy(self):
        if not request.env.user.is_validated and request.env.user.is_driver():
            return http.redirect_with_hash(controllers.login.URL_VALIDATION_VIEW)

        return request.render("vehicle_toll_admin.vta_privacy_policy", {'active_session': request.session.uid,})