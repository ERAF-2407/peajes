odoo.define("vehicle_toll_admin.prepaid_consult", function (require) {
  "use strict";

  let ajax = require("web.ajax");
  let notification = require("vehicle_toll_admin.wallet_payment");
  let Dialog = require("web.Dialog");
  const _t = require("web.core")._t;

  function formatRif() {
    let type = $("#rif_ci_type_consult").val();
    let number = $("#rif_ci_number_consult").val();
    $("#rif_ci_consult").val(type + number);
  }

  function resetForm() {
    $("#rif_ci_type_consult").val("V").trigger("change");
    $("#rif_ci_number_consult").val("");
    $("#rif_ci_consult").val("");
    $(".invalid-feedback").hide();
    $(".is-invalid").removeClass("is-invalid");
  }

  const StateColor = (state) => {
    switch (state) {
      case "confirmed":
        return "table-success";
      case "draft":
        return "table-warning";
      case "cancelled":
        return "table-danger";
      default:
        return "";
    }
  };

  const translateState = (state) => {
    const translations = {
      confirmed: "Confirmado",
      draft: "Por Confirmar",
      cancelled: "Cancelado",
    };
    return translations[state] || state;
  };

  function showResultsModal(response) {
    $("#prepaidConsultModal").modal("hide");

    let movements = response.movements;

    let table =
      movements != null
        ? `<div class="table-responsive" style="max-height: 400px; overflow-y: auto;">
    <table class="table table-striped table-hover">
      <thead class="thead-light">
        <tr>
          <th>Cantidad</th>
          <th>N.Referencia</th>
          <th>Estado</th>
          <th>Fecha</th>
        </tr>
      </thead>
      <tbody ">
        ${movements
          .map(
            (registro) => `
          <tr class="${StateColor(
            registro.state
          )}" style="text-transform: capitalize">
            <td>${registro.amount + " Bs." || "N/A"}</td>
            <td>${registro.reference || "N/A"}</td>
            <td>${translateState(registro.state) || "N/A"}</td>
            <td>${registro.date || "--/--/----"}</td>
          </tr>
        `
          )
          .join("")}
      </tbody>
    </table>
  </div>`
        : "";

    let content = `
     <div class="container-fluid p-3" style="overflow-x: hidden";">
        <div class="row justify-content-between text-center">
          <div class="col-md-4 border-right">
            <h6 class="text-muted">Cliente</h6>
            <p class="font-weight-bold text-truncate" >${
              response.client || "N/A"
            }</p>
          </div>
          <div class="col-md-3 border-right">
            <h6 class="text-muted">Identificación</h6>
            <p class="font-weight-bold">${response.identification || "N/A"}</p>
          </div>
          <div class="col-md-4">
            <h6 class="text-muted">Saldo</h6>
            <p class="font-weight-bold">Bs ${parseFloat(response.amount || 0).toFixed(2)}</p>
          </div>
          ${table}
        </div>
      </div>
    `;

    new Dialog(this, {
      title: "Consulta de Saldo",
      size: "medium",
      $content: $(content),
      buttons: [
        {
          text: "Cerrar",
          close: true,
          classes: "btn-primary",
        },
      ],
    }).open();
  }

  $(document).ready(function () {
    $("#rif_ci_type_consult").change(function () {
      formatRif();
    });

    $("#rif_ci_number_consult").on("input", function () {
      formatRif();
    });

    $(".modal").on("keypress", "input", function (e) {
      if (e.which === 13) {
        e.preventDefault();
        e.stopPropagation();
        $("#btn-consult").click();
        return;
      }
    });

    $("#prepaidConsultModal").on("hidden.bs.modal", resetForm);
    $(".special-cancel").click(resetForm);

    $("#btn-consult").click(function (ev) {
      ev.preventDefault();
      ev.stopPropagation();

      let $button = $(this);
      let $form = $("#form_prepaid_consult");

      formatRif();

      if ($("#rif_ci_number_consult").val().length < 6) {
        notification.showNotification(
          "La identificacion debe tener mas de 6 caracteres",
          "Fallo en entrada"
        );
        return;
      }

      let formData = {
        rif_ci: $("#rif_ci_consult").val(),
      };

      $button.prop("disabled", true);
      $button.prepend('<i class="fa fa-spinner fa-spin mr-2"></i>');

      ajax
        .jsonRpc($form.attr("action"), "call", formData)
        .then(function (response) {
          if (!response.client) {
            notification.showNotification(
              "No existe una tarjeta con la identificación:" + formData.rif_ci,
              "Fallo en la busqueda"
            );
            return;
          }
          if (response) {
            showResultsModal(response);
          }
        })
        .catch(function (error) {
          notification.showNotification(
            "Ocurrió un error al realizar la consulta",
            "Error"
          );
        })
        .finally(function () {
          $button.prop("disabled", false);
          $button.find(".fa-spinner").remove();
        });
    });
  });
});
