/* 静态原型的交互层：只做看得见的反馈，不连接任何后端，也不写文件。 */
(() => {
  const qs = (sel, root = document) => root.querySelector(sel);
  const qsa = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const isDisabled = (el) => el.getAttribute("aria-disabled") === "true" || el.disabled === true;

  /* ---------------------------------------------------------------- toast */
  let toastEl = null;
  let toastTimer = null;
  function toast(message) {
    if (!toastEl) {
      toastEl = document.createElement("div");
      toastEl.className = "toast";
      toastEl.setAttribute("role", "status");
      toastEl.setAttribute("data-testid", "prototype-toast");
      toastEl.innerHTML = '<span class="tdot"></span><span class="ttext"></span>';
      document.body.appendChild(toastEl);
    }
    toastEl.querySelector(".ttext").textContent = message;
    toastEl.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.remove("show"), 2600);
  }

  /* ---------------------------------------------------------------- popovers */
  function closeMenus(except = null) {
    qsa("[data-menu]").forEach((trigger) => {
      const card = trigger.closest(".composer-card");
      const name = trigger.dataset.menu;
      const pop = card ? card.querySelector(`[data-popover="${name}"]`) : null;
      if (pop === except) return;
      if (pop) pop.hidden = true;
      trigger.setAttribute("aria-expanded", "false");
    });
  }

  function closeRowMenus(except = null) {
    qsa("[data-row-menu]").forEach((trigger) => {
      const pop = trigger.closest(".side-row")?.querySelector(".row-popover");
      if (pop === except) return;
      if (pop) pop.hidden = true;
    });
  }

  function closeProfileMenu() {
    const pop = qs(".profile-popover");
    const trigger = qs("[data-profile-menu]");
    if (pop) pop.hidden = true;
    if (trigger) trigger.setAttribute("aria-expanded", "false");
  }

  document.addEventListener("click", (event) => {
    const trigger = event.target.closest("[data-menu]");
    if (trigger) {
      event.preventDefault();
      event.stopPropagation();
      const card = trigger.closest(".composer-card");
      const name = trigger.dataset.menu;
      const pop = card ? card.querySelector(`[data-popover="${name}"]`) : null;
      if (!pop) return;
      const willOpen = pop.hidden;
      closeMenus();
      if (willOpen) {
        pop.hidden = false;
        trigger.setAttribute("aria-expanded", "true");
      }
      closeRowMenus();
      closeProfileMenu();
      return;
    }
    if (!event.target.closest(".popover")) closeMenus();
    if (!event.target.closest(".row-popover")) closeRowMenus();
    if (!event.target.closest(".profile-wrap")) closeProfileMenu();
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      closeMenus();
      closeRowMenus();
      closeProfileMenu();
    }
  });

  /* ---------------------------------------------------------------- composer */
  function sendButtonOf(card) {
    return card ? card.querySelector("[data-testid='composer-send']") : null;
  }
  function syncSend(card) {
    const input = card.querySelector("[data-testid='composer-input']");
    const send = sendButtonOf(card);
    if (!input || !send) return;
    send.disabled = input.disabled || input.value.trim() === "";
  }

  qsa(".composer-card").forEach((card) => {
    const input = card.querySelector("[data-testid='composer-input']");
    if (input) {
      input.addEventListener("input", () => syncSend(card));
      syncSend(card);
    }
  });

  /* 模型切换 */
  qsa("[data-model]").forEach((button) => {
    button.addEventListener("click", () => {
      const card = button.closest(".composer-card");
      const name = button.dataset.model;
      if (!card) {
        toast(`静态示例：${name} 需要在会话的输入区里选择`);
        return;
      }
      const label = card.querySelector("[data-role='model-label']");
      if (label) label.textContent = name;
      qsa("[data-model]", card).forEach((item) => item.classList.remove("selected"));
      button.classList.add("selected");
      closeMenus();
      toast(`模型已切换为 ${name}（静态演示，不会改动真实配置）`);
    });
  });

  /* 沙箱与审批切换 */
  qsa("[data-permission]").forEach((button) => {
    button.addEventListener("click", () => {
      if (button.getAttribute("aria-disabled") === "true") {
        toast(button.dataset.reason || "该权限当前不可用");
        return;
      }
      const card = button.closest(".composer-card");
      const label = button.dataset.label;
      if (card) {
        const chipLabel = card.querySelector("[data-role='permission-label']");
        if (chipLabel) chipLabel.textContent = label;
        qsa("[data-permission]", card).forEach((item) => item.classList.remove("selected"));
        closeMenus();
      } else if (button.classList.contains("segment")) {
        qsa(".segment", button.parentElement).forEach((item) => item.classList.remove("active"));
        button.classList.add("active");
      }
      button.classList.add("selected");
      toast(`权限已切换为「${label}」（静态演示，不会改动真实会话）`);
    });
  });

  /* 附件增删 */
  const demoFiles = ["README.md", "config/app.ts", "src/main.ts", "docs/notes.md"];
  let fileIndex = 0;
  function addAttachment(card) {
    if (!card) return;
    const input = card.querySelector("[data-testid='composer-input']");
    let row = card.querySelector("[data-testid='composer-attachments']");
    if (!row) {
      row = document.createElement("div");
      row.className = "attach-row";
      row.setAttribute("data-testid", "composer-attachments");
      card.insertBefore(row, card.firstElementChild);
    }
    const name = demoFiles[fileIndex % demoFiles.length];
    fileIndex += 1;
    const chip = document.createElement("span");
    chip.className = "attach";
    chip.innerHTML =
      '<span class="icon" style="width:13px;height:13px"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8l-5-5Z"/><path d="M14 3v5h5"/></svg></span>' +
      `<span>${name}</span>` +
      '<button class="attach-x" type="button" aria-label="移除附件"><svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="m6 6 12 12M18 6 6 18"/></svg></button>';
    chip.querySelector(".attach-x").addEventListener("click", () => {
      chip.remove();
      if (row.children.length === 0) row.remove();
      syncSend(card);
    });
    row.appendChild(chip);
    syncSend(card);
    toast(`已添加附件 ${name}（静态演示，仅展示 chip）`);
  }

  qsa("[data-action='attach']").forEach((button) => {
    button.addEventListener("click", () => {
      const card = button.closest(".composer-card");
      addAttachment(card);
      closeMenus();
    });
  });

  /* 更多菜单里的演示动作 */
  qsa("[data-action='clear']").forEach((button) => {
    button.addEventListener("click", () => {
      const card = button.closest(".composer-card");
      const input = card ? card.querySelector("[data-testid='composer-input']") : null;
      if (input) {
        input.value = "";
        input.focus();
        syncSend(card);
      }
      closeMenus();
      toast("草稿已清空（静态演示）");
    });
  });

  qsa("[data-action='toast']").forEach((button) => {
    button.addEventListener("click", () => {
      closeMenus();
      toast(button.dataset.message || "静态演示：该操作不会真的执行");
    });
  });

  /* 发送：追加一个展开的新轮次，明确说明不会调用模型 */
  qsa("[data-testid='composer-send']").forEach((send) => {
    send.addEventListener("click", () => {
      const card = send.closest(".composer-card");
      const input = card ? card.querySelector("[data-testid='composer-input']") : null;
      const text = input ? input.value.trim() : "";
      if (!text) return;
      const messages = qs("#messages");
      if (messages) {
        const mark = messages.querySelector(".turn-mark")?.innerHTML || "";
        const row = document.createElement("section");
        row.className = "turn is-latest is-open";
        row.dataset.state = "running";
        row.innerHTML = `<div class="step is-standalone" data-kind="user">
          <span class="step-icon user"><span class="icon" style="width:16px;height:16px"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><circle cx="12" cy="8" r="3.2"/><path d="M5.5 20a6.5 6.5 0 0 1 13 0"/></svg></span></span>
          <div class="step-main"><div class="step-head"><span class="step-title">你</span><span class="step-meta">· 刚刚</span></div>
          <div class="step-user-stack"><div class="step-user"></div></div></div>
        </div><div class="turn-head">
          <span class="turn-label"><span class="turn-mark">${mark}</span>
          <button class="turn-title" type="button" data-turn-toggle aria-expanded="true">新消息</button></span>
          <span class="turn-phase running">进行中</span>
          <span class="turn-chev"><span class="icon" style="width:12px;height:12px"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="m6 9 6 6 6-6"/></svg></span></span>
        </div><div class="turn-body"><div class="step" data-kind="reasoning">
          <span class="step-icon reasoning"><span class="icon" style="width:16px;height:16px"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M12 5.2a2.7 2.7 0 0 0-5 1.4 2.6 2.6 0 0 0-2.2 4.1 3 3 0 0 0 .3 5.5 2.9 2.9 0 0 0 2.9 3.5c1.5 0 2.8-.8 3.5-2"/><path d="M12 5.2v14.4"/></svg></span></span>
          <div class="step-main"><div class="step-head"><span class="step-title">思考</span><span class="step-meta">· 刚刚</span></div>
          <div class="step-text muted">等待模型响应（静态演示，不会真实调用）。</div></div>
        </div></div>`;
        row.querySelector(".step-user").textContent = text;
        messages.querySelectorAll(".turn.is-latest").forEach((t) => t.classList.remove("is-latest"));
        messages.appendChild(row);
        const canvas = qs(".canvas");
        if (canvas) canvas.scrollTop = canvas.scrollHeight;
      }
      input.value = "";
      syncSend(card);
      toast("静态演示：消息未发送，也不会调用模型");
    });
  });

  /* 消息 hover 操作 */
  qsa("[data-action='copy']").forEach((button) => {
    button.addEventListener("click", async () => {
      const content = button.closest(".step")?.querySelector(".step-copy");
      const text = content ? content.innerText : "";
      try {
        await navigator.clipboard.writeText(text);
        toast("已复制这条消息");
      } catch {
        toast("静态演示：当前环境不允许写剪贴板");
      }
    });
  });

  qsa("[data-action='retry']").forEach((button) => {
    button.addEventListener("click", () => {
      const isUser = button.closest(".step")?.dataset.kind === "user";
      toast(isUser ? "重新发送（静态演示）" : "重试本轮（静态演示）");
    });
  });

  /* 单条消息折叠：用户消息默认按长度折叠，点标题行尾的箭头展开 */
  qsa("[data-msg-fold]").forEach((button) => {
    button.addEventListener("click", (event) => {
      event.stopPropagation();
      const stepEl = button.closest(".step");
      if (!stepEl) return;
      const folded = stepEl.classList.toggle("is-folded");
      button.setAttribute("aria-expanded", String(!folded));
      button.setAttribute("aria-label", folded ? "展开这条消息" : "收起这条消息");
      button.title = folded ? "展开" : "收起";
      const label = button.querySelector(".fold-label");
      if (label) label.textContent = folded ? "展开" : "收起";
    });
  });

  /* ---------------------------------------------------------------- 工具行展开 */
  document.addEventListener("click", (event) => {
    const head = event.target.closest(".tool-head");
    if (!head) return;
    const tool = head.closest(".tool");
    if (!tool) return;
    tool.classList.toggle("is-open");
    head.setAttribute("aria-expanded", String(tool.classList.contains("is-open")));
  });

  /* ---------------------------------------------------------------- 审批 */
  const approval = qs("[data-testid='approval-bar']");
  if (approval) {
    const timerEl = approval.querySelector("[data-testid='approval-timer']");
    let remaining = Number(approval.dataset.countdown || "0");
    let timer = null;
    if (remaining > 0) {
      timer = setInterval(() => {
        remaining -= 1;
        if (remaining <= 0) {
          clearInterval(timer);
          if (timerEl) timerEl.textContent = "等待超时确认…";
          return;
        }
        if (timerEl) timerEl.textContent = `剩余 ${remaining}s`;
      }, 1000);
    }

    function setSessionStatus(tone, text) {
      const chip = qs("[data-role='session-status']");
      if (!chip) return;
      chip.className = `status ${tone}`;
      chip.innerHTML = `<span class="dot"></span>${text}`;
    }

    function enableComposer() {
      const card = qs("[data-testid='composer-card']");
      if (!card) return;
      const input = card.querySelector("[data-testid='composer-input']");
      if (input) {
        input.disabled = false;
        input.placeholder = "输入消息，Enter 发送，Shift + Enter 换行，/ 唤起命令";
        input.focus();
      }
      syncSend(card);
    }

    function addResultTool(decision) {
      const live = qs("[data-testid='live-latest']");
      if (!live) return;
      const approved = decision === "approve";
      live.dataset.state = approved ? "idle" : "failed";
      const dot = live.querySelector(".live-dot, .spin");
      if (dot) {
        const next = document.createElement("span");
        next.className = approved ? "live-dot idle" : "live-dot failed";
        dot.replaceWith(next);
      }
      const text = live.querySelector(".live-text");
      if (text) text.textContent = approved ? "已批准 · README.md 写入完成（静态演示）" : "已拒绝 · README.md 未写入（静态演示）";
      const time = live.querySelector(".live-time");
      if (time) time.textContent = "刚刚";
    }

    function resolve(decision) {
      if (approval.dataset.state) return;
      if (timer) clearInterval(timer);
      const approved = decision === "approve";
      approval.dataset.state = approved ? "approved" : "denied";
      approval.innerHTML = `<div class="approval-result">
        <span class="icon" style="width:18px;height:18px;color:${approved ? "var(--success)" : "var(--error)"}">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${
            approved ? '<path d="m5 12 4.5 4.5L19 7"/>' : '<path d="m6 6 12 12M18 6 6 18"/>'
          }</svg>
        </span>
        <div><strong>${approved ? "已批准" : "已拒绝"}</strong> · ${
          approved ? "该工具调用已恢复执行" : "该工具调用不会执行"
        }（静态演示）</div>
      </div>`;
      setSessionStatus(approved ? "running" : "idle", approved ? "运行中" : "空闲");
      addResultTool(decision);
      enableComposer();
      toast(approved ? "已批准（静态演示）：不会真的写入文件" : "已拒绝（静态演示）：工具不会执行");
      setTimeout(() => {
        approval.classList.add("is-leaving");
        setTimeout(() => approval.remove(), 260);
      }, 900);
    }

    approval.querySelectorAll("[data-approval]").forEach((button) => {
      button.addEventListener("click", () => resolve(button.dataset.approval));
    });
  }

  /* ---------------------------------------------------------------- 场景切换 */
  qsa("[data-scene-switch]").forEach((select) => {
    select.addEventListener("change", () => {
      if (select.value) window.location.href = select.value;
    });
  });

  /* ---------------------------------------------------------------- 设置浮窗 */
  qsa("[data-tab]").forEach((tab) => {
    tab.addEventListener("click", () => {
      const modal = tab.closest(".modal");
      if (!modal) return;
      qsa("[data-tab]", modal).forEach((item) => {
        item.classList.toggle("active", item === tab);
        item.setAttribute("aria-selected", String(item === tab));
      });
      qsa("[data-panel]", modal).forEach((panel) => {
        panel.hidden = panel.dataset.panel !== tab.dataset.tab;
      });
    });
  });

  qsa("[data-close-modal]").forEach((button) => {
    button.addEventListener("click", () => {
      const overlay = button.closest(".overlay");
      if (overlay) overlay.remove();
    });
  });

  qsa("[data-save-settings]").forEach((button) => {
    button.addEventListener("click", () => {
      const overlay = button.closest(".overlay");
      toast("设置已保存（静态演示，不会写入磁盘）");
      if (overlay) overlay.remove();
    });
  });

  /* ---------------------------------------------------------------- 首次启动 */
  qsa("[data-preset]").forEach((button) => {
    button.addEventListener("click", () => {
      qsa("[data-preset]").forEach((item) => item.classList.remove("selected"));
      button.classList.add("selected");
      const name = button.dataset.preset;
      if (name) toast(`已选择 ${name}（静态演示）`);
    });
  });

  qsa("[data-toggle-token]").forEach((button) => {
    button.addEventListener("click", () => {
      const input = button.parentElement?.querySelector("input");
      if (!input) return;
      input.type = input.type === "password" ? "text" : "password";
      button.setAttribute("aria-label", input.type === "password" ? "显示令牌" : "隐藏令牌");
    });
  });

  /* ---------------------------------------------------------------- 连接错误 */
  qsa("[data-action='reconnect']").forEach((button) => {
    button.addEventListener("click", () => {
      if (button.disabled) return;
      button.disabled = true;
      const original = button.textContent;
      button.textContent = "正在重新连接…";
      setTimeout(() => {
        const row = qs("[data-role='model-health']");
        if (row) {
          row.className = "chip-soft success";
          row.textContent = "已恢复";
        }
        button.disabled = false;
        button.textContent = original;
        const card = qs("[data-testid='composer-card']");
        if (card) {
          const input = card.querySelector("[data-testid='composer-input']");
          if (input) {
            input.disabled = false;
            input.placeholder = "输入消息，Enter 发送，Shift + Enter 换行，/ 唤起命令";
          }
          syncSend(card);
        }
        toast("连接已恢复（静态演示）");
      }, 1200);
    });
  });

  /* ---------------------------------------------------------------- 上下文与用量 */
  qsa("[data-action='compact']").forEach((button) => {
    button.addEventListener("click", () => {
      button.textContent = "已整理";
      button.disabled = true;
      const banner = qs("[data-testid='context-banner']");
      if (banner) {
        const text = banner.querySelector(".grow");
        if (text) text.textContent = "上下文已整理，保留任务目标与关键结论。";
      }
      const pct = 31;
      const circumference = 2 * Math.PI * 5.5;
      const ring = qs("[data-role='context-ring']");
      if (ring) ring.setAttribute("stroke-dashoffset", (circumference * (1 - pct / 100)).toFixed(2));
      const usage = qs("[data-role='context-usage']");
      if (usage) usage.textContent = `${pct}%`;
      toast("上下文已整理（静态演示）");
    });
  });

  qsa("[data-action='summary']").forEach((button) => {
    button.addEventListener("click", () => toast("摘要面板在静态原型中不展开（演示）"));
  });

  /* ---------------------------------------------------------------- 会话列表 */
  qsa("[data-session-toast]").forEach((row) => {
    row.addEventListener("click", (event) => {
      if (event.target.closest("[data-menu]")) return;
      toast(`打开会话「${row.dataset.sessionToast}」（静态演示）`);
    });
  });

  qsa(".side-row[data-href]").forEach((row) => {
    const open = (event) => {
      if (event.target.closest(".row-menu")) return;
      if (event.target.closest(".row-action")) return;
      if (event.target.closest(".row-popover")) return;
      window.location.href = row.dataset.href;
    };
    row.addEventListener("click", open);
    row.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        open(event);
      }
    });
  });

  /* ---------------------------------------------------------------- 轮次折叠：只有标题文字可点 */
  document.addEventListener("click", (event) => {
    const title = event.target.closest("[data-turn-toggle]");
    if (!title) return;
    const item = title.closest(".turn");
    if (!item) return;
    item.classList.toggle("is-open");
    title.setAttribute("aria-expanded", String(item.classList.contains("is-open")));
  });

  /* ---------------------------------------------------------------- 分组视图：分组 / 平铺 */
  const groupView = qs("[data-group-view]");
  if (groupView) {
    groupView.addEventListener("click", () => {
      const list = qs(".session-groups");
      if (!list) return;
      const flat = list.classList.toggle("is-flat");
      groupView.setAttribute("aria-pressed", String(flat));
      toast(flat ? "分组视图：平铺显示（静态演示）" : "分组视图：按分组显示（静态演示）");
    });
  }

  /* ---------------------------------------------------------------- 侧栏：行菜单 / 建立分组 / 分组 */
  qsa("[data-row-menu]").forEach((button) => {
    button.addEventListener("click", (event) => {
      event.stopPropagation();
      const pop = button.closest(".side-row")?.querySelector(".row-popover");
      if (!pop) return;
      const willOpen = pop.hidden;
      closeRowMenus();
      pop.hidden = !willOpen;
    });
  });

  qsa("[data-copy-session]").forEach((button) => {
    button.addEventListener("click", async (event) => {
      event.stopPropagation();
      try {
        await navigator.clipboard.writeText(button.dataset.copySession);
        toast("会话 ID 已复制到剪贴板");
      } catch {
        toast("已复制会话 ID（静态演示）");
      }
      closeRowMenus();
    });
  });

  function makeGroup(title, count = 0) {
    const source = qs(".session-group");
    if (!source) return null;
    const group = source.cloneNode(true);
    group.classList.remove("is-demo-hover", "is-collapsed");
    group.dataset.group = `g-${Date.now()}`;
    const name = group.querySelector(".group-name");
    if (name) name.textContent = title;
    const badge = group.querySelector(".group-count");
    if (badge) badge.textContent = String(count);
    const body = group.querySelector(".group-body");
    if (body) body.innerHTML = '<div class="group-empty">拖动会话到这里</div>';
    qs(".session-groups")?.prepend(group);
    return group;
  }

  qsa("[data-group-create]").forEach((button) => {
    button.addEventListener("click", (event) => {
      event.stopPropagation();
      const row = button.closest(".side-row");
      if (!row) return;
      const name = row.querySelector(".s-name")?.textContent?.trim() || "会话";
      const group = makeGroup(`${name} 分组`, 1);
      const body = group?.querySelector(".group-body");
      if (body) {
        body.innerHTML = "";
        body.appendChild(row);
      }
      closeRowMenus();
      toast(`已建立分组「${name} 分组」（静态演示）`);
    });
  });

  document.addEventListener("click", (event) => {
    const toggle = event.target.closest("[data-group-toggle]");
    if (toggle) {
      const group = toggle.closest(".session-group");
      if (!group) return;
      group.classList.toggle("is-collapsed");
      toggle.setAttribute("aria-expanded", String(!group.classList.contains("is-collapsed")));
      return;
    }
    const groupMenu = event.target.closest("[data-group-menu]");
    if (groupMenu) {
      event.stopPropagation();
      toast("分组菜单：重命名 / 新建会话 / 解散分组（静态演示）");
      return;
    }
    if (event.target.closest("[data-new-group]")) {
      makeGroup("新建分组", 0);
      toast("已新建分组，把会话拖进来即可（静态演示）");
    }
  });

  /* ---------------------------------------------------------------- 新建会话浮窗 */
  function openNewSession(groupTitle) {
    const overlay = qs("[data-new-session-dialog]");
    if (!overlay) return;
    overlay.hidden = false;
    const select = overlay.querySelector("[data-new-session-group]");
    if (select && groupTitle) {
      const option = Array.from(select.options).find((item) => item.textContent === groupTitle);
      if (option) select.value = option.textContent;
    }
    setTimeout(() => overlay.querySelector("#new-session-title-input")?.focus(), 40);
  }

  document.addEventListener("click", (event) => {
    const trigger = event.target.closest("[data-new-session], [data-new-session-custom]");
    if (!trigger) return;
    event.preventDefault();
    event.stopPropagation();
    openNewSession(trigger.dataset.groupTitle || "");
  });

  qsa("[data-close-new-session]").forEach((button) => {
    button.addEventListener("click", () => {
      const overlay = button.closest("[data-new-session-dialog]");
      if (overlay) overlay.hidden = true;
    });
  });

  qsa("[data-new-session-dialog]").forEach((overlay) => {
    overlay.addEventListener("click", (event) => {
      if (event.target === overlay) overlay.hidden = true;
    });
  });

  qsa("[data-preset-choice]").forEach((button) => {
    button.addEventListener("click", () => {
      if (button.getAttribute("aria-disabled") === "true") {
        toast(button.dataset.reason || "该预设当前不可用");
        return;
      }
      qsa("[data-preset-choice]", button.parentElement).forEach((item) => item.classList.remove("active"));
      button.classList.add("active");
    });
  });

  qsa("[data-create-session]").forEach((button) => {
    button.addEventListener("click", () => {
      const overlay = qs("[data-new-session-dialog]");
      if (overlay) overlay.hidden = true;
      toast("已创建会话（静态演示，不会写入磁盘）");
    });
  });

  /* ---------------------------------------------------------------- 侧栏 profile 菜单 */
  const profileButton = qs("[data-profile-menu]");
  if (profileButton) {
    profileButton.addEventListener("click", (event) => {
      event.stopPropagation();
      const pop = qs(".profile-popover");
      if (!pop) return;
      const willOpen = pop.hidden;
      closeProfileMenu();
      if (willOpen) {
        pop.hidden = false;
        profileButton.setAttribute("aria-expanded", "true");
      }
    });
  }

  if (location.hash) {
    const key = location.hash.slice(1);
    const tab = qs(`[data-tab="${key}"]`);
    if (tab) tab.click();
  }
})();
