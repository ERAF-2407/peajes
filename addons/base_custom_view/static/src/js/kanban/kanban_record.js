odoo.define('base_custom_view.KanbanRecord', function (require) {
    "use strict";

    var KanbanRecord = require('web.KanbanRecord');
    
    KanbanRecord.include({
        _onKanbanActionClicked: function(event){
            event.preventDefault();
            var $action = $(event.currentTarget);
            var type = $action.data('type');
            switch (type) {
                case 'js':{
                    this.trigger_up($action.data('name'))
                    return;
                }
            }
            return this._super.apply(this, arguments);
        },
    });
});