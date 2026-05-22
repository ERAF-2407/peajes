odoo.define('vta.MessagingMenu', function (require) {
    "use strict";
    
    var MessagingMenu = require('mail.systray.MessagingMenu');
    var session = require('web.session');
    
    return MessagingMenu.include({
        /**
         * @override
         */
        start: function () {
            var self = this;
            session.user_has_group('vehicle.menu_Discussions').then(function(has_group){
                if(has_group){
                    return;
                }
                session.user_has_group('base.group_system').then(function(has_group){
                    if(!has_group){
                        self.$el.empty()
                    }
                });
            })
            self._super.apply(this, arguments);
        }
    });

});