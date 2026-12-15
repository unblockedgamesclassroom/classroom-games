(() => {
    "use strict";

    (function () {
        const KEY = "soccer_real_first_launch_done_v1";

        // Защита от повторной загрузки sdk.js на одной странице
        if (window.__launchCheckInitialized) {
            console.warn("[LAUNCH CHECK] already initialized. first launch:", window.__isFirstGameLaunch);
            return;
        }

        window.__launchCheckInitialized = true;

        try {
            const wasLaunched = localStorage.getItem(KEY) === "1";

            window.__isFirstGameLaunch = !wasLaunched;

            if (!wasLaunched) {
                localStorage.setItem(KEY, "1");
                console.warn("[LAUNCH CHECK] First game launch");
            } else {
                console.warn("[LAUNCH CHECK] Not first game launch");
            }
        } catch (e) {
            window.__isFirstGameLaunch = false;
            console.warn("[LAUNCH CHECK] failed:", e);
        }
    })();

    window.addEventListener("error", function (event) {
        try {
            const text = String(
                event?.message ||
                event?.error?.stack ||
                event?.error ||
                ""
            );

            if (
                text.includes("Achievements not loaded") ||
                text.includes("achievement_loader.lua") ||
                text.includes("daily_dash") ||
                text.includes("RESULT_SCRIPT_ERROR")
            ) {
                console.warn("[SUPPRESSED GAME ERROR]", text);
                event.preventDefault();
                return true;
            }
        } catch (e) { }
    }, true);

    window.addEventListener("unhandledrejection", function (event) {
        try {
            const reason = event.reason;
            const text = String(
                reason?.stack ||
                reason?.message ||
                reason ||
                ""
            );

            if (
                text.includes("Achievements not loaded") ||
                text.includes("achievement_loader.lua") ||
                text.includes("daily_dash") ||
                text.includes("RESULT_SCRIPT_ERROR")
            ) {
                console.warn("[SUPPRESSED GAME PROMISE ERROR]", text);
                event.preventDefault();
                return true;
            }
        } catch (e) { }
    }, true);



    const queryParam = (name) => {
        try {
            const m = RegExp(`[?&]${name}=([^&]*)`).exec(window.location.search);
            return m ? decodeURIComponent(m[1].replace(/\+/g, " ")) : "";
        } catch (e) {
            return "";
        }
    };

    const log = (...args) => {


        try {
            console.log(
                "%cP-STUB:%c",
                "background:#4b5563;color:#fff;padding:1px 5px;border-radius:3px",
                "",
                ...args



            );


        } catch (e) { }



    };


    function normalizeYandexLanguage(lang) {
        const baseLang = String(lang || "en").trim().toLowerCase().split(/[-_]/)[0];
        return /^[a-z]{2,3}$/.test(baseLang) ? baseLang : "en";
    }

    function yandexLanguageToLocale(lang) {
        const normalized = normalizeYandexLanguage(lang);
        const locales = {
            ar: "ar-SA", de: "de-DE", en: "en-US", es: "es-ES", fr: "fr-FR",
            hi: "hi-IN", id: "id-ID", it: "it-IT", ja: "ja-JP", ko: "ko-KR",
            pt: "pt-BR", ru: "ru-RU", tr: "tr-TR", uk: "uk-UA", uz: "uz-UZ",
            zh: "zh-CN"
        };
        return locales[normalized] || normalized;
    }

    function getYandexLanguage() {
        if (window.__getYandexSDKLanguage && window.__getYandexSDKLanguage !== getYandexLanguage) {
            return window.__getYandexSDKLanguage();
        }

        return normalizeYandexLanguage(window.ysdkLang);
    }

    function getYandexLocale() {
        if (window.__getYandexSDKLocale && window.__getYandexSDKLocale !== getYandexLocale) {
            return window.__getYandexSDKLocale();
        }

        return yandexLanguageToLocale(window.ysdkLang);
    }

    function setYandexLanguage(lang) {
        if (window.__setYandexSDKLanguage && window.__setYandexSDKLanguage !== setYandexLanguage) {
            return window.__setYandexSDKLanguage(lang);
        }

        const normalized = normalizeYandexLanguage(lang);
        window.ysdkLang = normalized;
        window.ysdkLocale = yandexLanguageToLocale(normalized);
        document.documentElement.lang = normalized;
        return normalized;
    }

    function getYandexBrowserLanguages() {
        const language = getYandexLanguage();
        return [...new Set([getYandexLocale(), language, "en-US", "en"])];
    }

    function defineNavigatorGetter(prop, getter) {
        const targets = [];
        if (window.Navigator && window.Navigator.prototype) {
            targets.push(window.Navigator.prototype);
        }
        if (window.navigator) {
            targets.push(window.navigator);
        }

        for (const target of targets) {
            try {
                const descriptor = Object.getOwnPropertyDescriptor(target, prop);
                if (!descriptor || descriptor.configurable) {
                    Object.defineProperty(target, prop, {
                        get: getter,
                        configurable: true
                    });
                    return true;
                }
            } catch (e) { }
        }

        return false;
    }

    function installUnityLanguageBridge() {
        if (window.__yandexUnityLanguageBridgeInstalled) {
            return;
        }

        window.__yandexUnityLanguageBridgeInstalled = true;
        window.__getYandexSDKLanguage = window.__getYandexSDKLanguage || getYandexLanguage;
        window.__getYandexSDKLocale = window.__getYandexSDKLocale || getYandexLocale;
        window.__setYandexSDKLanguage = window.__setYandexSDKLanguage || setYandexLanguage;
        window.getLanguage = window.__getYandexSDKLanguage;
        window.getUnityLanguage = window.__getYandexSDKLanguage;
        window.getIsoLanguage = window.__getYandexSDKLocale;
        window.getUnityLocale = window.__getYandexSDKLocale;

        defineNavigatorGetter("language", function () {
            return getYandexLocale();
        });
        defineNavigatorGetter("languages", function () {
            return getYandexBrowserLanguages().slice();
        });
        defineNavigatorGetter("userLanguage", function () {
            return getYandexLocale();
        });
        defineNavigatorGetter("browserLanguage", function () {
            return getYandexLocale();
        });
        defineNavigatorGetter("systemLanguage", function () {
            return getYandexLocale();
        });
    }

    installUnityLanguageBridge();

    function applyYandexSDKLanguage(ysdk) {
        try {
            if (window.__applyYandexSDKLanguage) {
                return window.__applyYandexSDKLanguage(ysdk || window.ysdk);
            }

            const lang = setYandexLanguage(ysdk?.environment?.i18n?.lang || window.ysdkLang);
            console.log("[YANDEX SDK] language:", lang, getYandexLocale());
            return lang;
        } catch (e) {
            console.warn("[YANDEX SDK] language detection failed:", e);
            return window.ysdkLang || "en";
        }
    }

    function gameready(args) {


        var clean = args.join(" ").trim();

        console.warn("[YANDEX READY] legacy gameready hook ignored:", JSON.stringify(clean));



    }

    function wait(ms) {
        return new Promise(resolve => setTimeout(resolve, ms));
    }

    async function initYandexSDK(maxWaitMs = 5000) {
        if (window.ysdk) {
            window.ysdkReady = true;
            applyYandexSDKLanguage(window.ysdk);
            return window.ysdk;
        }

        const startTime = Date.now();

        while (Date.now() - startTime < maxWaitMs) {
            try {
                if (window.YaGames && typeof window.YaGames.init === "function") {
                    window.ysdk = await window.YaGames.init();
                    window.ysdkReady = true;
                    applyYandexSDKLanguage(window.ysdk);
                    console.log("[YANDEX SDK] initialized");
                    return window.ysdk;
                }
            } catch (e) {
                console.warn("[YANDEX SDK] init failed:", e);
                break;
            }

            await wait(100);
        }

        window.ysdkReady = false;
        console.warn("[YANDEX SDK] YaGames is not available; running in local fallback mode");
        return null;
    }

    window.__yandexSDKInitPromise = window.__yandexSDKInitPromise || initYandexSDK();
    window.ensureYandexSDKReady = function ensureYandexSDKReady() {
        return window.__yandexSDKInitPromise;
    };

    (function installAdAudioMuteBridge() {
        if (window.__yandexAdAudioMuteBridgeInstalled) {
            return;
        }

        window.__yandexAdAudioMuteBridgeInstalled = true;
        document.documentElement.dataset.adAudioMuteBridge = "installed";

        const mediaState = new WeakMap();
        const audioContexts = new Set();
        const suspendedForAd = new Set();
        let activeMuteCount = 0;
        let observer = null;

        function rememberMediaState(media) {
            if (!mediaState.has(media)) {
                mediaState.set(media, {
                    muted: media.muted,
                    volume: media.volume
                });
            }
        }

        function muteMediaElement(media) {
            try {
                rememberMediaState(media);
                media.muted = true;
                media.volume = 0;
            } catch (e) { }
        }

        function muteAllMediaElements() {
            try {
                document.querySelectorAll("audio, video").forEach(muteMediaElement);
            } catch (e) { }
        }

        function restoreAllMediaElements() {
            try {
                document.querySelectorAll("audio, video").forEach(media => {
                    const state = mediaState.get(media);
                    if (!state) {
                        return;
                    }

                    try {
                        media.muted = state.muted;
                        media.volume = state.volume;
                    } catch (e) { }
                });
            } catch (e) { }
        }

        function watchNewMediaElements() {
            if (observer || !document.documentElement || !window.MutationObserver) {
                return;
            }

            observer = new MutationObserver(records => {
                if (activeMuteCount <= 0) {
                    return;
                }

                for (const record of records) {
                    for (const node of record.addedNodes) {
                        if (!node || node.nodeType !== 1) {
                            continue;
                        }

                        if (node.matches?.("audio, video")) {
                            muteMediaElement(node);
                        }

                        node.querySelectorAll?.("audio, video").forEach(muteMediaElement);
                    }
                }
            });

            observer.observe(document.documentElement, {
                childList: true,
                subtree: true
            });
        }

        function trackAudioContextConstructor(name) {
            const NativeAudioContext = window[name];
            if (typeof NativeAudioContext !== "function" || NativeAudioContext.__yandexAdTracked) {
                return;
            }

            function TrackedAudioContext(...args) {
                const context = new NativeAudioContext(...args);
                audioContexts.add(context);
                return context;
            }

            try {
                Object.setPrototypeOf(TrackedAudioContext, NativeAudioContext);
                TrackedAudioContext.prototype = NativeAudioContext.prototype;
                Object.defineProperty(TrackedAudioContext, "__yandexAdTracked", { value: true });
                window[name] = TrackedAudioContext;
            } catch (e) { }
        }

        trackAudioContextConstructor("AudioContext");
        trackAudioContextConstructor("webkitAudioContext");
        watchNewMediaElements();

        window.__muteForAd = function muteForAd() {
            activeMuteCount += 1;

            muteAllMediaElements();

            for (const context of audioContexts) {
                try {
                    if (context.state === "running" && typeof context.suspend === "function") {
                        suspendedForAd.add(context);
                        Promise.resolve(context.suspend()).catch(() => { });
                    }
                } catch (e) { }
            }

            console.log("[AD AUDIO] muted for ad");
        };

        window.__unmuteAfterAd = function unmuteAfterAd() {
            activeMuteCount = Math.max(0, activeMuteCount - 1);

            if (activeMuteCount > 0) {
                return;
            }

            restoreAllMediaElements();

            for (const context of suspendedForAd) {
                try {
                    if (context.state === "suspended" && typeof context.resume === "function") {
                        Promise.resolve(context.resume()).catch(() => { });
                    }
                } catch (e) { }
            }

            suspendedForAd.clear();
            console.log("[AD AUDIO] restored after ad");
        };
    })();

    async function callYandexGameReadyWhenSDKReady(reasonLog) {

        console.warn("[YANDEX READY]");


        if (window.__ysdkLoadingReadySent) {
            return;
        }

        if (window.__ysdkLoadingReadyPending) {
            return;
        }

        window.__ysdkLoadingReadyPending = true;

        console.warn("[YANDEX READY] Target log found, waiting for Yandex SDK:", reasonLog);

        const maxWaitMs = 30000;
        const startTime = Date.now();

        while (Date.now() - startTime < maxWaitMs) {
            try {
                if (!window.ysdk && window.__yandexSDKInitPromise) {
                    const initialized = await Promise.race([
                        window.__yandexSDKInitPromise,
                        wait(100)
                    ]);

                    if (initialized) {
                        window.ysdk = initialized;
                        window.ysdkReady = true;
                        applyYandexSDKLanguage(window.ysdk);
                    }
                }

                if (window.ysdk?.features?.LoadingAPI?.ready) {
                    applyYandexSDKLanguage(window.ysdk);
                    window.ysdk.features.LoadingAPI.ready();

                    window.__ysdkLoadingReadySent = true;
                    window.__ysdkLoadingReadyPending = false;

                    console.log("[YANDEX READY] LoadingAPI.ready() called after log:", reasonLog);
                    return;
                }
            } catch (e) {
                console.warn("[YANDEX READY] LoadingAPI.ready() call failed:", e);
            }

            await wait(100);
        }

        window.__ysdkLoadingReadyPending = false;

        console.warn("[YANDEX READY] Yandex SDK was not ready after timeout:", reasonLog);
    }

    window.callYandexGameReadyWhenSDKReady = callYandexGameReadyWhenSDKReady;

    function notifyYandexGameplay(active) {
        try {
            const gameplayApi = window.ysdk?.features?.GameplayAPI;
            if (active) {
                gameplayApi?.start?.();
            } else {
                gameplayApi?.stop?.();
            }
        } catch (e) {
            console.warn("[YANDEX GAMEPLAY] state update failed:", e);
        }
    }



    const noop = () => { };
    const resolved = (value) => Promise.resolve(value);
    const rejected = (message) => Promise.reject(new Error(message));
    const FULLSCREEN_AD_COOLDOWN_MS = 61000;
    let lastFullscreenAdOpenAt = 0;

    function isDraftMode() {
        try {
            const params = new URLSearchParams(window.location.search);
            const draft = params.get("draft");
            return draft === "true" || draft === "1";
        } catch (e) {
            return false;
        }
    }



    async function getYsdkForAds(maxWaitMs = 10000) {
        const startTime = Date.now();

        while (Date.now() - startTime < maxWaitMs) {
            try {
                if (window.ysdk && window.ysdk.adv) {
                    window.ysdkReady = true;
                    applyYandexSDKLanguage(window.ysdk);
                    return window.ysdk;
                }

                if (window.YaGames && typeof window.YaGames.init === "function") {
                    window.ysdk = await window.YaGames.init();
                    window.ysdkReady = true;
                    applyYandexSDKLanguage(window.ysdk);

                    return window.ysdk;
                }
            } catch (e) {
                console.warn("[YANDEX ADS] YaGames init failed:", e);
            }

            await wait(100);
        }

        return null;
    }



    async function yandexCommercialBreak(onStart) {


        log("commercialBreak()");

        if (isDraftMode()) {
            console.warn("[AD] commercialBreak skipped: draft mode");
            try {
                if (typeof onStart === "function") onStart();
            } catch (e) { }
            return;
        }

        const ysdk = await getYsdkForAds();

        if (!ysdk?.adv?.showFullscreenAdv) {
            console.warn("[AD] Fullscreen ad skipped: ysdk not ready");

            try {
                if (typeof onStart === "function") onStart();
            } catch (e) { }

            return;
        }

        const cooldownLeft = FULLSCREEN_AD_COOLDOWN_MS - (Date.now() - lastFullscreenAdOpenAt);
        if (cooldownLeft > 0) {
            console.warn("[AD] Fullscreen ad skipped: cooldown", {
                cooldownLeftMs: cooldownLeft
            });

            try {
                if (typeof onStart === "function") onStart();
            } catch (e) { }

            return;
        }

        return new Promise((resolve) => {
            let resolvedOnce = false;

            function finish(reason) {
                if (resolvedOnce) return;
                resolvedOnce = true;

                console.log("[AD] commercialBreak finished:", reason);

                try { window.__unmuteAfterAd?.(); } catch (e) { }
                try { window.PokiSDK?.gameplayStart?.(); } catch (e) { }

                resolve();
            }

            try {
                ysdk.adv.showFullscreenAdv({
                    callbacks: {
                        onOpen: function () {
                            console.log("[AD] Fullscreen onOpen");
                            lastFullscreenAdOpenAt = Date.now();

                            try { window.__muteForAd?.(); } catch (e) { }
                            try { window.PokiSDK?.gameplayStop?.(); } catch (e) { }

                            try {
                                if (typeof onStart === "function") onStart();
                            } catch (e) { }
                        },

                        onClose: function (wasShown) {
                            console.log("[AD] Fullscreen onClose", { wasShown });
                            finish("close");
                        },

                        onError: function (error) {
                            console.warn("[AD] Fullscreen onError", error);
                            finish("error");
                        }
                    }
                });
            } catch (err) {
                console.warn("[AD] commercialBreak exception", err);
                finish("exception");
            }
        });
    }

    window.commercialBreak = yandexCommercialBreak;

    async function yandexRewardedBreak() {
        log("rewardedBreak()");

        /* if (isDraftMode()) {
             console.warn("[AD] rewardedBreak skipped: draft mode");
             return false;
         }*/

        const ysdk = await getYsdkForAds();

        if (!ysdk?.adv?.showRewardedVideo) {
            console.warn("[AD] Rewarded ad skipped: ysdk not ready");
            return false;
        }

        return new Promise((resolve) => {
            let rewarded = false;
            let resolvedOnce = false;

            function finish(value, reason) {
                if (resolvedOnce) return;
                resolvedOnce = true;

                console.log("[AD] rewardedBreak finished:", {
                    rewarded: value,
                    reason
                });

                try { window.__unmuteAfterAd?.(); } catch (e) { }
                try { window.PokiSDK?.gameplayStart?.(); } catch (e) { }

                resolve(!!value);
            }

            try {
                ysdk.adv.showRewardedVideo({
                    callbacks: {
                        onOpen: function () {
                            console.log("[AD] Rewarded onOpen");

                            try { window.__muteForAd?.(); } catch (e) { }
                            try { window.PokiSDK?.gameplayStop?.(); } catch (e) { }
                        },

                        onRewarded: function () {
                            console.log("[AD] Rewarded success");
                            rewarded = true;
                        },

                        onClose: function () {
                            console.log("[AD] Rewarded onClose");
                            finish(rewarded, "close");
                        },

                        onError: function (error) {
                            console.warn("[AD] Rewarded onError", error);
                            finish(false, "error");
                        }
                    }
                });
            } catch (err) {
                console.warn("[AD] rewardedBreak exception", err);
                finish(false, "exception");
            }
        });
    }

    window.rewardedBreak = yandexRewardedBreak;

    async function callCommercialBreak(onStart) {
        try {
            return await yandexCommercialBreak(onStart);
        } catch (e) {
            console.warn("P-STUB commercialBreak failed", e);

            try {
                if (typeof onStart === "function") onStart();
            } catch (err) { }

            return;
        }
    }

    async function callRewardedBreak(arg) {
        try {
            return await yandexRewardedBreak(arg);
        } catch (e) {
            console.warn("P-STUB rewardedBreak failed", e);
            return false;
        }
    }

    function displayAd(container, size, onCanDestroy, onDisplayRendered) {
        log("displayAd()", { container, size });

        try {
            if (typeof onDisplayRendered === "function") onDisplayRendered();
        } catch (e) { }

        try {
            if (typeof onCanDestroy === "function") onCanDestroy();
        } catch (e) { }
    }

    const sdk = {
        init(options = {}) {
            log("init()", options);
            window.pokiReady = true;
            window.pokiAdBlock = false;
            return resolved(true);
        },

        initWithVideoHB(options = {}) {
            return this.init(options);
        },

        commercialBreak(onStart) {
            return callCommercialBreak(onStart);
        },

        rewardedBreak(arg) {
            return callRewardedBreak(arg);
        },

        displayAd,
        destroyAd: noop,

        getLeaderboard(id = "default") {
            log("getLeaderboard()", id);

            return resolved({
                id: id,
                getEntries: function () {
                    return resolved([]);
                },
                submitScore: function (score) {
                    log("leaderboard.submitScore()", score);
                    return resolved(true);
                },
                getRanking: function () {
                    return resolved(null);
                }
            });
        },

        shareableURL(data = {}) {
            log("shareableURL()", data);
            return resolved(window.location.href);
        },

        getURLParam(name) {
            const platformParams = {
                "host": window.location.host,
                "hostname": window.location.hostname,
                "origin": window.location.origin,
                "referrer": document.referrer || "",
                "sdk_referrer_url": document.referrer || "",
                "gd_sdk_referrer_url": document.referrer || "",
                "gd_referrer": document.referrer || "",
                "channel": "yandex",
                "platform": "yandex",
                "lang": getYandexLanguage(),
                "language": getYandexLanguage(),
                "locale": getYandexLocale(),
                "iso_lang": getYandexLocale()
            };

            if (Object.prototype.hasOwnProperty.call(platformParams, name)) {
                return platformParams[name];
            }

            return queryParam(`gd${name}`) || queryParam(name) || "";
        },

        getLanguage() {
            applyYandexSDKLanguage(window.ysdk);
            return getYandexLanguage();
        },

        getIsoLanguage() {
            applyYandexSDKLanguage(window.ysdk);
            return getYandexLocale();
        },

        isAdBlocked() {
            return false;
        },

        getUser() {
            log("getUser()");

            return resolved({
                id: "guest",
                username: "Guest",
                name: "Guest",
                avatar: "",
                country: getYandexLanguage(),
                language: getYandexLanguage(),
                locale: getYandexLocale(),
                loggedIn: false
            });
        },

        getToken() {
            log("getToken()");
            return resolved("");
        },


        login() {
            log("login()");

            return resolved({
                id: "guest",
                username: "Guest",
                name: "Guest",
                avatar: "",
                country: getYandexLanguage(),
                language: getYandexLanguage(),
                locale: getYandexLocale(),
                loggedIn: false
            });
        },

        generateScreenshot() {
            log("generateScreenshot()");
            return resolved("");
        },

        measure() {
            // no-op
        },

        captureError(error) {
            try {
                const text = String(
                    error?.stack ||
                    error?.message ||
                    error ||
                    ""
                );

                console.warn("P-STUB captureError:", error);
            } catch (e) {
                console.warn("P-STUB captureError failed:", e);
            }
        },

        customEvent(noun, verb, data = {}) {
            log("customEvent()", noun, verb, data);
        },

        gameInteractive(...args) {
            log("gameInteractive()", ...args);
        },

        gameLoadingFinished(...args) {
            log("gameLoadingFinished()", ...args);
            try {
                window.dispatchEvent(new CustomEvent("soccerreal:game-loaded"));
            } catch (e) {
                console.warn("[YANDEX READY] game-loaded event failed:", e);
            }
        },

        gameLoadingProgress(...args) {
            log("gameLoadingProgress()", ...args);
        },

        gameLoadingStart(...args) {
            log("gameLoadingStart()", ...args);
        },

        gameplayStart(...args) {
            log("gameplayStart()", ...args);
            notifyYandexGameplay(true);
        },

        gameplayStop(...args) {
            log("gameplayStop()", ...args);
            notifyYandexGameplay(false);
        },

        happyTime: noop,

        logError(error) {
            try {
                const text = String(error?.stack || error?.message || error || "");

                if (
                    text.includes("Achievements not loaded") ||
                    text.includes("achievement_loader.lua") ||
                    text.includes("daily_dash") ||
                    text.includes("RESULT_SCRIPT_ERROR")
                ) {
                    console.warn("P-STUB logError suppressed:", text);
                    return;
                }

                console.warn("P-STUB logError:", error);
            } catch (e) {
                console.warn("P-STUB logError suppressed");
            }
        },

        muteAd: noop,

        roundEnd(data = "") {
            log("roundEnd()", data);
        },

        roundStart(data = "") {
            log("roundStart()", data);
        },

        sendHighscore(...args) {
            log("sendHighscore()", ...args);
        },

        setDebug(...args) {
            log("setDebug()", ...args);
        },

        setDebugTouchOverlayController: noop,
        setLogging: noop,
        setPlayerAge: noop,
        setPlaytestCanvas: noop,
        enableEventTracking: noop,

        openExternalLink(url) {
            log("openExternalLink() blocked for platform compliance", url);
        },

        playtestSetCanvas: noop,
        playtestCaptureHtmlOnce: noop,
        playtestCaptureHtmlForce: noop,
        playtestCaptureHtmlOn: noop,
        playtestCaptureHtmlOff: noop,
        movePill: noop,

        showLeaderboard(...args) {
            log("showLeaderboard()", ...args);
            return resolved([]);
        }
    };


    window.PokiSDK = sdk;
    window.pokiReady = true;
    window.pokiAdBlock = false;
    window.pokiMeasureBuildin = false;





    // ================= YANDEX PROMPTS: ярлык на рабочий стол =======  запрос отзыва =================
    (function () {
        if (window.__ygPromptsStarted) return;
        window.__ygPromptsStarted = true;

        const LAUNCH_COUNT_KEY = "yg_launch_count_safe_v1";

        function ygLog(...args) {
            try {
                console.log(
                    "%cYANDEX-PROMPTS:%c",
                    "background:#16a34a;color:#fff;padding:1px 5px;border-radius:3px",
                    "",
                    ...args



                );

                const clean = args.map(a => {
                    if (typeof a === "string") return a;
                    try { return JSON.stringify(a); } catch (e) { return String(a); }
                }).join(" ").trim();

             

            } catch (e) { }
        }

        function wait(ms) {
            return new Promise(resolve => setTimeout(resolve, ms));
        }

        async function getYsdk() {
            for (let i = 0; i < 150; i++) {
                if (window.ysdk) {
                    applyYandexSDKLanguage(window.ysdk);
                    return window.ysdk;
                }
                await wait(100);
            }

            if (window.YaGames && typeof window.YaGames.init === "function") {
                window.ysdk = await window.YaGames.init();
                window.ysdkReady = true;
                applyYandexSDKLanguage(window.ysdk);
                return window.ysdk;
            }

            throw new Error("Yandex SDK not found");
        }

        async function getSafeStorage(ysdk) {
            if (window.__ygSafeStorage) return window.__ygSafeStorage;

            if (!ysdk.getStorage) {
                throw new Error("ysdk.getStorage is not available");
            }

            window.__ygSafeStorage = await ysdk.getStorage();
            return window.__ygSafeStorage;
        }

        function readNumber(storage, key, fallback) {
            try {
                const raw = storage.getItem(key);
                const num = Number(raw);
                return Number.isFinite(num) ? num : fallback;
            } catch (e) {
                return fallback;
            }
        }

        function writeNumber(storage, key, value) {
            try {
                storage.setItem(key, String(value));
            } catch (e) {
                console.warn("[YANDEX-PROMPTS] storage setItem failed:", e);
            }
        }

        async function showShortcutPrompt(ysdk, launchCount) {
            async function attempt(source) {
                try {
                    if (!ysdk.shortcut || typeof ysdk.shortcut.canShowPrompt !== "function") {
                        ygLog("shortcut API not available");
                        return false;
                    }

                    const prompt = await ysdk.shortcut.canShowPrompt();

                    ygLog("shortcut canShowPrompt:", prompt, "source:", source);

                    if (!prompt || !prompt.canShow) {
                        ygLog("shortcut skipped. canShow:", prompt && prompt.canShow, "reason:", prompt && prompt.reason);
                        return false;
                    }

                    const result = await ysdk.shortcut.showPrompt();

                    ygLog("shortcut showPrompt result:", result, "launch:", launchCount, "source:", source);

                    return true;
                } catch (e) {
                    console.warn("[YANDEX-PROMPTS] shortcut failed:", e);
                    return false;
                }
            }

            const shownNow = await attempt("auto");

            if (shownNow) return true;

            // Иногда такие окна лучше вызываются после действия пользователя.
            // Поэтому на 3/6/9 запуске попробуем ещё раз после первого клика/тапа.
            if (!window.__ygShortcutClickRetryArmed) {
                window.__ygShortcutClickRetryArmed = true;

                const retryAfterUserAction = async function () {
                    document.removeEventListener("pointerdown", retryAfterUserAction, true);
                    document.removeEventListener("touchstart", retryAfterUserAction, true);
                    document.removeEventListener("click", retryAfterUserAction, true);

                    window.__ygShortcutClickRetryArmed = false;

                    await attempt("user-action");
                };

                document.addEventListener("pointerdown", retryAfterUserAction, true);
                document.addEventListener("touchstart", retryAfterUserAction, true);
                document.addEventListener("click", retryAfterUserAction, true);

                ygLog("shortcut retry armed: waiting for user click/tap");
            }

            return false;
        }

        async function showReviewPrompt(ysdk, launchCount) {
            try {
                if (!ysdk.feedback || typeof ysdk.feedback.canReview !== "function") {
                    ygLog("feedback API not available");
                    return false;
                }

                const review = await ysdk.feedback.canReview();
                ygLog("review canReview:", review);

                if (review && review.value) {
                    const result = await ysdk.feedback.requestReview();
                    ygLog("review requestReview result:", result, "launch:", launchCount);
                    return true;
                }

                ygLog("review skipped:", review && review.reason);
                return false;
            } catch (e) {
                console.warn("[YANDEX-PROMPTS] review failed:", e);
                return false;
            }
        }

        async function processYandexPrompts() {
            try {
                const ysdk = await getYsdk();
                const storage = await getSafeStorage(ysdk);

                const oldCount = readNumber(storage, LAUNCH_COUNT_KEY, 0);
                const launchCount = oldCount + 1;

                writeNumber(storage, LAUNCH_COUNT_KEY, launchCount);

                window.__ygLaunchCount = launchCount;

                ygLog("old launch count:", oldCount);
                ygLog("new launch count:", launchCount);

                let shortcutShown = false;

                // Каждый 3-й запуск: 3, 6, 9, 12...
                if (launchCount > 0 && launchCount % 3 === 0) {
                    shortcutShown = await showShortcutPrompt(ysdk, launchCount);
                }

                // 5-й запуск и выше.
                // Если на этом же запуске уже показали ярлык, отзыв не показываем.
                if (launchCount >= 5 && !shortcutShown) {
                    await showReviewPrompt(ysdk, launchCount);
                }
            } catch (e) {
                console.warn("[YANDEX-PROMPTS] process failed:", e);
            }
        }

        window.__ygGetPromptStatsForTest = async function () {
            const ysdk = await getYsdk();
            const storage = await getSafeStorage(ysdk);

            const count = readNumber(storage, LAUNCH_COUNT_KEY, 0);

            const result = {
                key: LAUNCH_COUNT_KEY,
                launchCount: count
            };

            console.log("[YANDEX-PROMPTS] stats:", result);
            return result;
        };

        window.__ygResetPromptsForTest = async function () {
            const ysdk = await getYsdk();
            const storage = await getSafeStorage(ysdk);

            writeNumber(storage, LAUNCH_COUNT_KEY, 0);
            window.__ygLaunchCount = 0;

            console.log("[YANDEX-PROMPTS] launch counter reset");
        };

        window.__ygSetLaunchCountForTest = async function (value) {
            const ysdk = await getYsdk();
            const storage = await getSafeStorage(ysdk);

            const num = Number(value) || 0;

            writeNumber(storage, LAUNCH_COUNT_KEY, num);
            window.__ygLaunchCount = num;

            console.log("[YANDEX-PROMPTS] launch counter set:", num);
        };

        window.__ygForceShortcutForTest = async function () {
            const ysdk = await getYsdk();
            return await showShortcutPrompt(ysdk, window.__ygLaunchCount || 0);
        };

        window.__ygForceReviewForTest = async function () {
            const ysdk = await getYsdk();
            return await showReviewPrompt(ysdk, window.__ygLaunchCount || 0);
        };

        // Do not show platform prompts automatically. They must be tied to a
        // deliberate product moment and can be triggered through this hook.
        window.__ygProcessPrompts = processYandexPrompts;
    })();
    // ================= /YANDEX PROMPTS =================


    log("stub loaded");
})();
