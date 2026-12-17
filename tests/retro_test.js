const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict")
const api={}
for(const name of ["retro","jw_art","jw_font"])
    vm.runInNewContext(fs.readFileSync(__dirname+"/../astra_core/kids_web/"+name+".js","utf8"),api)
const ctx=new Proxy({}, {get:()=>()=>{}})
const host={save(){},exit(){},sound(){},music(){},best(){return 0}}
assert.equal(api.retroList().length,8)
for(const [id] of api.retroList()){
    const g=api.retroGame(id,api.jensenArt(),api.jensenFont,host,1)
    g.paint(ctx,0,true)
    g.press(g.button(190,99),true)
    assert.equal(g.state.mode,"play")
    const four=id==="frog"||id==="maze"
    assert.equal(g.button(38,119),four?"a":"")
    assert.equal(g.button(38,191),four?"b":"")
    assert.equal(g.button(337,185),four?"":"b")
    assert.equal(g.button(192,155),"")
    g.touch(1,19,155,"press")
    g.touch(2,id==="maze"?38:352,id==="maze"?119:id==="frog"?155:130,"press")
    assert(g.down("l") && g.down("a"))
    g.touch(1,57,155,"move")
    assert(!g.down("l") && g.down("r") && g.down("a"))
    g.touch(2,350,12,"move")
    assert(!g.down("a") && g.down("r"))
    g.touch(1,0,0,"release")
    g.touch(2,0,0,"release")
    assert(!g.down("r"))
    for(let i=0;i<1800;i++){
        g.press("l",i%100<45);g.press("r",i%100>55)
        g.press("a",i%36<20);g.press("b",i%47<8)
        g.step()
        if(i%120===0)g.paint(ctx,0,false)
    }
    assert(Number.isFinite(g.state.score))
    g.blur()
    assert.notEqual(g.state.mode,"play")
    console.log(id,g.state.score,g.state.stage)
}
const store={},f={child:"test",games:{frog:{epoch:0,score:12}}}
const open=()=>api.forgeSession(f,"frog",k=>store[k],(k,v)=>store[k]=v,()=>{})
open().save(150,2,22)
assert.equal(open().data.score,150)
f.games.frog={epoch:1,score:3}
assert.equal(open().data.score,3)
