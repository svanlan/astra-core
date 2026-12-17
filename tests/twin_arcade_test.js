// node tests/twin_arcade_test.js
const assert = require("node:assert/strict")
const fs = require("node:fs")
const vm = require("node:vm")
const scope = {}
vm.runInNewContext(fs.readFileSync(__dirname+"/../astra_core/kids_web/twin_arcade.js","utf8"),scope)
const ctx = new Proxy({}, {get:()=>()=>({addColorStop(){}})})
const cues = []
let exits = 0, now = 1000
const open = key => scope.createArcade(key,name=>cues.push(name),()=>exits++)
function advance(game,frames) {
    for(let i=0;i<frames;i++) game.frame(ctx,1024,590,now+=50,false)
}
function tap(game,x,y){game.down(x,y);game.up()}

const race=open("bugatti")
tap(race,195,510)
assert.equal(race.state().paint,1)
tap(race,94,510)
assert.equal(race.state().paint,0)
race.down(500,320)
advance(race,52)
assert.equal(race.state().stars,1)
assert.ok(race.state().boost>0)
race.move(890,330)
advance(race,6)
assert.ok(race.state().lane>.75)
race.move(500,300)
advance(race,28)
assert.ok(race.state().air>0)
race.up()
advance(race,920)
assert.ok(race.state().distance>=1650 && cues.includes("win"))
tap(race,500,360)
assert.equal(race.state().distance,0)
tap(race,50,30)
assert.equal(exits,1)

const game=open("crusher")
const initial=game.state().remaining
tap(game,500,438)
assert.equal(game.state().remaining,initial)
assert.ok(game.state().score>0)
tap(game,500,438)
assert.ok(game.state().remaining<initial)
tap(game,460,519)
game.down(500,360)
advance(game,15)
game.up()
assert.ok(cues.includes("pop"))
const stopped=game.state().score
advance(game,12)
assert.equal(game.state().score,stopped)
tap(game,701,517)
assert.ok(game.state().sandbox)
tap(game,721,30)
tap(game,96,342)
assert.equal(game.state().remaining,initial+1)
tap(game,268,520)
assert.ok(!game.state().placing)
for(let y=438;y>80;y-=50){
    game.down(50,y)
    game.move(950,y)
    game.up()
}
advance(game,30)
assert.ok(game.state().level===1 && game.state().remaining>0)
assert.ok(game.state().sandbox && game.state().score>0)
