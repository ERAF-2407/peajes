odoo.define('base_custom_view.KanbanView', function (require) {
    "use strict";

    var KanbanView = require('web.KanbanView');

    KanbanView.include({
        init: function (viewInfo, params) {
            if(viewInfo.model == 'base.custom.menu'){
                params.withSearchBar = false;
                params.withControlPanel = false;
            }
            return this._super.apply(this, arguments);
        },
    });
});