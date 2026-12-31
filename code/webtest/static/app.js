/* WebTest 前端逻辑：无框架、零构建。 */
(function () {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const SEV = { high: "高", medium: "中", low: "低" };
  const SEV_ORDER = { high: 0, medium: 1, low: 2 };
  const STATUS = { queued: "排队中", running: "运行中", done: "已完成", error: "失败" };

  let currentRunId = null;
  let currentRun = null;
  let pollTimer = null;

  // ------------------------------------------------------------ 工具

  function esc(s) {
    return String(s === null || s === undefined ? "" : s).replace(/[&<>"']/g, (c) => (
      { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]
    ));
  }

  async function api(path, opts) {
    const res = await fetch(path, Object.assign({ headers: { "Content-Type": "application/json" } }, opts || {}));
    const ct = res.headers.get("content-type") || "";
    const data = ct.indexOf("application/json") >= 0 ? await res.json() : await res.text();
    if (!res.ok) {
      const msg = (data && data.detail) ? data.detail : ("请求失败（HTTP " + res.status + "）");
      throw new Error(msg);
    }
    return data;
  }

  let toastTimer = null;
  function toast(msg) {
    const el = $("toast");
    el.textContent = msg;
    el.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { el.hidden = true; }, 2800);
  }

  async function copyText(text) {
    try { await navigator.clipboard.writeText(text); return; } catch (e) { /* fallback */ }
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand("copy"); } catch (e) { /* ignore */ }
    document.body.removeChild(ta);
  }

  function showFormMsg(msg) {
    const el = $("form-msg");
    if (!msg) { el.hidden = true; return; }
    el.textContent = msg;
    el.hidden = false;
  }

  // ------------------------------------------------------------ 弹窗

  function openModal(title, html) {
    $("modal-title").textContent = title;
    $("modal-body").innerHTML = html;
    $("modal").hidden = false;
  }
  function closeModal() { $("modal").hidden = true; }

  // ------------------------------------------------------------ 初始化

  async function init() {
    try {
      const h = await api("/api/health");
      $("api-state").innerHTML = '<span class="dot on"></span> LLM：' +
        (h.llm_api ? "API 模式已配置" : "Agent 在环模式（默认，不调用外部 API）");
    } catch (e) {
      $("api-state").innerHTML = '<span class="dot err"></span> 平台连接失败';
    }

    await loadDevice();

    try {
      const ex = await api("/api/examples");
      $("examples").innerHTML = ex.map((e) =>
        '<button type="button" class="chip" data-path="' + esc(e.path) + '" title="' + esc(e.path) + '">' +
        esc(e.name) + "<em>" + esc(e.desc || "") + "</em></button>"
      ).join("");
    } catch (e) { /* 示例目录缺失不影响使用 */ }

    await loadHistory(true);
  }

  async function loadDevice() {
    const bar = $("device-bar");
    if (!bar) return;
    try {
      const d = await api("/api/device");
      const ready = (d.devices || []).filter((x) => x.state === "device");
      if (ready.length) {
        bar.innerHTML = '<span class="dot ok"></span> Android 设备已连接：<b class="mono">' +
          esc(ready.map((x) => x.serial).join(" / ")) + "</b>";
      } else if (d.emulator) {
        bar.innerHTML = '<span class="dot run"></span> 未检测到设备（将自动启动模拟器 <b class="mono">' +
          esc(d.avd) + "</b>）" +
          '<button type="button" class="btn ghost small" id="dev-start">现在启动模拟器</button>';
        $("dev-start").onclick = startDevice;
      } else {
        bar.innerHTML = '<span class="dot err"></span> 未检测到设备，且找不到模拟器（emulator.exe）。' +
          "请连接真机并开启 USB 调试，或安装 Android SDK 模拟器。";
      }
    } catch (e) { bar.innerHTML = ""; }
  }

  async function startDevice() {
    const btn = $("dev-start");
    if (btn) { btn.disabled = true; btn.textContent = "模拟器启动中（约 30 秒）…"; }
    try {
      const r = await api("/api/device/start", { method: "POST" });
      toast("模拟器已就绪：" + r.serial);
    } catch (e) { toast(e.message); }
    await loadDevice();
  }

  async function loadHistory(loadLatest) {
    let runs = [];
    try { runs = await api("/api/runs"); } catch (e) { runs = []; }
    if (!runs.length) {
      $("history").innerHTML = '<div class="muted">暂无记录</div>';
      return;
    }
    $("history").innerHTML = runs.map((r) =>
      '<button type="button" class="hist' + (r.id === currentRunId ? " active" : "") + '" data-id="' + esc(r.id) + '">' +
        '<span class="dot ' + (r.status === "done" ? "ok" : r.status === "error" ? "err" : "run") + '"></span>' +
        '<span class="hist-main"><b>' + esc(r.target_name || r.id) + "</b>" +
        "<small>" + esc(r.created_at || "") + " · " + (r.bugs || 0) + " 个 Bug</small></span>" +
        '<span class="hist-tag">' + esc(STATUS[r.status] || r.status || "") + "</span>" +
      "</button>"
    ).join("");
    if (loadLatest && !currentRunId && runs[0]) {
      await loadRun(runs[0].id);
    }
  }

  // ------------------------------------------------------------ 启动与轮询

  async function start() {
    showFormMsg("");
    const target = $("target").value.trim().replace(/^"|"$/g, "");
    if (!target) { showFormMsg("请先填写待测软件所在目录，或点击上方示例。"); return; }
    const steps = Math.max(1, Math.min(500, parseInt($("steps").value || "40", 10) || 40));
    const seedRaw = $("seed").value.trim();
    let seed = null;
    if (seedRaw !== "") {
      seed = parseInt(seedRaw, 10);
      if (Number.isNaN(seed)) { showFormMsg("随机种子必须是整数，或留空。"); return; }
    }

    $("start").disabled = true;
    $("start").textContent = "启动中…";
    try {
      const run = await api("/api/runs", {
        method: "POST",
        body: JSON.stringify({ target_dir: target, steps: steps, seed: seed, headless: $("headless").checked }),
      });
      currentRunId = run.id;
      currentRun = run;
      $("report-section").hidden = true;
      $("progress-card").hidden = false;
      renderProgress(run);
      startPolling();
      loadHistory(false);
    } catch (e) {
      showFormMsg(e.message);
    } finally {
      $("start").disabled = false;
      $("start").textContent = "开始测试";
    }
  }

  function startPolling() {
    stopPolling();
    pollTimer = setInterval(poll, 600);
  }
  function stopPolling() {
    if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
  }

  async function poll() {
    if (!currentRunId) return;
    const id = currentRunId;
    try {
      const run = await api("/api/runs/" + encodeURIComponent(id));
      if (id !== currentRunId) return;       // 已切换到别的运行
      currentRun = run;
      renderProgress(run);
      if (run.status === "done" || run.status === "error") {
        stopPolling();
        renderReport(run);
        loadHistory(false);
      }
    } catch (e) { /* 瞬时错误忽略，下一轮再取 */ }
  }

  async function refresh() {
    if (!currentRunId) return;
    try {
      const run = await api("/api/runs/" + encodeURIComponent(currentRunId));
      currentRun = run;
      renderProgress(run);
      renderReport(run);
    } catch (e) { toast(e.message); }
  }

  async function loadRun(id) {
    stopPolling();
    currentRunId = id;
    try {
      const run = await api("/api/runs/" + encodeURIComponent(id));
      currentRun = run;
      $("progress-card").hidden = false;
      renderProgress(run);
      renderReport(run);
      if (run.status === "running" || run.status === "queued") startPolling();
      loadHistory(false);
    } catch (e) {
      toast(e.message);
    }
  }

  // ------------------------------------------------------------ 进度区

  function renderProgress(run) {
    const total = (run.options && run.options.steps) || (run.progress && run.progress.total) || 0;
    const done = (run.progress && run.progress.step) || 0;
    $("bar-fill").style.width = total ? Math.min(100, Math.round(done / total * 100)) + "%" : "0%";
    $("prog-num").textContent = done + " / " + total;

    const pill = $("status-pill");
    pill.textContent = STATUS[run.status] || run.status || "";
    pill.className = "status-pill " + (run.status || "");

    const now = $("now-action");
    if (run.error) {
      now.innerHTML = '<span class="err-text">' + esc(run.error) + "</span>";
    } else if (run.status === "done") {
      now.innerHTML = "测试完成，共发现 <b>" + ((run.bugs || []).length) + "</b> 个 Bug";
    } else {
      now.textContent = "当前动作：" + ((run.progress && run.progress.action) || "准备中…");
    }

    const log = $("log");
    log.hidden = false;
    log.textContent = run.log_tail || "";
    log.scrollTop = log.scrollHeight;
    $("cancel").hidden = !(run.status === "running");
  }

  // ------------------------------------------------------------ 报告区

  function renderReport(run) {
    const bugs = (run.bugs || []).slice().sort((a, b) =>
      (SEV_ORDER[a.severity] === undefined ? 1 : SEV_ORDER[a.severity]) -
      (SEV_ORDER[b.severity] === undefined ? 1 : SEV_ORDER[b.severity]) ||
      String(a.id).localeCompare(String(b.id))
    );
    const c = { high: 0, medium: 0, low: 0 };
    bugs.forEach((b) => { c[b.severity] = (c[b.severity] || 0) + 1; });
    const analyzed = bugs.filter((b) => b.analysis).length;
    const s = run.summary || {};
    const isAndroid = run.target_mode === "android";

    $("report-section").hidden = false;
    $("summary").innerHTML =
      fact("待测目录", run.target_dir || "—", "wide mono", run.target_dir) +
      (isAndroid ? fact("测试设备", run.device || "—", "wide mono")
                 : fact("站点地址", run.base_url || "—", "wide mono")) +
      fact("探索步数", (s.steps_done !== undefined ? s.steps_done : (run.progress && run.progress.step) || 0) +
           " / " + ((run.options && run.options.steps) || "—")) +
      fact(isAndroid ? "覆盖界面" : "访问页面", String((s.urls_visited || []).length)) +
      fact("耗时", (s.elapsed_sec !== undefined ? s.elapsed_sec : "—") + " s") +
      fact("发现 Bug", String(bugs.length), "accent") +
      fact("高 / 中 / 低", c.high + " / " + c.medium + " / " + c.low) +
      fact("LLM 已分析", analyzed + " / " + bugs.length);

    $("link-html").href = "/api/runs/" + encodeURIComponent(run.id) + "/report.html";
    $("link-md").href = "/api/runs/" + encodeURIComponent(run.id) + "/report.md";
    $("api-analyze").hidden = !run.llm_api;
    $("gen-all").disabled = !bugs.length;

    if (run.status === "error" && !bugs.length) {
      $("bugs").innerHTML = '<div class="empty error">运行失败：' + esc(run.error || "未知错误") + "</div>";
      return;
    }
    if (!bugs.length) {
      const more = '<br><a href="/api/runs/' + encodeURIComponent(run.id) + '/report.html" target="_blank">查看完整报告（检测项明细 / 探索覆盖 / 动作记录）→</a>';
      $("bugs").innerHTML = run.status === "done"
        ? (isAndroid
            ? '<div class="empty">本次探索未捕获到应用崩溃 / ANR（logcat 中的 FATAL EXCEPTION / ANR in）。<br><span>注意：这只说明「未发现硬错误」，不等于软件没有缺陷。</span>' + more + '</div>'
            : '<div class="empty">本次探索未捕获到运行时错误（pageerror / console.error / 请求失败 / 5xx / 页面崩溃）。<br><span>注意：这只说明「未发现硬错误」，不等于软件没有缺陷。</span>' + more + '</div>')
        : '<div class="empty">运行中，暂未发现错误…</div>';
      return;
    }
    $("bugs").innerHTML = bugs.map(bugCard).join("");
  }

  function fact(k, v, cls, title) {
    const isWide = (cls || "").indexOf("wide") >= 0;
    return '<div class="fact' + (cls === "accent" ? " accent" : "") + (isWide ? " wide" : "") + '"><span>' + esc(k) + '</span>' +
      '<b class="' + (cls === "mono" || isWide ? "mono" : "") + '"' + (title ? ' title="' + esc(title) + '"' : "") + ">" +
      esc(v) + "</b></div>";
  }

  function bugCard(b) {
    const sev = b.severity || "medium";
    const title = b.title_llm || b.title;
    const stack = (b.stack || "").trim();
    const trail = b.trail || [];
    const shot = b.screenshot
      ? '<img class="shot" src="/api/runs/' + encodeURIComponent(currentRunId) + "/screenshot/" +
        encodeURIComponent(b.id) + '" alt="' + esc(b.id) + ' 触发时截图" loading="lazy">'
      : "";

    let llm;
    if (b.analysis) {
      const a = b.analysis;
      const steps = (a.reproduction_steps || []).map((x) => "<li>" + esc(x) + "</li>").join("");
      llm = '<div class="analysis">' +
        '<div class="analysis-head">LLM 根因分析' +
          '<span class="conf">置信度 ' + esc(a.confidence || "—") + "</span>" +
          (a.category ? '<span class="conf">' + esc(a.category) + "</span>" : "") +
        "</div>" +
        '<div class="kv"><span>根因</span><p>' + esc(a.root_cause) + "</p></div>" +
        '<div class="kv"><span>触发条件</span><p>' + esc(a.trigger_condition || "—") + "</p></div>" +
        (steps ? '<div class="kv"><span>复现步骤</span><div><ol class="trail">' + steps + "</ol></div></div>" : "") +
        '<div class="kv"><span>修复建议</span><p>' + esc(a.suggested_fix || "—") + "</p></div>" +
        "</div>";
    } else {
      llm = '<div class="llm-pending"><span>LLM 根因分析：待分析</span>' +
        '<button type="button" class="btn ghost small" data-act="prompt" data-id="' + esc(b.id) + '">生成提示词</button>' +
        '<button type="button" class="btn ghost small" data-act="paste" data-id="' + esc(b.id) + '">粘贴 LLM 结果</button></div>';
    }

    return '<article class="bug sev-' + esc(sev) + '" data-id="' + esc(b.id) + '">' +
      '<div class="bug-head"><span class="bid">' + esc(b.id) + "</span><h3>" + esc(title) + "</h3>" +
        '<div class="badges">' +
          '<span class="badge sev-' + esc(sev) + '">严重性 ' + esc(SEV[sev] || sev) + "</span>" +
          '<span class="badge">' + esc(b.kind_label || b.kind) + "</span>" +
          '<span class="badge">触发 ' + (b.count || 1) + " 次</span>" +
        "</div></div>" +
      '<div class="meta">' + (currentRun && currentRun.target_mode === "android" ? "出错界面 " : "出错页面 ") +
        '<span class="mono">' + esc(b.url || "—") + "</span> · 首次触发第 " +
        esc(b.step) + ' 步 · 签名 <span class="mono">' + esc(b.signature || "") + "</span></div>" +
      '<pre class="msg">' + esc((b.message || "").trim()) + "</pre>" +
      (stack ? '<details class="fold"><summary>查看堆栈</summary><pre>' + esc(stack) + "</pre></details>" : "") +
      '<details class="fold" open><summary>复现步骤（出错前的 ' + trail.length + " 步操作）</summary>" +
        (trail.length ? '<ol class="trail">' + trail.map((t) => "<li>" + esc(t) + "</li>").join("") + "</ol>"
                      : '<p class="muted">无记录</p>') +
      "</details>" +
      shot + llm +
    "</article>";
  }

  // ------------------------------------------------------------ LLM 交互

  async function showPrompt(bugId) {
    try {
      const data = await api("/api/runs/" + encodeURIComponent(currentRunId) + "/llm/prompt/" + encodeURIComponent(bugId));
      openModal("LLM 提示词 · " + bugId,
        '<p class="hint-text">把下面整段文本发给大模型（或本 Agent），再把它返回的 JSON 用「粘贴 LLM 结果」交回平台。' +
        "提示词已同步保存到该运行的 <span class=\"mono\">llm/requests/</span> 目录。</p>" +
        '<textarea id="prompt-text" class="prompt-box" readonly rows="16">' + esc(data.prompt) + "</textarea>" +
        '<div class="modal-actions"><span class="muted mono">' + esc(data.path) + "</span><span class=\"spacer\"></span>" +
        '<button type="button" class="btn primary" id="copy-prompt">复制提示词</button>' +
        '<button type="button" class="btn ghost" data-act="paste" data-id="' + esc(bugId) + '">下一步：粘贴结果</button>' +
        "</div>");
      $("copy-prompt").onclick = async () => { await copyText(data.prompt); toast("提示词已复制"); };
    } catch (e) { toast(e.message); }
  }

  function showPaste(bugId) {
    openModal("粘贴大模型返回的结果 · " + bugId,
      '<p class="hint-text">把大模型返回的 JSON（或整段回复，平台会自动截取其中的 JSON）粘贴到这里。</p>' +
      '<textarea id="paste-text" class="prompt-box" rows="12" placeholder=\'{"title": "…", "severity": "high", "root_cause": "…"}\'></textarea>' +
      '<div id="paste-msg" class="form-msg" hidden></div>' +
      '<div class="modal-actions"><span class="spacer"></span>' +
      '<button type="button" class="btn ghost" id="paste-cancel">取消</button>' +
      '<button type="button" class="btn primary" id="paste-apply">应用分析</button></div>');
    $("paste-cancel").onclick = closeModal;
    $("paste-apply").onclick = async () => {
      const text = $("paste-text").value.trim();
      const msg = $("paste-msg");
      if (!text) { msg.hidden = false; msg.textContent = "请先粘贴大模型返回的内容"; return; }
      $("paste-apply").disabled = true;
      try {
        await api("/api/runs/" + encodeURIComponent(currentRunId) + "/llm/response", {
          method: "POST",
          body: JSON.stringify({ bug_id: bugId, text: text }),
        });
        closeModal();
        toast(bugId + " 已应用 LLM 分析");
        await refresh();
      } catch (e) {
        msg.hidden = false;
        msg.textContent = e.message;
        $("paste-apply").disabled = false;
      }
    };
  }

  async function genAll() {
    try {
      const data = await api("/api/runs/" + encodeURIComponent(currentRunId) + "/llm/prompts", {
        method: "POST", body: JSON.stringify({}),
      });
      const combined = data.items.map((it) => "## " + it.bug_id + "\n\n" + it.prompt).join("\n\n" + "=".repeat(60) + "\n\n");
      openModal("全部 LLM 提示词（" + data.items.length + " 条）",
        '<p class="hint-text">以下提示词已分别保存到该运行的 <span class="mono">llm/requests/</span> 目录。' +
        "可以整段复制交给大模型，再逐条把返回的 JSON 用「粘贴 LLM 结果」回填。</p>" +
        '<textarea id="prompt-text" class="prompt-box" readonly rows="18">' + esc(combined) + "</textarea>" +
        '<div class="modal-actions"><span class="spacer"></span>' +
        '<button type="button" class="btn primary" id="copy-prompt">复制全部</button></div>');
      $("copy-prompt").onclick = async () => { await copyText(combined); toast("已复制全部提示词"); };
    } catch (e) { toast(e.message); }
  }

  async function apiAnalyze() {
    const btn = $("api-analyze");
    btn.disabled = true;
    const old = btn.textContent;
    btn.textContent = "API 分析中…";
    try {
      const data = await api("/api/runs/" + encodeURIComponent(currentRunId) + "/llm/analyze", {
        method: "POST", body: JSON.stringify({}),
      });
      toast("已分析 " + data.analyzed.length + " 条" + (data.errors.length ? "，失败 " + data.errors.length + " 条" : ""));
      await refresh();
    } catch (e) { toast(e.message); }
    finally { btn.disabled = false; btn.textContent = old; }
  }

  async function cancelRun() {
    try {
      await api("/api/runs/" + encodeURIComponent(currentRunId) + "/cancel", { method: "POST" });
      toast("已请求停止，当前这一步结束后停止");
    } catch (e) { toast(e.message); }
  }

  // ------------------------------------------------------------ 事件绑定

  document.addEventListener("DOMContentLoaded", function () {
    $("start").addEventListener("click", start);
    $("target").addEventListener("keydown", (e) => { if (e.key === "Enter") start(); });
    $("cancel").addEventListener("click", cancelRun);
    $("gen-all").addEventListener("click", genAll);
    $("api-analyze").addEventListener("click", apiAnalyze);
    $("modal-close").addEventListener("click", closeModal);
    $("modal").addEventListener("click", (e) => { if (e.target === $("modal")) closeModal(); });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeModal(); });

    $("examples").addEventListener("click", (e) => {
      const chip = e.target.closest(".chip");
      if (chip) { $("target").value = chip.dataset.path; showFormMsg(""); }
    });

    $("history").addEventListener("click", (e) => {
      const item = e.target.closest(".hist");
      if (item) loadRun(item.dataset.id);
    });

    // 所有 data-act 按钮（Bug 卡片 + 弹窗内）统一委托
    document.addEventListener("click", (e) => {
      const el = e.target.closest("[data-act]");
      if (!el) return;
      if (el.dataset.act === "prompt") showPrompt(el.dataset.id);
      else if (el.dataset.act === "paste") showPaste(el.dataset.id);
    });

    init();
  });
})();
