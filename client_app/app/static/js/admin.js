function showAlert(message, type) {
  $("#alertArea").empty();
  $("<div>").addClass("alert alert-" + type).text(message).appendTo("#alertArea");
}

function handleRequestError(xhr, fallback) {
  if (xhr.status === 401) {
    window.location.href = "/login";
    return;
  }
  const message = xhr.responseJSON && xhr.responseJSON.error
    ? xhr.responseJSON.error
    : fallback;
  showAlert(message, "danger");
}

function statusBadge(status) {
  return $("<span>").addClass("status-badge status-" + status).text(status);
}

function loadAdminLeaves() {
  $("#loadingIndicator").removeClass("d-none");
  const params = {};
  if ($("#statusFilter").val()) params.status = $("#statusFilter").val();
  if ($("#employeeFilter").val()) params.employee_id = $("#employeeFilter").val();
  if ($("#dateFrom").val()) params.date_from = $("#dateFrom").val();
  if ($("#dateTo").val()) params.date_to = $("#dateTo").val();
  $.get("/client/leaves", params).done(function (data) {
    $("#adminLeaveTable").empty();
    const leaves = data.leave_requests || [];
    if (leaves.length === 0) {
      const row = $("<tr>");
      $("<td>").attr("colspan", "8").addClass("empty-state").text("No leave requests match these filters.")
        .appendTo(row);
      $("#adminLeaveTable").append(row);
    }
    leaves.forEach(function (leave) {
      const row = $("<tr>");
      $("<td>").text(leave.id).appendTo(row);
      $("<td>").text(leave.employee_name + " (#" + leave.employee_id + ")").appendTo(row);
      $("<td>").text(leave.leave_type).appendTo(row);
      $("<td>").text(leave.start_date + " to " + leave.end_date).appendTo(row);
      $("<td>").text(leave.reason).appendTo(row);
      $("<td>").append(statusBadge(leave.status)).appendTo(row);
      $("<td>").text(leave.admin_comment || "-").appendTo(row);
      const actions = $("<td>");
      if (leave.status === "Pending") {
        $("<button>").addClass("btn btn-sm btn-success me-1").text("Approve").on("click", function () {
          const comment = prompt("Optional approval comment:", "");
          decide(leave.id, "Approved", comment);
        }).appendTo(actions);
        $("<button>").addClass("btn btn-sm btn-danger").text("Reject").on("click", function () {
          const comment = prompt("Optional rejection comment:", "");
          decide(leave.id, "Rejected", comment);
        }).appendTo(actions);
      }
      row.append(actions);
      $("#adminLeaveTable").append(row);
    });
  }).fail(function (xhr) {
    handleRequestError(xhr, "Unable to load requests");
  }).always(function () { $("#loadingIndicator").addClass("d-none"); });
}

function decide(id, status, comment) {
  const buttons = $("#adminLeaveTable button");
  if (buttons.prop("disabled")) return;
  buttons.prop("disabled", true);
  $.ajax({
    url: "/client/leaves/" + id + "/decision",
    method: "PATCH",
    contentType: "application/json",
    data: JSON.stringify({ status: status, admin_comment: comment })
  }).done(function () { showAlert("Request " + status.toLowerCase() + ".", "success"); loadAdminLeaves(); })
    .fail(function (xhr) { handleRequestError(xhr, "Unable to process request"); })
    .always(function () { buttons.prop("disabled", false); });
}

$("#statusFilter,#employeeFilter,#dateFrom,#dateTo").on("change", loadAdminLeaves);
$("#logoutButton").on("click", function () {
  $.post("/logout").done(function (data) { window.location.href = data.redirect; });
});
loadAdminLeaves();
