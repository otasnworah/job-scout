const API_URL = "https://gnpnlcqly7.execute-api.us-east-1.amazonaws.com";

const form = document.getElementById("job-form");
const jobsContainer = document.getElementById("jobs");
const message = document.getElementById("message");

async function request(path, options = {}) {
  const response = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: { "Content-Type": "application/json" }
  });

  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Request failed");
  return data;
}

function updateStats(jobs) {
  document.getElementById("total").textContent = jobs.length;
  document.getElementById("applied").textContent =
    jobs.filter(j => j.status === "Applied").length;
  document.getElementById("interviews").textContent =
    jobs.filter(j => j.status === "Interview").length;
  document.getElementById("offers").textContent =
    jobs.filter(j => j.status === "Offer").length;
}

function renderJobs(jobs) {
  jobsContainer.replaceChildren();

  if (!jobs.length) {
    jobsContainer.innerHTML = '<p class="empty">No applications yet.</p>';
    return;
  }

  jobs.forEach(job => {
    const item = document.createElement("div");
    item.className = "job";

    const details = document.createElement("div");
    const company = document.createElement("h3");
    const position = document.createElement("p");
    const status = document.createElement("span");
    const actions = document.createElement("div");
    const edit = document.createElement("button");
    const remove = document.createElement("button");

    company.textContent = job.company;
    position.textContent = job.position;
    status.textContent = job.status;
    status.className = "status";

    edit.textContent = "Edit";
    edit.className = "edit-btn";
    edit.onclick = () => editJob(job);

    remove.textContent = "Delete";
    remove.className = "delete-btn";
    remove.onclick = () => deleteJob(job);

    details.append(company, position);
    actions.append(edit, remove);
    item.append(details, status, actions);
    jobsContainer.append(item);
  });
}

async function loadJobs() {
  try {
    message.textContent = "Loading applications...";
    const data = await request("/jobs");
    const jobs = data.jobs || [];
    renderJobs(jobs);
    updateStats(jobs);
    message.textContent = "";
  } catch (error) {
    message.textContent = `Error: ${error.message}`;
  }
}

async function editJob(job) {
  const company = prompt("Company name:", job.company);
  if (company === null) return;

  const position = prompt("Job position:", job.position);
  if (position === null) return;

  const status = prompt(
    "Status: Applied, Interview, Rejected, or Offer",
    job.status
  );
  if (status === null) return;

  if (!company.trim() || !position.trim()) {
    alert("Company and position cannot be empty.");
    return;
  }

  if (!["Applied", "Interview", "Rejected", "Offer"].includes(status)) {
    alert("Invalid status.");
    return;
  }

  try {
    await request(`/jobs/${encodeURIComponent(job.id)}`, {
      method: "PUT",
      body: JSON.stringify({
        company: company.trim(),
        position: position.trim(),
        status
      })
    });

    message.textContent = "Application updated successfully.";
    await loadJobs();
  } catch (error) {
    message.textContent = `Update failed: ${error.message}`;
  }
}

async function deleteJob(job) {
  if (!confirm(`Delete the application for ${job.company}?`)) return;

  try {
    await request(`/jobs/${encodeURIComponent(job.id)}`, {
      method: "DELETE"
    });

    message.textContent = "Application deleted successfully.";
    await loadJobs();
  } catch (error) {
    message.textContent = `Delete failed: ${error.message}`;
  }
}

form.addEventListener("submit", async event => {
  event.preventDefault();

  const button = form.querySelector("button");
  button.disabled = true;

  try {
    await request("/jobs", {
      method: "POST",
      body: JSON.stringify({
        company: document.getElementById("company").value.trim(),
        position: document.getElementById("position").value.trim(),
        status: document.getElementById("status").value
      })
    });

    form.reset();
    message.textContent = "Application added successfully.";
    await loadJobs();
  } catch (error) {
    message.textContent = `Save failed: ${error.message}`;
  } finally {
    button.disabled = false;
  }
});

document.getElementById("refresh").addEventListener("click", loadJobs);

loadJobs();
