document.addEventListener("DOMContentLoaded", () => {
  initializeThemeToggle();
  initializeOnboarding();
  initializeBackgroundScene();
  initializeFeatureCardTilt();

  const scoreboard = document.querySelector("[data-scoreboard]");
  if (scoreboard?.dataset.matchId) {
    initializeScoreboard(scoreboard);
  }

  const rotation = document.querySelector("[data-rotation]");
  if (rotation) {
    initializeRotation(rotation);
  }

  const teamsPage = document.querySelector("[data-teams-page]");
  if (teamsPage) {
    initializeTeamsPage(teamsPage);
  }

  const teamDetail = document.querySelector("[data-team-detail]");
  if (teamDetail) {
    initializeTeamDetail(teamDetail);
  }

  const playerStats = document.querySelector("[data-player-stats]");
  if (playerStats) {
    initializePlayerStats(playerStats);
  }

  initializeRuleHighlights();
  initializeRulesPagination();
});

function initializeThemeToggle() {
  const root = document.documentElement;
  const toggle = document.querySelector("[data-theme-toggle]");
  const themeColor = document.querySelector('meta[name="theme-color"]');

  function applyTheme(theme, persist) {
    const selectedTheme = theme === "dark" ? "dark" : "light";
    root.dataset.theme = selectedTheme;
    if (themeColor) {
      themeColor.content = selectedTheme === "dark" ? "#10191f" : "#f1f5f5";
    }
    if (toggle) {
      const nextTheme = selectedTheme === "dark" ? "light" : "dark";
      const label = `Switch to ${nextTheme} mode`;
      toggle.setAttribute("aria-label", label);
      toggle.setAttribute("title", label);
      toggle.setAttribute("aria-pressed", String(selectedTheme === "dark"));
    }
    if (persist) {
      try {
        window.localStorage.setItem("volleymaster-theme", selectedTheme);
      } catch {
        // Keep the current page usable when browser storage is unavailable.
      }
    }
  }

  applyTheme(root.dataset.theme, false);
  toggle?.addEventListener("click", () => {
    applyTheme(root.dataset.theme === "dark" ? "light" : "dark", true);
  });
}

function initializeOnboarding() {
  const page = document.querySelector("[data-site-backdrop]");
  if (page?.dataset.pageEndpoint !== "index") {
    return;
  }

  const storageKey = "volleymaster-onboarding-v1";
  try {
    if (window.localStorage.getItem(storageKey) === "complete") {
      return;
    }
  } catch {
    // The tour can still run for this visit when browser storage is unavailable.
  }

  if (typeof window.introJs !== "function") {
    return;
  }

  const steps = [
    {
      element: document.querySelector("#onboarding-add-team"),
      title: "Add your first team",
      intro: "Open team management to add a team and start building its roster.",
    },
    {
      element: document.querySelector("#onboarding-scoreboard-nav"),
      title: "Scoreboard",
      intro: "Track points, sets, service, and match history from the scoreboard.",
    },
    {
      element: document.querySelector("#onboarding-rotation-nav"),
      title: "Rotation",
      intro: "Set each lineup, rotate players, and manage substitutes on the court.",
    },
  ];
  if (steps.some((step) => !step.element)) {
    return;
  }

  const mobileNavigation = document.querySelector("#mainNavigation");
  const openNavigationForTour =
    window.matchMedia("(max-width: 991.98px)").matches
    && mobileNavigation
    && !mobileNavigation.classList.contains("show")
    && window.bootstrap?.Collapse;

  let navigationOpenedForTour = false;
  let tourFinished = false;
  const markTourFinished = () => {
    if (tourFinished) {
      return;
    }
    tourFinished = true;
    try {
      window.localStorage.setItem(storageKey, "complete");
    } catch {
      // The tour still completes normally when browser storage is unavailable.
    }
    if (navigationOpenedForTour) {
      window.bootstrap.Collapse.getOrCreateInstance(mobileNavigation, { toggle: false }).hide();
    }
  };

  const tour = window.introJs.tour();
  tour
    .setOptions({
      steps,
      nextLabel: "Next",
      prevLabel: "Back",
      skipLabel: "Skip",
      doneLabel: "Finish",
      showProgress: true,
      showBullets: false,
      scrollToElement: true,
      exitOnOverlayClick: false,
    })
    .onComplete(markTourFinished)
    .onExit(markTourFinished)
    .onSkip(markTourFinished);

  const startTour = () => {
    void tour.start();
  };

  if (openNavigationForTour) {
    navigationOpenedForTour = true;
    mobileNavigation.addEventListener("shown.bs.collapse", startTour, { once: true });
    window.bootstrap.Collapse.getOrCreateInstance(mobileNavigation, { toggle: false }).show();
    return;
  }

  startTour();
}

let scoreboardAudioContext = null;

function prepareScoreboardAudio() {
  const AudioContextClass = window.AudioContext || window.webkitAudioContext;
  if (!AudioContextClass) {
    return null;
  }

  try {
    scoreboardAudioContext ??= new AudioContextClass();
    if (scoreboardAudioContext.state === "suspended") {
      void scoreboardAudioContext.resume().catch(() => {});
    }
    return scoreboardAudioContext;
  } catch {
    return null;
  }
}

function playBeep(frequency, duration) {
  if (!Number.isFinite(frequency) || !Number.isFinite(duration)) {
    return;
  }

  const audioContext = prepareScoreboardAudio();
  if (!audioContext) {
    return;
  }

  try {
    const startTime = audioContext.currentTime;
    const endTime = startTime + Math.max(20, duration) / 1000;
    const oscillator = audioContext.createOscillator();
    const gain = audioContext.createGain();
    oscillator.type = "sine";
    oscillator.frequency.setValueAtTime(frequency, startTime);
    gain.gain.setValueAtTime(0.0001, startTime);
    gain.gain.exponentialRampToValueAtTime(0.16, startTime + 0.012);
    gain.gain.setValueAtTime(0.16, Math.max(startTime + 0.013, endTime - 0.025));
    gain.gain.exponentialRampToValueAtTime(0.0001, endTime);
    oscillator.connect(gain);
    gain.connect(audioContext.destination);
    oscillator.start(startTime);
    oscillator.stop(endTime + 0.01);
    oscillator.addEventListener("ended", () => {
      oscillator.disconnect();
      gain.disconnect();
    }, { once: true });
  } catch (error) {
    console.warn("Web Audio feedback is unavailable.", error);
  }
}

function playDoubleBeep(firstFrequency, secondFrequency) {
  playBeep(firstFrequency, 110);
  window.setTimeout(() => playBeep(secondFrequency, 150), 145);
}

function initializeBackgroundScene() {
  const scene = document.querySelector("[data-site-backdrop]");
  if (!scene) {
    return;
  }

  const backgroundImage = scene.querySelector("[data-background-image]");
  const backgrounds = JSON.parse(scene.dataset.backgroundImages || "[]");
  const pageBackgrounds = {
    index: 0,
    teams: 1,
    team_detail: 1,
    scoreboard: 2,
    rotation: 3,
    rules: 4,
  };
  const backgroundIndex = pageBackgrounds[scene.dataset.pageEndpoint] ?? 0;

  if (backgroundImage && backgrounds[backgroundIndex]) {
    backgroundImage.style.backgroundImage = `url("${backgrounds[backgroundIndex]}")`;
  }

  const particleCanvas = scene.querySelector("[data-webgl-particles]");
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const particlesContainer = scene.querySelector("#particles-js");
  let homepageParticlesInitialized = false;

  if (
    scene.dataset.pageEndpoint === "index"
    && !reducedMotion
    && typeof window.particlesJS === "function"
  ) {
    try {
      initializeHomepageParticles();
      homepageParticlesInitialized = Boolean(particlesContainer?.querySelector("canvas"));
    } catch {
      particlesContainer?.replaceChildren();
    }
  }

  if (particleCanvas && !homepageParticlesInitialized) {
    initializeParticleField(particleCanvas);
  }
}

function initializeHomepageParticles() {
  const container = document.querySelector("#particles-js");
  if (!container || typeof window.particlesJS !== "function") {
    return;
  }

  window.particlesJS("particles-js", {
    particles: {
      number: {
        value: 58,
        density: { enable: true, value_area: 1050 },
      },
      color: { value: ["#4bd3d9", "#78a9ff", "#d5ee69"] },
      shape: {
        type: "circle",
        stroke: { width: 0, color: "#000000" },
      },
      opacity: {
        value: 0.62,
        random: true,
        anim: { enable: true, speed: 0.65, opacity_min: 0.12, sync: false },
      },
      size: {
        value: 3,
        random: true,
        anim: { enable: false },
      },
      line_linked: {
        enable: true,
        distance: 132,
        color: "#4bd3d9",
        opacity: 0.25,
        width: 1,
      },
      move: {
        enable: true,
        speed: 0.7,
        direction: "none",
        random: true,
        straight: false,
        out_mode: "out",
        bounce: false,
        attract: { enable: false, rotateX: 600, rotateY: 1200 },
      },
    },
    interactivity: {
      detect_on: "canvas",
      events: {
        onhover: { enable: false, mode: "grab" },
        onclick: { enable: false, mode: "push" },
        resize: true,
      },
      modes: {
        grab: { distance: 140, line_linked: { opacity: 0.25 } },
        push: { particles_nb: 2 },
      },
    },
    retina_detect: true,
  });
}

function initializeFeatureCardTilt() {
  const supportsHoverTilt = window.matchMedia("(hover: hover) and (pointer: fine)").matches;
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!supportsHoverTilt || reducedMotion) {
    return;
  }

  document.querySelectorAll("[data-card-tilt]").forEach((card) => {
    function resetTilt() {
      card.style.removeProperty("--card-tilt-x");
      card.style.removeProperty("--card-tilt-y");
      card.style.removeProperty("--card-lift");
    }

    card.addEventListener("pointermove", (event) => {
      if (event.pointerType !== "mouse") {
        return;
      }
      const bounds = card.getBoundingClientRect();
      const horizontal = ((event.clientX - bounds.left) / bounds.width) * 2 - 1;
      const vertical = ((event.clientY - bounds.top) / bounds.height) * 2 - 1;
      card.style.setProperty("--card-tilt-x", `${(-vertical * 8).toFixed(2)}deg`);
      card.style.setProperty("--card-tilt-y", `${(horizontal * 10).toFixed(2)}deg`);
      card.style.setProperty("--card-lift", "-9px");
    });
    card.addEventListener("pointerleave", resetTilt);
    card.addEventListener("pointercancel", resetTilt);
  });
}

