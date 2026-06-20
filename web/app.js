const state = {
  workflows: [],
  activeRunId: null,
  activeRun: null,
  materials: [],
  pollTimer: null,
};

const el = {
  form: document.querySelector("#agent-form"),
  workflow: document.querySelector("#workflow"),
  problem: document.querySelector("#problem"),
  files: document.querySelector("#files"),
  fileList: document.querySelector("#file-list"),
  target: document.querySelector("#target"),
  submit: document.querySelector("#submit"),
  statusTitle: document.querySelector("#status-title"),
  progress: document.querySelector("#progress"),
  progressFill: document.querySelector("#progress-fill"),
  stages: document.querySelector("#stages"),
  analysis: document.querySelector("#analysis"),
  draft: document.querySelector("#paper-draft"),
  risks: document.querySelector("#risks"),
  copyDraft: document.querySelector("#copy-draft"),
  tabs: document.querySelectorAll(".tab"),
  panels: document.querySelectorAll(".tab-panel"),
};

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(payload.error || "请求失败");
  }
  return payload;
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function renderWorkflowOptions() {
  el.workflow.innerHTML = state.workflows
    .map((item) => `<option value="${item.id}">${item.name}</option>`)
    .join("");
}

async function readSelectedFiles() {
  const files = Array.from(el.files.files || []);
  state.materials = [];
  if (!files.length) {
    el.fileList.textContent = "还没有选择资料。";
    return;
  }

  el.fileList.innerHTML = "正在读取资料...";
  for (const file of files.slice(0, 12)) {
    const material = {
      name: file.name,
      type: file.type || "application/octet-stream",
      size: file.size,
      content: "",
    };
    if (file.size <= 2_000_000 && isProbablyText(file)) {
      material.content = await file.text();
    }
    state.materials.push(material);
  }
  renderFileList();
}

function isProbablyText(file) {
  const name = file.name.toLowerCase();
  return (
    file.type.startsWith("text/") ||
    [".txt", ".md", ".csv", ".json", ".tex", ".py", ".r", ".log"].some((suffix) => name.endsWith(suffix))
  );
}

function renderFileList() {
  el.fileList.innerHTML = state.materials
    .map((item) => {
      const status = item.content ? "已读取文本" : "仅记录文件名";
      return `<div class="file-item"><strong>${escapeHtml(item.name)}</strong><span>${status}</span></div>`;
    })
    .join("");
}

async function startRun(event) {
  event.preventDefault();
  const problemText = el.problem.value.trim();
  if (!problemText) {
    el.problem.focus();
    el.statusTitle.textContent = "请先输入题目";
    return;
  }

  el.submit.disabled = true;
  el.submit.textContent = "分析中...";
  const run = await api("/api/runs", {
    method: "POST",
    body: JSON.stringify({
      workflowId: el.workflow.value,
      problemText,
      target: el.target.value.trim(),
      materials: state.materials,
    }),
  });
  state.activeRunId = run.id;
  renderRun(run);
  startPolling();
}

function startPolling() {
  window.clearInterval(state.pollTimer);
  state.pollTimer = window.setInterval(refreshRun, 1200);
}

async function refreshRun() {
  if (!state.activeRunId) return;
  const run = await api(`/api/runs/${state.activeRunId}`);
  renderRun(run);
  if (run.status === "ready") {
    window.clearInterval(state.pollTimer);
    el.submit.disabled = false;
    el.submit.textContent = "重新分析";
  }
}

function renderRun(run) {
  state.activeRun = run;
  el.statusTitle.textContent = run.status === "ready" ? "论文草稿已生成" : "Agent 正在分析";
  el.progress.textContent = `${run.progress}%`;
  el.progressFill.style.width = `${run.progress}%`;
  renderStages(run.stages);
  renderAnalysis(run);
  renderDraft(run);
  renderRisks(run);
}

function renderStages(stages) {
  el.stages.innerHTML = stages
    .map(
      (stage) => `
        <div class="stage ${stage.status}">
          <span>${escapeHtml(stage.title)}</span>
          <small>${stage.status === "done" ? "完成" : stage.status === "running" ? "进行中" : "等待"}</small>
        </div>
      `
    )
    .join("");
}

function renderAnalysis(run) {
  const analysis = run.analysis;
  el.analysis.innerHTML = `
    <div class="summary">
      <h3>题目理解</h3>
      <p>${escapeHtml(analysis.summary)}</p>
    </div>
    <div class="grid">
      <article>
        <h3>任务类型</h3>
        <p>${analysis.taskTypes.map(escapeHtml).join("、")}</p>
      </article>
      <article>
        <h3>资料状态</h3>
        <ul>${analysis.dataNotes.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ul>
      </article>
    </div>
    <div class="grid">
      <article>
        <h3>子问题</h3>
        <ol>${analysis.subquestions.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ol>
      </article>
      <article>
        <h3>建模路线</h3>
        <ul>${run.routes.map((item) => `<li><strong>${escapeHtml(item.name)}</strong>：${escapeHtml(item.why)}</li>`).join("")}</ul>
      </article>
    </div>
    <article>
      <h3>图表计划</h3>
      <ul>${run.figurePlan.map((item) => `<li><strong>${escapeHtml(item.title)}</strong>：${escapeHtml(item.purpose)}</li>`).join("")}</ul>
    </article>
  `;
}

function renderDraft(run) {
  el.draft.textContent = run.paperDraft || "还没有生成论文草稿。";
  el.copyDraft.disabled = !run.paperDraft;
}

function renderRisks(run) {
  el.risks.innerHTML = `
    <article>
      <h3>需要注意</h3>
      <ul>${run.risks.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ul>
    </article>
    <article>
      <h3>事件</h3>
      <ul>${run.events.slice().reverse().map((item) => `<li>${escapeHtml(item.time)} ${escapeHtml(item.title)}：${escapeHtml(item.message)}</li>`).join("")}</ul>
    </article>
  `;
}

function switchTab(event) {
  const button = event.target.closest(".tab");
  if (!button) return;
  const id = button.dataset.tab;
  el.tabs.forEach((item) => item.classList.toggle("active", item === button));
  el.panels.forEach((panel) => panel.classList.toggle("active", panel.id === id));
}

async function copyDraft() {
  if (!state.activeRun?.paperDraft) return;
  await navigator.clipboard.writeText(state.activeRun.paperDraft);
  el.copyDraft.textContent = "已复制";
  window.setTimeout(() => {
    el.copyDraft.textContent = "复制草稿";
  }, 1200);
}

async function init() {
  const payload = await api("/api/bootstrap");
  state.workflows = payload.workflows;
  renderWorkflowOptions();
  el.files.addEventListener("change", readSelectedFiles);
  el.form.addEventListener("submit", startRun);
  document.querySelector(".tabs").addEventListener("click", switchTab);
  el.copyDraft.addEventListener("click", copyDraft);
}

init().catch((error) => {
  el.statusTitle.textContent = error.message;
});
