
const admin = requireLogin("admin");

if (admin) {
  const rows = document.getElementById("rows");
  const message = document.getElementById("message");
  const form = document.getElementById("doctor-form");
  const departmentSelect = document.getElementById("department");
  let doctors = [];

  async function loadDepartments() {
    const departments = await api("/api/departments", { auth: false });
    departments.forEach(function (department) {
      const option = document.createElement("option");
      option.value = department.id;
      option.textContent = department.name;
      departmentSelect.appendChild(option);
    });
  }

  function render() {
    rows.innerHTML = doctors
      .map(function (doctor) {
        const active = doctor.is_active === 1;
        return (
          "<tr>" +
          "<td>" + escapeHtml(doctor.full_name) + "</td>" +
          "<td>" + escapeHtml(doctor.department) + "</td>" +
          "<td>" + escapeHtml(doctor.qualification) + "</td>" +
          '<td><span class="badge ' + (active ? "completed" : "cancelled") + '">' +
          (active ? "Active" : "Inactive") + "</span></td>" +
          '<td><button class="btn ' + (active ? "btn-danger" : "btn-secondary") +
          '" data-id="' + doctor.id + '">' + (active ? "Deactivate" : "Activate") + "</button></td>" +
          "</tr>"
        );
      })
      .join("");
  }

  async function loadDoctors() {
    try {
      doctors = await api("/api/admin/doctors");
      render();
    } catch (error) {
      showMessage(message, error.message, "error");
    }
  }

  rows.addEventListener("click", async function (event) {
    const button = event.target.closest("button[data-id]");
    if (!button) return;
    const doctor = doctors.find(function (item) {
      return item.id === Number(button.dataset.id);
    });
    if (!doctor) return;

    try {
      await api("/api/admin/doctors/" + doctor.id, {
        method: "PATCH",
        body: { is_active: doctor.is_active !== 1 },
      });
      showMessage(message, doctor.full_name + " updated.", "success");
      await loadDoctors();
    } catch (error) {
      showMessage(message, error.message, "error");
    }
  });

  form.addEventListener("submit", async function (event) {
    event.preventDefault();
    try {
      await api("/api/admin/doctors", {
        method: "POST",
        body: {
          full_name: document.getElementById("full_name").value,
          department_id: Number(departmentSelect.value),
          qualification: document.getElementById("qualification").value,
        },
      });
      form.reset();
      showMessage(message, "Doctor added.", "success");
      await loadDoctors();
    } catch (error) {
      showMessage(message, error.message, "error");
    }
  });

  loadDepartments().then(loadDoctors).catch(function (error) {
    showMessage(message, error.message, "error");
  });
}