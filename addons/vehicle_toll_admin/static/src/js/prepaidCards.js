odoo.define("vehicle_toll_admin.wallet_payment", function (require) {
  "use strict";

  var ajax = require("web.ajax");
  var core = require("web.core");
  var Dialog = require("web.Dialog");

  function showNotification(message, isSuccess) {
    var title = isSuccess ? "¡Pago Registrado!" : "¡Error!";
    var iconClass = isSuccess
      ? "fa-check-circle text-success"
      : "fa-times-circle text-danger";

    if (isSuccess) {
      $("#walletBankModal").modal("hide");
      setTimeout(function () {
        notificationModal.close();
      }, 3000);
    }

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

    var notificationModal = new Dialog(null, {
      title: title,
      size: "medium",
      $content: $content,
      buttons: [
        {
          text: "Aceptar",
          classes: isSuccess ? "btn-primary" : "btn-secondary",
          close: true,
          click: function () {
            if (isSuccess) {
              reloadAndReset();
            }
          },
        },
      ],
      technical: false,
      backdrop: true,
    }).open();

    notificationModal.opened().then(function () {
      var $modal = notificationModal.$el.closest(".modal");

      $modal.css({
        display: "block",
        "z-index": "1060",
      });

      $modal.find(".modal-dialog").css({
        position: "fixed",
        top: "50%",
        left: "50%",
        transform: "translate(-50%, -50%)",
        "max-width": "400px",
        margin: "0",
        width: "auto",
      });

      $modal.find(".modal-content").css({
        border: "none",
        "box-shadow": "0 5px 15px rgba(0,0,0,0.3)",
      });

      $modal.find(".modal-header").css({
        "border-bottom": "none",
        "padding-bottom": "0",
        "justify-content": "center",
      });

      $modal.find(".modal-body").css({
        padding: "2rem",
      });

      if (!isSuccess) {
        setTimeout(function () {
          notificationModal.close();
        }, 3000);
      }
    });

    return notificationModal;
  }

  function formatRif() {
    var documentValue = $("#document").val();
    if (documentValue.length > 0 && isNaN(documentValue[0])) {
      $("#document").val(
        documentValue[0].toUpperCase() + documentValue.slice(1)
      );
    }
  }

  function resetForm() {
    $("#payment_method").val("");
    $("#document").val("");
    $("#amount").val("");
    $("#reference").val("");
    $("#payment_date").val("");
    $(".invalid-feedback").hide();
    $(".is-invalid").removeClass("is-invalid");
  }

  function reloadAndReset() {
    sessionStorage.setItem("shouldResetForm", "true");
    location.reload();
  }

  $(document).ready(function () {
    if (sessionStorage.getItem("shouldResetForm") === "true") {
      resetForm();
      sessionStorage.removeItem("shouldResetForm");
    }

    $(".modal").on("keypress", "input", function (e) {
      if (e.which === 13) {
        e.preventDefault();
        e.stopPropagation();
        return false;
      }
    });

    $("#walletBankModal").on("hidden.bs.modal", resetForm);
    $(".special-cancel").click(resetForm);

    $("#btn-recharge-confirm").click(function (ev) {
      ev.preventDefault();
      var $form = $("#form_payment_send");

      if ($("#document").val().length < 4) {
        showNotification("El número debe tener al menos 6 dígitos", false);
        return;
      }

      if (!$form[0].checkValidity()) {
        $form[0].reportValidity();
        return;
      }

      var $button = $(this);
      $button.prop("disabled", true);
      $button.prepend('<i class="fa fa-spinner fa-spin mr-2"></i>');
      formatRif();

      var formData = {
        method: $("#payment_method").val(),
        rif_ci: $("#document").val(),
        amount: $("#amount").val(),
        reference: $("#reference").val(),
        payment_date: $("#payment_date").val(),
      };
      console.log(formData);
      ajax
        .jsonRpc($form.attr("action"), "call", formData)
        .then(function (response) {
          if (response.status === "failed") {
            showNotification(response.message, false);
          } else {
            showNotification("Pago correctamente registrado", true);
          }
        })
        .catch(function (error) {
          showNotification(
            "Error: " + (error.message || error.data.message),
            false
          );
        })
        .finally(function () {
          $button.prop("disabled", false);
          $button.find(".fa-spinner").remove();
        });
    });
  });
  return {
    showNotification: showNotification,
    formatRif: formatRif,
    resetForm: resetForm,
  };
});
