odoo.define("vehicle_toll_admin.BaseWebsiteView", function (require) {
  "use strict";
  const core = require("web.core"),
    utils = require("web.utils"),
    ajax = require("web.ajax"),
    publicWidget = require("web.public.widget"),
    qweb = core.qweb;

  const BaseWebsiteView = publicWidget.Widget.extend({
    selector: "",
    boxContainer: "#callable_template",
    templatesList: [],
    templatesLoadeds: [],
    templates: false,
    modals: false,
    useModals: false,
    btnSelector: ".t-call",
    btnModalSelector: ".call-modal",
    $btn: null,
    activeOption: null,
    _context: {},
    writableUrls: [],
    datatableActions: {},

    start: function () {
      this.removable_class = utils.removable_new_actions_class;
      let loadeds = [];
      $(this.templatesList).each((index, template) => {
        loadeds.push(ajax.loadXML(template, qweb));
      });

      this.templatesLoadeds = loadeds;

      if (loadeds.length > 0 && !this.templates) {
        this.templates = loadeds[0];
      }
      if (this.useModals && !this.modals && this.templates) {
        this.modals = this.templates;
      }
      this.$box_container = $(this.boxContainer);
      this._prepareTemplateCall();
      // Page loader
      let event;
      if (this.activeOption) {
        this._context = this._callFromUrlMode();
        if (this._context.activeOption) {
          event = this._context.e;
        }
      } else {
        event = this._getDefaultStartingEvent();
      }

      if (event) {
        this._onClickCallTemplate(event);
      }
      return this._super.apply(this, arguments);
    },

    /**
     * Prepara los parametros para hacer carga automatica segun el mode= de la url
     * @return {object}
     */
    _callFromUrlMode: function () {
      let context = {
        hash: window.location.hash.split("#"),
        params: {},
        activeOption: null,
        e: null,
      };
      if (context.hash.length > 1) {
        context.hash[1].split("&").map((v, i) => {
          let pairs = v.split("=");
          context.params[pairs[0]] = pairs[1];
        });
        if (utils.getKey(context.params, "mode")) {
          let $btn = $(this.selector).find(
            '[data-call="' + context.params["mode"] + '"]'
          );
          if ($btn.length > 0) {
            context.e = { currentTarget: $btn[0] };
          }
          context.activeOption = context.params["mode"];
        }
      }

      if (!context.activeOption && this.activeOption) {
        context = this._getDefaultStartingFromContext(context);
      }
      return context;
    },

    /**
     * Retorna el evento original por defecto (Primer boton ejecutable que encuentra)
     * @return {object}
     */
    _getDefaultStartingEvent: function () {
      return {
        currentTarget: $(this.btnSelector)[0],
      };
    },

    /**
     * Genera la data por default a cargar cuando el context.activeOption es null.
     * @param {object} context
     * @params {string} context.activeOption
     * @param {object} context.e
     * @return {object} context recontruido.
     */
    _getDefaultStartingFromContext: function (context) {
      if (!context.activeOption) {
        context.activeOption = this.activeOption;
        context.e = this._getDefaultStartingEvent();
      }
      return context;
    },

    /**
     * @description Renderiza un template indicado llamando tambien a preloader open y close a demas de mensajes en caso
     * de algun error.
     * @param {string} template_id : 'modulo.{template_id}'
     * @param {object} data : datos para el template
     * @param {callable} do_callback  : Callback a ejecutar en caso de necesitarse.
     */
    _render: function (
      template_id,
      data = {},
      params = {},
      do_callback = false
    ) {
      let it = this;
      it.templates.then(() => {
        if (utils.getKey(data, "status", "ok") == "ok") {
          let container;

          if (utils.getKey(params, "container")) {
            container = $(params["container"]);
          } else {
            container = it.$box_container;
          }

          it._writeTemplateContent(container, template_id, data);

          if (it.useModals) {
            it._prepareModal();
          }
          if (it.$box_container.find("form").length > 0) {
            it._prepareForm(it.$box_container);
          } else {
            it._prepareTemplateCall();
          }

          if (it.$box_container.find(".toll-carousel").length > 0) {
            it._callCarousels(it.$box_container);
          }
          if (it.$box_container.find("table.table").length > 0) {
            let configs = { buttons: [] };
            it._prepareDatatable(it.$box_container, configs);
          }

          if (do_callback) {
            do_callback.call();
          }
          if (utils.preloader.is_active()) {
            utils.preloader.close();
          }
          if (utils.getKey(data, "popup")) {
            toastr.info(data["popup"]["message"]);
          }
        } else {
          toastr.error(data["message"]);
          utils.preloader.close();
        }
        if (it.$btn) {
          it.$btn.attr("disabled", false);
        }
      });
    },

    _getTemplateContent: function (template_id, data) {
      this.templateContent = qweb.render(
        "vehicle_toll_admin." + template_id,
        data
      );
      return this.templateContent;
    },

    _writeTemplateContent: function (container, template_id, data) {
      container.html(this._getTemplateContent(template_id, data));
    },

    /**
     * Prepara un modal para ser cargado al presionar el boton .call-modal
     * este tendra atributos internos como data-url=ruta del controlador y data-modal=id del template del modal.
     * @param {string} selector : queryselector
     */
    _prepareModal: function (event = "click", selector = false, fn = false) {
      let it = this;
      if (!selector) {
        selector = this.btnModalSelector;
      }
      if (!fn) {
        fn = function (response) {
          /* Este callback solo se ejecuta si el boton del llamado contiene el elemento data-url y donde
                        'response' es la respuesta del controlador */
          let status = utils.getKey(response, "status"),
            refresh_box_id = utils.getKey(response, "refresh"),
            message = utils.getKey(response, "message");
          if (status == "ok") {
            toastr.success(message);
            if (refresh_box_id) {
              /* el controlador puede retornar un 'refresh' que indica el id del template que se ubicara
                                y debe existir un boton que tenga data-call="{refresh}" como atributo con la propiedades a extraer.
                                si el refresh es 'table.' hace referencia a un objeto datatable creado en el objeto principal como
                                this.table[key] = new DataTable()
                            */
              if (refresh_box_id.indexOf("table.") == 0) {
                it._actionTableItem(refresh_box_id, response);
              } else {
                it._onClickCallTemplate({
                  currentTarget: $(
                    'button[data-call="' + refresh_box_id + '"]'
                  )[0],
                });
              }
            }
            it.Modal.action_close();
          } else {
            toastr.error(message);
          }
        };
      }
      this.Modal = new utils.Modals(it, ".modal");
      this.Modal.on(event, selector, fn);
    },

    /**
     * Preparar llamado a nuevos elementos agregados posterior a la carga
     * @param {string} selector : queryselector
     */
    _prepareTemplateCall: function (selector = false) {
      let it = this;
      if (!selector) {
        selector = this.btnSelector;
      }
      $(selector).each(function () {
        $(this)
          .unbind("click")
          .bind("click", function (e) {
            e.preventDefault();
            if ($(e.currentTarget).hasClass(it.removable_class)) {
              $(e.currentTarget).removeClass(it.removable_class);
            }
            it._onClickCallTemplate(e);
          });
      });
    },

    /**
     * Preparar la data del formulario antes de ser enviada
     * @param {HTMLobject} form
     * @return {object} {field: value}
     */
    _prepareFormParams(form) {
      return utils.formdata(form);
    },

    /**
     * Buscar y preparar formularios
     * @param {jquery} $parent
     * @param {callable} before : Se ejecuta antes de enviar el form
     * @param {callable} success: Se ejecuta luego del retorno en la peticion pero antes de accionar elementos
     * @param {callable} finish: Se ejecuta luego de todo el flujo base.
     */
    _prepareForm: function ($parent, success = false, finish = false) {
      let it = this;
      $parent.find("form").each(function () {
        let $form = $(this);
        it._prepareFormAction($form, success, finish);
      });
    },

    _prepareFormAction: function ($form, success = false, finish = false) {
      let it = this;

      const underliner = ($form, $element) => {
        let $underline = $form.find(
          'span.underline[for="' + $element.attr("id") + '"]'
        );
        let value = typeof $element.val() == "undefined" ? "" : $element.val();
        if ($element[0].localName == "label") {
          value = $element.text();
        }
        if ($underline.length > 0) {
          let w = "0";
          if (value != "") {
            w = "98.5%";
          }
          $underline.animate({ width: w }, 300);
        }
      };

      this._formSendAction($form, "submit", success, finish);

      $form.find(".form-control").each(function () {
        let $input = $(this);
        setTimeout(function () {
          underliner($form, $input);
        }, 300);
        $input.unbind("focus, blur").bind("focus, blur", function () {
          underliner($form, $(this));
        });
      });

      // Accion especial para cancelar
      let $special_cancel = $form.find("button.special-cancel");
      if ($special_cancel.length > 0) {
        it._prepareTemplateCall("button.special-cancel");
      }
    },

    _formSendAction: function (
      $form,
      event_name,
      callback = false,
      success = false,
      finish = false
    ) {
      let it = this;
      if (!callback) {
        callback = function (e) {
          e.preventDefault();
          utils.preloader.open();
          it._rpc({
            route: $form.attr("action"),
            params: it._prepareFormParams(this),
          }).then((response) => {
            let message = utils.getKey(response, "message"),
              status = utils.getKey(response, "status"),
              refresh_box_id = utils.getKey(response, "refresh");
            utils.preloader.close();
            if (message && status) {
              if (status == "ok") {
                toastr.success(message);
              } else {
                toastr.error(message);
                return false;
              }
            }

            if (success) {
              success(response, status, $form[0], refresh_box_id);
            }

            if (refresh_box_id) {
              /* el controlador puede retornar un 'refresh' que indica el id del template que se ubicara
                                y debe existir un boton que tenga data-call="{refresh}" como atributo con la propiedades a extraer.
                            */
              if (refresh_box_id.indexOf("table.") == 0) {
                it._actionTableItem(refresh_box_id, response);
              } else {
                it._onClickCallTemplate({
                  currentTarget: $(
                    'button[data-call="' + refresh_box_id + '"]'
                  )[0],
                });
              }
            } else {
              let $special_save = $form.find("button.special-save");
              if ($special_save.length > 0) {
                it._onClickCallTemplate({
                  currentTarget: $special_save[0],
                });
              }
            }

            if (finish) {
              finish(response, status, $form[0], refresh_box_id);
            }
          });
        };
      }
      $form.unbind(event_name).bind(event_name, callback);
    },

    /**
     * Preparar busqueda y accionamiento de datatables
     * @param {JqueryObject} $parent : Contenedor base donde se encuentra integrada la tabla
     * @param {object} configs : Configuraciones de la tabla
     */
    _prepareDatatable: function ($parent, configs = {}) {
      let it = this;
      let table = $parent.find("table.table");
      let table_id = $(table).data("table_id") || null;
      if (table_id) {
        it.table[table_id] = new utils.DataTable(
          'table[data-table_id="' + table_id + '"]',
          configs
        );
        this.last_table_id = table_id;
      }
    },

    /**
     * Buscar y arrancar Carousels disponibles
     * @param {jquery} $parent
     */
    _callCarousels: function ($parent) {
      $parent.find(".toll-carousel").each((index, carousel) => {
        let $carousel = $(carousel);
        Carousel._jQueryInterface.call($carousel, $carousel.data());
      });
    },

    /**
     * Agrega uno o varios elementos a la tabla.
     * @param {string} refresh_box_id
     * @param {object} options
     */
    _actionTableItem: function (refresh_box_id, options) {
      let it = this;
      if ((utils.getKey(this.table ? this.table : {}), refresh_box_id)) {
        let clear = utils.getKey(options, "clear", true),
          data = utils.getKey(options, "data", []),
          type = utils.getKey(options, "refresh_type");
        if (clear) {
          this.table[refresh_box_id].instance.clear();
        } else {
          // Agregando acciones {buttons} a la lista de la tabla si es requerido.
          let d = data;
          d.forEach((row, i) => {
            row.forEach((col, pos) => {
              if (typeof col == "object") {
                let html = "";
                utils.getKey(col, "template_ids", []).forEach((template_id) => {
                  let context = utils.getKey(col, "data", {});
                  context["extra_class"] = it.removable_class;
                  html += qweb.render(
                    "vehicle_toll_admin." + template_id,
                    context
                  );
                });
                data[i][pos] = html;
              }
            });
          });
        }
        if (type == "add") {
          this.table[refresh_box_id].instance.rows.add(data).draw();
        } else if (type == "update" || type == "remove") {
          let $reference_row = $('tr[for="' + this.cached_record_id + '"]');
          if (type == "update") {
            it.table[refresh_box_id].instance
              .row($reference_row)
              .data(data[0])
              .draw();
          } else {
            $reference_row.fadeOut(400, function () {
              $(this).remove();
              it.table[refresh_box_id].instance
                .rows($reference_row)
                .remove()
                .draw(false);
            });
          }
        }
        // evaluar si requiere accionamiento de llamado a templates
        this._prepareModal(
          "click",
          this.btnModalSelector + "." + this.removable_class
        );
        this._prepareTemplateCall(
          this.btnSelector + "." + this.removable_class
        );
      }
    },

    setLocationUrl: function (url, data_call) {
      if (
        this.writableUrls.length > 0 &&
        this.writableUrls.indexOf(data_call) == -1
      ) {
        return false;
      }
      window.location.hash = url;
    },

    /**
     * Se activa al dar click sobre cualquiera de los button.t-call
     * @param {object} e
     */
    _onClickCallTemplate: function (e) {
      this.$btn = $(e.currentTarget);
      let _call = this.$btn.data("call");

      if (!_call) {
        return;
      }

      this._callTemplate(this.$btn.data("url"), _call, this.$btn.data());
      this.setLocationUrl("mode=" + _call, _call);

      if (this.$btn.hasClass("alter-active")) {
        $(this.btnSelector).each(function () {
          if ($(this).hasClass("alter-active")) {
            $(this).removeClass("bg-dark-medium").addClass("btn-default");
          }
        });
        this.$btn.addClass("bg-dark-medium").removeClass("btn-default");
      }
    },
    /**
     * Renderizar templates en el 'callable_template' div
     * @param {string} url
     * @param {string} call
     */
    _callTemplate: function (url, call, params = {}, do_callback = null) {
      let it = this;
      url = typeof url != "undefined" ? url : false;
      if (url) {
        if (utils.getKey(params, "blockUi", 1) === 1) {
          utils.preloader.open();
        } else {
          if (it.$btn) {
            it.$btn.attr("disabled", true);
          }
        }

        this._rpc({
          route: url,
          params: params,
        })
          .then((response) => {
            it._render(call, response, params, do_callback);
          })
          .catch((error) => {
            utils.preloader.close();
            toastr.error(error["message"]["message"]);
          });
      } else {
        it._render(call, {}, params, do_callback);
      }
    },
  });

  return BaseWebsiteView;
});
