odoo.define('base_custom_view.tools', function (require) {
    "use strict";
    
    /**
     * Aplica la clase body-custom-view sobre la vista kanban
     * del modelo base.custom.menu
     *
     * @param {Promise} defs
     * @param {string} modelName
     * @returns {void}
     */
    const afterDefsSetBodyClass = function(defs, modelName){
        defs.then(function(){
            var custom_classes = 'body-custom-view';
            if(modelName == 'base.custom.menu'){
                $('body').addClass(custom_classes);
            }else{
                $('body').removeClass(custom_classes);
            }
        }).catch( e => console.log(e));
        return;
    }

    return {
        afterDefsSetBodyClass: afterDefsSetBodyClass,
    }; 
});
    