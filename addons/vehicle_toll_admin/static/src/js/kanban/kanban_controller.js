odoo.define('vehicle_toll_admin.KanbanController', function (require) {
    "use strict";

    var KanbanController = require('web.KanbanController');
    var session = require('web.session');

    KanbanController.include({
        custom_selectors: {
            body: 'body',
            action_toggle_mode: 'button[data-name="action_toggle_mode"]'
        },

        custom_events: _.extend({}, KanbanController.prototype.custom_events, {
            action_toggle_mode: '_onToggleMode',
        }),

        start: function () {
            var self = this;
            var defs = this._super.apply(this, arguments);
            defs.then(function(){
                if(session.knight_mode){
                    $(self.custom_selectors.body).addClass('knight-mode');
                    self.$el.find(self.custom_selectors.action_toggle_mode).addClass('knight_mode-active');
                    self._alter_icons(!session.knight_mode);
                }
            }).catch( e => console.log(e));
            return defs;
        },
        
        _onToggleMode: function(event){
            var self = this;
            var mode_on = $(self.custom_selectors.body).hasClass('knight-mode');
            self._rpc({
                route: '/web/dataset/call_button',
                params: {
                    model: 'res.users',
                    method: 'session_toggle_mode',
                    args: [session.uid, !mode_on],
                    kwargs: { context: {} },
                }
            }).then(function(response){
                $(self.custom_selectors.body).toggleClass('knight-mode');
                $(self.custom_selectors.action_toggle_mode).toggleClass('knight_mode-active');
                self._alter_icons(mode_on);
            }).catch( e => console.log(e));;
        },

        _alter_icons: function(mode_on){                            
            var folder_old = 'black', folder_new = 'white';
            if(mode_on){
                folder_old = 'white', folder_new = 'black';
            }
            $('.oe_kanban_action img').each(function(){
                var src = $(this).attr('src');
                $(this).attr('src', src.replace(folder_old, folder_new));
            });
        }
    });
});