function initializeParticleField(canvas) {
  const gl = canvas.getContext("webgl", {
    alpha: true,
    antialias: false,
    powerPreference: "low-power",
  });
  if (!gl) {
    return;
  }

  const vertexSource = `
    attribute vec2 a_position;
    attribute float a_phase;
    attribute float a_size;
    uniform float u_time;
    uniform float u_pixel_ratio;
    uniform vec2 u_resolution;
    varying float v_brightness;
    varying float v_tint;

    void main() {
      vec2 position = a_position;
      float drift = sin(u_time * 0.16 + a_phase * 6.28318) * 0.012;
      position.x += drift * u_resolution.y / max(u_resolution.x, 1.0);
      position.y = mod(position.y + 1.0 + u_time * (0.012 + a_phase * 0.018), 2.0) - 1.0;
      gl_Position = vec4(position, 0.0, 1.0);
      float pulse = 0.78 + 0.22 * sin(u_time * 0.8 + a_phase * 6.28318);
      gl_PointSize = a_size * u_pixel_ratio * pulse;
      v_brightness = 0.55 + 0.35 * a_phase;
      v_tint = a_phase;
    }
  `;
  const fragmentSource = `
    precision mediump float;
    varying float v_brightness;
    varying float v_tint;

    void main() {
      float distanceFromCenter = length(gl_PointCoord - vec2(0.5)) * 2.0;
      float glow = 1.0 - smoothstep(0.08, 1.0, distanceFromCenter);
      vec3 cyan = vec3(0.24, 0.82, 0.86);
      vec3 lime = vec3(0.78, 0.92, 0.43);
      vec3 color = mix(cyan, lime, smoothstep(0.72, 1.0, v_tint));
      gl_FragColor = vec4(color, glow * v_brightness * 0.38);
    }
  `;
  const program = createParticleProgram(gl, vertexSource, fragmentSource);
  if (!program) {
    return;
  }

  const particleCount = 84;
  const particleData = new Float32Array(particleCount * 4);
  let randomSeed = 48321;
  const random = () => {
    randomSeed = (randomSeed * 1664525 + 1013904223) % 4294967296;
    return randomSeed / 4294967296;
  };

  for (let index = 0; index < particleCount; index += 1) {
    const offset = index * 4;
    particleData[offset] = random() * 2 - 1;
    particleData[offset + 1] = random() * 2 - 1;
    particleData[offset + 2] = random();
    particleData[offset + 3] = 1.2 + random() * 2.1;
  }

  const particleBuffer = gl.createBuffer();
  if (!particleBuffer) {
    return;
  }

  gl.useProgram(program);
  gl.bindBuffer(gl.ARRAY_BUFFER, particleBuffer);
  gl.bufferData(gl.ARRAY_BUFFER, particleData, gl.STATIC_DRAW);

  const positionLocation = gl.getAttribLocation(program, "a_position");
  const phaseLocation = gl.getAttribLocation(program, "a_phase");
  const sizeLocation = gl.getAttribLocation(program, "a_size");
  const timeLocation = gl.getUniformLocation(program, "u_time");
  const pixelRatioLocation = gl.getUniformLocation(program, "u_pixel_ratio");
  const resolutionLocation = gl.getUniformLocation(program, "u_resolution");

  gl.enableVertexAttribArray(positionLocation);
  gl.vertexAttribPointer(positionLocation, 2, gl.FLOAT, false, 16, 0);
  gl.enableVertexAttribArray(phaseLocation);
  gl.vertexAttribPointer(phaseLocation, 1, gl.FLOAT, false, 16, 8);
  gl.enableVertexAttribArray(sizeLocation);
  gl.vertexAttribPointer(sizeLocation, 1, gl.FLOAT, false, 16, 12);
  gl.enable(gl.BLEND);
  gl.blendFunc(gl.SRC_ALPHA, gl.ONE);

  let frameId = 0;
  let pixelRatio = 1;
  let startTime = performance.now();
  const motionPreference = window.matchMedia("(prefers-reduced-motion: reduce)");

  function resizeCanvas() {
    pixelRatio = Math.min(window.devicePixelRatio || 1, 1.5);
    const width = Math.max(1, Math.round(canvas.clientWidth * pixelRatio));
    const height = Math.max(1, Math.round(canvas.clientHeight * pixelRatio));
    if (canvas.width !== width || canvas.height !== height) {
      canvas.width = width;
      canvas.height = height;
    }
    gl.viewport(0, 0, width, height);
    gl.uniform2f(resolutionLocation, width, height);
    gl.uniform1f(pixelRatioLocation, pixelRatio);
  }

  function draw(timestamp) {
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT);
    gl.uniform1f(timeLocation, motionPreference.matches ? 0 : (timestamp - startTime) / 1000);
    gl.drawArrays(gl.POINTS, 0, particleCount);
  }

  function animate(timestamp) {
    draw(timestamp);
    frameId = window.requestAnimationFrame(animate);
  }

  function syncAnimation() {
    if (frameId) {
      window.cancelAnimationFrame(frameId);
      frameId = 0;
    }

    if (motionPreference.matches || document.hidden) {
      draw(performance.now());
      return;
    }

    startTime = performance.now();
    frameId = window.requestAnimationFrame(animate);
  }

  resizeCanvas();
  draw(startTime);
  window.addEventListener("resize", () => {
    resizeCanvas();
    draw(performance.now());
  }, { passive: true });
  document.addEventListener("visibilitychange", syncAnimation);
  motionPreference.addEventListener("change", syncAnimation);
  syncAnimation();
}

function createParticleProgram(gl, vertexSource, fragmentSource) {
  const vertexShader = createParticleShader(gl, gl.VERTEX_SHADER, vertexSource);
  const fragmentShader = createParticleShader(gl, gl.FRAGMENT_SHADER, fragmentSource);
  if (!vertexShader || !fragmentShader) {
    return null;
  }

  const program = gl.createProgram();
  if (!program) {
    gl.deleteShader(vertexShader);
    gl.deleteShader(fragmentShader);
    return null;
  }

  gl.attachShader(program, vertexShader);
  gl.attachShader(program, fragmentShader);
  gl.linkProgram(program);
  gl.deleteShader(vertexShader);
  gl.deleteShader(fragmentShader);

  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
    gl.deleteProgram(program);
    return null;
  }

  return program;
}

function createParticleShader(gl, type, source) {
  const shader = gl.createShader(type);
  if (!shader) {
    return null;
  }

  gl.shaderSource(shader, source);
  gl.compileShader(shader);
  if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
    gl.deleteShader(shader);
    return null;
  }

  return shader;
}

