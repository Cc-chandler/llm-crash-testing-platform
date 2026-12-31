/* BuggyTodo 示例应用：故意植入若干缺陷，用来验证测试平台能否抓到。
 *
 * 缺陷 1（空指针）：空输入提交时去 focus 一个不存在的元素 empty-tip（页面上的实际 id 是 empty-hint）
 * 缺陷 2（未定义访问）：空列表点「统计」时 latest 为 undefined，读取 .text 抛 TypeError
 * 缺陷 3（状态缺失）：从未写入 localStorage，点「导出 JSON」读到的 raw 为 null，取 .length 抛 TypeError
 * 缺陷 4（console.error）：点「同步云端」只在控制台打一条错误日志，界面上没有任何提示
 */
window.state = { filter: "all" };
let todos = [];
let nextId = 1;

function render() {
  const list = document.getElementById("todo-list");
  list.innerHTML = "";
  const visible = todos.filter(function (t) {
    if (state.filter === "active") return !t.done;
    if (state.filter === "done") return t.done;
    return true;
  });
  visible.forEach(function (t) {
    const li = document.createElement("li");
    li.className = "todo" + (t.done ? " done" : "");
    li.dataset.id = t.id;

    const span = document.createElement("span");
    span.className = "txt";
    span.textContent = t.text;

    const btn = document.createElement("button");
    btn.type = "button";
    btn.textContent = t.done ? "撤销" : "完成";
    btn.addEventListener("click", function () { toggleTodo(t.id); });

    li.appendChild(span);
    li.appendChild(btn);
    list.appendChild(li);
  });
  document.getElementById("count").textContent =
    "共 " + todos.length + " 项，未完成 " +
    todos.filter(function (t) { return !t.done; }).length + " 项";
}

function addTodo() {
  const input = document.getElementById("new-todo");
  const text = input.value.trim();
  if (!text) {
    // 缺陷 1：元素 id 写错（页面里是 empty-hint），这里取到 null 再调用 focus()
    document.getElementById("empty-tip").focus();
    return;
  }
  todos.push({ id: nextId++, text: text, done: false });
  input.value = "";
  render();
}

function toggleTodo(id) {
  const t = todos.find(function (x) { return x.id === id; });
  if (!t) return;
  t.done = !t.done;
  render();
}

function showStats() {
  const latest = todos[todos.length - 1];
  const box = document.getElementById("stats-box");
  // 缺陷 2：空列表时 latest 为 undefined，读取 latest.text 抛 TypeError
  box.textContent = "共 " + todos.length + " 项；最近一项：" + latest.text.toUpperCase();
  box.classList.remove("hidden");
}

function clearDone() {
  todos = todos.filter(function (t) { return !t.done; });
  render();
}

function exportJson() {
  // 缺陷 3：todos 从未写入 localStorage，JSON.parse(null) 得到 null，再取 length 抛 TypeError
  const raw = JSON.parse(localStorage.getItem("todos"));
  alert("已导出 " + raw.length + " 条任务");
}

function syncCloud() {
  // 缺陷 4：同步失败只打了 console.error，界面上没有反馈
  console.error("SyncService: 未配置云端端点，同步失败 (code=E_NO_ENDPOINT)");
}

document.addEventListener("DOMContentLoaded", function () {
  document.getElementById("todo-form").addEventListener("submit", function (e) {
    e.preventDefault();
    addTodo();
  });
  document.querySelectorAll(".filter").forEach(function (btn) {
    btn.addEventListener("click", function () {
      state.filter = btn.dataset.filter;
      render();
    });
  });
  document.getElementById("stats-btn").addEventListener("click", showStats);
  document.getElementById("clear-done").addEventListener("click", clearDone);
  document.getElementById("export-btn").addEventListener("click", exportJson);
  document.getElementById("sync-btn").addEventListener("click", syncCloud);
  render();
});
