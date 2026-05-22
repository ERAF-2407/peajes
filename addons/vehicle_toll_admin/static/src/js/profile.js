odoo.define('vehicle_toll_admin.ProfileView', function(require){
    const animation = require('website.content.snippets.animation'),
          BaseWebsiteView = require('vehicle_toll_admin.BaseWebsiteView');

    animation.registry.ProfileView = BaseWebsiteView.extend({
        selector: 'div#profile_page',
        templatesList: ['/vehicle_toll_admin/static/src/xml/profile.xml'],
        activeOption: 'profile_info',

        /**
         * @override : Fix error para que no se intente cargar la plantilla si
         * si el activeOption no coincide ya que tambien se ejecuta desde el vehicle.js
         */
        _callFromUrlMode: function(){
          	return { e: false}
        },
    })
})
