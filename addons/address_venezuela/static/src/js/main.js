odoo.define('address_venezuela.address', function (require) {

	'use strict';

	var utils = require('web.utils');
    var ajax = require('web.ajax');
	var core = require('web.core');
	var config = require('web.config');
	var website_form = require('website_form.animation');
	var sAnimations = require('website.content.snippets.animation');
	//require("website.content.zoomodoo");

	//Traductor
	var _t = core._t;
    var qweb = core.qweb;

sAnimations.registry.WebsiteAddresVenezuela = sAnimations.Class.extend({
		selector: '.oe_website_address_venezuela',
		read_events: {
			'change select[name="country_id"]': '_onChangeCountry',
			'change select[name="state_id"]': '_onChangeState',
			'change select[name="municipality_id"]': '_onChangeMunicipality',
		}
		,
		start: function(){

		},
		_onChangeCountry: function (ev) {
			
			//Si el formulario no existe retorna vacío
			if (!this.$('.checkout_autoformat').length) {
				return;
			}			

			this._changeCountry();
		},
		_changeCountry: function () {

            var country_id=$("#country_id")
            var state_id=$("#state_id")
            var curr_state_id=$("#state_id").val()
            var municipality_id=$("#municipality_id")
            var parish_id=$("#parish_id")
            
			if (!country_id.val()) {
				$('#state_id').prop('disabled',true);
				$('#municipality_id').prop('disabled',true);
				$('#parish_id').prop('disabled',true);
				return;
			}
            $('option[value!=""]', state_id).remove();
            $('option[value!=""]', municipality_id).remove();
            $('option[value!=""]', parish_id).remove();
			
			this._rpc({

				route: "/address_venezuela/state_infos/" + $("#country_id").val()

			}).then(function (data) {

				var selectStates = $("select[name='state_id']");

				//selectMunicipalities.find('option').length===1
				if (selectStates.data('init')===0 || selectStates.data('init')===1) {

					if (data.states.length) {

						selectStates.html('');
						var opt = $('<option>').text('Seleccione...')
							.attr('value','');
						selectStates.append(opt);

						_.each(data.states, function (x) {
							var opt = $('<option>').text(x[1])
							.attr('value', x[0])
							.attr('data-code', x[2]);

							if( selectStates.data('init')===1 && ( x[0] == curr_state_id) ){

								
								opt.attr('selected','selected');
							}

							selectStates.append(opt);
						});
					}else{

						//selectStates.val('').parent('div').hide();
						selectStates.val('');
					}
				selectStates.data('init', 0);

				}else {
					selectStates.data('init', 0);
				}

				$('#state_id').removeAttr('disabled');
				$('#municipality_id').removeAttr('disabled');
				$('#parish_id').removeAttr('disabled');
			});
		},
		_onChangeState: function (ev) {
			
			//Si el formulario no existe retorna vacío
			if (!this.$('.checkout_autoformat').length) {
				return;
			}			

			this._changeState();
		},
		_changeState: function (curr_state_id, curr_municipality_id) {

			if( curr_state_id == undefined ){
				curr_state_id = $("#state_id").val()
			}

			if( curr_municipality_id == undefined ){
				curr_municipality_id = $("#municipality_id").val()
			}

            var state_id=$("#state_id")
            var municipality_id=$("#municipality_id")
            var parish_id=$("#parish_id")
            
			if (!curr_state_id) {
				$('#municipality_id').prop('disabled',true);
				$('#parish_id').prop('disabled',true);
				return;
			}
            $('option[value!=""]', municipality_id).remove();
            $('option[value!=""]', parish_id).remove();
			this._rpc({

				route: "/address_venezuela/municipality_infos/" + curr_state_id

			}).then(function (data) {

				var selectMunicipalities = $("select[name='municipality_id']");

				//selectMunicipalities.find('option').length===1
				if (selectMunicipalities.data('init')===0 || selectMunicipalities.data('init')===1) {

					if (data.states.length) {

						selectMunicipalities.html('');
						var opt = $('<option>').text('Seleccione...')
							.attr('value','');
						selectMunicipalities.append(opt);

						_.each(data.states, function (x) {
							var opt = $('<option>').text(x[1])
							.attr('value', x[0])
							.attr('data-code', x[2]);

							if( selectMunicipalities.data('init')===1 && ( x[0] == curr_municipality_id) ){

								opt.attr('selected','selected');
							}


							selectMunicipalities.append(opt);
						});
					}else{

						//selectMunicipalities.val('').parent('div').hide();
					}
					selectMunicipalities.data('init', 0);

				}else {
					selectMunicipalities.data('init', 0);
				}

			selectMunicipalities.trigger("change");
			$('#municipality_id').removeAttr('disabled');
			$('#parish_id').removeAttr('disabled');
			});
		},
		_onChangeMunicipality: function (ev) {
			if (!this.$('.checkout_autoformat').length) {
				return;
			}
			this._changeMunicipality();
		},
		_changeMunicipality: function (curr_municipality_id, curr_parish_id) {

			if( curr_municipality_id == undefined ){
				curr_municipality_id = $("#municipality_id").val();
			}


			if( curr_parish_id == undefined ){
				curr_parish_id = $("#parish_id").val();
			}

			var selectParish = $("select[name='parish_id']");
			

			if (!curr_municipality_id) {
				/*$('#municipality_id').prop('disabled',true);
				$('#parish_id').prop('disabled',true);*/
				selectParish.html('');
				var opt = $('<option>').text('Seleccione...').attr('value','');
				selectParish.append(opt);

				return;
			}
			this._rpc({
				route: "/address_venezuela/parish_infos/" + curr_municipality_id

			}).then(function (data) {
				

				//selectParish.find('option').length===1
				if (selectParish.data('init')===0 || selectParish.data('init')===1) {

					if (data.parishes.length) {
						
						selectParish.html('');
						var opt = $('<option>').text('Seleccione...').attr('value','');
						selectParish.append(opt);

						_.each(data.parishes, function (x) {
							var opt = $('<option>').text(x[1])
							.attr('value', x[0])
							.attr('data-code', x[2]);

							if( selectParish.data('init')===1 && ( x[0] == curr_parish_id) ){

								
								opt.attr('selected','selected');
							}


							selectParish.append(opt);
						});
				}else{
					selectParish.val('').parent('div').hide();
				}
				selectParish.data('init', 0);

				}else {
					selectParish.data('init', 0);
				}
			});
		}

    });
});
