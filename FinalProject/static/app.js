// 駕駛專注度監測：儀表板前端
const $ = (id) => document.getElementById(id);
const socket = io({ transports: ["websocket", "polling"] });

// ---------------------------------------------------------------- 音訊
let ctx = null, master = null, beepTimer = null, siren = null, soundMode = 0;

function unlockAudio() {
  if (!ctx) {
    ctx = new AudioContext();               // 使用者點擊後才能發聲
    master = ctx.createGain();
    master.gain.value = +$("volume").value;
    master.connect(ctx.destination);
  }
  ctx.resume();
}
$("volume").oninput = (e) => { if (master) master.gain.value = +e.target.value; };

function beep(freq = 880, ms = 150, type = "sine") {
  if (!ctx) return;
  const o = ctx.createOscillator(), g = ctx.createGain();
  o.type = type; o.frequency.value = freq;
  g.gain.setValueAtTime(0.0001, ctx.currentTime);
  g.gain.exponentialRampToValueAtTime(1, ctx.currentTime + 0.01);
  g.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + ms / 1000);
  o.connect(g).connect(master); o.start(); o.stop(ctx.currentTime + ms / 1000 + 0.02);
}

function setSound(level) {
  if (level === soundMode) return;
  if (beepTimer) { clearInterval(beepTimer); beepTimer = null; }
  if (siren) { siren.stop(); siren = null; }
  soundMode = level;
  if (!ctx) return;
  if (level === 1) beep(660, 250);                                   // 短提示音一次
  if (level === 2) { beep(880, 150); beepTimer = setInterval(() => beep(880, 150), 400); } // 間歇嗶聲
  if (level === 3 || level === 9) {                                   // 持續警報音（9 = 斷線）
    siren = ctx.createOscillator(); siren.type = "square";
    const lfo = ctx.createOscillator(), lg = ctx.createGain();
    lfo.frequency.value = 3; lg.gain.value = 220;
    siren.frequency.value = 880; lfo.connect(lg).connect(siren.frequency);
    const g = ctx.createGain(); g.gain.value = 0.35;
    siren.connect(g).connect(master); lfo.start(); siren.start();
    const s = siren; s.onended = () => lfo.stop();
  }
}

$("start").onclick = () => {
  unlockAudio(); beep(660, 120);
  $("start").textContent = "● 監測中"; $("start").classList.add("active");
};
$("calib").onclick = () => socket.emit("calibrate");

// ---------------------------------------------------------------- 連線
let lastStatus = 0;
socket.on("connect", () => {
  document.body.classList.remove("disconnected");
  $("conn").textContent = "已連線"; $("conn").className = "pill on";
});
socket.on("disconnect", () => {
  document.body.classList.add("disconnected");
  $("conn").textContent = "連線中斷"; $("conn").className = "pill off";
  setSound(9);
});
setInterval(() => {                       // 超過 2 秒沒有資料也視為異常
  const stale = socket.connected && lastStatus && Date.now() - lastStatus > 2000;
  document.body.classList.toggle("disconnected", !socket.connected || !!stale);
  if (socket.connected && !stale && soundMode === 9) setSound(0);
}, 500);
setInterval(() => {
  const t = performance.now();
  socket.emit("ping_rtt", t, () => { $("rtt").textContent = (performance.now() - t).toFixed(0); });
}, 2000);

