odoo.define('vehicle_toll_admin.ValidationView', function(require){
    'use strict';
    const core = require('web.core'),
        utils = require('web.utils'),
        ajax = require('web.ajax'),
        publicWidget = require('web.public.widget'),
        animation = require('website.content.snippets.animation'),
        qweb = core.qweb;
   
    animation.registry.ValidationView = publicWidget.Widget.extend({
        selector: '#oe_validation_form',
        events: {
			'click #send_email': 'sendEmail',
			'click #validate_button': 'ValidateToken',
            'change #token': '_updateToken'
        },
        start:function () {
            console.log(this._rpc);
            this.token = this.$el.find('#token')?.val()
            return this._super.apply(this, arguments);

        },
        sendEmail:function(params) {
            params.preventDefault()
            let button = $(params.target)
            button.prop('disabled', true)
            button.removeClass('btn-primary').addClass('btn-danger');
            setTimeout(() => {
                button.prop('disabled', false)
                button.removeClass('btn-danger').addClass('btn-primary');
            }, 30000);
            this._rpc({
                route:'/send/validation/token',
                params:{}
            })
        },
        ValidateToken:function(params) {
            params.preventDefault()
            this._rpc({
                route:'/validate/token',
                params:{
                    'token':this.token
                }
            }).then((result) => {
                if (result){
                    window.location.replace(result)
                }
                else{
                    toastr.error(_t('Invalid Token'))
                }
            }).catch((err) => {
                console.log(err)
                toastr.error(err)
            });
        },
        _updateToken:function(params) {
            this.token = $(params.target).val()
        },

    
    })
    
})