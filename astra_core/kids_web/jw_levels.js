// Coordinates are in 384 x 216 game pixels. Each terrace is [width, height
// from top, gap to next]. A lift bridges longer gaps. IDs are stable save keys.
function jensenWorlds() {
    return [
        {name:"Dino Valley", theme:0, boss:"Fern Fang", levels:[
            {id:"fern", name:"Fern Falls",
             land:[[260,158,27],[160,150,36],[210,162,32],[170,142,84],[170,156,43],[124,123,62],[180,153,54],[132,140,52],[250,158,0]],
             lifts:[[825,130,24,0]],
             foes:[211,438,604,964,1120,1529], den:327},
            {id:"eggs", name:"Eggshell Rapids",
             land:[[170,162,93],[120,144,28],[135,120,55],[170,152,107],[160,136,48],[150,146,74],[114,122,55],[144,147,89],[180,131,48],[205,160,0]],
             lifts:[[192,136,27,0],[795,129,31,0],[1244,128,0,16],[1638,129,0,16]],
             foes:[300,485,660,1060,1207,1594], den:680},
            {id:"fang", name:"Raptor Ridge",
             land:[[185,160,45],[160,134,35],[180,158,100],[170,142,34],[172,154,65],[137,131,48],[215,158,55],[400,158,0]],
             lifts:[[602,131,0,22]],
             foes:[144,335,565,774,1052,1517], den:269, arena:true}
        ]},
        {name:"Monster Truck Mountain", theme:1, boss:"Axle Max", levels:[
            {id:"pit", name:"Pit Lane Pass",
             land:[[240,161,40],[125,128,50],[180,153,110],[140,140,32],[145,119,48],[204,152,93],[125,133,35],[186,162,82],[165,134,68],[250,158,0]],
             lifts:[[642,130,32,0],[1331,134,0,16],[1765,144,0,16]],
             foes:[170,355,565,810,1285,1724], den:502},
            {id:"lift", name:"Skyhook Quarry",
             land:[[160,156,120],[155,135,100],[145,158,38],[160,124,116],[130,144,55],[116,147,71],[118,128,77],[146,154,81],[122,128,48],[148,158,66],[204,156,0]],
             lifts:[[190,137,38,0],[455,137,0,24],[906,119,33,0],[1301,129,0,16],[1493,110,16,0],[1718,136,0,16]],
             foes:[352,606,844,1266,1678,2077], den:326},
            {id:"axle", name:"Thunder Circuit",
             land:[[202,154,52],[158,120,97],[144,148,35],[130,160,109],[174,144,77],[138,119,60],[192,152,73],[404,158,0]],
             lifts:[[434,125,27,0],[844,134,30,0],[1110,126,0,16],[1575,134,0,16]],
             foes:[128,366,574,746,1072,1539], den:548, arena:true}
        ]},
        {name:"Ghostlight Castle", theme:2, boss:"King Wisp", levels:[
            {id:"moon", name:"Moonlit Moat",
             land:[[176,160,100],[135,136,45],[182,159,120],[142,131,38],[153,150,44],[166,135,93],[133,154,71],[125,120,59],[145,153,70],[210,130,0]],
             lifts:[[198,132,0,25],[670,128,42,0],[1318,117,0,16],[1533,136,16,0],[1933,135,16,0]],
             foes:[125,353,550,814,998,1272,1694], den:960},
            {id:"bell", name:"Bell Tower Run",
             land:[[178,162,55],[144,126,118],[136,155,94],[170,130,50],[156,159,110],[132,156,69],[108,133,45],[110,112,85],[143,140,96],[164,156,45],[185,138,0]],
             lifts:[[406,123,42,0],[649,124,0,25],[1132,139,37,0],[1688,94,0,16],[1922,122,16,0]],
             foes:[143,332,575,866,1060,1314,1646,2134], den:762},
            {id:"crown", name:"The Last Lantern",
             land:[[173,160,112],[146,135,49],[165,157,105],[148,127,42],[156,150,85],[162,148,85],[132,124,65],[140,152,84],[142,132,67],[420,158,0]],
             lifts:[[201,138,38,0],[669,129,0,24],[1110,127,24,0],[1356,130,0,16],[1778,134,0,16]],
             foes:[137,381,608,856,1030,1314,1736], den:515, arena:true}
        ]}
    ]
}

function buildJensenStage(level) {
    const floors=[], items=[], foes=[]
    let x=0, checkpoint, den
    function put(kind,x,y) { items.push({kind:kind,x:x,y:y}) }
    level.land.forEach(function(row,i) {
        const w=row[0], y=row[1], end=x+w
        floors.push({x:x,y:y,w:w,ground:true})
        if(i===Math.floor(level.land.length/2)) checkpoint={x:x+20,y:y}
        if(!(level.arena && i===level.land.length-1)) {
            for(let a=x+50;a<end-15;a+=34) put("gem",a,y-18)
            if(i===0) put("shield",93,y-46)
            if(i===2 || i===level.land.length-3) put("magnet",end-38,y-57)
            if(i%2===0 && !(level.den>=x && level.den<end)) {
                floors.push({x:end-88,y:y-48,w:62})
                put("gem",end-58,y-65)
            }
            if(row[2]) put("gem",end+row[2]/2,y-49)
        }
        if(level.den>=x && level.den<end) {
            den={x:level.den+24,y:y-51}
            floors.push({x:level.den-8,y:den.y,w:64})
        }
        level.foes.forEach(function(a) {
            if(a>x && a<end) foes.push({x:a,y:y,base:y,lo:x+14,hi:end-14,dir:-1,hp:1})
        })
        x=end+row[2]
    })
    level.lifts.forEach(function(l) {
        floors.push({x:l[0],y:l[1],w:58,lift:l})
    })
    let boss=null
    if(level.arena) {
        boss={boss:true,x:x-135,y:158,base:158,lo:x-315,hi:x-54,dir:-1,hp:3,cool:0}
        foes.push(boss)
    }
    return {floors:floors,items:items,foes:foes,den:den,checkpoint:checkpoint,
            boss:boss,width:x,goal:x-40,ground:level.land[0][1]}
}
