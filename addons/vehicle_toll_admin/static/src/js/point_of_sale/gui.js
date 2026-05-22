odoo.define('vehicle_toll_admin.gui', function (require) {
    "use strict";

    var gui = require('point_of_sale.gui');

    gui.Gui.include({
        _close: function() {
            this.chrome.loading_show();
            this.chrome.loading_message(_t('Closing ...'));
        
            this.pos.push_order().then(function(){
                window.location = "/web";
            });
        }
    });
});