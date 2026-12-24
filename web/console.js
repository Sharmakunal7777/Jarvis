const $=s=>document.querySelector(s), put=(s,v)=>$(s).textContent=v;
let statusData={}, level=0, energy=0, pending=null, state='', online=false;
const dialog=$('dialog'), log=$('#log');
function subtitle(text){
    put('#subtitle',text);
    $('#subtitle').classList.toggle('reply',text.length>28);
}
function add(role,text){
    if(!log.children.length)log.textContent='';
    const row=document.createElement('p'), title=document.createElement('small');
    title.textContent=role;
    row.append(title,document.createTextNode('\n'+text));
    log.prepend(row);
}
function review(p){
    pending=p;
    if(!p){dialog.close();return;}
    put('#tool',p.name);put('pre',JSON.stringify(p.args,null,2));
    if(!dialog.open)dialog.showModal();
}
async function post(action,data={}){
    try{
        const r=await fetch('/api/'+action,{method:'POST',headers:{'Content-Type':'application/json','X-Jarvis':'1'},body:JSON.stringify(data)});
        if(!r.ok)subtitle((await r.json()).detail);
        await refresh();
    }catch{subtitle('Local service unreachable')}
}
function showState(s){
    state=s;
    put('#state',s==='idle'?(statusData.mic&&!statusData.muted?'Wake word active':'Keyboard ready'):s);
}
async function refresh(){
    try{
        let d=await (await fetch('/api/status')).json();
        statusData=d;
        if(d.demo){put('#link','Demo mode');return}
        put('#link','Local session');
        put('#model',d.online?'Llama 3.2 · 3B':'Waiting for Ollama');
        put('#device',d.device.toUpperCase());
        put('#mic',d.muted?'Microphone off':d.mic||d.error||'Opening microphone…');
        put('#owner',d.enrolled?'Enrolled':'Not enrolled');
        put('#mute',d.muted?'Enable mic':'Mute mic');
        put('#voice',d.voice?'Voice on':'Voice off');
        if(!online&&d.last)subtitle(d.last.answer);
        if(d.muted && $('#subtitle').textContent.startsWith('Say'))subtitle('Microphone off');
        if(!d.muted && $('#subtitle').textContent==='Microphone off')subtitle('Say “Hey Jarvis”');
        online=true;showState(d.state);review(d.pending);
        $('#meters').innerHTML=[['CPU',d.cpu,'%'],['RAM',d.ram,'%'],['VRAM',d.gpu,' GB']].map(([n,v,u])=>'<div>'+n+'<b>'+v+u+'</b><i style="--v:'+Math.min(100,u==='%'?v:v*100/6)+'%"></i></div>').join('');
    }catch{online=false;put('#link','Disconnected');showState('Offline')}
}
function connect(){
    const ws=new WebSocket('ws://'+location.host+'/ws');
    ws.onclose=()=>setTimeout(connect,1600);
    ws.onmessage=e=>{
        const {channel:c,text:t,value,pending:p}=JSON.parse(e.data);
        if(c==='level')level=value;
        if(c==='state'){showState(t);if(t==='listening')subtitle('Listening…')}
        if(c==='approval')review(p);
        if(['user','partial','draft','reply','notice','tool'].includes(c))subtitle(t);
        if(['user','reply','notice','tool'].includes(c))add(c==='reply'?'Jarvis':c,t);
    };
}
for(const id of ['mute','wake','cancel','voice'])$('#'+id).onclick=()=>post(id);
$('#orb').onclick=()=>post('wake');
$('#compact').onclick=()=>{
    if(document.pictureInPictureEnabled && window.documentPictureInPicture&&!document.body.classList.contains('mini')){
        window.documentPictureInPicture.requestWindow({width:420,height:540}).then(w=>{
            const frame=w.document.createElement('iframe');
            frame.src='/?mini';frame.style='position:fixed;inset:0;border:0;width:100%;height:100%';w.document.body.append(frame);
        }).catch(()=>window.open('/?mini','jarvis','width=440,height=540'));
    }else if(location.search)window.open('/','_blank');
    else window.open('/?mini','jarvis','width=440,height=540');
};
if(location.search){document.body.classList.add('mini');put('#compact','Full view')}
for(const b of document.querySelectorAll('[data-q]'))b.onclick=()=>post('ask',{text:b.dataset.q});
$('form').onsubmit=e=>{e.preventDefault();const input=$('input');if(input.value.trim())post('ask',{text:input.value});input.value=''};
for(const id of ['yes','no'])$('#'+id).onclick=()=>post('confirm',{id:pending.id,yes:id==='yes'});
document.onkeydown=e=>{if(e.key==='Escape')post('cancel');if(e.ctrlKey&&e.code==='Space'){e.preventDefault();post('wake')}};
setInterval(()=>put('time',new Date().toLocaleTimeString()),1000);
refresh();setInterval(refresh,2200);connect();

