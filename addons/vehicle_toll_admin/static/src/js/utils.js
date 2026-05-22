odoo.define('vehicle_toll_admin.utils', function(require){
    const core = require('web.core'),
          utils = require('web.utils'),
          ajax = require('web.ajax'),
          animation = require('website.content.snippets.animation'),
          qweb = core.qweb,
          _t = core._t;

    utils.templates = ajax.loadXML('/vehicle_toll_admin/static/src/xml/utils.xml', qweb)
    utils.removable_new_actions_class = 'newly-action'

    /**
     * Serializar objetos del formulario
     * @param {object} form 
     * @returns 
     */
    utils.formdata = function(form){
        let dict = {}, $form = $(form)
        $.map( $form.serializeArray(), function(field, index){
            let input = $form.find('[name="' + field['name'] +'"]'),
                value = field['value']
            if(input.length > 1){
                // inputs radio, utiliza el attributo data-selection-key como el valor propio para el field.
                $.map(input, function(inp, i){
                    if(inp.type == 'radio'){
                        if(inp.checked){
                            value = $(inp).data('selection-key')
                        }
                    }
                })
            }else{
                // attr data-special-type en caso de estar en uso, para parsear valores antes de enviar.
                let type = $(input[0]).data('special-type')
                if(typeof type == 'undefined'){
                    type = 'string'
                }
                if(type == 'int'){
                    value = parseInt(value)
                }
            }
            dict[field['name']] = value;
        });
        return dict
    }

    utils.preloader = {
        /**
         * Carga el template del preloader.
         */
        load: function(){
            this.actived = false
            this.template = ajax.loadXML('/vehicle_toll_admin/static/src/xml/preloader.xml', qweb)
        },
        /**
         * Abrir preloader
         */
        open: function(){
            let it = this;
            this.template.then(() => {
                $('body').append(
                    qweb.render('vehicle_toll_admin.preloader', {})
                );
                it.actived = true;
            })
        },
        /** Cerrar preloader */
        close: function(){
            let it = this;
            this.template.then(()=> {
                $('body').find('div.block-ui').fadeOut('slow', function(){
                    $(this).remove()
                })
                it.actived = false;
            })
        },
        is_active: function(){
            return this.actived;
        }
    }
    utils.preloader.load()

    /**
     * Obtiene una data por defecto, similar dict.get() de python
     * @param {object} data : Objeto a evaluar
     * @param {string} key : Clave a buscar
     * @param {mixed} defaultt : Valor por defecto si es indefinido.
     * @returns {mixed}
     */
    utils.getKey = (data, key, defaultt=false) => {
        return typeof data[key] == 'undefined' ? defaultt :data[key]
    }

    /**
     * Clase para los modals
     */
    utils.Modals = class {
        constructor(odoo, selector){
            this.odoo = odoo
            this.sel = selector
            this.template_subfix = 'vehicle_toll_admin.modal_'
        }
        /**
         * Prepara eventos para el modal
         * @param {string} type : click|change|over
         * @param {string} over : query selector
         * @param {callable} callback  : Callback tras ajecutar abrir el modal.
         * @returns this
         */
        on(type, over, callback=false){
            let it = this
            $(over).each(function(){
                $(this).unbind(type).on(type, function(){
                    $(this).removeClass(utils.removable_new_actions_class)
                    it.action_open( $(this), callback)
                })
            })
            return this
        }
        /**
         * @description Abre un nuevo modal y activa o no, el formato para enviar la informacion
         * si el modal contiene un formulario.
         * @param {Jquery} $btn 
         * @param {callable} callback 
         */
        action_open($btn, callback=false){
            let it = this;
            $('div' + it.sel).remove()

            // click sobre una accion de boton desde la tabla
            if($btn.hasClass('col-index-catch')){
                this.odoo.cached_record_id = $btn.data('guard-catched')
            }
            this.odoo.modals.then(async () => {
                let url = $btn.data('url'),
                    data = {}
                if(typeof url != 'undefined'){
                    utils.preloader.open()
                    data = await it.odoo._rpc({route: url, params: $btn.data()})
                    utils.preloader.close()
                }
                // $('body').append(qweb.render(it.template_subfix + $btn.data('modal'), data))
                this._render($btn.data('modal'), data)
                let $modal = $('body').find('div' + it.sel)
                $modal.modal('show')
                // gestionar acciones del form del wizard
                it.odoo._prepareForm($modal, null, (response, status) => {
                    if(status == 'ok'){
                        it.action_close()
                    }
                })
                it._fn_close_modal()
            })
        }

        /**
         * Renderizar modal
         * @param {string} 
         */
        _render(modal, data){
            $('body').append(qweb.render(this.template_subfix + modal, data))
        }

        /**
         * Cerrar modal
         */
        action_close(){
            let $modal = this.__get_modal()
            $modal.modal('hide')
            $modal.fadeOut('slow', function(){
                $(this).remove()
            })
        }
        /**
         * Aplicar acciones sobre los elementos con el evento indicado y cierra el modal
         * @param {string} event : click|over| ...
         */
        _fn_close_modal(event='click'){
            let $modal = this.__get_modal()
            let it = this;
            $modal.find('.hide-modal').each(function(){
                $(this).on(event, function(e){
                    e.preventDefault();
                    it.action_close()
                })
            })
        }
        /**
         * Obtiene el modal activo
         * @returns Jquery
         */
        __get_modal(){
            return $('body').find('div' + this.sel)
        }
    }

    utils.DataTable = class {
        object_string = 'Entradas'
        _cached = []

        constructor(selector, configs={}){
            let language = this.getLang(),
                it = this;
            // rewrite configs lang defaut Data data
            Object.entries(utils.getKey(configs, 'language', {})).map((itemArray) => {
                language[itemArray[0]] = itemArray[1]
            })
            configs['language'] = language

            this.selector = selector
            this.instance = $(selector).DataTable(configs)
            this.tableId = $(selector).attr('id')
            this.tableSelectorId = '#' + this.tableId
            this.odata = this.instance.data()

            //style set 
            $('#' + this.tableId + '_filter').find('input[type="search"]').each(function(){
                $(this).attr('placeholder', _t('Search ...') )
            })

            this.autoCompleteTable().styleSet()
            this.instance.on('draw', () => this.autoCompleteTable().styleSet())
        }

        /**
         * Agrega clases extras a los botones del datatable para el agregado de estilos.
         */
        styleSet(){
            $('#' + this.tableId + '_paginate a').each(function(){
                let $b = $(this);
                $b.removeClass('paginate_button')
                $b.addClass(['paginate-custom'])
                if($b.hasClass('next') || $b.hasClass('previous')){
                    let template_id = 'vehicle_toll_admin.datatableButton' + ($b.hasClass('next') ?'Next' :'Previous');
                    $b.html(qweb.render(template_id, {}))
                    $b.addClass(['paginate-corners']);
                }
            })
            return this;
        }

        /**
         * Realiza y calcula el autocompletado de las files trs del de datatable, a partir
         * del valor indicado en el select de paginado si este esta definido.
         * @return this
         */
        autoCompleteTable(){
            let it = this,
                name = it.tableId + '_length',
                $element = $('#' + name )

            if($element.length > 0){
                $element.find('select[name="'+name+'"]').each(function(){
                    let pageLength = parseInt(this.options[this.selectedIndex].value)
                    let $trs = $(it.tableSelectorId).find('tbody tr')
                    let pageRows = $trs.length
                    let colsNumber = 0
                    if(typeof it.instance.data()[0] != 'undefined'){
                        colsNumber = it.instance.data()[0].length;
                    }

                    if(pageRows < pageLength && colsNumber > 0){
                        $(it.tableSelectorId).find('tbody').append(
                            qweb.render('vehicle_toll_admin.datatableTrAutoCompleted', {
                                lastClass: $($trs[pageLength - 1]).hasClass('odd') ?'odd' :'even', 
                                iteratorTrs: Array(pageLength - pageRows).fill().map((v, i) => i), 
                                iteratorTds: Array(colsNumber).fill().map(() => ''),
                            })
                        )
                    }else if(colsNumber === 0){
                        $(it.tableSelectorId + '_paginate a').each(function(){
                            $(this).remove();
                        })
                        $(it.tableSelectorId + '_info').text('')
                    }
                })
            }
            return this;
        }

        getLang(){        
            return {
                "decimal": "",
                "emptyTable": "No hay información",
                "info": "Mostrando _START_ a _END_ de _TOTAL_ " + this.object_string,
                "infoEmpty": "Mostrando 0 to 0 of 0 " + this.object_string,
                "infoFiltered": "(Filtrado de _MAX_ total entradas)",
                "infoPostFix": "",
                "thousands": ",",
                "lengthMenu": "_MENU_ <span class='pl-1'></span>" + this.object_string,
                "loadingRecords": "Cargando...",
                "processing": "Procesando...",
                "search": "<i class='fa fa-search'></i>",
                "zeroRecords": "Sin resultados",
                "paginate": {
                    "first": "Primero",
                    "last": "Ultimo",
                    "next": "Siguiente",
                    "previous": "Anterior"
                }
            }
        }

        addActionsButtons(external_id){
            let buttons = qweb.render(external_id, {})
            this.$table_length = $('div#' + this.tableId + '_length')
            this.$table_length.append(buttons)
        }

        readActions(odoo){
            this.$table_length.find('button').each((index, button) => {
                let $btn = $(button),
                    fn = $btn.data('js-method'),
                    ev = $btn.data('js-event'),
                    args = []
                if($btn.hasClass('call-modal')){
                    odoo._prepareModal(ev || 'click', '#' + $btn.attr('id'), fn)
                }else if(fn){
                    let method = eval('odoo.' + fn)
                    if(ev){
                        $(button).on(ev, (e) => {
                            method(odoo, this, e, ...args)
                        })
                    }else{
                        method(odoo, this, null, ...args)
                    }
                }
            })
        }
    }

})