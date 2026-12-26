const patient = requireLogin("patient");

if (patient) {
  const rows = document.getElementById("rows");
  const statusFilter = document.getElementById("status-filter");
  const message = document.getElementById("message");

  const panel = document.getElementById("reschedule-panel");
  const panelTitle = document.getElementById("reschedule-title");
  const panelCurrent = document.getElementById("reschedule-current");
  const panelDate = document.getElementById("reschedule-date");
  const panelSlots = document.getElementById("reschedule-slots");
  const panelMessage = document.getElementById("reschedule-message");

  let appointments = [];
  let current = null;
  let selectedTime = null;

  function toISODate(date) {
    const month = String(date.getMonth() + 1).padStart(2, "0");
    const day = String(date.getDate()).padStart(2, "0");
    return date.getFullYear() + "-" + month + "-" + day;
  }

  function isUpcoming(appointment) {
    if (appointment.status !== "booked") return false;
    const start = new Date(appointment.appointment_date + "T" + appointment.start_time + ":00");
    return start > new Date();
  }

  function render() {
    if (appointments.length === 0) {
      rows.innerHTML = '<tr><td colspan="6" class="muted">No appointments found.</td></tr>';
      return;
    }
    rows.innerHTML = appointments
      .map(function (a) {
        let actions = "";
        if (isUpcoming(a)) {
          actions =
            '<button class="btn btn-secondary" data-action="reschedule" data-id="' + a.id + '">Reschedule</button> ' +
            '<button class="btn btn-danger" data-action="cancel" data-id="' + a.id + '">Cancel</button>';
        }
        return (
          "<tr>" +
          "<td>" + escapeHtml(a.appointment_date) + "</td>" +
          "<td>" + escapeHtml(a.start_time) + "</td>" +
          "<td>" + escapeHtml(a.doctor) + "</td>" +
          "<td>" + escapeHtml(a.department) + "</td>" +
          '<td><span class="badge ' + escapeHtml(a.status) + '">' + escapeHtml(a.status) + "</span></td>" +
          "<td>" + actions + "</td>" +
          "</tr>"
        );
      })
      .join("");
  }

  async function load() {
    let url = "/api/appointments";
    if (statusFilter.value) {
      url += "?status=" + encodeURIComponent(statusFilter.value);
    }
    try {
      appointments = await api(url);
      render();
    } catch (error) {
      showMessage(message, error.message, "error");
    }
  }

  async function cancelAppointment(appointment) {
    const ok = window.confirm(
      "Cancel your appointment with " + appointment.doctor + " on " +
        appointment.appointment_date + " at " + appointment.start_time + "?"
    );
    if (!ok) return;
    try {
      await api("/api/appointments/" + appointment.id + "/cancel", { method: "POST" });
      showMessage(message, "Appointment cancelled.", "success");
      panel.hidden = true;
      await load();
    } catch (error) {
      showMessage(message, error.message, "error");
    }
  }

  function renderSlots(slots) {
    selectedTime = null;
    panelSlots.innerHTML = "";
    if (slots.length === 0) {
      panelSlots.innerHTML = '<span class="muted">No free times on this day. Try another date.</span>';
      return;
    }
    slots.forEach(function (slot) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "btn btn-secondary";
      button.textContent = slot;
      button.setAttribute("aria-pressed", "false");
      button.addEventListener("click", function () {
        selectedTime = slot;
        panelSlots.querySelectorAll("button").forEach(function (other) {
          const isSelected = other === button;
          other.className = isSelected ? "btn" : "btn btn-secondary";
          other.setAttribute("aria-pressed", String(isSelected));
        });
      });
      panelSlots.appendChild(button);
    });
  }

  function openReschedule(appointment) {
    current = appointment;
    selectedTime = null;
    panelTitle.textContent = "Reschedule with " + appointment.doctor;
    panelCurrent.textContent =
      "Current time: " + appointment.appointment_date + " at " + appointment.start_time;

    const today = new Date();
    const lastDay = new Date();
    lastDay.setDate(today.getDate() + 60);
    panelDate.min = toISODate(today);
    panelDate.max = toISODate(lastDay);
    panelDate.value = "";

    panelSlots.innerHTML = '<span class="muted">Pick a date to see free times.</span>';
    showMessage(panelMessage, "", "error");
    panel.hidden = false;
    panel.scrollIntoView({ behavior: "smooth" });
  }

  async function loadPanelSlots() {
    if (!current || !panelDate.value) return;
    try {
      const data = await api(
        "/api/doctors/" + current.doctor_id + "/availability?date=" + encodeURIComponent(panelDate.value)
      );
      showMessage(panelMessage, "", "error");
      renderSlots(data.slots);
    } catch (error) {
      panelSlots.innerHTML = "";
      showMessage(panelMessage, error.message, "error");
    }
  }

  async function confirmReschedule() {
    if (!panelDate.value || !selectedTime) {
      showMessage(panelMessage, "Please choose a date and a time.", "error");
      return;
    }
    try {
      const updated = await api("/api/appointments/" + current.id + "/reschedule", {
        method: "POST",
        body: { date: panelDate.value, time: selectedTime },
      });
      showMessage(
        message,
        "Rescheduled to " + updated.appointment_date + " at " + updated.start_time + ".",
        "success"
      );
      panel.hidden = true;
      await load();
    } catch (error) {
      showMessage(panelMessage, error.message, "error");
      if (error.data && error.data.available_slots) {
        renderSlots(error.data.available_slots);
      }
    }
  }

  rows.addEventListener("click", function (event) {
    const button = event.target.closest("button[data-action]");
    if (!button) return;
    const appointment = appointments.find(function (item) {
      return item.id === Number(button.dataset.id);
    });
    if (!appointment) return;
    if (button.dataset.action === "cancel") {
      cancelAppointment(appointment);
    } else {
      openReschedule(appointment);
    }
  });

  statusFilter.addEventListener("change", load);
  panelDate.addEventListener("change", loadPanelSlots);
  document.getElementById("reschedule-confirm").addEventListener("click", confirmReschedule);
  document.getElementById("reschedule-close").addEventListener("click", function () {
    panel.hidden = true;
  });
  
  document.getElementById("reschedule-close").addEventListener("click", function () {
    panel.hidden = true;
  });

  document.addEventListener("chat-reply", function () {
    panel.hidden = true;
    load();
  });

  load();
}
  load();