function initializeScoreboard(scoreboard) {
  const matchId = Number(scoreboard.dataset.matchId);
  const scoreEndpoint = scoreboard.dataset.scoreEndpoint;
  const syncEndpoint = scoreboard.dataset.syncEndpoint;
  const undoEndpoint = scoreboard.dataset.undoEndpoint;
  const timerEndpoint = scoreboard.dataset.timerEndpoint;
  const resetEndpoint = scoreboard.dataset.resetEndpoint;
  const historyEndpoint = scoreboard.dataset.historyEndpoint;
  const serviceEndpoint = scoreboard.dataset.serviceEndpoint;
  const teamListEndpoint = scoreboard.dataset.teamListEndpoint;
  const matchTeamsEndpoint = scoreboard.dataset.matchTeamsEndpoint;
  const setsEndpoint = scoreboard.dataset.setsEndpoint;
  const scoreButtons = scoreboard.querySelectorAll(".score-button");
  const redIncrementButton = scoreboard.querySelector('[data-team="a"][data-action="increment"]');
  const blueIncrementButton = scoreboard.querySelector('[data-team="b"][data-action="increment"]');
  const timerToggleButton = scoreboard.querySelector("#timer-toggle");
  const scoreAElement = scoreboard.querySelector('[data-score="a"]');
  const scoreBElement = scoreboard.querySelector('[data-score="b"]');
  const setAElement = scoreboard.querySelector('[data-set-score="a"]');
  const setBElement = scoreboard.querySelector('[data-set-score="b"]');
  const currentSetElement = scoreboard.querySelector("[data-current-set]");
  const errorMessage = scoreboard.querySelector("[data-score-error]");
  const undoButton = scoreboard.querySelector("[data-undo-score]");
  const swapButton = scoreboard.querySelector("[data-swap-sides]");
  const resetButton = scoreboard.querySelector("[data-reset-match]");
  const setButtons = scoreboard.querySelectorAll("[data-set-team-action]");
  const teamSelects = scoreboard.querySelectorAll("[data-team-select]");
  const teamSelectStatus = scoreboard.querySelector("[data-team-select-status]");
  const scoreboardRow = scoreboard.querySelector("[data-scoreboard-row]");
  const setScorePair = scoreboard.querySelector("[data-set-score-pair]");
  const setTeamA = scoreboard.querySelector('[data-set-team="A"]');
  const setTeamB = scoreboard.querySelector('[data-set-team="B"]');
  const setDivider = scoreboard.querySelector("[data-set-divider]");
  const servicePlayer = scoreboard.querySelector("[data-service-player]");
  const serviceTeam = scoreboard.querySelector("[data-service-team]");
  const serviceCurrentCard = scoreboard.querySelector("[data-service-current-card]");
  const serviceRound = scoreboard.querySelector("[data-service-round]");
  const serviceStreak = scoreboard.querySelector("[data-service-streak]");
  const serviceWarning = scoreboard.querySelector("[data-service-warning]");
  const serviceRoundRows = scoreboard.querySelector("[data-service-round-rows]");
  const liberoSwapEndpoint = scoreboard.dataset.liberoSwapEndpoint;
  const liberoWarning = scoreboard.querySelector("[data-libero-warning]");
  const liberoSetLabel = scoreboard.querySelector("[data-libero-set-label]");
  const liberoActionStatus = scoreboard.querySelector("[data-libero-action-status]");
  const liberoActionButtons = scoreboard.querySelectorAll("[data-libero-action]");
  const historyPanel = scoreboard.querySelector("[data-score-history]");
  const historyStatus = scoreboard.querySelector("[data-score-history-status]");
  const historyTable = scoreboard.querySelector("[data-score-history-table]");
  const historyRows = scoreboard.querySelector("[data-score-history-rows]");
  const winProbabilityBar = scoreboard.querySelector("[data-win-probability-bar]");
  const winProbabilityRed = scoreboard.querySelector('[data-win-value="a"]');
  const winProbabilityBlue = scoreboard.querySelector('[data-win-value="b"]');
  const winSegmentRed = scoreboard.querySelector('[data-win-segment="a"]');
  const winSegmentBlue = scoreboard.querySelector('[data-win-segment="b"]');
  const matchTimer = initializeMatchTimer(scoreboard, matchId, timerEndpoint);
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const scoreAnimations = new WeakMap();
  let scoreRequestInProgress = false;
  let teamRequestInProgress = false;
  let liberoActionInProgress = false;
  let currentLiberoState = null;
  let availableTeams = [];
  let matchCelebrationTriggered = false;
  let celebrationInterval = null;
  let celebrationStopTimeout = null;

  window.addEventListener("keydown", (event) => {
    if (event.defaultPrevented || event.repeat || event.altKey || event.ctrlKey || event.metaKey) {
      return;
    }

    if (
      event.target instanceof Element
      && event.target.closest("input, textarea, select, [contenteditable]:not([contenteditable='false'])")
    ) {
      return;
    }

    const key = event.key.toLowerCase();
    if (key === "a") {
      event.preventDefault();
      redIncrementButton.click();
    } else if (key === "l") {
      event.preventDefault();
      blueIncrementButton.click();
    } else if (event.code === "Space") {
      event.preventDefault();
      timerToggleButton.click();
    }
  });

  function setScoreValue(scoreElement, value, { animate = false } = {}) {
    const numberElement = scoreElement.querySelector("[data-score-value]");
    const nextValue = String(value);
    const currentValue = numberElement.textContent.trim();
    const activeAnimation = scoreAnimations.get(numberElement);

    if (activeAnimation?.targetValue === nextValue) {
      return false;
    }

    if (currentValue === nextValue) {
      cancelScoreAnimation(numberElement);
      return false;
    }

    cancelScoreAnimation(numberElement);
    if (animate && !reducedMotion.matches && typeof numberElement.animate === "function") {
      animateScoreFlip(numberElement, nextValue);
    } else {
      numberElement.textContent = nextValue;
    }
    return true;
  }

  function cancelScoreAnimation(numberElement) {
    const activeAnimation = scoreAnimations.get(numberElement);
    scoreAnimations.delete(numberElement);
    activeAnimation?.animation?.cancel();
    numberElement.style.removeProperty("transform");
  }

  async function animateScoreFlip(numberElement, nextValue) {
    const animationState = { targetValue: nextValue, animation: null };
    scoreAnimations.set(numberElement, animationState);
    const isCurrentAnimation = () => scoreAnimations.get(numberElement) === animationState;

    try {
      const flipOut = numberElement.animate(
        [
          { transform: "rotateX(0deg)" },
          { transform: "rotateX(-90deg)" },
        ],
        { duration: 140, easing: "ease-in", fill: "forwards" },
      );
      animationState.animation = flipOut;
      await flipOut.finished;
      if (!isCurrentAnimation()) {
        return;
      }

      numberElement.textContent = nextValue;
      numberElement.style.transform = "rotateX(90deg)";
      flipOut.cancel();

      const flipIn = numberElement.animate(
        [
          { transform: "rotateX(90deg)" },
          { transform: "rotateX(0deg)" },
        ],
        { duration: 165, easing: "ease-out" },
      );
      animationState.animation = flipIn;
      await flipIn.finished;
      if (!isCurrentAnimation()) {
        return;
      }

      numberElement.style.transform = "rotateX(0deg)";
      flipIn.cancel();
      numberElement.style.removeProperty("transform");
      scoreAnimations.delete(numberElement);
    } catch (error) {
      if (!isCurrentAnimation()) {
        return;
      }
      numberElement.textContent = nextValue;
      numberElement.style.removeProperty("transform");
      scoreAnimations.delete(numberElement);
      console.error("Score flip animation could not finish.", error);
    }
  }

  function celebrateMatchEnd() {
    if (matchCelebrationTriggered) {
      return;
    }
    if (typeof window.confetti !== "function") {
      return;
    }

    matchCelebrationTriggered = true;
    const sharedOptions = {
      colors: ["#ff4d6d", "#4dabf7", "#ffd43b", "#22d3ee", "#ffffff"],
      disableForReducedMotion: true,
      zIndex: 99999,
    };

    window.confetti({
      ...sharedOptions,
      particleCount: 200,
      spread: 100,
      startVelocity: 55,
      ticks: 220,
      origin: { y: 0.6 },
    });

    const fireSideCannons = () => {
      window.confetti({
        ...sharedOptions,
        angle: 60,
        particleCount: 80,
        spread: 70,
        startVelocity: 48,
        ticks: 130,
        origin: { x: 0, y: 0.7 },
      });
      window.confetti({
        ...sharedOptions,
        angle: 120,
        particleCount: 80,
        spread: 70,
        startVelocity: 48,
        ticks: 130,
        origin: { x: 1, y: 0.7 },
      });
    };

    fireSideCannons();
    celebrationInterval = window.setInterval(fireSideCannons, 220);
    celebrationStopTimeout = window.setTimeout(() => {
      if (celebrationInterval !== null) {
        window.clearInterval(celebrationInterval);
        celebrationInterval = null;
      }
      celebrationStopTimeout = null;
    }, 3000);
  }

  function clearMatchCelebration() {
    if (celebrationInterval !== null) {
      window.clearInterval(celebrationInterval);
      celebrationInterval = null;
    }
    if (celebrationStopTimeout !== null) {
      window.clearTimeout(celebrationStopTimeout);
      celebrationStopTimeout = null;
    }
    if (typeof window.confetti === "function") {
      window.confetti.reset();
    }
    matchCelebrationTriggered = false;
  }

  function captureScoreState() {
    return {
      score_a: Number(scoreAElement.textContent),
      score_b: Number(scoreBElement.textContent),
      sets_a: Number(scoreboard.dataset.setsA) || 0,
      sets_b: Number(scoreboard.dataset.setsB) || 0,
      current_set: Number(scoreboard.dataset.currentSet) || 1,
      server: scoreboard.dataset.currentServer || "A",
      server_player_id: Number(scoreboard.dataset.serverPlayerId) || null,
      server_position: Number(scoreboard.dataset.serverPosition) || 1,
      service_streak: Number(scoreboard.dataset.serviceStreak) || 0,
      rotation_count_a: Number(scoreboard.dataset.rotationCountA) || 0,
      rotation_count_b: Number(scoreboard.dataset.rotationCountB) || 0,
      last_exit_score_a: scoreboard.dataset.lastExitScoreA === ""
        ? null
        : Number(scoreboard.dataset.lastExitScoreA),
      last_exit_score_b: scoreboard.dataset.lastExitScoreB === ""
        ? null
        : Number(scoreboard.dataset.lastExitScoreB),
      status: scoreboard.dataset.matchStatus || "setup",
    };
  }

  function applyScoreState(state) {
    setScoreValue(scoreAElement, state.score_a);
    setScoreValue(scoreBElement, state.score_b);
    scoreboard.dataset.setsA = state.sets_a;
    scoreboard.dataset.setsB = state.sets_b;
    scoreboard.dataset.currentSet = state.current_set;
    setAElement.textContent = state.sets_a;
    setBElement.textContent = state.sets_b;
    currentSetElement.textContent = `SET ${state.current_set}`;
    scoreboard.dataset.matchStatus = state.status;
    setCurrentServer(scoreboard, state.server || state.current_server || "A");
    if (state.server_player_id !== undefined) {
      scoreboard.dataset.serverPlayerId = state.server_player_id ?? "";
    }
    if (state.server_position !== undefined) {
      scoreboard.dataset.serverPosition = state.server_position;
    }
    if (state.service_streak !== undefined) {
      scoreboard.dataset.serviceStreak = state.service_streak;
    }
    if (state.rotation_count_a !== undefined) {
      scoreboard.dataset.rotationCountA = state.rotation_count_a;
    }
    if (state.rotation_count_b !== undefined) {
      scoreboard.dataset.rotationCountB = state.rotation_count_b;
    }
    if (state.last_exit_score_a !== undefined) {
      scoreboard.dataset.lastExitScoreA = state.last_exit_score_a ?? "";
    }
    if (state.last_exit_score_b !== undefined) {
      scoreboard.dataset.lastExitScoreB = state.last_exit_score_b ?? "";
    }
    if (state.service_state) {
      renderServiceState(state.service_state, state.warning);
    }
  }

  function renderServiceState(state, warningOverride) {
    setCurrentServer(scoreboard, state.current_server || "A");
    scoreboard.dataset.serverPlayerId = state.server_player_id ?? "";
    scoreboard.dataset.serverPosition = state.server_position || 1;
    scoreboard.dataset.serviceStreak = state.service_streak || 0;
    scoreboard.dataset.lineupLocked = String(Boolean(state.lineup_locked));
    scoreboard.dataset.rotationCountA = state.rotation_counts?.A || 0;
    scoreboard.dataset.rotationCountB = state.rotation_counts?.B || 0;
    scoreboard.dataset.lastExitScoreA = state.last_exit_scores?.A ?? "";
    scoreboard.dataset.lastExitScoreB = state.last_exit_scores?.B ?? "";

    const playerLabel = state.server_player_name
      ? `#${state.server_player_number ?? "?"} ${state.server_player_name}`
      : "首发阵容未锁定";
    serviceCurrentCard.classList.toggle("service-current-server--active", Boolean(state.server_player_id));
    servicePlayer.textContent = playerLabel;
    serviceTeam.textContent = `${state.current_server} · ${state.serving_team_name || "发球方"}`;
    serviceRound.textContent = `第 ${state.service_round || 1} 轮`;
    serviceStreak.textContent = String(state.service_streak || 0);
    scoreboard.querySelector('[data-exit-score="A"]').textContent = state.last_exit_scores?.A ?? "—";
    scoreboard.querySelector('[data-exit-score="B"]').textContent = state.last_exit_scores?.B ?? "—";

    const warning = warningOverride ?? state.warning;
    serviceWarning.textContent = warning || "";
    serviceWarning.hidden = !warning;
    if (state.libero_state) {
      renderLiberoState(state.libero_state);
    }

    serviceRoundRows.replaceChildren();
    if (!state.lineup_locked || !state.rounds?.length) {
      const row = document.createElement("tr");
      const cell = document.createElement("td");
      cell.colSpan = 6;
      cell.className = "text-secondary";
      cell.textContent = state.warning || "锁定双方首发阵容后显示轮次记录。";
      row.append(cell);
      serviceRoundRows.append(row);
      return;
    }

    state.rounds.forEach((round) => {
      const row = document.createElement("tr");
      row.classList.toggle("service-round-row--serving", Boolean(round.is_current_server));
      const values = [
        `${round.team_side} · ${round.team_name || "Team"}`,
        `第 ${round.service_round} 轮`,
        round.current_position ? `${round.current_position} 号位` : "—",
        round.player_id == null
          ? "球员记录已移除"
          : `#${round.player_number ?? "?"} ${round.player_name || "未命名球员"}`,
        String(round.service_streak || 0),
        round.exit_score ?? "—",
      ];
      values.forEach((value, index) => {
        const cell = document.createElement("td");
        cell.textContent = value;
        if (index === 0) {
          cell.className = round.team_side === "A" ? "service-side-a" : "service-side-b";
        }
        row.append(cell);
      });
      serviceRoundRows.append(row);
    });
  }

  function renderLiberoState(state) {
    if (!state?.teams) {
      return;
    }

    currentLiberoState = state;
    liberoSetLabel.textContent = "第 " + state.set_number + " 局";
    liberoWarning.textContent = state.warning || "";
    liberoWarning.hidden = !state.warning;

    for (const side of ["A", "B"]) {
      const team = state.teams[side];
      const picker = scoreboard.querySelector('[data-libero-picker="' + side + '"]');
      const target = scoreboard.querySelector('[data-libero-target="' + side + '"]');
      const actionButton = scoreboard.querySelector('[data-libero-action="' + side + '"]');
      const currentLabel = scoreboard.querySelector('[data-libero-current="' + side + '"]');
      const replacementCount = scoreboard.querySelector(
        '[data-libero-replacement-count="' + side + '"]',
      );
      const roster = scoreboard.querySelector('[data-libero-roster="' + side + '"]');
      const previousLiberoId = picker.value;
      const previousTargetId = target.value;

      replacementCount.textContent = "本局替换 " + team.replacements_this_set + " 次";
      if (team.on_court) {
        const replacedLabel = team.on_court.replaced_player_name
          ? "，替换 #" + (team.on_court.replaced_player_number ?? "?")
            + " " + team.on_court.replaced_player_name
          : "";
        currentLabel.textContent = "#" + (team.on_court.number ?? "?") + " "
          + (team.on_court.name || "自由人")
          + " 在 " + team.on_court.current_position + " 号位" + replacedLabel;
      } else {
        currentLabel.textContent = team.liberos.length ? "自由人处于场下" : "队伍未登记自由人";
      }

      roster.replaceChildren();
      team.liberos.forEach((libero) => {
        const chip = document.createElement("span");
        chip.className = "libero-roster-chip";
        chip.classList.toggle("libero-roster-chip--on-court", Boolean(libero.is_on_court));
        const positionLabel = libero.is_on_court
          ? " · " + libero.current_position + " 号位在场"
          : " · 场下";
        const replacedLabel = libero.replaced_player_name
          ? " · 换下" + libero.replaced_player_name
          : "";
        chip.textContent = "#" + (libero.number ?? "?") + " "
          + (libero.name || "自由人") + positionLabel + replacedLabel;
        roster.append(chip);
      });

      picker.replaceChildren();
      const liberoPlaceholder = document.createElement("option");
      liberoPlaceholder.value = "";
      liberoPlaceholder.textContent = team.on_court ? "当前在场自由人" : "选择自由人";
      picker.append(liberoPlaceholder);
      const availableLiberos = team.on_court
        ? [team.on_court]
        : team.liberos.filter((libero) => !libero.is_on_court);
      availableLiberos.forEach((libero) => {
        const option = document.createElement("option");
        option.value = String(libero.id);
        option.textContent = "#" + (libero.number ?? "?") + " " + (libero.name || "自由人");
        picker.append(option);
      });
      picker.value = team.on_court
        ? String(team.on_court.id)
        : availableLiberos.some((libero) => String(libero.id) === previousLiberoId)
          ? previousLiberoId
          : "";

      const availableTargets = team.on_court
        ? [{
          id: team.on_court.replaced_player_id,
          name: team.on_court.replaced_player_name,
          number: team.on_court.replaced_player_number,
          current_position: team.on_court.current_position,
        }]
        : team.current_lineup.filter(
          (player) => !player.is_libero && [1, 5, 6].includes(player.current_position),
        ).map((player) => ({
          id: player.player_id,
          name: player.name,
          number: player.number,
          current_position: player.current_position,
        }));
      target.replaceChildren();
      const targetPlaceholder = document.createElement("option");
      targetPlaceholder.value = "";
      targetPlaceholder.textContent = team.on_court ? "原替换球员" : "选择后排球员";
      target.append(targetPlaceholder);
      availableTargets.forEach((player) => {
        if (player.id == null) {
          return;
        }
        const option = document.createElement("option");
        option.value = String(player.id);
        option.textContent = "#" + (player.number ?? "?") + " "
          + (player.name || "未命名球员") + " · " + player.current_position + " 号位";
        target.append(option);
      });
      target.value = team.on_court
        ? String(team.on_court.replaced_player_id ?? "")
        : availableTargets.some((player) => String(player.id) === previousTargetId)
          ? previousTargetId
          : "";

      actionButton.textContent = team.on_court ? "自由人换出" : "自由人换入";
    }

    updateLiberoControls();
  }

  function updateLiberoControls() {
    const controlsLocked = scoreRequestInProgress || teamRequestInProgress || liberoActionInProgress;
    const matchFinished = scoreboard.dataset.matchStatus === "finished";
    const lineupLocked = scoreboard.dataset.lineupLocked === "true";

    liberoActionButtons.forEach((button) => {
      const side = button.dataset.liberoAction;
      const team = currentLiberoState?.teams?.[side];
      const picker = scoreboard.querySelector('[data-libero-picker="' + side + '"]');
      const target = scoreboard.querySelector('[data-libero-target="' + side + '"]');
      const teamHasLibero = Boolean(team?.liberos?.length);
      picker.disabled = controlsLocked || matchFinished || !lineupLocked
        || Boolean(team?.on_court) || !teamHasLibero;
      target.disabled = controlsLocked || matchFinished || !lineupLocked
        || Boolean(team?.on_court) || target.options.length <= 1;
      if (team?.on_court) {
        picker.disabled = true;
        target.disabled = true;
      }
      button.disabled = controlsLocked || matchFinished || !lineupLocked
        || !picker.value || !target.value;
    });
  }

  async function loadServiceState() {
    try {
      const response = await fetch(serviceEndpoint, { headers: { Accept: "application/json" } });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.error || "无法加载发球轮次状态。");
      }
      renderServiceState(result);
    } catch (error) {
      serviceWarning.textContent = error.message;
      serviceWarning.hidden = false;
      console.error(error);
    }
  }

  scoreboard.querySelectorAll("[data-libero-picker], [data-libero-target]").forEach((select) => {
    select.addEventListener("change", updateLiberoControls);
  });

  liberoActionButtons.forEach((button) => {
    button.addEventListener("click", async () => {
      if (scoreRequestInProgress || teamRequestInProgress || liberoActionInProgress) {
        return;
      }

      const side = button.dataset.liberoAction;
      const team = currentLiberoState?.teams?.[side];
      const picker = scoreboard.querySelector('[data-libero-picker="' + side + '"]');
      const target = scoreboard.querySelector('[data-libero-target="' + side + '"]');
      if (!team || !picker.value || !target.value) {
        return;
      }

      const action = team.on_court ? "out" : "in";
      liberoActionInProgress = true;
      liberoActionStatus.textContent = "正在记录自由人替换…";
      liberoActionStatus.setAttribute("aria-busy", "true");
      updateControls();

      try {
        const response = await fetch(liberoSwapEndpoint, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            team_side: side,
            action,
            libero_id: Number(picker.value),
            replaced_player_id: Number(target.value),
          }),
        });
        const result = await response.json();
        if (!response.ok) {
          throw new Error(result.error || "无法记录自由人替换。");
        }

        renderServiceState(result.service_state, result.warning);
        liberoActionStatus.textContent = action === "in"
          ? "自由人已换入。"
          : "自由人已换出。";
      } catch (error) {
        liberoActionStatus.textContent = error.message;
        console.error(error);
      } finally {
        liberoActionInProgress = false;
        liberoActionStatus.removeAttribute("aria-busy");
        updateControls();
      }
    });
  });

  function setUndoAvailability(canUndo) {
    scoreboard.dataset.undoAvailable = String(Boolean(canUndo));
  }

  function updateWinProbability(probability) {
    if (!probability) {
      return;
    }

    const redPercent = Math.max(0, Math.min(100, Number(probability.a)));
    const bluePercent = 100 - redPercent;
    winProbabilityRed.textContent = `${redPercent}%`;
    winProbabilityBlue.textContent = `${bluePercent}%`;
    winSegmentRed.style.flexBasis = `${redPercent}%`;
    winSegmentBlue.style.flexBasis = `${bluePercent}%`;
    winProbabilityBar.setAttribute(
      "aria-label",
      `Red team ${redPercent} percent, Blue team ${bluePercent} percent`,
    );
  }

  function updateControls() {
    const matchFinished = scoreboard.dataset.matchStatus === "finished";
    const controlsLocked = scoreRequestInProgress || teamRequestInProgress || liberoActionInProgress;
    scoreButtons.forEach((button) => {
      button.disabled = controlsLocked || matchFinished;
    });
    setButtons.forEach((button) => {
      const count = Number(button.dataset.setTeamAction === "a" ? setAElement.textContent : setBElement.textContent);
      button.disabled = controlsLocked || (button.dataset.action === "decrement" && count === 0);
    });
    teamSelects.forEach((select) => {
      select.disabled = controlsLocked;
    });
    undoButton.disabled = controlsLocked || scoreboard.dataset.undoAvailable !== "true";
    resetButton.disabled = controlsLocked;
    updateLiberoControls();
  }

  function clearScoreError() {
    errorMessage.classList.add("d-none");
    errorMessage.textContent = "";
  }

  function showScoreError(error) {
    errorMessage.textContent = error.message;
    errorMessage.classList.remove("d-none");
  }

  function showTeamSelectStatus(message, isError = true) {
    teamSelectStatus.textContent = message;
    teamSelectStatus.classList.toggle("d-none", !message);
    teamSelectStatus.classList.toggle("text-danger", isError);
    teamSelectStatus.classList.toggle("text-success", !isError);
  }

  async function persistScoreState(state, eventType = "rollback") {
    const response = await fetch(syncEndpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        match_id: matchId,
        score_a: state.score_a,
        score_b: state.score_b,
        sets_a: state.sets_a,
        sets_b: state.sets_b,
        current_set: state.current_set,
        server: state.server,
        status: state.status,
        server_player_id: state.server_player_id,
        server_position: state.server_position,
        service_streak: state.service_streak,
        rotation_count_a: state.rotation_count_a,
        rotation_count_b: state.rotation_count_b,
        last_exit_score_a: state.last_exit_score_a,
        last_exit_score_b: state.last_exit_score_b,
        event_type: eventType,
      }),
    });
    const result = await response.json();
    if (!response.ok) {
      throw new Error(result.error || "Unable to synchronize the match state.");
    }
    return result;
  }

  async function loadTeamPickers() {
    try {
      const response = await fetch(teamListEndpoint, { headers: { Accept: "application/json" } });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.error || "Unable to load teams.");
      }
      availableTeams = result.teams;

      teamSelects.forEach((select) => {
        const fragment = document.createDocumentFragment();
        const placeholder = document.createElement("option");
        placeholder.value = "";
        placeholder.textContent = "Choose a team";
        fragment.append(placeholder);
        result.teams.forEach((team) => {
          const option = document.createElement("option");
          option.value = String(team.id);
          option.textContent = team.name;
          fragment.append(option);
        });
        select.replaceChildren(fragment);
        select.value = select.dataset.teamSelect === "A"
          ? scoreboard.dataset.teamAId
          : scoreboard.dataset.teamBId;
      });
      teamSelects.forEach((select) => {
        select.addEventListener("change", async () => {
          if (teamRequestInProgress || scoreRequestInProgress) {
            return;
          }

          const side = select.dataset.teamSelect;
          const previousValue = side === "A"
            ? scoreboard.dataset.teamAId
            : scoreboard.dataset.teamBId;
          const otherSelect = Array.from(teamSelects).find((candidate) => candidate !== select);
          const previousOtherValue = otherSelect.value;
          const nextValue = select.value;
          if (!nextValue) {
            select.value = previousValue;
            return;
          }
          if (nextValue === otherSelect.value) {
            const replacementValue = previousValue || String(
              availableTeams.find((team) => String(team.id) !== nextValue)?.id || "",
            );
            if (!replacementValue || replacementValue === nextValue) {
              select.value = previousValue;
              showTeamSelectStatus("Add a second team before initializing a match.");
              return;
            }
            otherSelect.value = replacementValue;
          }

          const teamASelect = Array.from(teamSelects).find((candidate) => candidate.dataset.teamSelect === "A");
          const teamBSelect = Array.from(teamSelects).find((candidate) => candidate.dataset.teamSelect === "B");
          let teamAId = Number(teamASelect.value);
          let teamBId = Number(teamBSelect.value);
          if (!teamAId) {
            teamAId = availableTeams.find((team) => team.id !== teamBId)?.id;
            if (teamAId) {
              teamASelect.value = String(teamAId);
            }
          }
          if (!teamBId) {
            teamBId = availableTeams.find((team) => team.id !== teamAId)?.id;
            if (teamBId) {
              teamBSelect.value = String(teamBId);
            }
          }
          if (!teamAId || !teamBId) {
            select.value = previousValue;
            otherSelect.value = previousOtherValue;
            showTeamSelectStatus("Add a second team before initializing a match.");
            return;
          }
          teamRequestInProgress = true;
          showTeamSelectStatus("Initializing match…", false);
          updateControls();
          matchTimer.pause();

          try {
            await matchTimer.flush();
            const updateResponse = await fetch(matchTeamsEndpoint, {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ match_id: matchId, team_a_id: teamAId, team_b_id: teamBId }),
            });
            const matchResult = await updateResponse.json();
            if (!updateResponse.ok) {
              throw new Error(matchResult.error || "Unable to initialize this match.");
            }

            scoreboard.dataset.teamAId = String(matchResult.team_a_id);
            scoreboard.dataset.teamBId = String(matchResult.team_b_id);
            teamSelects.forEach((teamSelect) => {
              teamSelect.value = teamSelect.dataset.teamSelect === "A"
                ? String(matchResult.team_a_id)
                : String(matchResult.team_b_id);
            });
            scoreboard.querySelector('[data-team-name-label="A"]').textContent = matchResult.team_a_name;
            scoreboard.querySelector('[data-team-name-label="B"]').textContent = matchResult.team_b_name;
            scoreboard.querySelector('[data-team-panel="A"]').dataset.teamName = matchResult.team_a_name;
            scoreboard.querySelector('[data-team-panel="B"]').dataset.teamName = matchResult.team_b_name;
            scoreboard.querySelector('[data-score="a"]').parentElement
              .querySelector('[data-action="increment"]')
              .setAttribute("aria-label", `Add one point to ${matchResult.team_a_name}`);
            scoreboard.querySelector('[data-score="a"]').parentElement
              .querySelector('[data-action="decrement"]')
              .setAttribute("aria-label", `Remove one point from ${matchResult.team_a_name}`);
            scoreboard.querySelector('[data-score="b"]').parentElement
              .querySelector('[data-action="increment"]')
              .setAttribute("aria-label", `Add one point to ${matchResult.team_b_name}`);
            scoreboard.querySelector('[data-score="b"]').parentElement
              .querySelector('[data-action="decrement"]')
              .setAttribute("aria-label", `Remove one point from ${matchResult.team_b_name}`);
            applyScoreState(matchResult);
            setUndoAvailability(matchResult.can_undo);
            updateWinProbability(matchResult.win_probability);
            await matchTimer.reset();
            historyRows.replaceChildren();
            historyTable.classList.add("d-none");
            historyStatus.textContent = "";
            showTeamSelectStatus("Match initialized with the selected teams.", false);
          } catch (error) {
            select.value = previousValue;
            otherSelect.value = previousOtherValue;
            showTeamSelectStatus(error.message);
          } finally {
            teamRequestInProgress = false;
            updateControls();
          }
        });
      });
    } catch (error) {
      showTeamSelectStatus(error.message);
      console.error(error);
    }
  }

  void loadTeamPickers();

  setButtons.forEach((button) => {
    button.addEventListener("click", async () => {
      if (scoreRequestInProgress || teamRequestInProgress) {
        return;
      }

      const previousState = captureScoreState();
      const team = button.dataset.setTeamAction;
      const action = button.dataset.action;
      const currentSets = team === "a" ? previousState.sets_a : previousState.sets_b;
      if (action === "decrement" && currentSets === 0) {
        return;
      }

      const optimisticState = { ...previousState };
      optimisticState[`sets_${team}`] = Math.max(0, currentSets + (action === "increment" ? 1 : -1));
      scoreRequestInProgress = true;
      applyScoreState(optimisticState);
      clearScoreError();
      updateControls();

      try {
        const response = await fetch(setsEndpoint, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ match_id: matchId, team, action }),
        });
        const result = await response.json();
        if (!response.ok) {
          throw new Error(result.error || "Unable to update the set score.");
        }
        applyScoreState({ ...optimisticState, sets_a: result.sets_a, sets_b: result.sets_b });
        setUndoAvailability(result.can_undo);
      } catch (error) {
        applyScoreState(previousState);
        showScoreError(error);
        console.error(error);
      } finally {
        scoreRequestInProgress = false;
        updateControls();
      }
    });
  });

  scoreButtons.forEach((button) => {
    button.addEventListener("click", async () => {
      if (scoreRequestInProgress || scoreboard.dataset.matchStatus === "finished") {
        return;
      }

      prepareScoreboardAudio();
      const previousState = captureScoreState();
      const team = button.dataset.team;
      const action = button.dataset.action;
      const scoreElement = team === "a" ? scoreAElement : scoreBElement;
      const currentScore = Number(scoreElement.textContent);
      if (action === "decrement" && currentScore === 0) {
        return;
      }

      setScoreValue(
        scoreElement,
        action === "increment" ? currentScore + 1 : Math.max(0, currentScore - 1),
        { animate: true },
      );
      if (action === "increment") {
        scoreboard.dataset.matchStatus = "live";
      }
      clearScoreError();
      scoreRequestInProgress = true;
      scoreButtons.forEach((scoreButton) => {
        scoreButton.disabled = true;
      });
      updateControls();
      let pointPersisted = false;

      try {
        const response = await fetch(scoreEndpoint, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            match_id: matchId,
            team,
            action,
          }),
        });

        const result = await response.json();
        if (!response.ok) {
          throw new Error(result.error || "Unable to update the score.");
        }

        setScoreValue(scoreAElement, result.score_a, { animate: true });
        setScoreValue(scoreBElement, result.score_b, { animate: true });
        scoreboard.dataset.matchStatus = result.status;
        setCurrentServer(scoreboard, result.current_server);
        setUndoAvailability(result.can_undo);
        updateWinProbability(result.win_probability);
        pointPersisted = true;

        const nextState = {
          ...captureScoreState(),
          score_a: result.score_a,
          score_b: result.score_b,
          server: result.current_server,
          server_player_id: result.server_player_id,
          server_position: result.server_position,
          service_streak: result.service_streak,
          rotation_count_a: result.rotation_count_a,
          rotation_count_b: result.rotation_count_b,
          last_exit_score_a: result.last_exit_score_a,
          last_exit_score_b: result.last_exit_score_b,
          service_state: result.service_state,
          warning: result.warning,
          status: result.status,
        };
        if (action === "increment") {
          playBeep(660, 90);
          const gamePointThreshold = nextState.current_set === 3 ? 14 : 24;
          const scoreMargin = Math.abs(nextState.score_a - nextState.score_b);
          if (Math.max(nextState.score_a, nextState.score_b) >= gamePointThreshold && scoreMargin === 1) {
            playDoubleBeep(880, 660);
          } else if (nextState.score_a === nextState.score_b) {
            playDoubleBeep(520, 780);
          }
        }
        const setResult = result.set_result;
        const setWinner = setResult?.winner || null;

        if (setWinner) {
          const winnerName = scoreboard.querySelector(`[data-team-panel="${setWinner.toUpperCase()}"]`).dataset.teamName;
          nextState.sets_a = setResult.sets_a;
          nextState.sets_b = setResult.sets_b;
          nextState.score_a = 0;
          nextState.score_b = 0;
          const matchWon = setResult.match_won;
          nextState.status = matchWon ? "finished" : "live";
          if (!matchWon) {
            nextState.current_set += 1;
          }
          const synchronizedState = await persistScoreState(nextState, "set");
          applyScoreState({
            ...nextState,
            ...synchronizedState,
            server: synchronizedState.current_server,
          });
          setUndoAvailability(synchronizedState.can_undo);
          updateWinProbability(synchronizedState.win_probability);
          window.alert(`${winnerName}队获胜本局`);
          if (matchWon) {
            celebrateMatchEnd();
          }
        } else {
          applyScoreState(nextState);
        }

        if (result.tech_timeout) {
          matchTimer.pause();
          window.alert("技术暂停");
        }
      } catch (error) {
        if (pointPersisted) {
          try {
            const rollbackResult = await persistScoreState(previousState, "rollback");
            setUndoAvailability(rollbackResult.can_undo);
            updateWinProbability(rollbackResult.win_probability);
          } catch (rollbackError) {
            error = new Error(`${error.message} ${rollbackError.message}`);
          }
        }
        applyScoreState(previousState);
        showScoreError(error);
        console.error(error);
      } finally {
        scoreRequestInProgress = false;
        updateControls();
      }
    });
  });

  undoButton.addEventListener("click", async () => {
    if (scoreRequestInProgress || scoreboard.dataset.undoAvailable !== "true") {
      return;
    }

    const currentState = captureScoreState();
    scoreRequestInProgress = true;
    clearScoreError();
    updateControls();

    try {
      const response = await fetch(undoEndpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ match_id: matchId }),
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.error || "Unable to undo the score.");
      }
      applyScoreState(result);
      setUndoAvailability(result.can_undo);
      updateWinProbability(result.win_probability);
    } catch (error) {
      applyScoreState(currentState);
      showScoreError(error);
      console.error(error);
    } finally {
      scoreRequestInProgress = false;
      updateControls();
    }
  });

  swapButton.addEventListener("click", () => {
    const swapped = scoreboardRow.classList.toggle("scoreboard-row--swapped");
    setScorePair.replaceChildren(...(swapped
      ? [setTeamB, setDivider, setTeamA]
      : [setTeamA, setDivider, setTeamB]));
    swapButton.setAttribute("aria-pressed", String(swapped));
  });

  resetButton.addEventListener("click", async () => {
    if (scoreRequestInProgress) {
      return;
    }
    prepareScoreboardAudio();
    if (!window.confirm("确定要将比分、局数和计时器重置为零吗？")) {
      return;
    }

    scoreRequestInProgress = true;
    clearScoreError();
    updateControls();
    matchTimer.pause();

    try {
      await matchTimer.flush();
      const response = await fetch(resetEndpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ match_id: matchId }),
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.error || "Unable to reset the match.");
      }

      applyScoreState(result);
      setUndoAvailability(result.can_undo);
      updateWinProbability(result.win_probability);
      clearMatchCelebration();
      await matchTimer.reset({ beepAtZero: true });
      historyRows.replaceChildren();
      historyTable.classList.add("d-none");
      historyStatus.textContent = "";
    } catch (error) {
      showScoreError(error);
      console.error(error);
    } finally {
      scoreRequestInProgress = false;
      updateControls();
    }
  });

  historyPanel.addEventListener("show.bs.offcanvas", async () => {
    historyStatus.textContent = "加载中…";
    historyRows.replaceChildren();
    historyTable.classList.add("d-none");

    try {
      const response = await fetch(historyEndpoint, {
        headers: { Accept: "application/json" },
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.error || "无法加载得分明细。");
      }

      result.events.forEach((event) => {
        const row = document.createElement("tr");
        [event.time, event.team, event.action].forEach((value) => {
          const cell = document.createElement("td");
          cell.textContent = value || "—";
          row.append(cell);
        });
        historyRows.append(row);
      });

      if (result.events.length === 0) {
        historyStatus.textContent = "暂无得分记录。";
      } else {
        historyStatus.textContent = "";
        historyTable.classList.remove("d-none");
      }
    } catch (error) {
      historyStatus.textContent = error.message;
      console.error(error);
    }
  });

  updateControls();
  void loadServiceState();
}

