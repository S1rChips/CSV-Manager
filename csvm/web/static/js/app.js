/* CSV Manager panel frontend logic (no emoji, bilingual aware). */
(function () {
  "use strict";

  var BOOT = window.CSVM || { csrf: "", authed: false, lang: "en" };
  var catalog = {};

  /* ------------------------------------------------------------------ i18n */

  function loadCatalog() {
    return fetch("/api/i18n", { credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (body) {
        if (body && body.ok && body.data) {
          catalog = body.data.catalog || {};
        }
      })
      .catch(function () { catalog = {}; });
  }

  function t(key, params) {
    var parts = key.split(".");
    var node = catalog;
    for (var i = 0; i < parts.length; i++) {
      if (node == null || typeof node !== "object") { return key; }
      node = node[parts[i]];
    }
    var text = (typeof node === "string") ? node : key;
    if (params) {
      Object.keys(params).forEach(function (k) {
        text = text.split("{" + k + "}").join(params[k]);
      });
    }
    return text;
  }

  /* ------------------------------------------------------------------ helpers */

  function esc(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function toast(message, type) {
    var root = document.getElementById("toasts");
    if (!root) { return; }
    var el = document.createElement("div");
    el.className = "toast " + (type || "");
    el.textContent = message;
    root.appendChild(el);
    setTimeout(function () {
      el.style.opacity = "0";
      setTimeout(function () { el.remove(); }, 250);
    }, 4200);
  }

  function ApiError(message, data) {
    this.message = message;
    this.data = data || null;
  }
  ApiError.prototype = Object.create(Error.prototype);

  function api(path, options) {
    options = options || {};
    var headers = options.headers || {};
    if (options.json !== undefined) {
      headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(options.json);
    }
    if (options.method && options.method !== "GET") {
      headers["X-CSRF-Token"] = BOOT.csrf;
    }
    options.headers = headers;
    options.credentials = "same-origin";
    return fetch("/api" + path, options).then(function (response) {
      return response.json().catch(function () { return null; }).then(function (body) {
        if (response.status === 401 && BOOT.authed) {
          window.location.href = "/login";
          throw new ApiError(t("toasts.session_expired"), body);
        }
        if (!response.ok || (body && body.ok === false)) {
          var message = (body && body.message) || t("toasts.operation_failed");
          if (body && body.detail) { message += " (" + body.detail + ")"; }
          throw new ApiError(message, body);
        }
        return body;
      });
    });
  }

  function on(id, event, handler) {
    var el = document.getElementById(id);
    if (el) { el.addEventListener(event, handler); }
    return el;
  }

  function qs(sel) { return document.querySelector(sel); }

  function confirmMsg(key) {
    return window.confirm(t(key));
  }

  function setStateButtons(state) {
    var start = document.getElementById("btn-start");
    var stop = document.getElementById("btn-stop");
    var restart = document.getElementById("btn-restart");
    if (start) { start.disabled = state === "running"; }
    if (stop) { stop.disabled = state !== "running"; }
    if (restart) { restart.disabled = false; }
  }

  /* ------------------------------------------------------------------ dashboard */

  function initDashboard() {
    var refreshTimer = null;

    function refresh() {
      api("/servers").then(function (body) {
        var servers = body.data.servers || [];
        var tbody = qs("#servers-table tbody");
        if (!tbody) { return; }
        var rows = "";
        servers.forEach(function (s) {
          var stateKey = {
            running: "common.running", stopped: "common.stopped",
            installing: "common.installing", updating: "common.updating",
            error: "common.error_state", not_installed: "common.not_installed"
          }[s.state] || "common.unknown";
          var uptime = (s.uptime_seconds != null) ? fmtDuration(s.uptime_seconds) : "-";
          rows += "<tr data-id=\"" + esc(s.id) + "\">" +
            "<td><a class=\"table-link\" href=\"/servers/" + esc(s.id) + "\">" + esc(s.name) + "</a></td>" +
            "<td><code>" + esc(s.id) + "</code></td>" +
            "<td>" + esc(s.port) + "</td>" +
            "<td>" + esc(s.map) + "</td>" +
            "<td><span class=\"badge state-" + esc(s.state) + "\">" + esc(t(stateKey)) + "</span></td>" +
            "<td>" + esc(uptime) + "</td>" +
            "<td class=\"row-actions\">" +
            "<a class=\"btn btn-ghost btn-sm\" href=\"/servers/" + esc(s.id) + "\">" + esc(t("common.open")) + "</a>" +
            "<button class=\"btn btn-sm act\" data-action=\"start\"" + (s.state === "running" ? " disabled" : "") + ">" + esc(t("common.start")) + "</button>" +
            "<button class=\"btn btn-sm act\" data-action=\"stop\"" + (s.state !== "running" ? " disabled" : "") + ">" + esc(t("common.stop")) + "</button>" +
            "<button class=\"btn btn-sm btn-danger act\" data-action=\"delete\">" + esc(t("common.delete")) + "</button>" +
            "</td></tr>";
        });
        if (!servers.length) {
          rows = "<tr><td colspan=\"7\" class=\"table-empty\">" + esc(t("dashboard.empty")) + "</td></tr>";
        }
        tbody.innerHTML = rows;
        var running = servers.filter(function (s) { return s.state === "running"; }).length;
        var stat = document.getElementById("stat-running");
        if (stat) { stat.textContent = String(running); }
        bindServerRows();
      }).catch(function (err) { /* silent for background refresh */ });
      api("/install/jobs").then(function (body) {
        renderJobs(body.data.jobs || []);
      }).catch(function () {});
    }

    function bindServerRows() {
      var tbody = qs("#servers-table tbody");
      if (!tbody) { return; }
      Array.prototype.forEach.call(tbody.querySelectorAll("button.act"), function (btn) {
        btn.onclick = function () {
          var row = btn.closest("tr");
          var id = row.getAttribute("data-id");
          var action = btn.getAttribute("data-action");
          if (action === "delete") {
            if (!confirmMsg("server.confirm_delete")) { return; }
            api("/servers/" + id, { method: "DELETE" }).then(function (body) {
              toast(body.message || t("api.deleted"), "success");
              refresh();
            }).catch(function (err) { toast(err.message, "error"); });
            return;
          }
          api("/servers/" + id + "/actions", { method: "POST", json: { action: action } })
            .then(function (body) { toast(body.message || t("api.saved"), "success"); refresh(); })
            .catch(function (err) { toast(err.message, "error"); });
        };
      });
    }

    function renderJobs(jobs) {
      var tbody = document.getElementById("jobs-body");
      if (!tbody) { return; }
      if (!jobs.length) {
        tbody.innerHTML = "<tr><td colspan=\"3\" class=\"table-empty\">" + esc(t("dashboard.installs_empty")) + "</td></tr>";
        return;
      }
      var rows = "";
      jobs.forEach(function (job) {
        rows += "<tr>" +
          "<td>" + esc(job.server_id) + "</td>" +
          "<td><span class=\"badge state-" + esc(job.stage) + "\">" + esc(t("dashboard.stage_" + job.stage)) + "</span></td>" +
          "<td><div class=\"progress\"><div class=\"progress-bar\" style=\"width:" + Number(job.percent || 0) + "%\"></div></div>" +
          "<span class=\"progress-text\">" + Number(job.percent || 0).toFixed(0) + "%</span></td></tr>";
      });
      tbody.innerHTML = rows;
    }

    refresh();
    refreshTimer = setInterval(refresh, 5000);
    window.addEventListener("beforeunload", function () { clearInterval(refreshTimer); });
  }

  /* ------------------------------------------------------------------ install */

  function initInstall() {
    var form = document.getElementById("install-form");
    if (!form) { return; }

    form.addEventListener("submit", function (event) {
      event.preventDefault();
      var data = formToObject(form);
      data.port = Number(data.port || 27015);
      data.rcon_port = Number(data.rcon_port || 0);
      data.startup_players = Number(data.startup_players || 12);
      data.rcon_enabled = !!form.querySelector('[name="rcon_enabled"]').checked;
      data.auto_restart = !!form.querySelector('[name="auto_restart"]').checked;
      var submit = document.getElementById("install-submit");
      submit.disabled = true;
      submit.textContent = t("common.loading");
      api("/servers", { method: "POST", json: data })
        .then(function () {
          return api("/servers/" + data.id + "/install", { method: "POST", json: { validate: true } });
        })
        .then(function (body) {
          toast(body.message || t("api.install_started"), "success");
          window.location.href = "/servers/" + encodeURIComponent(data.id);
        })
        .catch(function (err) {
          toast(err.message, "error");
          submit.disabled = false;
          submit.textContent = t("install.submit");
        });
    });

    setInterval(function () {
      api("/install/jobs").then(function (body) { renderInstallJobs(body.data.jobs || []); }).catch(function () {});
    }, 2500);
  }

  function renderInstallJobs(jobs) {
    var tbody = document.getElementById("jobs-body");
    if (!tbody || !jobs.length) { return; }
    var rows = "";
    jobs.forEach(function (job) {
      rows += "<tr>" +
        "<td>" + esc(job.server_id) + "</td>" +
        "<td><span class=\"badge state-" + esc(job.stage) + "\">" + esc(t("dashboard.stage_" + job.stage)) + "</span></td>" +
        "<td><div class=\"progress\"><div class=\"progress-bar\" style=\"width:" + Number(job.percent || 0) + "%\"></div></div>" +
        "<span class=\"progress-text\">" + Number(job.percent || 0).toFixed(0) + "%</span></td></tr>";
    });
    tbody.innerHTML = rows;
  }

  /* ------------------------------------------------------------------ server page */

  function initServer() {
    var serverId = window.location.pathname.split("/").pop();
    if (!serverId) { return; }

    var consoleBox = document.getElementById("console-box");
    var lastSeq = 0;
    var eventSource = null;

    function appendLine(line) {
      if (!consoleBox) { return; }
      var empty = consoleBox.querySelector(".console-empty");
      if (empty) { empty.remove(); }
      var span = document.createElement("span");
      var text = line.text || "";
      if (/error|fatal|failed/i.test(text)) { span.className = "line-error"; }
      else if (/warn/i.test(text)) { span.className = "line-warn"; }
      span.textContent = text + "\n";
      consoleBox.appendChild(span);
      consoleBox.scrollTop = consoleBox.scrollHeight;
    }

    function startStream() {
      if (!consoleBox || !window.EventSource) { return; }
      if (eventSource) { eventSource.close(); }
      eventSource = new EventSource("/api/servers/" + serverId + "/console/stream?after=" + lastSeq);
      eventSource.onmessage = function (event) {
        try {
          var line = JSON.parse(event.data);
          lastSeq = line.seq;
          appendLine(line);
        } catch (err) { /* ignore malformed frames */ }
      };
    }

    api("/servers/" + serverId + "/console?tail=200").then(function (body) {
      (body.data.lines || []).forEach(function (line) {
        lastSeq = Math.max(lastSeq, line.seq);
        appendLine(line);
      });
      startStream();
    }).catch(function () {});

    function doAction(action, confirmKey) {
      var run = function () {
        api("/servers/" + serverId + "/actions", { method: "POST", json: { action: action } })
          .then(function (body) { toast(body.message || t("api.saved"), "success"); setTimeout(refreshState, 1200); })
          .catch(function (err) { toast(err.message, "error"); });
      };
      if (confirmKey && !confirmMsg(confirmKey)) { return; }
      run();
    }

    function refreshState() {
      api("/servers/" + serverId).then(function (body) {
        var badge = document.getElementById("server-state-badge");
        var pid = document.getElementById("server-pid");
        var state = body.data.state;
        if (badge) {
          var stateKey = {
            running: "common.running", stopped: "common.stopped",
            installing: "common.installing", updating: "common.updating",
            error: "common.error_state", not_installed: "common.not_installed"
          }[state] || "common.unknown";
          badge.className = "badge badge-lg state-" + state;
          badge.textContent = t(stateKey);
        }
        if (pid) { pid.textContent = t("common.pid") + ": " + (body.data.pid || "-"); }
        setStateButtons(state);
      }).catch(function () {});
    }

    on("btn-start", "click", function () { doAction("start"); });
    on("btn-stop", "click", function () { doAction("stop"); });
    on("btn-restart", "click", function () { doAction("restart"); });
    on("btn-update", "click", function () { doAction("update", "server.update_confirm"); });
    on("btn-delete", "click", function () {
      if (!confirmMsg("server.confirm_delete")) { return; }
      api("/servers/" + serverId, { method: "DELETE" }).then(function () {
        window.location.href = "/";
      }).catch(function (err) { toast(err.message, "error"); });
    });
    on("btn-archive", "click", function () {
      if (!confirmMsg("server.archive_confirm")) { return; }
      toast(t("common.loading"));
      window.location.href = "/api/servers/" + serverId + "/archive";
    });
    on("btn-install", "click", function () {
      if (!confirmMsg("server.confirm_install")) { return; }
      var validate = document.getElementById("install-validate");
      api("/servers/" + serverId + "/install", { method: "POST", json: { validate: !!(validate && validate.checked) } })
        .then(function (body) { toast(body.message || t("api.install_started"), "success"); refreshState(); })
        .catch(function (err) { toast(err.message, "error"); });
    });
    on("btn-console-clear", "click", function () {
      if (consoleBox) { consoleBox.innerHTML = "<span class=\"console-empty\">" + esc(t("server.console_empty")) + "</span>"; }
    });
    on("btn-rcon", "click", sendRcon);
    on("rcon-input", "keydown", function (event) {
      if (event.key === "Enter") { sendRcon(); }
    });

    function sendRcon() {
      var input = document.getElementById("rcon-input");
      if (!input || !input.value.trim()) { return; }
      api("/servers/" + serverId + "/console", { method: "POST", json: { command: input.value.trim() } })
        .then(function (body) {
          var response = (body.data && body.data.response) || "";
          if (response) { appendLine({ text: "[rcon] " + response, seq: lastSeq }); }
          toast(body.message || t("api.command_sent"), "success");
          input.value = "";
        })
        .catch(function (err) { toast(err.message, "error"); });
    }

    /* settings form */
    var settingsForm = document.getElementById("settings-form");
    if (settingsForm) {
      api("/servers/" + serverId + "/config").then(function (body) {
        var config = body.data.config || {};
        ["name", "port", "map", "hostname", "startup_players", "rcon_port", "extra_args"].forEach(function (key) {
          var field = settingsForm.querySelector('[name="' + key + '"]');
          if (field && config[key] != null) { field.value = config[key]; }
        });
        var rconEnabled = settingsForm.querySelector('[name="rcon_enabled"]');
        if (rconEnabled) { rconEnabled.checked = !!config.rcon_enabled; }
        var autoRestart = settingsForm.querySelector('[name="auto_restart"]');
        if (autoRestart) { autoRestart.checked = !!config.auto_restart; }
      }).catch(function () {});
      settingsForm.addEventListener("submit", function (event) {
        event.preventDefault();
        var data = formToObject(settingsForm);
        data.port = Number(data.port);
        data.rcon_port = Number(data.rcon_port);
        data.startup_players = Number(data.startup_players);
        data.rcon_enabled = !!settingsForm.querySelector('[name="rcon_enabled"]').checked;
        data.auto_restart = !!settingsForm.querySelector('[name="auto_restart"]').checked;
        var password = (data.rcon_password || "").trim();
        if (!password) { delete data.rcon_password; }
        api("/servers/" + serverId + "/config", { method: "PUT", json: data })
          .then(function (body) { toast(body.message || t("api.saved"), "success"); })
          .catch(function (err) { toast(err.message, "error"); });
      });
    }

    /* config editor */
    var cfgFile = document.getElementById("cfg-file");
    var cfgContent = document.getElementById("cfg-content");
    function loadCfg() {
      if (!cfgFile || !cfgContent) { return; }
      api("/servers/" + serverId + "/file/content?path=" + encodeURIComponent(cfgFile.value))
        .then(function (body) { cfgContent.value = body.data.content; })
        .catch(function (err) { cfgContent.value = ""; toast(err.message, "error"); });
    }
    if (cfgFile) { cfgFile.addEventListener("change", loadCfg); loadCfg(); }
    on("btn-cfg-save", "click", function () {
      if (!cfgFile || !cfgContent) { return; }
      api("/servers/" + serverId + "/file/content", { method: "PUT", json: { path: cfgFile.value, content: cfgContent.value } })
        .then(function (body) { toast(body.message || t("files.file_saved"), "success"); })
        .catch(function (err) { toast(err.message, "error"); });
    });
  }

  /* ------------------------------------------------------------------ files */

  function initFiles() {
    var serverSelect = document.getElementById("files-server");
    if (!serverSelect) { return; }
    var currentPath = "";
    var editingPath = null;

    function selected() { return serverSelect.value; }

    function setButtons(enabled) {
      ["btn-up", "btn-mkdir", "btn-archive"].forEach(function (id) {
        var el = document.getElementById(id);
        if (el) { el.disabled = !enabled; }
      });
      var label = document.getElementById("btn-upload-label");
      if (label) { label.style.opacity = enabled ? "1" : "0.45"; }
      var upload = document.getElementById("btn-upload");
      if (upload) { upload.disabled = !enabled; }
    }

    function crumbsHtml(crumbs) {
      var html = "<a href=\"#\" data-crumb=\"\">" + esc(t("files.root")) + "</a>";
      crumbs.slice(1).forEach(function (crumb) {
        html += " <span class=\"sep\">/</span> <a href=\"#\" data-crumb=\"" + esc(crumb.path) + "\">" + esc(crumb.name) + "</a>";
      });
      return html;
    }

    function load() {
      var server = selected();
      if (!server) { return; }
      api("/servers/" + server + "/files?path=" + encodeURIComponent(currentPath))
        .then(function (body) {
          var data = body.data;
          var crumbs = document.getElementById("breadcrumbs");
          if (crumbs) { crumbs.innerHTML = crumbsHtml(data.breadcrumbs || []); }
          Array.prototype.forEach.call(crumbs ? crumbs.querySelectorAll("a") : [], function (link) {
            link.onclick = function (event) {
              event.preventDefault();
              currentPath = link.getAttribute("data-crumb") || "";
              load();
            };
          });
          renderEntries(server, data.entries || []);
        })
        .catch(function (err) { toast(err.message, "error"); });
    }

    function renderEntries(server, entries) {
      var tbody = document.getElementById("files-body");
      if (!tbody) { return; }
      if (!entries.length) {
        tbody.innerHTML = "<tr><td colspan=\"5\" class=\"table-empty\">" + esc(t("files.empty_dir")) + "</td></tr>";
        return;
      }
      var rows = "";
      entries.forEach(function (entry) {
        var icon = entry.is_dir ? "<span class=\"file-icon dir\">D</span>" : "<span class=\"file-icon\">F</span>";
        var nameHtml = entry.is_dir
          ? "<a href=\"#\" data-open=\"" + esc(entry.path) + "\">" + esc(entry.name) + "</a>"
          : "<span>" + esc(entry.name) + "</span>";
        var isArchive = /\.(zip|tar|gz|tgz)$/i.test(entry.name) && !entry.is_dir;
        rows += "<tr data-path=\"" + esc(entry.path) + "\">" +
          "<td>" + icon + nameHtml + "</td>" +
          "<td>" + (entry.is_dir ? "-" : fmtBytes(entry.size)) + "</td>" +
          "<td>" + (entry.mtime ? new Date(entry.mtime * 1000).toLocaleString() : "-") + "</td>" +
          "<td>" + esc(entry.permissions || "-") + "</td>" +
          "<td class=\"row-actions\">" +
          (entry.is_text ? "<button class=\"btn btn-sm act\" data-op=\"edit\">" + esc(t("common.edit")) + "</button>" : "") +
          (!entry.is_dir ? "<a class=\"btn btn-sm\" href=\"/api/servers/" + esc(server) + "/file/download?path=" + encodeURIComponent(entry.path) + "\">" + esc(t("common.download")) + "</a>" : "") +
          (isArchive ? "<button class=\"btn btn-sm act\" data-op=\"extract\">" + esc("Extract") + "</button>" : "") +
          "<button class=\"btn btn-sm act\" data-op=\"rename\">" + esc(t("common.rename")) + "</button>" +
          "<button class=\"btn btn-sm btn-danger act\" data-op=\"delete\">" + esc(t("common.delete")) + "</button>" +
          "</td></tr>";
      });
      tbody.innerHTML = rows;
      Array.prototype.forEach.call(tbody.querySelectorAll("a[data-open]"), function (link) {
        link.onclick = function (event) {
          event.preventDefault();
          currentPath = link.getAttribute("data-open");
          load();
        };
      });
      Array.prototype.forEach.call(tbody.querySelectorAll("button.act"), function (btn) {
        btn.onclick = function () { entryOp(server, btn, btn.closest("tr").getAttribute("data-path")); };
      });
    }

    function entryOp(server, btn, path) {
      var op = btn.getAttribute("data-op");
      if (op === "edit") { openEditor(server, path); return; }
      if (op === "delete") {
        if (!confirmMsg("files.delete_confirm")) { return; }
        ops(server, { op: "delete", path: path });
      } else if (op === "rename") {
        var name = window.prompt(t("files.rename_prompt"), path.split("/").pop());
        if (!name) { return; }
        ops(server, { op: "rename", path: path, name: name });
      } else if (op === "extract") {
        ops(server, { op: "extract", path: path });
      }
    }

    function ops(server, payload) {
      api("/servers/" + server + "/files/ops", { method: "POST", json: payload })
        .then(function (body) {
          toast(body.message || t("api.saved"), "success");
          if (editingPath && payload.op === "delete" && payload.path === editingPath) { closeEditor(); }
          load();
        })
        .catch(function (err) { toast(err.message, "error"); });
    }

    function openEditor(server, path) {
      api("/servers/" + server + "/file/content?path=" + encodeURIComponent(path))
        .then(function (body) {
          var card = document.getElementById("editor-card");
          var content = document.getElementById("editor-content");
          var label = document.getElementById("editor-path");
          if (!card || !content) { return; }
          editingPath = path;
          card.hidden = false;
          if (label) { label.textContent = path; }
          content.value = body.data.content;
        })
        .catch(function (err) { toast(err.message, "error"); });
    }

    function closeEditor() {
      var card = document.getElementById("editor-card");
      if (card) { card.hidden = true; }
      editingPath = null;
    }

    on("btn-editor-close", "click", closeEditor);
    on("btn-editor-save", "click", function () {
      if (!editingPath) { return; }
      var content = document.getElementById("editor-content");
      api("/servers/" + selected() + "/file/content", { method: "PUT", json: { path: editingPath, content: content.value } })
        .then(function (body) { toast(body.message || t("files.file_saved"), "success"); })
        .catch(function (err) { toast(err.message, "error"); });
    });

    on("btn-up", "click", function () {
      var parts = currentPath.split("/").filter(Boolean);
      parts.pop();
      currentPath = parts.join("/");
      load();
    });

    on("btn-mkdir", "click", function () {
      var name = window.prompt(t("files.new_folder_prompt"));
      if (!name) { return; }
      ops(selected(), { op: "mkdir", path: currentPath, name: name });
    });

    on("btn-archive", "click", function () {
      if (!confirmMsg("server.archive_confirm")) { return; }
      window.location.href = "/api/servers/" + selected() + "/archive";
    });

    on("btn-upload", "change", function () {
      var input = document.getElementById("btn-upload");
      if (!input.files || !input.files.length) { return; }
      var file = input.files[0];
      var isArchive = /\.(zip|tar\.gz|tgz|tar)$/i.test(file.name);
      var form = new FormData();
      form.append("path", currentPath);
      form.append("file", file);
      if (isArchive) { form.append("extract", "1"); }
      fetch("/api/servers/" + selected() + "/file/upload", {
        method: "POST",
        body: form,
        headers: { "X-CSRF-Token": BOOT.csrf },
        credentials: "same-origin"
      }).then(function (response) { return response.json(); }).then(function (body) {
        if (body && body.ok === false) { throw new ApiError(body.message || t("toasts.operation_failed")); }
        toast(t("api.uploaded"), "success");
        load();
        input.value = "";
      }).catch(function (err) { toast(err.message, "error"); });
    });

    serverSelect.addEventListener("change", function () {
      currentPath = "";
      closeEditor();
      setButtons(!!selected());
      load();
    });

    if (serverSelect.value) { setButtons(true); load(); } else { setButtons(false); }
  }

  /* ------------------------------------------------------------------ plugins */

  function initPlugins() {
    var lang = BOOT.lang;

    function loadInstalled() {
      api("/plugins").then(function (body) {
        var tbody = document.getElementById("installed-body");
        if (!tbody) { return; }
        var plugins = body.data.plugins || [];
        if (!plugins.length) {
          tbody.innerHTML = "<tr><td colspan=\"6\" class=\"table-empty\">" + esc(t("plugins.installed_empty")) + "</td></tr>";
          return;
        }
        var rows = "";
        plugins.forEach(function (plugin) {
          rows += "<tr data-name=\"" + esc(plugin.name) + "\">" +
            "<td><strong>" + esc(plugin.name) + "</strong></td>" +
            "<td>" + esc(plugin.version || "-") + "</td>" +
            "<td>" + esc(plugin.author || "-") + "</td>" +
            "<td>" + esc(plugin.description_en || "") + "</td>" +
            "<td><span class=\"badge " + (plugin.enabled ? "state-running" : "state-stopped") + "\">" +
            esc(t(plugin.enabled ? "plugins.enabled" : "plugins.disabled")) + "</span></td>" +
            "<td class=\"row-actions\">" +
            "<button class=\"btn btn-sm act\" data-op=\"toggle\">" + esc(t(plugin.enabled ? "plugins.disabled" : "plugins.enabled")) + "</button>" +
            "<button class=\"btn btn-sm btn-danger act\" data-op=\"uninstall\">" + esc(t("common.uninstall")) + "</button>" +
            "</td></tr>";
        });
        tbody.innerHTML = rows;
        Array.prototype.forEach.call(tbody.querySelectorAll("button.act"), function (btn) {
          btn.onclick = function () {
            var name = btn.closest("tr").getAttribute("data-name");
            if (btn.getAttribute("data-op") === "toggle") {
              var enabled = btn.textContent.trim() === t("plugins.disabled");
              api("/plugins/" + name, { method: "POST", json: { enabled: enabled } })
                .then(function (body) { toast(body.message || t("api.saved"), "success"); loadInstalled(); })
                .catch(function (err) { toast(err.message, "error"); });
            } else {
              if (!confirmMsg("plugins.uninstall_confirm")) { return; }
              api("/plugins/" + name, { method: "DELETE" })
                .then(function (body) { toast(body.message || t("api.uninstalled"), "success"); loadInstalled(); loadStore(); })
                .catch(function (err) { toast(err.message, "error"); });
            }
          };
        });
      }).catch(function (err) { toast(err.message, "error"); });
    }

    function loadStore() {
      api("/plugins/store").then(function (body) {
        var tbody = document.getElementById("store-body");
        if (!tbody) { return; }
        var entries = body.data.entries || [];
        if (!entries.length) {
          tbody.innerHTML = "<tr><td colspan=\"4\" class=\"table-empty\">" + esc(t("plugins.store_empty")) + "</td></tr>";
          return;
        }
        var rows = "";
        entries.forEach(function (entry) {
          var description = lang === "fa" ? (entry.description_fa || entry.description_en) : (entry.description_en || entry.description_fa);
          rows += "<tr>" +
            "<td><strong>" + esc(entry.name) + "</strong></td>" +
            "<td>" + esc(entry.version) + "</td>" +
            "<td>" + esc(description || "") + "</td>" +
            "<td>" + (entry.installed
              ? "<span class=\"badge state-running\">" + esc(t("common.installed")) + "</span>"
              : "<button class=\"btn btn-primary btn-sm store-install\" data-name=\"" + esc(entry.name) + "\">" + esc(t("plugins.install")) + "</button>") +
            "</td></tr>";
        });
        tbody.innerHTML = rows;
        Array.prototype.forEach.call(tbody.querySelectorAll("button.store-install"), function (btn) {
          btn.onclick = function () {
            btn.disabled = true;
            api("/plugins/install", { method: "POST", json: { name: btn.getAttribute("data-name") } })
              .then(function (body) { toast(body.message || t("api.installed"), "success"); loadInstalled(); loadStore(); })
              .catch(function (err) { toast(err.message, "error"); btn.disabled = false; });
          };
        });
      }).catch(function () {
        var tbody = document.getElementById("store-body");
        if (tbody) { tbody.innerHTML = "<tr><td colspan=\"4\" class=\"table-empty\">" + esc(t("plugins.store_empty")) + "</td></tr>"; }
      });
    }

    on("btn-plugins-reload", "click", function () { loadInstalled(); loadStore(); });
    on("store-search", "keydown", function (event) {
      if (event.key !== "Enter") { return; }
      var query = event.target.value.trim();
      api("/plugins/store?q=" + encodeURIComponent(query)).then(function (body) {
        /* reuse render by calling loadStore with server side filter applied */
      }).catch(function () {});
    });
    on("btn-plugin-url", "click", function () {
      var input = document.getElementById("plugin-url");
      var url = (input && input.value || "").trim();
      if (!url) { return; }
      api("/plugins/install", { method: "POST", json: { url: url } })
        .then(function (body) { toast(body.message || t("api.installed"), "success"); input.value = ""; loadInstalled(); loadStore(); })
        .catch(function (err) { toast(err.message, "error"); });
    });

    loadInstalled();
    loadStore();
  }

  /* ------------------------------------------------------------------ settings */

  function initSettings() {
    var form = document.getElementById("settings-form");
    if (form) {
      form.addEventListener("submit", function (event) {
        event.preventDefault();
        var data = formToObject(form);
        api("/settings", { method: "PUT", json: data })
          .then(function (body) {
            toast(body.message || t("settings.saved"), "success");
            setTimeout(function () { window.location.reload(); }, 700);
          })
          .catch(function (err) { toast(err.message, "error"); });
      });
    }
    var credentials = document.getElementById("credentials-form");
    if (credentials) {
      credentials.addEventListener("submit", function (event) {
        event.preventDefault();
        var data = formToObject(credentials);
        if (data.password !== data.confirm) {
          toast(t("settings.password_mismatch"), "error");
          return;
        }
        api("/settings/credentials", { method: "POST", json: data })
          .then(function (body) {
            toast(body.message || t("api.credentials_updated"), "success");
            setTimeout(function () { window.location.href = "/login"; }, 700);
          })
          .catch(function (err) { toast(err.message, "error"); });
      });
    }
  }

  /* ------------------------------------------------------------------ system */

  function initSystem() {
    Array.prototype.forEach.call(document.querySelectorAll("button.service-btn"), function (btn) {
      btn.onclick = function () {
        var target = btn.getAttribute("data-target");
        var action = btn.getAttribute("data-action");
        var payload = { target: target, action: action };
        if (target === "server") {
          var select = document.getElementById("service-server");
          var serverId = select ? select.value : "";
          if (!serverId) { toast(t("files.select_first"), "error"); return; }
          payload.server_id = serverId;
        }
        btn.disabled = true;
        api("/system/service", { method: "POST", json: payload })
          .then(function (body) { toast(body.message || t("api.saved"), "success"); setTimeout(function () { window.location.reload(); }, 900); })
          .catch(function (err) { toast(err.message, "error"); btn.disabled = false; });
      };
    });
  }

  /* ------------------------------------------------------------------ shared utils */

  function formToObject(form) {
    var data = {};
    Array.prototype.forEach.call(form.elements, function (el) {
      if (!el.name || el.type === "file" || el.disabled) { return; }
      if (el.type === "checkbox") { data[el.name] = el.checked; }
      else { data[el.name] = el.value; }
    });
    return data;
  }

  function fmtBytes(size) {
    if (size == null) { return "-"; }
    var units = ["B", "KB", "MB", "GB", "TB"];
    var value = Number(size);
    var unit = 0;
    while (value >= 1024 && unit < units.length - 1) { value /= 1024; unit++; }
    return (unit === 0 ? value.toFixed(0) : value.toFixed(1)) + " " + units[unit];
  }

  function fmtDuration(seconds) {
    var total = Math.max(0, Math.floor(Number(seconds) || 0));
    var days = Math.floor(total / 86400);
    var hours = Math.floor((total % 86400) / 3600);
    var minutes = Math.floor((total % 3600) / 60);
    var secs = total % 60;
    if (days) { return days + "d " + hours + "h " + minutes + "m"; }
    if (hours) { return hours + "h " + minutes + "m"; }
    if (minutes) { return minutes + "m " + secs + "s"; }
    return secs + "s";
  }

  /* ------------------------------------------------------------------ boot */

  var PAGE_INIT = {
    dashboard: initDashboard,
    install: initInstall,
    server: initServer,
    files: initFiles,
    plugins: initPlugins,
    settings: initSettings,
    system: initSystem
  };

  document.addEventListener("DOMContentLoaded", function () {
    loadCatalog().then(function () {
      var init = PAGE_INIT[document.body.getAttribute("data-page")];
      if (init) { init(); }
    });
  });
})();
