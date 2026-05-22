odoo.define("vehicle_toll_admin.wallet_balance", function (require) {
  "use strict";

  var ajax = require("web.ajax");
  var core = require("web.core");
  var Widget = require("web.Widget");
  var _t = core._t;

  var WalletBalance = Widget.extend({
    selector: "#wallet_box_display_container",
    events: {
      "click #btn-refresh": "_onConfirmClick",
    },
    init: function (parent) {
      this._super.apply(this, arguments);
    },

    willStart: function () {
      return $.when(
        ajax.loadXML(
          "/vehicle_toll_admin/static/src/xml/show_data.xml",
          core.qweb
        ),
        this._super.apply(this, arguments)
      );
    },

    start: function () {
      var self = this;
      $(document).on("show.bs.modal", "#walletBankModal", function () {
        if (window.odoo.session_info.user_id) {
          self._fetchBalanceData();
        }
      });

      $(document).on("click", "#btn-refresh", function () {
        self._fetchBalanceData();
      });

      return this._super.apply(this, arguments);
    },

    _fetchBalanceData: function () {
      ajax.jsonRpc("/wallet/ajax/balances", "call", {}).then(function (data) {
        if (data) {
          var walletData = data.wallet;
          var $container = $("#wallet_box_display_container");
          if ($container.length) {
            var html = core.qweb.render(
              "vehicle_toll_admin.wallet_box_display",
              {
                balance: walletData.balance,
                deferred_balance: walletData.deferred_balance,
                total_balance: walletData.total_balance,
              }
            );
            $container.html(html);
          }
        }
      });
    },
  });

  $(document).ready(function () {
    if ($("#walletBankModal").length) {
      new WalletBalance().appendTo($("body"));
    }
  });

  return WalletBalance;
});