function setCurrentServer(scoreboard, currentServer) {
  scoreboard.dataset.currentServer = currentServer;
  scoreboard.querySelectorAll("[data-server-indicator]").forEach((indicator) => {
    indicator.hidden = indicator.dataset.serverIndicator !== currentServer;
  });
  scoreboard.querySelectorAll("[data-service-card]").forEach((card) => {
    card.classList.toggle("score-card--serving", card.dataset.serviceCard === currentServer);
  });
}

function initializeMatchTimer(scoreboard, matchId, timerEndpoint) {
  const timerDisplay = scoreboard.querySelector("[data-timer-display]");
  const timerStatus = scoreboard.querySelector("[data-timer-status]");
  const toggleButton = scoreboard.querySelector("#timer-toggle");
  let elapsedSeconds = Number(scoreboard.dataset.timerSeconds) || 0;
  let intervalId = null;
  let startedAt = 0;
  let secondsAtStart = elapsedSeconds;
  let saveInProgress = false;
  let lastSavedSeconds = elapsedSeconds;
  let savePromise = Promise.resolve();

  function renderTimer() {
    const hours = Math.floor(elapsedSeconds / 3600);
    const minutes = Math.floor((elapsedSeconds % 3600) / 60);
    const seconds = elapsedSeconds % 60;
    timerDisplay.textContent = [hours, minutes, seconds]
      .map((value) => String(value).padStart(2, "0"))
      .join(":");
  }

  function saveTimer() {
    if (saveInProgress) {
      return savePromise;
    }

    if (elapsedSeconds === lastSavedSeconds) {
      timerStatus.textContent = intervalId === null ? "Timer paused · saved" : "Timer running · saved";
      return Promise.resolve();
    }

    saveInProgress = true;
    timerStatus.textContent = "Saving timer...";

    savePromise = (async () => {
      try {
        while (elapsedSeconds !== lastSavedSeconds) {
          const secondsToSave = elapsedSeconds;
          const response = await fetch(timerEndpoint, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              match_id: matchId,
              timer_seconds: secondsToSave,
            }),
          });
          const result = await response.json();
          if (!response.ok) {
            throw new Error(result.error || "Unable to save the timer.");
          }
          lastSavedSeconds = result.timer_seconds;
        }
        timerStatus.textContent = intervalId === null ? "Timer paused · saved" : "Timer running · saved";
      } catch (error) {
        timerStatus.textContent = "Timer save failed · retrying";
        console.error(error);
      } finally {
        saveInProgress = false;
      }
    })();
    return savePromise;
  }

  function updateElapsedTime() {
    elapsedSeconds = secondsAtStart + Math.floor((Date.now() - startedAt) / 1000);
    renderTimer();
    void saveTimer();
  }

  function pauseTimer() {
    if (intervalId === null) {
      return;
    }

    updateElapsedTime();
    window.clearInterval(intervalId);
    intervalId = null;
    toggleButton.textContent = "Start";
    toggleButton.setAttribute("aria-pressed", "false");
    timerStatus.textContent = "Timer paused";
    void saveTimer();
  }

  renderTimer();

  toggleButton.addEventListener("click", () => {
    if (intervalId !== null) {
      pauseTimer();
      return;
    }

    secondsAtStart = elapsedSeconds;
    startedAt = Date.now();
    intervalId = window.setInterval(updateElapsedTime, 1000);
    toggleButton.textContent = "Pause";
    toggleButton.setAttribute("aria-pressed", "true");
    timerStatus.textContent = "Timer running";
  });

  async function resetTimer({ beepAtZero = false } = {}) {
    const hadElapsedTime = elapsedSeconds > 0;
    if (intervalId !== null) {
      window.clearInterval(intervalId);
      intervalId = null;
    }
    toggleButton.textContent = "Start";
    toggleButton.setAttribute("aria-pressed", "false");
    await savePromise;
    elapsedSeconds = 0;
    secondsAtStart = 0;
    lastSavedSeconds = 0;
    renderTimer();
    timerStatus.textContent = "Timer paused · saved";
    if (beepAtZero && hadElapsedTime) {
      playBeep(440, 1200);
    }
  }

  return {
    pause: pauseTimer,
    flush: saveTimer,
    reset: resetTimer,
  };
}

