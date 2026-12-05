export async function updateOrientation(mode,started){
 if(!started)return;
 try{if(mode==='gamepad')await screen.orientation?.lock?.('landscape');else screen.orientation?.unlock?.()}catch{}
 // A lock can finish after the user switches tabs.
 if(document.body.dataset.mode!=='gamepad'){try{screen.orientation?.unlock?.()}catch{}}
}
