// Portable fixed-step arcade. Each cabinet owns its own stage and simulation.
function retroList(){
    return [
        ["blocks","Block Blitz","Stack bright pieces and clear rows.","#41efff","#3447af","TURN","DROP"],
        ["frog","Frog Hop","Dodge traffic and ride floating logs.","#b7ff52","#168475","HOP","BACK"],
        ["astro","Astro Blast","Steer through a belt of splitting rocks.","#ffab4d","#833c81","FIRE","JET"],
        ["breaker","Neon Breaker","Bounce through glowing crystal walls.","#ff83dc","#7638b1","SERVE","SLOW"],
        ["maze","Maze Munch","Gather fireflies and outsmart the wisps.","#ffec64","#384aca","UP","DOWN"],
        ["galaxy","Galaxy Defense","Protect the star garden from invaders.","#63ffc4","#0b6e92","FIRE","GUARD"],
        ["turbo","Turbo Sprint","Weave through sunset traffic and collect fuel.","#ff9757","#b03263","GAS","BRAKE"],
        ["pinball","Pinball Panic","Flip the comet through the star bumpers.","#bc92ff","#6642cd","BOTH","PULL"]
    ]
}
function retroGame(key,art,font,host,checkpoint){
    const info=retroList().filter(r=>r[0]===key)[0]
    const accent=info[3],mid=info[4],ink="#100e28",white="#fffbe6",red="#ff5478",yellow="#ffdc56",blue="#52e7ff"
    const colors=[blue,red,yellow,"#8ff986","#d685ff","#ffa755"]
    const clamp=(x,a,b)=>Math.max(a,Math.min(x,b))
    const near=(a,b,d)=>Math.hypot(a.x-b.x,a.y-b.y)<d
    const g={score:0,stage:checkpoint||1,hearts:4,mode:"ready",tick:0}
    let held={},edges={},last=0,debt=0,scene,fx=[],freeze=0,muted=false,inv=0
    let box,text,ctx,sprite
    function tone(id){if(!muted)host.sound(id)}
    function setMode(m){
        g.mode=m;held={};edges={};fingers={}
        host.music(!muted && m==="play")
    }
    function reset(){
        g.tick=0;fx=[];inv=70
        scene=builders[key]()
    }
    function next(){
        g.stage=Math.min(99,g.stage+1);g.hearts=Math.min(5,g.hearts+1)
        g.score+=100;freeze=65;tone("win")
        host.save(g.score,g.stage)
    }
    function hit(x,y,always){
        if((inv && !always)||freeze)return false
        inv=95;g.hearts--;tone("hurt");burst(x,y,red)
        if(!g.hearts){host.save(g.score,g.stage);setMode("over")}
        return true
    }
    function burst(x,y,col){
        for(let j=0;j<8;j++)fx.push({x:x,y:y,dx:Math.cos(j*2.4)*1.6,dy:Math.sin(j*2.4)*1.6,t:15,c:col})
    }
    function points(x,y,n){g.score+=n;burst(x,y,accent);tone(n>=25?"bounce":"gem")}
    function down(k){return !!held[k]}
    function tap(k){return !!edges[k]}
    function horizontal(){return Number(down("r")||tap("r"))-Number(down("l")||tap("l"))}
    function press(k,on){
        if(!k)return
        if(!on){delete held[k];return}
        if(held[k])return
        if(k==="exit"){host.save(g.score,g.stage);host.exit();return}
        if(k==="sound"){muted=!muted;host.music(!muted && g.mode==="play");return}
        if(k==="pause" && g.mode==="play"){host.save(g.score,g.stage);setMode("pause");return}
        if(g.mode!=="play"){
            if(g.mode==="over"){g.score=0;g.hearts=4;reset()}
            setMode("play")
            return
        }
        held[k]=true;edges[k]=true
    }
    function disc(x,y,r,c){
        r=Math.round(r)
        for(let i=-r;i<=r;i++){
            const n=Math.round(Math.sqrt(r*r-i*i))
            box(x-n,y+i,2*n+1,1,c)
        }
    }
    function tile(x,y,w,h,col){
        box(x,y,w,h,ink);box(x+1,y+1,w-2,h-2,col)
        box(x+2,y+1,w-4,1,"#ffffffab");box(x+1,y+h-3,w-2,2,"#100e2866")
    }
    const pixels={
        frog:["..gg..gg..",".gwkggkwg.",".gggggggg.","..gyyyyg..","g.gggggg.g",".ggyyyygg.","gg......gg"],
        ship:["....w....","...wcw...","...ccc...","r.wcbcW.r","rcwwwwwcr","wwcccccww","c..ror..c"],
        car:["..wwww..",".rrrrrr.","kwbbbbwk","kbbbbbbk",".rwwwwr.","krwrrwrk","krrrrrrk","kryrryrk",".rrrrrr."],
        bug:["r......r",".r....r.","..yyyy..",".yrrrry.","yrkwwkry","yryrryry",".rrrrrr.","r.r..r.r"],
        moth:["cc....cc","cwc..cwc",".cccccc.","..ckkc..","..cyyc..",".cc..cc.","cc....cc"]
    }
    function icon(name,x,y,z,col){
        const pal={g:"#70e25c",k:ink,w:white,W:white,b:"#304588",r:col||red,y:yellow,c:col||blue,o:"#ff8f44"}
        const rows=pixels[name]
        for(let j=0;j<rows.length;j++)
            for(let i=0;i<rows[j].length;i++){
                const c=pal[rows[j][i]]
                if(c)box(x+(i-rows[j].length/2)*z,y+(j-rows.length/2)*z,z,z,c)
            }
    }
    function ball(x,y,r,c){disc(x,y,r,ink);disc(x,y,r-1,c);box(x-r/2,y-r/2,2,2,white)}
    function blocks(){
        const shapes=[[[0,0],[1,0],[2,0]],[[0,0],[1,0],[0,1],[1,1]],[[0,0],[0,1],[1,1]],[[0,0],[1,0],[2,0],[1,1]],[[0,0],[1,0],[1,1],[2,1]],[[0,0],[0,1],[0,2],[1,2]]]
        const empty=()=>Array(10).fill(0)
        let grid=Array.from({length:16},empty),x,y,p,id,lines=0
        function spawn(){
            x=4;y=0;id=Math.floor(Math.random()*shapes.length);p=shapes[id]
            if(!fits(x,y,p)){hit(190,50,true);grid=Array.from({length:16},empty)}
        }
        function fits(a,b,s){return s.every(q=>a+q[0]>=0 && a+q[0]<10 && grid[b+q[1]] && !grid[b+q[1]][a+q[0]])}
        function landing(){let h=y;while(fits(x,h+1,p))h++;return h}
        spawn()
        return {
            step(){
                const d=horizontal()
                if(d && (tap("l")||tap("r")||g.tick%8===0) && fits(x+d,y,p))x+=d
                if(tap("a")){
                    const turn=p.map(q=>[-q[1],q[0]])
                    const min=Math.min(...turn.map(q=>q[0]))
                    turn.forEach(q=>q[0]-=min)
                    for(const dx of [0,-1,1,-2])if(fits(x+dx,y,turn)){p=turn;x+=dx;tone("jump");break}
                }
                if(tap("b"))y=landing()
                if(tap("b")||g.tick%Math.max(14,48-g.stage*3)===0){
                    if(fits(x,y+1,p)){y++;return}
                    p.forEach(q=>grid[y+q[1]][x+q[0]]=id+1)
                    grid=grid.filter(row=>row.includes(0))
                    const n=16-grid.length
                    while(grid.length<16)grid.unshift(empty())
                    lines+=n;points(142+x*10,40+y*10,5+100*n*n)
                    if(lines>=3)next()
                    else spawn()
                }
            },
            draw(){
                box(140,34,104,164,mid);box(142,36,100,160,ink)
                for(let j=0;j<16;j++)for(let i=0;i<10;i++){
                    const v=grid[j][i]
                    if(v)tile(142+i*10,36+j*10,10,10,colors[v-1])
                    else box(146+i*10,40+j*10,1,1,"#51476b")
                }
                const h=landing()
                for(const q of p){
                    box(143+(x+q[0])*10,37+(h+q[1])*10,8,8,mid)
                    tile(142+(x+q[0])*10,36+(y+q[1])*10,10,10,colors[id])
                }
                text("ROWS",273,84,white);text(lines+"/3",273,99,accent)
            }
        }
    }
    function frog(){
        let x=192,row=0,cd=0,highest=0
        const lanes=[]
        for(let i=1;i<9;i++){
            if(i===4)continue
            const stream=i>4
            for(let j=0;j<3;j++)lanes.push({i:i,x:88+j*96+i*25%91,v:(i%2?1:-1)*(.36+(i%3)*.16+Math.min(8,g.stage)*.04),water:stream})
        }
        function back(){if(hit(x,191-row*18,true)){x=192;row=0;cd=14}}
        return {
            step(){
                if(cd)cd--
                if(cd===0 && row>highest && row<=4){highest=row;points(x,191-row*18,20)}
                if(!cd && (horizontal()||down("a")||down("b")||tap("a")||tap("b"))){
                    if(horizontal())x=clamp(x+horizontal()*19,91,293)
                    else row=Math.max(0,row+(down("a")||tap("a")?1:-1))
                    cd=10;tone("jump")
                    if(row===9){next();return}
                }
                let log=null
                for(const l of lanes){
                    l.x+=l.v
                    if(l.x>336)l.x-=288
                    if(l.x<48)l.x+=288
                    if(l.i!==row)continue
                    if(l.water && Math.abs(x-l.x)<39)log=l
                    if(!l.water && Math.abs(x-l.x)<17 && cd<=3){back();return}
                }
                if(cd===1 && row>highest && log){highest=row;points(x,191-row*18,20)}
                if(row>4){
                    if(log)x+=log.v
                    if((!log && cd<=2)||x<80||x>304)back()
                }
            },
            draw(){
                box(80,27,224,177,"#277a52");box(80,38,224,72,"#185198")
                box(80,128,224,54,"#353554")
                for(let i=0;i<22;i++){
                    box(81+i*10,146,6,1,white);box(81+i*10,164,6,1,white)
                    box(80+(i*47+g.tick*.5)%222,42+i*19%63,8,1,blue)
                    box(80+i*10,116+i%5,3,3,accent)
                }
                for(const l of lanes){
                    const y=191-l.i*18
                    if(l.water){
                        tile(l.x-36,y-6,72,13,"#ae5e39")
                        for(let i=-30;i<34;i+=12)box(l.x+i,y-3,7,2,"#e9ae67")
                    }else{
                        tile(l.x-13,y-6,26,13,colors[l.i])
                        box(l.x-6,y-4,12,8,ink);box(l.x+9*l.v,y-4,3,8,blue)
                    }
                }
                icon("frog",x,191-row*18-(cd>4?3:0),2)
                text("HOME",192,28,white)
            }
        }
    }
    function astro(){
        const p={x:192,y:115,vx:0,vy:0},rocks=[],shots=[]
        let angle=-1.57,cd=0
        function rock(x,y,r){
            const a=Math.random()*6.28
            rocks.push({x:x,y:y,r:r,vx:Math.cos(a)*.6,vy:Math.sin(a)*.6})
        }
        for(let i=0;i<Math.min(7,3+g.stage);i++)rock(i%2?102:277,53+i*21,14)
        function move(o){o.x=80+(o.x-80+224+o.vx)%224;o.y=28+(o.y-28+176+o.vy)%176}
        return {
            step(){
                angle+=horizontal()*.071
                const dx=Math.cos(angle),dy=Math.sin(angle)
                p.vx=p.vx*.966+(down("b")?dx*.079:0);p.vy=p.vy*.966+(down("b")?dy*.079:0);move(p)
                if(cd)cd--
                if((down("a")||tap("a"))&&!cd){
                    shots.push({x:p.x,y:p.y,vx:dx*4,vy:dy*4,life:49});cd=10;tone("jump")
                }
                for(let i=shots.length-1;i>=0;i--){move(shots[i]);if(!--shots[i].life)shots.splice(i,1)}
                for(let i=rocks.length-1;i>=0;i--){
                    const r=rocks[i];move(r)
                    if(near(p,r,r.r+5)&&hit(p.x,p.y)){p.x=192;p.y=115}
                    const j=shots.findIndex(o=>near(o,r,r.r+2))
                    if(j<0)continue
                    rocks.splice(i,1);shots.splice(j,1);points(r.x,r.y,30)
                    if(r.r>9){rock(r.x,r.y,7);rock(r.x,r.y,7)}
                }
                if(!rocks.length)next()
            },
            draw(){
                for(const r of rocks){
                    disc(r.x,r.y,r.r,"#81445e");disc(r.x-1,r.y-2,r.r-2,"#ca785d")
                    disc(r.x-3,r.y-4,2,"#90405a");box(r.x,r.y-r.r,5,2,yellow)
                }
                for(const s of shots)disc(s.x,s.y,2,yellow)
                ctx.save();ctx.translate(p.x,p.y);ctx.rotate(angle+1.57);icon("ship",0,0,2);ctx.restore()
            }
        }
    }
    function breaker(){
        let x=192,b={x:192,y:176,vx:1.6,vy:-2.1},ready=true,bricks=[]
        for(let i=0;i<10;i++)for(let j=0;j<6;j++)
            if((i+j+g.stage)%5!==0)bricks.push({x:83+i*22,y:40+j*11,c:colors[j]})
        return {
            step(){
                x=clamp(x+horizontal()*3.7,103,281)
                if(ready){b.x=x;if(tap("a")||down("a"))ready=false;return}
                const rate=down("b") ? .58 : 1
                b.x+=b.vx*rate;b.y+=b.vy*rate
                if(b.x<84||b.x>300){b.vx*=-1;b.x=clamp(b.x,84,300)}
                if(b.y<32)b.vy=Math.abs(b.vy)
                if(b.y>=177 && b.y<187 && b.vy>0 && Math.abs(b.x-x)<28){
                    b.vx=clamp((b.x-x)*.114,-2.6,2.6);b.vy=-2.15;tone("bounce")
                }
                if(b.y>205){hit(x,187,true);ready=true;b.y=176;b.vy=-2.15}
                const j=bricks.findIndex(q=>b.x>=q.x-3 && b.x<=q.x+23 && b.y>=q.y-3 && b.y<=q.y+13)
                if(j>=0){
                    const q=bricks.splice(j,1)[0]
                    if(b.y>q.y && b.y<q.y+10)b.vx*=-1
                    else b.vy*=-1
                    points(b.x,b.y,15)
                    if(!bricks.length)next()
                }
            },
            draw(){
                bricks.forEach(q=>tile(q.x,q.y,21,10,q.c))
                tile(x-24,182,48,8,accent);ball(b.x,b.y,5,white)
                if(ready)text("SERVE",192,139,white)
            }
        }
    }
    function maze(){
        // Seeded spanning tree plus loops keeps every firefly reachable.
        const open=new Set([16]),stack=[16],dots=new Set(),enemies=[178,28]
        let seed=g.stage,p=16,dir=0,boost=0,queued=0
        function pick(a){seed=seed*16807%2147483647;return a[seed%a.length]}
        const dirs=[-15,1,15,-1]
        while(stack.length){
            const at=stack[stack.length-1]
            const choices=dirs.filter(d=>{
                const k=at+2*d
                return k>15 && k<180 && k%15!==0 && k%15!==14 && Math.abs(at%15-k%15)<=2 && !open.has(k)
            })
            if(!choices.length){stack.pop();continue}
            const d=pick(choices)
            open.add(at+d);open.add(at+2*d);stack.push(at+2*d)
        }
        for(let i=0;i<17;i++)open.add((1+pick([0,2,4,6,8,10]))*15+pick([2,4,6,8,10,12]))
        for(const k of open)if(k!==16)dots.add(k)
        const X=k=>91+k%15*14,Y=k=>37+Math.floor(k/15)*13
        return {
            step(){
                if(boost)boost--
                if(tap("l")||tap("r")||tap("a")||tap("b"))queued=tap("l")?-1:tap("r")?1:tap("a")?-15:15
                if(g.tick%8===0){
                    const d=queued || horizontal() || (down("a")?-15:down("b")?15:0)
                    if(d && open.has(p+d)){dir=d;queued=0}
                    if(dir && open.has(p+dir))p+=dir
                    if(dots.delete(p)){
                        g.score+=10
                        if(p%2)tone("gem")
                        if(p%15===13||p===166)boost=180
                        if(!dots.size){next();return}
                    }
                }
                enemies.forEach((e,i)=>{
                    if(g.tick%17===0){
                        const moves=dirs.filter(d=>open.has(e+d))
                        enemies[i]=e+pick(moves)
                    }
                    if(enemies[i]!==p)return
                    if(boost){points(X(p),Y(p),50);enemies[i]=p===178?28:178}
                    else if(hit(X(p),Y(p))){p=16;dir=0}
                })
            },
            draw(){
                for(let k=0;k<195;k++){
                    if(!open.has(k)){box(X(k)-7,Y(k)-6,14,13,mid);box(X(k)-6,Y(k)-5,12,11,"#242557")}
                    else if(dots.has(k))disc(X(k),Y(k),k%15===13||k===166?3:1,yellow)
                }
                for(const e of enemies)icon("moth",X(e),Y(e),1,boost?blue:red)
                ball(X(p),Y(p),6,boost?blue:yellow);box(X(p)+1,Y(p)-3,2,3,ink)
            }
        }
    }
    function galaxy(){
        let x=192,dx=.5,cd=0,energy=150,guard=false,aliens=[],shots=[]
        for(let i=0;i<7;i++)for(let j=0;j<4;j++)aliens.push({x:107+23*i,y:46+19*j,c:colors[j]})
        return {
            step(){
                x=clamp(x+horizontal()*2.9,90,294)
                guard=down("b") && energy>0
                energy=clamp(energy+(guard?-1:down("b")?0:.35),0,150)
                if(cd)cd--
                if((down("a")||tap("a"))&&!cd){shots.push({x:x,y:180,v:-4});cd=12;tone("jump")}
                if(g.tick%Math.max(24,58-g.stage*3)===0){
                    const a=aliens[Math.floor(Math.random()*aliens.length)]
                    shots.push({x:a.x,y:a.y,v:1.45})
                }
                if(aliens.some(a=>a.x+dx<90 || a.x+dx>294)){
                    dx*=-1
                    for(const a of aliens)a.y+=4
                }
                if(aliens.some(a=>a.y>169)){
                    hit(x,190,true)
                    for(const a of aliens)a.y-=65
                }
                for(const a of aliens)a.x+=dx
                shots=shots.filter(s=>{
                    s.y+=s.v
                    if(s.v<0){
                        const i=aliens.findIndex(a=>near(s,a,10))
                        if(i>=0){aliens.splice(i,1);points(s.x,s.y,25);return false}
                    }else if(Math.abs(s.x-x)<(guard?23:10)&&Math.abs(s.y-184)<9){
                        if(!guard)hit(x,184)
                        return false
                    }
                    return s.y>28 && s.y<204
                })
                if(!aliens.length)next()
            },
            draw(){
                aliens.forEach(a=>icon("bug",a.x,a.y+Math.sin(g.tick*.1+a.x)*1.5,2,a.c))
                shots.forEach(s=>box(s.x-1,s.y,3,6,s.v>0?red:blue))
                icon("ship",x,189,2)
                if(guard)box(x-23,176,46,3,blue)
                box(x-10,200,energy/7.5,2,accent)
            }
        }
    }
    function turbo(){
        let x=192,traffic=[],miles=0
        function curve(y){return 192+Math.sin(miles*.002+y*.012)*21}
        function road(y){return 17+(y-61)*.47}
        return {
            step(){
                const speed=down("b")?1.1:down("a")?3.7:2.2
                miles+=speed
                x=clamp(x+horizontal()*3,curve(178)-58,curve(178)+58)
                if(!traffic.length || traffic[traffic.length-1].y>121)
                    traffic.push({y:62,l:Math.floor(Math.random()*3)-1,fuel:Math.random()<.38})
                traffic=traffic.filter(a=>{
                    a.y+=speed*(.3+(a.y-60)/160)
                    if(Math.abs(a.y-177)<14 && Math.abs(curve(a.y)+a.l*road(a.y)*.62-x)<17){
                        if(a.fuel){points(x,177,75);g.hearts=Math.min(5,g.hearts+1)}
                        else hit(x,177)
                        return false
                    }
                    if(a.y>207){g.score+=20;return false}
                    return true
                })
                if(miles>1150+g.stage*80)next()
            },
            draw(){
                disc(205,55,24,yellow)
                for(let i=0;i<23;i++){
                    const h=5+i*23%22
                    box(80+i*10,66-h,10,h,mid);box(83+i*10,68-h,2,3,yellow)
                }
                for(let y=62;y<205;y+=2){
                    const w=road(y),u=curve(y),stripe=(y+miles)%22<11
                    box(80,y,224,2,stripe?"#1d754f":"#238664")
                    box(u-w-4,y,2*w+8,2,stripe?white:red);box(u-w,y,2*w,2,"#3b3958")
                    if(stripe)for(const side of [-1,1])box(u+side*w/3,y,2,2,white)
                }
                for(const a of traffic){
                    const u=curve(a.y)+a.l*road(a.y)*.62,z=a.y<112?1:2
                    if(a.fuel)sprite("gem",u,a.y+6,z,1)
                    else icon("car",u,a.y,z,blue)
                }
                icon("car",x,177,3,red)
                box(86,30,210*miles/(1150+g.stage*80),3,accent)
            }
        }
    }
    function pinball(){
        const b={x:280,y:178,vx:0,vy:0},pegs=[[148,82],[226,74],[190,113],[134,131],[246,125]]
        const walls=[[99,44,135,32],[135,32,240,32],[240,32,288,50],[288,50,288,196],
            [99,44,99,151],[99,151,147,176],[268,74,268,155],[268,155,225,176]]
        let ready=true,power=0,hits=0,l=0,r=0
        function rail(a,flip){
            const dx=a[2]-a[0],dy=a[3]-a[1],u=clamp(((b.x-a[0])*dx+(b.y-a[1])*dy)/(dx*dx+dy*dy),0,1)
            collision(a[0]+u*dx,a[1]+u*dy,7,flip)
        }
        function collision(x,y,radius,flip){
            const dist=Math.hypot(b.x-x,b.y-y)||.001
            if(dist>=radius)return false
            const nx=(b.x-x)/dist,ny=(b.y-y)/dist,v=b.vx*nx+b.vy*ny
            b.x=x+nx*radius;b.y=y+ny*radius
            if(v>=0)return false
            b.vx-=1.89*v*nx;b.vy-=1.89*v*ny
            if(flip && ny<0){b.vy=-5.5;b.vx+=(190-b.x)*.04}
            return true
        }
        function paddles(){return [[147,176,180,191-l*27],[225,176,192,191-r*27]]}
        return {
            step(){
                l=clamp(l+(down("l")||down("a") ? .4 : -.22),0,1)
                r=clamp(r+(down("r")||down("a") ? .4 : -.22),0,1)
                if(ready){
                    if(down("b"))power=Math.min(1,power+.03)
                    else if(power || tap("b") || tap("a")){
                        b.vy=-6.2-power;b.vx=0;ready=false;power=0;tone("jump")
                    }
                    return
                }
                for(let j=0;j<3;j++){
                    b.vy+=.032;b.x+=b.vx/3;b.y+=b.vy/3
                    walls.forEach(a=>rail(a,false))
                    paddles().forEach((a,i)=>rail(a,(i?r:l)>.3))
                    for(const p of pegs)if(collision(p[0],p[1],16,false)){
                        b.vx=clamp(b.vx*1.14,-5,5);b.vy=clamp(b.vy*1.14,-6,6)
                        points(p[0],p[1],50)
                        if(++hits>=12){next();return}
                    }
                }
                if(b.x>268 && b.y>178 && b.vy>0){b.x=280;b.y=178;ready=true}
                if(b.y>209){hit(186,193,true);b.x=280;b.y=178;ready=true}
            },
            draw(){
                for(const a of walls.concat(paddles())){
                    const flip=a[1]===176
                    ctx.beginPath();ctx.moveTo(a[0],a[1]);ctx.lineTo(a[2],a[3]);ctx.lineWidth=flip?6:4;ctx.strokeStyle=flip?yellow:mid;ctx.stroke()
                }
                pegs.forEach((p,i)=>{disc(p[0],p[1],13,colors[i]);disc(p[0],p[1],10,ink);sprite("gem",p[0],p[1]+4,1,1)})
                box(274,184,11,13,red);box(274,184,11,13*power,yellow)
                ball(b.x,b.y,5,white);text(hits+"/12",188,149,white)
            }
        }
    }
    const builders={blocks,frog,astro,breaker,maze,galaxy,turbo,pinball}
    reset()
    function step(){
        if(g.mode!=="play")return
        if(freeze){if(!--freeze)reset();return}
        if(inv)inv--
        g.tick++
        scene.step()
        edges={}
        fx=fx.filter(a=>{a.x+=a.dx;a.y+=a.dy;return --a.t>0})
    }
    function paint(c,now,cover){
        if(!ctx){ctx=c;const pen=art(c);box=pen.box;sprite=pen.sprite;text=font(box)}
        if(!cover){
            if(last)debt+=clamp(now-last,0,100)
            last=now
            while(debt>=1000/60){step();debt-=1000/60}
        }
        box(0,0,384,216,ink)
        for(let i=0;i<22;i++){
            box(0,26+i*9,384,1,"#252244")
            box(i*19,26,1,190,"#252244")
        }
        tile(76,23,232,186,mid);box(80,27,224,177,ink)
        ctx.save();ctx.beginPath();ctx.rect(80,27,224,177);ctx.clip()
        for(let i=0;i<56;i++)box(80+i*73%224,27+(i*31+g.tick*.27)%177,i%3?1:2,1,i%4?mid:white)
        if(cover && key==="blocks")for(let i=0;i<50;i++)tile(100+i%10*18,75+Math.floor(i/10)*18,18,18,colors[i%6])
        else scene.draw()
        fx.forEach(a=>box(a.x,a.y,2,2,a.c))
        if(inv && g.mode==="play" && inv%18<6)box(80,201,224,3,blue)
        ctx.restore()
        if(cover){
            tile(42,158,300,39,mid);text(info[1],192,170,white,2,ink)
            for(let i=0;i<5;i++)for(const side of [38,346])sprite("gem",side,57+i*22,2,1)
            return
        }
        text(info[1],192,9,accent,1,ink)
        text("EXIT",35,10,white);text(muted?"OFF":"SOUND",340,10,accent)
        text("SCORE",37,43,white);text(g.score,37,56,accent)
        text("BEST",37,74,white);text(Math.max(g.score,host.best()),37,87,yellow)
        text("STAGE "+g.stage,346,44,white)
        for(let i=0;i<g.hearts;i++)sprite("heart",325+10*i,68,1,1)
        tile(318,78,56,25,mid);text("PAUSE",346,87,white)
        controller()
        if(freeze||g.mode!=="play"){
            tile(83,77,218,63,mid);box(87,81,210,54,ink)
            text(freeze?"Stage clear":g.mode==="ready"?info[1]:g.mode==="pause"?"Paused":"Try again",192,89,accent,2,mid)
            text(freeze?"+100":g.mode==="ready"?"Tap to play":g.mode==="pause"?"Tap to resume":"Tap to retry",192,117,white)
        }
    }
    // Keep all targets in the two rails outside the 224-pixel playfield.
    const fourWay=key==="frog" || key==="maze"
    const controls=[
        {k:"l",x:19,y:155,arrow:2},{k:"r",x:57,y:155,arrow:0}
    ]
    if(fourWay)controls.push({k:"a",x:38,y:119,arrow:3},{k:"b",x:38,y:191,arrow:1})
    if(key!=="maze"){
        controls.push({k:"a",x:352,y:key==="frog"?155:130,label:info[5]})
        if(key!=="frog")controls.push({k:"b",x:337,y:185,label:info[6]})
    }
    // Nine-bit pixel rows. The captions also distinguish shared directional verbs.
    const icons={
        TURN:[120,132,258,257,1,273,146,84,56],
        DROP:[16,16,16,146,84,56,16,0,511],
        HOP:[16,56,124,214,16,16,0,68,198],
        FIRE:[16,56,124,56,16,0,84,84,68],
        JET:[16,56,108,108,254,146,56,40,16],
        SERVE:[16,56,84,16,56,124,56,0,254],
        SLOW:[0,68,204,476,204,68,0,0,0],
        GUARD:[16,124,511,273,273,146,130,68,56],
        GAS:[16,56,108,198,16,56,108,198,0],
        BRAKE:[124,198,387,363,363,363,387,198,124],
        BOTH:[0,0,130,455,238,108,40,0,0],
        PULL:[124,16,84,56,16,0,124,16,124]
    }
    function controller(){
        box(5,140,66,32,ink)
        if(fourWay)box(23,104,30,103,ink)
        for(const pad of controls){
            const active=down(pad.k),x=pad.x,y=pad.y+(active?2:0)
            const rim=pad.label && pad.k==="b"?yellow:accent
            const fg=active?ink:white,face=active?rim:"#302e59"
            if(!pad.label){
                tile(x-17,y-17,34,35,rim)
                box(x-14,y-14,28,27,face)
                ctx.save();ctx.translate(x,y);ctx.rotate(pad.arrow*Math.PI/2)
                box(-9,-3,11,6,fg)
                for(let j=0;j<5;j++)box(j*2,-9+j*2,2,18-j*4,fg)
                ctx.restore()
            }else{
                disc(x,y+2,24,ink);disc(x,y,23,rim);disc(x,y,20,face)
                const rows=icons[pad.label]
                for(let j=0;j<rows.length;j++)for(let i=0;i<9;i++)
                    if(rows[j]&(256>>i))box(x-9+i*2,y-14+j*2,2,2,fg)
                text(pad.label,x,y+7,fg)
            }
        }
    }
    function target(x,y){
        for(const p of controls){
            const dx=Math.abs(x-p.x),dy=Math.abs(y-p.y)
            if(p.label ? dx*dx+dy*dy<=26*26 : dx<=19 && dy<=18)return p.k
        }
        return ""
    }
    function button(x,y){
        if(y<32)return x<75?"exit":x>305?"sound":""
        if(x>=315 && x<377 && y>=74 && y<104)return "pause"
        if(g.mode!=="play")return "start"
        return target(x,y)
    }
    // A drag can steer or change actions but cannot activate a menu button.
    let fingers={}
    function touch(id,x,y,phase){
        const prev=fingers[id]
        if(phase!=="press" && prev===undefined)return
        const k=phase==="release"?"":phase==="press"?button(x,y):target(x,y)
        if(phase==="release")delete fingers[id]
        else if(!k || "lrab".includes(k))fingers[id]=k
        if(k===prev)return
        if(prev && !Object.values(fingers).includes(prev))press(prev,false)
        if(k)press(k,true)
    }
    return {paint:paint,button:button,touch:touch,down:down,press:press,state:g,step:step,
        blur:function(){if(g.mode==="play")setMode("pause")}}
}

