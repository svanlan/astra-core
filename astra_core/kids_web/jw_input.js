// One owner per finger/key. Dragging between arrows changes direction.
function jensenInput(action) {
    let held={}
    function has(k){return Object.keys(held).some(function(id){return held[id]===k})}
    function press(id,k) {
        if(held[id]===k)return
        held[id]=k
        if(k)action(k)
    }
    function release(id){delete held[id]}
    const keys={ArrowLeft:"left",a:"left",ArrowRight:"right",d:"right",
        ArrowUp:"up",w:"up",ArrowDown:"down",s:"down"," ":"jump",Enter:"jump",
        Escape:"pause",p:"pause",m:"mute",r:"retry"}
    return {held:has,release:release,reset:function(){held={}},
        key:function(key,down,repeat) {
            const k=keys[key]
            if(!k)return false
            if(!down)release("k"+key)
            else if(!repeat)press("k"+key,k)
            return true
        },
        touch:function(id,x,y,mode,drag){
            if(drag && held[id]!=="left" && held[id]!=="right")return
            let k=""
            if(y<34 && x>344)k="pause"
            else if(y<34 && x>304)k="mute"
            else if(mode==="map") {
                if(y>=48 && y<165 && x>=9 && x<375) {
                    const w=Math.floor((x-9)/122)
                    if(y<114)k="world"+w
                    else k="pick"+(w*3+Math.max(0,Math.min(2,Math.floor(((x-9)%122-7)/36))))
                } else if(y>=165 && x>=250)k="jump"
                else if(y>=165)k=x<100?"prev":"next"
            } else if(mode==="play") {
                if(y>145 && x<130)k=x<62?"left":"right"
                else if(y>40 && x>185)k="jump"
            } else if(x>=102 && x<=282 && y>=85 && y<178)k=y<119?"jump":y<146?"retry":"map"
            if(!drag || k==="left" || k==="right")press(id,k)
        }}
}
