odoo.define('vehicle_toll_admin.confirm_notify', function (require) {
    "use strict";

    var FormController = require('web.FormController');

    FormController.include({
        _updateConfirmNotify: function () {
            var record = this.model.get(this.handle);
            if (!record || !record.data) return;

            var confirm_val = record.data.confirm;
            var $notify = this.$el.find('#confirm_notify');

            if (confirm_val === true) {
                var turnoTexto = '(Sin turno asignado)';

                if (record.data.turn_id && record.data.turn_id.data) {
                    turnoTexto = record.data.turn_id.data.display_name;
                } else if (record.data.turn_id && record.data.turn_id[1]) {
                    turnoTexto = record.data.turn_id[1];
                }

                $notify.find('#turn_display_name').text(turnoTexto);

                $notify.stop(true, true).fadeIn().css({
                    transform: 'translateY(0)',
                    opacity: 1
                });

                clearTimeout(this._notifyTimeout);

                // Ocultar por sg
                this._notifyTimeout = setTimeout(function () {
                    $notify.fadeOut();
                }, 8000);

                $notify.off('click').on('click', function () {
                    $(this).fadeOut();
                });

            } else {
                $notify.fadeOut();
            }
        },

        _update: function () {
            this._super.apply(this, arguments);
            if (this.$el.closest('.modal').length) {
                this._updateConfirmNotify();
            }
        },

        _onFieldChanged: function (event) {
            this._super.apply(this, arguments);
            if (event.data.changes && ('confirm' in event.data.changes || 'turn_id' in event.data.changes)) {
                var self = this;
                setTimeout(function () {
                    self._updateConfirmNotify();
                }, 100);
            }
        },

        start: function () {
            var self = this;
            return this._super.apply(this, arguments).then(function () {
                self.$el.find('#confirm_notify').hide();
                self.$el.on('click', '#confirm_notify .close', function (e) {
                    e.stopPropagation();  
                    self.$el.find('#confirm_notify').fadeOut();
                });

                self._updateConfirmNotify();
            });
        },
    });
});
