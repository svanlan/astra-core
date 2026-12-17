// Fixed 60 Hz simulation, feet as the actor origin. No DOM, Qt or wall clock.
function jensenGame(worlds,build,makeSave,makeInput,host) {
    const levels=[]
    worlds.forEach(function(w,i){w.levels.forEach(function(l){l.world=i;levels.push(l)})})
    const save=makeSave(host.read,host.write,levels)
    const g={worlds:worlds,levels:levels,save:save,mode:"map",index:0,time:0,muted:false}
    while(g.index+1<levels.length && save.open(g.index+1))g.index++
    const input=makeInput(action)
    g.input=input
    let last=-1, debt=0, trail=[], main=null, entry=null
    function sound(k){if(!g.muted)host.sound(k)}
    function mode(name) {
        g.mode=name
        input.reset()
        host.music(name==="play" && !g.muted ? g.theme : -1)
    }
    function message(s,n){g.note=s;g.timer=n||115}
    function burst(x,y,color,n) {
        for(let i=0;i<n;i++)g.fx.push({x:x,y:y,vx:Math.cos(i*2.4)*(1+i%3),
            vy:-1-i%4,life:20+i%8,color:color})
    }
    function spawn(x,y) {
        g.p={x:x,y:y,vx:0,vy:0,dir:1,grace:6,queue:0,inv:65,hp:3,shield:false,magnet:0}
        g.camera=Math.max(0,Math.min(x-115,g.stage.width-384))
        trail=[]
        g.dog={x:x-22,y:y,dir:1}
        g.fx=[]
    }
    function start(i) {
        if(!levels[i] || !save.open(i))return
        g.index=i
        g.level=levels[i]
        g.world=g.level.world
        g.theme=worlds[g.world].theme
        g.stage=build(g.level)
        main=null
        g.count=0
        g.bone=false
        g.tick=0
        g.retry=0
        g.flag=false
        spawn(44,g.stage.ground)
        mode("play")
        message(g.level.name)
    }
    function action(k) {
        if(k==="mute"){g.muted=!g.muted;host.music(!g.muted && g.mode==="play"?g.theme:-1);return}
        if(g.mode==="map"){
            if(k==="pause"){host.exit();return}
            if(k==="jump" || k==="up"){start(g.index);return}
            const page=Math.floor(g.index/9)*9
            if(k==="prev" || k==="next"){
                const first=page+(k==="prev"?-9:9)
                if(levels[first] && save.open(first))g.index=first
            }
            if(k.slice(0,5)==="world"){
                let first=page+Number(k.slice(5))*3
                if(!save.open(first)){sound("hurt");return}
                while(first%3<2 && save.open(first+1))first++
                start(first)
            }
            if(k.slice(0,4)==="pick"){
                const i=page+Number(k.slice(4))
                if(save.open(i))start(i)
                else sound("hurt")
            }
            if(k==="left" || k==="right"){
                const i=g.index+(k==="left"?-1:1)
                if(levels[i] && save.open(i)){g.index=i;sound("gem")}
            }
            return
        }
        if(g.mode==="play"){
            if(k==="pause")mode("pause")
            if(k==="jump" || k==="up")g.p.queue=8
            return
        }
        if(k==="map" || k==="down"){mode("map");return}
        if(k==="retry"){start(g.index);return}
        if(k==="jump" || k==="pause" || k==="up"){
            if(g.mode==="pause")mode("play")
            else if(g.index===levels.length-1)mode("map")
            else start(g.index+1)
        }
    }
    function cellar() {
        main=g.stage
        entry={x:g.p.x,y:g.p.y,shield:g.p.shield,magnet:g.p.magnet}
        g.stage={width:384,floors:[{x:0,y:163,w:384,ground:true},{x:117,y:119,w:76},
            {x:218,y:82,w:78}],foes:[],items:[{x:256,y:63,kind:"bone"},
            {x:151,y:99,kind:"gem"}],goal:348}
        spawn(40,163)
        message("Digger found a hidden den!")
        sound("flag")
    }
    function leaveDen(){
        g.stage=main
        main=null
        spawn(entry.x,entry.y)
        g.p.shield=entry.shield
        g.p.magnet=entry.magnet
        message("Golden bone found!")
    }
    function hurt(fall) {
        const p=g.p
        if(g.retry || (!fall && p.inv))return
        sound("hurt")
        if(!fall && p.shield){p.shield=false;p.inv=90;return}
        if(fall || --p.hp<=0){g.retry=42;message("Try again!",42);return}
        p.inv=100
        p.vx=-p.dir*2.8
        p.vy=-3.4
        p.floor=null
    }
    function fight(p,oldY) {
        for(const f of g.stage.foes){
            if(!f.hp)continue
            const b=f.boss, t=g.tick, w=b?21:9, h=b?31:15
            if(f.cool)f.cool--
            let speed=.55+g.theme*.1
            if(b){
                const phase=t%160
                if(g.theme===0)f.y=f.base-Math.max(0,Math.sin(phase*Math.PI/80))*27
                if(g.theme===1){speed=phase<40?0:phase<98?2.6:.65;f.warn=phase<40}
                if(g.theme===2)f.y=f.base-(1+Math.sin(t*.055))*16
            } else if(g.theme===2)f.y=f.base-8-8*Math.sin(t*.055+f.lo)
            f.x+=speed*f.dir
            if(f.x<f.lo || f.x>f.hi)f.dir=f.x<f.lo?1:-1
            if(f.cool || Math.abs(p.x-f.x)>w+6 || p.y<f.y-h || p.y-21>f.y)continue
            if(p.vy>=0 && oldY<=f.y-h+10){
                f.hp--
                f.cool=38
                p.vy=-5.9
                p.floor=null
                p.inv=32
                sound("bounce")
                burst(f.x,f.y-h,"#fff39b",12)
                if(b && !f.hp)message("The gate is open!")
            } else hurt(false)
        }
    }
    function step(){
        g.time++
        if(g.mode!=="play")return
        if(g.timer)g.timer--
        if(g.tick===116 && !g.timer && g.index===0)message("Tap jump again in air!",150)
        const s=g.stage,p=g.p
        if(g.retry){
            if(!--g.retry){
                const cp=g.flag?s.checkpoint:null
                spawn(cp?cp.x:44,cp?cp.y:s.ground)
            }
            return
        }
        g.tick++
        for(const f of s.floors){
            if(!f.lift)continue
            const old=f.x, l=f.lift
            f.x=l[0]+l[2]*Math.sin(g.tick*.035)
            f.y=l[1]+l[3]*Math.sin(g.tick*.04)
            if(p.floor===f){p.x+=f.x-old;p.y=f.y}
        }
        const dir=Number(input.held("right"))-Number(input.held("left"))
        if(dir)p.dir=dir
        p.vx+=(dir*2.35-p.vx)*(dir ? .29 : .4)
        if(p.inv)p.inv--
        if(p.magnet)p.magnet--
        if(p.floor){p.grace=7;p.bounce=true}
        else if(p.grace)p.grace--
        // A second tap calls Digger for one mid-air rescue per jump.
        if(p.queue && (p.grace || (p.bounce && p.vy>=-2.5))){
            const rescue=!p.grace
            if(rescue)p.bounce=false
            p.queue=p.grace=0
            p.vy=rescue ? -5.1 : -6.35
            p.floor=null
            sound(rescue?"bounce":"jump")
            burst(p.x,p.y,rescue?"#83ffff":"#fff5c7",rescue?12:4)
        }
        if(p.queue)p.queue--
        const oldY=p.y
        p.x=Math.min(s.width-9,Math.max(9,p.x+p.vx))
        p.vy=Math.min(7,p.vy+(p.vy<0 && !(input.held("jump")||input.held("up")) ? .5 : .27))
        p.y+=p.vy
        p.floor=null
        for(const f of s.floors){
            if(p.vy>=0 && p.x>=f.x-5 && p.x<=f.x+f.w+5 && oldY<=f.y+1 && p.y>=f.y){
                p.y=f.y;p.vy=0;p.floor=f
            }
        }
        if(p.y>226){hurt(true);return}
        trail.push({x:p.x,y:p.y,dir:p.dir})
        if(trail.length>12)g.dog=trail.shift()
        else if(Math.abs(g.dog.x-p.x)<10)g.dog.x=p.x-p.dir*16
        if(Math.abs(g.dog.x-p.x)<12)g.dog.x+=(p.x-p.dir*19-g.dog.x)*.35
        g.camera+= (Math.max(0,Math.min(p.x-132,s.width-384))-g.camera)*.14
        if(s.checkpoint && !g.flag && p.x>=s.checkpoint.x && p.y<=s.checkpoint.y+1){
            g.flag=true;p.hp=3;sound("flag");message("Checkpoint!")
        }
        if(s.den && !g.bone && Math.abs(p.x-s.den.x)<42){
            if(p.floor && p.floor.y===s.den.y){cellar();return}
            if(!g.timer)message("Digger smells a bone above!",75)
        }
        for(const it of s.items){
            if(it.taken)continue
            const dx=p.x-it.x,dy=p.y-12-it.y
            if(p.magnet && it.kind==="gem" && dx*dx+dy*dy<6000){it.x+=dx*.2;it.y+=dy*.2}
            if(Math.abs(dx)>13 || Math.abs(dy)>16)continue
            it.taken=true
            burst(it.x,it.y,"#ffe054",7)
            sound(it.kind==="gem"?"gem":"flag")
            if(it.kind==="gem")g.count++
            if(it.kind==="shield"){p.shield=true;message("Bubble shield")}
            if(it.kind==="magnet"){p.magnet=480;message("Gem magnet")}
            if(it.kind==="bone"){g.bone=true;message("Take the bone to the gate")}
        }
        fight(p,oldY)
        if(g.retry)return
        for(const a of g.fx){a.x+=a.vx;a.y+=a.vy;a.vy+=.22;a.life--}
        g.fx=g.fx.filter(function(a){return a.life>0})
        if(s.boss && s.boss.hp && p.x>s.width-366 && !s.intro){
            s.intro=true;message("Bounce on "+worlds[g.world].boss+" x3",165)
        }
        if(p.x>=s.goal && p.floor){
            if(main){if(g.bone)leaveDen();else message("Find the golden bone!");return}
            if(s.boss && s.boss.hp){message("Jump on the boss!",65);return}
            save.finish(g.level.id,g.count,g.bone)
            mode("win");sound("win")
        }
    }
    g.advance=function(now) {
        if(last>=0)debt+=Math.max(0,Math.min(100,now-last))
        last=now
        while(debt>=1000/60){step();debt-=1000/60}
    }
    g.blur=function(){input.reset();if(g.mode==="play")mode("pause");last=-1}
    g.step=step
    return g
}
