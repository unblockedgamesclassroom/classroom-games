
function addCss(){
  const e = document.createElement('style');
  e.innerHTML = ` .iframeClose {
    position: fixed;
    left: 5px;
    top: 500px;
    background: url(back-home.png) no-repeat 50%;
    background-size: cover;
    width: 51px;
    height: 51px;
    display: none;
    z-index: 10;
    cursor: pointer;
  }
  .iframeClose.active {
    display: block;
  }`;  
  document.getElementsByTagName('head')[0].appendChild(e);
}

function addBtnHome(){
  // Portal "back home" button removed: it navigated the player to an
  // external portal home page. Self-hosted build: no external
  // home button is injected.
  return;
}

window.addEventListener('load', function() {
  addCss();
  addBtnHome();
  var btn = document.getElementById("iframeClose");
  if (btn) { btn.addEventListener("click", returnHome); }
});

function returnHome(){
  if(window.hold == true){
    return;
  }
  // External portal navigation removed (was: location.href to the
  // portal home page). No-op: the game stays on this site.
  return;
}