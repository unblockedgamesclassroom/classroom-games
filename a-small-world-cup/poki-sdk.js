// Local no-op stand-in for the Poki SDK. The game calls these hooks during
// loading and play; this stub answers them locally with no network and no ads.
window.PokiSDK = {
  init: function () { return Promise.resolve(); },
  gameLoadingStart: function () {},
  gameLoadingProgress: function (p) {},
  gameLoadingFinished: function () {},
  gameplayStart: function () {},
  gameplayStop: function () {},
  happyTime: function (x) {},
  commercialBreak: function () { return Promise.resolve(); },
  rewardedBreak: function () { return Promise.resolve(false); }
};
