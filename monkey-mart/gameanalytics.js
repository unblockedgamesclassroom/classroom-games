/* Local no-op stub for the GameAnalytics JS SDK.
 * The original page loaded GameAnalytics.js from its old host; that file is
 * gone, and the Defold glue (MonkeyMart_wasm.js) calls
 * gameanalytics.GameAnalytics.* during startup. Without it the engine
 * crashes on first analytics call ("gameanalytics is not defined").
 * This stub implements the full method surface the glue calls as no-ops
 * (no network, no tracking, fully self-hosted). Return values match the
 * SDK contract: remote-config getters return the default/empty value,
 * isRemoteConfigsReady() returns false. */
window.gameanalytics = window.gameanalytics || {};
(function () {
    var noop = function () {};
    var GA = {
        addBusinessEvent: noop,
        addDesignEvent: noop,
        addErrorEvent: noop,
        addProgressionEvent: noop,
        addResourceEvent: noop,
        configureAvailableCustomDimensions01: noop,
        configureAvailableCustomDimensions02: noop,
        configureAvailableCustomDimensions03: noop,
        configureAvailableResourceCurrencies: noop,
        configureAvailableResourceItemTypes: noop,
        configureBuild: noop,
        configureGameEngineVersion: noop,
        configureSdkGameEngineVersion: noop,
        configureUserId: noop,
        endSession: noop,
        getRemoteConfigsContentAsString: function () { return ""; },
        getRemoteConfigsValueAsString: function (key, defaultValue) { return defaultValue; },
        addRemoteConfigsListener: noop,
        initialize: noop,
        isRemoteConfigsReady: function () { return false; },
        setCustomDimension01: noop,
        setCustomDimension02: noop,
        setCustomDimension03: noop,
        setEnabledInfoLog: noop,
        setEnabledVerboseLog: noop,
        setEnabledEventSubmission: noop,
        setEnabledManualSessionHandling: noop,
        startSession: noop
    };
    window.gameanalytics.GameAnalytics = GA;
})();