async function initializePlayerStats(statsPage) {
  const status = statsPage.querySelector("[data-stats-status]");
  const canvas = statsPage.querySelector("[data-player-radar]");
  const emptyState = statsPage.querySelector("[data-stats-empty]");
  const endpoint = statsPage.dataset.statsEndpoint;
  const statValues = statsPage.querySelectorAll("[data-stat-value]");

  try {
    const response = await fetch(endpoint, {
      headers: { Accept: "application/json" },
    });
    const result = await response.json();
    if (!response.ok) {
      throw new Error(result.error || "无法加载球员统计数据。");
    }

    const stats = result.stats || {};
    const numericValue = (value) => {
      const parsedValue = Number(value);
      return Number.isFinite(parsedValue) && parsedValue > 0 ? parsedValue : 0;
    };
    const chartValues = [
      numericValue(stats.spike_scores),
      numericValue(stats.serve_scores),
      numericValue(stats.block_scores),
      numericValue(stats.defense_saves),
      numericValue(stats.errors),
    ];
    const valuesByKey = {
      spike_scores: chartValues[0],
      serve_scores: chartValues[1],
      block_scores: chartValues[2],
      defense_saves: chartValues[3],
      errors: chartValues[4],
    };

    statValues.forEach((valueElement) => {
      valueElement.textContent = String(valuesByKey[valueElement.dataset.statValue] ?? 0);
    });

    if (chartValues.every((value) => value === 0)) {
      canvas.hidden = true;
      emptyState.hidden = false;
      status.textContent = "暂无足够数据";
      return;
    }

    canvas.hidden = false;
    emptyState.hidden = true;
    if (typeof window.Chart !== "function") {
      throw new Error("Chart.js 未能加载，请检查网络连接后刷新页面。");
    }

    const maximumValue = Math.max(5, ...chartValues);
    new window.Chart(canvas, {
      type: "radar",
      data: {
        labels: ["扣球", "发球", "拦网", "防守", "失误"],
        datasets: [{
          label: "动作记录次数",
          data: chartValues,
          fill: true,
          backgroundColor: "rgba(75, 211, 217, 0.18)",
          borderColor: "#4bd3d9",
          pointBackgroundColor: "#d5ee69",
          pointBorderColor: "#102025",
          pointHoverBackgroundColor: "#ffffff",
          pointHoverBorderColor: "#4bd3d9",
          borderWidth: 2,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          r: {
            beginAtZero: true,
            suggestedMax: maximumValue,
            ticks: {
              precision: 0,
              color: "#b9c7cd",
              backdropColor: "transparent",
              stepSize: Math.max(1, Math.ceil(maximumValue / 5)),
            },
            grid: { color: "rgba(185, 199, 205, 0.22)" },
            angleLines: { color: "rgba(185, 199, 205, 0.3)" },
            pointLabels: {
              color: "#f2f6f7",
              font: { family: "Inter, sans-serif", size: 14, weight: "600" },
            },
          },
        },
        plugins: {
          legend: {
            display: true,
            labels: { color: "#f2f6f7", usePointStyle: true, padding: 20 },
          },
          tooltip: {
            callbacks: {
              label: (context) => `${context.dataset.label}: ${context.formattedValue} 次`,
            },
          },
        },
      },
    });
    status.textContent = "统计数据已加载";
  } catch (error) {
    status.textContent = error.message;
    console.error(error);
  }
}

function initializeRotation(rotation) {
  const rosterData = rotation.querySelector("#rotation-rosters");
  const enterMatchButton = rotation.querySelector("[data-enter-match]");
  const matchEntryStatus = rotation.querySelector("[data-match-entry-status]");
  const teams = JSON.parse(rosterData?.textContent || "[]");
  const teamsById = new Map(teams.map((team) => [Number(team.id), team]));
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const sides = Array.from(rotation.querySelectorAll("[data-side-controls]")).map((controls) => {
    const side = controls.dataset.sideControls;
    const teamPicker = controls.querySelector("[data-team-picker]");
    const team = teamsById.get(Number(teamPicker.value)) || null;
    const lineup = splitTeamRoster(team);

    return {
      side,
      team,
      teamPicker,
      controls,
      court: rotation.querySelector(`[data-court-side="${side}"]`),
      courtPositions: Array.from(rotation.querySelectorAll(`[data-court-side="${side}"] [data-position]`)),
      teamName: rotation.querySelector(`[data-team-name="${side}"]`),
      status: rotation.querySelector(`[data-side-status="${side}"]`),
      benchButton: controls.querySelector("[data-toggle-bench]"),
      benchPanel: rotation.querySelector(`[data-bench-panel="${side}"]`),
      benchList: rotation.querySelector(`[data-bench-list="${side}"]`),
      activePlayers: lineup.activePlayers,
      benchPlayers: lineup.benchPlayers,
      missingRoles: lineup.missingRoles,
      selectedPosition: null,
      selectedBenchIndex: null,
      substitutionInProgress: false,
      liberoPairs: new Map(),
      liberoReplacementCount: 0,
    };
  });

  function splitTeamRoster(team) {
    if (!team) {
      return {
        activePlayers: Array(6).fill(null),
        benchPlayers: [],
        missingRoles: [],
      };
    }

    const players = team ? [...team.players] : [];
    const starters = players.filter(
      (player) => !Boolean(player.is_bench) && !isLibero(player),
    );
    const substitutes = players.filter(
      (player) => Boolean(player.is_bench) || isLibero(player),
    );
    const activePlayers = Array(6).fill(null);
    const remainingStarters = [...starters];
    const missingRoles = [];

    function assignRoleOrStarter(roleName, positions, matchesRole) {
      const position = positions.find((candidate) => activePlayers[candidate - 1] === null);
      if (position === undefined) {
        return;
      }

      const playerIndex = remainingStarters.findIndex(matchesRole);
      if (playerIndex === -1) {
        missingRoles.push(roleName);
        activePlayers[position - 1] = remainingStarters.shift() || null;
        return;
      }

      activePlayers[position - 1] = remainingStarters.splice(playerIndex, 1)[0];
    }

    assignRoleOrStarter("Setter", [2], (player) => hasPosition(player, "setter", "二传"));
    assignRoleOrStarter("Outside Hitter", [4], (player) =>
      hasPosition(player, "outside hitter", "主攻"),
    );
    assignRoleOrStarter("Middle Blocker", [3], (player) =>
      hasPosition(player, "middle blocker", "副攻"),
    );

    activePlayers.forEach((player, index) => {
      if (player !== null) {
        return;
      }

      activePlayers[index] = remainingStarters.shift() || null;
    });

    return {
      activePlayers,
      benchPlayers: [...remainingStarters, ...substitutes],
      missingRoles,
    };
  }

  function getLineupWarning(missingRoles) {
    if (missingRoles.length === 0) {
      return "";
    }

    return `Warning: No starter found for ${missingRoles.join(", ")}. Remaining starters filled the available open slots.`;
  }

  function isLibero(player) {
    return Boolean(player?.libero) || hasPosition(player, "libero", "自由人");
  }

  function getPlayerPositionName(player) {
    return String(player?.position || "").trim().toLowerCase();
  }

  function hasPosition(player, ...positionNames) {
    const playerPosition = getPlayerPositionName(player);
    return positionNames.some((positionName) => playerPosition.includes(positionName));
  }

  function playerInitials(name) {
    const parts = String(name || "").trim().split(/\s+/u);
    return parts
      .slice(0, 2)
      .map((part) => Array.from(part)[0] || "")
      .join("")
      .toUpperCase();
  }

  function animateCourtPositions(positions) {
    if (reducedMotion.matches) {
      return;
    }

    positions.filter(Boolean).forEach((courtPosition) => {
      courtPosition.classList.remove("court-position--transitioning");
      void courtPosition.offsetWidth;
      courtPosition.classList.add("court-position--transitioning");
    });
  }

  function renderBench(state) {
    state.benchList.replaceChildren();
    if (state.benchPlayers.length === 0) {
      const emptyMessage = document.createElement("p");
      emptyMessage.className = "bench-empty mb-0";
      emptyMessage.textContent = "No substitute players are available for this team.";
      state.benchList.append(emptyMessage);
      return;
    }

    state.benchPlayers.forEach((player, index) => {
      const button = document.createElement("button");
      button.className = "substitute-card";
      button.classList.toggle("substitute-card--libero", isLibero(player));
      button.type = "button";
      button.dataset.benchIndex = String(index);
      button.disabled = state.substitutionInProgress;
      button.setAttribute("aria-pressed", String(state.selectedBenchIndex === index));
      button.classList.toggle("substitute-card--selected", state.selectedBenchIndex === index);
      button.setAttribute(
        "aria-label",
        `Substitute ${player.name || "Player"}, number ${player.number ?? "unknown"}`,
      );

      const avatar = document.createElement("span");
      avatar.className = "substitute-avatar";
      avatar.setAttribute("aria-hidden", "true");
      avatar.textContent = playerInitials(player.name);

      const details = document.createElement("span");
      details.className = "substitute-details";
      const name = document.createElement("strong");
      name.textContent = player.name || "Unnamed player";
      const position = document.createElement("span");
      position.textContent = player.position || "Position not set";
      details.append(name, position);
      if (isLibero(player)) {
        const liberoBadge = document.createElement("span");
        liberoBadge.className = "player-badge player-badge--libero";
        liberoBadge.textContent = "LIBERO";
        details.append(liberoBadge);
      }

      const number = document.createElement("span");
      number.className = "substitute-number";
      number.textContent = `#${player.number ?? "?"}`;
      button.append(avatar, details, number);
      state.benchList.append(button);
    });
  }

  function renderSide(state) {
    state.teamName.textContent = state.team?.name || "Choose a team";
    state.courtPositions.forEach((courtPosition) => {
      const position = Number(courtPosition.dataset.position);
      const player = state.activePlayers[position - 1];
      const playerName = player?.name || "Open slot";
      const playerNumber = player?.number;

      courtPosition.querySelector("[data-player-number]").textContent = player
        ? `#${playerNumber ?? "?"}`
        : "";
      courtPosition.querySelector("[data-player-name]").textContent = playerName;
      courtPosition.querySelector("[data-player-role]").textContent = player
        ? (player.position || "Player")
        : "Import a team";
      courtPosition.querySelector("[data-captain-badge]").hidden = !player?.captain;
      const playerIsLibero = isLibero(player);
      courtPosition.querySelector("[data-libero-badge]").hidden = !playerIsLibero;
      courtPosition.classList.toggle("court-position--libero", playerIsLibero);
      courtPosition.classList.toggle(
        "court-position--selected",
        state.selectedPosition === position,
      );
      courtPosition.setAttribute("aria-pressed", String(state.selectedPosition === position));
      courtPosition.disabled = state.substitutionInProgress;
      courtPosition.setAttribute(
        "aria-label",
        `Side ${state.side}, position ${position}, ${playerName}${playerNumber == null ? "" : `, number ${playerNumber}`}`,
      );
    });
    renderBench(state);
    renderRotationLiberoSide(state);
  }

  function renderRotationLiberoSide(state) {
    const roster = rotation.querySelector(`[data-rotation-libero-roster="${state.side}"]`);
    const status = rotation.querySelector(`[data-rotation-libero-status="${state.side}"]`);
    const count = rotation.querySelector(`[data-rotation-libero-count="${state.side}"]`);
    const liberos = [...(state.team?.players || [])].filter(isLibero);
    roster.replaceChildren();
    count.textContent = `本局替换 ${state.liberoReplacementCount} 次`;

    const warningPanel = rotation.querySelector("[data-rotation-libero-warning]");
    const warning = sides.map(getRotationLiberoWarning).find(Boolean) || "";
    warningPanel.textContent = warning;
    warningPanel.hidden = !warning;

    if (!state.team) {
      status.textContent = "导入队伍后显示自由人状态";
      return;
    }

    const onCourtLibero = state.activePlayers
      .map((player, index) => ({ player, position: index + 1 }))
      .find(({ player }) => isLibero(player));
    if (onCourtLibero) {
      const replaced = state.liberoPairs.get(onCourtLibero.player.id);
      status.textContent = `${onCourtLibero.player.name} 在场${replaced ? `，替换 #${replaced.number ?? "?"} ${replaced.name}` : "，替换对象未记录"}`;
    } else {
      status.textContent = liberos.length ? "自由人处于场下" : "队伍未登记自由人";
    }

    liberos.forEach((libero) => {
      const chip = document.createElement("span");
      const currentPosition = state.activePlayers.indexOf(libero) + 1;
      const replaced = state.liberoPairs.get(libero.id);
      chip.className = "libero-roster-chip";
      chip.classList.toggle("libero-roster-chip--on-court", currentPosition > 0);
      chip.textContent = `#${libero.number ?? "?"} ${libero.name || "自由人"} · ${currentPosition > 0 ? `${currentPosition}号位在场` : "场下"}${replaced ? ` · 换下${replaced.name}` : ""}`;
      roster.append(chip);
    });

  }

  function getRotationLiberoWarning(state) {
    const libero = state.activePlayers
      .map((player, index) => ({ player, position: index + 1 }))
      .find(({ player }) => isLibero(player));
    if (!libero) {
      return "";
    }
    if ([2, 3, 4].includes(libero.position)) {
      return `${state.team?.name || "队伍"}的自由人不能在前排（2、3、4号位），请确认轮转。`;
    }
    if (libero.position === 1) {
      return `${state.team?.name || "队伍"}的自由人到了1号位，不能发球，请换下自由人或确认轮转。`;
    }
    return "";
  }

  async function importTeam(state) {
    const team = teamsById.get(Number(state.teamPicker.value));
    if (!team) {
      state.status.textContent = "Choose a team to import.";
      return;
    }

    const importButton = state.controls.querySelector("[data-import-team]");
    importButton.disabled = true;
    state.status.textContent = `Loading ${team.name} roster…`;

    try {
      const endpoint = rotation.dataset.teamPlayersEndpoint.replace(/0$/u, String(team.id));
      const response = await fetch(endpoint, {
        headers: { Accept: "application/json" },
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.error || "Unable to import this team.");
      }

      state.team = { ...team, players: result.players };
      const lineup = splitTeamRoster(state.team);
      state.activePlayers = lineup.activePlayers;
      state.benchPlayers = lineup.benchPlayers;
      state.missingRoles = lineup.missingRoles;
      state.liberoPairs.clear();
      state.liberoReplacementCount = 0;
      state.selectedPosition = null;
      state.selectedBenchIndex = null;
      renderSide(state);
      state.benchPanel.hidden = false;
      state.benchButton.setAttribute("aria-expanded", "true");
      state.status.textContent = getLineupWarning(lineup.missingRoles)
        || `${team.name} imported. Starters and substitutes are ready.`;
    } catch (error) {
      state.status.textContent = error.message;
      console.error(error);
    } finally {
      importButton.disabled = false;
    }
  }

  function rotateSide(state) {
    animateCourtPositions(state.courtPositions);
    const positions = [...state.activePlayers];
    positions.push(positions.shift());
    state.activePlayers = positions;
    state.selectedPosition = null;
    state.selectedBenchIndex = null;
    renderSide(state);
    state.status.textContent = `${state.team?.name || "Team"} lineup rotated.`;
  }

  function swapCourtPositions(state, courtPosition) {
    const position = Number(courtPosition.dataset.position);
    if (state.substitutionInProgress) {
      return;
    }
    if (state.selectedBenchIndex !== null) {
      void makeSubstitution(state, position, state.selectedBenchIndex);
      return;
    }

    if (state.selectedPosition === null) {
      state.selectedPosition = position;
      const player = state.activePlayers[position - 1];
      state.status.textContent = player
        ? `${player.name} selected. Choose another court position or a bench player.`
        : `Open position ${position} selected. Choose another court position.`;
      renderSide(state);
      return;
    }

    if (state.selectedPosition === position) {
      state.selectedPosition = null;
      state.status.textContent = "Selection cleared.";
      renderSide(state);
      return;
    }

    const selectedPositionButton = state.court.querySelector(
      `[data-position="${state.selectedPosition}"]`,
    );
    const selectedPlayer = state.activePlayers[state.selectedPosition - 1];
    const destinationPlayer = state.activePlayers[position - 1];
    const liberoDestination = isLibero(selectedPlayer) ? position : state.selectedPosition;
    if (isLibero(selectedPlayer) || isLibero(destinationPlayer)) {
      if ([2, 3, 4].includes(liberoDestination)) {
        state.selectedPosition = null;
        state.status.textContent = "自由人只能在后排位置（1、5、6号位）活动。";
        renderSide(state);
        return;
      }
    }
    [state.activePlayers[state.selectedPosition - 1], state.activePlayers[position - 1]] = [
      state.activePlayers[position - 1],
      state.activePlayers[state.selectedPosition - 1],
    ];
    animateCourtPositions([selectedPositionButton, courtPosition]);
    state.selectedPosition = null;
    renderSide(state);
    state.status.textContent = "Player positions swapped.";
  }

  async function makeSubstitution(state, position, benchIndex) {
    if (state.substitutionInProgress) {
      return;
    }

    const incomingPlayer = state.benchPlayers[benchIndex];
    const outgoingPlayer = state.activePlayers[position - 1];
    if (!incomingPlayer || !outgoingPlayer) {
      state.status.textContent = "Choose a substitute and an occupied court position.";
      return;
    }

    if (!state.team?.id || incomingPlayer.id == null || outgoingPlayer.id == null) {
      state.status.textContent = "Import the team roster again before making a substitution.";
      return;
    }

    const incomingIsLibero = isLibero(incomingPlayer);
    const outgoingIsLibero = isLibero(outgoingPlayer);
    if (incomingIsLibero && ![1, 5, 6].includes(position)) {
      state.status.textContent = "自由人只能替换后排球员（1、5、6号位）。";
      state.selectedBenchIndex = null;
      renderSide(state);
      return;
    }
    if (incomingIsLibero && state.activePlayers.some(isLibero)) {
      state.status.textContent = "同一时间只能有一名自由人在场。";
      renderSide(state);
      return;
    }
    if (outgoingIsLibero) {
      const pairedPlayer = state.liberoPairs.get(outgoingPlayer.id);
      if (!pairedPlayer || pairedPlayer.id !== incomingPlayer.id) {
        state.status.textContent = "必须由自由人此前替换的球员将其换回。";
        renderSide(state);
        return;
      }
      state.activePlayers[position - 1] = incomingPlayer;
      state.benchPlayers[benchIndex] = outgoingPlayer;
      incomingPlayer.is_bench = false;
      outgoingPlayer.is_bench = true;
      state.liberoPairs.delete(outgoingPlayer.id);
      state.selectedPosition = null;
      state.selectedBenchIndex = null;
      state.status.textContent = `${outgoingPlayer.name} 已由 #${incomingPlayer.number ?? "?"} ${incomingPlayer.name} 换回。`;
      renderSide(state);
      return;
    }
    if (incomingIsLibero) {
      state.activePlayers[position - 1] = incomingPlayer;
      state.benchPlayers[benchIndex] = outgoingPlayer;
      incomingPlayer.is_bench = false;
      outgoingPlayer.is_bench = true;
      state.liberoPairs.set(incomingPlayer.id, outgoingPlayer);
      state.liberoReplacementCount += 1;
      state.selectedPosition = null;
      state.selectedBenchIndex = null;
      state.status.textContent = `${incomingPlayer.name} 替换 ${outgoingPlayer.name}，完成自由人换入。`;
      renderSide(state);
      return;
    }

    state.substitutionInProgress = true;
    state.status.textContent = "Saving substitution…";
    state.status.setAttribute("aria-busy", "true");
    renderSide(state);

    try {
      const endpoint = rotation.dataset.substitutionEndpoint.replace(
        /\/0\/substitute$/u,
        `/${state.team.id}/substitute`,
      );
      const response = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          incoming_player_id: incomingPlayer.id,
          outgoing_player_id: outgoingPlayer.id,
        }),
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.error || "Unable to save the substitution.");
      }

      state.activePlayers[position - 1] = incomingPlayer;
      state.benchPlayers[benchIndex] = outgoingPlayer;
      incomingPlayer.is_bench = result.incoming_is_bench;
      outgoingPlayer.is_bench = result.outgoing_is_bench;
      animateCourtPositions([state.court.querySelector(`[data-position="${position}"]`)]);
      state.selectedPosition = null;
      state.selectedBenchIndex = null;
      state.status.textContent = `${incomingPlayer.name} replaced ${outgoingPlayer.name} at position ${position}.`;
    } catch (error) {
      state.status.textContent = error.message;
      console.error(error);
    } finally {
      state.substitutionInProgress = false;
      state.status.removeAttribute("aria-busy");
      renderSide(state);
    }
  }

  function substitutePlayer(state, event) {
    if (state.substitutionInProgress) {
      return;
    }
    const substituteButton = event.target.closest("[data-bench-index]");
    if (!substituteButton) {
      return;
    }

    const benchIndex = Number(substituteButton.dataset.benchIndex);
    if (state.selectedPosition === null) {
      state.selectedBenchIndex = state.selectedBenchIndex === benchIndex ? null : benchIndex;
      const selectedPlayer = state.benchPlayers[state.selectedBenchIndex];
      state.status.textContent = selectedPlayer
        ? `${selectedPlayer.name} selected. Choose an on-court player to substitute.`
        : "Substitute selection cleared.";
      renderSide(state);
      return;
    }

    void makeSubstitution(state, state.selectedPosition, benchIndex);
  }

  sides.forEach((state) => {
    const importButton = state.controls.querySelector("[data-import-team]");
    const rotateButton = state.controls.querySelector(`[data-rotate-side="${state.side}"]`);

    state.courtPositions.forEach((courtPosition) => {
      courtPosition.addEventListener("animationend", (event) => {
        if (event.animationName === "position-transition") {
          courtPosition.classList.remove("court-position--transitioning");
        }
      });
    });
    state.court.addEventListener("click", (event) => {
      const courtPosition = event.target.closest("[data-position]");
      if (courtPosition) {
        swapCourtPositions(state, courtPosition);
      }
    });
    state.benchList.addEventListener("click", (event) => substitutePlayer(state, event));
    importButton.addEventListener("click", () => importTeam(state));
    rotateButton.addEventListener("click", () => rotateSide(state));
    state.benchButton.addEventListener("click", () => {
      const isExpanded = state.benchButton.getAttribute("aria-expanded") === "true";
      state.benchPanel.hidden = isExpanded;
      state.benchButton.setAttribute("aria-expanded", String(!isExpanded));
    });

    renderSide(state);
    const lineupWarning = getLineupWarning(state.missingRoles);
    if (lineupWarning) {
      state.status.textContent = lineupWarning;
    }
  });

  enterMatchButton?.addEventListener("click", async () => {
    if (enterMatchButton.disabled) {
      return;
    }

    const lineups = {};
    const liberoSwaps = [];
    for (const state of sides) {
      const selectedTeamId = Number(state.teamPicker.value);
      const playerIds = [];
      if (!state.team || selectedTeamId !== Number(state.team.id)) {
        matchEntryStatus.textContent = `请先导入${state.side === "a" ? "红队" : "蓝队"}当前选择的队伍。`;
        return;
      }
      if (state.substitutionInProgress) {
        matchEntryStatus.textContent = "请等待换人保存完成后再进入比赛。";
        return;
      }
      for (const player of state.activePlayers) {
        if (isLibero(player)) {
          const replacedPlayer = state.liberoPairs.get(player.id);
          if (!replacedPlayer) {
            matchEntryStatus.textContent = state.team.name + "的自由人必须替换一名后排首发球员。";
            return;
          }
          playerIds.push(Number(replacedPlayer.id));
          liberoSwaps.push({
            team_side: state.side.toUpperCase(),
            libero_id: Number(player.id),
            replaced_player_id: Number(replacedPlayer.id),
          });
        } else {
          playerIds.push(Number(player?.id));
        }
      }
      if (playerIds.length !== 6 || playerIds.some((playerId) => !Number.isInteger(playerId) || playerId < 1)) {
        matchEntryStatus.textContent = `请为${state.side === "a" ? "红队" : "蓝队"}的六个位置安排场上球员。`;
        return;
      }
      if (new Set(playerIds).size !== 6) {
        matchEntryStatus.textContent = `请检查${state.side === "a" ? "红队" : "蓝队"}阵容，六个位置不能重复球员。`;
        return;
      }
      lineups[state.side.toUpperCase()] = playerIds;
    }

    enterMatchButton.disabled = true;
    matchEntryStatus.textContent = "正在锁定双方首发阵容…";
    try {
      const response = await fetch(rotation.dataset.lockLineupEndpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          team_a_id: Number(sides.find((state) => state.side === "a").team.id),
          team_b_id: Number(sides.find((state) => state.side === "b").team.id),
          lineups,
          libero_swaps: liberoSwaps,
        }),
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.error || "无法锁定首发阵容。");
      }
      window.location.assign(result.scoreboard_url);
    } catch (error) {
      matchEntryStatus.textContent = error.message;
      console.error(error);
    } finally {
      enterMatchButton.disabled = false;
    }
  });
}

