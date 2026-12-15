// One road simulation for Qt Canvas and the iPad. Distances in metres.
function newDrive() {
    return { x: 0, velocity: 0, speed: 0, distance: 0, stars: 0, next: 1,
        flash: 0, left: false, right: false, brake: false, turbo: false, last: 0 }
}

function releaseDrive(d) {
    d.left = d.right = d.brake = d.turbo = false
    d.last = 0
}

function starLane(n) {
    return [0, -0.6, 0, 0.6, 0.6, 0, -0.6, -0.6, 0, 0.6][(n-1)%10]
}

function advanceDrive(d, now) {
    const dt = d.last ? Math.min(0.08, Math.max(0, (now - d.last)/1000)) : 0
    d.last = now
    const steer = Number(d.right) - Number(d.left)
    const target = d.brake ? 0 : d.turbo ? 36 : 17
    d.speed += Math.max(-45*dt, Math.min(20*dt, target-d.speed))
    d.velocity += (steer * 1.65 - d.velocity) * Math.min(1, dt * 13)
    d.x = Math.max(-0.83, Math.min(0.83, d.x + d.velocity * dt * Math.min(1, d.speed/5)))
    d.distance += d.speed * dt
    d.flash = Math.max(0, d.flash-dt)
    if (d.distance >= d.next * 35) {
        if (Math.abs(d.x-starLane(d.next)) < 0.33) {
            d.stars++
            d.flash = 0.55
        }
        d.next++
    }
}

function road(ctx,w,h,d) {
    const horizon = h*0.32, ground = Math.min(h*0.76,h-85), center = w/2
    const half = Math.min(w*0.44,h*0.94)
    function polygon(color, pts) {
        ctx.fillStyle = color
        ctx.beginPath()
        ctx.moveTo(pts[0],pts[1])
        for(let i=2;i<pts.length;i+=2) ctx.lineTo(pts[i],pts[i+1])
        ctx.closePath()
        ctx.fill()
    }
    function disc(color,x,y,r) {
        ctx.fillStyle=color
        ctx.beginPath()
        ctx.arc(x,y,r,0,Math.PI*2)
        ctx.fill()
    }
    const sky=ctx.createLinearGradient(0,0,0,horizon)
    sky.addColorStop(0,"#20145b")
    sky.addColorStop(0.58,"#cf488c")
    sky.addColorStop(1,"#ffad6a")
    ctx.fillStyle=sky
    ctx.fillRect(0,0,w,h)
    disc("#ffeb9b",w*0.68,h*0.21,h*0.088)
    for(let j=0;j<2;j++){
        for(let i=-1;i<14;i++){
            const x=i*w/11+j*w/23, top=horizon-h*(0.13-j*0.06)*(0.65+0.5*Math.cos(i*7.8+j))
            polygon(j?"#41286b":"#814182",[x-w/8,horizon,x,top,x+w/9,horizon])
        }
    }
    ctx.fillStyle="#154563"
    ctx.fillRect(0,horizon,w,h-horizon)
    const bend=Math.sin(d.distance/85)*half*0.38
    function point(z) {
        const k=11/(11+z)
        return {x:center+bend*(1-k)*(1-k), y:horizon+(ground-horizon)*k, r:half*k}
    }
    function band(a,b,left,right,color) {
        polygon(color,[a.x+a.r*left,a.y,a.x+a.r*right,a.y,b.x+b.r*right,b.y,b.x+b.r*left,b.y])
    }
    const far={x:center+bend,y:horizon,r:0}, near=point(-8)
    band(far,near,-1,1,"#232445")
    for(let i=0;i<18;i++){
        const y=horizon+h*0.68*Math.pow(((i+d.distance/8)%18)/18,2)
        ctx.fillStyle="#286083"
        ctx.fillRect(0,y,w,1.5)
    }
    let a=far
    for(let i=42;i>=-3;i--){
        const z=Math.max(-8,i*3-d.distance%3)
        const b=point(z)
        band(a,b,-1,1,"#242543")
        const phase=(i+Math.floor(d.distance/3))%2
        for(let side=-1;side<=1;side+=2){
            band(a,b,side,side*1.07,phase?"#ff5878":"#fff2d4")
            if(phase) band(a,b,side*0.32,side*0.34,"#c3cff4")
            if(i<38 && (i+Math.floor(d.distance/3))%4===0){
                const x=b.x+side*b.r*1.14
                ctx.fillStyle="#101432"
                ctx.fillRect(x-b.r*0.012,b.y-b.r*0.25,b.r*0.024,b.r*0.25)
                disc("#66faff",x,b.y-b.r*0.25,b.r*0.032)
            }
        }
        a=b
    }
    for(let n=d.next+2;n>=d.next;n--){
        const p=point(35*n-d.distance)
        const x=p.x+p.r*starLane(n), y=p.y-p.r*0.10, r=Math.max(6,p.r*0.091)
        const pts=[]
        for(let i=0;i<10;i++){
            const angle=i*Math.PI/5-Math.PI/2, radius=i%2?r*0.5:r
            pts.push(x+radius*Math.cos(angle),y+radius*Math.sin(angle))
        }
        polygon("#ffcf24",pts)
        ctx.strokeStyle="#fff6a6"; ctx.lineWidth=2; ctx.stroke()
    }
    if(d.flash>0){
        ctx.save()
        ctx.globalAlpha=d.flash/0.55
        ctx.fillStyle="#fff298"
        ctx.textAlign="center"
        ctx.font="bold 30px sans-serif"
        ctx.fillText("+1",center+d.x*half,h*(0.34+d.flash*0.32))
        ctx.restore()
    }
    return {x:center+d.x*half,y:ground,scale:Math.min(w*0.0011,h*0.0024)}
}
