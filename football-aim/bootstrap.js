const SAVE_KEY = "soccerRealProgressV1";
const LOCAL_SAVE_KEY = "soccer-real-progress-v1";

const launchScreen = document.getElementById("launch-screen");
const launchCard = launchScreen.querySelector(".launch-card");
const statusText = document.getElementById("loading-status");
const startButton = document.getElementById("start-button");
const gameCanvas = document.getElementById("myCanvas");
const browserLanguage = navigator.language || "en";

const translations = {
    en: {
        sdk: "Connecting platform SDK…",
        game: "Loading game files…",
        ready: "Everything is ready. Kick off!",
        start: "START",
        local: "Local test mode. Everything is ready.",
        error: "The platform SDK could not be started. Please reload the game."
    },
    ru: {
        sdk: "Подключаем SDK платформы…",
        game: "Загружаем файлы игры…",
        ready: "Всё готово. Начинаем матч!",
        start: "СТАРТ",
        local: "Локальный режим проверки. Всё готово.",
        error: "Не удалось запустить SDK платформы. Перезагрузите игру."
    }
};

let text = translations.en;
let gameLoaded = false;
let gameStarted = false;
let player = null;
let pendingProgress = null;
let lastProgressSignature = "";
let cloudSaveTimer = 0;
let cloudSaveChain = Promise.resolve();
let hiddenVolume = null;

const localMode = location.protocol === "file:" || /^(localhost|127\.0\.0\.1|\[::1\])$/.test(location.hostname);

function setStatus(message) {
    statusText.textContent = message;
}

function normalizeLanguage(value) {
    const language = String(value || "en").toLowerCase().split(/[-_]/)[0];
    return language === "ru" ? "ru" : "en";
}

function applyInterfaceLanguage(language) {
    const normalized = normalizeLanguage(language);
    text = translations[normalized];
    document.documentElement.lang = normalized;
    startButton.textContent = text.start;
}

function loadScript(src, timeoutMs = 15000) {
    return new Promise((resolve, reject) => {
        const script = document.createElement("script");
        const timeout = window.setTimeout(() => {
            script.remove();
            reject(new Error(`Timed out while loading ${src}`));
        }, timeoutMs);

        script.src = src;
        script.async = false;
        script.onload = () => {
            window.clearTimeout(timeout);
            resolve(script);
        };
        script.onerror = () => {
            window.clearTimeout(timeout);
            script.remove();
            reject(new Error(`Failed to load ${src}`));
        };
        document.head.appendChild(script);
    });
}

function withTimeout(promise, timeoutMs, fallback = null) {
    return Promise.race([
        Promise.resolve(promise),
        new Promise(resolve => window.setTimeout(() => resolve(fallback), timeoutMs))
    ]);
}

function preventPlatformGestures() {
    for (const eventName of ["contextmenu", "selectstart", "dragstart"]) {
        document.addEventListener(eventName, event => event.preventDefault(), { capture: true });
    }

    // The game listens on document. Stop launch-screen taps from reaching the field behind it.
    for (const eventName of ["pointerdown", "pointerup", "touchstart", "touchend", "mousedown", "mouseup"]) {
        launchScreen.addEventListener(eventName, event => event.stopPropagation());
    }
}

function removePrivacyPolicyControl() {
    const drawButton = window.spt_cs1_640_button;
    if (typeof drawButton === "function") {
        window.spt_cs1_640_button = function (...args) {
            if (args[4] === 126) return;
            return drawButton.apply(this, args);
        };
    }

    const drawSprite = window.spt_cs1_640;
    if (typeof drawSprite === "function") {
        window.spt_cs1_640 = function (...args) {
            const [sprite, x] = args;
            if ((sprite === 42 && x === 95) || (sprite === 41 && x === 113)) return;
            return drawSprite.apply(this, args);
        };
    }

    const drawCenteredText = window.stset_c;
    if (typeof drawCenteredText === "function") {
        window.stset_c = function (value, ...args) {
            if (value === "Privacy policy") return;
            return drawCenteredText.call(this, value, ...args);
        };
    }
}

function readLocalProgress() {
    try {
        const value = JSON.parse(localStorage.getItem(LOCAL_SAVE_KEY) || "null");
        return value && typeof value === "object" ? value : null;
    } catch (error) {
        console.warn("[SAVE] Local progress could not be read", error);
        return null;
    }
}

function writeLocalProgress(progress) {
    try {
        localStorage.setItem(LOCAL_SAVE_KEY, JSON.stringify(progress));
    } catch (error) {
        console.warn("[SAVE] Local progress could not be written", error);
    }
}

function newestProgress(localProgress, cloudProgress) {
    const localTime = Number(localProgress?.updatedAt) || 0;
    const cloudTime = Number(cloudProgress?.updatedAt) || 0;
    return cloudTime > localTime ? cloudProgress : localProgress || cloudProgress || null;
}

