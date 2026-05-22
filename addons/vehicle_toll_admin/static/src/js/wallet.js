odoo.define('vehicle_toll_admin.WalletView', function(require){
    const animation = require('website.content.snippets.animation'),
          BaseWebsiteView = require('vehicle_toll_admin.BaseWebsiteView'),
          utils = require('web.utils'),
          core = require('web.core'),
          qweb = core.qweb,
          _t = core._t;

    animation.registry.WalletView = BaseWebsiteView.extend({
        selector: '#wallet_page',
        templatesList: ['/vehicle_toll_admin/static/src/xml/wallet.xml'],
        table: {},
        useModals: true,
        activeOption: 'wallet_amounts',
        writableUrls: ['wallet_amounts', 'wallet_bank_form', 'wallet_movements'],
        events: _.extend({}, BaseWebsiteView.prototype.events, {
            'input #reference': '_inputReference',
            'input #amount': '_inputAmount',
            'change #phone': '_onchangePhone',
            'change #payment_date': '_onchangeDate',
        }),
        ruleSearchApplicated: false,
        
        /**
         * @override : Asignar valor a wallet_id al momento de cargar la pagina.
         */
         start: function(){
            let res = this._super.apply(this, arguments)
            this.wallet_id = parseInt($(this.selector).data('wallet_id'))
            return res
        },

        /**
          * Validar numero de referencia al generar cambio en el elemento
          * @param {Events} e
          */
        _inputReference: function(e) {
            let pressedKey = e.originalEvent.data
            if (isNaN(parseInt(pressedKey))) {
                let inputVal = $(e.target).val()
                $(e.target).val(inputVal.replace(pressedKey,''))
            }
        },
        
        /**
          * Validar monto maximo indicado en el input
          * @param {Events} e
          */
        _inputAmount: function (e) {
            if ($(e.target).val() > 100000){
                $(e.target).val(100000)
            }
        },
        
        /**
          * Validar/Parser el numero de telefono al aplicar cambio
          * @param {Events} e
          */
        _onchangePhone: function (e) {
            let inputPhone = $(e.target).val()
            phone = this.normalize(inputPhone)
            if (!phone){
                $(e.target)[0].setCustomValidity('Set a Valid Phone Number');
            }else{
                $(e.target)[0].setCustomValidity('');
                $(e.target).val(phone)
            }
        },

        /**
          * Validar numero de referencia al generar cambio en el elemento
          * @param {Events} e
          */
        _onchangeDate: function(e){
            var today = new Date()
            var dateForm = new Date($(e.target).val());
            today.setHours(0,0,0,0);
            if (today < dateForm) {
                let date = today.toISOString().split("T")[0]
                $(e.target).val(date)
            }
        },

        /**
         * Aplicar formato para numero telefonico
         * @param {string} phone
         * @return {string|null}
         */
        normalize:function(phone) {
            phone = phone.replace(/[^\d]/g, "");
            if (phone.length == 11) {
                return phone.replace(/(\d{4})(\d{3})(\d{4})/, "($1) $2-$3");
            }
            return null;
        },

        /**
         * @override Agregar wallet_id a los parametros a enviar antes de enviar el formulario.
         */
        _prepareFormParams: function(...arguments){
            let params = this._super.apply(this, arguments)
            if(arguments[0].getAttribute('id') == 'form_payment_send'){
                params['wallet_id'] = this.wallet_id
            }
            return params
        },

        /**
         * @override : Cambiar el comportamiento del callback original (arguments[2]) y
         * reescribir en el caso de los formularios indicados.
         */
        _formSendAction: function(...arguments){
            let $form = arguments[0]
            if($form.attr('id') == 'filter_by_dates_form'){
                arguments[2] = this.callback_on_apply_filter_dates($form)
            }
            this._super.apply(this, arguments)
        },

        /**
         * @override
         * @param {JqueryObject} arguments[0] : Parent
         * @param {object} arguments[1] : Configs
         */
         _prepareDatatable: function(...arguments){
            arguments[1]['searching'] = true;
            arguments[1]['destroy'] = true;
            arguments[1]['order'] = [[1, 'desc']];
            this._super.apply(this, arguments);

            // DataTables_Table_1_length
            if(this.last_table_id){
                let dt = this.table[this.last_table_id]
                dt.addActionsButtons('vehicle_toll_admin.wallet_top_action_buttons', {})
                dt.readActions(this)
            }
        },

        /**
         * Activar/Inactivar boton para el filtro por fecha de movimientos
         */
        setFilterDateToogle: function(){
            let it = this;
            let $btn = $('button#filter_by_dates')
            if($btn.hasClass('call-modal')){
                $btn.removeClass('call-modal').addClass('activated')
                $btn.unbind('click').bind('click', function(e){
                    $btn.removeClass('activated').addClass('call-modal')
                    it.table['table.wallet'].instance.draw()
                    it._prepareModal()
                })
            }else{
                $btn.removeClass('activated').addClass('call-modal')
                it._prepareModal()
            }
        },

        /**
         * Obtener el callback a aplicar al presionar sobre 'Aplicar' en el modal
         * ya que el callback original es un evento submit con peticion a un controlador
         * @param {Jquery} $form: Formulario del modal
         */
        callback_on_apply_filter_dates: function($form){
            let it = this
            return function(e){
                e.preventDefault();
                let input_from = $form.find('#date_from').val()
                let input_to = $form.find('#date_to').val()
                if(input_from && input_to){
                    if(input_to < input_from){
                     toastr.error(_t('The end date must not be greater than the start date'))   
                     return false;
                    }
                    $.fn.dataTable.ext.search.push(function(settings, data, dataIndex){
                        let d = data[1].split(' ')[0].split('/').reverse().join('-')
                        return d >= input_from && d <= input_to
                    })
                    it.table['table.wallet'].instance.draw()
                    it.setFilterDateToogle()
                    it.Modal.action_close()
                    $.fn.dataTable.ext.search.pop()
                }else{
                    toastr.error(_t('Set dates to be filtered'))
                    return false;
                }
            }
        },

        /**
         * Funcion ejecutada reconocida a traves del atributo data-js-method en el boton de descarga
         * se envian los registros visibles en el filtro de datatable. Crea un elemento y ejecuta el click
         * para la descarga.
         * @param {WalletView} self : Objeto {this} de odoo
         * @param {utils.DataTable} dt : Instancia del datatable
         * @param {event} e : Evento desencadenante 
         * @param  {...any} arguments 
         */
        download_report: async function(self, dt, e, ...arguments){
            let ids = []
            dt.instance.$('tr', {"filter":"applied"}).each( (i, tr) => ids.push(tr.getAttribute('for')) )
            if(ids.length){
                utils.preloader.open()
                let a = document.createElement('a')
                a.setAttribute('download', true)
                a.setAttribute('href', '/wallet/reports/movement/?ids=' + ids.join(','))
                a.setAttribute('target', '_blank')
                await a.click()
                utils.preloader.close()
            }
        }
    })
})
