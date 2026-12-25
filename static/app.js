const attDate = document.getElementById("attDate");
const markTableBody = document.getElementById("markTableBody");
const reportTableBody = document.getElementById("reportTableBody");
const studentsTableBody = document.getElementById("studentsTableBody");
const saveMsg = document.getElementById("saveMsg");
const studentMsg = document.getElementById("studentMsg");

let currentDraft = [];

// Theme toggle
const themeToggle = document.getElementById("themeToggle");
function applyTheme(theme) {
  document.body.classList.toggle("dark", theme === "dark");
  themeToggle.textContent = theme === "dark" ? "☀️ Light" : "🌙 Dark";
  localStorage.setItem("attendease_theme", theme);
}
applyTheme(localStorage.getItem("attendease_theme") || "light");
themeToggle.addEventListener("click", () => {
  applyTheme(document.body.classList.contains("dark") ? "light" : "dark");
});

// Default today's date
attDate.value = new Date().toISOString().split("T")[0];

// Tabs
document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".panel").forEach((p) => p.classList.add("hidden"));
    btn.classList.add("active");
    document.getElementById(btn.dataset.tab).classList.remove("hidden");
    if (btn.dataset.tab === "reportTab") loadReport();
    if (btn.dataset.tab === "studentsTab") loadStudents();
  });
});

function escapeHtml(str) {
  const d = document.createElement("div");
  d.textContent = str ?? "";
  return d.innerHTML;
}

async function loadStats() {
  const res = await fetch(`/api/stats?date=${encodeURIComponent(attDate.value)}`);
  const s = await res.json();
  document.getElementById("statTotal").textContent = s.total_students;
  document.getElementById("statPresent").textContent = s.present_today;
  document.getElementById("statAbsent").textContent = s.absent_today;
  document.getElementById("statLow").textContent = s.defaulters;
}

async function loadAttendanceSheet() {
  saveMsg.classList.add("hidden");
  const res = await fetch(`/api/attendance?date=${encodeURIComponent(attDate.value)}`);
  const data = await res.json();
  currentDraft = data.records.map((r) => ({
    ...r,
    status: r.status || "Present",
  }));
  renderMarkTable();
}

function renderMarkTable() {
  markTableBody.innerHTML = "";
  for (const row of currentDraft) {
    const tr = document.createElement("tr");
    const buttons = ["Present", "Absent", "Late"]
      .map(
        (st) =>
          `<button type="button" class="st-btn ${row.status === st ? `active-${st}` : ""}" data-id="${row.id}" data-status="${st}">${st[0]} · ${st}</button>`
      )
      .join("");
    tr.innerHTML = `
      <td><strong>${escapeHtml(row.roll_no)}</strong></td>
      <td>${escapeHtml(row.name)}</td>
      <td>${escapeHtml(row.semester)}</td>
      <td><div class="status-group">${buttons}</div></td>
    `;
    markTableBody.appendChild(tr);
  }
  markTableBody.querySelectorAll(".st-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const sid = Number(btn.dataset.id);
      const st = btn.dataset.status;
      const item = currentDraft.find((x) => x.id === sid);
      if (item) {
        item.status = st;
        renderMarkTable();
      }
    });
  });
}

document.getElementById("markAllPresentBtn").addEventListener("click", () => {
  currentDraft.forEach((r) => (r.status = "Present"));
  renderMarkTable();
});

document.getElementById("saveAttendanceBtn").addEventListener("click", async () => {
  const payload = {
    date: attDate.value,
    records: currentDraft.map((r) => ({ student_id: r.id, status: r.status })),
  };
  const res = await fetch("/api/attendance/bulk", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (res.ok) {
    saveMsg.textContent = `Attendance saved for ${attDate.value}!`;
    saveMsg.classList.remove("hidden");
    await Promise.all([loadStats(), loadReport()]);
  }
});

async function loadReport() {
  const res = await fetch("/api/report");
  const rows = await res.json();
  reportTableBody.innerHTML = "";
  for (const r of rows) {
    const tr = document.createElement("tr");
    const badge = r.low_attendance
      ? `<span class="badge badge-low">Low (&lt;75%)</span>`
      : `<span class="badge badge-ok">OK</span>`;
    tr.innerHTML = `
      <td><strong>${escapeHtml(r.roll_no)}</strong></td>
      <td>${escapeHtml(r.name)}</td>
      <td>${r.total_classes}</td>
      <td>${r.present}</td>
      <td>${r.late}</td>
      <td>${r.absent}</td>
      <td><strong>${r.percentage}%</strong></td>
      <td>${badge}</td>
    `;
    reportTableBody.appendChild(tr);
  }
}

async function loadStudents() {
  const res = await fetch("/api/students");
  const rows = await res.json();
  studentsTableBody.innerHTML = "";
  for (const s of rows) {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td><strong>${escapeHtml(s.roll_no)}</strong></td>
      <td>${escapeHtml(s.name)}</td>
      <td>${escapeHtml(s.semester)}</td>
      <td>${escapeHtml(s.subject)}</td>
      <td><button class="btn btn-danger" data-del="${s.id}">Delete</button></td>
    `;
    studentsTableBody.appendChild(tr);
  }
  studentsTableBody.querySelectorAll("[data-del]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await fetch(`/api/students/${btn.dataset.del}`, { method: "DELETE" });
      await Promise.all([loadStudents(), loadAttendanceSheet(), loadStats(), loadReport()]);
    });
  });
}

document.getElementById("addStudentForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  studentMsg.classList.add("hidden");
  const body = {
    roll_no: document.getElementById("stuRoll").value.trim(),
    name: document.getElementById("stuName").value.trim(),
    semester: document.getElementById("stuSem").value.trim(),
  };
  const res = await fetch("/api/students", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await res.json();
  if (!res.ok) {
    studentMsg.textContent = data.detail || "Could not add student.";
    studentMsg.classList.remove("hidden");
    return;
  }
  document.getElementById("stuRoll").value = "";
  document.getElementById("stuName").value = "";
  await Promise.all([loadStudents(), loadAttendanceSheet(), loadStats(), loadReport()]);
});

attDate.addEventListener("change", () => {
  loadStats();
  loadAttendanceSheet();
});

// Initial load
loadStats();
loadAttendanceSheet();
