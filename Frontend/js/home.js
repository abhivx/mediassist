const DEPARTMENT_ICONS = {
  "Cardiology": "❤️",
  "Pediatrics": "🧒",
  "Dermatology": "🧴",
  "Orthopedics": "🦴",
  "General Medicine": "🩺",
  "Neurology": "🧠",
};

document.addEventListener("DOMContentLoaded", async function () {
  // Buttons in the banner depend on who is looking at the page.
  const user = getUser();
  const actions = document.getElementById("hero-actions");
  if (!user) {
    actions.innerHTML =
      '<a class="hero-btn" href="/register.html">Create an account</a>' +
      '<a class="hero-btn hero-btn-outline" href="/login.html">Log in</a>';
  } else if (user.role === "admin") {
    actions.innerHTML = '<a class="hero-btn" href="/admin.html">Open the admin area</a>';
  } else {
    actions.innerHTML =
      '<a class="hero-btn" href="/book.html">Book an appointment</a>' +
      '<a class="hero-btn hero-btn-outline" href="/appointments.html">My appointments</a>';
  }

  // Department cards come straight from the database.
  const grid = document.getElementById("departments");
  try {
    const departments = await api("/api/departments", { auth: false });
    grid.innerHTML = departments
      .map(function (dept) {
        const icon = DEPARTMENT_ICONS[dept.name] || "🏥";
        return (
          '<a class="dept-card" href="/doctors.html">' +
          '<span class="dept-icon">' + icon + "</span>" +
          "<h3>" + escapeHtml(dept.name) + "</h3>" +
          "<p>" + escapeHtml(dept.description) + "</p>" +
          "</a>"
        );
      })
      .join("");
  } catch (error) {
    grid.innerHTML = '<p class="muted">Departments could not be loaded.</p>';
  }
});