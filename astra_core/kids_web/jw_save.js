// The host supplies read and write of a single opaque string per local player.
function jensenSave(read,write,levels) {
    let data={}, durable=true
    try { data=JSON.parse(read() || "{}") || {} } catch(e) { durable=false }
    const records={}
    levels.forEach(function(l) {
        const r=data[l.id] || {}
        records[l.id]={cleared:r.cleared===true,bone:r.bone===true,
                       best:Math.max(0,Math.min(999,Number(r.best)|0))}
    })
    function persist() {
        try { write(JSON.stringify(records)); durable=true } catch(e) { durable=false }
    }
    return {
        records:records,
        durable:function(){return durable},
        open:function(i){return i===0 || records[levels[i-1].id].cleared},
        bones:function(){return levels.filter(function(l){return records[l.id].bone}).length},
        finish:function(id,count,bone) {
            const r=records[id]
            r.cleared=true
            r.best=Math.max(r.best,count)
            r.bone=r.bone || bone
            persist()
        }
    }
}
