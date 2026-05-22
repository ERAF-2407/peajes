odoo.define('product_currency_req.models', function (require) {
"use strict";

var models = require('point_of_sale.models');
var core = require('web.core');
var screens = require('point_of_sale.screens');
var gui = require('point_of_sale.gui');

var _t = core._t;

models.load_fields('product.product',['select_currency','currency_id','currency_rate']);
var _superProduct = models.Product

models.Product = models.Product.extend({
    get_price: function(pricelist, quantity){
        var price = _superProduct.prototype.get_price.apply(this, arguments)
        if (this.select_currency == 'fora'){
            return (price / this.currency_rate).toFixed(2)
        }else{
            return price
        }
    }
});
});