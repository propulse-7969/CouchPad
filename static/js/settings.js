const defaults={theme:'auto',haptics:'light',volume:.12,leftMode:'floating',rightMode:'fixed',deadzone:.08,curve:'linear',triggerMode:'analog',triggerStart:.15,stickClick:'button',mirror:false,size:'M',opacity:1,sensitivity:3,debug:false,liveKeyboard:true,
 tapClick:true,tapDrag:true,scrollSpeed:1,naturalScroll:true,threeSwipe:'apps',fourSwipe:'desktops',threeTap:'search'};
let saved={};try{saved=JSON.parse(localStorage.getItem('couchpad-settings')||'{}')}catch{}
export const settings={...defaults,...saved};
const percent=v=>Math.round(v*100)+'%';
// [title, options, formatter]: string list = segmented choice, [min,max,step] = slider, false = switch.
const groups=[
 ['Display',{theme:['Theme',['auto','light','dark']]}],
 ['Feel',{haptics:['Vibration',['off','light','strong']],volume:['Click sound',[0,1,.01],v=>v?percent(v):'Off']}],
 ['Sticks',{leftMode:['Left stick',['fixed','floating']],rightMode:['Right stick',['fixed','floating']],deadzone:['Deadzone',[0,.4,.01],percent],curve:['Response',['linear','exponential']],stickClick:['L3 / R3',['button','double-tap']]}],
 ['Triggers',{triggerMode:['Triggers',['analog','digital']],triggerStart:['First touch',[0,1,.05],percent]}],
 ['Layout',{mirror:['Left-handed',false],size:['Button size',['S','M','L']],opacity:['Opacity',[.3,1,.05],percent]}],
 ['Touchpad',{sensitivity:['Pointer speed',[.2,3,.1],v=>v.toFixed(1)+'×'],tapClick:['Tap to click',false],tapDrag:['Tap and drag',false],scrollSpeed:['Scroll speed',[.2,3,.1],v=>v.toFixed(1)+'×'],naturalScroll:['Natural scrolling',false],debug:['Show touches',false]}],
 ['Gestures',{threeSwipe:['3-finger swipe',['apps','desktops','off']],fourSwipe:['4-finger swipe',['apps','desktops','off']],threeTap:['3-finger tap',['search','middle','off']]}],
 ['Keyboard',{liveKeyboard:['Live typing',false]}]
];
const words={exponential:'Curved','double-tap':'Double-tap'};
const word=v=>words[v]??v[0].toUpperCase()+v.slice(1);
function save(key,value){settings[key]=value;try{localStorage.setItem('couchpad-settings',JSON.stringify(settings))}catch{}applySettings();document.dispatchEvent(new CustomEvent('couchpad:settings',{detail:{key,value}}))}
function control(key,title,options,format){
 const row=document.createElement('div'),name=document.createElement('span');
 row.className='setting';name.className='setting-name';name.id='setting-'+key;name.textContent=title;row.append(name);
 if(options===false){
  const input=document.createElement('input');input.type='checkbox';input.className='switch';input.checked=settings[key];input.setAttribute('aria-labelledby',name.id);
  input.addEventListener('change',()=>save(key,input.checked));row.append(input);
 }else if(typeof options[0]==='string'){
  const group=document.createElement('div');group.className='segmented';group.setAttribute('role','radiogroup');group.setAttribute('aria-labelledby',name.id);
  for(const value of options){const label=document.createElement('label'),input=document.createElement('input'),text=document.createElement('span');input.type='radio';input.name=key;input.value=value;input.checked=settings[key]===value;input.addEventListener('change',()=>save(key,value));text.textContent=word(value);label.append(input,text);group.append(label)}
  row.append(group);
 }else{
  const wrap=document.createElement('div'),input=document.createElement('input'),output=document.createElement('output');
  wrap.className='range';input.type='range';[input.min,input.max,input.step]=options;input.value=settings[key];input.setAttribute('aria-labelledby',name.id);
  const show=()=>{output.textContent=format(Number(input.value));input.style.setProperty('--fill',(input.value-input.min)/(input.max-input.min)*100+'%')};
  input.addEventListener('input',()=>{show();save(key,Number(input.value))});show();wrap.append(input,output);row.append(wrap);
 }
 return row;
}
const darkQuery=matchMedia('(prefers-color-scheme: dark)');
export const isDark=()=>settings.theme==='dark'||(settings.theme==='auto'&&darkQuery.matches);
function applyTheme(){
 document.documentElement.dataset.theme=settings.theme;
 const dark=isDark();
 document.querySelector('meta[name=theme-color]')?.setAttribute('content',dark?'#16171a':'#eeeeea');
 const toggle=document.querySelector('#theme-toggle');
 if(toggle){toggle.querySelector('use').setAttribute('href',dark?'#i-sun':'#i-moon');toggle.setAttribute('aria-label',dark?'Switch to light theme':'Switch to dark theme')}
}
darkQuery.addEventListener('change',applyTheme);
// The header button flips between light and dark; Settings also offers Auto (follow the phone).
export function setTheme(value){save('theme',value);for(const input of document.querySelectorAll('input[name=theme]'))input.checked=input.value===value}
export function applySettings(){applyTheme();document.body.classList.toggle('mirror',settings.mirror);document.documentElement.style.setProperty('--scale',({S:.85,M:1,L:1.15})[settings.size]);document.documentElement.style.setProperty('--opacity',settings.opacity)}
export function initSettings(onOpen){
 const panel=document.querySelector('#settings'),fields=document.querySelector('#settings-fields');
 for(const [heading,entries] of groups){const group=document.createElement('section'),title=document.createElement('h3');group.className='setting-group';title.textContent=heading;group.append(title);for(const [key,[label,options,format]] of Object.entries(entries))group.append(control(key,label,options,format));fields.append(group)}
 document.querySelector('#settings-open').onclick=()=>{onOpen();panel.showModal()};
 applySettings();
}