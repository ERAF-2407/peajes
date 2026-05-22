odoo.define('vehicle_toll_admin.VehicleView', function(require){
    const core = require('web.core'),
          animation = require('website.content.snippets.animation'),
          BaseWebsiteView = require('vehicle_toll_admin.BaseWebsiteView'),
          utils = require('web.utils'),
          ajax = require('web.ajax'),
          _t = core._t,
          qweb = core.qweb;

    /**
     * @override Class Modals, para extender el funcionamiento de los metodos y nuevos
     * agregados.
     */
    utils.Modals = class extends utils.Modals{
        photo_max_size = null
        /**
         * @override agregar funcionalidades al renderizar el modal de agregar/editar vehiculo.
         */
        _render(modal, data){
            let self = this
            super._render(modal, data)
            if(modal == 'vehicle_add'){
                $("input[name='vehicle_use']").each(function(){
                    this.attributes.checked.value === "true" ? this.checked = true: this.checked = false;
                });            
                self._toggle_button_remove()._change_preview_img()._click_delete_img()._mouseenter_control_buttons()._mouseleave_control_buttons()
                this.photo_max_size = parseInt($('#photo_max_size').val())

                $("input#im_sure").on('click', function(){
                    $(this.form).find('button.btn-confirm').attr('disabled', !this.checked)
                })
                // if (data['product_id']) {
                //     $('#products_div').append(
                //         qweb.render('vehicle_toll_admin.product_selection', {'product_id':data['product_id']})
                //     );
                // }
            }
        }

        /**
         * Activar o desactivar el boton de eliminar imagen
         * @returns {this}
         */
        _toggle_button_remove(){
            $('button#del_img').attr('disabled', $('#preview_img').attr('data-img_default') === '1');
            return this
        }

        /**
         * Evento click para eliminar una imagen preview
         * @returns {this}
         */
        _click_delete_img(){
            let self = this
            $('#del_img').click( function(e){
                let $preview_img = $('#preview_img')
                $preview_img.attr('src', $preview_img.data('img_default_path')).addClass('changed');
                $preview_img.attr('data-img_default', '1')
                self.last_img = null;
                self._toggle_button_remove()
            });
            return this
        }

        /**
         * Evento change sobre un input file para vehiculo
         * @returns {this}
         */
        _change_preview_img(){
            let self = this
            $('#attachment').change( function(){
                let maxWeight = self.photo_max_size && self.photo_max_size >= 0 ?self.photo_max_size :0
                let file = this.files[0]
                let sizeMB = (file.size / 1024) / 1024 // B -> KB -> MB
                if( maxWeight > 0 && sizeMB > maxWeight){
                    toastr.error(_t(`The file weight exceeds the limit of ${maxWeight} MB.`))
                    return false;
                }

                let reader = new FileReader();
                reader.onload = function(){
                    $('#preview_img').attr('src', reader.result).attr('data-img_default', '0').addClass('changed');
                    self.last_img = {
                        'filename': file.name,
                        'data': reader.result.split(',')[1],
                        'mimetype': file.type,
                        'type': file.type.split('/')[1]
                    }
                };
                reader.readAsDataURL(file);
                self._toggle_button_remove()
            });
            return this
        }

        /**
         * Evento mouse enter sobre el panel de botones
         * @returns {this}
         */
        _mouseenter_control_buttons(){
            new Array('#preview_img', '.buttons-img', '#edit_img', '#del_img').forEach( selector => {
                $(selector).on('mouseenter', function(){
                    $('.buttons-img')[0].style = "width:150px; position:absolute; justify-content: space-between; background-color: rgba(138, 43, 226, .4); display:flex;";
                })
            })
            return this
        }

        /**
         * Evento leave sobre el panel de botones
         * @returns {this}
         */
        _mouseleave_control_buttons(){
            $('#preview_img').on('mouseleave', function(){
                $('.buttons-img')[0].style= "width:150px; position:absolute; justify-content: space-between; background-color: rgba(138, 43, 226, .4); display:none;";
            })
            return this
        }
    }

    animation.registry.VehicleView = BaseWebsiteView.extend({
        selector: 'div#profile_page',
        templatesList: ['/vehicle_toll_admin/static/src/xml/vehicle.xml'],
        table: {},
        useModals: true,
        activeOption: 'vehicle_info',

        /**
         * @override
         * @param {JqueryObject} arguments[0] : Parent
         * @param {object} arguments[1] : Configs
         */
         _prepareDataTable: function(...arguments){
            arguments[1]['searching'] = false
            arguments[1]['paging'] = false;
            // arguments[1]['ordering'] = false;
            arguments[1]['order'] = [[1, 'asc']];
            arguments[1]['language'] = {
            	'info': '',
            }
            this._super.apply(this, arguments);
        },

        /**
         * @override Agregar wallet_id a los parametros a enviar antes de enviar el formulario.
         */
         _prepareFormParams: function(...arguments){
            let params = this._super.apply(this, arguments)            
            // Agregar los valores de attachment
            if(this.Modal.last_img){
                params['attachment'] = this.Modal.last_img;
            }else if($('#preview_img').hasClass("changed")){
                let result = this._prepareImage();
                if(result){
                    params['attachment'] = result;
                }else{
                    params['photo_id'] = false;
                }
            }            
            return params
        },
        /**
         * Evaluar la informacion existente en la imagen #preview_img
         * @returns {object} 
         */
        _prepareImage: function() {
            let $preview_img = $('#preview_img')
            let file = $('#attachment')[0].files[0]    
            if($preview_img.attr('data-img_default') === '1' || typeof file == 'undefined'){
                return null
            }
            let data_img = $preview_img[0].currentSrc.split(',')[1]
            return {
                'filename': file.name,
                'data': data_img,
                'mimetype': file.type,
                'type': file.type.split('/')[1]
            }
        }
    })
})