// ---------------------------------------------------------------- 曲線
const chart = $("chart"), cx = chart.getContext("2d");
const WINDOW_S = 20, series = [];
function drawChart() {
  const dpr = window.devicePixelRatio || 1, W = chart.clientWidth, H = 180;
  if (chart.width !== W * dpr) { chart.width = W * dpr; chart.height = H * dpr; }
  cx.setTransform(dpr, 0, 0, dpr, 0, 0);
  cx.clearRect(0, 0, W, H);
  if (!series.length) return;
  const tNow = series[series.length - 1].t, yMax = 0.45, pad = 28;
  const x = (t) => pad + (W - pad) * (1 - (tNow - t) / WINDOW_S);
  const y = (v) => H - 6 - (H - 12) * Math.min(v, yMax) / yMax;
  cx.strokeStyle = "#26313d"; cx.fillStyle = "#8b98a5"; cx.font = "11px sans-serif"; cx.lineWidth = 1;
  for (const v of [0.1, 0.2, 0.3, 0.4]) {
    cx.beginPath(); cx.moveTo(pad, y(v)); cx.lineTo(W, y(v)); cx.stroke(); cx.fillText(v.toFixed(1), 2, y(v) + 4);
  }
  // 閉眼區段底色
  cx.fillStyle = "rgba(248,81,73,.15)";
  for (let i = 1; i < series.length; i++) if (series[i].closed) cx.fillRect(x(series[i - 1].t), 0, x(series[i].t) - x(series[i - 1].t) + 1, H);
  // 門檻
  cx.strokeStyle = "#f85149"; cx.setLineDash([6, 4]); cx.beginPath();
  series.forEach((p, i) => (i ? cx.lineTo : cx.moveTo).call(cx, x(p.t), y(p.thr))); cx.stroke(); cx.setLineDash([]);
  // EAR
  cx.strokeStyle = "#58a6ff"; cx.lineWidth = 2; cx.beginPath(); let pen = false;
  for (const p of series) {
    if (p.ear == null) { pen = false; continue; }
    pen ? cx.lineTo(x(p.t), y(p.ear)) : cx.moveTo(x(p.t), y(p.ear)); pen = true;
  }
  cx.stroke();
}
let drawQueued = false;

// ---------------------------------------------------------------- 狀態
const fmt = (v, d = 3) => (v == null ? "–" : v.toFixed(d));
socket.on("status", (s) => {
  lastStatus = Date.now();
  document.body.dataset.level = s.level;
  $("level-name").textContent = s.calibrating ? "校正中" : s.level_name;
  $("reason").innerHTML = s.reason || (s.face ? "&nbsp;" : "未偵測到臉部");
  $("danger-reason").textContent = s.reason;
  $("banner-reason").textContent = s.level === 1 ? `（${s.reason}）` : "";
  $("closed-s").textContent = (s.face ? s.closed_s : s.face_lost_s).toFixed(1);
  $("closed-big").lastChild.textContent = s.face ? " 秒閉眼" : " 秒未偵測到臉";
  $("ear").textContent = fmt(s.ear); $("thr").textContent = fmt(s.threshold);
  $("mar").textContent = fmt(s.mar, 2);
  $("perclos").textContent = s.perclos == null ? "累積中" : (s.perclos * 100).toFixed(1) + "%";
  $("blinks").textContent = s.blinks; $("yawns").textContent = s.yawns_total;
  $("yawns-recent").textContent = s.yawns_recent;
  $("fps").textContent = s.fps.toFixed(0); $("proc").textContent = s.proc_ms.toFixed(0);
  $("clahe").hidden = !s.clahe;
  $("calib-bar").hidden = !s.calibrating;
  $("calib-fill").style.width = (s.calib_progress * 100) + "%";
  if (soundMode !== 9) setSound(s.level);

  series.push({ t: s.t, ear: s.ear, thr: s.threshold, closed: s.closed });
  while (series.length && s.t - series[0].t > WINDOW_S) series.shift();
  if (!drawQueued) { drawQueued = true; requestAnimationFrame(() => { drawQueued = false; drawChart(); }); }
});

// ---------------------------------------------------------------- 事件與紀錄
const latencies = [];
function addLog(time, level, dur, reason) {
  const tr = document.createElement("tr");
  tr.innerHTML = `<td>${time}</td><td><span class="lv${level}">${["", "注意", "警告", "危險"][level]}</span></td><td>${dur}</td><td>${reason}</td>`;
  $("log").tBodies[0].prepend(tr);
}
const clock = (wall) => new Date(wall * 1000).toLocaleTimeString("zh-TW", { hour12: false });

