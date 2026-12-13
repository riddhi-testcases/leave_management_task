$("#loginForm").on("submit", function (event) {
  event.preventDefault();
  $("#loginButton").prop("disabled", true);
  $("#loginLoading").removeClass("d-none");
  $.ajax({
    url: "/client/login",
    method: "POST",
    contentType: "application/json",
    data: JSON.stringify({ email: $("#email").val(), password: $("#password").val() })
  }).done(function (data) {
    window.location.href = data.redirect;
  }).fail(function (xhr) {
    const message = xhr.responseJSON && xhr.responseJSON.error ? xhr.responseJSON.error : "Login failed";
    $("#alertArea").html("");
    $("<div>").addClass("alert alert-danger").text(message).appendTo("#alertArea");
  }).always(function () {
    $("#loginButton").prop("disabled", false);
    $("#loginLoading").addClass("d-none");
  });
});
