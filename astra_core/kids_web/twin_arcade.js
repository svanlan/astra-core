// Shared logical canvas for Qt Quick and Safari. Times in seconds.
function createArcade(key, sound, exit) {
    const racing = key === "bugatti"
    const colors = ["#ffbf19","#00dfff","#ff3557","#a765ff","#59ff95","#fafaff"]
    const spectrum = ["#ff2960","#ff9228","#ffed37","#47ff92","#16ddff","#955bff"]
    const tools = ["Mallet","Cutter","Pop cannon"]
    const sin = Math.sin, cos = Math.cos, abs = Math.abs, rand = Math.random
    const clamp = (v,min,max) => Math.max(min,Math.min(max,v))
    let c, time=0, last=0, paint=0, tool=0, sandbox=false, level=0
    let lastImpact=-1, placing=false, held=false, px=500, py=250, delay=0, shake=0, flash=0, particles=[]
    let distance, speed, lane, target, slip, boost, air, stars, rivals, next, rank
    let boxes, total, score, complete, started, message="", notice=0
    const finish=1650, floor=462
    function build() {
        boxes=[]
        const plans=[[11,11,9,7,5,3,1],[11,11,11,11,11,11,11],[13,11,9,9,9,7,5]]
        plans[level%3].forEach((n,row)=>{
            for(let i=0;i<n;i++){
                const x=(i-(n-1)/2)*58
                if(level%3===1 && ((row>2 && abs(x)<155)||(row<3 && abs(x)<60))) continue
                if(level%3===2 && row>1 && row<5 && abs(x)>60 && abs(x)<170) continue
                boxes.push({x:500+x,y:floor-25-row*50,v:0,hp:3,style:(i+row)%4})
            }
        })
        total=boxes.length
        complete=0
    }
    function reset() {
        distance=speed=lane=target=slip=boost=air=stars=score=level=0
        next=1
        rank=4
        rivals=[-1,1,0].map((x,i)=>({x:x*.68,d:12+i*14,pace:34+i*2}))
        placing=started=held=false
        particles=[]
        notice=shake=flash=delay=0
        build()
    }
    reset()
    function announce(s){message=s;notice=.85}
    function burst(x,y,n,paper){
        for(let i=0;i<n;i++){
            const size=paper?2+rand()*10:3+rand()*5
            particles.push({x,y,vx:(rand()-.5)*450,vy:-rand()*410,r:size,a:rand()*6,
                life:.55+rand()*.6,paper,color:paper?["#ffe3a7","#c37a38","#f6b961","#94501e"][i%4]:spectrum[i%6]})
        }
        if(particles.length>320) particles.splice(0,particles.length-320)
    }
    function hit(x,y){
        if(placing){
            const column=500+58*clamp(Math.round((x-500)/58),-7,7)
            const height=boxes.filter(b=>b.x===column).length
            if(height<7 && y<474){
                boxes.push({x:column,y:Math.min(y,floor-25-height*50),v:0,hp:3,style:height%4})
                total++
                complete=0
                sound("pop")
            }
            return
        }
        const radius=[66,39,111][tool]
        let count=0
        boxes=boxes.filter(b=>{
            const dx=x-b.x, dy=y-b.y
            if(dx*dx+dy*dy>radius*radius) return true
            count++
            b.hp-=tool===1?3:tool===0?2:1
            score+=b.hp<=0?50:10
            burst(b.x+dx*.25,b.y+dy*.25,b.hp<=0?18:4,true)
            return b.hp>0
        })
        if(count){
            if(time-lastImpact>.055){
                sound(["thump","rip","pop"][tool])
                lastImpact=time
            }
            shake=[6,2,9][tool]
            flash=1
            if(!boxes.length){complete=1.25;announce("Cleared!");sound("win")}
        }
    }
    function move(x,y){
        if(!held)return
        if(racing) target=clamp((x-500)/365,-.89,.89)
        else if(!placing && (tool===1 || Math.hypot(x-px,y-py)>40)){
            const steps=Math.ceil(Math.hypot(x-px,y-py)/(tool===1?24:54))
            for(let i=1;i<=steps;i++) hit(px+(x-px)*i/steps,py+(y-py)*i/steps)
        }
        px=x;py=y
    }
    function down(x,y){
        if(x<132 && y<72){exit();return}
        if(racing){
            if(distance>=finish){reset();return}
            if(!started && y>464){
                if(x<650) paint=clamp(Math.floor((x-44)/99),0,5)
                else started=true
                sound("star")
                return
            }
            started=true
        }else if(sandbox && y<73 && x>588){
            placing=!placing
            sound("star")
            return
        }else if(y>474){
            if(x<565){tool=Math.floor(x/189);placing=false}
            else if(x<812){sandbox=!sandbox;reset()}
            else {if(sandbox)level++;build()}
            sound("star")
            return
        }
        held=true;px=x;py=y;delay=0
        move(x,y)
        if(!racing){hit(x,y);delay=.14}
    }
    const itemLane=n=>[0,0,-.64,-.64,0,.64,.64,0,0,-.64,0,.64][(n-1)%12]
    const kind=n=>n%6===2?"boost":n%6===5?"jump":"star"
    function drive(dt){
        if(!started || distance>=finish)return
        boost=Math.max(0,boost-dt)
        air=Math.max(0,air-dt)
        const turn=target-lane
        slip+=(turn-slip)*Math.min(1,dt*10)
        lane+=turn*Math.min(1,dt*7)
        speed+=((boost?68:38)-speed)*Math.min(1,dt*2.8)
        distance+=speed*dt
        rivals.forEach((r,i)=>{
            r.d+=dt*(r.pace+2*sin(time+i)+clamp((distance-r.d)*.04,-3,3))
            let aim=.69*sin(r.d*.021+i*2.2)
            if(abs(r.d-distance)<14 && abs(aim-lane)<.42)aim=lane>0?-.74:.74
            r.x+=(aim-r.x)*dt*2
        })
        rank=1+rivals.filter(r=>r.d>distance).length
        if(distance>=next*36){
            if(abs(lane-itemLane(next))<.41){
                const type=kind(next)
                if(type==="boost"){boost=2;announce("Rainbow turbo!")}
                if(type==="jump"){air=1.24;announce("Air time!")}
                if(type==="star"){stars++;burst(500+lane*365,350,18,false)}
                sound(type)
            }
            next++
        }
        if(distance>=finish){speed=boost=air=slip=0;sound("win");burst(500,245,120,false)}
    }
    function crush(dt){
        delay-=dt
        if(held && delay<=0){hit(px,py);delay=placing ? .18 : [.17,.065,.21][tool]}
        if(complete>0 && (complete-=dt)<=0){level++;build()}
        // Resolve supports bottom-up. Each stack falls until it meets solid board.
        const tops={}
        boxes.forEach(b=>{
            const base=(tops[b.x]||floor)-25
            b.v+=1350*dt
            b.y+=b.v*dt
            if(b.y>=base){
                if(b.v>270)burst(b.x,base+21,4,true)
                b.y=base
                b.v=b.v>160?-b.v*.16:0
            }
            tops[b.x]=b.y-25
        })
    }
    function update(dt){
        time+=dt;notice-=dt;shake*=Math.exp(-14*dt);flash=Math.max(0,flash-dt*6)
        if(racing)drive(dt)
        else crush(dt)
        const splinters=[]
        particles=particles.filter(p=>{
            p.x+=p.vx*dt;p.vy+=810*dt;p.y+=p.vy*dt;p.a+=dt*p.vx*.07
            if(p.paper && p.y>floor){
                // Broad torn pieces split into lighter flakes on hard landings.
                if(p.vy>250 && p.r>7){
                    for(let i=-1;i<=1;i++)splinters.push({
                        x:p.x,y:floor,vx:p.vx*.55+i*68,vy:-45-rand()*118,
                        r:p.r*.38,a:p.a+i,life:.48,paper:true,color:p.color
                    })
                    return false
                }
                p.y=floor;p.vy*=-.34;p.vx*=.75
            }
            p.life-=dt
            return p.life>0
        })
        if(splinters.length)particles=particles.concat(splinters).slice(-320)
    }
    function rect(x,y,w,h,f){c.fillStyle=f;c.fillRect(x,y,w,h)}
    function gradient(y,h,stops){
        const g=c.createLinearGradient(0,y,0,y+h)
        stops.forEach((v,i)=>g.addColorStop(i/(stops.length-1),v))
        return g
    }
    function poly(f,...a){
        c.beginPath();c.moveTo(a[0],a[1])
        for(let i=2;i<a.length;i+=2)c.lineTo(a[i],a[i+1])
        c.closePath();c.fillStyle=f;c.fill()
    }
    function disc(x,y,r,f){c.beginPath();c.arc(x,y,r,0,6.284);c.fillStyle=f;c.fill()}
    function glow(x,y,r,color){
        const g=c.createRadialGradient(x,y,0,x,y,r)
        g.addColorStop(0,color);g.addColorStop(1,"rgba(255,255,255,0)")
        rect(x-r,y-r,r*2,r*2,g)
    }
    function label(t,x,y,size,f){
        c.font="bold "+size+"px sans-serif";c.textAlign="center"
        c.fillStyle=f||"white";c.fillText(String(t),x,y+size*.34)
    }
    const ink="#101932", gold="#ffdb56"
    function button(t,x,y,w,on){
        poly(on?gold:ink,x+10,y,x+w,y,x+w-10,y+62,x,y+62)
        label(t,x+w/2,y+30,22,on?ink:"white")
    }
    function star(x,y,r){
        glow(x,y,r*2,"#ffce15")
        const pts=[]
        for(let i=0;i<10;i++){
            const d=i%2?r*.47:r
            pts.push(x+sin(i*.6283)*d,y-cos(i*.6283)*d)
        }
        poly("#ffbb00",...pts)
        poly("#fff8a2",x,y-r,x+r*.25,y-r*.27,x,y,x-r*.25,y-r*.27)
        disc(x,y,r*.23,"white")
    }
    // Rear three-quarter silhouette with split glass, light bar and diffuser.
    function car(x,y,s,color,yaw,lift){
        c.save();c.translate(x,y);c.scale(s,s)
        poly("rgba(6,9,32,.48)",-114,5,-85,-33,85,-33,114,5)
        c.translate(0,-lift);c.rotate(yaw*.052)
        for(let i of [-1,1])rect(i*85-15,-47,30,48,"#09091c")
        c.save();c.translate(yaw*26,0)
        poly(color,-91,-53,-59,-97,-38,-104,38,-104,59,-97,91,-53)
        poly(gradient(-100,46,["#96eeff","#24446a",ink]),-76,-62,-51,-94,51,-94,76,-62)
        rect(-3,-100,6,40,color)
        for(let i of [-1,1])rect(i*92-10,-74,20,9,color)
        c.restore()
        poly(gradient(-70,63,["white",color,color,"#281839"]),-109,-45,-99,-67,-70,-72,0,-64,70,-72,99,-67,109,-45,99,-9,-99,-9)
        poly("#090e23",-99,-54,-52,-49,52,-49,99,-54,86,-27,33,-22,-33,-22,-86,-27)
        for(let i=-8;i<=8;i++)rect(i*10,-42,3,11,"#293449")
        rect(-97,-51,194,6,"#ff134d");rect(-95,-50,190,2,"#ffe1e8")
        for(let i of [-1,1])glow(i*85,-48,23,"#ff2344")
        poly(ink,-81,-12,-48,-22,48,-22,81,-12,68,-4,-68,-4)
        for(let i of [-3,-1,1,3]){disc(i*9,-13,8,"#a3bbce");disc(i*9,-13,6,ink)}
        if(s>.45)label("B U G A T T I",0,-35,10)
        glow(65*sin(time*3),-65,18,"white")
        c.restore()
    }
    function road(){
        const dusk=clamp((distance-550)/420,0,1)
        rect(0,0,1000,560,gradient(0,205,["#174dc2","#28cbff","#ffefbc"]))
        c.globalAlpha=dusk
        rect(0,0,1000,560,gradient(0,210,["#211569","#bd4dca","#ff9265"]))
        c.globalAlpha=1
        glow(766,121,140,"#ffe495");disc(766,121,49,"#fffac6")
        for(let i=0;i<2;i++){
            for(let j=-1;j<11;j++){
                const x=j*120-distance*(i+1)*.055%120,h=82+sin(j*23+i)*35+i*32
                poly(i?"#38559d":"#838adc",x-98,214,x+33,h,x+150,214)
                poly(i?"#263375":"#6872ca",x+33,h,x+150,214,x+43,161)
                if(!i)poly("#ffebe2",x+33,h,x+65,h+(214-h)*.28,x+31,h+16,x-5,h+(214-h)*.3)
            }
        }
        rect(0,188,1000,372,gradient(188,372,["#53efff","#1778ad","#103875"]))
        // Reflections travel at different speeds across the lagoon.
        for(let i=0;i<56;i++){
            const x=(i*229+time*17)%1060-60
            rect(x,199+(i*37)%226,16+i%45,2,"rgba(193,255,255,.42)")
        }
        if(dusk>0){
            c.globalAlpha=dusk
            for(let i=0;i<30;i++){
                const x=(i*43+1300-distance*.12)%1290-90,y=84+47*sin(i*14)
                rect(x,y,41,194-y,"#372775")
                rect(x,y,4,194-y,"#fd5acc")
                for(let j=y+8;j<188;j+=12)rect(x+10,j,26,3,j%3<1?"#ffc684":"#9686ea")
            }
            c.globalAlpha=1
        }
        const bend=215*sin(distance*.013)
        function project(z){
            const s=12/(12+Math.max(-5,z))
            return {x:500+bend*(1-s)*(1-s),y:178+253*s,w:450*s,s}
        }
        for(let j=48;j>=-2;j--){
            const z=j*4-distance%4
            if(z<=-9)continue
            const a=project(z),b=project(z+4),n=j+Math.floor(distance/4)
            function strip(l,r,f){
                poly(f,a.x+l*a.w,a.y+1,a.x+r*a.w,a.y+1,b.x+r*b.w,b.y,b.x+l*b.w,b.y)
            }
            strip(-1.19,1.19,n%2?"#465077":"#444e73")
            for(let i of [-1,1]){
                strip(i*1.04,i*1.15,n%2?"#fa3768":"white")
                strip(i*1.16,i*1.19,"#64ffff")
                if(n%3)strip(i*.32,i*.34,"#b6caf1")
                if(n%4===0){
                    c.save();c.translate(a.x+i*a.w*1.25,a.y);c.scale(a.s*i,a.s)
                    rect(-6,-175,12,175,ink)
                    rect(-5,-165,9,100,dusk>.5?"#ff71f4":"#7cffff")
                    if(n%8===0 && dusk<.65){
                        c.translate(0,-175)
                        for(let k=0;k<6;k++){
                            c.rotate(1.047)
                            poly(k%2?"#087375":"#0bd29a",0,0,36,-32,76,-26,108,16,65,-6,58,-16,55,-7,34,-9)
                        }
                    }
                    c.restore()
                }
            }
            if(n===Math.round(finish/4)){
                for(let k=0;k<20;k++)strip(-1+k*.1,-.9+k*.1,k%2?"white":ink)
            }
        }
        if(boost){
            for(let i=0;i<36;i++){
                const a=i*2.4,r=180+(time*730+i*29)%345
                const x=500+cos(a)*r,y=235+sin(a)*r*.69
                poly(spectrum[i%6],x,y,x+4,y+1,x+cos(a)*92,y+sin(a)*60)
            }
        }
        const objects=[]
        for(let n=next;n*36<Math.min(finish,distance+200);n++)
            objects.push({z:n*36-distance,x:itemLane(n),type:kind(n)})
        rivals.forEach((r,i)=>{
            if(r.d>distance && r.d-distance<200)objects.push({z:r.d-distance,x:r.x,color:colors[i+1]})
        })
        objects.sort((a,b)=>b.z-a.z).forEach(o=>{
            const p=project(o.z),x=p.x+p.w*.81*o.x
            if(o.color){car(x,p.y,p.s,o.color,0,0);return}
            c.save();c.translate(x,p.y);c.scale(p.s,p.s)
            if(o.type==="star")star(0,-64+sin(time*6)*8,49)
            else {
                const jump=o.type==="jump",h=jump?105:54
                poly(ink,-146,0,-106,-h,106,-h,146,0)
                for(let i=0;i<6;i++)poly(jump?"#ff7630":spectrum[i],-141+47*i,0,-94+47*i,0,-68+34*i,-h, -102+34*i,-h)
                for(let i=0;i<2;i++){
                    const y=-h*(.26+i*.38)
                    poly("white",-60,y,0,y-18,60,y,60,y+10,0,y-7,-60,y+10)
                }
            }
            c.restore()
        })
        if(started && distance<finish){
            // A moving light pool makes the next pickup lane readable well ahead of the car.
            glow(500+365*itemLane(next),429,79,"rgba(136,247,255,.65)")
        }
        const x=500+365*lane, lift=air?125*sin(air/1.24*Math.PI):0
        if(boost || !started)for(let i=0;i<6;i++){
            const a=x+(i-3)*31
            poly(spectrum[i],a,405-lift,a+32,405-lift,a+60+(i-3)*34,560,a+(i-3)*34,560)
        }
        if(abs(slip)>.19 && !air){
            for(let i of [-1,1])poly("#242746",x+80*i,415,x+96*i,415,x+96*i-slip*240,560,x+80*i-slip*240,560)
            if(rand()<.55)burst(x+80,423,2,false)
            label("DRIFT",x,290,24,gold)
        }
        car(x,430+sin(time*25)*1.3,started?1:1.48,colors[paint],slip,lift)
    }
    function workshop(){
        rect(-12,-12,1024,584,gradient(0,460,["#0b1932","#24517a","#0b263e"]))
        for(let x=0;x<1050;x+=125){
            rect(x,0,8,462,"#11233a")
            for(let y=60;y<400;y+=55)rect(x+12,y,110,3,"#396687")
            rect(x+16,130,99,92,gradient(130,92,["#66ddff","#386396"]))
            rect(x+62,130,6,92,ink);rect(x+16,171,99,6,ink)
        }
        for(let x of [160,500,840]){
            poly("rgba(176,242,255,.09)",x-40,66,x+40,66,x+210,461,x-210,461)
            rect(x-55,62,110,7,"#eaffff");glow(x,68,92,"#83edff")
        }
        rect(-12,462,1024,120,gradient(462,108,["#457996",ink]))
        for(let i=-1;i<35;i++)poly("#ffbd36",30*i,462,30*i+14,462,30*i+6,475,30*i-8,475)
        boxes.forEach(b=>{
            const x=b.x-28,y=b.y-24
            rect(x+5,y-5,56,48,"#8c4826")
            poly("#ffe0a0",x,y,x+6,y-6,x+62,y-6,x+56,y)
            rect(x,y,56,48,gradient(y,48,[b.style?"#f4bf75":"#ffdc94","#bf7035"]))
            rect(x+1,y,54,2,"#ffedbd");rect(x+22,y,12,48,"rgba(131,66,27,.38)")
            rect(x+23,y,2,48,"#ebbe76")
            if(b.style===1)label("↑↑",x+12,y+32,14,"#633a22")
            else for(let i=0;i<5;i++)rect(x+37+i*3,y+34,1+i%2,9,"#693920")
            if(b.hp<3)poly("#69351e",x,y+13,x+24,y+19,x+17,y+28,x+44,y+48,x+23,y+28,x+32,y+17)
            if(b.hp===1)poly("#442219",x+56,y,x+26,y+18,x+9,y+48,x+30,y+22)
        })
        if(!placing && (held || !score)){
            c.save();c.translate(held?px:759,held?py:286)
            glow(0,0,70+flash*85,flash?"#ffed96":"#66e8ff")
            c.rotate(-.65+flash*.65+.09*sin(time*5))
            if(tool===0){
                rect(-10,0,20,123,gradient(0,123,[gold,"#fc5725",ink]))
                rect(-48,-31,96,62,gradient(-31,62,["#ffa384","#ff382c","#7a193a"]))
                for(let x of [-54,35])rect(x,-35,19,70,gradient(-35,70,["white","#7ecbfa",ink]))
                star(0,0,23)
            }else if(tool===1){
                poly("#d7ffff",0,0,17,54,-15,54)
                rect(-16,43,32,78,"#ff8f14");rect(-6,49,12,51,ink)
            }else{
                rect(-32,0,64,86,"#a269ff");rect(-40,-4,80,23,"#6afaff")
                disc(0,62,19,gold)
            }
            c.restore()
        }
    }
    function frame(ctx,w,h,now,cover){
        c=ctx
        const dt=last?clamp((now-last)/1000,0,.055):0
        last=now
        if(!cover)update(dt)
        c.save();c.scale(w/1000,h/560)
        if(cover){c.translate(-250,-182);c.scale(1.5,1.5)}
        c.save();c.translate((rand()-.5)*shake,(rand()-.5)*shake)
        if(racing)road()
        else workshop()
        particles.forEach(p=>{
            c.save();c.translate(p.x,p.y);c.rotate(p.a);c.globalAlpha=Math.min(1,p.life*3)
            const r=p.r
            poly(p.color,-r,-r,r,-.5*r,.6*r,r,0,r*.4,-r,r*.6)
            if(p.paper)rect(-r,-r,r*1.7,1,"#ffe7b2")
            c.restore()
        })
        c.restore()
        if(!cover){
            button("‹ Games",8,6,121,false)
            if(racing){
                if(!started){
                    label("BUGATTI RAINBOW",500,72,45)
                    button("Drag to steer  •  Swipe to drift",288,126,424,false)
                    colors.forEach((v,i)=>{
                        disc(94+i*99,511,39,i===paint?"white":ink)
                        disc(94+i*99,511,30,v)
                    })
                    button("RACE  ›",671,479,296,true)
                }else{
                    button(rank+" / 4",142,6,115,false)
                    rect(279,31,388,11,ink);rect(279,31,388*Math.min(1,distance/finish),11,gold)
                    button(stars+" ★",690,6,110,true)
                    button(Math.round(speed*3.6)+" km/h",811,6,181,false)
                    if(distance>=finish){
                        rect(0,0,1000,560,"rgba(8,12,39,.66)")
                        label("Finish   #"+rank,500,200,67,gold)
                        label(stars+" stars collected",500,267,32)
                        button("Race again",355,323,290,true)
                    }
                }
            }else{
                button("Jensen   "+score,142,6,246,false)
                button(sandbox?"Sandbox":"Build "+(level+1),400,6,170,false)
                if(sandbox)button(placing?"Drag to stack  •  Tap to stop":"+ Stack boxes",591,6,394,placing)
                else {
                    rect(600,30,365,14,ink)
                    rect(600,30,365*(1-boxes.length/total),14,gold)
                }
                tools.forEach((t,i)=>button(t,5+188*i,485,183,!placing && tool===i))
                button("∞ Sandbox",570,485,234,sandbox)
                button("Rebuild",813,485,180,false)
                if(!score && !placing)button("Tap or drag to smash!",337,82,326,false)
            }
            if(notice>0 && distance<finish)button(message,377,84,246,true)
        }
        c.restore()
    }
    return {frame,down,move,up:()=>{held=false},state:()=>({placing,lane,stars,air,boost,rank,distance,paint,score,tool,sandbox,level,remaining:boxes.length})}
}