// Epochs fence off stale offline copies after an administrator edits a save.
function forgeSession(forge,key,read,write,send,legacy){
    const child=forge.child||"offline",remote=(forge.games||{})[key]||{},epoch=remote.epoch||0
    const slot=child+"."+key+"."+epoch
    let local={}
    try{local=JSON.parse(read(slot)||"{}")||{}}catch(e){}
    const data={child:child,game:key,epoch:epoch,score:Math.max(local.score||0,remote.score||0),
        stage:Math.max(local.stage||1,remote.stage||1),elapsed:Math.max(local.elapsed||0,remote.elapsed||0),records:{}}
    function merge(records){
        for(const id of Object.keys(records||{})){
            const old=data.records[id]||{},r=records[id]
            data.records[id]={best:Math.max(old.best||0,r.best||0),cleared:!!(r.cleared||old.cleared),bone:!!(r.bone||old.bone)}
        }
    }
    if(key==="jensen"){
        if(!epoch && !local.records && legacy && child==="jensen"){
            try{merge(JSON.parse(legacy()||"{}"))}catch(e){}
        }
        merge(local.records);merge(remote.records)
    }
    function save(score,stage,elapsed,records){
        data.score=Math.max(data.score,Math.floor(score||0))
        data.stage=Math.max(data.stage,Math.min(99,stage||1))
        data.elapsed+=elapsed||0
        if(records){
            merge(JSON.parse(records))
            const list=Object.keys(data.records).map(k=>data.records[k])
            data.stage=Math.min(9,1+list.filter(r=>r.cleared).length)
            data.score=Math.max(data.score,list.reduce((n,r)=>n+r.best,0))
        }
        const raw=JSON.stringify(data)
        try{write(slot,raw)}catch(e){}
        if(forge.child)send(JSON.parse(raw))
    }
    return {data:data,save:save}
}

function retroKeys(name){
    return ({ArrowLeft:"l",ArrowRight:"r",ArrowUp:"a",ArrowDown:"b",a:"l",d:"r",w:"a",s:"b",
        " ":"a",Enter:"a",z:"a",x:"b",p:"pause",m:"sound",Escape:"exit"})[name]||""
}