function initializeTeamsPage(teamsPage) {
  const teamList = teamsPage.querySelector("[data-team-list]");
  const status = teamsPage.querySelector("[data-team-management-status]");

  function showStatus(message, isError = true) {
    status.textContent = message;
    status.classList.toggle("d-none", !message);
    status.classList.toggle("alert-danger", isError);
    status.classList.toggle("alert-success", !isError);
  }

  function adjustStat(name, amount) {
    const value = teamsPage.querySelector(`[data-stat-value="${name}"]`);
    if (!value) {
      return;
    }
    const nextValue = Math.max(0, Number(value.dataset.statCount || 0) + amount);
    value.dataset.statCount = String(nextValue);
    value.textContent = String(nextValue);
  }

  teamList.addEventListener("click", async (event) => {
    const button = event.target.closest("[data-team-rename], [data-team-rename-cancel], [data-team-delete]");
    const row = button?.closest("[data-team-row]");
    if (!button || !row) {
      return;
    }

    showStatus("");
    if (button.matches("[data-team-rename]")) {
      const form = row.querySelector("[data-team-rename-form]");
      const renameInput = form.querySelector('input[name="name"]');
      renameInput.value = row.dataset.teamName;
      form.hidden = false;
      button.setAttribute("aria-expanded", "true");
      renameInput.focus();
      renameInput.select();
      return;
    }

    if (button.matches("[data-team-rename-cancel]")) {
      row.querySelector("[data-team-rename-form]").hidden = true;
      row.querySelector("[data-team-rename]").setAttribute("aria-expanded", "false");
      return;
    }

    if (!window.confirm(`Delete ${row.dataset.teamName} and its roster and match records?`)) {
      return;
    }

    try {
      const response = await fetch(row.dataset.teamEndpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action: "delete" }),
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.error || "Unable to delete this team.");
      }
      row.remove();
      adjustStat("teams", -1);
      adjustStat("players", -Number(result.deleted_players || 0));
      adjustStat("coaches", -Number(result.deleted_coaches || 0));
      if (!teamList.querySelector("[data-team-row]")) {
        const emptyRow = document.createElement("tr");
        const emptyCell = document.createElement("td");
        emptyCell.className = "text-secondary";
        emptyCell.colSpan = 4;
        emptyCell.textContent = "No teams have been added yet.";
        emptyRow.append(emptyCell);
        teamList.append(emptyRow);
      }
      showStatus("Team deleted.", false);
    } catch (error) {
      showStatus(error.message);
    }
  });

  teamList.addEventListener("submit", async (event) => {
    const form = event.target.closest("[data-team-rename-form]");
    if (!form) {
      return;
    }
    event.preventDefault();

    const row = form.closest("[data-team-row]");
    const renameButton = row.querySelector("[data-team-rename]");
    const saveButtons = form.querySelectorAll("button");
    const renameInput = form.querySelector('input[name="name"]');
    const name = String(new FormData(form).get("name") || "").trim();
    showStatus("");
    if (!name) {
      showStatus("Team name is required.");
      renameInput.focus();
      return;
    }

    saveButtons.forEach((button) => {
      button.disabled = true;
    });
    form.setAttribute("aria-busy", "true");

    try {
      const response = await fetch(row.dataset.teamEndpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action: "rename", name }),
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.error || "Unable to rename this team.");
      }

      row.dataset.teamName = result.name;
      row.querySelector("[data-team-name-link]").textContent = result.name;
      renameInput.value = result.name;
      form.hidden = true;
      renameButton.setAttribute("aria-expanded", "false");
      showStatus("Team renamed.", false);
    } catch (error) {
      showStatus(error.message);
    } finally {
      form.removeAttribute("aria-busy");
      saveButtons.forEach((button) => {
        button.disabled = false;
      });
    }
  });
}

