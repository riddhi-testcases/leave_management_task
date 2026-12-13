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

function loadLeaves() {
  $("#loadingIndicator").removeClass("d-none");
  $.get("/client/leaves").done(function (data) {
    const leaves = data.leave_requests || [];
    $("#leaveTableBody").empty();
    $("#totalCount").text(leaves.length);
    $("#pendingCount").text(leaves.filter(x => x.status === "Pending").length);
    $("#approvedCount").text(leaves.filter(x => x.status === "Approved").length);
    $("#rejectedCount").text(leaves.filter(x => x.status === "Rejected").length);
    if (leaves.length === 0) {
      const row = $("<tr>");
      $("<td>").attr("colspan", "7").addClass("empty-state").text("No leave requests found.")
        .appendTo(row);
      $("#leaveTableBody").append(row);
    }
    leaves.forEach(function (leave) {
      const row = $("<tr>");
      $("<td>").text(leave.id).appendTo(row);
      $("<td>").text(leave.leave_type).appendTo(row);
      $("<td>").text(leave.start_date + " to " + leave.end_date).appendTo(row);
      $("<td>").text(leave.reason).appendTo(row);
      $("<td>").append(statusBadge(leave.status)).appendTo(row);
      $("<td>").text(leave.admin_comment || "-").appendTo(row);
      const actions = $("<td>");
      if (leave.status === "Pending") {
        $("<button>").addClass("btn btn-sm btn-outline-primary me-1").text("Edit").on("click", function () {
          const form = $("#editForm");
          form.find("[name=id]").val(leave.id);
          form.find("[name=leave_type]").val(leave.leave_type);
          form.find("[name=start_date]").val(leave.start_date);
          form.find("[name=end_date]").val(leave.end_date);
          form.find("[name=reason]").val(leave.reason);
          new bootstrap.Modal(document.getElementById("editModal")).show();
        }).appendTo(actions);
        $("<button>").addClass("btn btn-sm btn-outline-danger").text("Cancel").on("click", function () {
          if (!confirm("Cancel this leave request?")) return;
            const cancelButton = $(this).prop("disabled", true);
            $.ajax({ url: "/client/leaves/" + leave.id, method: "DELETE" }).done(function () {
            showAlert("Leave request cancelled.", "success");
            loadLeaves();
            }).fail(function (xhr) { handleRequestError(xhr, "Unable to cancel"); })
              .always(function () { cancelButton.prop("disabled", false); });
        }).appendTo(actions);
      }
      row.append(actions);
      $("#leaveTableBody").append(row);
    });
  }).fail(function (xhr) {
    handleRequestError(xhr, "Unable to load requests");
  }).always(function () { $("#loadingIndicator").addClass("d-none"); });
}

$("#leaveForm").on("submit", function (event) {
  event.preventDefault();
  const button = $("#leaveSubmit");
  if (button.prop("disabled")) return;
  button.prop("disabled", true);
  const data = {
    leave_type: $(this).find("[name=leave_type]").val(),
    start_date: $(this).find("[name=start_date]").val(),
    end_date: $(this).find("[name=end_date]").val(),
    reason: $(this).find("[name=reason]").val()
  };
  $.ajax({ url: "/client/leaves", method: "POST", contentType: "application/json", data: JSON.stringify(data) })
    .done(function (response) {
      showAlert(response.message || "Leave request submitted.", "success");
      $("#leaveForm")[0].reset();
    })
    .fail(function (xhr) { handleRequestError(xhr, "Unable to submit"); })
    .always(function () { button.prop("disabled", false); });
});

$("#editForm").on("submit", function (event) {
  event.preventDefault();
  const submitButton = $(this).find("[type=submit]");
  if (submitButton.prop("disabled")) return;
  submitButton.prop("disabled", true);
  const id = $(this).find("[name=id]").val();
  const data = {
    leave_type: $(this).find("[name=leave_type]").val(),
    start_date: $(this).find("[name=start_date]").val(),
    end_date: $(this).find("[name=end_date]").val(),
    reason: $(this).find("[name=reason]").val()
  };
  $.ajax({ url: "/client/leaves/" + id, method: "PATCH", contentType: "application/json", data: JSON.stringify(data) })
    .done(function () {
      bootstrap.Modal.getInstance(document.getElementById("editModal")).hide();
      showAlert("Leave request updated.", "success");
      loadLeaves();
    }).fail(function (xhr) { handleRequestError(xhr, "Unable to update"); })
    .always(function () { submitButton.prop("disabled", false); });
});

$("#logoutButton").on("click", function () {
  $.post("/logout").done(function (data) { window.location.href = data.redirect; });
});

if ($("#leaveTableBody").length) loadLeaves();
