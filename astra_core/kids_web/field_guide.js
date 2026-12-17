// Shared by Qt and Kids Web. Only server-approved rows can be selected.
function fieldChild(name) {
    return String(name || "Jensen").trim().toLowerCase().replace(/[^a-z0-9]+/g,"_").replace(/^_+|_+$/g,"") || "jensen"
}
function fieldRows(data, group) {
    const rows = data.items || []
    const index = group === "stars" ? data.favorites : group === "recent" ? data.history.map(h => h.id) : null
    return index ? index.map(id => rows.find(r => r.id === id)).filter(Boolean)
                 : group ? rows.filter(r => r.category === group) : rows
}
function fieldCategories(data) {
    return (data.categories || []).map(c => {
        const cover = data.items.find(i => i.category === c.id)
        return cover ? Object.assign({}, c, {tile:cover.tile}) : null
    }).filter(Boolean)
}
function fieldPick(data, daily, current) {
    const rows = data.items.filter(i => daily || i.id !== current)
    return rows.length ? rows[daily ? data.day * 37 % rows.length : Math.floor(Math.random()*rows.length)] : data.items[0]
}
function fieldEvent(data, event) {
    if (event.op === "visit") {
        data.history = [{id:event.id}].concat(data.history.filter(h => h.id !== event.id)).slice(0,40)
    } else {
        data.favorites = data.favorites.filter(k => k !== event.id)
        if (event.on) data.favorites.unshift(event.id)
    }
}
function fieldRelated(data, item) {
    const links = {dino:"wild",wild:"sea",space:"tech",cars:"trucks",trucks:"build",build:"science",
        air:"space",rail:"build",sea:"wild",earth:"world",world:"earth",body:"science",science:"tech",tech:"space"}
    const pairs = {"dino-10":"wild-0","wild-0":"dino-10","sea-1":"wild-12","wild-12":"sea-1",
        "space-4":"tech-3","tech-3":"space-4","air-13":"science-5","earth-10":"science-8",
        "science-8":"earth-10","earth-0":"world-7","world-7":"earth-0","body-6":"tech-8",
        "trucks-8":"science-3","build-5":"science-2","space-0":"tech-11","body-0":"tech-9",
        "cars-5":"tech-10","rail-0":"science-11","science-0":"tech-8","sea-0":"dino-0"}
    const peers = fieldRows(data,item.category)
    const next = peers[(peers.findIndex(x=>x.id===item.id)+1)%peers.length]
    const other = data.items.find(i=>i.id===pairs[item.id]) || data.items.find(i=>i.category===links[item.category])
    return [next,other].filter(i=>i && i.id !== item.id)
}
function fieldScale(data,item) {
    if (!item || !item.value) return []
    const list = data.items.filter(i=>i.category===item.category && i.value)
    const peer = list.find(i=>i.tile===(item.category==="space"?3:0) && i.id!==item.id)
        || list.find(i=>i.id!==item.id && i.value!==item.value)
    return peer ? [item,peer] : []
}
function fieldSize(i) {
    return i.name + ", about " + i.value + (i.unit==="km"?" kilometers across":i.unit==="m"?" meters long":" kilometers per hour on a track")
}
function fieldSpot(item) {
    if (!item || item.art) return null
    return ({
        "dino-0":[68,33,"Look at those jaws! A T-Rex could bite through bone."],
        "dino-2":[54,29,"Those plates grew out of the skin. Can you count them?"],
        "wild-0":[53,65,"An elephant can use its trunk like a hand and a nose."],
        "wild-2":[48,42,"Stretch up like a giraffe reaching a tree!"],
        "space-3":[54,52,"The blue parts show water. The white swirls are clouds."],
        "space-6":[74,52,"These rings are made of many little pieces of ice."],
        "trucks-0":[66,70,"Bumpy tire ridges grab dirt. Try making tire tracks in sand with a toy."],
        "cars-0":[42,59,"Air flows through openings to help cool the engine."],
        "build-0":[24,68,"A scoop with teeth can break up hard soil."],
        "air-2":[51,26,"These long blades are wings that go around and around."],
        "rail-0":[47,72,"The rods help the big wheels turn together."],
        "sea-5":[55,74,"An octopus can bend its arms without any bones."],
        "earth-0":[50,38,"Hot gas can carry ash high above a volcano."],
        "world-0":[48,35,"Look through the gaps. Wind can blow between the bars."],
        "body-5":[52,48,"The colored ring around your pupil is called the iris."],
        "science-4":[53,53,"Count the teeth. A small gear can turn faster than a big one."],
        "tech-1":[53,40,"Find a joint. Bend your own elbow like a robot!"]
    })[item.id] || null
}
function fieldSound(i) {
    return i && ({"cars-0":1,"cars-1":1,"cars-6":1,"cars-10":2,"cars-11":2,"cars-12":2,
        "trucks-0":1,"trucks-10":1,"rail-0":3,"air-2":4,"air-11":4,"earth-9":5,"body-1":6,
        "tech-0":7,"tech-15":7,"sea-1":8,"wild-12":8})[i.id] || 0
}
