/**
{
  "name": "SDK_GDPR_TRACKING",
  "message": "Not set",
  "status": "warning"
}

{
    "name": "SDK_GDPR_TARGETING",
    "message": "Not set",
    "status": "warning"
}

{
    "name": "SDK_GDPR_THIRD_PARTY",
    "message": "Not set",
    "status": "warning"
}

{
    "name": "SDK_READY",
    "message": "Everything is ready.",
    "status": "success"
}

{
    "name": "SDK_ERROR",
    "message": "Blocked: analytics disabled (self-hosted)",
    "status": "error"
}

*/

gdsdk= function() {
  // ***** UTILS *****
  function loadJS(FILE_URL, callback) {
    let scriptEle = document.createElement("script");
  
    scriptEle.setAttribute("src", FILE_URL);
    scriptEle.setAttribute("type", "text/javascript");
    scriptEle.setAttribute("async", true);
  
    document.body.appendChild(scriptEle);
    
    // Success
    scriptEle.addEventListener("load", () => {
      console.log("--fx--gdsdk--loadJS Done--");
      callback(true);
    });
    
     // Error
    scriptEle.addEventListener("error", () => {
      console.log("--fx--gdsdk--loadJS Error--");
      callback(false);
    });
  }

  // ***** INIT *****
  this.getSession= function() {
    return new Promise((resolve, reject)=> {
      resolve(true);
    });
  };
  
  // ***** ADS *****
  this.AdType= {
    "Rewarded": "rewarded",
    "Interstitial": "interstitial",
    "Preroll": "interstitial",
    "Midroll": "interstitial",
    "Display": "display"
  };

   this.Interstitial= function() {
    console.log("--gdsdk--Interstitial--", arguments);
  };

  this.preloadAd= function() {
    console.log("--gdsdk--preloadAd--");
    window.GD_OPTIONS.onEvent({
      "name": "SDK_READY",
      "message": "Everything is ready.",
      "status": "success"
    });
    return new Promise((resolve, reject)=> {
      resolve(true);
    });
  }
  
  this.cancelAd= function() {
    return new Promise((resolve, reject)=> {
      resolve(true);
    });
  };
  
  this.showAd= function (adType) {
    // Self-hosted: no external ad files. Grant the reward / resume immediately.
    console.log("--gdsdk--showAd-- (self-hosted, no external ad)", adType);
    if (adType== "rewarded") {
      return new Promise((resolve, reject)=> {
        window.GD_OPTIONS.onEvent({
          name: "SDK_REWARDED_WATCH_COMPLETE",
          message: "Rewarded",
          status: "success",
        });
        window.GD_OPTIONS.onEvent({
          name: "SDK_GAME_START",
          message: "No Message",
        });
        resolve(true);
      });
    } else {
      return new Promise((resolve, reject)=> {
        window.GD_OPTIONS.onEvent({
          name: "SDK_GAME_START",
          message: "No Message",
        });
        resolve(true);
      });
    }
  };

  this.showBanner= function() {
    // Self-hosted: no external ad files. Resume the game immediately.
    console.log("--gdsdk--showBanner-- (self-hosted, no external ad)");
    return new Promise((resolve, reject)=> {
      window.GD_OPTIONS.onEvent({
        name: "SDK_GAME_START",
        message: "Reward Skip!",
      });
      resolve(true);
    });
  };

  // ***** EVENTS & LOGS *****
  this.sendEvent= function() {
    console.log("--gdsdk--sendEvent--", arguments);
  }
  
  this.openConsole= function() {
    console.log("--gdsdk--openConsole--", arguments);
  };

  this.leaderboard= {
    "addScore": function() {

    },
    "show": function() {
    }
  };

  try {
    window.GD_OPTIONS.onEvent({
      "name": "SDK_READY",
      "message": "Everything is ready.",
      "status": "success"
    });  
  } catch (e) {}  
};

gdsdk= new gdsdk();

xlocation= new Proxy(location, {
  get: function(target, property, receiver) {
    console.log("--fx--xlocation--get--property--", property);
    let targetObj = target[property];
    if (typeof targetObj == "function") {
      return (...args) => target[property].apply(target, args);
    } else {
      if (property== "host" || property=="hostname") {
        return "localhost";
      }
      if (property== "href") {
        return "https://localhost/";
      }
      if (property== "origin") {
        return "https://localhost/";
      }
      return targetObj;
    }
  },
  set: function(target, property, receiver) {
    console.log("--fx--xlocation--set--property--", property, receiver);
    return true;
  }
});

xwindow = new Proxy(window, {
  get: function(target, property, receiver) {
    // console.log("--fx--xWindow--property--", property, receiver);    
    if (typeof target[property] == "function") {
      return (...args) => target[property].apply(target,args);
    } else {
      if (property== "location") {
        return target["xlocation"];        
      }
      // console.log("--fx--xwindow--targetObj--", targetObj);
      return target[property];
    }
  }
});

// NOTE (self-hosted): the old op3n override that hijacked every in-game URL
// open to an external ad portal has been REMOVED entirely. No browser code path in
// this game reaches window.op3n (GoToURLWindow is never called by any event;
// GoToURL's Cordova branch never runs in a browser; InvokeDownload only falls
// back to op3n where the anchor download attribute is undefined).