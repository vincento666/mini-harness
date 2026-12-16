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
      return;
    }
    if (!event.target.closest(".popover")) closeMenus();
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      closeMenus();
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

  /* 发送：把消息画到画布上，明确说明不会调用模型 */
  qsa("[data-testid='composer-send']").forEach((send) => {
    send.addEventListener("click", () => {
      const card = send.closest(".composer-card");
      const input = card ? card.querySelector("[data-testid='composer-input']") : null;
      const text = input ? input.value.trim() : "";
      if (!text) return;
      const messages = qs("#messages");
      if (messages) {
        const row = document.createElement("div");
        row.className = "msg user";
        row.innerHTML = '<div class="u-meta">你 · 刚刚</div><div class="bubble"></div>';
        row.querySelector(".bubble").textContent = text;
        messages.appendChild(row);
        const canvas = qs(".canvas");
        if (canvas) canvas.scrollTop = canvas.scrollHeight;
      }
      input.value = "";
      syncSend(card);
      toast("静态演示：消息未发送，也不会调用模型");
    });
  });

  /* 复制助手正文 */
  qsa("[data-action='copy']").forEach((button) => {
    button.addEventListener("click", async () => {
      const content = button.closest(".msg")?.querySelector(".msg-content");
      const text = content ? content.innerText : "";
      try {
        await navigator.clipboard.writeText(text);
        toast("已复制这条回复");
      } catch {
        toast("静态演示：当前环境不允许写剪贴板");
      }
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
      const template = qs(decision === "approve" ? "#tool-approved-template" : "#tool-denied-template");
      const messages = qs("#messages");
      if (template && messages) {
        messages.appendChild(template.content.cloneNode(true));
        const canvas = qs(".canvas");
        if (canvas) canvas.scrollTop = canvas.scrollHeight;
      }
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
        banner.querySelector("span").textContent = "上下文已整理，保留任务目标与关键结论。";
      }
      const fill = qs("[data-role='conversation-fill']");
      if (fill) fill.style.width = "22%";
      const usage = qs("[data-role='context-usage']");
      if (usage) {
        usage.textContent = "◷ 31%";
        usage.classList.remove("warn");
      }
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
})();