async function initializeProgress() {
    const localProgress = readLocalProgress();
    let cloudProgress = null;

    if (window.ysdk?.getPlayer) {
        try {
            player = await withTimeout(window.ysdk.getPlayer(), 7000, null);
            if (player?.getData) {
                const data = await withTimeout(player.getData([SAVE_KEY]), 7000, {});
                cloudProgress = data?.[SAVE_KEY] || null;
            }
        } catch (error) {
            console.warn("[SAVE] Yandex cloud progress is unavailable; local storage remains active", error);
        }
    }

    pendingProgress = newestProgress(localProgress, cloudProgress);
    window.__soccerCloudSavesAvailable = Boolean(player?.setData);
}

function clampInteger(value, min, max, fallback) {
    const number = Number(value);
    return Number.isFinite(number) ? Math.min(max, Math.max(min, Math.round(number))) : fallback;
}

function restoreProgress() {
    const progress = pendingProgress;
    if (!progress || typeof progress !== "object") {
        return;
    }

    const oldTeam = window.team1;
    window.play_level = clampInteger(progress.playLevel, 1, 7, window.play_level);
    window.game_mode_tag = clampInteger(progress.gameMode, 0, 1, window.game_mode_tag);
    window.tounament_prg = clampInteger(progress.tournamentProgress, 0, 3, window.tounament_prg);
    window.game_tounament_c = clampInteger(progress.tournamentComplete, 0, 1, window.game_tounament_c);
    window.team1 = clampInteger(progress.team, 0, 19, window.team1);
    window.new_alt = clampInteger(progress.tournamentUnlocked, 0, 1, window.new_alt);

    if (progress.tutorialComplete === 1) {
        window.tutorial_flg = 6;
        window.smp_cnt = -1;
        window.s = 2;
    }

    if (progress.volume === 0 || progress.volume === 1.6) {
        window.vlm = progress.volume;
    }
    if (Array.isArray(progress.tournamentTeams) && progress.tournamentTeams.length === 16) {
        window.tt_team = progress.tournamentTeams.slice();
    }
    if (Array.isArray(progress.tournamentResults) && progress.tournamentResults.length === 16) {
        window.tt_team_wl = progress.tournamentResults.slice();
    }

    if (oldTeam !== window.team1 && Array.isArray(window.team_fmt)) {
        try {
            window.m_fmt = window.team_fmt[window.team1];
            window.m_tm_uni_chg?.();
            window.kp_tm_uni_chg?.(window.team1 === 7 ? "keeper_green.jpg?v=1" : "mid_player_keeper.jpg?v=1");
        } catch (error) {
            console.warn("[SAVE] Team visuals will refresh on the next selection", error);
        }
    }

    lastProgressSignature = progressSignature(captureProgress(false));
    console.log("[SAVE] Progress restored", progress);
}

function captureProgress(includeTimestamp = true) {
    if (!gameLoaded || typeof window.play_level === "undefined") {
        return null;
    }

    const progress = {
        version: 1,
        playLevel: clampInteger(window.play_level, 1, 7, 1),
        gameMode: clampInteger(window.game_mode_tag, 0, 1, 0),
        tournamentProgress: clampInteger(window.tounament_prg, 0, 3, 0),
        tournamentComplete: clampInteger(window.game_tounament_c, 0, 1, 0),
        tournamentUnlocked: clampInteger(window.new_alt, 0, 1, 0),
        tutorialComplete: window.tutorial_flg >= 6 ? 1 : 0,
        team: clampInteger(window.team1, 0, 19, 0),
        volume: window.vlm === 0 ? 0 : 1.6,
        tournamentTeams: Array.isArray(window.tt_team) ? window.tt_team.slice(0, 16) : [],
        tournamentResults: Array.isArray(window.tt_team_wl) ? window.tt_team_wl.slice(0, 16) : []
    };

    if (includeTimestamp) {
        progress.updatedAt = Date.now();
    }
    return progress;
}

function progressSignature(progress) {
    if (!progress) return "";
    const comparable = { ...progress };
    delete comparable.updatedAt;
    return JSON.stringify(comparable);
}

function sendCloudProgress(progress, flush) {
    if (!player?.setData) return Promise.resolve();

    cloudSaveChain = cloudSaveChain
        .catch(() => {})
        .then(() => player.setData({ [SAVE_KEY]: progress }, Boolean(flush)))
        .then(() => console.log("[SAVE] Yandex cloud progress saved"))
        .catch(error => console.warn("[SAVE] Yandex cloud save failed; local copy is safe", error));
    return cloudSaveChain;
}

