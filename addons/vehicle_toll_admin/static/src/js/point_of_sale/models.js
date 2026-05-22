odoo.define('vehicle_toll_admin.pos_models', function (require) {
    "use strict";

    
    var core = require('web.core');
    var utils = require('web.utils');
    var models = require('point_of_sale.models');
    var gui = require('point_of_sale.gui');
    var models = require('point_of_sale.models');
    var core = require('web.core');
    var utils = require('web.utils');
    var QWeb = core.qweb;
    var _t = core._t;
    var round_pr = utils.round_precision;

    var PosModel_super = models.PosModel.prototype
    var Orderline_super = models.Orderline.prototype

    var array_models = PosModel_super.models;
    $(array_models).each(function(i, data){
        if(data.model == 'pos.payment.method'){
            data.fields.push('method_type')
        }
    });

    PosModel_super.models = array_models;
        models.Orderline = models.Orderline.extend({
        initialize: function(attr, options) {
            Orderline_super.initialize.call(this, attr, options);            
            this.set_discount(0);
        },
        set_discount: function(discount) {
            var disc_new = 0;            
            Orderline_super.set_discount.call(this, disc_new);
        },

        init_from_JSON: function(json) {
            Orderline_super.init_from_JSON.call(this, json);            
            this.set_discount(0);
        }
    });

    models.PosModel = models.PosModel.extend({
        _save_to_server: function(orders, options){
            if(utils.get_cookie('readed_barcode') != "null" && orders.length){
                orders[orders.length - 1].data.barcode = utils.get_cookie('readed_barcode');
            }
            var defs = PosModel_super._save_to_server.apply(this, arguments);
            utils.set_cookie('readed_barcode', null);
            return defs;
        }
    });


    var Paymentline_super =  models.Paymentline.prototype;
    models.Paymentline = models.Paymentline.extend({
        export_as_JSON: function(){
            var result =  Paymentline_super.export_as_JSON.apply(this)
            result.method_type = this.payment_method.method_type;
            return result;
        }
    });

});