function initializeTeamDetail(teamDetail) {
  const status = teamDetail.querySelector("[data-roster-status]");
  const playerForm = teamDetail.querySelector("[data-player-form]");
  const coachForm = teamDetail.querySelector("[data-coach-form]");
  const playerList = teamDetail.querySelector("[data-player-list]");
  const autoLineupButton = teamDetail.querySelector("[data-auto-lineup]");

  function showStatus(message, isError = true) {
    status.textContent = message;
    status.classList.toggle("d-none", !message);
    status.classList.toggle("alert-danger", isError);
    status.classList.toggle("alert-success", !isError);
  }

  teamDetail.querySelectorAll("[data-roster-tab]").forEach((tab) => {
    tab.addEventListener("click", () => {
      const selectedPanel = tab.dataset.rosterTab;
      teamDetail.querySelectorAll("[data-roster-tab]").forEach((rosterTab) => {
        const selected = rosterTab === tab;
        rosterTab.classList.toggle("active", selected);
        rosterTab.setAttribute("aria-selected", String(selected));
      });
      teamDetail.querySelectorAll("[data-roster-panel]").forEach((panel) => {
        panel.hidden = panel.dataset.rosterPanel !== selectedPanel;
      });
    });
  });

  playerForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    showStatus("");
    const formData = new FormData(playerForm);
    const payload = {
      name: String(formData.get("name") || "").trim(),
      number: Number(formData.get("number")),
      position: String(formData.get("position") || ""),
      is_bench: formData.get("is_bench") === "1",
    };

    try {
      const response = await fetch(teamDetail.dataset.playerCollectionEndpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.error || "Unable to add this player.");
      }
      window.location.reload();
    } catch (error) {
      showStatus(error.message);
    }
  });

  coachForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    showStatus("");
    const name = String(new FormData(coachForm).get("name") || "").trim();
    try {
      const response = await fetch(teamDetail.dataset.coachEndpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name }),
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.error || "Unable to add this coach.");
      }
      window.location.reload();
    } catch (error) {
      showStatus(error.message);
    }
  });

  autoLineupButton.addEventListener("click", async () => {
    showStatus("");
    autoLineupButton.disabled = true;
    autoLineupButton.setAttribute("aria-busy", "true");

    try {
      const response = await fetch(teamDetail.dataset.autoLineupEndpoint, {
        method: "POST",
        headers: { Accept: "application/json" },
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.error || "Unable to arrange this team's lineup.");
      }

      window.location.reload();
    } catch (error) {
      showStatus(error.message);
      autoLineupButton.disabled = false;
      autoLineupButton.removeAttribute("aria-busy");
    }
  });

  playerList.addEventListener("click", async (event) => {
    const button = event.target.closest("[data-player-edit], [data-player-edit-cancel], [data-player-toggle-bench], [data-player-delete]");
    if (!button) {
      return;
    }
    showStatus("");

    const playerId = button.closest("[data-player-row], [data-player-edit-row]")?.dataset.playerId;
    const playerRow = playerList.querySelector(`[data-player-row][data-player-id="${playerId}"]`);
    const editRow = playerList.querySelector(`[data-player-edit-row][data-player-id="${playerId}"]`);
    if (!playerRow || !editRow) {
      return;
    }

    if (button.matches("[data-player-edit]")) {
      editRow.hidden = !editRow.hidden;
      button.setAttribute("aria-expanded", String(!editRow.hidden));
      return;
    }
    if (button.matches("[data-player-edit-cancel]")) {
      editRow.hidden = true;
      playerRow.querySelector("[data-player-edit]").setAttribute("aria-expanded", "false");
      return;
    }
    if (button.matches("[data-player-toggle-bench]")) {
      const isBench = playerRow.dataset.isBench !== "true";
      try {
        const response = await fetch(`${playerRow.dataset.playerEndpoint}/bench`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ is_bench: isBench }),
        });
        const result = await response.json();
        if (!response.ok) {
          throw new Error(result.error || "Unable to change roster status.");
        }
        playerRow.dataset.isBench = String(result.is_bench);
        playerRow.querySelector("[data-player-status-cell]").textContent = result.is_bench ? "Substitute" : "Starter";
        button.textContent = result.is_bench ? "Make starter" : "Set substitute";
        showStatus(result.is_bench ? "Player moved to the substitutes." : "Player moved to the starters.", false);
      } catch (error) {
        showStatus(error.message);
      }
      return;
    }

    if (!window.confirm(`Delete ${playerRow.dataset.playerName}?`)) {
      return;
    }
    try {
      const response = await fetch(playerRow.dataset.playerEndpoint, { method: "DELETE" });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.error || "Unable to delete this player.");
      }
      playerRow.remove();
      editRow.remove();
      if (!playerList.querySelector("[data-player-row]")) {
        const emptyRow = document.createElement("tr");
        emptyRow.dataset.playerEmpty = "";
        const emptyCell = document.createElement("td");
        emptyCell.className = "text-secondary";
        emptyCell.colSpan = 5;
        emptyCell.textContent = "No players have been added to this team yet.";
        emptyRow.append(emptyCell);
        playerList.append(emptyRow);
      }
      showStatus("Player deleted.", false);
    } catch (error) {
      showStatus(error.message);
    }
  });

  playerList.addEventListener("submit", async (event) => {
    const form = event.target.closest("[data-player-edit-form]");
    if (!form) {
      return;
    }
    event.preventDefault();
    showStatus("");
    const formData = new FormData(form);
    const payload = {
      name: String(formData.get("name") || "").trim(),
      number: Number(formData.get("number")),
      position: String(formData.get("position") || ""),
    };
    try {
      const response = await fetch(form.dataset.playerEndpoint, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.error || "Unable to save player changes.");
      }

      const playerRow = playerList.querySelector(`[data-player-row][data-player-id="${result.id}"]`);
      playerRow.dataset.playerName = result.name;
      playerRow.dataset.playerNumber = result.number;
      playerRow.dataset.playerPosition = result.position;
      playerRow.querySelector("[data-player-name-cell]").textContent = result.name;
      playerRow.querySelector("[data-player-number-cell]").textContent = result.number;
      playerRow.querySelector("[data-player-position-cell]").textContent = result.position;
      form.elements.name.value = result.name;
      form.elements.number.value = result.number;
      form.elements.position.value = result.position;
      form.closest("[data-player-edit-row]").hidden = true;
      playerRow.querySelector("[data-player-edit]").setAttribute("aria-expanded", "false");
      showStatus("Player updated.", false);
    } catch (error) {
      showStatus(error.message);
    }
  });
}