socket.on("event", (e) => {
  if (e.type === "alert_start" || e.type === "alert_escalate") {
    // 畫面更新後回傳 ack，量測延遲
    requestAnimationFrame(() => socket.emit("ack", { id: e.id }));
  } else if (e.type === "alert_end") {
    const dur = e.max_lost > e.max_closed ? `無臉 ${e.max_lost.toFixed(1)} s` : `閉眼 ${e.max_closed.toFixed(1)} s`;
    addLog(clock(e.wall), e.peak, dur, e.peak === 3 ? "第三級危險" : "第二級警告");
  } else if (e.type === "attention") {
    addLog(clock(e.wall), 1, "–", e.reason);
  } else if (e.type === "latency") {
    latencies.push(e.alert_latency_ms);
    const avg = latencies.reduce((a, b) => a + b, 0) / latencies.length;
    $("latency").textContent = `最近 ${e.alert_latency_ms.toFixed(0)} ms ・ 平均 ${avg.toFixed(0)} ms ・ 最大 ${Math.max(...latencies).toFixed(0)} ms（n=${latencies.length}）`;
  } else if (e.type === "calibrated") {
    addLog(clock(e.wall), 0, "–", `校正完成 EAR_open=${e.ear_open.toFixed(3)} 門檻=${e.threshold.toFixed(3)}`);
  } else if (e.type === "source_ended") {
    $("reason").textContent = "影像來源已結束";
  }
});

// ---------------------------------------------------------------- 測試模式（產生 ground truth）
// 閉眼時看不到螢幕，所以用語音 + 嗶聲提示。每個 trial 開始/結束都送 mark 給伺服器。
const PROTOCOL = [
  ...Array.from({ length: 5 }, (_, i) => ({ label: "blink", say: "眨眼", hold: 2, trial: i + 1 })),
  ...Array.from({ length: 5 }, (_, i) => ({ label: "close2", say: "閉眼", hold: 2.5, trial: i + 1, endBeep: true })),
  ...Array.from({ length: 3 }, (_, i) => ({ label: "yawn", say: "打哈欠", hold: 5, trial: i + 1 })),
  ...Array.from({ length: 2 }, (_, i) => ({ label: "close4", say: "閉眼", hold: 4, trial: i + 1, endBeep: true })),
  { label: "lookdown", say: "低頭", hold: 4, trial: 1, endBeep: true },
];
const sleep = (s) => new Promise((r) => setTimeout(r, s * 1000));
function say(text) {
  if (!("speechSynthesis" in window)) return;
  const u = new SpeechSynthesisUtterance(text); u.lang = "zh-TW"; u.rate = 1.1;
  speechSynthesis.speak(u);
}
let testing = false;
$("test").onclick = async () => {
  if (testing) { testing = false; return; }
  unlockAudio(); testing = true; $("test").textContent = "停止測試";
  $("prompt").hidden = false;
  const show = (a, b = "") => { $("prompt-text").textContent = a; $("prompt-sub").textContent = b; };
  show("準備開始", "請正視鏡頭"); say("測試開始，請正視鏡頭"); await sleep(4);
  for (const [n, step] of PROTOCOL.entries()) {
    if (!testing) break;
    show(step.say, `${n + 1}/${PROTOCOL.length}`); say(step.say);
    await sleep(0.6);                                   // 語音反應時間
    socket.emit("mark", { label: step.label, phase: "start", trial: step.trial });
    await sleep(step.hold);
    socket.emit("mark", { label: step.label, phase: "end", trial: step.trial });
    if (step.endBeep) { beep(1200, 120); await sleep(0.15); beep(1200, 120); say("睜眼"); }
    show("休息", "正視鏡頭、自然眨眼"); await sleep(step.label.startsWith("close") || step.label === "lookdown" ? 4 : 3);
  }
  show(testing ? "測試完成" : "已停止", "執行 python evaluate.py 分析結果"); say("測試完成");
  testing = false; $("test").textContent = "測試模式";
  await sleep(3); $("prompt").hidden = true;
};

window.addEventListener("resize", drawChart);
