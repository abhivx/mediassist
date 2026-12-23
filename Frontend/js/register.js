const registerForm = document.getElementById("register-form");

registerForm.addEventListener("submit", async function (event) {
  event.preventDefault();
  const message = document.getElementById("message");
  const button = registerForm.querySelector("button");

  const password = document.getElementById("password").value;
  if (password !== document.getElementById("confirm").value) {
    showMessage(message, "The two passwords do not match.", "error");
    return;
  }

  button.disabled = true;
  try {
    await api("/api/auth/register", {
      method: "POST",
      auth: false,
      body: {
        full_name: document.getElementById("full_name").value,
        email: document.getElementById("email").value,
        phone: document.getElementById("phone").value,
        password: password,
      },
    });
    showMessage(message, "Registration successful. Taking you to the login page...", "success");
    setTimeout(function () {
      window.location.href = "/login.html";
    }, 1500);
  } catch (error) {
    showMessage(message, error.message, "error");
    button.disabled = false;
  }
});