function initializeRulesPagination() {
  const results = document.querySelector("[data-rules-results]");
  const rulesPanel = results?.closest(".page-panel");
  if (!rulesPanel) {
    return;
  }

  rulesPanel.addEventListener("click", async (event) => {
    const link = event.target.closest("[data-rules-pagination] a[href]");
    if (!link) {
      return;
    }
    event.preventDefault();

    const currentResults = rulesPanel.querySelector("[data-rules-results]");
    const currentPagination = rulesPanel.querySelector("[data-rules-pagination]");
    currentResults.setAttribute("aria-busy", "true");
    const summary = currentPagination?.querySelector(".rules-page-summary");
    if (summary) {
      summary.textContent = "Loading rules…";
    }

    try {
      const response = await fetch(link.href, { headers: { Accept: "text/html" } });
      if (!response.ok) {
        throw new Error("Unable to load this page of rules.");
      }
      const responseHtml = await response.text();
      const nextDocument = new DOMParser().parseFromString(responseHtml, "text/html");
      const nextResults = nextDocument.querySelector("[data-rules-results]");
      const nextPagination = nextDocument.querySelector("[data-rules-pagination]");
      if (!nextResults) {
        throw new Error("The rules page did not include results.");
      }

      currentResults.replaceWith(nextResults);
      if (currentPagination && nextPagination) {
        currentPagination.replaceWith(nextPagination);
      } else if (currentPagination) {
        currentPagination.remove();
      } else if (nextPagination) {
        nextResults.after(nextPagination);
      }
      window.history.pushState({}, "", link.href);
      initializeRuleHighlights(new URL(link.href).searchParams.get("q")?.trim() || "");
    } catch (error) {
      currentResults.removeAttribute("aria-busy");
      if (summary) {
        summary.textContent = error.message;
      }
      console.error(error);
    }
  });

  window.addEventListener("popstate", () => window.location.reload());
}

function initializeRuleHighlights(searchQuery = null) {
  const query = searchQuery ?? new URLSearchParams(window.location.search).get("q")?.trim();
  const results = document.querySelector("[data-rules-results]");
  if (!query || !results) {
    return;
  }

  const escapedQuery = query.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const matcher = new RegExp(escapedQuery, "giu");
  const walker = document.createTreeWalker(results, NodeFilter.SHOW_TEXT);
  const textNodes = [];
  let textNode = walker.nextNode();

  while (textNode) {
    textNodes.push(textNode);
    textNode = walker.nextNode();
  }

  textNodes.forEach((node) => {
    const text = node.nodeValue || "";
    const fragment = document.createDocumentFragment();
    let lastIndex = 0;
    let match;
    let hasMatch = false;

    matcher.lastIndex = 0;
    while ((match = matcher.exec(text)) !== null) {
      hasMatch = true;
      fragment.append(document.createTextNode(text.slice(lastIndex, match.index)));
      const mark = document.createElement("mark");
      mark.textContent = match[0];
      fragment.append(mark);
      lastIndex = matcher.lastIndex;
    }

    if (!hasMatch) {
      return;
    }

    fragment.append(document.createTextNode(text.slice(lastIndex)));
    node.replaceWith(fragment);
  });
}
