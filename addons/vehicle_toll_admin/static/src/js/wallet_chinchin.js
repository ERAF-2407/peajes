odoo.define("vehicle_toll_admin.wallet_chinchin_recharge", function (require) {
  "use strict";

  var publicWidget = require("web.public.widget");
  var core = require("web.core");
  var _t = core._t;

  // --- Notificación visual tipo prepaidCard, pero dentro del modal ---
  function showChinchinNotification($modalBody, message, isSuccess, onClose) {
    var title = isSuccess ? "¡Pago Registrado!" : "¡Error!";
    var iconClass = isSuccess
      ? "fa-check-circle text-success"
      : "fa-times-circle text-danger";

    var $content = $(
      '<div style="text-align: center; padding: 2rem 0;">'
    ).append(
      $('<div style="margin-bottom: 1.5rem;">').append(
        $('<i class="fa ' + iconClass + '" style="font-size: 3.5rem;">')
      ),
      $('<p class="lead" style="margin-bottom: 0; font-size: 1.25rem;">').text(
        message
      )
    );

    $modalBody.html($content);

    // Cierre automático a los 3 segundos si no se cierra manualmente
    setTimeout(function () {
      if (typeof onClose === "function") onClose();
    }, 3000);
  }

  publicWidget.registry.WalletChinchinRecharge = publicWidget.Widget.extend({
    selector: "#walletChinchinModal",
    template: "vehicle_toll_admin.wallet_chinchin_recharge",
    events: {
      "submit #form_chinchin_recharge": "_onSubmitRecharge",
    },

    start: function () {
      this._originalModalBody = this.$el.find(".modal-body").html();
      var self = this;
      this.$el.on("show.bs.modal", function () {
        self.$el.find(".modal-body").html(self._originalModalBody);
      });
      return this._super.apply(this, arguments);
    },

    _onSubmitRecharge: function (ev) {
      ev.preventDefault();
      var $form = $(ev.currentTarget);
      var amount = $form.find("#amount").val();
      if (!amount || isNaN(amount) || Number(amount) <= 0) {
        this._showAlert(
          _t("Debe ingresar un monto válido mayor a cero."),
          "danger"
        );
        return;
      }
      var $modalBody = $form.closest(".modal-body");
      $form.remove();
      $modalBody.append(`
          <div style="width:100%;display:flex;flex-direction:column;align-items:center;justify-content:center;height:150px;">
            <div class="loader" style="display: flex; justify-content: center; align-items: center;">
              <div class="circle"></div>
              <div class="circle"></div>
              <div class="circle"></div>
              <div class="circle"></div>
            </div>
            <div style="margin-top:18px;font-weight:500;color:#111;font-size:1.1rem;">Procesando Orden</div>
          </div>
      `);
      var data = {
        identity_number: $form.find("#identity_number").val(),
        phone: $form.find("#phone").val(),
        amount: amount,
        reference: $form.find("#reference").val(),
      };
      var self = this;
      this._rpc({
        route: "/wallet/chinchin",
        params: data,
      })
        .then(function (result) {
          if (
            result &&
            (result.status === "Success" || result.status === true)
          ) {
            self._showAlert(
              result.message || _t("Recarga enviada correctamente."),
              "success"
            );
            $form[0].reset();
            if (result.data && result.data.url) {
              self._showChinchinModal(result.data.url, result.data);
            }
          } else {
            self._showAlert(
              (result && result.message) ||
                _t("Ocurrió un error en la recarga."),
              "danger"
            );
          }
        })
        .catch(function (err) {
          self._showAlert(
            _t("Ocurrió un error inesperado al enviar la recarga."),
            "danger"
          );
        });
    },

    _showAlert: function (message, type) {
      // Puedes dejar esto vacío o solo para debug, ya no se usa para la notificación final
    },

    _showChinchinModal: function (url, chinchinData) {
      $("#walletChinchinModal").modal("hide");

      if ($("#chinchinPaymentModal").length === 0) {
        $("body").append(`
      <div class="modal fade" id="chinchinPaymentModal" tabindex="-1" aria-labelledby="chinchinPaymentModalLabel" aria-hidden="true">
        <div class="modal-dialog modal-lg modal-dialog-centered">
          <div class="modal-content">
            <div class="modal-header">
              <h5 class="modal-title" id="chinchinPaymentModalLabel">Pago Chinchin</h5>
            </div>
            <div class="modal-body p-0" style="height: 80vh; overflow:hidden;">
              <iframe id="chinchinPaymentIframe" src="" style="width:100%;height:100%;border:none;display:block;" scrolling="no" allowfullscreen></iframe>
            </div>
            <div class="modal-footer">
              <button type="button" class="btn btn-secondary t-call special-cancel" data-dismiss="modal">
                <i class="fa fa-ban"></i> Cerrar
              </button>
            </div>
          </div>
        </div>
      </div>
    `);
      }
      var $modal = $("#chinchinPaymentModal");
      var $modalBody = $modal.find(".modal-body");
      var originalBody = $modalBody.html();

      $("#chinchinPaymentIframe").attr("src", url);
      $modal.modal("show");
      const loadingText = document.querySelector(".loading-text");
      let count = 11;

      const updateNumber = () => {
        const loadingText = document.querySelector(".loading-text");
        if (!loadingText) return; // Evita el error si no existe aún
        loadingText.classList.add("hide");

        setTimeout(() => {
          count--;
          if (count >= 0) {
            loadingText.textContent = count;
            loadingText.classList.remove("hide");
          }
        }, 300);

        if (count > 0) {
          setTimeout(updateNumber, 1000);
        }
      };

      var self = this;
      var validated = false;
      $modal.off("hidden.bs.modal").on("hidden.bs.modal", function () {
        if (validated) {
          validated = false;
          return;
        }
        if (chinchinData && chinchinData.idOrder) {
          setTimeout(updateNumber, 1000);
          validated = true;
          $modalBody.html(`
              <div style="width:100%;display:flex;flex-direction:column;align-items:center;justify-content:center;height:300px;">
                <div class="loading-wrapper">
                  <div class="loading"></div>
                  <span class="loading-text"></span>
                  </div>
                <div style="margin-top:18px;font-weight:500;color:#111;font-size:1.1rem;">Validando Pago...</div>
              </div>
            `);
          $modal.modal("show");

          $.ajax({
            url: "/wallet/chinchin/confirm",
            type: "POST",
            contentType: "application/json",
            data: JSON.stringify(chinchinData),
            success: function (result) {
              if (result && result.result) {
                result = result.result;
              }
              if (typeof result === "string") {
                try {
                  result = JSON.parse(result);
                } catch (e) {
                  result = {
                    status: "failed",
                    message: "Respuesta inesperada del servidor.",
                  };
                }
              }
              var status = result.status ? result.status.toLowerCase() : "";
              console.log(status, result);
              var isSuccess = status === "success";
              var isPending = status === "pending";
              showChinchinNotification(
                $modalBody,
                result.message ||
                  (isSuccess
                    ? "Pago realizado correctamente"
                    : isPending
                    ? "El pago está en proceso. Por favor, espera unos segundos y vuelve a consultar."
                    : "El pago no fue realizado."),
                isSuccess
                // function () {
                //   $modal.modal("hide");
                // }
              );
            },
            error: function () {
              showChinchinNotification(
                $modalBody,
                "Error al verificar el pago.",
                false
                // function () {
                //   $modal.modal("hide");
                // }
              );
            },
          });
        } else {
          // Si el usuario cancela antes de pagar, restaurar el formulario
          var $walletModal = $("#walletChinchinModal");
          $walletModal.find(".modal-body").html(self._originalModalBody);
          $walletModal.modal("show");
        }
      });
    },
  });
});
