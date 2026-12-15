// Run with node tests/garage_drive_test.js. The road has no clock or network dependency.
const assert = require("node:assert/strict")
const vm = require("node:vm")
const fs = require("node:fs")
const drive = vm.createContext({})
vm.runInContext(fs.readFileSync(__dirname + "/../astra_core/kids_web/garage_drive.js","utf8"),drive)
for (const fps of [20,30,60]) {
    const d = drive.newDrive()
    let t=100
    drive.advanceDrive(d,t)
    function run(seconds) {
        for(let i=0;i<fps*seconds;i++) drive.advanceDrive(d,t+=1000/fps)
    }
    run(3)
    assert.equal(d.stars,1)
    d.left=true
    d.turbo=true
    run(1)
    assert.equal(d.x,-0.83)
    assert.equal(d.speed,36)
    assert.equal(d.stars,2)
    d.left=false
    d.right=true
    run(2)
    assert.equal(d.x,0.83)
    d.brake=true
    run(1)
    const stop=d.distance
    run(1)
    assert.equal(d.distance,stop)
    drive.releaseDrive(d)
    drive.advanceDrive(d,t+=60000)
    assert.equal(d.distance,stop)
    assert.ok(!d.right && !d.brake && !d.turbo)
}
