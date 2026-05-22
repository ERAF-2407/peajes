odoo.define('base_custom_view.KanbanController', function (require) {
    "use strict";

    var KanbanController = require('web.KanbanController');
    var tools = require('base_custom_view.tools');

    KanbanController.include({
        start: function () {
            var defs = this._super.apply(this, arguments);
            tools.afterDefsSetBodyClass(defs, this.modelName);
            return defs;
        }
    });
});