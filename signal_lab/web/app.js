(() => {
  'use strict';

  const get = id => document.getElementById(id);
  const impact = get('impact');
  const scenario = get('scenario');
  const field = get('field');
  const signals = get('signals');
  const risk = get('risk');
  const time = get('time');
  const threshold = get('threshold');
  const play = get('play');
  const dataTag = get('offline-data');
  const offline = dataTag ? JSON.parse(dataTag.textContent) : null;
  const COLORS = {stage: '#101720', grid: '#293847', text: '#a9b9c9', left: '#70e5dc', right: '#ffd18a'};
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  const localized = new Intl.NumberFormat('tr-TR', {maximumFractionDigits: 1});
  let session = null;
  let benchmark = null;
  let mode = 'surface';
  let frameId = 0;
  let revision = 0;

  const percent = value => `%${localized.format(value)}`;
  const direction = side => side === 'left' ? 'Sol' : 'Sağ';

  async function json(path) {
    const response = await fetch(path);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
  }

  function fit(canvas) {
    const rect = canvas.getBoundingClientRect();
    const width = Math.max(1, rect.width);
    const height = Math.max(1, rect.height);
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const pixelsWide = Math.round(width * dpr);
    const pixelsHigh = Math.round(height * dpr);
    if (canvas.width !== pixelsWide || canvas.height !== pixelsHigh) {
      canvas.width = pixelsWide;
      canvas.height = pixelsHigh;
    }
    const context = canvas.getContext('2d');
    context.setTransform(dpr, 0, 0, dpr, 0, 0);
    context.fillStyle = COLORS.stage;
    context.fillRect(0, 0, width, height);
    return {context, width, height};
  }

  function line(context, points, color, {weight = 1, dash = []} = {}) {
    context.beginPath();
    context.strokeStyle = color;
    context.lineWidth = weight;
    context.setLineDash(dash);
    let start = true;
    for (const point of points) {
      if (!point) { start = true; continue; }
      if (start) context.moveTo(...point);
      else context.lineTo(...point);
      start = false;
    }
    context.stroke();
    context.setLineDash([]);
  }

  function dot(context, x, y, color, stroke = false) {
    context.beginPath();
    context.arc(x, y, 4.4, 0, Math.PI * 2);
    context.fillStyle = color;
    context.fill();
    if (stroke) {
      context.strokeStyle = COLORS.stage;
      context.lineWidth = 1.6;
      context.stroke();
    }
  }

  function waveColor(value, alpha = 1) {
    const magnitude = Math.min(1, Math.abs(value) / 580) ** .72;
    const base = [25, 39, 53];
    const target = value < 0 ? [237, 164, 96] : [89, 225, 207];
    const rgb = base.map((channel, index) => Math.round(channel + magnitude * (target[index] - channel)));
    return `rgba(${rgb.join(',')},${alpha})`;
  }

  function drawField(step) {
    const {context: ctx, width: w, height: h} = fit(field);
    const frame = session.frames[step];
    const nx = session.width;
    const ny = session.height;
    const value = (x, y) => frame[y * nx + x];
    if (mode === 'map') {
      const cell = Math.min((w - 32) / nx, (h - 26) / ny);
      const left = (w - cell * nx) / 2;
      const top = (h - cell * ny) / 2;
      for (let y = 0; y < ny; y++) {
        for (let x = 0; x < nx; x++) {
          ctx.fillStyle = waveColor(value(x, y));
          ctx.fillRect(left + x * cell, top + y * cell, cell + .25, cell + .25);
        }
      }
      session.sensors.forEach(([x, y], i) => dot(ctx, left + (x + .5) * cell, top + (y + .5) * cell, i === 0 ? COLORS.left : COLORS.right, true));
      return;
    }

    const scale = Math.min((w - 27) / 64, h / 31);
    function project(x, y, raised) {
      const dx = x - (nx - 1) / 2;
      const dy = y - (ny - 1) / 2;
      return [w / 2 + (dx - .62 * dy) * scale, h * .56 + (.25 * dx + .62 * dy) * scale - raised / 1000 * h * .36];
    }
    for (let y = 0; y < ny - 1; y += 2) {
      for (let x = 0; x < nx - 1; x += 2) {
        const corners = [[x, y], [x + 2, y], [x + 2, y + 2], [x, y + 2]];
        const points = corners.map(([cx, cy]) => project(cx, cy, value(cx, cy)));
        ctx.beginPath();
        ctx.moveTo(...points[0]);
        points.slice(1).forEach(point => ctx.lineTo(...point));
        ctx.closePath();
        ctx.fillStyle = waveColor(corners.reduce((sum, [cx, cy]) => sum + value(cx, cy), 0) / 4);
        ctx.fill();
        ctx.strokeStyle = '#425567';
        ctx.lineWidth = .48;
        ctx.stroke();
      }
    }
    session.sensors.forEach(([x, y], i) => {
      const [sx, sy] = project(x, y, value(x, y));
      dot(ctx, sx, sy, i === 0 ? COLORS.left : COLORS.right, true);
    });
  }

  function chart(canvas, {min, max, ticks, labels}) {
    const {context: ctx, width, height} = fit(canvas);
    const left = 43;
    const right = width - 13;
    const top = 14;
    const bottom = height - 27;
    const x = fraction => left + (right - left) * fraction;
    const y = value => bottom - (bottom - top) * (value - min) / (max - min);
    ctx.font = '11px Consolas, monospace';
    ctx.fillStyle = COLORS.text;
    ctx.textAlign = 'right';
    ctx.textBaseline = 'middle';
    ticks.forEach(([value, text]) => {
      line(ctx, [[left, y(value)], [right, y(value)]], COLORS.grid);
      ctx.fillText(text, left - 6, y(value));
    });
    for (const [fraction, text] of labels) {
      ctx.textAlign = fraction === 0 ? 'left' : fraction === 1 ? 'right' : 'center';
      ctx.fillText(text, x(fraction), bottom + 15);
    }
    return {ctx, x, y, top, bottom};
  }

  function drawSignals(step) {
    const values = session.readings;
    const peak = Math.max(.5, Math.ceil(Math.max(...values.flat().map(Math.abs)) * 2) / 2);
    const frame = chart(signals, {
      min: -peak, max: peak,
      ticks: [[-peak, localized.format(-peak)], [0, '0'], [peak, localized.format(peak)]],
      labels: [[0, '0'], [.5, String(session.steps / 2)], [1, String(session.steps)]],
    });
    const {ctx, x, y, top, bottom} = frame;
    line(ctx, [[x(step / session.steps), top], [x(step / session.steps), bottom]], '#546677');
    [0, 1].forEach(index => {
      line(ctx, values.slice(0, step + 1).map((pair, i) => [x(i / session.steps), y(pair[index])]), index === 0 ? COLORS.left : COLORS.right, {weight: 1.7, dash: index === 0 ? [] : [5, 3]});
    });
  }

  function showDecision(step) {
    const integrity = get('integrity');
    const accepted = session.status === 'accepted';
    integrity.dataset.state = accepted ? 'accept' : 'reject';
    integrity.textContent = {accepted: 'HMAC geçerli', integrity: 'İçerik değişti · Reddedildi', replay: 'Tekrar paket · Reddedildi'}[session.status] || 'Reddedildi';
    get('actual').textContent = direction(session.origin);
    if (!accepted) {
      get('decision').textContent = 'İşlenmedi';
      get('score').textContent = '—';
      return;
    }
    const probability = session.scores[step];
    const confidence = Math.max(probability, 1 - probability) * 100;
    get('decision').textContent = confidence >= Number(threshold.value) ? `${direction(probability >= .5 ? 'right' : 'left')} darbe` : 'Belirsiz';
    get('score').textContent = percent(confidence);
  }

  function drawSession() {
    if (!session) return;
    const step = Number(time.value);
    get('time-label').value = `${step} / ${session.steps}`;
    drawField(step);
    drawSignals(step);
    showDecision(step);
  }

  function drawBenchmark() {
    const selected = Number(threshold.value);
    get('threshold-label').value = percent(selected);
    if (!benchmark) return;
    const cohort = benchmark.cohorts[get('cohort').value];
    const {ctx, x, y, top, bottom} = chart(risk, {
      min: 0, max: 100, ticks: [[0, '%0'], [25, '%25'], [50, '%50'], [75, '%75'], [100, '%100']],
      labels: [[0, 'Eşik %50'], [.5, '%75'], [1, '%99']],
    });
    const xAt = point => x((point.threshold - 50) / 49);
    const coverage = p => 100 * p.accepted / cohort.size;
    const errors = p => p.accepted ? 100 * p.errors / p.accepted : null;
    const active = cohort.points[selected - 50];
    line(ctx, [[xAt(active), top], [xAt(active), bottom]], '#546677');
    line(ctx, cohort.points.map(p => [xAt(p), y(coverage(p))]), COLORS.left, {weight: 2});
    line(ctx, cohort.points.map(p => errors(p) === null ? null : [xAt(p), y(errors(p))]), COLORS.right, {weight: 2, dash: [5, 3]});
    dot(ctx, xAt(active), y(coverage(active)), COLORS.left, true);
    if (errors(active) !== null) dot(ctx, xAt(active), y(errors(active)), COLORS.right, true);
    get('accepted').textContent = `${active.accepted} / ${cohort.size}`;
    get('wrong').textContent = active.accepted ? `${active.errors} / ${active.accepted}` : '—';
    get('baseline').textContent = `Sinir ağı ${percent(100 * cohort.mlp_correct / cohort.size)}\nEnerji kuralı ${percent(100 * cohort.energy_correct / cohort.size)}`;
  }

  function pause() {
    cancelAnimationFrame(frameId);
    frameId = 0;
    play.textContent = 'Deneyi oynat';
  }

  function animate() {
    if (!session) return;
    if (frameId) { pause(); return; }
    if (reducedMotion.matches) {
      time.value = String(session.steps);
      drawSession();
      return;
    }
    const started = performance.now();
    play.textContent = 'Duraklat';
    function tick(now) {
      const step = Math.min(session.steps, Math.floor((now - started) / 36));
      time.value = String(step);
      drawSession();
      if (step < session.steps) frameId = requestAnimationFrame(tick);
      else pause();
    }
    frameId = requestAnimationFrame(tick);
  }

  async function loadSession() {
    const currentRevision = ++revision;
    const origin = impact.value;
    const channel = scenario.value;
    pause();
    play.disabled = time.disabled = true;
    get('error').hidden = true;
    try {
      const next = offline
        ? {...offline.sessions[origin][channel], frames: offline.frames[origin]}
        : await json(`/api/session?${new URLSearchParams({impact: origin, scenario: channel})}`);
      if (currentRevision !== revision) return;
      session = next;
      time.max = String(session.steps);
      play.disabled = time.disabled = false;
      get('signal-caption').textContent = session.status === 'accepted' ? 'Doğrulanmış sensör ölçümleri' : 'Simülatördeki kaynak ölçümleri';
      drawSession();
    } catch (error) {
      if (currentRevision !== revision) return;
      get('error').textContent = 'Deney yüklenemedi. Ayarları değiştirerek yeniden dene.';
      get('error').hidden = false;
      console.error(error);
    }
  }

  function pickView(next) {
    mode = next;
    get('view-surface').setAttribute('aria-pressed', String(next === 'surface'));
    get('view-map').setAttribute('aria-pressed', String(next === 'map'));
    if (session) drawField(Number(time.value));
  }

  impact.addEventListener('change', loadSession);
  scenario.addEventListener('change', loadSession);
  play.addEventListener('click', animate);
  time.addEventListener('input', () => { pause(); drawSession(); });
  threshold.addEventListener('input', () => { drawBenchmark(); if (session) showDecision(Number(time.value)); });
  get('cohort').addEventListener('change', drawBenchmark);
  get('view-surface').addEventListener('click', () => pickView('surface'));
  get('view-map').addEventListener('click', () => pickView('map'));
  const observer = new ResizeObserver(() => { drawSession(); drawBenchmark(); });
  [field, signals, risk].forEach(canvas => observer.observe(canvas));
  loadSession();
  (offline ? Promise.resolve(offline.benchmark) : json('/api/benchmark'))
    .then(report => { benchmark = report; drawBenchmark(); })
    .catch(error => { get('error').textContent = 'Test sonuçları yüklenemedi.'; get('error').hidden = false; console.error(error); });
})();
