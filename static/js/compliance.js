/*
 * compliance.js
 * Handles opening the "Add" modal and pre-filling the "Edit" modal
 * with the clicked task's existing data.
 */

function openAddModal() {
  openModal("addModal");
}

function openEditModal(task) {
  // Fill every field in the edit form with the task's current values
  document.getElementById("edit_task_name").value = task.task_name;
  document.getElementById("edit_department").value = task.department;
  document.getElementById("edit_category").value = task.category;
  document.getElementById("edit_frequency").value = task.frequency;
  document.getElementById("edit_priority").value = task.priority;
  document.getElementById("edit_due_date").value = task.due_date;
  document.getElementById("edit_responsible_person").value = task.responsible_person;
  document.getElementById("edit_description").value = task.description || "";
  document.getElementById("edit_remarks").value = task.remarks || "";

  // Point the form's "action" to the correct edit URL for this specific task id
  document.getElementById("editForm").action = "/compliance/edit/" + task.id;

  openModal("editModal");
}

// Close a modal if the user clicks on the dark overlay background (outside the box)
document.addEventListener("click", function (e) {
  if (e.target.classList.contains("modal-overlay")) {
    e.target.classList.remove("open");
  }
});