function saveProgress({ flush = false, force = false } = {}) {
    const progress = captureProgress(true);
    if (!progress) return Promise.resolve(false);

    const signature = progressSignature(progress);
    if (!force && signature === lastProgressSignature) {
        return Promise.resolve(false);
    }

    lastProgressSignature = signature;
    writeLocalProgress(progress);

    window.clearTimeout(cloudSaveTimer);
    if (flush) {
        return sendCloudProgress(progress, true).then(() => true);
    }

    cloudSaveTimer = window.setTimeout(() => sendCloudProgress(progress, false), 1500);
    return Promise.resolve(true);
}

function pauseForVisibility() {
    if (hiddenVolume === null && typeof window.vlm === "number") {
        hiddenVolume = window.vlm;
        window.vlm = 0;
    }
    try { window.aud?.suspend?.(); } catch (error) {}
    try { window.PokiSDK?.gameplayStop?.(); } catch (error) {}
}

function resumeAfterVisibility() {
    if (!gameStarted) return;
    if (hiddenVolume !== null) {
        window.vlm = hiddenVolume;
        hiddenVolume = null;
    }
    try { window.aud?.resume?.(); } catch (error) {}
    try { window.PokiSDK?.gameplayStart?.(); } catch (error) {}
}

function installLifecycleHooks() {
    const saveAfterInput = () => window.setTimeout(() => saveProgress(), 0);
    document.addEventListener("pointerup", saveAfterInput, true);
    document.addEventListener("touchend", saveAfterInput, true);
    window.setInterval(() => saveProgress(), 10000);

    document.addEventListener("visibilitychange", () => {
        if (document.hidden) {
            pauseForVisibility();
            saveProgress({ flush: true });
        } else {
            resumeAfterVisibility();
        }
    });
    window.addEventListener("blur", pauseForVisibility);
    window.addEventListener("focus", resumeAfterVisibility);
    window.addEventListener("pagehide", () => saveProgress({ flush: true }));

    window.__soccerSaveNow = () => saveProgress({ flush: true, force: true });
    window.__soccerReadLocalSave = readLocalProgress;
}

function showStartButton(platformReady) {
    if (!platformReady && !localMode) {
        setStatus(text.error);
        return;
    }

    launchCard.classList.add("ready");
    setStatus(platformReady ? text.ready : text.local);
    startButton.focus({ preventScroll: true });

    // Game Ready is sent only after the loading UI has become an interactive Start menu.
    if (platformReady) {
        requestAnimationFrame(() => {
            window.callYandexGameReadyWhenSDKReady?.("start-button-visible");
        });
    }
}

async function onGameLoaded(platformReady) {
    if (gameLoaded) return;
    gameLoaded = true;
    // Let the legacy stt_ac() finish assigning its defaults before restoration.
    await Promise.resolve();
    restoreProgress();
    await new Promise(resolve => window.setTimeout(resolve, 350));
    showStartButton(platformReady);
}

async function startGame() {
    if (!gameLoaded || gameStarted) return;
    gameStarted = true;
    launchScreen.hidden = true;
    try { await window.aud?.resume?.(); } catch (error) {}
    try { window.PokiSDK?.gameplayStart?.(); } catch (error) {}
    gameCanvas.focus({ preventScroll: true });
}

async function main() {
    preventPlatformGestures();
    applyInterfaceLanguage(browserLanguage);
    setStatus(text.sdk);

    try {
        await loadScript("/sdk.js", 15000);
    } catch (error) {
        console.warn("[YANDEX SDK] Loader unavailable", error);
    }

    await loadScript("sdkgon.js");
    const sdk = await withTimeout(window.ensureYandexSDKReady?.(), 8000, null);
    const platformReady = Boolean(sdk || window.ysdk);
    const sdkLanguage = window.ysdk?.environment?.i18n?.lang;
    applyInterfaceLanguage(sdkLanguage || browserLanguage);
    window.__setYandexSDKLanguage?.(sdkLanguage || browserLanguage);

    await initializeProgress();
    setStatus(text.game);

    window.addEventListener("soccerreal:game-loaded", () => onGameLoaded(platformReady), { once: true });
    startButton.addEventListener("click", startGame, { once: true });
    installLifecycleHooks();

    await loadScript("images/three.min.js");
    await loadScript("images/GLTFLoader.js");
    await loadScript("images/SkeletonUtils.js");
    await loadScript("game.js");
    removePrivacyPolicyControl();

    // The original game registers `window.onload` from inside game.js. Because the
    // platform bootstrap is asynchronous, the browser load event may already have
    // happened by this point. Guard the legacy entry point so it runs exactly once.
    if (typeof window.onload === "function") {
        const legacyGameOnLoad = window.onload;
        let legacyGameStarted = false;
        window.onload = event => {
            if (legacyGameStarted) return;
            legacyGameStarted = true;
            legacyGameOnLoad.call(window, event);
        };
        if (document.readyState === "complete") {
            window.onload(new Event("load"));
        }
    }
}

await main().catch(error => {
    console.error("[BOOT] Game startup failed", error);
    applyInterfaceLanguage(browserLanguage);
    setStatus(text.error);
});
