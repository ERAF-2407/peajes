odoo.define('base_custom_view.ActionManager', function (require) {
    "use strict";  

    var ActionManager = require('web.ActionManager');
    var tools = require('base_custom_view.tools');

    ActionManager.include({
        _restoreController: function (controllerID) {
            var defs = this._super.apply(this, arguments);
            var controller = this.controllers[controllerID];
            tools.afterDefsSetBodyClass(defs, this.actions[controller.actionID].res_model);
            return defs;
        },
    });
});