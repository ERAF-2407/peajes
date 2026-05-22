odoo.define('vta.CrashManagerTitle', function(require){

    var CrashManage = require('web.CrashManager').CrashManager;
    var core = require('web.core');
    qweb = core.qweb,
    _t = core._t;

    return CrashManage.include({
        _displayWarning: function(message, title, options){
            title = _t("Notification!")
            return this._super(message, title, options)
        }
    })
});