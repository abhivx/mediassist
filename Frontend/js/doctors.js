const departmentSelect = document.getElementById("department");
const doctorList = document.getElementById("doctor-list");
const pageMessage = document.getElementById("message");

async function loadDepartments() {
  const departments = await api("/api/departments", { auth: false });
  departments.forEach(function (department) {
    const option = document.createElement("option");
    option.value = department.id;
    option.textContent = department.name;
    departmentSelect.appendChild(option);
  });
}

async function loadDoctors() {
  let url = "/api/doctors";
  if (departmentSelect.value) {
    url += "?department_id=" + encodeURIComponent(departmentSelect.value);
  }
  const doctors = await api(url, { auth: false });

  if (doctors.length === 0) {
    doctorList.innerHTML = "";
    showMessage(pageMessage, "No doctors found in this department.", "error");
    return;
  }
  showMessage(pageMessage, "", "error");

  doctorList.innerHTML = doctors
    .map(function (doctor) {
      return (
        '<div class="card">' +
        "<h3>" + escapeHtml(doctor.full_name) + "</h3>" +
        "<p><strong>" + escapeHtml(doctor.department) + "</strong></p>" +
        '<p class="muted">' + escapeHtml(doctor.qualification) + "</p>" +
        '<a class="btn" href="/book.html?doctor_id=' + doctor.id + '">Book appointment</a>' +
        "</div>"
      );
    })
    .join("");
}

async function start() {
  try {
    await loadDepartments();
    await loadDoctors();
  } catch (error) {
    showMessage(pageMessage, error.message, "error");
  }
}

departmentSelect.addEventListener("change", function () {
  loadDoctors().catch(function (error) {
    showMessage(pageMessage, error.message, "error");
  });
});

start();