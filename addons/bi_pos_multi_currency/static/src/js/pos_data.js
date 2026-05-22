odoo.define('bi_pos_currency_rate.pos_data', function (require) {
"use strict";

var ajax = require('web.ajax');
var BarcodeParser = require('barcodes.BarcodeParser');
var PosDB = require('point_of_sale.DB');
var devices = require('point_of_sale.devices');
var concurrency = require('web.concurrency');
var core = require('web.core');
var field_utils = require('web.field_utils');
var rpc = require('web.rpc');
var session = require('web.session');
var time = require('web.time');
var utils = require('web.utils');
var models = require('point_of_sale.models');
var screens = require('point_of_sale.screens');
var popups = require('point_of_sale.popups');
var QWeb = core.qweb;
var _t = core._t;
var Mutex = concurrency.Mutex;
var round_di = utils.round_decimals;
var round_pr = utils.round_precision;

	models.load_models({
		model: 'res.currency',
		fields: ['name','symbol','position','rounding','rate','rate_in_company_currency'],
		domain: null, 
		loaded: function(self, poscurrency){
			self.poscurrency = poscurrency;
		},
	});

	models.load_models({
		model: 'pos.payment.method',
		fields: ['name', 'is_cash_count', 'use_payment_terminal','currency_id'],
		domain: function(self, tmp) {
            return [['id', 'in', tmp.payment_method_ids]];
        },
		loaded: function(self, payment_methods){
			self.payment_methods = payment_methods.sort(function(a,b){
                // prefer cash payment_method to be first in the list
                if (a.is_cash_count && !b.is_cash_count) {
                    return -1;
                } else if (!a.is_cash_count && b.is_cash_count) {
                    return 1;
                } else {
                    return a.id - b.id;
                }
            });
            self.payment_methods_by_id = {};
            _.each(self.payment_methods, function(payment_method) {
                self.payment_methods_by_id[payment_method.id] = payment_method;

                var PaymentInterface = self.electronic_payment_interfaces[payment_method.use_payment_terminal];
                if (PaymentInterface) {
                    payment_method.payment_terminal = new PaymentInterface(self, payment_method);
                }
            });
		},
	});


	var OrderSuper = models.Order;
	models.Order = models.Order.extend({
		init: function(parent,options){
			this._super(parent,options);
			this.currency_amount = this.currency_amount || "";
			this.currency_symbol = this.currency_symbol || "";
			this.currency_name = this.currency_name || "";
			this.recipet = this.recipet || "";
		},
		set_symbol: function(currency_symbol){
			this.currency_symbol = currency_symbol;
			this.trigger('change',this);
		},

		set_curamount: function(currency_amount){
			this.currency_amount = currency_amount;
			this.trigger('change',this);
		},
		set_curname: function(currency_name){
			this.currency_name = currency_name;
			this.trigger('change',this);
		},
		set_inrecipt: function(recipet){
			this.recipet = recipet;
			this.trigger('change',this);
		},

		get_curamount: function(currency_amount){
			return this.currency_amount;
		},
		get_symbol: function(currency_symbol){
			return this.currency_symbol;
		},
		get_curname: function(currency_name){
			return this.currency_name;
		},
		get_inrecipt: function(recipet){
			return this.recipet;
		},

		export_as_JSON: function() {
			var self = this;
			var loaded = OrderSuper.prototype.export_as_JSON.call(this);
			loaded.currency_amount = self.get_curamount() || 0.0;
			loaded.currency_symbol = self.get_symbol() || false;
			loaded.currency_name = self.get_curname() || false;
			loaded.recipet = self.get_inrecipt()|| false;
			return loaded;
		},

		init_from_JSON: function(json){
			OrderSuper.prototype.init_from_JSON.apply(this,arguments);
			this.currency_amount = json.currency_amount || "";
			this.currency_symbol = json.currency_symbol || "";
			this.currency_name = json.currency_name || "";
			this.recipet = json.recipet || "";
		},

	});

	var PaymentSuper = models.Paymentline;
	models.Paymentline = models.Paymentline.extend({
		init: function(parent,options){
			this._super(parent,options);
			this.currency_amount = this.currency_amount || "";
			this.currency_name = this.currency_name || "";
		},

		initialize: function(attributes, options) {
		    PaymentSuper.prototype.initialize.apply(this, arguments);
            this.currency_amount = 0
            if (this.payment_method.currency_id){
                console.log(this.payment_method)
                console.log(this.payment_method)
                this.currency = this.payment_method.currency_id
                this.currency_id = this.payment_method.currency_id[0]
                this.currency_code = this.payment_method.currency_id[1]
                this.currency_name = this.payment_method.currency_id[1]
            }
		},


		export_as_JSON: function() {
			var self = this;
			var loaded = PaymentSuper.prototype.export_as_JSON.call(this);
			loaded.currency_amount = this.currency_amount || 0.0;
			loaded.currency_name = this.currency_name || false;
			loaded.currency_id = this.currency_id || false;
			return loaded;
		},

		init_from_JSON: function(json){
			PaymentSuper.prototype.init_from_JSON.apply(this,arguments);
			this.currency_amount = json.currency_amount || "";
			this.currency_name = json.currency_name || "";
		},
	});



	


	screens.PaymentScreenWidget.include({

		init: function(parent, options) {
			this._super(parent, options);
		},
		events: {
			'change .drop-currency':  'change_currency',
			'click  .button-getamount' : 'update_amount',
			'change   .reciptclass' : 'change_config'
		},
	   	show: function(){
			var self = this;
			this._super();
			$('#pos_amount').on('focus', function() {
				$('body').off(this.keyboard_handler);
				$('body').off(this.keyboard_keydown_handler);    
				window.document.body.removeEventListener('keypress', self.keyboard_handler);
				window.document.body.removeEventListener('keydown', self.keyboard_keydown_handler);
			});
			$('#pos_amount').on('change', function() {
				$('body').keypress(this.keyboard_handler);
				$('body').keydown(this.keyboard_keydown_handler);    
				window.document.body.addEventListener('keypress', this.keyboard_handler);
				window.document.body.addEventListener('keydown', self.keyboard_keydown_handler);
			});        
			// window.document.body.addEventListener('keypress',this.keyboard_handler);
		},
		change_config:function(){
			var config;
			if($('#Receipt').prop('checked') == true){
				config =  true;
			}
			else if(!$('#Receipt').prop('checked') == true){
				config =  false;
			}   
			return config
		},
	 	// and complete the currency details
		change_currency: function() {
			var self = this;
			var currencies = this.pos.poscurrency;
			var cur = this.$('.drop-currency').val();
			var curr_sym;
			var order= this.pos.get_order();
			var pos_currency = this.pos.currency;
			for(var i=0;i<currencies.length;i++)
			{
				if(cur != pos_currency.id && cur==currencies[i].id)
				{
					var currency_in_pos = (self.pos.currency.rate / currencies[i].rate).toFixed(4);
					this.$('.currency_symbol').text(currencies[i].symbol);
					this.$('.currency_rate').text(currency_in_pos);
					this.$('.currency_name').text(currencies[i].name);
					curr_sym = currencies[i].symbol;

					var curr_tot =order.get_total_with_tax()*currency_in_pos;
					this.$('.currency_cal').text(parseFloat(curr_tot.toFixed(6)));
					order.set_curamount(parseFloat(curr_tot.toFixed(6)));
					order.set_symbol(curr_sym);
					order.set_curname(currencies[i].name);
					order.set_inrecipt(this.change_config());
					return curr_tot;
				}
				if(cur == pos_currency.id && cur==currencies[i].id){
					this.$('.currency_symbol').text(pos_currency.symbol);
					this.$('.currency_rate').text(1);
					this.$('.currency_name').text(pos_currency.name);
					curr_sym = pos_currency.symbol;

					var curr_tot =order.get_total_with_tax();
					this.$('.currency_cal').text(parseFloat(curr_tot.toFixed(2)));
					order.set_curamount(parseFloat(curr_tot.toFixed(2)));
					order.set_symbol(curr_sym);
					order.set_curname(pos_currency.name);
					order.set_inrecipt(this.change_config());
					return curr_tot;
				}
			}
		},
	 	// and complete the currency details
		change_currency_line: function() {

			var self = this;
			var currencies = this.pos.poscurrency;
			var lines = this.pos.get_order().get_paymentlines();
			for(var j=0;j<lines.length;j++){
                        var cur = lines[j].currency_id
					}
			var curr_sym;
			var order= this.pos.get_order();
			var pos_currency = this.pos.currency;
			for(var i=0;i<currencies.length;i++)
			{
				if(cur != pos_currency.id && cur==currencies[i].id)
				{
					var currency_in_pos = (self.pos.currency.rate / currencies[i].rate).toFixed(4);
					this.$('.currency_symbol').text(currencies[i].symbol);
					this.$('.currency_rate').text(currency_in_pos);
					this.$('.currency_name').text(currencies[i].name);
					curr_sym = currencies[i].symbol;

					var curr_tot =order.get_total_with_tax()/currency_in_pos;
					this.$('.currency_cal').text(parseFloat(curr_tot.toFixed(2)));
					order.set_curamount(parseFloat(curr_tot.toFixed(2)));
					order.set_symbol(curr_sym);
					order.set_curname(currencies[i].name);
					order.set_inrecipt(this.change_config());
					return curr_tot;
				}
				if(cur == pos_currency.id && cur==currencies[i].id){
					this.$('.currency_symbol').text(pos_currency.symbol);
					this.$('.currency_rate').text(1);
					this.$('.currency_name').text(pos_currency.name);
					curr_sym = pos_currency.symbol;

					var curr_tot =order.get_total_with_tax();
					this.$('.currency_cal').text(parseFloat(curr_tot.toFixed(2)));
					order.set_curamount(parseFloat(curr_tot.toFixed(2)));
					order.set_symbol(curr_sym);
					order.set_curname(pos_currency.name);
					order.set_inrecipt(this.change_config());
					return curr_tot;
				}
			}
		},

		update_amount: function() {
			var self = this;
			var order = this.pos.get_order();
			var paymentlines = this.pos.get_order().get_paymentlines();
			var open_paymentline = false;
			var tot = self.change_currency();
			var tot_amount = 0;
			var currency = this.pos.poscurrency;
			var user_amt = this.$('.edit-amount').val();
			var cur = this.$('.drop-currency').val();
			for(var j=0;j<paymentlines.length;j++){
				order.remove_paymentline(paymentlines[j])
			}
			order.add_paymentline(this.pos.payment_methods[0]);
			for(var i=0;i<currency.length;i++)
			{
				if(cur==currency[i].id)
				{
					for(var j=0;j<paymentlines.length;j++){
						tot_amount = user_amt*(currency[i].rate / self.pos.company_currency.rate);
						paymentlines[j].amount =parseFloat(tot_amount.toFixed(2));
						paymentlines[j].amount_currency =parseFloat(tot.toFixed(2)) ;
						this.$('.show-payment').text(this.format_currency_no_symbol(paymentlines[j].amount));
					}
				}
			}
			this.render_paymentlines();
			if (!order) {
				return;
			} else if (order.is_paid()) {
				self.$('.next').addClass('highlight');
			}else{
				self.$('.next').removeClass('highlight');
			}
			window.document.body.removeEventListener('keypress', self.keyboard_handler);
			window.document.body.removeEventListener('keydown', self.keyboard_keydown_handler);
		},

		payment_input: function(input) {
            var paymentline = this.pos.get_order().selected_paymentline;

            // disable changing amount on paymentlines with running or done payments on a payment terminal
            if (this.payment_interface && !['pending', 'retry'].includes(paymentline.get_payment_status())) {
                return;
            }

            var newbuf = this.gui.numpad_input(this.inputbuffer, input, {'firstinput': this.firstinput});

            this.firstinput = (newbuf.length === 0);

            // popup block inputs to prevent sneak editing.
            if (this.gui.has_popup()) {
                return;
            }

            if (newbuf !== this.inputbuffer) {
                this.inputbuffer = newbuf;
                var order = this.pos.get_order();
                if (paymentline) {
                    var amount = this.inputbuffer;

                    if (this.inputbuffer !== "-") {
                        amount = field_utils.parse.float(this.inputbuffer);
                    }
                    if (paymentline.currency_id){
                        paymentline.currency_amount = amount
                    }else{
                        paymentline.set_amount(amount);
                    }
                    this.render_paymentlines();
                    this.$('.paymentline.selected .edit').text(this.format_currency_no_symbol(amount));
                }
            }
        },

		render_paymentlines:  function() {
            var self  = this;
            var order = this.pos.get_order();
            if (!order) {
                return;
            }
            var currency = this.pos.poscurrency;

            var tot_amount = 0;

            var lines = order.get_paymentlines();

            for(var i=0;i<currency.length;i++)
			{
                for(var j=0;j<lines.length;j++){
                    if(lines[j].currency_id && lines[j].currency_id == currency[i].id)
				        {
                                tot_amount = lines[j].currency_amount * (self.pos.company_currency.rate / currency[i].rate);
                                lines[j].amount =parseFloat(tot_amount.toFixed(2));
                                lines[j].currency_amount =parseFloat(lines[j].currency_amount.toFixed(2));
                                lines[j].currency_name =lines[j].currency[1];
                                this.$('.show-payment').text(this.format_currency_no_symbol(lines[j].amount));
                                if(!$('#detail').is(':visible')){
                                     $('#details').show()
                                }
                        }
                }
            }

            var extradue = this.compute_extradue(order);
            var extradue_amount_currency = extradue / (self.pos.company_currency.rate / currency[2].rate);

            this.$('.paymentlines-container').empty();
            var lines = $(QWeb.render('PaymentScreen-Paymentlines', {
                widget: this,
                order: order,
                paymentlines: lines,
                extradue: extradue,
                extradue_currency: currency[2].name,
                extradue_amount_currency: extradue_amount_currency,
            }));
            self.change_currency_line()


            lines.on('click','.delete-button',function(){
                self.click_delete_paymentline($(this).data('cid'));
            });

            lines.on('click','.paymentline',function(){
                self.click_paymentline($(this).data('cid'));
            });

            lines.appendTo(this.$('.paymentlines-container'));

            this.render_payment_terminal();
        },

});
		

});
