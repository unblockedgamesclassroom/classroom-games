// Local Poki SDK stub: original loader queued init() waiting for
// poki-sdk-core-*.js which is not hosted here (404), so PokiUnitySDK
// never initialized and the game stalled on the tip/LOADING screen.
(function(){
  var noop=function(){};
  var resolve=function(v){return function(){return Promise.resolve(v)}};
  window.PokiSDK={
    init:resolve(),initWithVideoHB:resolve(),
    commercialBreak:resolve(),rewardedBreak:resolve(false),
    displayAd:resolve(),destroyAd:noop,
    gameLoadingStart:noop,gameLoadingProgress:noop,gameLoadingFinished:noop,
    gameInteractive:noop,gameplayStart:noop,gameplayStop:noop,
    roundStart:noop,roundEnd:noop,happyTime:noop,
    setDebug:noop,setPlayerAge:noop,customEvent:noop,
    getURLParam:function(){return null},
    getLeaderboard:resolve({}),sendHighscore:noop,
    togglePlayerAdvertisingConsent:noop,toggleNonPersonalized:noop,
    setConsentString:noop,logError:noop,muteAd:noop,
    disableProgrammatic:noop,setDebugTouchOverlayController:noop
  };
  window.PokiSDK_OK=true;
})();
