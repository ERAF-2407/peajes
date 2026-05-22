odoo.define("vehicle_toll_admin.WebsiteMenu", function (require) {
  const animation = require("website.content.snippets.animation"),
    BaseWebsiteView = require("vehicle_toll_admin.BaseWebsiteView"),
    ProfileView = require("vehicle_toll_admin.ProfileView"),
    VehicleView = require("vehicle_toll_admin.VehicleView");

  animation.registry.menuDirectionCall = BaseWebsiteView.extend({
    selector: animation.registry.menuDirection.prototype.selector,
    btnSelector: "a.nav-link, a.dropdown-item",
    boxContainer: "main",
    templatesList: ["/vehicle_toll_admin/static/src/xml/profile.xml"],
    start: function () {
      this._super.apply(this, arguments);
    },

    _on_click_call_template: function (e) {
      let href = e.currentTarget.getAttribute("href");
      if (href != "#") {
        e.currentTarget.setAttribute("data-url", href + "/ajax");
        e.currentTarget.setAttribute(
          "data-call",
          "template" + href.replaceAll("/", "_")
        );
        this._super.apply(this, arguments);
      }
    },

    _writeTemplateContent: function (...arguments) {
      this._super.apply(this, arguments);
      let profile = new ProfileView();
      profile.activeOptionIsDefault = true;
      profile.start();
    },

    // _getDefaultStartingEvent: function(){
    //     return false;
    // },

    setLocationUrl: function (url) {
      window.history.pushState({}, "", this.$btn.attr("href"));
    },

    // findNavLink: function(){
    // 	$(this.selector).find('.nav-link').each(function(){
    // 		$(this).on('click', function(e){
    // 			e.preventDefault()
    // 			let $btn = $(this)
    // 			console.log($btn)
    // 			BaseWebsiteView.prototype._call_template($btn.attr('href'), $btn.data('call'), $btn.data(), function(){
    // 				console.log('ok')
    // 			})
    // 		})
    // 	})
    // },
  });
});
