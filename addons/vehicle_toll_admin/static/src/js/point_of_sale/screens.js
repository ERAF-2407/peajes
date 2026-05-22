odoo.define('vehicle_toll_admin.pos_screens', function(require){
    "use strict";
    var screens = require('point_of_sale.screens');
    var core = require('web.core');
    var rpc = require('web.rpc');
    var ajax = require('web.ajax');
    var gui = require('point_of_sale.gui');
    var _t = core._t;
    var QWeb = core.qweb;
    var Bus = require('web.Bus');

    var staticWidget = {
        sending: false,
        widget: null,

        _init_: function(){
            var $form_send_treasurer_data = $('#send_treasurer_data');
            var $form_barcode = $('#send_prepaid_data');
            this.$gui_login = $form_send_treasurer_data.find('#login_treasurer');
            this.$gui_password = $form_send_treasurer_data.find('#password_treasurer');
            this.$gui_barcode = $form_barcode.find('#barcode');
        },

        /**
         * Widget dinamico para los avances de efectivo y los vehiculos exonerados 
         */
        openPopupValidation: function(title, confirm){
            var self = this;
            this.widget.gui.show_popup('confirm', {
                title: title,
                credentials: true,
                confirm: function(e){
                    confirm(e);
                }
            });
            this._init_();
            this.$gui_login.val("").focus();
            this.$gui_password.val("");

            if(!this.$gui_login.hasClass('activated')){
                this.$gui_login.on('keypress', (e) => self.onPressEnter(e));
                this.$gui_password.on('keypress',(e) => self.onPressEnter(e));
                this.$gui_login.addClass('activated');
            }
        },
    
        // Imprimir reporte con la tecla "Enter"
        onPressEnter: function(e){
            if(e.originalEvent.key == 'Enter'){
                this.sendTreasurerData(e);
                return;
            }
        },

        /**
        * Enviar datos del tesorero/solicitante del avance
        */
        sendTreasurerData: function(e){
            this._init_();
            var self = this;
            var login = self.$gui_login.val();
            var password = self.$gui_password.val();
            
            if(self.sending){
                return;
            }
            
            window.validate_type = self.widget._validate_type;

            if(login == ''){
                self.widget.gui.show_popup('error', {
                    title: _t('Invalid Credential Error'),
                    body: _t('Credential information has not been indicated correctly.')
                });
                return;
            }
            
            self.sending = true;
            ajax.jsonRpc('/treasurer/validation', 'call', {
                login : login,
                passw : password,
                session_id : self.widget.session_id,
                validate_type : window.validate_type
            }).then(function(response){
                if (response.status){
                    if(window.validate_type == 'advance' || window.validate_type == 'reprintadvance'){
                        self.widget.finalize_advance(response)
                    }else if(window.validate_type == 'exonerated'){
                        self.widget.finalize_exonerated(response)
                    }
                }else{
                    self.widget.gui.show_popup('error', {
                        title: _t('Invalid Credential Error'),
                        body: response.message,
                    });
                }
                self.sending = false;
            })
        },
        
        openPopupBarcode: function(title, confirm){
            var self = this;
            self.widget.gui.show_popup('confirm', {
                title: title,
                barcode: true,
                confirm: function(e){
                    confirm(e);
                }
            });
            
            self._init_();
            self.$gui_barcode.val("").focus();

            if(!self.$gui_barcode.hasClass('activated')){
                self.$gui_barcode.on('keypress', (e) => self.onPressEnterBarcode(e));
                self.$gui_barcode.addClass('activated');
            }
        },

        // Imprimir reporte con la tecla "Enter"
        onPressEnterBarcode: function(e){
            if(e.originalEvent.key == 'Enter'){
                this.sendBarcodeData(e);
                return;
            }
        },

        sendBarcodeData: function(e){
            this._init_();
            var self = this;
            var barcode = self.$gui_barcode.val();

            if(self.sending){
                return;
            }

            if(self.widget.sendBarcodeDatasConsult){
                ajax.jsonRpc('/consult-card-prepaid', 'call', {
                    barcode: barcode,
                }).then(function(response){
                    if (response.status){
                        staticWidget.widget.gui.show_popup('alert', {
                            title: 'Información de tarjeta prepagada',
                            body: '',
                            fields: response.data
                        });
                    }else{
                        staticWidget.widget.gui.show_popup('error', {
                            title: 'No se encontró la tarjeta prepagada',
                            body: response.message,
                        });
                    }
                });
                return;
            }


            if(barcode == ''){
                self.widget.gui.show_popup('error', {
                    title: _t('Empty Barcode'),
                    body: _('You not has been set a barcode'),
                });
                return;
            }

            var order = self.widget.pos.get_order();

            var prepaid = order.paymentlines.models.filter((model) => model.payment_method.method_type == 'prepaid');
            var amount = prepaid.map(p => p.amount).reduce((a, b) => a + b, 0);
            
            self.sending = true;
            ajax.jsonRpc('/wallet/prepaid/barcode/validate', 'call', {
                barcode: barcode,
                amount: amount,
            }).then(function(response){
                if (response.status){
                    self.widget.finalize_validation(false);
                }else{
                    self.widget.gui.show_popup('error', {
                        title: _t('Prepaid wallet not found'),
                        body: response.message,
                    });
                }
                self.sending = false;
            })
        }
    }

    var AdvanceScreenWidget = screens.ScreenWidget.extend({
        template: 'AdvanceScreenWidget',
        show: function(){
            this._super();
            this.render_advance();
        },

        /**
         * Renderizar ticket para el avance dentro del contenedor
         * para el preview en el widget.
         * @returns 
         */
        render_advance: function() {
            var self = this;
            if(!window.last_advance_data){
                return;
            }
            var data = window.last_advance_data;
            data.receipt = self.pos.get_order().export_for_printing();
            self.$('.pos-advance-container').html(QWeb.render('AdvanceReceipt', data));
            self.print_web();
        },
        
        /**
         * Imprimir ticket generado (print a la ventana)
         */
        print_web: function() {
            var self = this;
            if ($.browser.safari) {
                document.execCommand('print', false, null);
            } else {
                try {
                    setTimeout(function(){
                        window.print();
                        self.gui.show_screen('products');
                    }, 300);
                } catch(err) {
                    if (navigator.userAgent.toLowerCase().indexOf("android") > -1) {
                        self.gui.show_popup('error',{
                            'title':_t('Printing is not supported on some android browsers'),
                            'body': _t('Printing is not supported on some android browsers due to no default printing protocol is available. It is possible to print your tickets by making use of an IoT Box.'),
                        });
                    } else {
                        throw err;
                    }
                }
            }
        },
    })

    gui.define_screen({name:'advance', widget: AdvanceScreenWidget});

    screens.ProductScreenWidget.include({
        init: function(parent,options){
            var self = this;
            self._super(parent, options);
            this._register_actions = {};
            this._current_command = [];
            this._currentCommandId = null;
            this._commandLock = false;
            this.runCommandClearInterval();
        },

        /**
         * Asignar evento al renderizar el widget
         * @param {*} reset 
         */
        show: function(reset){
            this._super(reset);
            $(document).unbind('keypress').keypress(_.bind(this._onKeyPressReadCommand, this));
        },

        /**
         * Inserta el indice al cargar la pagina
        */
        start: function(){
            var res = this._super();
            // this.show_id('span.price-tag');

            // $('.pos-branding').css({
            //     'display': 'flex',
            //     'align-items': 'center'
            // });
            // $('#pos_config_name_canel').append(`
            //     <div style="background-color: red;
            //                 margin: 10px;
            //                 margin-top: 5%;
            //                 width: 100%;
            //                 text-align: center;
            //                 border-radius:10px 10px 0px 0px;"
            //         id="shift_alert">
            //         <h1 style="color: white">Horario Fuera de Turno</h1>
            //     </div>
            // `);
            return res
        },

        /**
         * Realizar lectura del comando indicado por el usuario, se descartan los
         * no numericos y los que el targe no sea el body.
         * @param {*} e 
         * @returns 
         */
        _onKeyPressReadCommand(e) {
            if(isNaN(e.key) || e.target.localName != 'body'){
                if(e.originalEvent.key == 'Enter'){
                    e.preventDefault();
                    return;
                }
                return;
            }
            // if (['[', ']', '-', '+', '%'].includes(e.key) || (e.target.localName !== 'body' || e.ctrlKey || e.altKey || e.metaKey || e.shiftKey || e.key.length !== 1 || !/^[0-9]$/.test(e.key))) {
            //     e.preventDefault();
            //     return;
            // }
            if(this._current_command.length > 3) {
                this._current_command = [];
            }
            this._current_command.push(e.key);
        },
        /**
       * Crear intervalo de ejecucion para limpiar los comandos
       * marcados por el usuario.
       */
        runCommandClearInterval: function(){
            var self = this;
            setInterval(function(){
                // Ejecuta el comando antes de terminar el intervalo
                if (self._commandLock) return;
                if([2, 3].includes(self._current_command.length)){
                    self.runCommand();
                }
                // self._current_command = [];
            }, 1000);
        },

        /**
         * Ejecutar comando indicado por el usuario.
         * @returns
         */
        runCommand: function(){
            var self = this;

            if (this._commandLock) return;
            this._commandLock = true;

            if([2, 3].includes(this._current_command.length)){
                var product_num = this._current_command[0];
                var method_num = this._current_command[1];

                if(this._current_command.length == 3){
                    product_num = this._current_command[0] + this._current_command[1];
                    method_num = this._current_command[2];
                }
                
                this.gui.show_popup('alert', {
                    show_command: true,
                    body: product_num + method_num
                });
                
                setTimeout(function(){
                    self.findToClick('article.product', parseInt(product_num));
                }, 300);
                setTimeout(function(){
                    self.findToClick('div.paymentmethod', parseInt(method_num));
                    self._current_command = [];
                    self._commandLock = false;
                }, 400);
                
            }
        },



        /**
         * @override; Al hacer click se va automaticamente
         * a la pantalla de pago (ahora un click).
         */
        click_product: function(product){
            var res = this._super(product);
            this.gui.show_screen('payment');
            this.show_id('div.button.paymentmethod');
            return res;
        },

        /**
         * Ubicar elementos (producto, metodo de pago) y simular evento
         * click sobre ellos.
         * @param {string} selector 
         * @param {int} action_num 
         */
        findToClick: function(selector, action_num){
            this.gui.close_popup();
            $(selector).each(function(i){
                if(i + 1 == action_num){
                    $(this).click();
                }
            })
        },

        show_id: function(selector){                     
            $(selector).each(function(i){
                i++;
                if ($(this)[0].classList.contains("paymentmethod")) {
                    const tag = $(this)[0].innerHTML;
                    $(this)[0].innerHTML = i+')'
                    $(this)[0].innerHTML += tag
                    return
                }
                // $(this)[0].innerHTML += '<br> <br>' + i
            });
        }
    });


    // Exension al NumpadWidget para agregar funcionalidad al boton autopay y modo de autopago
    screens.NumpadWidget.include({
        _pollCount: 0,
        _polling: true,
        _polling_activated: false,
        _validate_type: 'advance',

        init: function(parent, options) {
            this._super(parent, options);
            staticWidget.numpad = this;  // Guardar referencia
        },

        /**
         * Sobreescribiendo al padre para agregar evento al boton .autopay y al texto
         * @param {object} event 
         */
         start: function(event) {
            this._super(event)
            var self = this;
            this.session_id = this.pos.pos_session.id 
            this.resetSessionCounters();
            this.loadCounters();
            this.openCounter = parseInt(localStorage.getItem('openCounter')) || 0;
            this.closeCounter = parseInt(localStorage.getItem('closeCounter')) || 0;
            this.bindBarrierButtons();
            this.activated = true;
            this.barrier_host = 'http://127.0.0.1:5000';
            this.$autodetection_frame = $('.pos .autodetection-frame');
            this.$btn_clear = $('.pos #detection_frame_clear');
            this.$btn_play = $('.pos #detection_frame_play');
            this.$btn_stop = $('.pos #detection_frame_stop');
            this.$btn_min = $('.pos #detection_frame_min');
            this.$btn_max = $('.pos #detection_frame_max');
            this.$btn_advance = this.$el.find('.btn-advance');
            this.$btn_advance.click(_.bind(this.clickAdvanceCash, this));
            this.$btn_open_bar = $('.pos #open_bar');
            this.$btn_close_bar = $('.pos #close_bar');
            this.$btn_reprint_button = $('.js_reprint_advance')
            this.$btn_consult_card_button = $('.js_consult_card')
            this.$btn_consult_card_button.click(_.bind(this.clickConsultCardPrepaid, this));
            this.sendBarcodeDatasConsult = false
            this.$btn_reprint_button.click(_.bind(this.clickAdvanceCashReprint, this));
            this.catched_success_messages = []
            this.session_id = this.pos.pos_session.id
            // this._plateBus = new Bus(this);
            this.$btn_play.attr('disabled', true).addClass('disabled');
            this.$btn_play.click(_.bind(this.clickActivateDetection, this));
            this.$btn_stop.click(_.bind(this.clickDeactivateDetection, this));
            this.$btn_clear.click(_.bind(this.clickClearFrame, this));
            this.$btn_min.click(_.bind(this.clickMinimizeFrame, this));
            this.$btn_max.click(_.bind(this.clickMaximizeFrame, this));
            // this.$btn_open_bar.click(_.bind(this.clickOpenBar, this));
            // this.$btn_close_bar.click(_.bind(this.clickCloseBar, this));
            if(this.pos.config.autopayment === true){
                if(this.pos.config.ip_listen && this.pos.config.autopayment_autostart === true) {
                    this.start_pulling();
                }else{
                    this.$btn_min.click();                    
                }
            }else{
                this.$autodetection_frame.parent().hide();
            }

            if(!this.pos.config.show_barrier_buttons){
                this.$btn_open_bar.hide();
                this.$btn_close_bar.hide();
            }

            this.$btn_max.click();
            // this.display_channel_name();
        },

        start_pulling: function () {
            var self = this;
            if(!self._polling_activated){
                self.call('bus_service', 'addChannel', self.pos.config.ip_listen);
                self.call('bus_service', 'on', 'notification', self, self.poll.bind(this));
                self.call('bus_service', 'startPolling');
                self._polling_activated = true;
            }
        },

        /**
         * Activar/ Reanudar el proceso de lectura de datos para autodeteccion
         */
        clickActivateDetection: function() {
            this.$btn_play.attr('disabled', true).addClass('disabled');
            this.$btn_stop.attr('disabled', false).removeClass('disabled');
            this.activated = true;
            this.writeFrameMessage(_t('Detection active...'), 'info');
            this.start_pulling();
        },

        /**
         * Desactivar el proceso de lectura de datos para autodeteccion
         */
        clickDeactivateDetection: function() {
            this.$btn_play.attr('disabled', false).removeClass('disabled');
            this.$btn_stop.attr('disabled', true).addClass('disabled');
            this.activated = false;
            this.writeFrameMessage(_t('Detection stoped.'), 'info');
            // core.bus.off(this.pos.config.ip_listen, this, this.start_pulling);
            // this._polling_activated = false;            
        },

        /**
         * Limpiar el frame o contenido de la consola
         */
        clickClearFrame: function() {
            this.$autodetection_frame.find('.autodetection-frame-body').html('');
        },

        /**
         * Minimizar frame de lectura de autodeteccion
         */
        clickMinimizeFrame: function(){
            this.$autodetection_frame.slideUp(100);
            this.$btn_min.hide();
            this.$btn_max.show();
        },

        /**
         * Maximizar frame de lectura de autodeteccion
         */
        clickMaximizeFrame: function(){
            this.$autodetection_frame.slideDown(100);
            this.$btn_max.hide();
            this.$btn_min.show();
        },
        
        /**
         * Arrancar el poll de busqueda
         */
        // startPolling: function(){
        //     if(this.activated){
        //         let timeout = 3000;
        //         setTimeout(this.poll.bind(this), timeout);
        //     }
        // },

        /**
         * Hacer llamado al poll en el controlador
         */
        poll: async function(data){
            let self = this;
            let do_this = false;
            if(data != undefined && data[0] != undefined){
                self.proccessDataPoll(data[0][1]);
            }

            // if (data === undefined) {
            //     do_this = true;
            // } else if (typeof data == "object") {
            //     if ('plate_detected' in data) {
            //         do_this = true;
            //     }
            // }

            // if(!self.activated){s
            //     return;
            // }

            // if(do_this){
            // ajax.jsonRpc('/autopay/process/poll', 'call', {ip: this.pos.config.ip_listen}).then(function(response){
            //     console.log('estatuuuuuuuuuuuuuuuuuu');
            //     console.log(response);
            //     if(response.status) {
            //         self.proccessDataPoll(response.data);
            //     }else{
            //         self.start_pulling()
            //     }
            // }).guardedCatch(function() {
            //     self.start_pulling(); // en caso de algun fallo, reiniciar
            // })
            // }
        },

        /**
         * Escribir texto en el frame de la consola
         * @param {string} message 
         * @param {string} p_class 
         */
        writeFrameMessage: function(message, p_class="accepted"){
            this.$autodetection_frame.find('.autodetection-frame-body').prepend(
                '<span class="' + p_class + '">' + message + '</span><br/>'
            );
        },

        /**
         * Procesar la data recibidad en la solicitud del controlador
         * @param {array} result
         */
        proccessDataPoll: function(result){
            let self = this
            if(result.plate){
                
                window.last_detected_plate = result.plate;
                window.last_detected_plate_printed = false;
            }

            if(result.status == '200'){
                self.validateMovement(result.id, (res) => {
                    self.writeFrameMessage(res.message, 'accepted');
                    self.clickOpenBar();
                    self.start_pulling();
                    window.last_detected_plate = null;
                    window.last_detected_plate_printed = true;
                });
            }else{
                self.validateMovement(result.id, () => {
                    self.writeFrameMessage(result.message, 'rejected');
                    self.start_pulling();
                })
            }
        },

        /**
         * Validar un movimiento ya sea erronea o no
         * @param {int} id : Id del registro en base de datos
         * @param {callable} ?funct : Callback a usar
         */
        validateMovement: function(id, funct=null){
            if(!this.session_id){
                this.session_id = this.pos.get_order().session_id
            }
            rpc.query({
                model: 'vta.detected.vehicle.await',
                method: 'proccess_detection',
                args: [id, this.session_id, this.generate_unique_id()]
            }).then(funct)
        },

        /**
         * Abrir ventana para indicar las credenciales del usuario
         * que solicita el avance.
         * @param {*} event 
         * @param {*} open_popup 
         */
        clickAdvanceCash: function(event, open_popup=true){
            this._validate_type = 'advance'
            if(open_popup){
                staticWidget.widget = this;
                staticWidget.openPopupValidation('Avance de Efectivo',  function(e){
                    staticWidget.sendTreasurerData(e)
                });
            }
        },

        /**
         * Metodo para ejecutar el avance de efectivo
         */
        finalize_advance: function(response ){
            var self = this
            window.last_advance_data = {
                widget: self,
                advance: response.data,
            };
            self.gui.show_screen('advance');    
        },

        /**
         * Generar id unico para la session
         * @returns str
         */
        generate_unique_id: function() {
            function zero_pad(num, size){
                var s = ""+num;
                while (s.length < size) {
                    s = "0" + s;
                }
                return s;
            }
            return zero_pad(this.pos.pos_session.id, 5) +'-'+
                zero_pad(this.pos.pos_session.login_number, 3) +'-'+
                zero_pad(this.pos.pos_session.sequence_number++, 4);
        },

        bindBarrierButtons: function() {
            var self = this;        
            $('#open_bar').off('click');
            $('#close_bar').off('click');
            $(document).off('keydown');        
            $('#open_bar').click(function(e) {
                self.clickOpenBar(e);
            });
            $('#close_bar').click(function(e) {
                self.clickCloseBar(e);
            });
        
            $(document).on('keydown', function(e) {
                if (e.keyCode === 32) { 
                    e.preventDefault();
                    self.clickOpenBar(e);
                } else if (e.keyCode === 189 || e.keyCode === 109) { 
                    e.preventDefault();
                    self.clickCloseBar(e);
                }
            });
        },
        // display_channel_name: function(){
        //     $('.order-scroller').append(`
        //         <div style="font-size:2vw;
        //                     text-transform: uppercase;
        //                     position:absolute;
        //                     bottom: 0;
        //                     left: 0;
        //                     right: 0;">
        //             <h1 id='channel-name'></h1>
        //         </div>
        //     `);
        //     $('#channel-name')[0].innerHTML = this.pos.config.name
           
        // },

        clickAdvanceCashReprint: function(even, open_popup=true){
            if(open_popup){
                staticWidget.widget = this;
                this._validate_type = 'reprintadvance'
                staticWidget.openPopupValidation('Reimprimir Avance', function(e){
                    staticWidget.sendTreasurerData(e);
                });
            }
        },


        clickConsultCardPrepaid: function (e) {
            staticWidget.widget = this;
            staticWidget.widget.sendBarcodeDatasConsult = true;
            staticWidget.openPopupBarcode('Consultar Tarjeta Prepagada', function (e) {
                staticWidget.sendBarcodeData(e);
                staticWidget.sendBarcodeDatasConsult = false;
            });
            return;


        },
       
        loadCounters: function() {
            var self = this;
            return self._rpc({
                model: 'pos.session',
                method: 'read',
                args: [[self.session_id], ['open_counter', 'close_counter']],
            }).then(function(result) {
                if (result && result.length > 0) {
                    self.openCounter = result[0].open_counter || 0;
                    self.closeCounter = result[0].close_counter || 0;
                    
                    localStorage.setItem('openCounter', self.openCounter);
                    localStorage.setItem('closeCounter', self.closeCounter);
                }
            });
        },
    
        resetSessionCounters: function() {
            var lastSessionId = localStorage.getItem('lastSessionId');
            if (lastSessionId !== this.session_id) {
                localStorage.setItem('openCounter', 0);
                localStorage.setItem('closeCounter', 0);
                localStorage.setItem('lastSessionId', this.session_id);
                this.openCounter = 0;
                this.closeCounter = 0;
                
                this._rpc({
                    model: 'pos.session',
                    method: 'write',
                    args: [[this.session_id], {
                        'open_counter': 0,
                        'close_counter': 0
                    }],
                }).then(function() {
                    console.log("Contadores reiniciados en BD para nueva sesión");
                });
            }
        },
    
        handleSessionClose: function() {
            var self = this;
            localStorage.removeItem('openCounter');
            localStorage.removeItem('closeCounter');
            localStorage.removeItem('lastSessionId');
            
            self.openCounter = 0;
            self.closeCounter = 0;
            
        },
    
        incrementBarrierCounter: function(counterType) {
            if (counterType === 'open') {
                this.openCounter += 1;
                localStorage.setItem('openCounter', this.openCounter);
                console.log("Contador de aperturas actualizado a:", this.openCounter);
            } else if (counterType === 'close') {
                this.closeCounter += 1;
                localStorage.setItem('closeCounter', this.closeCounter);
                console.log("Contador de cierres actualizado a:", this.closeCounter);
            } else {
                console.error("Tipo de contador no válido. Use 'open' o 'close'.");
                return;
            }
        },
        // Manejo de apertura de brazo mecanico 
        clickOpenBar: function(e, funct = null) {
            if (e) e.preventDefault();
            var self = this;
            this.sendBarrierCommand('open', _.bind(function(response) {
                if (response.result) {
                    console.log("Apertura exitosa");
                    self.incrementBarrierCounter('open'); // Incrementar el contador de apertura
                }
                if (funct) funct(response);
            }, this));
        },
        
        clickCloseBar: function(e, funct = null) {
            if (e) e.preventDefault();
            var self = this;
            this.sendBarrierCommand('close', _.bind(function(response) {
                if (response.result) {
                    console.log("Cierre exitoso");
                    self.incrementBarrierCounter('close'); // Incrementar el contador de cierre
                }
                if (funct) funct(response);
            }, this));
        },

        sendBarrierCommand: function(command, success = null) {
            var self = this;
            var url = self.barrier_host + '/barrier/' + command;
            var counterType = command === 'open' ? 'open' : 'close';
            $.post(url)
                .done(function(response) {
                    if (!response.result) {
                        console.error('Failed to ' + _t(counterType) + ' the barrier. The service could not connect to the device.');
                        if (success) {
                            success({ result: false });
                        }
                        return;
                    }
                    self._rpc({
                        model: 'pos.session',
                        method: 'update_counter',
                        args: [self.session_id, counterType],
                    }).then(function(dbResponse) {
                        self.openCounter = dbResponse.open_counter;
                        self.closeCounter = dbResponse.close_counter;
                        localStorage.setItem('openCounter', self.openCounter);
                        localStorage.setItem('closeCounter', self.closeCounter);
                        if (success) success({ result: true });
                    }).catch(function(error) {
                        if (success) {
                            success({ result: false });
                        }
                    });
                })
                .fail(function(err) {
                    console.error("Connection error with barrier microservice:", err);
                    if (success) {
                        success({ result: false });
                    }
                });
        }        

    });

    screens.OrderWidget.include({
        /**
         * Se reescribe para evitar que se aumente la cantidad con
         * el teclado numerico.
         * @param {mixed} val 
         * @returns 
         */
        set_value: function(val) {
            var order = this.pos.get_order();
            if (order.get_selected_orderline()) {                
                var mode = this.numpad_state.get('mode');
                if( mode === 'quantity'){
                    if(val && val > 0){
                        this.numpad_state.reset();
                        return;
                    }
                    order.get_selected_orderline().set_quantity(val);
                }else if( mode === 'discount'){
                    // order.get_selected_orderline().set_discount(val);
                }else if( mode === 'price'){
                    // var selected_orderline = order.get_selected_orderline();
                    // selected_orderline.price_manually_set = true;
                    // selected_orderline.set_unit_price(val);
                }
                if (this.pos.config.iface_customer_facing_display) {
                    this.pos.send_current_order_to_customer_facing_display();
                }
            }
        },
    });
    screens.PaymentScreenWidget.include({
        _validate_type: 'exonerated',

        start: function(){
            var res = this._super();
            this.pos.delete_current_order();
            return res
        },

        show: function(){
            var self = this;
            this.pos.get_order().clean_empty_paymentlines();
            this._super();
            
            $(document).unbind('keypress');
            self.aprobe_validated_payment_lines = true
            // Esta linea esta removiendo el enter
            $('body').off('keypress', this.keyboard_handler);
            $('body').off('keydown', this.keyboard_keydown_handler);

            // // that one comes from BarcodeEvents
            $('.payment-screen.screen').keypress(this.keyboard_handler);
            $('.payment-screen.screen').keydown(this.keyboard_keydown_handler);
            $(document).on('keypress', function(event){
                if (event.keyCode === 13) { // Enter
                    if(!self.aprobe_validated_payment_lines){
                        return;
                    }
                    self.validate_order();
                }
            })
        },

        hide: function(){
            this._super();
            $('.payment-screen.screen').off('keypress', this.keyboard_handler);
            $('.payment-screen.screen').off('keydown', this.keyboard_keydown_handler);
            $(document).unbind('keypress');
        },

        /**
         * Al volver atras desde el metodo de pago se limpia
         * la orden seleccionada.
         * @returns 
         */
        click_back: function(){
            var res = this._super();
            this.pos.delete_current_order();
            return res;
        },

        finalize_exonerated: function(response){
            var self = this;
            self.finalize_validation(false);
            staticWidget.numpad.clickOpenBar();
            $('.button.next').click();
            self.gui.show_popup('confirm', {
                title: 'Exonerado',
                body: 'Exonerado correctamente',
            });
            setTimeout(function(){
                self.gui.close_popup();
            }, 1300)
        },

        finalize_validation: function(validate=true){
            if(validate){
                var order = this.pos.get_order();
                var prepaid = order.paymentlines.models.filter((model) => model.payment_method.method_type == 'prepaid');
                var to_exonerate = order.paymentlines.models.filter((model) => model.payment_method.method_type == 'exonerate');
                var others = order.paymentlines.models.filter((model) => {return !['prepaid', 'exonerate'].includes(model.payment_method.method_type); });

                if (to_exonerate.length && (others.length || prepaid.length)){
                    this.gui.show_popup('error', {
                        title: _t('Operacion no permitida'),
                        body: _('No se permite realizar pago mixto con Exoneracion!.')
                    });
                    return;
                }
                if(prepaid.length && (others.length || to_exonerate.length)){
                    this.gui.show_popup('error', {
                        title: _t('Operation not permitted'),
                        body: _('No se permite realizar pago mixto con Tarjeta Prepagada!.')
                    });
                    return;
                }

                if(prepaid.length){
                    staticWidget.widget = this;
                    staticWidget.openPopupBarcode(_t('Prepaid Wallet'), function(e){
                        staticWidget.sendBarcodeData(e);
                    });
                    return;
                }

                if(this.pos.config.show_credentials_exonerate === true && to_exonerate.length){
                    staticWidget.widget = this;
                    staticWidget.openPopupValidation('Validar vehículo exonerado', function(e){
                        staticWidget.sendTreasurerData(e);
                    });
                    return;
                }
            }
            return this._super();
        },

        click_paymentmethods: function(id) {
            var lines = this.pos.get_order().get_paymentlines();
            if(lines != false){
                var vali = this.validated_payment_lines(lines, id)
                if(vali){
                    return;
                }
                
            }
            this._super(id);
        },

        validated_payment_lines: function (lines, id) {
            self = this;
            for (const item of lines) {
                if (item.payment_method.id == id) {
                    self.aprobe_validated_payment_lines = false;
                    this.gui.show_popup('error', {
                        title: 'Error en Métodos de pago',
                        body: 'Método de pago duplicado.',
                        cancel: function(e){
                            self.aprobe_validated_payment_lines = true;
                        }

                    });
                    return true;
                }
            }
            return false;
        }

    });

    screens.ReceiptScreenWidget.include({
        template: 'ReceiptScreenWidget',
        init: function(parent, options) {
            this._super.apply(this, arguments);
        },
        show: function() {
            var res = this._super.apply(this, arguments);
            this.handle_auto_print();
            return res;
        },

        handle_auto_print: function() {
            var self = this;
            var order = this.pos.get_order();
            var to_exonerate = order.paymentlines.models.filter(function(model) {
                return model.payment_method.method_type === 'exonerate';
            });
            if (to_exonerate.length > 0) {
                return;
            }
            return self._super.apply(self, arguments);
        },

        get_receipt_render_env: function() {
            var res = this._super.apply(this, arguments);
            res.receipt.plate = window.last_detected_plate;

            window.last_detected_plate = null;
            window.last_detected_plate_printed = true;

            console.log(res)

            return res;
        },
    });

    
    screens.ScreenWidget.include({
        show: function(){
            var self = this;
            this._super();
            var intervalCallDisplayTime = 300000;
            $(document).on('keypress', function(event){
                event.preventDefault();
                if (event.keyCode === 13) { // Enter
                    self.click_next();
                }
            })

            // Función para obtener y mostrar la hora del cliente
            function displayClientTime() {
                ajax.jsonRpc('/server-time', 'call', {session: self.pos.pos_session.id}).then(function(response){
                    if (response.status){
                        $('#shift_alert_channel').hide();
                        intervalCallDisplayTime = 3600000;
                        clearInterval(interval)
                        interval = setInterval(displayClientTime, intervalCallDisplayTime);
                        
                    } else{
                        $('#shift_alert_channel').show();
                        if (intervalCallDisplayTime != 3600000){
                            return;
                        }
                        intervalCallDisplayTime = 300000
                        clearInterval(interval)
                        interval = setInterval(displayClientTime, intervalCallDisplayTime);
                    }
                    
                })
            };
        
            // Configurar el intervalo para ejecutar la función cada 5 minutos
            // var interval = setInterval(displayClientTime, intervalCallDisplayTime);
        },

        
    });
});