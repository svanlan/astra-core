// Original indexed sprites. Bottom-centre registration lets frames share feet.
function jensenArt() {
    const palette={
        K:"#171732",S:"#352952",s:"#544575",h:"#673139",H:"#ad4b32",a:"#f47942",
        r:"#b52248",R:"#fa3c46",P:"#ff8880",f:"#e88055",F:"#ffb573",L:"#ffdda0",
        Y:"#ffbd29",y:"#fff16b",W:"#fffbee",b:"#263488",B:"#315dec",c:"#46baff",
        C:"#86ffff",D:"#121526",d:"#222740",g:"#414663",G:"#788ab1",
        t:"#176267",v:"#278a62",V:"#78cc32",A:"#caf352",p:"#9a4ae5",u:"#ed8aff"
    }
    const atlas={
        boy:[
            ".....KKKKKK.....",
            "...KKRRRRRRK....",
            "..KRRRPRRyyRK...",
            "..KRRRRRRYYRKKK.",
            ".KrrrrrRRRRRRRRK",
            "..KhhhhhKKKKKKK.",
            "..KhHHhFLLFFFK..",
            "..KhhhFFFLFKFK..",
            "..KfFhFFFLLKFLK.",
            "...KffFFFFFPPK..",
            "....KffFKWWKK...",
            "...KrKKFFFFK....",
            "..KYRRYyyyyYK...",
            ".KhYRrRYYKBBK...",
            ".KhYKBBccBBcK...",
            ".KhhKBBccBBbK...",
            "..KKKbbBBbbBK...",
            "....KbbbbbbbK..."],
        pup:[
            "............KKKKK...",
            "..........KKgGGggK..",
            ".........KddgggddK..",
            ".........KDdKddWWK..",
            ".........KDDKddWKKKK",
            "K........KDDKdddgDKK",
            "KdK.....KKDKDddDDDK.",
            ".KdKKKKKdYKKDKKKRK..",
            "..KgggggdRYYRK..K...",
            "..KdddddddRRK.......",
            "..KdddddddddK.......",
            "..KDDDDDDDdK........",
            "...KKKKKKKK........."],
        dino:[
            ".........K..KK....",
            "........KRKKRRK...",
            ".......KAVVVVVKKK.",
            "....KK.KVVVAWKVVVK",
            "...KRRKVAAVVWKVVVK",
            "..KRVVVAAVVVVVKKK.",
            "KKVVVVVVVVVLYWK...",
            "KAVVVVVVVVVLLK....",
            ".KtVVVVVVLLLK.....",
            "..KtttttLLLK......",
            "...KvKKKKKvK......",
            "...KvvK..KvvK.....",
            "...KKKK..KKKK....."],
        truck:[
            "......KKKKKKK.....",
            ".....KYYYYYYYK....",
            "....KYaKcCCKcK....",
            ".KKKKYaKbbCKbKKKK.",
            "KYYYYYaKKKKKKYYWyK",
            "KaaaaaaHHHaaaHHHHK",
            ".KKKKKKKKKKKKKKKK.",
            ".KgggK......KgggK.",
            "KgDDdgK....KgDDdgK",
            "KdGYGdK....KdGYGdK",
            "KKdDdKK....KKdDdKK",
            ".KKKKK......KKKKK."],
        ghost:[
            ".......CC.......",
            "......CWWCC.....",
            "....CCWWWWWC....",
            "...CWWWCCCCWC...",
            "..CWWCCccccCC...",
            "..CWCcbKKKKbcC..",
            "..CWcbKYYKYYbC..",
            "..CCcbKyyKyybC..",
            ".CCccbKKKKKKbC..",
            "CWCCccbbbbbbCC..",
            ".CCWCCccccCCWCC.",
            "...CCWWCCCWWWCC.",
            "..CCcCCWWWCC.CC.",
            "..C...CCWC......",
            "........C......."],
        gem:["..KKK..",".KyyyK.","KyWyyYK","KyyYYaK",".KYYaK.","..KaK..","...K..."],
        heart:[".KK.KK.","KPPKRPK","KPRRRRK","KRRRRrK",".KRRrK.","..KrK..","...K..."],
        bone:[".KK......KK.","KyyK....KyyK","KYWKKKKKKWYK",".KyyyyyyyyK.","KYYaaaaaaYYK","KYYK....KYYK",".KK......KK."],
        crown:["K...K...K","Ky.KyK.yK","KyyYyYyyK",".KYYYYYK.",".KYRBRYK.",".KKKKKKK."],
        magnet:["KKK.KKK","KWC.KCW","KRR.RRK","KRR.RRK","KRRRRRK",".KrrrK.","..KKK.."],
        shield:["..CCC..",".CWWWc.","CWCCCCc","CWCCccc","CCccccb",".ccccb.","..bbb.."]
    }
    const runs={}
    Object.keys(atlas).forEach(function(k) {
        const rows=atlas[k], spans=[]
        rows.forEach(function(row,y){
            for(let i=0;i<row.length;){
                let j=i+1
                while(row[j]===row[i])j++
                if(row[i]!==".")spans.push([i-Math.floor(row.length/2),y-rows.length,j-i,row[i]])
                i=j
            }
        })
        runs[k]=spans
    })
    function draw(c) {
        function box(x,y,w,h,color){
            c.fillStyle=color;c.fillRect(Math.round(x),Math.round(y),w,h)
        }
        function sprite(k,x,y,z,dir,gold){
            for(const r of runs[k]){
                const col=gold && r[3]==="R"?"Y":r[3]
                box(x+z*(dir<0?-r[0]-r[2]:r[0]),y+z*r[1],r[2]*z,z,palette[col])
            }
        }
        function actor(x,y,dir,z,t,run,air,dog,bones){
            const phase=run?Math.floor(t/5)%4:0
            const bob=air?0:run?phase%2:Math.floor(t/42)%2
            function rect(a,b,w,h,k){box(x+(dir<0?-a-w:a)*z,y+b*z,w*z,h*z,palette[k])}
            const stride=air?3:phase===1?2:phase===3?-2:0
            if(dog) {
                for(let i=0;i<4;i++) {
                    const a=[-7,-5,-1,1][i]+(i%2?stride:-stride)
                    rect(a,-5,3,5,"K");rect(a+1,-4,1,3,i%2?"g":"d")
                }
                sprite("pup",x,y-(3+bob)*z,z,dir)
                if(t%16<8)rect(-10,-12-bob,2,3,"d")
                if(bones>=3)rect(0,-8-bob,4,2,"c")
                if(bones>=9)sprite("crown",x+dir*4*z,y-(15+bob)*z,z,dir)
                return
            }
            for(let i=0;i<2;i++){
                const a=i?stride:-stride-4, lift=air&&i?2:0
                rect(a,-7-lift,4,6,"K");rect(a+1,-6-lift,2,4,"B")
                rect(a,-3-lift,6,3,"K");rect(a+1,-3-lift,4,2,"R");rect(a+1,-2-lift,4,1,"W")
            }
            sprite("boy",x,y-(5+bob)*z,z,dir,bones>=6)
            const a=air?4:-4-stride,b=air?-16:-10-bob
            rect(a,b,5,5,"K");rect(a+1,b+1,3,3,"c")
            rect(a+1,b+(air?-2:3),4,3,"K");rect(a+2,b+(air?-2:3),2,2,"L")
            if(t%160>153)rect(3,-16-bob,1,2,"F")
        }
        return {box:box,sprite:sprite,actor:actor}
    }
    return draw
}
