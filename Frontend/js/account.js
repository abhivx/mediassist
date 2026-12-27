const account = requireLogin();

if (account) {
  document.getElementById("acc-name").textContent = account.full_name;
  document.getElementById("acc-email").textContent = account.email;

  const form = document.getElementById("pw-form");
  const message = document.getElementById("message");

  form.addEventListener("submit", async function (event) {
    event.preventDefault();
    const current = document.getElementById("current-password").value;
    const newPassword = document.getElementById("new-password").value;
    const confirm = document.getElementById("confirm-password").value;

    if (newPassword !== confirm) {
      showMessage(message, "The new passwords do not match.", "error");
      return;
    }

    try {
      await api("/api/auth/change-password", {
        method: "POST",
        body: { current_password: current, new_password: newPassword },
      });
      form.reset();
      showMessage(message, "Password changed.", "success");
    } catch (error) {
      showMessage(message, error.message, "error");
    }
  });
}