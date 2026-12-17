// Render at native logical resolution. The host handles integer pixel sampling.
function jensenView(ctx,art,font) {
    const pen=art(ctx), box=pen.box, sprite=pen.sprite, actor=pen.actor, text=font(box)
    const ink="#181633", white="#fffbe2", gold="#ffdc56", ice="#8bfff2", peach="#ff9361"
    const themes=[
        ["#3476cb","#58dcf2","#fff5b5","#6dbabc","#328898","#206375","#236749","#a9f54e","#56ba43","#994c41","#673443","#c57444"],
        ["#743c99","#f2746e","#ffe997","#e27658","#b74e50","#673457","#562d42","#ffe363","#ec862e","#8b4944","#4f2b42","#bd6941"],
        ["#171443","#463990","#c07adb","#655199","#423c80","#282859","#36315d","#90e9ff","#6975c8","#504179","#302957","#79629c"]
    ]
    function panel(x,y,w,h,fill,edge) {
        box(x+3,y,w-6,h,ink);box(x,y+3,w,h-6,ink)
        box(x+2,y+2,w-4,h-5,edge);box(x+3,y+4,w-6,h-8,fill)
    }
    function disk(x,y,r,col) {
        for(let i=-r;i<=r;i++){
            const w=Math.round(Math.sqrt(r*r-i*i))
            box(x-w,y+i,2*w+1,1,col)
        }
    }
    function spark(x,y,size,col){
        box(x-size,y,size*2+1,1,col);box(x,y-size,1,size*2+1,col)
    }
    function sky(w,cam,t){
        const a=themes[w]
        const grad=ctx.createLinearGradient(0,0,0,154)
        grad.addColorStop(0,a[0]);grad.addColorStop(.57,a[1]);grad.addColorStop(1,a[2])
        ctx.fillStyle=grad;ctx.fillRect(0,0,384,216)
        const sun=285-cam*.023
        disk(sun,59,31,"rgba(255,241,172,0.17)")
        disk(sun,59,24,"rgba(255,240,198,0.34)")
        disk(sun,59,19,w===2?"#ede6ff":"#fff5bb")
        if(w===2){
            disk(sun-6,53,4,"#cabcec");disk(sun+8,63,3,"#cabcec")
            for(let i=0;i<45;i++)spark(i*79%384,i*47%95,(i+t/28)%7<1?1:0,white)
        }
        for(let i=0;i<7;i++){
            const x=((i*83-cam*.08-t*.08)%540+540)%540-80, y=28+i*29%64
            const col=w===2?"#7966b6":w?"#ffc18c":"#ecfff7"
            box(x,y,59,3,col);box(x+7,y-3,37,4,col);box(x+16,y-8,17,6,col)
            box(x+20,y-10,9,3,col);box(x+62,y+1,8,2,col)
            box(x+13,y+3,36,2,"rgba(255,255,255,0.3)")
        }
        for(let layer=0;layer<2;layer++){
            const scroll=cam*(layer ? .33 : .16)
            for(let i=-1;i<6;i++){
                const id=i+Math.floor(scroll/91),x=i*91-scroll%91
                const y=69+layer*37+Math.abs(id*43%31), col=a[3+layer]
                if(w===2){
                    box(x,y+21,96,112,col)
                    for(let j=0;j<3;j++){
                        const u=x+j*32, v=y-j%2*18
                        box(u,v,24,83,col)
                        for(let k=0;k<9;k++)box(u+10-k*2,v-27+k*3,4+k*4,3,col)
                        box(u+11,v-40,2,21,col)
                        box(u+12,v-39,10,4,"#fe759b")
                        for(let k=0;k<3;k++)box(u+5+k*6,v+6,2,7,k===1?gold:a[5])
                    }
                }else if(w){
                    box(x,y,53,140,col);box(x-4,y+9,65,7,col);box(x-14,y+40,102,96,col)
                    box(x+4,y-8,16,10,col);box(x+27,y-18,11,21,col)
                    box(x+2,y+17,6,24,a[3]);box(x+13,y+21,4,14,a[3])
                    box(x-11,y+55,107,7,a[5])
                }else{
                    for(let k=0;k<13;k++){
                        box(x+23-k*5,y+k*5,13+k*10,6,col)
                        box(x+24+k*2,y+k*5,10+k*3,5,layer?"#2e7687":"#58acb6")
                    }
                    box(x-37,y+65,135,96,col)
                    if(id%2===0) {
                        box(x+22,y+12,13,115,"#87dfe0")
                        box(x+23,y+12,3,115,"#c4faff")
                        box(x+29,y+14+t*.6%30,2,15,white)
                    }
                }
            }
        }
        box(0,156,384,60,a[5])
        for(let i=-1;i<9;i++){
            const x=i*54-cam*.54%54,y=116+(i+Math.floor(cam*.54/54))*23%32
            if(w===0){
                box(x+16,y,6,62,a[5])
                for(let k=0;k<4;k++){
                    box(x+10-k*5,y-9+k*3,18+k*10,4,a[5])
                    box(x+13-k*3,y-11+k*2,11+k*6,2,"#389b78")
                }
                box(x+4,y+22,37,32,a[5])
            }else if(w===1){
                box(x,y,4,59,a[5]);box(x-6,y,17,3,a[5])
                box(x+2,y+4,55,1,ink);box(x+2,y+8,55,1,ink)
                for(let j=0;j<5;j++)box(x+12+j*8,y+8,4,5,j%2?gold:peach)
            }else{
                box(x,y,26,72,a[5]);box(x-2,y-4,30,5,a[5])
                box(x+10,y+4,6,14,"#ffae63");box(x+12,y+3,2,16,a[5])
            }
        }
        for(let i=0;i<32;i++) {
            const x=(i*79+t*.32)%384,y=158+i*31%57
            box(x,y,3+i%13,1,a[4])
        }
    }
    // Distinct landmarks sit behind the interactive layer.
    function landmark(w,x,y,t){
        if(w===0){
            // A bent tree fern with a pair of ripening berries.
            for(let i=0;i<9;i++){
                const u=x+Math.round(i*i/10)
                box(u,y-i*5-5,7,5,"#284856")
                box(u+2,y-i*5-5,3,4,"#498766")
            }
            for(let side=-1;side<=1;side+=2){
                for(let i=0;i<7;i++){
                    const u=x+8+side*i*4, v=y-46+Math.round((i-3)*(i-3)*.8)
                    box(u,v,7,7,"#185f62");box(u,v-2,6,3,"#56b467")
                    box(u,v-3,3,2,"#aeeb69")
                    box(u+side*2,v+5,3,3+i%3,"#226756")
                }
                box(x+9+side*6,y-38,5,6,"#db4d65")
                box(x+10+side*6,y-38,3,2,"#ffc662")
            }
        } else if(w===1){
            // Quarry gantry, warning stripes and a swinging hook.
            box(x,y-71,8,71,"#442e51")
            for(let i=0;i<7;i++)box(x+2,y-9-i*9,4,6,"#c66443")
            box(x-8,y-71,68,5,"#432644")
            for(let i=0;i<10;i++)box(x-7+i*6,y-70,3,3,"#ffc449")
            const h=16+Math.round(6*Math.sin(t*.04))
            box(x+48,y-66,2,h,ink);box(x+45,y-66+h,8,6,"#ffc449")
            box(x+48,y-60+h,2,5,ink);box(x+44,y-56+h,5,2,ink)
        } else {
            box(x,y-62,5,62,"#201b41");box(x-7,y-62,19,3,ink)
            box(x-4,y-58,13,26,"#772f72")
            box(x,y-53,5,10,"#e994c9");box(x-2,y-50,9,4,"#ffcfac")
            disk(x+2,y-69,12,"rgba(131,252,255,.13)")
            disk(x+2,y-69,7,"rgba(131,252,255,.3)")
            box(x-1,y-72,7,9,ice);box(x+1,y-75+Math.floor(t/6)%3,3,10,white)
        }
    }
    function floor(f,cam,w,t){
        const a=themes[w],x=Math.round(f.x-cam),y=Math.round(f.y)
        if(x>384 || x+f.w<0)return
        if(f.ground && f.w>=124)landmark(w,x+f.w-55,y,t)
        const height=f.ground?218-y:13
        box(x,y,f.w,height,ink);box(x+2,y+3,f.w-4,height-4,a[10])
        if(f.ground) {
            for(let j=0;j<6;j++){
                for(let i=(j%2)*-10;i<f.w;i+=22){
                    const left=Math.max(2,i+2), right=Math.min(f.w-2,i+22)
                    const u=x+left,v=y+7+j*13
                    if(right<=left || u>384 || u+22<0 || v>216)continue
                    box(u,v,right-left,11,a[9])
                    box(u,v,right-left,2,a[11])
                    if(right-left>14){
                        box(u+3,v+4,3,2,a[11]);box(u+11,v+8,5,3,a[10])
                    }
                }
            }
        }
        box(x+1,y,f.w-2,3,a[7]);box(x+2,y+3,f.w-4,4,a[8])
        for(let i=4;i<f.w-8;i+=13){
            if(w===0){
                box(x+i,y+5,5,i%7+2,a[8]);box(x+i,y-2,2,3,a[7])
                if(f.ground && i%4===0){
                    box(x+i+4,y-6,2,6,a[8]);box(x+i+3,y-7,4,3,i%3?gold:"#ff92b7")
                }
            }else if(w===1){
                box(x+i,y+1,5,3,ink);box(x+i-2,y+4,5,3,ink)
            }else{
                box(x+i,y,2,7,a[6]);box(x+i+4,y+1,5,1,white)
            }
        }
        if(f.lift)for(let i=0;i<2;i++){
            box(x+7+i*34,y+11,9,4,ink)
            box(x+9+i*34,y+15,5,3+Math.floor(t/3)%4,ice)
        }
    }
    function button(x,y,w,label,active){
        panel(x,y,w,24,active?"#a34124":"#303465",active?gold:"#7c87c8")
        text(label,x+w/2,y+8,active?gold:white)
    }
    function title(x,y,z){
        text("Jensen's World",x,y+2,ink,z,ink)
        text("Jensen's World",x,y,gold,z,"#bc4427")
    }
    function top(g){
        panel(308,4,32,26,ink,"#8781bf")
        text(g.muted?"OFF":"ON",324,13,g.muted?peach:ice)
        panel(346,4,32,26,ink,"#8781bf")
        if(g.mode==="map")text("EXIT",362,13,white)
        else {box(357,12,3,10,white);box(364,12,3,10,white)}
    }
    function map(g){
        sky(0,0,g.time)
        box(0,0,384,216,"rgba(24,16,65,0.38)")
        title(191,12,2)
        sprite("bone",16,22,1,1);text(g.save.bones()+"/"+g.levels.length,37,14,gold)
        const page=Math.floor(g.index/9)*3
        g.worlds.slice(page,page+3).forEach(function(w,i){
            const x=9+i*122, mid=x+61, a=themes[w.theme]
            panel(x+2,48,118,109,a[5],g.levels[g.index].world===page+i?gold:a[3])
            ctx.save();ctx.beginPath();ctx.rect(x+6,53,110,72);ctx.clip()
            ctx.translate(x+6,53);ctx.scale(110/384,72/165)
            sky(w.theme,320,0);ctx.restore()
            box(x+6,53,110,24,ink)
            const split=w.name.length>17?w.name.lastIndexOf(" "):-1
            text(split<0?w.name:w.name.slice(0,split),mid,split<0?62:57,white)
            if(split>=0)text(w.name.slice(split+1),mid,67,gold)
            sprite(["dino","truck","ghost"][w.theme],mid,111+Math.sin(g.time*.06+i)*2,2,1)
            for(let j=0;j<3;j++){
                const n=(page+i)*3+j,u=x+25+j*36,v=j===1?119:129
                if(j<2)for(let k=0;k<6;k++)box(u+k*6,v+9+(j?1:-1)*k*2,3,2,white)
                const r=g.save.records[g.levels[n].id]
                panel(u-13,v-3,26,24,n===g.index?"#a8422c":ink,n===g.index?gold:r.cleared?ice:"#7774a3")
                if(g.save.open(n))text(j+1,u,v+5,r.cleared?ice:white)
                else {box(u-3,v+3,6,7,"#aaaaCA");box(u-2,v+4,4,5,ink);box(u-5,v+7,10,6,"#aaaaCA")}
                if(r.bone)sprite("bone",u,v,1,1)
            }
        })
        panel(9,162,366,49,ink,"#7776b6")
        actor(30,198,1,1,g.time,true,false,false,g.save.bones())
        actor(50,198,1,1,g.time,true,false,true,g.save.bones())
        text(g.levels[g.index].name,150,173,white)
        text("Best "+g.save.records[g.levels[g.index].id].best+" gems",150,188,ice)
        if(page>0)text("Prev",75,182,gold)
        if(page+3<g.worlds.length)text("Next",233,182,gold)
        button(256,174,106,"Play",true)
        if(!g.save.durable())text("Save unavailable",192,35,peach,1,ink)
        else text("Bones  3 scarf  6 cap  9 crown",192,35,white,1,ink)
        top(g)
    }
    function cover(){
        sky(0,120,50)
        floor({x:0,y:177,w:384,ground:true},0,0,0)
        sprite("dino",309,177,4,-1)
        actor(157,162,1,5,5,true,true,false,0)
        actor(68,176,1,4,6,true,false,true,0)
        sprite("gem",220,83,3,1);spark(233,57,5,white)
        title(192,13,3)
    }
    function render(g) {
        if(!g)return cover()
        if(g.mode==="map")return map(g)
        const s=g.stage,p=g.p,t=g.tick,w=g.theme,cam=Math.round(g.camera),bones=g.save.bones()
        sky(w,cam,t)
        if(!s.checkpoint){
            box(0,0,384,216,"rgba(24,12,55,.72)")
            for(let i=0;i<32;i++)box(i*12,0,13,14+i*31%48,ink)
        }
        for(const f of s.floors)floor(f,cam,w,t)
        if(s.den && !g.bone){
            const x=s.den.x-cam,y=s.den.y
            if(Math.abs(p.x-s.den.x)<90){spark(x,y-12,4,gold);sprite("bone",x,y-19,1,1)}
        }
        if(s.checkpoint){
            const x=s.checkpoint.x-cam,y=s.checkpoint.y
            box(x,y-39,3,39,ink);box(x+1,y-39,1,39,white)
            box(x+3,y-38,17,11,g.flag?ice:"#ff4965")
            box(x+20,y-36,4,7,g.flag?ice:"#ff4965")
            sprite("gem",x+11,y-28,1,1)
        }
        const gate=s.goal-cam,gy=s.floors.filter(function(f){return f.ground}).pop().y
        panel(gate-16,gy-42,32,42,ink,s.boss && s.boss.hp?peach:gold)
        for(let i=0;i<3;i++)spark(gate+Math.sin(i*4+t*.05)*8,gy-7-(i*13+t*.3)%29,2,ice)
        for(const it of s.items)if(!it.taken && it.x-cam>-12 && it.x-cam<396){
            const y=it.y+Math.sin(t*.09+it.x)*2
            sprite(it.kind,it.x-cam,y+5,it.kind==="gem"?1:2,1)
            if((t+it.x)%72<10)spark(it.x-cam+5,y-6,2,white)
        }
        for(const f of s.foes)if(f.hp && f.x-cam>-35 && f.x-cam<420){
            const x=f.x-cam,y=f.y-(Math.floor(t/8)%2),z=f.boss?3:1
            if(!f.cool || t%6<4)sprite(["dino","truck","ghost"][w],x,y,z,f.dir)
            if(f.boss){
                sprite("crown",x,y-34,2,1)
                for(let i=0;i<f.hp;i++)sprite("heart",x-10+i*10,y-49,1,1)
                if(f.warn)text("!",x,y-70,gold,2,ink)
            }
        }
        const dog=g.dog
        if(p.floor)box(p.x-cam-9,p.y,18,2,"rgba(28,18,44,.48)")
        if(s.den && !g.bone && Math.abs(p.x-s.den.x)<54)
            text("!",dog.x-cam,dog.y-29,gold,1,ink)
        actor(dog.x-cam,dog.y,dog.dir,1,t,Math.abs(p.vx)>.2,false,true,bones)
        if(p.shield){
            ctx.beginPath();ctx.arc(p.x-cam,p.y-12,17,0,Math.PI*2)
            ctx.strokeStyle=ice;ctx.lineWidth=2;ctx.stroke()
        }
        if(p.inv && p.hp<3 && t%8>=5)ctx.globalAlpha=.55
        actor(p.x-cam,p.y,p.dir,1,t,Math.abs(p.vx)>.2,!p.floor,false,bones)
        ctx.globalAlpha=1
        for(const a of g.fx)box(a.x-cam,a.y,a.life>10?3:1,2,a.color)
        for(let i=0;i<15;i++){
            const x=(i*53+t*.35)%384,y=(i*73+t*(w===2?-.16:.25)+21600)%216
            if(w===2)spark(x,(y+216)%216,1,ice)
            else box(x,y,3,2,w===0?"#daff72":gold)
        }
        panel(6,4,114,26,ink,"#7778bc")
        for(let i=0;i<p.hp;i++)sprite("heart",18+i*10,21,1,1)
        sprite("gem",53,21,1,1);text(g.count,71,13,gold)
        if(g.bone)sprite("bone",92,21,1,1)
        if(p.magnet)sprite("magnet",108,21,1,1)
        box(130,13,162,6,ink);box(132,15,Math.floor(158*p.x/s.width),2,ice)
        sprite("gem",132+158*p.x/s.width,20,1,1)
        top(g)
        if(g.timer>0)text(g.note,192,36,white,1,ink)
        for(let i=0;i<3;i++){
            const x=[32,91,350][i],d=i===0?-1:1
            disk(x,188,23,ink);disk(x,188,21,i===2?gold:ice)
            disk(x,188,19,g.input.held(["left","right","jump"][i])?"#b44631":"#373669")
            if(i===2)text("JUMP",x,185,white)
            else for(let j=-8;j<=8;j++)box(x+d*(5-Math.abs(j)),188+j,5,1,white)
        }
        if(g.mode!=="play"){
            box(0,0,384,216,"rgba(17,12,42,.61)")
            panel(81,37,222,148,ink,gold)
            const win=g.mode==="win",end=g.index===g.levels.length-1
            text(win?(end?"Worlds saved!":"Level clear!"):"Paused",192,49,gold,2,"#963d41")
            text(win?g.count+" gems"+(g.bone?" + golden bone":""):"Arrows move / Space jumps",192,74,ice)
            button(111,90,162,win?(end?"Map":"Next level"):"Resume",true)
            button(111,119,162,"Retry",false)
            button(111,148,162,"World map",false)
        }
    }
    return render
}
