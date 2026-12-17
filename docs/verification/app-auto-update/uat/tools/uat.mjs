// UAT 场次驱动：按场景名操作真实桌面壳（Electron + 本地 feed），输出 JSON 结论与截图。
import { connect, waitFor, waitShell, openAbout, status, version, updateButtons } from './lib.mjs'

const scenario = process.argv[2]
const shots = '/tmp/uat/shots'
const startedAt = Date.now()
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const out = { scenario, steps: [], evidence: {} }
const step = (name, detail) => out.steps.push({ t: Date.now() - startedAt, name, detail })

const cdp = await connect()
const shell = await waitShell(cdp)
step('壳就绪', shell)

try {
  if (scenario === 'u1') {
    // 自动检查在窗口打开后延迟 10 秒；这里等 13 秒，观察是否有弹窗/自动下载。
    await sleep(13_000)
    out.evidence.aboutDialogAutoOpened = await cdp.exists('[data-testid="about-dialog"]')
    out.evidence.dialogs = await cdp.evaluate(`document.querySelectorAll('[role="dialog"]').length`)
    step('等待 13s 后检查弹窗', out.evidence)

    await openAbout(cdp)
    out.evidence.status = await status(cdp)
    out.evidence.version = await version(cdp)
    out.evidence.testids = await updateButtons(cdp)
    out.evidence.progressShown = await cdp.exists('[data-testid="updater-progress"]')
    out.evidence.checkDisabled = await cdp.disabled('[data-testid="updater-check"]')
    await cdp.shot(`${shots}/u1-available.png`)
    step('关于弹窗读取', out.evidence)
  }

  if (scenario === 'u2') {
    await openAbout(cdp)
    await cdp.click('[data-testid="updater-check"]')
    // feed 被延时 3s，紧接着采样「检查中」的状态。
    await sleep(400)
    out.evidence.duringCheck = {
      status: await status(cdp),
      checkDisabled: await cdp.disabled('[data-testid="updater-check"]'),
      progressShown: await cdp.exists('[data-testid="updater-progress"]'),
      installButton: await cdp.exists('[data-testid="updater-install"]'),
    }
    await cdp.shot(`${shots}/u2-checking.png`)
    step('检查中采样', out.evidence.duringCheck)

    await waitFor(cdp, async () => (await status(cdp))?.includes('已是最新版本'), {
      timeoutMs: 20_000,
      label: '已是最新版本',
    })
    out.evidence.after = {
      status: await status(cdp),
      checkDisabled: await cdp.disabled('[data-testid="updater-check"]'),
      progressShown: await cdp.exists('[data-testid="updater-progress"]'),
    }
    await cdp.shot(`${shots}/u2-up-to-date.png`)
    step('检查完成', out.evidence.after)
  }

  if (scenario === 'u3') {
    await openAbout(cdp)
    await cdp.click('[data-testid="updater-check"]')
    await waitFor(cdp, async () => (await status(cdp))?.includes('检查更新失败'), {
      timeoutMs: 30_000,
      label: '检查失败文案',
    })
    out.evidence.error = {
      status: await status(cdp),
      checkDisabled: await cdp.disabled('[data-testid="updater-check"]'),
      installButton: await cdp.exists('[data-testid="updater-install"]'),
    }
    await cdp.shot(`${shots}/u3-network-error.png`)
    // 其它功能仍可用：关掉关于弹窗后侧栏/输入区还在。
    await cdp.click('[data-testid="dialog-close"]')
    await sleep(300)
    out.evidence.afterClose = {
      profileMenu: await cdp.exists('[data-testid="profile-menu"]'),
      aboutDialog: await cdp.exists('[data-testid="about-dialog"]'),
    }
    // 可重试：再点一次检查，仍应进入检查并回到失败（而不是卡死）。
    await openAbout(cdp)
    await cdp.click('[data-testid="updater-check"]')
    await sleep(300)
    out.evidence.retryStatus = await status(cdp)
    await waitFor(cdp, async () => (await status(cdp))?.includes('检查更新失败'), {
      timeoutMs: 30_000,
      label: '重试后仍给失败文案',
    })
    out.evidence.retryAfter = await status(cdp)
    step('失败与重试', out.evidence)
  }

  if (scenario === 'u4') {
    await openAbout(cdp)
    await cdp.click('[data-testid="updater-check"]')
    await waitFor(cdp, async () => (await status(cdp))?.includes('发现新版本'), {
      timeoutMs: 30_000,
      label: '发现新版本',
    })
    out.evidence.available = {
      status: await status(cdp),
      testids: await updateButtons(cdp),
      progressShown: await cdp.exists('[data-testid="updater-progress"]'),
    }
    await cdp.shot(`${shots}/u4-available.png`)
    step('确认下载前状态', out.evidence.available)

    // 页面侧每 50ms 采样一次，避免 CDP 往返错过进度。
    await cdp.evaluate(`(() => {
      window.__uat = []
      const tick = () => {
        const s = document.querySelector('[data-testid="updater-status"]')?.textContent ?? null
        const p = document.querySelector('[data-testid="updater-progress"]')?.value ?? null
        window.__uat.push({ t: Date.now(), s, p })
      }
      window.__uatTimer = setInterval(tick, 50)
      tick()
    })()`)
    await cdp.click('[data-testid="updater-download-update"]')
    await sleep(700)
    await cdp.shot(`${shots}/u4-downloading.png`)
    await waitFor(cdp, () => cdp.exists('[data-testid="updater-install"]'), {
      timeoutMs: 180_000,
      intervalMs: 300,
      label: '下载完成出现重启按钮',
    })
    const samples = await cdp.evaluate(`(() => { clearInterval(window.__uatTimer); return window.__uat })()`)
    const percents = samples
      .map((sample) => (sample.s ? /正在下载 (\d+)%/.exec(sample.s) : null))
      .filter(Boolean)
      .map((m) => Number(m[1]))
    out.evidence.progressSamples = {
      count: samples.length,
      percentCount: percents.length,
      first: percents.slice(0, 3),
      last: percents.slice(-3),
      monotonic: percents.every((v, i) => i === 0 || v >= percents[i - 1]),
      distinct: [...new Set(percents)],
    }
    out.evidence.downloaded = {
      status: await status(cdp),
      installLabel: await cdp.text('[data-testid="updater-install"]'),
      testids: await updateButtons(cdp),
    }
    await cdp.shot(`${shots}/u4-downloaded.png`)
    step('下载进度与完成', { progress: out.evidence.progressSamples, downloaded: out.evidence.downloaded })
  }

  if (scenario === 'u6') {
    await openAbout(cdp)
    out.evidence.about = {
      version: await version(cdp),
      status: await status(cdp),
      testids: await updateButtons(cdp),
    }
    await cdp.shot(`${shots}/u6-updated.png`)
    step('更新后关于弹窗', out.evidence.about)
  }

  if (scenario === 'u7' || scenario === 'u7b') {
    await openAbout(cdp)
    out.evidence.unsupported = {
      status: await status(cdp),
      checkDisabled: await cdp.disabled('[data-testid="updater-check"]'),
      manualDownloadLink: await cdp.exists('[data-testid="updater-manual-download"]'),
      testids: await updateButtons(cdp),
    }
    // 不支持形态点「检查更新」不应发请求（按钮禁用；强制触发一次 click 也不行）。
    await cdp.evaluate(`document.querySelector('[data-testid="updater-check"]')?.click()`)
    await sleep(800)
    out.evidence.afterForcedClick = await status(cdp)
    await cdp.shot(`${shots}/${scenario}-unsupported.png`)
    step('不支持形态', out.evidence)
  }

  out.ok = true
} catch (error) {
  out.ok = false
  out.error = String(error && error.stack ? error.stack : error)
  try {
    await cdp.shot(`${shots}/${scenario}-failure.png`)
  } catch {
    // 截图失败就算了
  }
}

cdp.close()
console.log(JSON.stringify(out, null, 2))
process.exit(out.ok ? 0 : 1)
