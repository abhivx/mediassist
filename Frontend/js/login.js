const loginForm = document.getElementById("login-form");

loginForm.addEventListener("submit", async function (event) {
  event.preventDefault();
  const message = document.getElementById("message");
  const button = loginForm.querySelector("button");

  button.disabled = true;
  try {
    const data = await api("/api/auth/login", {
      method: "POST",
      auth: false,
      body: {
        email: document.getElementById("email").value,
        password: document.getElementById("password").value,
      },
    });
    saveSession(data.token, data.user);
        window.location.href = data.user.role === "admin" ? "/admin.html" : "/appointments.html";
  } catch (error) {
    showMessage(message, error.message, "error");
    button.disabled = false;
  }
});