// Browser adapter. A standalone host needs only a canvas, asset URL and exit callback.
function mountJensen(canvas,base,exit,slot,session) {
    canvas.width=384
    canvas.height=216
    canvas.style.touchAction="none"
    canvas.style.imageRendering="pixelated"
    const draw=jensenView(canvas.getContext("2d"),jensenArt(),jensenFont)
    const AC=window.AudioContext || window.webkitAudioContext
    let ac=null,track=null,wanted=-1,frame=0,closed=false
    const clips={},listeners=[]
    function play(id,loop){
        if(!ac || !clips[id] || closed)return null
        const src=ac.createBufferSource()
        src.buffer=clips[id]
        src.loop=loop
        src.connect(ac.destination)
        src.start()
        return src
    }
    function music(id){
        wanted=id
        if(track)track.stop()
        track=id<0?null:play(id,true)
    }
    function unlock(){
        if(!AC)return
        if(!ac){
            try{ac=new AC()}catch(e){return}
            for(const id of [0,1,2,"jump","gem","flag","hurt","bounce","win"]){
                fetch(typeof base==="function"?base(id):base+"jw_"+id+".wav").then(r=>r.arrayBuffer()).then(buf=>{
                    if(closed)return
                    ac.decodeAudioData(buf,function(clip){
                        clips[id]=clip
                        if(wanted===id && !closed)music(id)
                    },function(){})
                }).catch(function(){})
            }
        }
        if(ac.state==="suspended")ac.resume().catch(function(){})
    }
    const key=slot || "jensens-world.v1"
    const g=jensenGame(jensenWorlds(),buildJensenStage,jensenSave,jensenInput,{
        read:()=>session?JSON.stringify(session.data.records):localStorage.getItem(key),
        write:data=>session?session.save(0,1,0,data):localStorage.setItem(key,data),
        music:music,sound:id=>play(id,false),exit:exit
    })
    function listen(el,event,fn){
        el.addEventListener(event,fn)
        listeners.push(()=>el.removeEventListener(event,fn))
    }
    function pointer(e,drag){
        const r=canvas.getBoundingClientRect()
        g.input.touch(e.pointerId,(e.clientX-r.left)*384/r.width,(e.clientY-r.top)*216/r.height,g.mode,drag)
    }
    listen(canvas,"pointerdown",e=>{
        e.preventDefault()
        unlock()
        canvas.setPointerCapture(e.pointerId)
        pointer(e,false)
    })
    listen(canvas,"pointermove",e=>pointer(e,true))
    for(const type of ["pointercancel","pointerup","lostpointercapture"])
        listen(canvas,type,e=>g.input.release(e.pointerId))
    for(const type of ["keydown","keyup"])listen(window,type,e=>{
        if(e.ctrlKey || e.metaKey || e.altKey || e.target.matches?.("input,textarea,[contenteditable=true]"))return
        if(type==="keydown")unlock()
        if(g.input.key(e.key.length===1?e.key.toLowerCase():e.key,type==="keydown",e.repeat))e.preventDefault()
    })
    listen(window,"blur",g.blur)
    listen(document,"visibilitychange",()=>{if(document.hidden)g.blur()})
    function stop(){
        if(closed)return
        closed=true
        cancelAnimationFrame(frame)
        listeners.forEach(off=>off())
        music(-1)
        if(ac)ac.close().catch(function(){})
    }
    function loop(now){
        if(!canvas.isConnected)return stop()
        g.advance(now)
        draw(g)
        frame=requestAnimationFrame(loop)
    }
    frame=requestAnimationFrame(loop)
    stop.game=g
    return stop
}
