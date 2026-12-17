function mountRetro(canvas,key,session,exit){
    canvas.width=384;canvas.height=216
    canvas.style.imageRendering="pixelated"
    canvas.style.touchAction="none"
    const ctx=canvas.getContext("2d"),pad={}
    const clips={},AC=window.AudioContext||window.webkitAudioContext
    let audio=null,track=null,frame=0,closed=false,playing=false
    const song=retroList().findIndex(row=>row[0]===key)%3
    function cue(name,loop){
        if(!clips[name]||closed)return null
        const source=audio.createBufferSource()
        source.buffer=clips[name];source.loop=loop
        source.connect(audio.destination);source.start()
        return source
    }
    function music(on){
        playing=on
        if(track)track.stop()
        track=on?cue(song,true):null
    }
    function unlock(){
        if(!AC)return
        if(!audio){
            audio=new AC()
            for(const name of [song,"jump","bounce","gem","hurt","win"]){
                fetch("/kids/jw_"+name+".wav").then(r=>r.arrayBuffer()).then(raw=>{
                    if(!closed)audio.decodeAudioData(raw,buffer=>{
                        clips[name]=buffer
                        if(name===song && playing)music(true)
                    },()=>{})
                }).catch(()=>{})
            }
        }
        if(audio.state==="suspended")audio.resume().catch(()=>{})
    }
    const game=retroGame(key,jensenArt(),jensenFont,{sound:name=>cue(name,false),music,exit,
        save:session.save,best:()=>session.data.score},session.data.stage)
    function touch(e,phase){
        const r=canvas.getBoundingClientRect()
        game.touch(e.pointerId,(e.clientX-r.left)*384/r.width,(e.clientY-r.top)*216/r.height,phase)
    }
    canvas.onpointerdown=e=>{e.preventDefault();unlock();canvas.setPointerCapture(e.pointerId);touch(e,"press")}
    canvas.onpointermove=e=>touch(e,"move")
    canvas.onpointerup=canvas.onpointercancel=canvas.onlostpointercapture=e=>game.touch(e.pointerId,0,0,"release")
    function keyEvent(e){
        const k=retroKeys(e.key)
        if(!k||e.ctrlKey||e.metaKey||e.altKey)return
        e.preventDefault()
        if(!e.repeat){unlock();game.press(k,e.type==="keydown")}
    }
    function poll(){
        const p=Array.from(navigator.getGamepads?.()||[]).find(Boolean)
        const hit=i=>p?.buttons[i]?.pressed
        const state={l:hit(14)||p?.axes[0]<-.4,r:hit(15)||p?.axes[0]>.4,
            a:hit(0)||hit(12)||p?.axes[1]<-.4,b:hit(1)||hit(13)||p?.axes[1]>.4,pause:hit(9),exit:hit(8)}
        for(const k in state)if(!!state[k]!==!!pad[k]){
            if(state[k])unlock()
            game.press(k,!!state[k]);pad[k]=state[k]
        }
    }
    function loop(t){
        if(closed)return
        poll()
        if(closed)return
        game.paint(ctx,t,false)
        frame=requestAnimationFrame(loop)
    }
    window.addEventListener("keydown",keyEvent);window.addEventListener("keyup",keyEvent)
    window.addEventListener("blur",game.blur)
    frame=requestAnimationFrame(loop)
    return {state:game.state,stop(){
        closed=true;cancelAnimationFrame(frame);music(false)
        window.removeEventListener("keydown",keyEvent);window.removeEventListener("keyup",keyEvent)
        window.removeEventListener("blur",game.blur)
        if(audio)audio.close().catch(()=>{})
    }}
}
