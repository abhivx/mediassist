const TOKEN_KEY = "mediassist_token";
const USER_KEY = "mediassist_user";

function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

function getUser() {
  try {
    return JSON.parse(localStorage.getItem(USER_KEY));
  } catch {
    return null;
  }
}

function saveSession(token, user) {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

function clearSession() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

async function api(path, options = {}) {
  const headers = { "Content-Type": "application/json" };
  const token = getToken();
  if (token && options.auth !== false) {
    headers.Authorization = "Bearer " + token;
  }

  const response = await fetch(path, {
    method: options.method || "GET",
    headers: headers,
    body: options.body ? JSON.stringify(options.body) : undefined,
  });

  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (response.status === 401 && token && options.auth !== false) {
    clearSession();
    window.location.href = "/login.html";
  }

  if (!response.ok) {
    const error = new Error((data && data.error) || "Something went wrong");
    error.status = response.status;
    error.data = data;
    throw error;
  }
  return data;
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text === null || text === undefined ? "" : String(text);
  return div.innerHTML;
}

function showMessage(element, text, type) {
  element.textContent = text;
  element.className = "message " + (type || "error");
}

function requireLogin(role) {
  const user = getUser();
  if (!user) {
    window.location.href = "/login.html";
    return null;
  }
  if (role && user.role !== role) {
    window.location.href = "/index.html";
    return null;
  }
  return user;
}

function renderNav() {
  const nav = document.getElementById("site-nav");
  if (!nav) return;

  const user = getUser();
  let html = '<a href="/index.html">Home</a><a href="/doctors.html">Doctors</a>';

  if (!user) {
    html += '<a href="/login.html">Log in</a><a href="/register.html">Register</a>';
  } else {
    if (user.role === "admin") {
      html += '<a href="/admin.html">Admin</a>';
    } else {
      html += '<a href="/appointments.html">My appointments</a>';
    }
    html += '<a href="/account.html">Account</a>';
    html += '<span class="nav-user">' + escapeHtml(user.full_name) + "</span>";
    html += '<a href="#" id="logout-link">Log out</a>';
  }
  nav.innerHTML = html;

  const logout = document.getElementById("logout-link");
  if (logout) {
    logout.addEventListener("click", function (event) {
      event.preventDefault();
      clearSession();
      window.location.href = "/index.html";
    });
  }
}

document.addEventListener("DOMContentLoaded", renderNav);