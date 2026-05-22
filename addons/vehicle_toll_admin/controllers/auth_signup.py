# from python

# from odoo
from odoo.http import request
from odoo.addons.auth_signup.controllers import main as auth

SIGN_UP_REQUEST_PARAMS = set(list(auth.SIGN_UP_REQUEST_PARAMS) + ['last_name'])

class AuthSignupHome(auth.AuthSignupHome):

    def _signup_with_values(self, token, values):
        values.update({k: v for k, v in request.params.items() if k == 'last_name'})
        return super(AuthSignupHome, self)._signup_with_values(token, values)