// Perspective projection of a rotating, deforming sphere. Depth controls filament luminance.
const canvas=$('canvas'),g=canvas.getContext('2d'),tau=2*Math.PI,{sin,cos}=Math;
let last=0;
const stars=Array.from({length:270},()=>[Math.random(),Math.random(),Math.random()]);
function draw(now){
    requestAnimationFrame(draw);
    if(now-last<33)return;
    last=now;
    const w=canvas.clientWidth,h=canvas.clientHeight,d=Math.min(devicePixelRatio,1.5);
    if(!w||!h)return;
    if(canvas.width!==Math.floor(w*d)||canvas.height!==Math.floor(h*d)){canvas.width=w*d;canvas.height=h*d}
    g.setTransform(d,0,0,d,0,0);g.clearRect(0,0,w,h);
    energy+=(level-energy)*.19;level*=.88;
    const t=matchMedia('(prefers-reduced-motion: reduce)').matches?0:now*.00048;
    const r=Math.min(w*.274,h*.357)*(1+.025*sin(t*3)+.105*energy);
    const hue=state==='listening'?155:state==='thinking'?266:state==='speaking'?190:198;
    g.globalCompositeOperation='lighter';
    for(const [x,y,a] of stars){
        g.fillStyle='rgba(126,202,255,'+a*(.32+.23*sin(t*3+x*100))+')';
        g.fillRect(w*x,h*y,1.7*a,1.7*a);
    }
    g.translate(w/2,h*.505);
    let halo=g.createRadialGradient(0,0,0,0,0,r*1.43);
    for(const [v,a] of [[0,.12],[.68,.22],[.72,.11],[1,0]])halo.addColorStop(v,'hsla('+hue+',100%,52%,'+a+')');
    g.fillStyle=halo;g.fillRect(-2*r,-2*r,4*r,4*r);
    for(let j=0;j<3;j++){
        g.save();g.rotate(j===0?0:-.44+j*.13);
        g.scale(1,j===0?1:.34+j*.045);
        g.strokeStyle='#66dfff51';g.lineWidth=.8;
        g.setLineDash(j===0?[1,5]:[]);
        g.beginPath();g.arc(0,0,r*(j===0?1.24:1.46+j*.13),0,tau);g.stroke();
        let phase=t*(j+1)*.6+2*j;
        g.setLineDash([]);g.strokeStyle='#8eeaffb0';g.lineWidth=2;
        g.beginPath();g.arc(0,0,r*(j===0?1.24:1.46+j*.13),phase,phase+.26);g.stroke();g.restore();
    }
    for(let i=0;i<86;i++){
        const b=(i/85-.5)*Math.PI, q=sin(b),p=cos(b);
        g.beginPath();
        for(let k=0;k<=152;k++){
            const a=k*tau/152+t*.3;
            let f=1+(.058+energy*.13)*sin(5*a+3*b-t*2)*p+.036*cos(8*b+t*2+2*a);
            let x=p*cos(a)*f,y=q*f+.17*sin(2*a+t+4*b)*p,z=p*sin(a)*f;
            let tilt=.53+.22*sin(t),Y=y*cos(tilt)-z*sin(tilt),Z=y*sin(tilt)+z*cos(tilt);
            const scale=r*4/(4-Z);
            let X=(x*.94+Y*.342)*scale,V=(Y*.94-x*.342)*scale;
            if(k===0)g.moveTo(X,V);else g.lineTo(X,V);
            if(k%2===0&&Z>0){
                g.fillStyle='hsla('+(hue+40*q)+',100%,76%,'+(.18+.55*Z)+')';
                g.fillRect(X,V,1.3,1.3);
            }
        }
        g.strokeStyle='hsla('+(hue+41*q)+',100%,64%,'+(.19+.18*cos(11*b+t))+')';
        g.lineWidth=.95;g.stroke();
    }
}
requestAnimationFrame(draw);
