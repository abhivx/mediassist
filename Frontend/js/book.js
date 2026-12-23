const patient = requireLogin("patient");

if (patient) {
  const params = new URLSearchParams(window.location.search);
  const doctorId = Number(params.get("doctor_id"));
  const dateInput = document.getElementById("date");
  const slotsBox = document.getElementById("slots");
  const message = document.getElementById("message");
  const form = document.getElementById("book-form");
  let selectedTime = null;

  function toISODate(date) {
    const month = String(date.getMonth() + 1).padStart(2, "0");
    const day = String(date.getDate()).padStart(2, "0");
    return date.getFullYear() + "-" + month + "-" + day;
  }

  const today = new Date();
  const lastDay = new Date();
  lastDay.setDate(today.getDate() + 60);
  dateInput.min = toISODate(today);
  dateInput.max = toISODate(lastDay);

  function renderSlots(slots) {
    selectedTime = null;
    slotsBox.innerHTML = "";
    if (slots.length === 0) {
      slotsBox.innerHTML = '<span class="muted">No free times on this day. Try another date.</span>';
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
        slotsBox.querySelectorAll("button").forEach(function (other) {
          const isSelected = other === button;
          other.className = isSelected ? "btn" : "btn btn-secondary";
          other.setAttribute("aria-pressed", String(isSelected));
        });
      });
      slotsBox.appendChild(button);
    });
  }

  async function loadSlots() {
    if (!dateInput.value) return;
    try {
      const data = await api(
        "/api/doctors/" + doctorId + "/availability?date=" + encodeURIComponent(dateInput.value)
      );
      showMessage(message, "", "error");
      renderSlots(data.slots);
    } catch (error) {
      slotsBox.innerHTML = "";
      showMessage(message, error.message, "error");
    }
  }

  async function loadDoctor() {
    if (!doctorId) {
      showMessage(message, "No doctor selected. Please choose one from the doctors page.", "error");
      form.querySelector("button[type=submit]").disabled = true;
      return;
    }
    try {
      const doctors = await api("/api/doctors", { auth: false });
      const doctor = doctors.find(function (item) {
        return item.id === doctorId;
      });
      if (!doctor) {
        showMessage(message, "Doctor not found.", "error");
        form.querySelector("button[type=submit]").disabled = true;
        return;
      }
      document.getElementById("doctor-title").textContent = "Book with " + doctor.full_name;
      document.getElementById("doctor-subtitle").textContent = doctor.department;
    } catch (error) {
      showMessage(message, error.message, "error");
    }
  }

  dateInput.addEventListener("change", loadSlots);

  form.addEventListener("submit", async function (event) {
    event.preventDefault();
    if (!dateInput.value) {
      showMessage(message, "Please choose a date.", "error");
      return;
    }
    if (!selectedTime) {
      showMessage(message, "Please pick a time.", "error");
      return;
    }

    const button = form.querySelector("button[type=submit]");
    button.disabled = true;
        try {
      const appointment = await api("/api/appointments", {
        method: "POST",
        body: {
          doctor_id: doctorId,
          date: dateInput.value,
          time: selectedTime,
          reason: document.getElementById("reason").value,
        },
      });

      document.getElementById("confirmation-details").textContent =
        appointment.doctor + " (" + appointment.department + ") on " +
        appointment.appointment_date + " at " + appointment.start_time + ".";
      document.getElementById("booking-card").hidden = true;
      document.getElementById("confirmation").hidden = false;
      document.getElementById("confirmation-title").focus();
      return;
    } catch (error) {
      showMessage(message, error.message, "error");
      if (error.data && error.data.available_slots) {
        renderSlots(error.data.available_slots);
      }
    }
    button.disabled = false;
  });

  loadDoctor();
}