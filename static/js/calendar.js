/*
 * calendar.js
 * Builds a custom month-view calendar (no external library needed) using the
 * `calendarEvents` array injected by calendar.html. Each event has:
 *   { id, title, start: "YYYY-MM-DD", color, status }
 *
 * Features:
 * - Prev / Next month navigation
 * - Groups events by date
 * - Clicking a day opens a modal listing all tasks due that day
 */

let currentDate = new Date();

const dayNamesRow = document.getElementById("calendarDayNames");
const dayNames = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
dayNames.forEach(name => {
  const el = document.createElement("div");
  el.className = "calendar-day-name";
  el.textContent = name;
  dayNamesRow.appendChild(el);
});

function formatDateKey(y, m, d) {
  const mm = String(m + 1).padStart(2, "0");
  const dd = String(d).padStart(2, "0");
  return `${y}-${mm}-${dd}`;
}

function renderCalendar() {
  const grid = document.getElementById("calendarGrid");
  grid.innerHTML = "";

  const year = currentDate.getFullYear();
  const month = currentDate.getMonth();

  const monthNames = ["January", "February", "March", "April", "May", "June",
                       "July", "August", "September", "October", "November", "December"];
  document.getElementById("calendarTitle").textContent = `${monthNames[month]} ${year}`;

  const firstDayOfMonth = new Date(year, month, 1).getDay(); // 0=Sunday
  const daysInMonth = new Date(year, month + 1, 0).getDate();
  const todayKey = formatDateKey(new Date().getFullYear(), new Date().getMonth(), new Date().getDate());

  // Group events by date string for quick lookup
  const eventsByDate = {};
  calendarEvents.forEach(ev => {
    if (!eventsByDate[ev.start]) eventsByDate[ev.start] = [];
    eventsByDate[ev.start].push(ev);
  });

  // Empty filler cells before day 1
  for (let i = 0; i < firstDayOfMonth; i++) {
    const cell = document.createElement("div");
    cell.className = "calendar-cell empty";
    grid.appendChild(cell);
  }

  // Actual day cells
  for (let day = 1; day <= daysInMonth; day++) {
    const dateKey = formatDateKey(year, month, day);
    const cell = document.createElement("div");
    cell.className = "calendar-cell" + (dateKey === todayKey ? " today" : "");

    const dayNum = document.createElement("span");
    dayNum.className = "day-num";
    dayNum.textContent = day;
    cell.appendChild(dayNum);

    const dayEvents = eventsByDate[dateKey] || [];
    dayEvents.slice(0, 3).forEach(ev => {
      const evEl = document.createElement("div");
      evEl.className = "calendar-event";
      evEl.style.background = ev.color;
      evEl.textContent = ev.title;
      evEl.onclick = () => showDayModal(dateKey, dayEvents);
      cell.appendChild(evEl);
    });

    if (dayEvents.length > 3) {
      const more = document.createElement("div");
      more.style.fontSize = "10px";
      more.style.color = "#64748B";
      more.style.cursor = "pointer";
      more.textContent = `+${dayEvents.length - 3} more`;
      more.onclick = () => showDayModal(dateKey, dayEvents);
      cell.appendChild(more);
    }

    if (dayEvents.length > 0) {
      cell.style.cursor = "pointer";
      cell.onclick = (e) => {
        if (e.target === cell || e.target === dayNum) showDayModal(dateKey, dayEvents);
      };
    }

    grid.appendChild(cell);
  }
}

function showDayModal(dateKey, events) {
  document.getElementById("dayModalTitle").textContent = `Tasks due on ${dateKey}`;
  const body = document.getElementById("dayModalBody");
  body.innerHTML = "";

  events.forEach(ev => {
    const item = document.createElement("div");
    item.className = "notif-item";
    item.innerHTML = `
      <div class="notif-icon" style="background:${ev.color}20; color:${ev.color};">&#128203;</div>
      <div class="notif-text">
        <div class="title">${ev.title}</div>
        <div class="meta">Status: ${ev.status}</div>
      </div>
    `;
    body.appendChild(item);
  });

  openModal("dayModal");
}

document.getElementById("prevMonth").addEventListener("click", () => {
  currentDate.setMonth(currentDate.getMonth() - 1);
  renderCalendar();
});
document.getElementById("nextMonth").addEventListener("click", () => {
  currentDate.setMonth(currentDate.getMonth() + 1);
  renderCalendar();
});

renderCalendar();
