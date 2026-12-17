// Run with node tests/jensen_world_test.js. No platform or real progress needed.
const assert = require("node:assert/strict")
const fs = require("node:fs")
const vm = require("node:vm")
const api = {}
const root = __dirname+"/../astra_core/kids_web/"
for (const name of ["engine","levels","input","save","art","font","view"])
    vm.runInNewContext(fs.readFileSync(root+"jw_"+name+".js","utf8"),api)
const ctx=new Proxy({}, {get:()=>()=>({addColorStop(){}})})
const render=api.jensenView(ctx,api.jensenArt(),api.jensenFont)
render()
let data="", track=-1
function open(){
    return api.jensenGame(api.jensenWorlds(),api.buildJensenStage,api.jensenSave,api.jensenInput,{
        read:()=>data,write:v=>data=v,music:id=>track=id,sound(){},exit(){}
    })
}
let g=open()
render(g)
const key=(name,down=true)=>g.input.key(name,down,false)
function tap(k){key(k);key(k,false)}
function advance(n){while(n--)g.step()}
assert.equal(g.levels.length,9)
g.input.touch(1,158,132,"map",false)
assert.equal(g.mode,"map")
g.input.touch(1,24,130,"map",false)
assert.equal(track,0)
g.input.touch(3,80,184,"play",false)
g.input.touch(4,340,184,"play",false)
advance(16)
assert(g.p.x>68 && g.p.y<100)
g.input.release(4)
assert(g.input.held("right"))
g.blur()
assert.equal(g.mode,"pause")
assert.equal(track,-1)
tap("Escape")
assert(!g.input.held("right"))
key("ArrowRight")
advance(160)
assert(g.p.x<150 && g.p.hp===3,"unlimited fall retry")
g=open()

// Traverse with real input only. Jump at edges, chase bosses from above,
// and steer through each optional den before heading for the exit.
function run() {
    let deaths=0
    for(let frame=0;frame<5000 && g.mode==="play";frame++){
        const p=g.p,s=g.stage
        if(frame%120===0)render(g)
        if(g.retry===42)deaths++
        const den=!s.checkpoint
        let target=s.goal+10
        let jump=false
        if(den && !g.bone){
            target=p.y>120?153:256
            jump=!!p.floor
        } else if(!den && !g.bone && p.x>s.den.x-110 && p.x<s.den.x+30){
            target=s.den.x
            jump=!!p.floor && p.x>s.den.x-82
        } else if(s.boss && s.boss.hp && p.x>s.width-350){
            target=s.boss.x
            jump=!!p.floor
        } else if(p.floor){
            const end=p.floor.x+p.floor.w
            jump=end-p.x<14 && end<s.width
            if(!p.floor.ground && !p.floor.lift)jump=false
            if(s.foes.some(f=>f.hp && !f.boss && f.x-p.x>35 && f.x-p.x<52))jump=true
        }
        if(!p.floor && p.bounce && p.vy>1 && p.y>108 && !den){
            const safe=s.floors.some(f=>f.ground && p.x>=f.x-2 && p.x<f.x+f.w-34 && p.y<=f.y)
            if(!safe || (target===s.den.x && p.y>=s.den.y))jump=true
        }
        key("ArrowRight",p.x<target-3)
        key("ArrowLeft",p.x>target+3)
        if(jump){key(" ",false);key(" ")}
        g.step()
    }
    console.log(g.level.id,g.mode,Math.round(g.p.x),g.count,g.bone,deaths)
    assert.equal(g.mode,"win")
    assert(g.flag && g.count>0 && g.bone)
    if(g.stage.boss)assert.equal(g.stage.boss.hp,0)
    render(g)
}
for(let i=0;i<9;i++){
    assert.equal(g.index,i)
    tap("Enter")
    run()
    g=open()
    assert.equal(g.save.bones(),i+1)
}
const previous=g.save.records.fern.best
g.save.finish("fern",0,false)
assert.equal(open().save.records.fern.best,previous)
assert.equal(open().save.bones(),9)
const unavailable=api.jensenSave(()=>{throw Error("storage blocked")},()=>{throw Error("full")},g.levels)
unavailable.finish("fern",5,false)
assert(!unavailable.durable() && unavailable.open(1))
data="{"
assert.equal(open().index,0)
