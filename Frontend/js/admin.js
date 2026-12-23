const admin = requireLogin("admin");

if (admin) {
  const PAGE_SIZE = 20;
  const rows = document.getElementById("rows");
  const message = document.getElementById("message");
  const statusFilter = document.getElementById("f-status");
  const fromFilter = document.getElementById("f-from");
  const toFilter = document.getElementById("f-to");
  const prevButton = document.getElementById("prev");
  const nextButton = document.getElementById("next");
  const pageInfo = document.getElementById("page-info");

  let appointments = [];
  let offset = 0;
  let total = 0;

  function hasStarted(appointment) {
    const start = new Date(appointment.appointment_date + "T" + appointment.start_time + ":00");
    return start <= new Date();
  }

  async function loadSummary() {
    try {
      const s = await api("/api/admin/summary");
      const cards = [
        ["Upcoming booked", s.upcoming_booked],
        ["Booked", s.appointments_by_status.booked],
        ["Completed", s.appointments_by_status.completed],
        ["Cancelled", s.appointments_by_status.cancelled],
        ["Patients", s.patients],
        ["Active doctors", s.active_doctors],
      ];
      document.getElementById("summary").innerHTML = cards
        .map(function (card) {
          return (
            '<div class="card"><h3 style="font-size:1.8rem;margin:0;">' +
            escapeHtml(card[1]) + '</h3><p class="muted" style="margin:0;">' +
            escapeHtml(card[0]) + "</p></div>"
          );
        })
        .join("");

      const parts = Object.entries(s.booked_by_department).map(function (entry) {
        return entry[0] + ": " + entry[1];
      });
      document.getElementById("department-counts").textContent =
        parts.length ? "Booked by department: " + parts.join(" | ") : "";
    } catch (error) {
      showMessage(message, error.message, "error");
    }
  }

  function render() {
    if (appointments.length === 0) {
      rows.innerHTML = '<tr><td colspan="8" class="muted">No appointments found.</td></tr>';
      return;
    }
    rows.innerHTML = appointments
      .map(function (a) {
        let actions = "";
        if (a.status === "booked") {
          if (hasStarted(a)) {
            actions += '<button class="btn btn-secondary" data-action="complete" data-id="' + a.id + '">Complete</button> ';
          }
          actions += '<button class="btn btn-danger" data-action="cancel" data-id="' + a.id + '">Cancel</button>';
        }
        return (
          "<tr>" +
          "<td>" + a.id + "</td>" +
          "<td>" + escapeHtml(a.appointment_date) + "</td>" +
          "<td>" + escapeHtml(a.start_time) + "</td>" +
          "<td>" + escapeHtml(a.patient) + "</td>" +
          "<td>" + escapeHtml(a.doctor) + "</td>" +
          "<td>" + escapeHtml(a.department) + "</td>" +
          '<td><span class="badge ' + escapeHtml(a.status) + '">' + escapeHtml(a.status) + "</span></td>" +
          "<td>" + actions + "</td>" +
          "</tr>"
        );
      })
      .join("");
  }

  async function loadAppointments() {
    const params = new URLSearchParams();
    if (statusFilter.value) params.set("status", statusFilter.value);
    if (fromFilter.value) params.set("date_from", fromFilter.value);
    if (toFilter.value) params.set("date_to", toFilter.value);
    params.set("limit", PAGE_SIZE);
    params.set("offset", offset);

    try {
      const data = await api("/api/admin/appointments?" + params.toString());
      appointments = data.appointments;
      total = data.total;
      render();

      const first = total === 0 ? 0 : offset + 1;
      const last = Math.min(offset + PAGE_SIZE, total);
      pageInfo.textContent = "Showing " + first + " to " + last + " of " + total;
      prevButton.disabled = offset === 0;
      nextButton.disabled = offset + PAGE_SIZE >= total;
    } catch (error) {
      showMessage(message, error.message, "error");
    }
  }

  async function changeStatus(appointment, action) {
    let body = {};
    if (action === "cancel") {
      const note = window.prompt(
        "Cancel " + appointment.patient + "'s appointment with " + appointment.doctor +
          " on " + appointment.appointment_date + "?\nOptional reason:",
        ""
      );
      if (note === null) return;
      body = { note: note };
    } else if (!window.confirm("Mark this appointment as completed?")) {
      return;
    }

    try {
      await api("/api/admin/appointments/" + appointment.id + "/" + action, {
        method: "POST",
        body: body,
      });
      showMessage(message, "Appointment " + appointment.id + " updated.", "success");
      await Promise.all([loadSummary(), loadAppointments()]);
    } catch (error) {
      showMessage(message, error.message, "error");
    }
  }

  rows.addEventListener("click", function (event) {
    const button = event.target.closest("button[data-action]");
    if (!button) return;
    const appointment = appointments.find(function (item) {
      return item.id === Number(button.dataset.id);
    });
    if (appointment) changeStatus(appointment, button.dataset.action);
  });

  [statusFilter, fromFilter, toFilter].forEach(function (control) {
    control.addEventListener("change", function () {
      offset = 0;
      loadAppointments();
    });
  });

  prevButton.addEventListener("click", function () {
    offset = Math.max(offset - PAGE_SIZE, 0);
    loadAppointments();
  });
  nextButton.addEventListener("click", function () {
    offset += PAGE_SIZE;
    loadAppointments();
  });

  loadSummary();
  loadAppointments();
}