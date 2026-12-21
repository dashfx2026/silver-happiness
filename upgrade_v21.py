from pathlib import Path
import random, json, re, collections
root=Path("src/main/resources/data/glade/function")
java=Path("src/main/java/glade")
def put(p,lines):
    f=root/(p+".mcfunction")
    f.parent.mkdir(parents=True,exist_ok=True)
    f.write_text("\n".join(lines) + "\n" if not isinstance(lines,str) else lines+"\n",encoding="utf-8")
def get(p): return (root/(p+".mcfunction")).read_text()
def msg(s,c="gray"): return json.dumps({"text":s,"color":c},ensure_ascii=False)
def box(x,z,r=0,y=-60,h=4): return f"x={x-r},y={y},z={z-r},dx={2*r},dy={h},dz={2*r}"
def fill(x,z,X,Z,y,Y,b): return f"fill {x} {y} {z} {X} {Y} {Z} {b}"
def setb(x,y,z,b): return f"setblock {x} {y} {z} {b}"
def call(f): return "function glade:"+f
def sound(s,sel="@a[tag=glade_runner]",vol=.8,pitch=.8): return f"execute as {sel} at @s run playsound minecraft:{s} master @s ~ ~ ~ {vol} {pitch}"
rng=random.Random(592103)
N=35; S=6; M=N*S; C=M//2
cells={(x,z) for x in range(N) for z in range(N)}
def region(x,z,n): return {(a,b) for a in range(x,x+n) for b in range(z,z+n)}
gl=region(13,13,9)
shelters=[region(x,z,3) for x,z in [(4,4),(28,4),(4,28),(28,28)]]
themes=[region(14,3,7)]+[region(x,z,3) for x,z in [(4,16),(28,16),(16,28)]]
v24_regions=[region(5,8,4),region(26,8,4),region(26,24,4)]
reserved=gl.union(*shelters)
outer=cells-reserved
def neighbors(c):
    x,z=c
    return [(a,b) for a,b in [(x-1,z),(x+1,z),(x,z-1),(x,z+1)] if (a,b) in cells]
def edge(a,b):return tuple(sorted((a,b)))
def inside_edges(r):return {edge(a,b) for a in r for b in neighbors(a) if b in r}
def center(c): return c[0]*S+3,c[1]*S+3
def bounds(r):
    return min(x for x,z in r)*S+1,min(z for x,z in r)*S+1,(max(x for x,z in r)+1)*S-1,(max(z for x,z in r)+1)*S-1
# Stable backbone, with optional shortcuts. Safe rooms are separate leaves.
seen={(0,0)}; stack=[(0,0)]; opened=set()
while stack:
    a=stack[-1]; opts=sorted(b for b in neighbors(a) if b in outer and b not in seen)
    if not opts: stack.pop(); continue
    b=rng.choice(opts); seen.add(b); opened.add(edge(a,b)); stack.append(b)
assert seen==outer
for r in themes+v24_regions: opened|=inside_edges(r)
all_outer={edge(a,b) for a in outer for b in neighbors(a) if b in outer}
extra=sorted(all_outer-opened); rng.shuffle(extra)
opened.update(extra[:100])
# When the aquatic district is sealed, the rest of the permanent maze must
# still form a connected graph. Add only the bypasses needed to join components.
trial_outer=outer-themes[0]
start=min(trial_outer)
def reachable_outside():
    reached={start};pending=[start]
    while pending:
        c=pending.pop()
        for n in neighbors(c):
            if n in trial_outer and n not in reached and edge(c,n) in opened:
                reached.add(n);pending.append(n)
    return reached
while len(reachable_outside())!=len(trial_outer):
    connected=reachable_outside()
    boundary=sorted(edge(c,n) for c in connected for n in neighbors(c) if n in trial_outer-connected)
    assert boundary
    opened.add(boundary[0])
# Optional gates must never be the only route, including during aquatic lockdown.
shifts=[e for e in extra[100:] if e not in opened and all(c not in themes[0] for c in e)][:48]
assert len(shifts)==48
opened|=inside_edges(gl)
gates=[edge((17,13),(17,12)),edge((17,21),(17,22)),edge((13,17),(12,17)),edge((21,17),(22,17))]
opened.update(gates)
shelter_exits=[]
for r in shelters:
    opened|=inside_edges(r)
    opts=sorted((a,b) for a in r for b in neighbors(a) if b in outer and (a,b) not in shelter_exits)
    a,b=rng.choice(opts); shelter_exits.append((a,b)); opened.add(edge(a,b))
# Every permanent exterior cell is reachable without using the shutters or Glade.
check={(0,0)}; q=list(check)
while q:
    a=q.pop()
    for b in neighbors(a):
        if b in outer and edge(a,b) in opened and b not in check:check.add(b);q.append(b)
assert check==outer
# Replace old construction with scheduled batches to stay below command limits.
build=[]
for x in range(0,M+1,16):
    for z in range(0,M+1,16):
        X=min(x+15,M);Z=min(z+15,M)
        build += [fill(x,z,X,Z,-60,-44,"air"),fill(x,z,X,Z,-62,-61,"cobbled_deepslate")]
def wall(e):
    (x,z),(a,b)=e
    if x!=a: return a*S,z*S,a*S,(z+1)*S
    return x*S,b*S,(x+1)*S,b*S
def arch(w):
    x,z,X,Z=w
    if x==X:return x,z+1,X,Z-1
    return x+1,z,X-1,Z
def wallbuild(w,material="stone_bricks"):
    x,z,X,Z=w
    result=[fill(x,z,X,Z,-60,-49,material),fill(x,z,X,Z,-60,-59,"deepslate_bricks"),fill(x,z,X,Z,-51,-51,"cracked_stone_bricks"),fill(x,z,X,Z,-49,-49,"polished_deepslate")]
    a,b=(x,(z+Z)//2) if x==X else ((x+X)//2,z)
    result.append(fill(a,b,a,b,-57,-54,rng.choice(["mossy_stone_bricks","tuff_bricks","cracked_stone_bricks"])))
    return result
for w in [(0,0,0,M),(M,0,M,M),(0,0,M,0),(0,M,M,M)]:build+=wallbuild(w)
all_edges={edge(a,b) for a in cells for b in neighbors(a)}
# Coherent district palettes, not random materials on individual walls.
def sector(c):
    x,z=c
    if z<12:return "frost"
    if x<12:return "crypt"
    if x>22:return "ruins"
    if z>22:return "forge"
    return "core"
palettes_wall={"frost":("stone_bricks","polished_deepslate","cracked_stone_bricks","tuff_bricks"),"crypt":("polished_blackstone_bricks","blackstone","cracked_polished_blackstone_bricks","chiseled_polished_blackstone"),"ruins":("mossy_stone_bricks","tuff_bricks","cracked_stone_bricks","mossy_cobblestone"),"forge":("deepslate_tiles","polished_deepslate","cracked_deepslate_tiles","chiseled_deepslate"),"core":("deepslate_bricks","polished_deepslate","cracked_deepslate_bricks","tuff_bricks")}
for e in sorted(all_edges-opened-set(shifts)):
    w=wall(e);x,z,X,Z=w
    base,trim,weathered,accent=palettes_wall[sector(e[0])]
    build+= [fill(x,z,X,Z,-60,-49,base),fill(x,z,X,Z,-60,-59,trim),fill(x,z,X,Z,-51,-51,weathered),fill(x,z,X,Z,-49,-49,trim)]
    a,b=(x,(z+Z)//2) if x==X else ((x+X)//2,z)
    build.append(fill(a,b,a,b,-57,-54,accent))
# Reserve a distinct floor palette for each normal corridor cell.
for c in sorted(outer-set().union(*themes)):
    x,z=center(c)
    floor={"frost":"polished_andesite","crypt":"polished_blackstone","ruins":"polished_tuff","forge":"deepslate_tiles","core":"cobbled_deepslate"}[sector(c)]
    build.append(fill(x-2,z-2,x+2,z+2,-61,-61,floor))
    # Patterned wear and contrasting floor bands; no changes to walkable geometry.
    floor66={"frost":("polished_diorite","andesite","stone_bricks"),"crypt":("blackstone","cracked_polished_blackstone_bricks","polished_basalt"),"ruins":("mossy_cobblestone","cracked_stone_bricks","coarse_dirt"),"forge":("tuff_bricks","polished_deepslate","waxed_exposed_cut_copper"),"core":("cobbled_deepslate","polished_tuff","cracked_deepslate_bricks")}[sector(c)]
    build.append(fill(x-2,z-2,x-1,z+2,-61,-61,floor66[0]))
    build.append(fill(x+2,z-2,x+2,z+2,-61,-61,floor66[1]))
    if (c[0]+c[1])%3==0:build.append(fill(x,z-1,x+1,z,-61,-61,floor66[2]))
# Pillars at intersections keep walls connected without closing walkways.
for x in range(0,M+1,S):
    for z in range(0,M+1,S):
        # Do not litter interior rooms with columns.
        if any(x0<x<x1 and z0<z<z1 for x0,z0,x1,z1 in [bounds(r) for r in [gl,*shelters,*themes,*v24_regions]]):continue
        build.append(fill(x,z,x,z,-60,-49,"deepslate_bricks"))
# Glade and shelter dressing.
def room_floor(r,block):
    x,z,X,Z=bounds(r);return [fill(x,z,X,Z,-61,-61,block)]
# Christmas village: 53 block interior with ten accessible cottages.
build+=room_floor(gl,"snow_block")
build += [fill(79,103,131,107,-61,-61,"stone_bricks"),fill(103,79,107,131,-61,-61,"stone_bricks"),fill(99,99,111,111,-61,-61,"polished_andesite"),setb(105,-60,105,"bell[attachment=floor,facing=north]")]
for i,(x,z) in enumerate([(81,81),(89,81),(113,81),(121,81),(81,91),(121,91),(81,113),(121,113),(89,123),(113,123)]):
    mat=["spruce_planks","dark_oak_planks","stripped_spruce_log"][i%3]
    build += [fill(x,z,x+6,z+6,-61,-61,"spruce_planks"),fill(x,z,x+6,z+6,-60,-56,mat),fill(x+1,z+1,x+5,z+5,-60,-56,"air"),fill(x-1,z-1,x+7,z+7,-55,-55,"dark_oak_planks"),fill(x-1,z-1,x+7,z+7,-54,-54,"snow_block"),fill(x+3,z,x+3,z,-60,-59,"air"),setb(x+1,-58,z,"glass"),setb(x+5,-58,z,"glass"),setb(x+1,-60,z+2,"crafting_table"),setb(x+5,-60,z+4,"barrel"),setb(x+3,-56,z+3,"lantern[hanging=true]"),setb(x+2,-60,z-1,"red_wool"),setb(x+4,-60,z-1,"green_wool")]
    for j in range(7):
        build.append(setb(x+j,-55,z-1,["redstone_block","sea_lantern","emerald_block"][j%3]))
# Festive tree, presents, farm and pond.
build += [fill(96,105,96,105,-60,-49,"spruce_log")]
for k in range(5):
    rr=4-k
    build += [fill(96-rr,105-rr,96+rr,105+rr,-58+k*2,-57+k*2,"spruce_leaves[persistent=true]"),setb(96+rr,-57+k*2,105,"redstone_block"),setb(96-rr,-57+k*2,105,"sea_lantern")]
build += [setb(96,-48,105,"ochre_froglight"),setb(91,-60,105,"red_wool"),setb(92,-60,106,"green_wool"),fill(110,111,117,117,-61,-61,"farmland[moisture=7]"),fill(110,111,117,117,-60,-60,"wheat[age=7]"),setb(113,-61,114,"water"),setb(113,-60,114,"air"),fill(92,113,99,119,-61,-61,"packed_ice")]
for i,r in enumerate(shelters):
    x,z,X,Z=bounds(r); a,b=center((min(c[0] for c in r)+1,min(c[1] for c in r)+1))
    build+=room_floor(r,"mossy_stone_bricks")
    build += [fill(x,z,X,Z,-55,-55,"spruce_planks"),fill(a-2,b-2,a+2,b+2,-61,-61,"chiseled_stone_bricks"),setb(a,-60,b,"lantern"),setb(x+2,-60,z+2,"barrel"),setb(X-2,-60,Z-2,"barrel")]
    for u,v in [(x+1,z+1),(X-1,Z-1),(x+1,Z-1),(X-1,z+1)]:
        build += [fill(u,v,u,v,-60,-56,"stripped_spruce_log"),setb(u,-56,v,"lantern")]
# Distinct districts: flooded cistern, burial hall, fungal ruins, machine hall.
for i,r in enumerate(themes):
    x,z,X,Z=bounds(r); a,b=(x+X)//2,(z+Z)//2
    build+=room_floor(r,["prismarine_bricks","chiseled_deepslate","mossy_stone_bricks","polished_tuff"][i])
    if i==0:
        build += [fill(a-4,b-4,a+4,b+4,-60,-60,"water"),fill(a-1,z,a+1,Z,-60,-60,"stone_bricks"),fill(x,b-1,X,b+1,-60,-60,"stone_bricks")]
    elif i==1:
        build += []
        for u in [x+3,X-3]:
            for v in [z+3,Z-3]:
                build += [fill(u,v,u+1,v+2,-60,-60,"polished_deepslate"),setb(u,-59,v,"skeleton_skull")]
    elif i==2:
        for u,v in [(x+3,z+3),(X-3,Z-3),(x+3,Z-3),(X-3,z+3)]:
            build += [fill(u,v,u,v,-60,-57,"mushroom_stem"),fill(u-2,v-2,u+2,v+2,-56,-56,"red_mushroom_block"),setb(u,-57,v,"shroomlight")]
    else:
        build += []
        for u,v in [(x+3,z+3),(X-3,Z-3),(x+3,Z-3),(X-3,z+3)]:
            build += [fill(u,v,u,v,-60,-55,"copper_block"),setb(u,-54,v,"redstone_lamp")]
# Four relays, spread away from spawn.
relays=[(2,2),(32,2),(2,32),(32,32)]
for i,c in enumerate(relays):
    x,z=center(c)
    build += [fill(x-1,z-1,x+1,z+1,-61,-61,"chiseled_stone_bricks"),setb(x,-60,z,"lodestone"),setb(x,-59,z,"sea_lantern")]
    put(f"relay/{i}",[f"scoreboard players set #relay{i} glade 1","scoreboard players add #keys glade 1",setb(x,-59,z,"emerald_block"),"tellraw @a[tag=glade_runner] "+msg(f"Relay {i+1} activated!","green"),"execute if score #keys glade matches 4 run function glade:round/unlock"])
# Permanent exit off east side.
exit_z=C
build += [fill(M+1,exit_z-2,M+8,exit_z+2,-61,-61,"stone_bricks"),fill(M+1,exit_z-2,M+8,exit_z+2,-60,-56,"air"),fill(M+1,exit_z-3,M+8,exit_z-3,-60,-55,"stone_bricks"),fill(M+1,exit_z+3,M+8,exit_z+3,-60,-55,"stone_bricks"),fill(M+8,exit_z-2,M+8,exit_z+2,-60,-55,"stone_bricks")]
# Four-block-high solid shutters with actual powered redstone lamps. Internal gates close only when clear.
def shutter(kind,i,e):
    x,z,X,Z=arch(wall(e)); w=(x,z,X,Z)
    # signal floor, solid shutter, power indicator overhead, arch lintel
    build.extend([fill(x,z,X,Z,-56,-49,"polished_deepslate"),fill(x,z,X,Z,-55,-55,"redstone_lamp")])
    open_lines=[fill(x,z,X,Z,-61,-61,"redstone_block"),fill(x,z,X,Z,-56,-56,"redstone_block"),fill(x,z,X,Z,-60,-57,"air")]
    close_lines=[fill(x,z,X,Z,-61,-61,"polished_deepslate"),fill(x,z,X,Z,-56,-56,"polished_deepslate"),fill(x,z,X,Z,-60,-57,"iron_block")]
    put(f"{kind}/open_{i}",open_lines)
    put(f"{kind}/close_{i}",close_lines)
    if kind=="shift":
        # Delay closing if anyone is in the threshold (checked every tick).
        put(f"shift/request_{i}",[f"scoreboard players set #gate{i} glade 1"])
        put(f"shift/cancel_{i}",[f"scoreboard players set #gate{i} glade 0",call(f"shift/open_{i}")])
    return w
for i,e in enumerate(gates):shutter("gates",i,e)
shift_boxes=[shutter("shift",i,e) for i,e in enumerate(shifts)]
put("gates/open",[call(f"gates/open_{i}") for i in range(4)])
put("gates/close",[call(f"gates/close_{i}") for i in range(4)])
put("gates/install",[call("gates/open")])
for p in [0,1]:
    put("shift/pattern_"+("a" if p==0 else "b"),[call(f"shift/{'cancel' if i%2==p else 'request'}_{i}") for i in range(len(shifts))])
put("shift/install",[call("shift/pattern_a")])
gate_tick=[]
for i,(x,z,X,Z) in enumerate(shift_boxes):
    guard=f"x={x-1},y=-60,z={z-1},dx={X-x+2},dy=4,dz={Z-z+2}"
    gate_tick.append(f"execute if score #gate{i} glade matches 1 unless entity @a[{guard}] unless entity @e[tag=glade_mob,{guard}] run function glade:shift/finish_{i}")
    put(f"shift/finish_{i}",[call(f"shift/close_{i}"),f"scoreboard players set #gate{i} glade 0"])
put("shift/tick",gate_tick)
# Trap selection: no relays, rooms, shutter endpoints or exit.
excluded=reserved.union(*themes,*v24_regions,set(relays),{c for e in shifts+gates for c in e})
eligible=sorted(outer-excluded);rng.shuffle(eligible)
trap_cells=eligible[:54]
# Keep all 18 arrow traps in cells with a permanent solid wall.
for i in range(1,54,3):
    if not any(edge(trap_cells[i],n) not in opened and edge(trap_cells[i],n) not in shifts for n in neighbors(trap_cells[i])):
        swap=next(j for j in range(54,len(eligible)) if any(edge(eligible[j],n) not in opened and edge(eligible[j],n) not in shifts for n in neighbors(eligible[j])))
        eligible[i],eligible[swap]=eligible[swap],eligible[i]
        trap_cells[i]=eligible[i]
# Distinct color warning floor and a safe bypass on at least one side.
install=[];tick=[];reset=[]
for i,c in enumerate(trap_cells):
    x,z=center(c); s=f"#t{i}"; kind=i%3; tile=["cracked_stone_bricks","cut_copper","magma_block"][kind]
    # Non-damaging orange terracotta marker rather than continuously damaging magma.
    if kind==2:tile="orange_terracotta"
    rect=box(x,z,0); area=f"x={x-1},y=-60,z={z-1},dx=2,dy=3,dz=2"
    hit=f"x={x-1},y=-60,z={z-1},dx=2,dy=3,dz=2"
    install += [f"scoreboard players set {s} glade 0",fill(x-1,z-1,x+1,z+1,-61,-61,tile)]
    reset += [f"scoreboard players set {s} glade 0"]
    tick += [f"execute if score {s} glade matches 1.. run scoreboard players remove {s} glade 1",f"execute if score {s} glade matches 0 if entity @a[tag=glade_runner,{area}] run function glade:trap/t{i}_trigger",f"execute if score {s} glade matches 0 if entity @e[tag=glade_mob,{area}] run function glade:trap/t{i}_trigger"]
    trigger=[f"scoreboard players set {s} glade 200",f"execute positioned {x} -60 {z} run playsound minecraft:block.stone_pressure_plate.click_on block @a[distance=..14] ~ ~ ~ 1 0.65"]
    if kind==0:
        install += [fill(x-1,z-1,x+1,z+1,-63,-63,"cobbled_deepslate")]
        # 2x2 hole and intact outer ledges.
        trigger += [fill(x-1,z-1,x,z,-62,-61,"air"),f"execute as @a[tag=glade_runner,x={x-1},y=-60,z={z-1},dx=1,dy=3,dz=1] run damage @s 4 minecraft:fall",f"execute as @e[tag=glade_mob,x={x-1},y=-60,z={z-1},dx=1,dy=3,dz=1] run damage @s 4 minecraft:fall",setb(x-1,-62,z-1,"cobbled_deepslate")]
        pit=f"x={x-1},y=-63,z={z-1},dx=1,dy=1,dz=1"
        tick += [f"execute if score {s} glade matches 1 if entity @a[{pit}] run scoreboard players set {s} glade 2",f"execute if score {s} glade matches 1 if entity @e[tag=glade_mob,{pit}] run scoreboard players set {s} glade 2",f"execute if score {s} glade matches 1 run function glade:trap/t{i}_reset"]
        put(f"trap/t{i}_reset",[fill(x-1,z-1,x,z,-62,-62,"cobbled_deepslate"),fill(x-1,z-1,x,z,-61,-61,tile)])
        reset += [call(f"trap/t{i}_reset")]
    elif kind==1:
        # A visible dispenser and powered pulse, with room to skirt around.
        # Mount the dispenser flush in an existing solid cell boundary.
        closed=[n for n in neighbors(c) if edge(c,n) not in opened and edge(c,n) not in shifts]
        assert closed, ("arrow trap needs solid wall",c)
        a,b=closed[0]; dx=a-c[0]; dz=b-c[1]
        u=x+3*dx;v=z+3*dz
        facing={(1,0):"west",(-1,0):"east",(0,1):"north",(0,-1):"south"}[(dx,dz)]
        install += [setb(u,-59,v,'dispenser[facing='+facing+']{Items:[{Slot:0b,id:"minecraft:arrow",count:64}]}'),setb(u,-58,v,"polished_deepslate")]
        trigger += [f"item replace block {u} -59 {v} container.0 with minecraft:arrow 64",setb(u,-58,v,"redstone_block")]
        for t in [190,170,150]:tick += [f"execute if score {s} glade matches {t} run "+setb(u,-58,v,"polished_deepslate")]
        for t in [180,160]:tick += [f"execute if score {s} glade matches {t} run "+setb(u,-58,v,"redstone_block")]
        reset += [setb(u,-58,v,"polished_deepslate")]
    else:
        trigger += [f"execute positioned {x} -60 {z} run playsound minecraft:entity.tnt.primed block @a[distance=..18] ~ ~ ~ 1 0.8"]
        tick += [f"execute if score {s} glade matches 170 run function glade:trap/t{i}_blast"]
        put(f"trap/t{i}_blast",[f"particle minecraft:explosion_emitter {x+.5} -60 {z+.5} 0 0 0 0 1 force",f"execute positioned {x} -60 {z} run playsound minecraft:entity.generic.explode block @a[distance=..24] ~ ~ ~ 1 0.8",f"execute as @a[tag=glade_runner,{hit}] run damage @s 10 minecraft:explosion",f"execute as @e[tag=glade_mob,{hit}] run damage @s 10 minecraft:explosion"])
    put(f"trap/t{i}_trigger",trigger)
put("trap/install",install);put("trap/tick",tick);put("trap/reset",reset)
# Shelters: global timer per room, starts on first runner entry and never refreshes until round reset.
rest_tick=[];rest_reset=[];rest_install=[]
for i,(r,(a,b)) in enumerate(zip(shelters,shelter_exits)):
    x,z,X,Z=bounds(r);u,v=center(b);cx,cz=(x+X)//2,(z+Z)//2
    sel=f"x={x},y=-62,z={z},dx={X-x},dy=16,dz={Z-z}"
    sc=f"#rest{i}"; bar=f"glade:rest{i}"
    rest_install += [f"bossbar add {bar} "+msg(f"SHELTER {i+1} — remaining","aqua"),f"bossbar set {bar} max 2400",f"bossbar set {bar} color blue"]
    rest_reset += [f"scoreboard players set {sc} glade -1",f"bossbar set {bar} players",setb(cx,-60,cz,"lantern")]
    # Timer decrements once per tick, even if everyone leaves.
    rest_tick += [f"execute if score {sc} glade matches -1 if entity @a[tag=glade_runner,{sel}] run function glade:rest/start_{i}",f"execute if score {sc} glade matches 1.. run scoreboard players remove {sc} glade 1",f"execute if score {sc} glade matches 1.. if entity @a[tag=glade_runner,{sel}] run bossbar set {bar} players @a[tag=glade_runner,{sel}]",f"execute if score {sc} glade matches 1.. unless entity @a[tag=glade_runner,{sel}] run bossbar set {bar} players",f"execute if score {sc} glade matches 1.. store result bossbar {bar} value run scoreboard players get {sc} glade",f"execute if score {sc} glade matches 600 run tellraw @a[tag=glade_runner,{sel}] "+msg("Shelter fails in 30 seconds.","gold"),f"execute if score {sc} glade matches 200 run tellraw @a[tag=glade_runner,{sel}] "+msg("SHELTER FAILING — 10 SECONDS","red"),f"execute if score {sc} glade matches 0 run function glade:rest/expire_{i}",f"execute if score {sc} glade matches -1 run tp @e[tag=glade_mob,{sel}] {u+.5} -60 {v+.5}",f"execute if score {sc} glade matches 1.. run tp @e[tag=glade_mob,{sel}] {u+.5} -60 {v+.5}",f"execute if score {sc} glade matches 1.. run effect give @a[tag=glade_runner,{sel}] resistance 1 4 true"]
    put(f"rest/start_{i}",[f"scoreboard players set {sc} glade 2400",f"tellraw @a[tag=glade_runner,{sel}] "+msg("Temporary refuge: two minutes. It will never reopen this round.","aqua")])
    put(f"rest/expire_{i}",[f"scoreboard players set {sc} glade -2",f"bossbar set {bar} players",setb(cx,-60,cz,"air"),f"tellraw @a[tag=glade_runner,{sel}] "+msg("SANCTUARY LOST. RUN.","dark_red"),sound("block.beacon.deactivate",f"@a[tag=glade_runner,{sel}]",1,.5)])
put("rest/install",rest_install);put("rest/reset",rest_reset);put("rest/tick",rest_tick);put("rest/hide",[f"bossbar set glade:rest{i} players" for i in range(4)])
# Atmosphere: dark roof sections, lanterns, localized sounds.
for c in eligible[54:100]:
    x,z=center(c)
    build += [setb(x,-61,z,"sea_lantern")]
# Spawn spread; do not spawn on traps, rest, or relays.
spawn_cells=eligible[100:116]
spawn=["difficulty normal"]
for i,c in enumerate(spawn_cells):
    x,z=center(c); kind=["griever","stalker","griever","hollow"][i%4]; tag={"griever":"griever","stalker":"stalker","hollow":"brute"}[kind]
    spawn += [f'summon glade:{kind} {x+.5} -60 {z+.5} {{Tags:["glade_mob","glade_{tag}"],PersistenceRequired:1b}}']
# Scale the hunt for multiplayer groups without crowding the solo test.
spawn += ["execute store result score #runners glade if entity @a[tag=glade_runner]"]
for i,c in enumerate(eligible[116:132]):
    x,z=center(c); kind=["griever","stalker","griever","hollow"][i%4]; tag={"griever":"griever","stalker":"stalker","hollow":"brute"}[kind]
    threshold=5+4*(i//4)
    spawn += [f'execute if score #runners glade matches {threshold}.. run summon glade:{kind} {x+.5} -60 {z+.5} {{Tags:["glade_mob","glade_{tag}"],PersistenceRequired:1b}}']
spawn += ["effect give @e[tag=glade_mob] minecraft:fire_resistance infinite 0 true","execute store result score #mobs glade if entity @e[tag=glade_mob]","execute if entity @e[tag=glade_mob] run function glade:horror/released"]
put("horror/spawn",spawn)
# Keep day/night timings and proximity HUD. Replace coordinate-dependent functions.
exit_fill=fill(M,C-2,M,C+2,-60,-57,"crying_obsidian")
put("round/unlock",[exit_fill.replace("crying_obsidian","air"),"tellraw @a[tag=glade_runner] "+msg(f"ALL RELAYS ACTIVE! Escape east at X{M} Z{C}.","green")])
init=get("round/init")
init=re.sub(r"setblock (?:15|111) -59 (?:15|111) sea_lantern\n","",init)
init=re.sub(r"fill 126 -60 61 126 -57 65 crying_obsidian",exit_fill,init)
init=init.replace("function glade:gates/open","\n".join(setb(*[center(c)[0],-59,center(c)[1]],"sea_lantern") for c in relays)+"\nfunction glade:rest/reset\nfunction glade:gates/open")
init=init.replace("function glade:trap/reset","function glade:trap/reset")
put("round/init",init.strip())
for name in ["round/enroll","round/tick"]:
    t=get(name).replace("63 -60 60",f"{C} -60 {C-3}")
    if name.endswith("tick"):
        t=t.replace("x=0,y=-62,z=0,dx=134,dy=26,dz=126",f"x=0,y=-63,z=0,dx={M+8},dy=20,dz={M}")
        for i,c in enumerate(relays):
            x,z=center(c)
            t=re.sub(rf"(#relay{i} glade matches 0 if entity @a\[tag=glade_runner,)x=\d+,y=-61,z=\d+,dx=4,dy=4,dz=4",rf"\g<1>x={x-2},y=-61,z={z-2},dx=4,dy=4,dz=4",t)
        t=t.replace("x=128,y=-61,z=61,dx=5,dy=5,dz=4",f"x={M+2},y=-61,z={C-2},dx=5,dy=5,dz=4")
        t=t.replace("kill @e[tag=glade_mob,x=49,y=-61,z=49,dx=28,dy=13,dz=28]",f"tp @e[tag=glade_mob,x=79,y=-61,z=79,dx=52,dy=30,dz=52] {C} -60 75\neffect give @a[tag=glade_runner,x=79,y=-61,z=79,dx=52,dy=30,dz=52] resistance 1 4 true\nfunction glade:rest/tick\nfunction glade:shift/tick\nscoreboard players add #ambient glade 1\nexecute if score #ambient glade matches 600.. run function glade:horror/dread")
    put(name,t.strip())
put("horror/dread",["scoreboard players set #ambient glade 0","execute as @a[tag=glade_runner] at @s unless entity @s[x=79,y=-61,z=79,dx=52,dy=30,dz=52] run playsound minecraft:ambient.cave ambient @s ~ ~ ~ 0.65 0.65","execute if score #hunt glade matches 1 as @e[tag=glade_mob] at @s run playsound minecraft:entity.warden.heartbeat hostile @a[tag=glade_runner,distance=..14] ~ ~ ~ 0.55 0.8"])
for name in ["stop","round/win"]:
    put(name,get(name).strip()+"\nfunction glade:rest/hide")
# Rebuild staging, with all construction commands split into manageable batches.
put("setup_inner",[f"forceload add 0 0 {M+8} {M}","scoreboard players set #state glade 0","scoreboard players set #build glade 1","scoreboard players set #ready glade 0","schedule function glade:build/v21_0 5s replace","tellraw @a "+msg("Building THE GLADE: 211 x 211. Stay clear.","gold")])
for i in range(0,len(build),240):
    n=i//240
    put(f"build/v21_{n}",[f"execute in minecraft:overworld run function glade:build/v21_{n}_inner"])
    lines=build[i:i+240]
    lines += [f"schedule function glade:build/v21_{n+1} 1s replace"] if i+240<len(build) else ["schedule function glade:build/v21_finish 1s replace"]
    put(f"build/v21_{n}_inner",lines)
put("build/v21_finish",["execute in minecraft:overworld run function glade:build/v21_finish_inner"])
put("build/v21_finish_inner",[exit_fill,call("gates/install"),call("shift/install"),call("shift/tick"),call("trap/install"),call("rest/install"),call("rest/reset"),"scoreboard players set #build glade 0","scoreboard players set #ready glade 1","tellraw @a "+msg("THE GLADE is ready. /function glade:start","green"),f"tp @a[gamemode=creative] {C} -59 {C-3}",call("gates/close")])
put("upgrade_inner",["tellraw @s "+msg("v2.1 requires a fresh Superflat world. Use /function glade:setup.","yellow")])
put("round/start",["execute if score #ready glade matches 1 in minecraft:overworld run function glade:round/init","execute unless score #ready glade matches 1 run tellraw @s "+msg("Build the maze first: /function glade:setup","red")])
put("help",["tellraw @s "+msg("THE GLADE v2.1: setup, start, stop, join, status, reset, test_mobs, test_clear, test_night.","gold"),"tellraw @s "+msg("Four relays. 54 traps: cracked stone pitfalls, copper arrow traps, orange blast tiles. Each refuge lasts 120 seconds total.","yellow")])
# Native creature balance, target-only health bars and non-refreshing darkness.
p=java/"Glade.java";s=p.read_text().replace("42,.30,7,30,.1","46,.225,7,30,.15").replace("24,.37,4,38,.1","26,.30,3,38,.05").replace("64,.23,10,22,.6","80,.20,13,22,.75");p.write_text(s)
p=java/"Hunter.java";s=p.read_text().replace("import net.minecraft.server.level.ServerLevel;","""import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.server.level.ServerBossEvent;
import net.minecraft.world.BossEvent;
import net.minecraft.network.chat.Component;
import net.minecraft.world.effect.MobEffectInstance;
import net.minecraft.world.effect.MobEffects;""")
s=s.replace('private final AnimatableInstanceCache cache=', 'private final ServerBossEvent healthBar = new ServerBossEvent(java.util.UUID.randomUUID(), Component.literal("Hunter"), BossEvent.BossBarColor.RED, BossEvent.BossBarOverlay.PROGRESS);\n private final AnimatableInstanceCache cache=')
s=s.replace("new MeleeAttackGoal(this,1.15,true)","new MeleeAttackGoal(this,1.0,true)")
s=s.replace("return super.doHurtTarget(level,target);","""boolean hit = super.doHurtTarget(level,target);
  if (hit && getType() == Glade.STALKER.get() && target instanceof Player player && !player.hasEffect(MobEffects.DARKNESS))
   player.addEffect(new MobEffectInstance(MobEffects.DARKNESS,40,0,false,false,true));
  return hit;""")
s=s.replace(" @Override public void registerControllers", """ @Override public void tick(){
  super.tick();
  if (!(level() instanceof ServerLevel server)) return;
  if (!isAlive()) { healthBar.removeAllPlayers(); return; }
  if (tickCount % 5 != 0) return;
  healthBar.setName(Component.literal(getName().getString()+"  "+(int)Math.ceil(getHealth())+" / "+(int)getMaxHealth()+" HP"));
  healthBar.setProgress(Math.max(0f,Math.min(1f,getHealth()/getMaxHealth())));
  for (ServerPlayer player : java.util.List.copyOf(healthBar.getPlayers())){ if (!server.players().contains(player)) healthBar.removePlayer(player); }\n  for (ServerPlayer player : server.players()){
   boolean visible = player.isAlive() && !player.isSpectator() && player.distanceToSqr(this) <= 144
     && player.hasLineOfSight(this)
     && player.getLookAngle().dot(position().add(0,getBbHeight()*.5,0).subtract(player.getEyePosition()).normalize()) > .96;
   if (visible) healthBar.addPlayer(player); else healthBar.removePlayer(player);
  }
 }
 @Override public void remove(Entity.RemovalReason reason){
  healthBar.removeAllPlayers();
  super.remove(reason);
 }
 @Override public void registerControllers""")
p.write_text(s)
p=Path("build.gradle");p.write_text(p.read_text().replace("2.0.0-alpha","2.2.0-alpha"))
p=Path("src/main/resources/META-INF/neoforge.mods.toml");p.write_text(p.read_text().replace("2.0.0-alpha","2.2.0-alpha"))
# Winter opening: physical snowy ridge facade, synchronized removal in four stages.
facades=[]
for side in range(4):
    lines=[]; reveal=[]
    for j in range(79,132):
        height=14+int(4*abs(__import__("math").sin(j*.19+side)))
        x,z=(79,j) if side==0 else (131,j) if side==1 else (j,79) if side==2 else (j,131)
        # Keep facade separate from actual wall, on its village-facing side.
        lines += [fill(x,z,x,z,-60,-61+height,"snow_block")]
        reveal += [fill(x,z,x,z,-60,-61+height,"air")]
        if j%6==0:
            reveal += [f"particle minecraft:cloud {x} -53 {z} 0.5 3 0.5 0.1 25 force"]
    put(f"winter/facade_{side}",lines)
    put(f"winter/reveal_{side}",reveal)
    facades.append(call(f"winter/facade_{side}"))
put("winter/facade",facades)
put("winter/register",["tag @a remove glade_host","tag @s add glade_host","scoreboard objectives add glade_bell minecraft.custom:minecraft.bell_ring","scoreboard players set @s glade_bell 0","tellraw @s "+msg("Host registered. Use /function glade:winter/arm when ready.","green")])
put("winter/arm",["scoreboard players set #winter glade 1","scoreboard players set #intro glade 0","scoreboard players set @a glade_bell 0",call("gates/close"),call("winter/facade"),"time set day","weather clear","gamemode adventure @a","tp @a 105 -60 102"])
put("winter/trigger",["scoreboard players set #winter glade 2","scoreboard players set #intro glade 0","stopsound @a music"])
put("winter/intro",["scoreboard players add #intro glade 1","execute if score #intro glade matches 120 run "+sound("block.bell.use","@a",1,.5)]+[f"execute if score #intro glade matches {180+i*20} run function glade:winter/reveal_{i}" for i in range(4)]+["execute if score #intro glade matches 240 run "+sound("entity.warden.roar","@a",1,.65),"execute if score #intro glade matches 300 run "+sound("music.dragon","@a",1,1),"execute if score #intro glade matches 360 run title @a title "+msg("GOOD LUCK.","dark_red"),"execute if score #intro glade matches 440 run function glade:winter/launch"])
put("winter/launch",["scoreboard players set #winter glade 3",call("round/init"),"title @a title "+msg("THE HUNT HAS BEGUN","dark_red")])
put("winter/tick",["execute if score #winter glade matches 1 as @a[tag=glade_host,scores={glade_bell=1..},x=105,y=-60,z=105,distance=..5] run function glade:winter/trigger","execute if score #winter glade matches 1 run scoreboard players set @a glade_bell 0","execute if score #winter glade matches 2 run function glade:winter/intro","execute if score #winter glade matches 1..2 as @a[gamemode=!spectator] at @s unless entity @s[x=80,y=-61,z=80,dx=50,dy=30,dz=50] run tp @s 105 -60 102"])
# Keep winter controller running even when round is inactive.
ticktag=Path("src/main/resources/data/minecraft/tags/function/tick.json")
if ticktag.exists():
    tj=json.loads(ticktag.read_text())
    if "glade:winter/tick" not in tj["values"]: tj["values"].append("glade:winter/tick")
    ticktag.write_text(json.dumps(tj))
else:
    put("tick",get("tick").strip()+"\n"+call("winter/tick"))
# Restore crops every 30 seconds during the hunt, excluding the water source.
farm=["scoreboard players add #farm glade 1","execute if score #farm glade matches 600.. run function glade:winter/farm_reset"]
put("winter/farm_tick",farm)
put("winter/farm_reset",["scoreboard players set #farm glade 0",fill(110,111,117,117,-60,-60,"wheat[age=7]"),setb(113,-60,114,"air")])
put("round/tick",get("round/tick").strip()+"\n"+call("winter/farm_tick"))

# Winter encounters, playable prototypes using existing hunter and vanilla AI.
waterbuild=[fill(99,27,111,39,-60,-56,"water"),fill(97,25,113,41,-61,-61,"prismarine_bricks")]
for x,z in [(99,27),(101,29),(103,31),(105,33),(108,35),(110,38)]:
    waterbuild += [fill(x,z,x+1,z+1,-55,-55,"packed_ice")]
for x,z,X,Z in [(98,26,112,26),(98,40,112,40),(98,27,98,39),(112,27,112,39)]:
    waterbuild += [fill(x,z,X,Z,-60,-56,"prismarine_bricks")]
for x,z in [(98,26),(112,40),(98,32),(112,34)]:
    waterbuild += [fill(x,z,x,z,-60,-55,"prismarine_bricks"),setb(x,-54,z,"sea_lantern")]
put("winter/cistern",waterbuild)
put("build/v21_finish_inner",get("build/v21_finish_inner").strip()+"\n"+call("winter/cistern"))
# Choose a known open cell for the Krampus prototype.
kx,kz=center(eligible[133])
put("winter/encounters",[
    f'summon glade:hollow {kx+.5} -60 {kz+.5} {{Tags:["glade_mob","glade_krampus"],PersistenceRequired:1b,CustomName:{{text:"Krampus"}}}}',
    'summon minecraft:drowned 105.5 -58 32.5 {Tags:["glade_mob","glade_aquatic"],PersistenceRequired:1b,CustomName:{text:"Aquatic Lurker"}}',
    'item replace entity @e[tag=glade_aquatic,limit=1] weapon.mainhand with minecraft:trident',
    'effect give @e[tag=glade_aquatic] minecraft:fire_resistance infinite 0 true',
    'effect give @e[tag=glade_krampus] minecraft:fire_resistance infinite 0 true',
    'scoreboard players set #angel glade 1',
    'scoreboard players set #angel_time glade 0',
    sound("block.bell.resonate","@a[tag=glade_runner]",.8,.5)
])
put("horror/spawn",get("horror/spawn").strip()+"\n"+call("winter/encounters"))
put("winter/aquatic_tick",[
    "execute as @a[tag=glade_runner,x=97,y=-60,z=25,dx=16,dy=5,dz=16] at @s if block ~ ~ ~ minecraft:water run effect give @s minecraft:dolphins_grace 1 0 true",
    "execute as @e[tag=glade_aquatic] at @s unless block ~ ~ ~ minecraft:water run tp @s 105.5 -58 32.5",
    "execute as @e[tag=glade_aquatic] at @s unless entity @s[x=97,y=-60,z=25,dx=16,dy=5,dz=16] run tp @s 105.5 -58 32.5"
])
put("winter/angel_equip",[
    'give @s minecraft:bow[minecraft:custom_data={glade_angel_gear:1b},minecraft:enchantments={levels:{"minecraft:infinity":1}}] 1',
    'give @s minecraft:arrow[minecraft:custom_data={glade_angel_gear:1b}] 16',
    'tag @s add glade_angel_equipped'
])
put("winter/angel_spawn",[
    'summon minecraft:phantom 45.5 -43 105.5 {Tags:["glade_mob","glade_angel"],PersistenceRequired:1b,CustomName:{text:"Fallen Angel"}}',
    'effect give @e[tag=glade_angel] minecraft:fire_resistance infinite 0 true',
    'scoreboard players set #angel glade 2',
    'scoreboard players set #angel_time glade 0',
    'execute as @a[tag=glade_runner,tag=!glade_angel_equipped] run function glade:winter/angel_equip',
    sound("entity.phantom.ambient","@a[tag=glade_runner]",1,.5),
    'title @a[tag=glade_runner] title '+msg("THE FALLEN ANGEL","dark_red")
])
put("winter/angel_clear",[
    'kill @e[tag=glade_angel]',
    'clear @a minecraft:bow[minecraft:custom_data~{glade_angel_gear:1b}]',
    'clear @a minecraft:arrow[minecraft:custom_data~{glade_angel_gear:1b}]',
    'tag @a remove glade_angel_equipped',
    'scoreboard players set #angel glade 3'
])
put("winter/angel_tick",[
    'execute if score #angel glade matches 1..2 run scoreboard players add #angel_time glade 1',
    'execute if score #angel glade matches 1 if score #angel_time glade matches 2400.. run function glade:winter/angel_spawn',
    'execute if score #angel glade matches 2 as @a[tag=glade_runner,tag=!glade_angel_equipped] run function glade:winter/angel_equip',
    'execute if score #angel glade matches 2 unless entity @e[tag=glade_angel] run function glade:winter/angel_clear',
    'execute if score #angel glade matches 2 if score #angel_time glade matches 1800.. run function glade:winter/angel_clear',
    'execute if score #angel glade matches 2 run tp @e[tag=glade_angel,x=78,y=-64,z=78,dx=54,dy=100,dz=54] 74 -43 105',
    'execute unless score #angel glade matches 2 as @a[tag=glade_angel_equipped] run clear @s minecraft:bow[minecraft:custom_data~{glade_angel_gear:1b}]',
    'execute unless score #angel glade matches 2 as @a[tag=glade_angel_equipped] run clear @s minecraft:arrow[minecraft:custom_data~{glade_angel_gear:1b}]',
    'execute unless score #angel glade matches 2 run tag @a remove glade_angel_equipped'
])
# Keep temporary gear cleanup independent of round state.
put("winter/tick",get("winter/tick").strip()+"\n"+call("winter/aquatic_tick")+"\n"+call("winter/angel_tick"))
for name in ["stop","round/win","round/init"]:
    put(name,get(name).strip()+"\n"+call("winter/angel_clear"))
# Ensure the facade clears before direct host start as well.
put("round/start","\n".join(call(f"winter/reveal_{i}") for i in range(4))+"\n"+get("round/start").strip())

# Native winter creature registrations and original articulated Krampus geometry.
p=java/"Glade.java"
j=p.read_text().replace(' private static DeferredHolder',' public static final DeferredHolder<EntityType<?>,EntityType<Hunter>> KRAMPUS = register("krampus",1.15f,3.1f);\n private static DeferredHolder',1)
j=j.replace('  e.put(HOLLOW.get(),','  e.put(KRAMPUS.get(),Hunter.stats(65,.25,10,32,.45).build());\n  e.put(HOLLOW.get(),')
p.write_text(j)
p=java/"Client.java"
p.write_text(p.read_text().replace('  e.registerEntityRenderer(Glade.HOLLOW.get(),','  e.registerEntityRenderer(Glade.KRAMPUS.get(),c->new GeoEntityRenderer<>(c,Glade.KRAMPUS.get()));\n  e.registerEntityRenderer(Glade.HOLLOW.get(),'))
assets=Path("src/main/resources/assets/glade")
geo={"format_version":"1.12.0","minecraft:geometry":[{"description":{"identifier":"geometry.krampus","texture_width":64,"texture_height":64,"visible_bounds_width":4,"visible_bounds_height":5,"visible_bounds_offset":[0,1.5,0]},"bones":[]}]}
bones=geo["minecraft:geometry"][0]["bones"]
def bone(name,pivot,parent=None,cubes=()):
    b={"name":name,"pivot":pivot,"cubes":[{"origin":o,"size":sz,"uv":uv} for o,sz,uv in cubes]}
    if parent:b["parent"]=parent
    bones.append(b)
bone("root",[0,0,0])
bone("body",[0,19,0],"root",[([-7,19,-5],[14,17,10],[0,0]),([-8,29,-6],[16,7,12],[0,0]),([-6,17,3],[12,17,4],[0,32])])
bone("head",[0,35,0],"body",[([-5,35,-5],[10,10,10],[0,0]),([-4,34,-8],[8,4,5],[32,0]),([-5,41,-6],[2,2,2],[40,32]),([3,41,-6],[2,2,2],[40,32]),([-7,43,-2],[3,6,3],[32,16]),([-9,48,-1],[3,4,3],[32,16]),([4,43,-2],[3,6,3],[32,16]),([6,48,-1],[3,4,3],[32,16]),([-2,31,-8],[4,5,2],[48,32])])
for side,sign in [("left",1),("right",-1)]:
    x=sign*9
    bone(side+"_arm",[x,32,0],"body",[([x-2,15,-3],[4,18,6],[0,32]),([x-3,10,-4],[6,7,6],[32,0]),([x-2,7,-4],[1,4,2],[32,16]),([x+1,7,-4],[1,4,2],[32,16])])
    x=sign*4
    bone(side+"_leg",[x,19,0],"root",[([x-3,6,-3],[6,13,6],[0,32]),([x-2,2,0],[4,5,4],[0,32]),([x-3,0,-5],[6,3,8],[32,16])])
bone("iron_chain",[0,29,-6],"body",[([-6,25,-7],[2,6,1],[48,32]),([-3,22,-7],[2,5,1],[48,32]),([0,21,-7],[2,4,1],[48,32]),([3,24,-7],[2,5,1],[48,32]),([5,28,-7],[2,5,1],[48,32])])
(assets/"geckolib/models/entity/krampus.geo.json").write_text(json.dumps(geo))
def rot(a,b,c):return {"rotation":[a,b,c]}
an={"format_version":"1.8.0","animations":{
"idle":{"loop":True,"animation_length":2,"bones":{"body":{"rotation":{"0.0":[0,0,-2],"1.0":[2,0,2],"2.0":[0,0,-2]}},"head":{"rotation":{"0.0":[0,-6,0],"1.0":[4,6,0],"2.0":[0,-6,0]}}}},
"walk":{"loop":True,"animation_length":1.2,"bones":{n:{"rotation":{"0.0":[v,0,0],"0.6":[-v,0,0],"1.2":[v,0,0]}} for n,v in [("left_arm",22),("right_arm",-22),("left_leg",-30),("right_leg",30)]}},
"attack":{"loop":False,"animation_length":0.8,"bones":{"right_arm":{"rotation":{"0.0":[0,0,0],"0.3":[-105,0,15],"0.5":[35,0,-15],"0.8":[0,0,0]}},"body":{"rotation":{"0.0":[0,0,0],"0.3":[-10,0,0],"0.5":[18,0,0],"0.8":[0,0,0]}}}}
}}
(assets/"geckolib/animations/entity/krampus.animation.json").write_text(json.dumps(an))
# Generate an original pixel texture without external dependencies.
import struct,zlib
tr=random.Random(1225)
pixels=[]
for y in range(64):
    row=bytearray()
    for x in range(64):
        base=(48,30,24) if y<32 else (34,23,21)
        if x>=32 and y<32:base=(82,72,57)
        if x>=40 and y>=32:base=(172,53,26) if x<48 else (107,112,107)
        d=tr.randrange(-13,14)
        row.extend([max(0,min(255,c+d)) for c in base]+[255])
    pixels.append(b"\0"+bytes(row))
def chunk(t,d):return struct.pack(">I",len(d))+t+d+struct.pack(">I",zlib.crc32(t+d)&0xffffffff)
(assets/"textures/entity/krampus.png").write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",64,64,8,6,0,0,0))+chunk(b"IDAT",zlib.compress(b"".join(pixels)))+chunk(b"IEND",b""))
lang=assets/"lang/en_us.json"
if lang.exists():
    l=json.loads(lang.read_text());l["entity.glade.krampus"]="Krampus";lang.write_text(json.dumps(l))
put("winter/encounters",get("winter/encounters").replace("summon glade:hollow","summon glade:krampus").strip())
# Avoid running winter encounters before the arena exists.
put("winter/tick",get("winter/tick").replace("function glade:winter/aquatic_tick","execute if score #ready glade matches 1 run function glade:winter/aquatic_tick").replace("function glade:winter/angel_tick","execute if score #ready glade matches 1 run function glade:winter/angel_tick").strip())
# Prevent attacks by native hunters against anyone in the permanent village.
p=java/"Hunter.java"
j=p.read_text().replace("if (!hasLineOfSight(target)) return false;","if (!hasLineOfSight(target)) return false;\n  if (target.getX() >= 78 && target.getX() <= 132 && target.getZ() >= 78 && target.getZ() <= 132) return false;")
p.write_text(j)

# Encounter boss bars and lifecycle safeguards for the aquatic/flying prototypes.
# Bars are bound to actual entity health and only visible to nearby runners.
put("winter/bars_init",[
    'bossbar add glade:aquatic '+msg("Aquatic Lurker","dark_aqua"),
    'bossbar add glade:angel '+msg("Fallen Angel","dark_red"),
    'bossbar set glade:aquatic color blue',
    'bossbar set glade:angel color red',
    'bossbar set glade:aquatic max 40',
    'bossbar set glade:angel max 50',
    'bossbar set glade:aquatic visible false',
    'bossbar set glade:angel visible false'
])
put("build/v21_finish_inner",get("build/v21_finish_inner").strip()+"\n"+call("winter/bars_init"))
put("winter/bars_tick",[
    'execute if entity @e[tag=glade_aquatic] store result bossbar glade:aquatic value run data get entity @e[tag=glade_aquatic,limit=1] Health 1',
    'execute if entity @e[tag=glade_angel] store result bossbar glade:angel value run data get entity @e[tag=glade_angel,limit=1] Health 1',
    'execute at @e[tag=glade_aquatic,limit=1] run bossbar set glade:aquatic players @a[tag=glade_runner,distance=..16]',
    'execute at @e[tag=glade_angel,limit=1] run bossbar set glade:angel players @a[tag=glade_runner,distance=..32]',
    'execute if entity @e[tag=glade_aquatic] run bossbar set glade:aquatic visible true',
    'execute unless entity @e[tag=glade_aquatic] run bossbar set glade:aquatic visible false',
    'execute if entity @e[tag=glade_angel] run bossbar set glade:angel visible true',
    'execute unless entity @e[tag=glade_angel] run bossbar set glade:angel visible false'
])
put("winter/encounters",get("winter/encounters").strip()+"\n"+'\n'.join([
    'attribute @e[tag=glade_aquatic,limit=1] minecraft:max_health base set 40',
    'data modify entity @e[tag=glade_aquatic,limit=1] Health set value 40.0f'
]))
put("winter/angel_spawn",get("winter/angel_spawn").strip()+"\n"+'\n'.join([
    'attribute @e[tag=glade_angel,limit=1] minecraft:max_health base set 50',
    'attribute @e[tag=glade_angel,limit=1] minecraft:attack_damage base set 6',
    'data modify entity @e[tag=glade_angel,limit=1] Health set value 50.0f'
]))
# Newer component syntax; avoid old enchantments levels wrapper and preserve personal equipment.
put("winter/angel_equip",get("winter/angel_equip").replace('minecraft:enchantments={levels:{"minecraft:infinity":1}}','minecraft:enchantments={"minecraft:infinity":1}').strip())
put("winter/angel_clear",get("winter/angel_clear").strip()+"\n"+'\n'.join([
    'kill @e[type=minecraft:item,nbt={Item:{components:{"minecraft:custom_data":{glade_angel_gear:1b}}}}]',
    'bossbar set glade:angel visible false'
]))
# Water access steps over the retaining wall; no changes to maze backbone.
access=[]
for x,z in [(98,32),(112,32)]:
    for n in range(5):
        xx=x-2+n//2 if x==98 else x+2-n//2
        access.append(fill(xx,z,xx,z+1,-60,-60+n,"prismarine_bricks"))
    access.append(fill(x,z,x,z+1,-55,-55,"prismarine_bricks"))
put("winter/cistern",get("winter/cistern").strip()+"\n"+"\n".join(access))
# Remove projectiles from the permanent refuge and keep protections active during intro.
put("winter/protect",[
    'effect give @a[x=78,y=-64,z=78,dx=54,dy=100,dz=54] resistance 1 4 true',
    'kill @e[type=minecraft:trident,x=78,y=-64,z=78,dx=54,dy=100,dz=54]',
    'tp @e[tag=glade_angel,x=78,y=-64,z=78,dx=54,dy=100,dz=54] 74 -43 105'
])
put("winter/tick",get("winter/tick").strip()+"\n"+'\n'.join([
    'execute if score #ready glade matches 1 run function glade:winter/bars_tick',
    'execute if score #ready glade matches 1 run function glade:winter/protect'
]))
# Reset the cinematic state on stopping the round.
put("stop",get("stop").strip()+"\nscoreboard players set #winter glade 0\nbossbar set glade:aquatic visible false")

# Original winter creature models, with native controlled movement.
p=java/"Glade.java"
j=p.read_text().replace(' private static DeferredHolder<EntityType<?>,EntityType<Hunter>> register(', ' public static final DeferredHolder<EntityType<?>,EntityType<Hunter>> LURKER = register("lurker",1.0f,1.5f);\n public static final DeferredHolder<EntityType<?>,EntityType<Hunter>> ANGEL = register("angel",1.1f,2.3f);\n private static DeferredHolder<EntityType<?>,EntityType<Hunter>> register(')
j=j.replace('  e.put(HOLLOW.get(),','  e.put(LURKER.get(),Hunter.stats(40,.23,6,18,.2).build());\n  e.put(ANGEL.get(),Hunter.stats(50,.24,6,40,.25).build());\n  e.put(HOLLOW.get(),')
assert 'e.put(LURKER.get()' in j and 'LURKER = register' in j
p.write_text(j)
p=java/"Client.java"
j=p.read_text().replace('  e.registerEntityRenderer(Glade.HOLLOW.get(),','  e.registerEntityRenderer(Glade.LURKER.get(),c->new GeoEntityRenderer<>(c,Glade.LURKER.get()));\n  e.registerEntityRenderer(Glade.ANGEL.get(),c->new GeoEntityRenderer<>(c,Glade.ANGEL.get()));\n  e.registerEntityRenderer(Glade.HOLLOW.get(),')
assert 'Glade.LURKER.get()' in j
p.write_text(j)
def winter_model(name,parts,cycle,colors):
    model={"format_version":"1.12.0","minecraft:geometry":[{"description":{"identifier":"geometry."+name,"texture_width":64,"texture_height":64,"visible_bounds_width":8,"visible_bounds_height":5,"visible_bounds_offset":[0,1.5,0]},"bones":[]}]}
    out=model["minecraft:geometry"][0]["bones"]
    for bn,piv,par,cs in parts:
        item={"name":bn,"pivot":piv,"cubes":[{"origin":o,"size":sz,"uv":uv} for o,sz,uv in cs]}
        if par:item["parent"]=par
        out.append(item)
    (assets/f"geckolib/models/entity/{name}.geo.json").write_text(json.dumps(model))
    animations={}
    for action,period,amplitude in [("idle",2,0.45),("walk",0.75,1),("attack",0.5,1.5)]:
        animations[action]={"loop":action!="attack","animation_length":period,"bones":{bn:{"rotation":{"0.0":[v*amplitude for v in xyz],str(period/2):[-v*amplitude for v in xyz],str(period):[v*amplitude for v in xyz]}} for bn,xyz in cycle.items()}}
    (assets/f"geckolib/animations/entity/{name}.animation.json").write_text(json.dumps({"format_version":"1.8.0","animations":animations}))
    rows=[]; rr=random.Random(name)
    for y in range(64):
        row=bytearray()
        for x in range(64):
            c=colors[(x//16+y//16)%len(colors)];d=rr.randrange(-12,13)
            row.extend([max(0,min(255,n+d)) for n in c]+[255])
        rows.append(b"\0"+bytes(row))
    (assets/f"textures/entity/{name}.png").write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",64,64,8,6,0,0,0))+chunk(b"IDAT",zlib.compress(b"".join(rows)))+chunk(b"IEND",b""))
    if lang.exists():
        ll=json.loads(lang.read_text());ll["entity.glade."+name]={"lurker":"Aquatic Lurker","angel":"Fallen Angel"}[name];lang.write_text(json.dumps(ll))
winter_model("lurker",[
("root",[0,0,0],None,[]),
("body",[0,10,0],"root",[([-6,5,-7],[12,11,14],[0,0]),([-3,14,-4],[6,5,10],[0,32])]),
("head",[0,12,-6],"body",[([-7,8,-14],[14,11,8],[0,0]),([-6,5,-16],[12,4,8],[24,32]),([-6,12,-15],[3,3,2],[48,0]),([3,12,-15],[3,3,2],[48,0])]),
("tail",[0,10,7],"body",[([-3,6,7],[6,8,13],[0,32]),([-1,2,19],[2,16,5],[32,16])]),
("left_fin",[6,10,0],"body",[([6,7,-2],[12,2,10],[32,0])]),
("right_fin",[-6,10,0],"body",[([-18,7,-2],[12,2,10],[32,0])]),
("jaw",[0,8,-10],"head",[([-5,3,-15],[10,3,8],[24,32]),([-4,5,-15],[2,3,2],[48,0]),([2,5,-15],[2,3,2],[48,0])])
],{"tail":[0,32,0],"left_fin":[0,0,22],"right_fin":[0,0,-22],"jaw":[12,0,0]},[(17,43,49),(42,82,76),(112,185,162),(9,22,30)])
winter_model("angel",[
("root",[0,0,0],None,[]),
("body",[0,16,0],"root",[([-5,15,-4],[10,15,8],[0,0]),([-4,6,-3],[8,11,6],[0,32])]),
("head",[0,30,0],"body",[([-4,30,-4],[8,9,8],[0,0]),([-3,33,-5],[2,2,1],[48,0]),([1,33,-5],[2,2,1],[48,0])]),
("halo",[0,42,0],"head",[([-7,42,-7],[14,1,2],[32,32]),([-7,42,-5],[2,1,10],[32,32]),([5,42,-5],[2,1,6],[32,32]),([-7,42,5],[9,1,2],[32,32])]),
("left_wing",[5,27,4],"body",[([5,20,3],[12,10,2],[0,32]),([14,13,3],[7,15,2],[0,32]),([20,8,3],[4,15,2],[32,0])]),
("right_wing",[-5,27,4],"body",[([-17,20,3],[12,10,2],[0,32]),([-21,13,3],[7,15,2],[0,32]),([-24,8,3],[4,15,2],[32,0])]),
("left_arm",[5,27,0],"body",[([5,8,-2],[4,19,4],[0,32])]),
("right_arm",[-5,27,0],"body",[([-9,8,-2],[4,19,4],[0,32])]),
("left_leg",[2,15,0],"root",[([0,0,-2],[4,15,4],[0,32])]),
("right_leg",[-2,15,0],"root",[([-4,0,-2],[4,15,4],[0,32])])
],{"left_wing":[0,35,15],"right_wing":[0,-35,-15],"body":[5,0,0],"left_arm":[18,0,0],"right_arm":[-18,0,0]},[(30,29,35),(101,94,98),(173,166,151),(74,15,22)])
# Native pursuit uses line-of-sight, water boundaries and collision-aware movement.
p=java/"Hunter.java"
j=p.read_text()
needle='  super.tick();'
assert needle in j
j=j.replace(needle,needle+'''
  if (level() instanceof ServerLevel winterLevel && (getType()==Glade.LURKER.get() || getType()==Glade.ANGEL.get())) {
   boolean aquatic = getType()==Glade.LURKER.get();
   setNoGravity(true);
   getNavigation().stop();
   Player prey=null;
   double best=aquatic?324:1600;
   for (ServerPlayer candidate:winterLevel.players()) {
    if (!candidate.isAlive() || candidate.isSpectator() || candidate.isCreative()) continue;
    if (candidate.getX()>=78 && candidate.getX()<=132 && candidate.getZ()>=78 && candidate.getZ()<=132) continue;
    if (aquatic && !candidate.isInWater()) continue;
    if (aquatic && (candidate.getX()<97 || candidate.getX()>114 || candidate.getZ()<25 || candidate.getZ()>42)) continue;
    double d=distanceToSqr(candidate);
    if (d<best && hasLineOfSight(candidate)) {best=d;prey=candidate;}
   }
   if (prey!=null) {
    var offset=prey.position().add(0,aquatic?0.6:1.1,0).subtract(position());
    var step=offset.normalize().scale(aquatic?.19:.28);
    if (best<4) step=step.scale(.25);
    if (aquatic && !winterLevel.getFluidState(net.minecraft.core.BlockPos.containing(position().add(step))).is(net.minecraft.tags.FluidTags.WATER)) step=net.minecraft.world.phys.Vec3.ZERO;
    if (winterLevel.noCollision(this,getBoundingBox().move(step))) setDeltaMovement(step);
    else setDeltaMovement(0,0,0);
    if (best<4 && tickCount%24==0) doHurtTarget(winterLevel,prey);
   } else {
    setDeltaMovement(0,0,0);
   }
  }
''',1)
p.write_text(j)
# Switch prototypes to original native entities, preserving tagged cleanup and encounter timing.
put("winter/encounters","\n".join(line.replace("summon minecraft:drowned","summon glade:lurker") for line in get("winter/encounters").splitlines() if "item replace entity" not in line))
put("winter/angel_spawn",get("winter/angel_spawn").replace("summon minecraft:phantom","summon glade:angel").strip())
# Native health bars are inherited from Hunter; suppress duplicate command bossbars.
put("winter/tick","\n".join(line for line in get("winter/tick").splitlines() if "winter/bars_tick" not in line))

# Underwater ranged attack: a finite-speed, collision-tested spine projectile.
# Each Lurker tracks at most one projectile, with a four-second firing cooldown.
p=java/"Hunter.java"
j=p.read_text()
anchor=' private final AnimatableInstanceCache cache='
assert anchor in j
j=j.replace(anchor,''' private net.minecraft.world.phys.Vec3 spinePosition=null, spineVelocity=null;
 private int spineAge=0, spineCooldown=0;
 private final AnimatableInstanceCache cache=''')
anchor='   if (prey!=null) {'
assert anchor in j
j=j.replace(anchor,'''   if (aquatic) {
    if (spineCooldown>0) spineCooldown--;
    if (spinePosition!=null) {
     for(int sub=0;sub<4 && spinePosition!=null;sub++){
      var next=spinePosition.add(spineVelocity.scale(.25));
      var bp=net.minecraft.core.BlockPos.containing(next);
      if (!winterLevel.getFluidState(bp).is(net.minecraft.tags.FluidTags.WATER)
          || !winterLevel.getBlockState(bp).getCollisionShape(winterLevel,bp).isEmpty()){
       spinePosition=null;break;
      }
      spinePosition=next;
      winterLevel.sendParticles(net.minecraft.core.particles.ParticleTypes.BUBBLE,next.x,next.y,next.z,2,.04,.04,.04,0);
      for(ServerPlayer victim:winterLevel.players()){
       if(!victim.isAlive() || victim.isCreative() || victim.isSpectator() || !victim.isInWater())continue;
       if(victim.getX()<97 || victim.getX()>114 || victim.getZ()<25 || victim.getZ()>42)continue;
       if(victim.getBoundingBox().inflate(.18).contains(next)){
        victim.hurtServer(winterLevel,damageSources().mobAttack(this),5.0f);
        spinePosition=null;break;
       }
      }
     }
     if(++spineAge>=50)spinePosition=null;
    }
    if(prey!=null && best>=9 && best<=225 && spinePosition==null && spineCooldown==0){
     spinePosition=position().add(0,.7,0);
     spineVelocity=prey.getEyePosition().subtract(spinePosition).normalize().scale(.65);
     spineAge=0;spineCooldown=80;
     triggerAnim("motion","strike");
    }
   }
   if (prey!=null) {''',1)
# Keep special mobs from also executing ordinary ground melee/float goals.
j=j.replace('  goalSelector.addGoal(0,new FloatGoal(this));','  if (getType()==Glade.LURKER.get() || getType()==Glade.ANGEL.get()) return;\n  goalSelector.addGoal(0,new FloatGoal(this));')
# Orient special mobs toward prey so the models face the direction of travel.
j=j.replace('    var offset=prey.position()', '    getLookControl().setLookAt(prey,30,30);\n    var offset=prey.position()')
p.write_text(j)
# Ensure owner registration survives logout, and bell checks use the actual bell center.
put("winter/arm",[
    'execute unless entity @s[tag=glade_host] run return fail',
    'execute unless score #ready glade matches 1 run return fail',
    'execute if score #winter glade matches 1..3 run return fail',
    *get("winter/arm").splitlines()
])
put("winter/trigger",get("winter/trigger").strip()+"\n"+sound("block.bell.use","@a",1,.6))
put("winter/intro",get("winter/intro").replace("execute if score #intro glade matches 300 run playsound","execute if score #intro glade matches 300 run playsound").strip()+"\nexecute if score #intro glade matches 300 run time set midnight")
# Allow the host to toggle the existing runner awareness indicator globally.
put("winter/tracker_on",["scoreboard players set #tracker glade 1","tellraw @s "+msg("Awareness indicator enabled.","green")])
put("winter/tracker_off",["scoreboard players set #tracker glade 0","title @a actionbar "+msg("","gray"),"tellraw @s "+msg("Awareness indicator disabled.","yellow")])
put("round/tick",get("round/tick").replace("execute as @a[tag=glade_runner] at @s run function glade:horror/tracker","execute unless score #tracker glade matches 0 as @a[tag=glade_runner] at @s run function glade:horror/tracker").strip())
put("build/v21_finish_inner",get("build/v21_finish_inner").strip()+"\nscoreboard players set #tracker glade 1\nscoreboard players set #winter glade 0")
# Fix explicit direct-start and stop interaction with the winter controller.
put("winter/launch",get("winter/launch").strip()+"\ntime set midnight")
put("help",[
    "tellraw @s "+msg("THE GLADE v2.2 Winter Hunt: setup, stop, status, reset.","gold"),
    "tellraw @s "+msg("Host: /function glade:winter/register then /function glade:winter/arm. Ring central bell to begin.","green"),
    "tellraw @s "+msg("Awareness: /function glade:winter/tracker_on or tracker_off.","yellow")
])

# Integration pass: preserve paths, repair phase transitions and finish the winter scenery.
# The original round bounds were too short for the Angel's flight and roof parkour.
put("round/tick",get("round/tick").replace("x=0,y=-63,z=0,dx=218,dy=20,dz=210","x=0,y=-63,z=0,dx=218,dy=44,dz=210").strip())
# Avoid pushing water/air creatures into an invalid solid block from the generic ground-mob guard.
put("round/tick",get("round/tick").replace("tp @e[tag=glade_mob,x=79","tp @e[tag=glade_mob,tag=!glade_angel,tag=!glade_aquatic,x=79").strip())
# Stop stateful encounters at dawn, win, stop and reset, independent of native mob counts.
for name in ["round/dawn","stop","round/win"]:
    put(name,get(name).strip()+"\n"+call("winter/angel_clear"))
# Clear marked equipment every tick when no angel exists, including late reconnects and pickups.
put("winter/angel_tick",get("winter/angel_tick").strip()+"\n"+'\n'.join([
    'execute unless score #angel glade matches 2 run clear @a minecraft:bow[minecraft:custom_data~{glade_angel_gear:1b}]',
    'execute unless score #angel glade matches 2 run clear @a minecraft:arrow[minecraft:custom_data~{glade_angel_gear:1b}]',
    'execute unless score #angel glade matches 2 run kill @e[type=minecraft:item,nbt={Item:{components:{"minecraft:custom_data":{glade_angel_gear:1b}}}}]'
]))
# The spawn must be survivable through every event phase, including players outside the initial runner tag.
# Use a stable clear point outside the gates for ground mobs and keep the village roofline protected.
put("winter/protect",get("winter/protect").strip()+"\n"+'\n'.join([
    'tp @e[tag=glade_mob,tag=!glade_angel,tag=!glade_aquatic,x=79,y=-64,z=79,dx=52,dy=100,dz=52] 105.5 -60 75.5',
    'execute as @e[tag=glade_aquatic] at @s unless entity @s[x=99,y=-60,z=27,dx=12,dy=4,dz=12] run tp @s 105.5 -58 32.5'
]))
# Fix unsupported modern tellraw/custom name conventions by omitting redundant summon names.
for name in ["winter/encounters","winter/angel_spawn"]:
    put(name,re.sub(r',CustomName:\{text:"[^"]+"\}',"",get(name)).strip())
# Add Christmas stalls, snowmen, candy canes and wreath-like trim while leaving all gates clear.
decor=[]
for x,z in [(84,101),(125,101),(102,113)]:
    decor += [fill(x,z,x+3,z+2,-61,-61,"spruce_planks"),fill(x,z,x,z,-60,-57,"spruce_fence"),fill(x+3,z,x+3,z,-60,-57,"spruce_fence"),fill(x,z+2,x,z+2,-60,-57,"spruce_fence"),fill(x+3,z+2,x+3,z+2,-60,-57,"spruce_fence"),fill(x,z,x+3,z+2,-56,-56,"red_wool"),fill(x+1,z,x+2,z+2,-56,-56,"white_wool"),setb(x+1,-60,z+1,"barrel"),setb(x+2,-57,z+1,"lantern[hanging=true]")]
for x,z in [(88,110),(122,110),(101,89)]:
    decor += [setb(x,-60,z,"snow_block"),setb(x,-59,z,"snow_block"),setb(x,-58,z,"carved_pumpkin[facing=south]")]
for x,z in [(101,99),(109,99),(101,111),(109,111)]:
    for n in range(4):decor.append(setb(x,-60+n,z,"red_wool" if n%2==0 else "white_wool"))
    decor.append(setb(x+1,-57,z,"red_wool"))
for x,z in [(81,81),(89,81),(113,81),(121,81),(81,91),(121,91),(81,113),(121,113),(89,123),(113,123)]:
    decor += [setb(x+2,-57,z,"spruce_leaves[persistent=true]"),setb(x+3,-57,z,"red_wool"),setb(x+4,-57,z,"spruce_leaves[persistent=true]")]
# Horror district accents only at theme centers, no changes to ordinary corridor connectivity.
for r in themes[1:]:
    x,z,X,Z=bounds(r)
    decor += [setb(x+2,-61,z+2,"red_nether_bricks"),setb(x+3,-61,z+2,"redstone_block"),setb(x+2,-60,z+3,"red_wool"),setb(x+3,-60,z+3,"green_wool"),setb(X-2,-60,Z-2,"skeleton_skull")]
put("winter/decor",decor)
put("build/v21_finish_inner",get("build/v21_finish_inner").strip()+"\n"+call("winter/decor"))
# Default to the owner-controlled sequence rather than bypassing the bell.
put("round/start",["execute as @s[tag=glade_host] run function glade:winter/arm","execute unless entity @s[tag=glade_host] run tellraw @s "+msg("Register the host before arming the bell.","yellow")])
# Basic generation assertions verify the geometry and custom creature files are included.
assert len(gl)==81 and len(gates)==4
for n in ["krampus","lurker","angel"]:
    assert (assets/f"geckolib/models/entity/{n}.geo.json").exists()
    assert (assets/f"geckolib/animations/entity/{n}.animation.json").exists()
    assert (assets/f"textures/entity/{n}.png").exists()

# Playtest revision: readable paths, exactly four roofed maze sanctuaries.
# Flush floor lights never obstruct travel and leave trap warning tiles intact.
lighting=[]
for c in sorted(outer-set(trap_cells)-set(relays)-set().union(*themes)):
    x,z=center(c)
    lighting.append(setb(x,-61,z,"sea_lantern" if (c[0]+c[1])%3==0 else "ochre_froglight"))
    for a in neighbors(c):
        if edge(c,a) in opened and a in outer and a not in set().union(*themes) and c<a:
            u,v=center(a)
            lighting.append(setb((x+u)//2,-61,(z+v)//2,"ochre_froglight"))
for i in range(0,len(lighting),200):
    put(f"winter/lighting_{i//200}",lighting[i:i+200])
put("winter/lighting",[call(f"winter/lighting_{i//200}") for i in range(0,len(lighting),200)])
put("build/v21_finish_inner",get("build/v21_finish_inner").strip()+"\n"+call("winter/lighting"))
# Give each sanctuary a unique visual identity, a personal entry chime and a precise seconds display.
names=["Ember Lodge","Frost Chapel","Evergreen Refuge","Golden Watch"]
palettes=["red_nether_bricks","prismarine_bricks","mossy_stone_bricks","polished_blackstone_bricks"]
chimes=["block.note_block.chime","block.amethyst_block.chime","block.note_block.harp","block.note_block.bell"]
safe_decor=[]
for i,r in enumerate(shelters):
    x,z,X,Z=bounds(r);cx,cz=(x+X)//2,(z+Z)//2
    sel=f"x={x},y=-62,z={z},dx={X-x},dy=16,dz={Z-z}"
    sc=f"#rest{i}";bar=f"glade:rest{i}";tag=f"glade_inside_rest{i}"
    safe_decor += [fill(x,z,X,Z,-55,-55,palettes[i])]
    for u,v in [(x+2,z+2),(X-2,z+2),(x+2,Z-2),(X-2,Z-2)]:
        safe_decor += [setb(u,-61,v,"ochre_froglight"),setb(u,-54,v,palettes[i])]
    put(f"rest/start_{i}",get(f"rest/start_{i}").replace("2400","2401").strip())
    extra=[
        f"execute if score {sc} glade matches 1.. as @a[tag=glade_runner,tag=!{tag},{sel}] at @s run playsound minecraft:{chimes[i]} master @s ~ ~ ~ 1 1",
        f"execute if score {sc} glade matches 1.. run tag @a[tag=glade_runner,{sel}] add {tag}",
        f"execute as @a[tag={tag}] unless entity @s[{sel}] run tag @s remove {tag}",
        f"execute if score {sc} glade matches 600 run "+sound("block.note_block.bell",f"@a[tag=glade_runner,{sel}]",1,.65),
    ]
    # Update the bossbar title once per second using precomputed integer time.
    for sec in range(1,121):
        extra.append(f"execute if score {sc} glade matches {sec*20} run bossbar set {bar} name "+msg(f"{names[i]} | {sec//60}:{sec%60:02d}","aqua"))
    put("rest/tick",get("rest/tick").strip()+"\n"+"\n".join(extra))
    put(f"rest/expire_{i}",get(f"rest/expire_{i}").strip()+"\n"+'\n'.join(setb(u,-61,v,"red_nether_bricks") for u,v in [(x+2,z+2),(X-2,z+2),(x+2,Z-2),(X-2,Z-2)]))
    put("rest/reset",get("rest/reset").strip()+"\n"+f"tag @a remove {tag}\n"+"\n".join(setb(u,-61,v,"ochre_froglight") for u,v in [(x+2,z+2),(X-2,z+2),(x+2,Z-2),(X-2,Z-2)]))
put("winter/sanctuary_decor",safe_decor)
put("build/v21_finish_inner",get("build/v21_finish_inner").strip()+"\n"+call("winter/sanctuary_decor"))

# Aquatic trial: raise all normal maze coordinates 16 blocks, then carve a deep
# basin into the new foundation. Existing commands are translated, not duplicated.
# Keep the original command coordinate convention until the final translation.
trial=themes[0]
tx,tz,TX,TZ=bounds(trial)
# 41x41 zone, with a 33x33 water interior and a two-block-wide dry approach.
ax,az,bx,bz=tx+4,tz+4,TX-4,TZ-4
# Y below the old bedrock is virtual at generation time; translated to valid Y below.
trialbuild=[]
# Clear the old decorative basin, internal columns, and all ground-level structures.
trialbuild += [fill(tx,tz,TX,TZ,-60,-44,"air"),fill(tx,tz,TX,TZ,-61,-61,"prismarine_bricks")]
# Basin floor twelve blocks below the hall floor. Surface one block below hallway feet.
for x in range(ax,bx+1,8):
    for z in range(az,bz+1,8):
        X=min(x+7,bx);Z=min(z+7,bz)
        trialbuild += [fill(x,z,X,Z,-73,-73,"prismarine_bricks"),fill(x,z,X,Z,-72,-61,"water")]
# Walls below ground only: no raised tank, no projecting obstacles at entrances.
for x,z,X,Z in [(ax-1,az-1,bx+1,az-1),(ax-1,bz+1,bx+1,bz+1),(ax-1,az,ax-1,bz),(bx+1,az,bx+1,bz)]:
    trialbuild.append(fill(x,z,X,Z,-73,-61,"prismarine_bricks"))
# Narrow broken platforms on a winding course, 1–3 block gaps.
platforms=[]
for i,z in enumerate(range(az+1,bz,4)):
    xs=list(range(ax+1,bx,4))
    if i%2:xs.reverse()
    # Cross alternating stretches; connect consecutive rows at alternating ends.
    for k,x in enumerate(xs):
        if (i+k)%5==3 and k not in (0,len(xs)-1):
            trialbuild.append(setb(x,-61,z,"dark_prismarine"));platforms.append((x,z))
        else:
            trialbuild.append(fill(x,z,x+1,z+1,-61,-61,"dark_prismarine" if (i+k)%2 else "prismarine_bricks"));platforms.append((x,z))
    if i%2==0 and z+3<bz:trialbuild.append(setb(xs[-1],-61,z+3,"packed_ice"))
    elif z+3<bz:trialbuild.append(setb(xs[-1],-61,z+3,"packed_ice"))
# Underwater lamps and submerged columns give the creature cover without blocking recovery.
for x,z in [(ax+3,az+3),(bx-3,bz-3),(ax+3,bz-3),(bx-3,az+3),((ax+bx)//2,(az+bz)//2)]:
    trialbuild += [setb(x,-72,z,"sea_lantern"),fill(x,z,x,z,-71,-65,"prismarine")]
# Recovery ladders: only four designated exits, no continuous dry bypass inside basin.
for x,z,face in [(ax,az+2,"east"),(bx,bz-2,"west"),(ax,bz-2,"east"),(bx,az+2,"west")]:
    trialbuild += [fill(x,z,x,z,-72,-61,f"ladder[facing={face},waterlogged=true]"),setb(x,-60,z,"light[level=12]")]
put("winter/cistern",trialbuild)
# Replace old confinement and spawn coordinates with the deep trial bounds.
spawnx=(ax+bx)//2;spawnz=(az+bz)//2
spawnpos=f"{spawnx+.5} -67 {spawnz+.5}"
put("winter/encounters",get("winter/encounters").replace("105.5 -58 32.5",spawnpos).strip())
water_sel=f"x={ax},y=-72,z={az},dx={bx-ax},dy=12,dz={bz-az}"
put("winter/aquatic_tick",[
    f"execute as @a[tag=glade_runner,{water_sel}] at @s if block ~ ~ ~ minecraft:water run effect give @s minecraft:dolphins_grace 1 0 true",
    f"execute as @e[tag=glade_aquatic] at @s unless block ~ ~ ~ minecraft:water run tp @s {spawnpos}",
    f"execute as @e[tag=glade_aquatic] at @s unless entity @s[{water_sel}] run tp @s {spawnpos}"
])
put("winter/protect","\n".join(line for line in get("winter/protect").splitlines() if "unless entity @s[x=99" not in line))
# Make the trial mandatory: a relay is located on the far side of the basin.
# Preserve the four original relays and add an independent trial completion check.
finishx,finishz=bx-2,bz-2
put("winter/cistern",get("winter/cistern").strip()+"\n"+setb(finishx,-61,finishz,"emerald_block"))
put("winter/trial_tick",[
    f"execute if score #state glade matches 1 if score #trial glade matches 0 if entity @a[tag=glade_runner,x={finishx},y=-60,z={finishz},dx=1,dy=2,dz=1] run function glade:winter/trial_complete"
])
put("winter/trial_complete",["scoreboard players set #trial glade 1","tellraw @a[tag=glade_runner] "+msg("AQUATIC TRIAL COMPLETE","aqua"),"execute if score #keys glade matches 4 run function glade:round/unlock"])
put("round/init",get("round/init").strip()+"\nscoreboard players set #trial glade 0")
put("round/unlock",["execute unless score #trial glade matches 1 run return fail",*get("round/unlock").splitlines()])
put("round/tick",get("round/tick").replace("execute if score #keys glade matches 4 as @a","execute if score #keys glade matches 4 if score #trial glade matches 1 as @a").strip()+"\n"+call("winter/trial_tick"))
# Explicitly create a continuous foundation beneath the elevated maze, with water carved later.
foundation=[]
for x in range(0,M+9,16):
    for z in range(0,M+1,16):
        foundation.append(fill(x,z,min(x+15,M+8),min(z+15,M),-74,-63,"deepslate"))
put("winter/foundation",foundation)
put("build/v21_finish_inner",get("build/v21_finish_inner").replace(call("winter/cistern"),call("winter/foundation")+"\n"+call("winter/cistern")).strip())

# Enforce a real crossing rather than allowing players to walk around the basin.
# Keep the district perimeter and its existing maze entrances; only the trial
# objective requires ordered checkpoints over the water.
checkpoints=[platforms[0],platforms[len(platforms)//3],platforms[2*len(platforms)//3],platforms[-1]]
for i,(x,z) in enumerate(checkpoints):
    trialbuild += [setb(x,-61,z,"gold_block")]
    if i==0:trialbuild += [fill(ax-1,z,ax,z,-61,-61,"prismarine_bricks")]
    if i==len(checkpoints)-1:trialbuild += [setb(x,-61,z,"emerald_block")]
put("winter/cistern",trialbuild)
# Require consecutive landings, on solid marked blocks, not swimming nearby.
steps=[]
for i,(x,z) in enumerate(checkpoints):
    steps.append(f"execute if score #trial glade matches {i} as @a[tag=glade_runner,x={x},y=-60,z={z},dx=0,dy=1,dz=0] at @s if block ~ ~-1 ~ minecraft:{'emerald_block' if i==3 else 'gold_block'} run function glade:winter/trial_step_{i}")
    put(f"winter/trial_step_{i}",[f"scoreboard players set #trial glade {i+1}","tellraw @a[tag=glade_runner] "+msg(f"Aquatic trial checkpoint {i+1}/4","aqua")]+(["execute if score #keys glade matches 4 run function glade:round/unlock"] if i==3 else []))
put("winter/trial_tick",steps)
put("round/unlock",get("round/unlock").replace("#trial glade matches 1","#trial glade matches 4").strip())
put("round/tick",get("round/tick").replace("#trial glade matches 1","#trial glade matches 4").strip())
# Remove large mushroom caps which were the last unintended covered areas.
# Leave small upright fungal decorations instead of roof-like five-block caps.
for p in root.glob("build/v21_*.mcfunction"):
    p.write_text("\n".join(line for line in p.read_text().splitlines() if not (line.startswith("fill ") and line.endswith(" red_mushroom_block")))+"\n")


# v2.3 production stage 1: cumulative occupancy, recovery and gate rotation.
for i,r in enumerate(shelters):
    x,z,X,Z=bounds(r); cx,cz=(x+X)//2,(z+Z)//2
    sel=f"x={x},y=-62,z={z},dx={X-x},dy=16,dz={Z-z}"
    sc=f"#rest{i}";bar=f"glade:rest{i}"
    name=f"SAFE AREA {i+1}"
    t=get("rest/tick").replace(f"execute if score {sc} glade matches 1.. run scoreboard players remove {sc} glade 1",f"execute if score {sc} glade matches 1.. if entity @a[tag=glade_runner,{sel}] run scoreboard players remove {sc} glade 1")
    t=t.replace(names[i],name)
    t=t.replace(f"execute if score {sc} glade matches 600 run",f"execute if score {sc} glade matches 600 if entity @a[tag=glade_runner,{sel}] run")
    t=t.replace(f"execute if score {sc} glade matches 200 run",f"execute if score {sc} glade matches 200 if entity @a[tag=glade_runner,{sel}] run")
    # Warning sounds must occur once per timer value, not every tick while empty.
    t=t.replace(f"execute if score {sc} glade matches 600 if entity @a[tag=glade_runner,{sel}] run",f"execute if score {sc} glade matches 600 if entity @a[tag=glade_runner,{sel}] run")
    t+="\n"+f"execute if score {sc} glade matches 1.. run effect give @a[tag=glade_runner,{sel}] regeneration 2 1 true"
    t+="\n"+f"execute if score {sc} glade matches 1.. run effect give @a[tag=glade_runner,{sel}] saturation 1 0 true"
    put("rest/tick",t.strip())
    put(f"rest/start_{i}",[f"scoreboard players set {sc} glade 2400",f"tellraw @a[tag=glade_runner,{sel}] "+msg(f"{name}: 2 minutes of occupied time. The timer pauses when empty.","aqua")])
    # One-time supplies, not infinite replenishment when players enter.
    supply=setb(x+2,-60,z+2,'barrel{Items:[{Slot:0b,id:"minecraft:bread",count:12},{Slot:1b,id:"minecraft:cooked_beef",count:6},{Slot:2b,id:"minecraft:torch",count:12}]}')
    furniture=[supply,setb(X-2,-60,Z-2,'barrel{Items:[{Slot:0b,id:"minecraft:arrow",count:16},{Slot:1b,id:"minecraft:shield",count:1}]}'),setb(x+3,-60,z+2,"crafting_table"),setb(X-3,-60,Z-2,"furnace"),setb(cx,-61,cz,"sea_lantern")]
    for u,v in [(x+3,z+3),(X-3,z+3),(x+3,Z-3),(X-3,Z-3)]:
        furniture += [setb(u,-61,v,"sea_lantern"),setb(u,-56,v,"lantern[hanging=true]")]
    put("winter/sanctuary_decor",get("winter/sanctuary_decor").strip()+"\n"+"\n".join(furniture))
    put("rest/install",get("rest/install").replace(f"SHELTER {i+1} — remaining",name+" | 2:00").strip())
# During the hunt, choose two of four gates without replacement, opening the new pair
# before requesting closure of the other two. The permanent DFS backbone remains open.
import itertools
pairs=list(itertools.combinations(range(4),2))
for i,pair in enumerate(pairs):
    lines=[call(f"gates/open_{k}") for k in pair]
    for k in range(4):
        if k not in pair:
            x,z,X,Z=arch(wall(gates[k]))
            guard=f"x={x-1},y=-60,z={z-1},dx={X-x+2},dy=4,dz={Z-z+2}"
            lines += [f"execute unless entity @a[{guard}] unless entity @e[tag=glade_mob,{guard}] run function glade:gates/close_{k}"]
    put(f"gates/pair_{i}",lines)
put("gates/rotate",["scoreboard players set #gate_clock glade 0","execute store result score #gate_pair glade run random value 0..5"]+[f"execute if score #gate_pair glade matches {i} run function glade:gates/pair_{i}" for i in range(6)])
put("gates/rotation_tick",["scoreboard players add #gate_clock glade 1","execute if score #gate_clock glade matches 900.. run function glade:gates/rotate"])
put("round/init",get("round/init").strip()+"\n"+call("gates/rotate"))
put("round/tick",get("round/tick").strip()+"\n"+call("gates/rotation_tick"))
# Keep two open even in the pre-event village. Bell remains the hunt trigger.
put("gates/close",[call("gates/open_0"),call("gates/open_2"),call("gates/close_1"),call("gates/close_3")])
# Close district boundary openings on entry, after checking threshold for occupants.
trialdoors=[e for e in opened if (e[0] in trial)!=(e[1] in trial)]
assert trialdoors
door_open=[];door_lock=[]
for e in trialdoors:
    x,z,X,Z=arch(wall(e))
    door_open.append(fill(x,z,X,Z,-60,-49,"air"))
    door_lock.append(fill(x,z,X,Z,-60,-49,"iron_bars"))
put("winter/trial_open",door_open+["scoreboard players set #trial_lock glade 0"])
put("winter/trial_lock",door_lock+["scoreboard players set #trial_lock glade 1","title @a[tag=glade_runner] title "+msg("AQUATIC TRIAL","aqua"),"tellraw @a[tag=glade_runner] "+msg("The exits are sealed. Land on the four marked checkpoints in order. Complete the trial to reopen the gates.","yellow")])
district=f"x={tx},y=-73,z={tz},dx={TX-tx},dy=24,dz={TZ-tz}"
put("winter/trial_tick",[
    f"execute if score #trial_lock glade matches 0 if score #trial glade matches 0 if entity @a[tag=glade_runner,{district}] run function glade:winter/trial_lock",
    *get("winter/trial_tick").splitlines(),
    f"execute if score #trial_lock glade matches 1 unless entity @a[tag=glade_runner,{district}] run function glade:winter/trial_abort"
])
put("winter/trial_abort",["scoreboard players set #trial glade 0",call("winter/trial_open")])
put("winter/trial_step_3",get("winter/trial_step_3").strip()+"\n"+call("winter/trial_open"))
for name in ["round/init","stop","round/dawn"]:
    put(name,get(name).strip()+"\n"+call("winter/trial_open"))
# Blend the raised foundation into nearby terrain with a broad snowy terrace.
# The maze is now terrain-supported rather than a detached elevated platform.
terrain=[]
for x in range(-16,M+25,16):
    for z in range(-16,M+17,16):
        X=min(x+15,M+24);Z=min(z+15,M+16)
        if x<0 or z<0 or X>M or Z>M:
            # Only build outside the maze footprint to preserve the underground trial.
            if X<0 or Z<0 or x>M or z>M:
                terrain += [fill(x,z,X,Z,-79,-62,"stone"),fill(x,z,X,Z,-61,-61,"snow_block")]
# Four broad stepped access ramps from the terrace to surrounding superflat ground.
for i in range(16):
    terrain += [fill(C-3,-17-i,C+3,-17-i,-78,-62-i,"stone") if i<16 else "",setb(C,-61-i,-17-i,"snow_block")]
put("winter/terrain",[line for line in terrain if line])
put("build/v21_finish_inner",get("build/v21_finish_inner").replace(call("winter/foundation"),call("winter/terrain")+"\n"+call("winter/foundation")).strip())


# v2.3 stage 2: Christmas village and additional integrated hazards.
village=[]
houses=[(81,81),(89,81),(113,81),(121,81),(81,91),(121,91),(81,113),(121,113),(89,123),(113,123)]
for i,(x,z) in enumerate(houses):
    # Timber-frame facades, warm windows, steep gabled roofs, snow and eaves.
    for u in (x,x+6):
        for v in (z,z+6):village.append(fill(u,v,u,v,-60,-56,"stripped_dark_oak_log"))
    village += [fill(x+1,z,x+5,z,-57,-57,"white_terracotta"),setb(x+1,-58,z,"yellow_stained_glass"),setb(x+5,-58,z,"yellow_stained_glass"),setb(x+1,-58,z+1,"ochre_froglight"),setb(x+5,-58,z+1,"ochre_froglight")]
    for k in range(4):
        lo=x-1+k;hi=x+7-k;y=-55+k
        for u,facing in ((lo,"west"),(hi,"east")):
            village.append(fill(u,z-1,u,z+7,y,y,f"dark_oak_stairs[facing={facing}]"))
            village.append(fill(u,z-1,u,z+7,y+1,y+1,"snow_block"))
    village += [fill(x+3,z-1,x+3,z+7,-51,-51,"dark_oak_slab[type=bottom]"),setb(x+3,-58,z-1,"spruce_leaves[persistent=true]"),setb(x+2,-58,z-1,"spruce_leaves[persistent=true]"),setb(x+4,-58,z-1,"spruce_leaves[persistent=true]"),setb(x+3,-57,z-1,"red_wool")]
    for j in range(7):
        village.append(setb(x+j,-55,z-1,["ochre_froglight","red_wool","lime_wool","pearlescent_froglight"][j%4]))
    for u in (x+1,x+5):
        village += [setb(u,-60,z-1,"spruce_fence"),setb(u,-59,z-1,"lantern")]
# Street lamps and festive light strings, high enough for players to pass below.
for x,z in [(100,85),(110,85),(100,95),(110,95),(85,100),(85,110),(125,100),(125,110),(100,120),(110,120)]:
    village += [fill(x,z,x,z,-60,-56,"spruce_fence"),setb(x,-55,z,"lantern"),setb(x,-57,z,"red_wool")]
for z in [85,95,120]:
    for x in range(101,110):
        village.append(setb(x,-55,z,"iron_chain[axis=x]" if x%2 else ["ochre_froglight","verdant_froglight","pearlescent_froglight"][(x//2)%3]))
# Wrapped gift piles, festive planters and benches around the town square.
for i,(x,z) in enumerate([(92,101),(93,103),(93,107),(95,109),(99,109),(99,101),(110,99),(111,110)]):
    village += [setb(x,-60,z,["red_wool","green_wool","blue_wool","yellow_wool"][i%4]),setb(x,-59,z,"white_carpet")]
for x,z in [(87,96),(123,96),(87,118),(123,118)]:
    village += [setb(x,-60,z,"spruce_stairs[facing=north]"),setb(x+1,-60,z,"spruce_stairs[facing=north]"),setb(x-1,-60,z,"spruce_trapdoor[half=bottom,open=true,facing=east]"),setb(x+2,-60,z,"spruce_trapdoor[half=bottom,open=true,facing=west]")]
for x,z in [(82,99),(128,99),(82,109),(128,109),(99,82),(111,128)]:
    village += [setb(x,-60,z,"barrel"),fill(x,z,x,z,-59,-56,"spruce_leaves[persistent=true]"),setb(x,-55,z,"ochre_froglight")]
# Snowy square paving, no obstruction in the four gate corridors.
for x,z in [(100,100),(110,100),(100,110),(110,110),(104,96),(106,114),(96,104),(114,106)]:
    village.append(setb(x,-61,z,"ochre_froglight"))
put("winter/village_v23",village)
put("build/v21_finish_inner",get("build/v21_finish_inner").strip()+"\n"+call("winter/village_v23"))
# 36 new hazards supplement the existing 54. Keep permanent escape backbone,
# and leave two-block side bypasses where practical.
obstacle_cells=[c for c in eligible[132:] if c not in trap_cells][:36]
assert len(obstacle_cells)==36
extra_install=[];extra_tick=[];extra_reset=[]
for i,c in enumerate(obstacle_cells):
    x,z=center(c); sc=f"#hazard{i}"
    area=f"x={x-1},y=-60,z={z-1},dx=2,dy=2,dz=2"
    extra_install += [f"scoreboard players set {sc} glade 0"]
    extra_reset += [f"scoreboard players set {sc} glade 0"]
    kind=i%4
    if kind==0:
        # Stepped two-block-high hurdle across part of the cell, open side lane.
        extra_install += [fill(x-2,z-1,x+1,z-1,-60,-60,"polished_blackstone_bricks"),fill(x-1,z,x,z,-60,-59,"polished_blackstone_bricks"),fill(x-2,z+1,x+1,z+1,-60,-60,"polished_blackstone_bricks")]
        continue
    if kind==1:
        # Telegraph with copper floor, then raise pointed dripstone and deal damage.
        extra_install += [fill(x-1,z-1,x+1,z+1,-61,-61,"cut_copper")]
        on=[setb(x+u,-60,z+v,"pointed_dripstone[vertical_direction=up,thickness=tip]") for u,v in [(-1,-1),(1,-1),(0,0),(-1,1),(1,1)]]
        on += [f"execute as @a[tag=glade_runner,{area}] run damage @s 5 minecraft:generic"]
        off=[fill(x-1,z-1,x+1,z+1,-60,-60,"air")]
    elif kind==2:
        extra_install += [fill(x-1,z-1,x+1,z+1,-61,-61,"cracked_deepslate_tiles")]
        on=[fill(x-1,z-1,x+1,z+1,-62,-61,"air"),f"execute as @a[tag=glade_runner,{area}] run damage @s 4 minecraft:fall"]
        off=[fill(x-1,z-1,x+1,z+1,-62,-62,"cobbled_deepslate"),fill(x-1,z-1,x+1,z+1,-61,-61,"cracked_deepslate_tiles")]
    else:
        extra_install += [fill(x-1,z-1,x+1,z+1,-61,-61,"orange_terracotta")]
        on=[fill(x-1,z,x+1,z,-60,-60,"magma_block")]
        off=[fill(x-1,z,x+1,z,-60,-60,"air")]
    put(f"hazards/on_{i}",on)
    put(f"hazards/off_{i}",off)
    extra_tick += [f"execute if score {sc} glade matches 1.. run scoreboard players remove {sc} glade 1",f"execute if score {sc} glade matches 0 if entity @a[tag=glade_runner,{area}] run function glade:hazards/warn_{i}",f"execute if score {sc} glade matches 160 run function glade:hazards/on_{i}",f"execute if score {sc} glade matches 100 unless entity @a[{area}] run function glade:hazards/off_{i}",f"execute if score {sc} glade matches 100 if entity @a[{area}] run scoreboard players set {sc} glade 101"]
    put(f"hazards/warn_{i}",[f"scoreboard players set {sc} glade 180",f"execute positioned {x} -60 {z} run playsound minecraft:block.note_block.bass block @a[distance=..12] ~ ~ ~ 1 .6",f"particle minecraft:crit {x+.5} -59.8 {z+.5} .8 .1 .8 0 20 force"])
    extra_reset += [call(f"hazards/off_{i}")]
put("hazards/install",extra_install)
put("hazards/tick",extra_tick)
put("hazards/reset",extra_reset)
put("build/v21_finish_inner",get("build/v21_finish_inner").strip()+"\n"+call("hazards/install"))
put("round/tick",get("round/tick").strip()+"\n"+call("hazards/tick"))
put("round/init",get("round/init").strip()+"\n"+call("hazards/reset"))
# Keep the trial boundary shutters independent from optional rotating gates.
# Ground support must never produce commands below the minimum build height.
put("winter/terrain","\n".join(line for line in get("winter/terrain").splitlines() if not re.search(r" -8[0-9] ",line)))


# Final terrain integration: anchor the entire footprint down to the vanilla
# superflat substrate, and smoothly grade the exterior to the original surface.
# The 16x16 chunk footprint is within Minecraft's 256 forced-chunk limit.
put("setup_inner",get("setup_inner").replace(f"forceload add 0 0 {M+8} {M}","forceload add -16 -16 239 239").strip())
foundation=[]
for x in range(0,M+9,16):
    for z in range(0,M+1,16):
        foundation.append(fill(x,z,min(x+15,M+8),min(z+15,M),-79,-63,"stone"))
put("winter/foundation",foundation)
terrain=[]
# A 16-block gradient surrounding the full rectangle: one block of elevation
# change per block, no floating edge and no sheer exposed foundation.
for x in range(-16,235):
    for z in range(-16,227):
        if 0<=x<=M+8 and 0<=z<=M:continue
        distance=max(0,-x,x-(M+8),-z,z-M)
        if distance>16:continue
        top=-61-distance
        if top>-79:terrain += [setb(x,top,z,"snow_block")]
        if top>-78:terrain += [fill(x,z,x,z,-79,top-1,"stone")]
# Combine consecutive identical columns along Z to keep command count manageable.
# The exterior consists of nested rectangular terraces.
terrain=[]
for d in range(1,17):
    top=-61-d
    for x,z,X,Z in [(-d,-d,M+8+d,-d),(-d,M+d,M+8+d,M+d),(-d,-d+1,-d,M+d-1),(M+8+d,-d+1,M+8+d,M+d-1)]:
        for a in range(x,X+1,16):
            for b in range(z,Z+1,16):
                A=min(a+15,X);B=min(b+15,Z)
                terrain += [fill(a,b,A,B,-79,top-1,"stone"),fill(a,b,A,B,top,top,"snow_block")]
put("winter/terrain",terrain)
# Defer closure until a gate is actually clear. Open the replacement pair first.
# Exclude the current pair on each rotation, rather than allowing identical draws.
for i,pair in enumerate(pairs):
    pending=[]
    for k in range(4):
        pending.append(f"scoreboard players set #village_gate{k} glade {0 if k in pair else 1}")
    put(f"gates/pair_{i}",[call(f"gates/open_{k}") for k in pair]+pending)
put("gates/rotate",["scoreboard players set #gate_clock glade 0","execute store result score #gate_next glade run random value 0..4","execute if score #gate_next glade >= #gate_pair glade run scoreboard players add #gate_next glade 1","scoreboard players operation #gate_pair glade = #gate_next glade"]+[f"execute if score #gate_pair glade matches {i} run function glade:gates/pair_{i}" for i in range(6)])
put("round/init",get("round/init").replace(call("gates/rotate"),"scoreboard players set #gate_pair glade 0\n"+call("gates/pair_0")).strip())
pending=[]
for k in range(4):
    x,z,X,Z=arch(wall(gates[k]))
    guard=f"x={x-1},y=-60,z={z-1},dx={X-x+2},dy=4,dz={Z-z+2}"
    put(f"gates/finish_{k}",[call(f"gates/close_{k}"),f"scoreboard players set #village_gate{k} glade 0"])
    pending.append(f"execute if score #village_gate{k} glade matches 1 unless entity @a[{guard}] unless entity @e[tag=glade_mob,{guard}] run function glade:gates/finish_{k}")
put("gates/rotation_tick",get("gates/rotation_tick").strip()+"\n"+"\n".join(pending))
# Make safe areas fully resistant while occupied and clear lingering regeneration
# on exiting or expiration. The timer remains shared across all players.
for i,r in enumerate(shelters):
    x,z,X,Z=bounds(r)
    sel=f"x={x},y=-62,z={z},dx={X-x},dy=16,dz={Z-z}"
    tag=f"glade_inside_rest{i}"
    t=get("rest/tick")
    t=t.replace(f"execute as @a[tag={tag}] unless entity @s[{sel}] run tag @s remove {tag}",f"execute as @a[tag={tag}] unless entity @s[{sel}] run effect clear @s regeneration\nexecute as @a[tag={tag}] unless entity @s[{sel}] run effect clear @s resistance\nexecute as @a[tag={tag}] unless entity @s[{sel}] run tag @s remove {tag}")
    put("rest/tick",t.strip())
    put(f"rest/expire_{i}",get(f"rest/expire_{i}").strip()+"\n"+f"effect clear @a[tag=glade_runner,{sel}] regeneration\n effect clear @a[tag=glade_runner,{sel}] resistance".replace("\n ","\n"))
# Only invoke trial mechanics during an active hunt. Do not close doors while
# any player is still overlapping a boundary; retry each tick when it clears.
for e in trialdoors:
    x,z,X,Z=arch(wall(e))
    guard=f"x={x},y=-60,z={z},dx={X-x},dy=10,dz={Z-z}"
    # Individual doors close when clear; pending doors retry every tick.
    pass
trial_close=[]
for i,e in enumerate(trialdoors):
    x,z,X,Z=arch(wall(e))
    guard=f"x={x},y=-60,z={z},dx={X-x},dy=10,dz={Z-z}"
    put(f"winter/trial_door_{i}",[fill(x,z,X,Z,-60,-49,"iron_bars"),f"scoreboard players set #trial_door{i} glade 0"])
    trial_close.append(f"execute if score #trial_door{i} glade matches 1 unless entity @a[{guard}] run function glade:winter/trial_door_{i}")
put("winter/trial_lock",[f"scoreboard players set #trial_door{i} glade 1" for i in range(len(trialdoors))]+[line for line in get("winter/trial_lock").splitlines() if not line.startswith("fill ")]+trial_close)
put("winter/trial_tick",get("winter/trial_tick").strip()+"\n"+"\n".join("execute if score #trial_lock glade matches 1 run "+line for line in trial_close))
put("winter/trial_open",get("winter/trial_open").strip()+"\n"+"\n".join(f"scoreboard players set #trial_door{i} glade 0" for i in range(len(trialdoors))))


# v2.4 stage 1: reliable visibility, complete village interiors and holiday atmosphere.
# Use noncolliding light blocks on walkable routes, backed by physical fixtures.
# Preserve the existing traps, gate mechanisms, and environmental props.
v24_lights=[]
for c in sorted(outer):
    if c in trial:continue
    x,z=center(c)
    for u,v in [(x,z),(x-2,z-2),(x+2,z+2)]:
        v24_lights.append(f"execute if block {u} -59 {v} air run "+setb(u,-59,v,"light[level=14]"))
    for a in neighbors(c):
        if a not in outer or a in trial or c>a or edge(c,a) not in opened:continue
        u,v=center(a);a0,b0=(x+u)//2,(z+v)//2
        v24_lights.append(f"execute if block {a0} -59 {b0} air run "+setb(a0,-59,b0,"light[level=15]"))
# Highlight skulls, altars, machinery and themed decor without overwriting them.
for r in themes[1:]:
    x,z,X,Z=bounds(r)
    for u in range(x+2,X,4):
        for v in range(z+2,Z,4):
            v24_lights.append(f"execute if block {u} -58 {v} air run "+setb(u,-58,v,"light[level=15]"))
for r in shelters:
    x,z,X,Z=bounds(r)
    for u in range(x+2,X,4):
        for v in range(z+2,Z,4):
            v24_lights.append(f"execute if block {u} -58 {v} air run "+setb(u,-58,v,"light[level=15]"))
for i in range(0,len(v24_lights),200):
    put(f"winter/v24_light_{i//200}",v24_lights[i:i+200])
put("winter/v24_lighting",[call(f"winter/v24_light_{i//200}") for i in range(0,len(v24_lights),200)])
# Ten independently accessible, furnished cottages. Their doors face the
# closest free street (north/south for row houses, inward for the side houses).
interiors=[]
house_names=["Blacksmith","Bakery","Inn","General Store","Library","Toy Workshop","Guardhouse","Apothecary","Cottage","Town Hall"]
for i,(x,z) in enumerate(houses):
    # Clear all former interior clutter; retain existing frame and pitched roof.
    interiors += [fill(x+1,z+1,x+5,z+5,-60,-56,"air"),fill(x+1,z+1,x+5,z+5,-61,-61,"spruce_planks"),fill(x+1,z+1,x+5,z+5,-55,-55,"spruce_planks")]
    # All cottages have a true door, porch, open passage and readable entrance.
    # Frontage faces north for bottom row, south for top row, inward on side rows.
    if z==81:face="south";u,v=x+3,z+6;ox,oz=0,1
    elif z==123:face="north";u,v=x+3,z;ox,oz=0,-1
    elif x==81:face="east";u,v=x+6,z+3;ox,oz=1,0
    else:face="west";u,v=x,z+3;ox,oz=-1,0
    interiors += [fill(u,v,u,v,-60,-59,"air"),setb(u,-60,v,f"spruce_door[facing={face},half=lower,hinge=left,open=false]"),setb(u,-59,v,f"spruce_door[facing={face},half=upper,hinge=left,open=false]"),setb(u+ox,-61,v+oz,"stone_bricks"),fill(u+ox,v+oz,u+ox,v+oz,-60,-59,"air"),setb(u+ox,-58,v+oz,"lantern[hanging=true]")]
    # Restore the two original front windows and illuminate the new interior.
    interiors += [setb(x+1,-58,z,"yellow_stained_glass"),setb(x+5,-58,z,"yellow_stained_glass"),setb(x+3,-56,z+3,"lantern[hanging=true]")]
    for a,b in [(x+1,z+1),(x+5,z+1),(x+1,z+5),(x+5,z+5)]:
        interiors += [setb(a,-61,b,"ochre_froglight"),setb(a,-57,b,"light[level=15]")]
    # Leave the central cross aisle and all door paths unobstructed.
    slots=[(x+1,z+1),(x+5,z+1),(x+1,z+5),(x+5,z+5),(x+2,z+1),(x+4,z+5)]
    furniture=[
        ["anvil","blast_furnace","smithing_table","barrel","grindstone","cauldron"],
        ["smoker","barrel","furnace","crafting_table","cake","barrel"],
        ["barrel","spruce_stairs[facing=south]","barrel","spruce_stairs[facing=north]","red_bed[facing=east,part=foot]","spruce_planks"],
        ["barrel","barrel","crafting_table","chest","spruce_planks","barrel"],
        ["bookshelf","bookshelf","lectern","bookshelf","bookshelf","chiseled_bookshelf"],
        ["crafting_table","red_wool","green_wool","barrel","cartography_table","yellow_wool"],
        ["barrel","smithing_table","grindstone","barrel","anvil","crafting_table"],
        ["brewing_stand","cauldron","barrel","bookshelf","flower_pot","crafting_table"],
        ["furnace","crafting_table","barrel","spruce_stairs[facing=north]","flower_pot","spruce_planks"],
        ["lectern","spruce_stairs[facing=south]","spruce_stairs[facing=north]","barrel","bookshelf","spruce_planks"]
    ][i]
    for (a,b),block in zip(slots,furniture):
        interiors.append(setb(a,-60,b,block))
    if i==2:
        interiors += [setb(x+2,-60,z+1,"red_bed[facing=east,part=foot]"),setb(x+3,-60,z+1,"red_bed[facing=east,part=head]")]
    if i==8:
        interiors += [setb(x+2,-60,z+1,"white_bed[facing=east,part=foot]"),setb(x+3,-60,z+1,"white_bed[facing=east,part=head]")]
    if i==0:items='[{Slot:0b,id:"minecraft:iron_sword",count:1},{Slot:1b,id:"minecraft:iron_ingot",count:4}]'
    elif i==1:items='[{Slot:0b,id:"minecraft:bread",count:16},{Slot:1b,id:"minecraft:cooked_beef",count:8}]'
    elif i==6:items='[{Slot:0b,id:"minecraft:shield",count:2},{Slot:1b,id:"minecraft:arrow",count:16}]'
    elif i==7:items='[{Slot:0b,id:"minecraft:golden_apple",count:1},{Slot:1b,id:"minecraft:bread",count:4}]'
    else:items='[{Slot:0b,id:"minecraft:bread",count:4},{Slot:1b,id:"minecraft:torch",count:8}]'
    interiors.append(setb(x+5,-60,z+5,'barrel{Items:'+items+'}'))
    # Signs on the exterior wall above doors, and decorative wreath beside it.
    interiors += [setb(u,-57,v,f"spruce_wall_sign[facing={face}]"+'{front_text:{messages:['+','.join(json.dumps(t) for t in ["",house_names[i],"",""]) +']}}'),setb(u+ox,-56,v+oz,"ochre_froglight")]
# Maintain a festive bright village both before and after the horror reveal.
for x in range(81,131,4):
    for z in range(81,131,4):
        interiors.append(f"execute if block {x} -58 {z} air run "+setb(x,-58,z,"light[level=15]"))
for i in range(0,len(interiors),200):
    put(f"winter/v24_interiors_{i//200}",interiors[i:i+200])
put("winter/v24_interiors",[call(f"winter/v24_interiors_{i//200}") for i in range(0,len(interiors),200)])
put("build/v21_finish_inner",get("build/v21_finish_inner").strip()+"\n"+call("winter/v24_lighting")+"\n"+call("winter/v24_interiors"))
# Make the village prelude peaceful with a simple original holiday-like bell
# arpeggio composed of note-block sounds, no third-party music assets.
put("winter/arm",get("winter/arm").strip()+"\nscoreboard players set #festive_clock glade 0\n"+sound("block.note_block.chime","@a",.65,1))
melody=[(0,.794),(10,1),(20,1.189),(30,1),(40,.891),(50,1.122),(60,1.335),(70,1.122),(80,1),(90,1.189),(100,1.498),(110,1.189),(120,.891),(130,1),(140,1.122),(150,.794)]
put("winter/festive_tick",["scoreboard players add #festive_clock glade 1"]+[f"execute if score #festive_clock glade matches {t+1} run "+sound("block.note_block.bell","@a",.55,p) for t,p in melody]+["execute if score #festive_clock glade matches 200.. run scoreboard players set #festive_clock glade 0","particle minecraft:snowflake 105 -53 105 23 5 23 .015 18 normal @a"])
put("winter/tick",get("winter/tick").strip()+"\nexecute if score #winter glade matches 1 run function glade:winter/festive_tick")
# Short chimney smoke bursts only while the village is armed.
for x,z in houses:
    put("winter/festive_tick",get("winter/festive_tick").strip()+"\n"+f"execute if score #festive_clock glade matches 1 run particle minecraft:campfire_cosy_smoke {x+1} -49 {z+1} .1 .25 .1 .01 2 normal @a")


# v2.4 stage 2: seven recognizable environmental districts and a harder
# aquatic course. Every decorative hazard leaves a permanent traversable route.
district_names=["Drowned Temple","Bone Crypt","Overgrown Ruins","Infernal Forge","Frozen Shrine","Forgotten Temple","The Corruption"]
district_regions=themes+v24_regions
district_sounds=["ambient.underwater.loop","ambient.cave","block.azalea_leaves.break","block.lava.ambient","block.glass.break","block.stone.hit","entity.warden.heartbeat"]
district_build=[]
def safe_floor(x,z,X,Z,mat):
    district_build.append(fill(x,z,X,Z,-61,-61,mat))
def lit(x,y,z,material="sea_lantern"):
    district_build.append(setb(x,y,z,material))
# Bone crypt: two illuminated skulls and burial rows with carved ribs.
x,z,X,Z=bounds(themes[1]);cx,cz=(x+X)//2,(z+Z)//2
safe_floor(x,z,X,Z,"polished_blackstone_bricks")
for u,v in [(x+4,z+4),(X-4,Z-4)]:
    district_build += [fill(u-2,v,u+2,v,-60,-60,"chiseled_deepslate"),fill(u-2,v,u+2,v,-59,-56,"bone_block"),fill(u-1,v,u-1,v,-58,-57,"black_concrete"),fill(u+1,v,u+1,v,-58,-57,"black_concrete"),setb(u,-59,v,"black_concrete"),setb(u,-60,v-1,"skeleton_skull")]
    lit(u-2,-61,v-2,"ochre_froglight");lit(u+2,-61,v-2,"ochre_froglight")
for u in [x+3,X-3]:
    for v in [cz-2,cz+2]:
        district_build += [setb(u,-60,v,"soul_lantern"),setb(u,-61,v,"chiseled_polished_blackstone")]
# Overgrown ruins: open-air crumbling pillars, roots and lush illuminated moss.
x,z,X,Z=bounds(themes[2])
safe_floor(x,z,X,Z,"mossy_stone_bricks")
for u,v in [(x+4,z+4),(X-4,z+4),(x+4,Z-4),(X-4,Z-4)]:
    district_build += [fill(u,v,u,v,-60,-54,"mossy_cobblestone"),setb(u,-53,v,"moss_block"),setb(u+1,-60,v,"moss_carpet"),setb(u,-60,v+1,"azalea"),setb(u+1,-58,v,"vine[west=true]"),setb(u-1,-59,v,"vine[east=true]")]
    lit(u+1,-61,v+1,"verdant_froglight")
# Infernal forge: recessed lava channels with broad uninterrupted crossing lanes.
x,z,X,Z=bounds(themes[3]);cx,cz=(x+X)//2,(z+Z)//2
safe_floor(x,z,X,Z,"polished_blackstone_bricks")
for u in [cx-5,cx+5]:
    district_build += [fill(u,z+3,u,Z-3,-63,-63,"blackstone"),fill(u,z+3,u,Z-3,-62,-61,"lava")]
    for v in [z+3,cz,Z-3]:
        district_build += [fill(u-1,v,u+1,v+1,-61,-61,"polished_blackstone_bricks")]
for u,v in [(x+3,z+3),(X-3,z+3),(x+3,Z-3),(X-3,Z-3)]:
    district_build += [fill(u,v,u,v,-60,-55,"polished_blackstone_bricks"),setb(u,-54,v,"shroomlight"),setb(u,-60,v+1,"blast_furnace"),setb(u+1,-60,v,"magma_block")]
# Frozen shrine: actual slippery ice floors, frozen pillars and pale stone.
x,z,X,Z=bounds(v24_regions[0]);cx,cz=(x+X)//2,(z+Z)//2
safe_floor(x,z,X,Z,"packed_ice")
district_build += [fill(x,cz-1,X,cz+1,-61,-61,"calcite"),fill(cx-1,z,cx+1,Z,-61,-61,"polished_diorite")]
for u,v in [(x+4,z+4),(X-4,z+4),(x+4,Z-4),(X-4,Z-4)]:
    district_build += [fill(u,v,u,v,-60,-53,"blue_ice"),setb(u,-52,v,"sea_lantern"),setb(u+1,-61,v,"snow_block"),setb(u,-61,v+1,"snow_block")]
    lit(u+1,-61,v+1)
# Forgotten temple: open-air sandstone columns and raised ritual platform.
x,z,X,Z=bounds(v24_regions[1]);cx,cz=(x+X)//2,(z+Z)//2
safe_floor(x,z,X,Z,"cut_sandstone")
for u,v in [(x+4,z+4),(X-4,z+4),(x+4,Z-4),(X-4,Z-4)]:
    district_build += [fill(u,v,u,v,-60,-52,"cut_sandstone"),setb(u,-51,v,"chiseled_sandstone"),setb(u,-60,v+1,"chiseled_sandstone")]
    lit(u+1,-61,v+1,"ochre_froglight")
district_build += [fill(cx-3,cz-3,cx+3,cz+3,-60,-60,"smooth_sandstone"),fill(cx-2,cz-2,cx+2,cz+2,-59,-59,"cut_sandstone"),setb(cx,-58,cz,"chiseled_sandstone")]
for u,v,face in [(cx,cz-4,"south"),(cx,cz+4,"north"),(cx-4,cz,"east"),(cx+4,cz,"west")]:
    district_build.append(setb(u,-60,v,f"sandstone_stairs[facing={face}]"))
# Corruption: sculk veins, eerie growths, isolated shriekers and lit safe footing.
x,z,X,Z=bounds(v24_regions[2]);cx,cz=(x+X)//2,(z+Z)//2
safe_floor(x,z,X,Z,"deepslate_tiles")
for u,v in [(x+4,z+4),(X-4,z+4),(x+4,Z-4),(X-4,Z-4)]:
    district_build += [fill(u-2,v-2,u+2,v+2,-61,-61,"sculk"),fill(u,v,u,v,-60,-55,"sculk"),setb(u,-54,v,"sculk_catalyst"),setb(u+1,-60,v,"sculk_shrieker[can_summon=false]"),setb(u-1,-60,v,"soul_lantern")]
    lit(u+2,-61,v+2,"pearlescent_froglight")
# Nonblocking lights at both ground and prop height; no additional roof sections.
for r in district_regions[1:]:
    x,z,X,Z=bounds(r)
    for u in range(x+2,X,4):
        for v in range(z+2,Z,4):
            district_build.append(f"execute if block {u} -58 {v} air run "+setb(u,-58,v,"light[level=15]"))
# Rebuild aquatic platforms as a single readable switchback route. Platforms
# rise up to two blocks above the water, preventing easy swim-to-checkpoint skips.
# All jumps have at most three empty horizontal blocks and at most one block rise.
hard=[]
for x in range(ax,bx+1,8):
    for z in range(az,bz+1,8):
        X=min(x+7,bx);Z=min(z+7,bz)
        hard += [fill(x,z,X,Z,-61,-61,"water"),fill(x,z,X,Z,-60,-56,"air")]
course=[]
xs=list(range(ax+1,bx,4))
zs=list(range(az+1,bz,4))
for row,z in enumerate(zs):
    rowxs=xs if row%2==0 else list(reversed(xs))
    for k,x in enumerate(rowxs):
        height=[-60,-59,-58,-59][(row+k)%4]
        if k==0 or k==len(rowxs)-1:height=-59
        course.append((x,z,height))
        hard.append(setb(x,height,z,"packed_ice" if (row+k)%5==2 else "dark_prismarine"))
        hard.append(setb(x,height+2,z,"light[level=15]"))
# Start and finish ledges, visible lamps and submerged directional lighting.
sx,sz,sy=course[0]
hard += [fill(ax-1,sz,ax,sz,-61,-61,"prismarine_bricks"),setb(ax,sy,sz,"prismarine_bricks")]
for u in range(ax,bx+1,4):
    for v in range(az,bz+1,4):
        hard.append(setb(u,-70,v,"sea_lantern"))
for u,v in [(ax-2,az-2),(bx+2,az-2),(ax-2,bz+2),(bx+2,bz+2)]:
    hard += [fill(u,v,u,v,-60,-55,"prismarine_bricks"),setb(u,-54,v,"sea_lantern")]
for u,v,face in [(ax,az+2,"east"),(bx,bz-2,"west"),(ax,bz-2,"east"),(bx,az+2,"west")]:
    hard += [fill(u,v,u,v,-72,-61,f"ladder[facing={face},waterlogged=true]"),setb(u,-60,v,"light[level=15]")]
# Track every landing, not merely four freely skippable checkpoints.
# Team progression resets only on the group's total departure; falling sends
# the individual back to the latest checkpoint, not out of the locked district.
count=len(course)
marks={0,count//3,2*count//3,count-1}
for i,(x,z,y) in enumerate(course):
    block="emerald_block" if i==count-1 else "gold_block" if i in marks else ("packed_ice" if ((i//len(xs))+(i%len(xs)))%5==2 else "dark_prismarine")
    hard.append(setb(x,y,z,block))
put("winter/cistern",get("winter/cistern").strip()+"\n"+"\n".join(hard))
old=get("winter/trial_tick").splitlines()
old=[l for l in old if "run function glade:winter/trial_step_" not in l]
course_tick=[]
for i,(x,z,y) in enumerate(course):
    # A landing must be on the intended height and solid block, not in water.
    sel=f"x={x},y={y+1},z={z},dx=0,dy=0,dz=0"
    course_tick.append(f"execute if score #trial_lock glade matches 1 if score #course glade matches {i} if entity @a[tag=glade_runner,{sel}] run function glade:winter/course_{i}")
    cmds=[f"scoreboard players set #course glade {i+1}"]
    if i in marks:
        stage=sorted(marks).index(i)+1
        cmds += [f"scoreboard players set #trial glade {stage}","tellraw @a[tag=glade_runner] "+msg(f"Drowned Temple checkpoint {stage}/4","aqua")]
        if i==count-1:cmds += [call("winter/trial_open"),"execute if score #keys glade matches 4 run function glade:round/unlock"]
    put(f"winter/course_{i}",cmds)
put("winter/trial_tick",old+course_tick)
put("winter/trial_lock",get("winter/trial_lock").replace("Land on the four marked checkpoints in order.","Follow the illuminated platforms in order. Every landing counts. Reach all four gold/emerald checkpoints.").strip()+"\nscoreboard players set #course glade 0")
for name in ["round/init","winter/trial_abort"]:
    put(name,get(name).strip()+"\nscoreboard players set #course glade 0")
# District arrival titles and occasional localized ambient effects.
district_tick=[]
for i,r in enumerate(district_regions):
    x,z,X,Z=bounds(r);sel=f"x={x},y=-73,z={z},dx={X-x},dy=32,dz={Z-z}";tag=f"glade_district{i}"
    district_tick += [f"execute as @a[tag=glade_runner,tag=!{tag},{sel}] run title @s actionbar "+msg("Discovered: "+district_names[i],"gold"),f"tag @a[tag=glade_runner,{sel}] add {tag}",f"execute if score #district_audio glade matches 240 as @a[tag=glade_runner,{sel}] at @s run playsound minecraft:{district_sounds[i]} ambient @s ~ ~ ~ .6 .8"]
put("winter/district_tick",["scoreboard players add #district_audio glade 1"]+district_tick+["execute if score #district_audio glade matches 240.. run scoreboard players set #district_audio glade 0"])
put("round/init",get("round/init").strip()+"\nscoreboard players set #district_audio glade 0\n"+"\n".join(f"tag @a remove glade_district{i}" for i in range(len(district_regions))))
put("round/tick",get("round/tick").strip()+"\n"+call("winter/district_tick"))
for i in range(0,len(district_build),200):
    put(f"winter/v24_district_{i//200}",district_build[i:i+200])
put("winter/v24_districts",[call(f"winter/v24_district_{i//200}") for i in range(0,len(district_build),200)])
put("build/v21_finish_inner",get("build/v21_finish_inner").strip()+"\n"+call("winter/v24_districts"))


# v2.4 stage 3: exploration rewards, relay challenges and escalating horror.
# Add supply caches to low-degree cells, never obstructing a permanent opening.
cache_candidates=[c for c in eligible[180:] if c not in trap_cells and c not in obstacle_cells and sum(edge(c,n) in opened for n in neighbors(c))==1]
cache_build=[]
for i,c in enumerate(cache_candidates[:24]):
    x,z=center(c)
    blocked=[n for n in neighbors(c) if edge(c,n) not in opened and edge(c,n) not in shifts]
    if not blocked:continue
    a,b=blocked[0];u=x+2*(a-c[0]);v=z+2*(b-c[1])
    items=[
      '[{Slot:0b,id:"minecraft:bread",count:6},{Slot:1b,id:"minecraft:torch",count:8}]',
      '[{Slot:0b,id:"minecraft:arrow",count:12},{Slot:1b,id:"minecraft:shield",count:1}]',
      '[{Slot:0b,id:"minecraft:golden_apple",count:1},{Slot:1b,id:"minecraft:cooked_beef",count:3}]',
      '[{Slot:0b,id:"minecraft:iron_ingot",count:3},{Slot:1b,id:"minecraft:bread",count:4}]'
    ][i%4]
    cache_build += [setb(u,-60,v,'barrel{Items:'+items+'}'),setb(u,-59,v,"lantern"),setb(u,-61,v,"cracked_stone_bricks")]
    # Abandoned belongings and red tracks beside selected caches.
    if i%3==0:
        cache_build += [setb(x-1,-61,z,"red_nether_bricks"),setb(x,-61,z+1,"red_nether_bricks"),setb(x+1,-61,z+1,"cracked_deepslate_bricks")]
    if i%4==0:cache_build.append(setb(u,-58,v,"skeleton_skull"))
put("winter/v24_caches",cache_build)
put("build/v21_finish_inner",get("build/v21_finish_inner").strip()+"\n"+call("winter/v24_caches"))
# Replace proximity-only relay activation with distinct tests. Original relay
# functions remain the one-time completion handlers and update the existing HUD.
relay_tick=[]
for i,c in enumerate(relays):
    x,z=center(c);area=f"x={x-2},y=-61,z={z-2},dx=4,dy=8,dz=4"; sc=f"#rchallenge{i}"
    # Relay 1: hold the exposed position for 12 seconds.
    # Relay 2: occupy two marked pressure pads in order.
    # Relay 3: kill a marked guardian.
    # Relay 4: reach the top of a short open-air stair tower.
    put(f"relay/begin_{i}",[f"scoreboard players set {sc} glade 1","tellraw @a[tag=glade_runner,"+area+"] "+msg(["Hold the relay for twelve seconds without leaving.","Step on both gold pads in order.","Defeat the relay guardian.","Climb the steps to the emerald platform."][i],"yellow")])
    relay_tick.append(f"execute if score #relay{i} glade matches 0 if score {sc} glade matches 0 if entity @a[tag=glade_runner,{area}] run function glade:relay/begin_{i}")
    if i==0:
        relay_tick += [f"execute if score #relay{i} glade matches 0 if score {sc} glade matches 1.. if entity @a[tag=glade_runner,{area}] run scoreboard players add {sc} glade 1",f"execute if score #relay{i} glade matches 0 if score {sc} glade matches 1.. unless entity @a[tag=glade_runner,{area}] run scoreboard players set {sc} glade 0",f"execute if score #relay{i} glade matches 0 if score {sc} glade matches 241.. run function glade:relay/{i}"]
    elif i==1:
        for u,v in [(x-1,z-1),(x+1,z+1)]:cache_build.append(setb(u,-61,v,"gold_block"))
        relay_tick += [f"execute if score #relay{i} glade matches 0 if score {sc} glade matches 1 if entity @a[tag=glade_runner,x={x-1},y=-60,z={z-1},dx=0,dy=1,dz=0] run scoreboard players set {sc} glade 2",f"execute if score #relay{i} glade matches 0 if score {sc} glade matches 2 if entity @a[tag=glade_runner,x={x+1},y=-60,z={z+1},dx=0,dy=1,dz=0] run function glade:relay/{i}"]
    elif i==2:
        put(f"relay/begin_{i}",get(f"relay/begin_{i}").strip()+"\n"+f'summon glade:hollow {x+.5} -60 {z-1+.5} {{Tags:["glade_mob","glade_relay_guardian"],PersistenceRequired:1b}}')
        relay_tick += [f"execute if score #relay{i} glade matches 0 if score {sc} glade matches 1 unless entity @e[tag=glade_relay_guardian] if entity @a[tag=glade_runner,{area}] run function glade:relay/{i}"]
    else:
        cache_build += [setb(x-2,-60,z,"polished_tuff"),fill(x-1,z,x-1,z,-60,-59,"polished_tuff"),fill(x,z,x,z,-60,-58,"polished_tuff"),fill(x+1,z,x+1,z,-60,-57,"polished_tuff"),setb(x+2,-56,z,"emerald_block"),setb(x+2,-54,z,"light[level=15]")]
        relay_tick += [f"execute if score #relay{i} glade matches 0 if score {sc} glade matches 1 if entity @a[tag=glade_runner,x={x+2},y=-55,z={z},dx=0,dy=1,dz=0] run function glade:relay/{i}"]
    # Preserve the permanent lodestone/indicator at center, avoid any early
    # activation through the old proximity-only code.
    rt=get("round/tick").splitlines()
    put("round/tick",[l for l in rt if not (f"#relay{i} glade matches 0" in l and f"function glade:relay/{i}" in l)])
put("winter/v24_caches",cache_build)
put("relay/challenges",relay_tick)
put("round/tick",get("round/tick").strip()+"\n"+call("relay/challenges"))
put("round/init",get("round/init").strip()+"\n"+"\n".join(f"scoreboard players set #rchallenge{i} glade 0" for i in range(4)))
# Randomized sound events happen only outside the village and only to runners.
events=[("entity.warden.heartbeat",.7,.65),("entity.ghast.scream",.35,.7),("ambient.cave",.8,.6),("entity.enderman.stare",.5,.8),("block.chain.break",.6,.65),("entity.zombie.step",.7,.55)]
for i,(snd,vol,pitch) in enumerate(events):
    put(f"horror/random_{i}",[f"execute as @a[tag=glade_runner] at @s unless entity @s[x=79,y=-61,z=79,dx=52,dy=30,dz=52] run playsound minecraft:{snd} ambient @s ~4 ~ ~-3 {vol} {pitch}"])
put("horror/random_event",["execute store result score #horror_choice glade run random value 0..5","execute store result score #horror_wait glade run random value 400..1000"]+[f"execute if score #horror_choice glade matches {i} run function glade:horror/random_{i}" for i in range(6)])
put("round/init",get("round/init").strip()+"\nscoreboard players set #horror_wait glade 600\nscoreboard players set #v24_elapsed glade 0\nscoreboard players set #escape glade 0")
# Encounter escalation based on active hunt time, with a global population cap.
# Spawn each extra hunter in a distinct district approach, never inside a safe area.
escalation=[]
for j,(kind,c) in enumerate([("hollow",(12,29)),("stalker",(25,14)),("krampus",(17,31)),("griever",(9,10))]):
    x,z=center(c)
    escalation.append(f'execute if score #v24_elapsed glade matches {3600+j*2400} if score #hunt glade matches 1 if score #v24_population glade matches ..29 run summon glade:{kind} {x+.5} -60 {z+.5} {{Tags:["glade_mob","glade_patrol"],PersistenceRequired:1b}}')
# Territory-biased initial spawns add a small set of themed hunters.
for kind,c in [("hollow",(6,16)),("krampus",(17,30)),("stalker",(27,24))]:
    x,z=center(c)
    put("horror/spawn",get("horror/spawn").strip()+"\n"+f'execute if score #v24_population glade matches ..29 run summon glade:{kind} {x+.5} -60 {z+.5} {{Tags:["glade_mob","glade_patrol"],PersistenceRequired:1b}}')
put("horror/escalate",["scoreboard players add #v24_elapsed glade 1","scoreboard players remove #horror_wait glade 1","execute if score #horror_wait glade matches ..0 run function glade:horror/random_event","execute store result score #v24_population glade if entity @e[tag=glade_mob]"]+escalation)
put("round/tick",get("round/tick").strip()+"\n"+call("horror/escalate"))
# Final escape: activate only once, preserve exit eligibility and announce a chase.
put("round/unlock",get("round/unlock").strip()+"\nexecute if score #escape glade matches 0 run function glade:round/escape")
escape=["scoreboard players set #escape glade 1","title @a[tag=glade_runner] title "+msg("RUN FOR THE EXIT","dark_red"),"title @a[tag=glade_runner] subtitle "+msg("The labyrinth knows you are leaving.","red"),sound("entity.warden.roar","@a[tag=glade_runner]",1,.7),sound("music.dragon","@a[tag=glade_runner]",.85,1)]
for kind,c in [("stalker",(32,17)),("griever",(30,16)),("krampus",(31,18))]:
    x,z=center(c)
    escape.append(f'summon glade:{kind} {x+.5} -60 {z+.5} {{Tags:["glade_mob","glade_escape"],PersistenceRequired:1b}}')
put("round/escape",escape)
# Escalate the cinematic with visible snow and a brief light flicker, restoring
# village lighting before the event launches. Keep the village permanently safe.
put("winter/flicker",[
    setb(100,-55,85,"red_wool"),setb(110,-55,85,"red_wool"),setb(100,-55,95,"red_wool"),setb(110,-55,95,"red_wool"),
    sound("block.note_block.bass","@a",1,.5),"particle minecraft:snowflake 105 -55 105 20 5 20 .08 100 force @a"
])
put("winter/restore_lights",[setb(x,-55,z,"lantern") for x,z in [(100,85),(110,85),(100,95),(110,95)]])
put("winter/intro",get("winter/intro").strip()+"\nexecute if score #intro glade matches 60 run function glade:winter/flicker\nexecute if score #intro glade matches 100 run function glade:winter/restore_lights\nexecute if score #intro glade matches 160 run function glade:winter/flicker\nexecute if score #intro glade matches 280 run function glade:winter/restore_lights")
put("winter/trigger",get("winter/trigger").strip()+"\nstopsound @a master minecraft:block.note_block.bell")
put("help",["tellraw @s "+msg("THE GLADE v2.4 — The Cursed Labyrinth","gold"),"tellraw @s "+msg("Four unique relay challenges and the Drowned Temple trial unlock the east exit.","yellow"),"tellraw @s "+msg("Host: setup, winter/register, winter/arm. Safe areas have 120 seconds of occupied time.","green")])


# v2.5 stage 1: distinguishable creature audio, directional relay beacons,
# deep-water recovery and a functional on-demand aquatic encounter.
p=java/"Hunter.java"
j=p.read_text()
anchor=' private final AnimatableInstanceCache cache='
assert anchor in j
j=j.replace(anchor,''' private int gladeAudioCooldown=0, gladePreviousHurt=0;
 private boolean gladeDeathSound=false;
 private final AnimatableInstanceCache cache=''')
anchor='  super.tick();'
assert anchor in j
j=j.replace(anchor,anchor+'''
  if (level() instanceof ServerLevel audioLevel) {
   String kind=getType()==Glade.LURKER.get()?"lurker":getType()==Glade.ANGEL.get()?"angel":getType()==Glade.KRAMPUS.get()?"krampus":getType()==Glade.HOLLOW.get()?"hollow":getType()==Glade.STALKER.get()?"stalker":"griever";
   String phase=null;
   if (!isAlive() && !gladeDeathSound) {gladeDeathSound=true;phase="death";}
   else if (isAlive() && hurtTime>gladePreviousHurt) phase="hurt";
   else if (isAlive() && --gladeAudioCooldown<=0) {
    gladeAudioCooldown=45+random.nextInt(45);
    for(ServerPlayer listener:audioLevel.players()) {
     if(!listener.isSpectator() && !listener.isCreative() && distanceToSqr(listener)<400) {phase="approach";break;}
    }
   }
   gladePreviousHurt=hurtTime;
   if(phase!=null){
    var command="execute positioned "+getX()+" "+getY()+" "+getZ()+" run function glade:audio/"+kind+"/"+phase;
    audioLevel.getServer().getCommands().performPrefixedCommand(audioLevel.getServer().createCommandSourceStack().withLevel(audioLevel).withSuppressedOutput(),command);
   }
  }
''',1)
p.write_text(j)
# Sound commands use positional vanilla samples, not copyrighted audio files.
profiles={
 "hollow":[("entity.iron_golem.step",.85,.55),("entity.ravager.hurt",.9,.65),("entity.ravager.death",1,.55)],
 "stalker":[("entity.spider.step",.75,1.3),("entity.phantom.hurt",.9,1.35),("entity.phantom.death",1,1.3)],
 "griever":[("entity.zombie.attack_iron_door",.65,.6),("entity.hoglin.hurt",.9,.7),("entity.hoglin.death",1,.65)],
 "krampus":[("block.chain.step",.95,.55),("entity.warden.hurt",.9,.8),("entity.warden.death",1,.8)],
 "lurker":[("entity.drowned.ambient_water",.9,.6),("entity.guardian.hurt",.9,.7),("entity.guardian.death",1,.6)],
 "angel":[("entity.phantom.flap",.85,.55),("entity.ghast.hurt",.9,.85),("entity.ghast.death",1,.75)]
}
for kind,profile in profiles.items():
    for phase,(snd,volume,pitch) in zip(("approach","hurt","death"),profile):
        put(f"audio/{kind}/{phase}",[f"playsound minecraft:{snd} hostile @a[distance=..28] ~ ~ ~ {volume} {pitch} 0"])
beacons=["scoreboard players add #relay_ping glade 1"]
for i,c in enumerate(relays):
    x,z=center(c)
    beacons += [f"execute if score #relay_ping glade matches 400 if score #relay{i} glade matches 0 positioned {x} -59 {z} run playsound minecraft:block.amethyst_block.chime master @a[tag=glade_runner,distance=..64] ~ ~ ~ 4 {0.8+i*.14} 0",f"execute if score #relay{i} glade matches 0 positioned {x} -58 {z} if entity @a[tag=glade_runner,distance=..20] run particle minecraft:end_rod ~ ~ ~ .3 .7 .3 .01 1 normal @a[tag=glade_runner,distance=..20]"]
beacons += ["execute if score #relay_ping glade matches 400.. run scoreboard players set #relay_ping glade 0"]
put("relay/beacons",beacons)
put("round/init",get("round/init").strip()+"\nscoreboard players set #relay_ping glade 0")
put("round/tick",get("round/tick").strip()+"\n"+call("relay/beacons"))
# Fix the original perimeter guard: the basin is below the usual maze floor.
# Only expand the vertical guard, preserving the original horizontal boundaries.
t=get("round/tick")
t=t.replace("y=-63,z=0,dx=218,dy=20","y=-74,z=0,dx=218,dy=35")
put("round/tick",t)
# The original Lurker spawn was inside a submerged pillar. Use an unobstructed
# water cell and keep the native mob inside the full deep basin.
oldspawn=spawnpos
spawnpos=f"{ax+2.5} -67 {az+2.5}"
put("winter/encounters","\n".join(l for l in get("winter/encounters").splitlines() if "glade_aquatic" not in l))
put("winter/lurker_spawn",[f'execute unless entity @e[tag=glade_aquatic] if block {ax+2} -67 {az+2} water run summon glade:lurker {spawnpos} {{Tags:["glade_mob","glade_aquatic"],PersistenceRequired:1b}}'])
put("winter/aquatic_tick",[
    f"execute as @a[tag=glade_runner,{water_sel}] at @s if block ~ ~ ~ water run effect give @s dolphins_grace 2 0 true",
    f"execute as @e[tag=glade_aquatic] at @s unless entity @s[{water_sel}] run tp @s {spawnpos}",
    f"execute if score #trial_lock glade matches 1 if score #lurker_spawned glade matches 0 run function glade:winter/lurker_spawn",
    "execute if entity @e[tag=glade_aquatic] run scoreboard players set #lurker_spawned glade 1"
])
put("round/init",get("round/init").strip()+"\nscoreboard players set #lurker_spawned glade 0")
put("winter/trial_lock",get("winter/trial_lock").strip()+"\nscoreboard players set #lurker_spawned glade 0\n"+call("winter/lurker_spawn"))
put("winter/trial_abort",get("winter/trial_abort").strip()+"\nkill @e[tag=glade_aquatic]")
# Widen alternating platforms and use a uniform one-block elevation difference.
# Keep the original sequential checkpoint locations and all recovery ladders.
easy=[]
collapse=[]
reset=[]
for i,(x,z,y) in enumerate(course):
    if i in marks:continue
    # Extend toward the previous landing, so each gap is at most two blocks.
    px,pz,py=course[i-1]
    u=x+(1 if px>x else -1 if px<x else 0);v=z+(1 if pz>z else -1 if pz<z else 0)
    block="dark_prismarine"
    easy += [setb(x,y,z,block),setb(u,y,v,block)]
    sc=f"#float{i}"
    sel=f"x={min(x,u)},y={y+1},z={min(z,v)},dx={abs(u-x)},dy=0,dz={abs(v-z)}"
    collapse += [f"execute if score {sc} glade matches 0..99 if entity @a[tag=glade_runner,{sel}] run scoreboard players add {sc} glade 1",f"execute if score {sc} glade matches 1..99 unless entity @a[tag=glade_runner,{sel}] run scoreboard players set {sc} glade 0",f"execute if score {sc} glade matches 80 run playsound minecraft:block.stone.break block @a[tag=glade_runner,{sel}] {x} {y} {z} .8 .7",f"execute if score {sc} glade matches 100 run function glade:winter/float_drop_{i}",f"execute if score {sc} glade matches 101.. run scoreboard players add {sc} glade 1",f"execute if score {sc} glade matches 180.. unless entity @a[{sel}] run function glade:winter/float_reset_{i}"]
    put(f"winter/float_drop_{i}",[setb(x,y,z,"air"),setb(u,y,v,"air"),f"scoreboard players set {sc} glade 101"])
    put(f"winter/float_reset_{i}",[setb(x,y,z,block),setb(u,y,v,block),f"scoreboard players set {sc} glade 0"])
    reset.append(call(f"winter/float_reset_{i}"))
put("winter/cistern",get("winter/cistern").strip()+"\n"+"\n".join(easy))
put("winter/float_tick",collapse)
put("winter/float_reset",reset)
put("winter/trial_tick",get("winter/trial_tick").strip()+"\nexecute if score #trial_lock glade matches 1 run function glade:winter/float_tick")
for n in ["winter/trial_lock","winter/trial_abort"]:
    put(n,get(n).strip()+"\n"+call("winter/float_reset"))
# Visible crimson Angel: red team outline and red dust trail. This is a
# visibility aid independent of shader support, not a dynamic light source.
put("winter/angel_visibility",[
    "team add glade_angel_red",
    "team modify glade_angel_red color red",
    "team join glade_angel_red @e[tag=glade_angel]",
    "effect give @e[tag=glade_angel] glowing 3 0 true"
])
put("winter/angel_spawn",get("winter/angel_spawn").strip()+"\n"+call("winter/angel_visibility"))
put("winter/angel_tick",get("winter/angel_tick").strip()+"\nexecute as @e[tag=glade_angel] at @s run particle minecraft:dust{color:[1.0,0.03,0.03],scale:1.2} ~ ~1 ~ .65 .8 .65 .02 3 normal @a\n effect give @e[tag=glade_angel] glowing 3 0 true".replace("\n ","\n"))
# Prevent natural vanilla mob generation and remove unwanted hostile mobs
# inside the event world without touching custom mobs, players or projectiles.
put("winter/vanilla_guard",["gamerule minecraft:spawn_mobs false"]+[f"kill @e[type=minecraft:{kind},x=-16,y=-64,z=-16,dx=255,dy=384,dz=255]" for kind in ["zombie","skeleton","creeper","spider","cave_spider","drowned","husk","stray","phantom","enderman","witch","slime","zombie_villager","pillager","breeze","bogged"]])
put("build/v21_finish_inner",get("build/v21_finish_inner").strip()+"\n"+call("winter/vanilla_guard"))
put("winter/tick",get("winter/tick").strip()+"\nexecute if score #ready glade matches 1 run function glade:winter/vanilla_guard")


# v2.5 stage 2: expand the existing map with a connected 45-block outer ring.
# Retain all original coordinates so existing relays and districts remain intact.
# The 301x301 playable footprint is -45..255; the final exit moves east.
lo=-45; hi=255
ringcells={(a,b) for a in range(-7,42) for b in range(-7,42) if not (0<=a<35 and 0<=b<35)}
rr=random.Random(2505)
ringedges=set();visited={min(ringcells)};stack=[min(ringcells)]
while stack:
    a=stack[-1];opts=[b for b in [(a[0]-1,a[1]),(a[0]+1,a[1]),(a[0],a[1]-1),(a[0],a[1]+1)] if b in ringcells-visited]
    if not opts:stack.pop();continue
    b=rr.choice(opts);visited.add(b);stack.append(b);ringedges.add(edge(a,b))
assert visited==ringcells
# Large perimeter corridors with multiple permanent connections to the old maze.
ring=[]
for a,b in sorted(ringcells):
    x,z=a*6,b*6
    ring += [fill(x+1,z+1,x+5,z+5,-79,-62,"stone"),fill(x+1,z+1,x+5,z+5,-61,-61,["stone_bricks","mossy_stone_bricks","polished_blackstone_bricks","packed_ice"][(a//8+b//8)%4]),fill(x+1,z+1,x+5,z+5,-60,-44,"air"),setb(x+3,-59,z+3,"light[level=14]")]
    for n in [(a-1,b),(a+1,b),(a,b-1),(a,b+1)]:
        if n in ringcells and (a,b)>n:continue
        if 0<=n[0]<35 and 0<=n[1]<35:continue
        w=wall(edge((a,b),n))
        if edge((a,b),n) in ringedges:
            u,v,U,V=arch(w);ring.append(fill(u,v,U,V,-60,-56,"air"))
            ring.append(fill(w[0],w[1],w[2],w[3],-55,-49,"stone_bricks"))
        else:ring.append(fill(w[0],w[1],w[2],w[3],-60,-49,"stone_bricks"))
# Fill and grade the three-block perimeter beyond the last grid cells.
for side in range(4):
    for d in range(1,4):
        if side==0:x,z,X,Z=lo,-42-d,hi,-42-d
        elif side==1:x,z,X,Z=lo,252+d,hi,252+d
        elif side==2:x,z,X,Z=-42-d,-42,-42-d,252
        else:x,z,X,Z=252+d,-42,252+d,252
        ring += [fill(x,z,X,Z,-79,-62-d,"stone"),fill(x,z,X,Z,-61-d,-61-d,"snow_block")]
for k in [5,12,22,30]:
    for a,b in [((-1,k),(0,k)),((34,k),(35,k)),((k,-1),(k,0)),((k,34),(k,35))]:
        u,v,U,V=arch(wall(edge(a,b)));ring.append(fill(u,v,U,V,-60,-56,"air"))
# Replace the old escape with an outer-ring route and gate.
ring += [fill(210,103,210,107,-60,-57,"air"),fill(252,103,252,107,-60,-57,"crying_obsidian"),fill(253,103,259,107,-79,-62,"stone"),fill(253,103,259,107,-61,-61,"snow_block")]
# Ensure the east exit has a permanent connection into the ring.
ring += [fill(246,103,251,107,-60,-56,"air")]
# All ring construction runs in chunk-local groups with temporary force-loading.
# Release each group immediately; never exceed the vanilla 256-chunk cap.
# Use synchronous commands for the existing core and scheduled ring batches.
groups=collections.defaultdict(list)
for command in ring:
    nums=command.split()
    x,z=int(nums[1]),int(nums[3])
    groups[(x//16,z//16)].append(command)
batches=list(sorted(groups.items()))
for i,((cx,cz),cmds) in enumerate(batches):
    # Commands can touch adjacent chunks; load the bounding chunk neighborhood.
    x,z=cx*16,cz*16
    chunks=f"{x-16} {z-16} {x+31} {z+31}"
    put(f"build/ring_{i}",[f"forceload add {chunks}",*cmds,f"forceload remove {chunks}"]+([f"schedule function glade:build/ring_{i+1} 1t replace"] if i+1<len(batches) else [call("build/ring_finish")]))
# Keep the old core force-loaded only during construction. Runtime uses loaded
# player chunks and force-loads the objective/central village chunks explicitly.
put("build/ring_finish",["forceload remove all","forceload add 80 80 131 131"]+[f"forceload add {center(c)[0]} {center(c)[1]}" for c in relays]+[f"forceload add {ax} {az} {bx} {bz}","scoreboard players set #ready glade 1","scoreboard players set #build glade 0","tellraw @a "+msg("THE GLADE expanded maze is ready.","green")])
t=get("build/v21_finish_inner").replace("scoreboard players set #ready glade 1","scoreboard players set #ready glade 0").replace("scoreboard players set #build glade 0","scoreboard players set #build glade 1")
put("build/v21_finish_inner",t.strip()+"\nforceload remove all\nschedule function glade:build/ring_0 1t replace")
put("round/tick",re.sub(r"x=0,y=-(?:63|74),z=0,dx=218,dy=\d+,dz=210","x=-45,y=-75,z=-45,dx=304,dy=65,dz=300",get("round/tick")).replace("x=212,y=-61,z=103,dx=5,dy=5,dz=4","x=253,y=-61,z=103,dx=5,dy=5,dz=4").strip())
put("round/unlock",get("round/unlock").replace("fill 210 -60 103 210 -57 107 air","fill 252 -60 103 252 -57 107 air").replace("X210 Z105","X252 Z105").strip())
# Expand the existing village's recreational capacity without destroying homes:
# build an elevated 23x23 festive recreation deck accessible by staircases.
party=[]
party += [fill(94,94,116,116,-51,-51,"spruce_planks"),fill(95,95,115,115,-51,-51,"snow_block")]
# Fenced snowball arena, ice rink, festive tree and small parkour circuit.
party += [fill(96,96,104,104,-51,-51,"snow_block"),fill(106,96,114,104,-51,-51,"packed_ice")]
for x,z,X,Z in [(94,94,116,94),(94,116,116,116),(94,95,94,115),(116,95,116,115)]:
    party.append(fill(x,z,X,Z,-50,-50,"spruce_fence"))
for x,z in [(95,95),(115,95),(95,115),(115,115),(105,105)]:
    party += [setb(x,-51,z,"ochre_froglight"),setb(x,-49,z,"light[level=15]")]
for y in range(-50,-43):
    r=max(0,3-(y+50)//2)
    party += [fill(110-r,110-r,110+r,110+r,y,y,"spruce_leaves[persistent=true]")]
party += [setb(110,-43,110,"gold_block"),setb(108,-50,108,"red_wool"),setb(112,-50,108,"green_wool")]
for i in range(9):
    party += [fill(94+i,106,94+i,108,-60,-60+i,"spruce_planks"),setb(94+i,-59+i,107,"spruce_stairs[facing=west]")]
party += [fill(94,106,94,108,-50,-50,"air")]
for i,(x,z) in enumerate([(97,110),(100,112),(103,110),(105,113)]):
    party += [setb(x,-50+i%2,z,"red_wool"),setb(x,-48+i%2,z,"light[level=15]")]
for z in [109,112,115]:
    party += [setb(114,-50,z,"target"),setb(113,-50,z,"light[level=15]")]
party += [setb(96,-50,96,'barrel{Items:[{Slot:0b,id:"minecraft:snowball",count:16},{Slot:1b,id:"minecraft:snowball",count:16}]}'),setb(114,-50,114,'barrel{Items:[{Slot:0b,id:"minecraft:bow",count:1},{Slot:1b,id:"minecraft:arrow",count:64}]}')]
put("winter/party_build",party)
put("build/v21_finish_inner",get("build/v21_finish_inner").replace("forceload remove all\nschedule function glade:build/ring_0",call("winter/party_build")+"\nforceload remove all\nschedule function glade:build/ring_0").strip())
# Remove party supplies and projectiles at the start of the horror reveal.
put("winter/trigger",get("winter/trigger").strip()+"\nclear @a minecraft:snowball\nclear @a minecraft:bow\nclear @a minecraft:arrow\nkill @e[type=minecraft:snowball]\nkill @e[type=minecraft:arrow]")
# Correct the earlier deep-water guard's exact final source variant.
put("round/tick",get("round/tick").replace("x=0,y=-63,z=0,dx=218,dy=44,dz=210","x=-45,y=-75,z=-45,dx=304,dy=65,dz=300").strip())


# v2.5 stage 3: party activities and original lore. Use short arrangements of
# public-domain melodies, played as positional-independent note block chimes.
songs=[
("Jingle Bells",[4,4,4,None,4,4,4,None,4,7,0,2,4,None,None,None,5,5,5,5,5,4,4,4,4,2,2,4,2,7,None,None]),
("Deck the Halls",[7,5,4,2,0,2,4,0,2,4,5,2,4,2,0,None,7,5,4,2,0,2,4,0,2,4,5,2,4,2,0,None]),
("Silent Night",[7,9,7,4,None,None,7,9,7,4,None,None,14,14,11,None,12,12,7,None,None,None,9,9,12,11,9,7,9,7,4,None]),
("We Wish You a Merry Christmas",[7,12,12,14,12,11,9,9,9,14,14,16,14,12,11,7,7,16,16,17,16,14,12,9,7,7,9,14,11,12,None,None]),
("God Rest Ye Merry Gentlemen",[0,0,7,7,5,3,2,0,10,0,2,3,5,7,None,None,0,0,7,7,5,3,2,0,10,0,2,3,5,7,None,None]),
("Carol of the Bells",[3,2,3,0,3,2,3,0,3,2,3,0,3,2,3,0,7,5,7,3,7,5,7,3,7,5,7,3,7,5,7,3])
]
# Notes span at most 17 semitones, within the vanilla two-octave pitch range.
fest=["scoreboard players add #festive_clock glade 1"]
for i,(name,notes) in enumerate(songs):
    cmds=[]
    for k,n in enumerate(notes):
        if n is None:continue
        pitch=2**((n-8)/12)
        cmds.append(f"execute if score #festive_clock glade matches {1+k*9} run "+sound("block.note_block.chime","@a",.65,round(pitch,4)))
        if k%4==0:cmds.append(f"execute if score #festive_clock glade matches {1+k*9} run "+sound("block.note_block.harp","@a",.3,round(pitch/1.2599,4)))
    put(f"winter/song_{i}",cmds)
    fest.append(f"execute if score #festive_song glade matches {i} run function glade:winter/song_{i}")
fest += ["execute if score #festive_clock glade matches 340.. run scoreboard players add #festive_song glade 1","execute if score #festive_clock glade matches 340.. run scoreboard players set #festive_clock glade 0","execute if score #festive_song glade matches 6.. run scoreboard players set #festive_song glade 0","particle minecraft:snowflake 105 -53 105 23 5 23 .015 18 normal @a"]
for x,z in houses:fest.append(f"execute if score #festive_clock glade matches 1 run particle minecraft:campfire_cosy_smoke {x+1} -49 {z+1} .1 .25 .1 .01 2 normal @a")
put("winter/festive_tick",fest)
put("winter/arm",get("winter/arm").strip()+"\nscoreboard players set #festive_song glade 0\nscoreboard objectives add glade_snow dummy\nscoreboard objectives add glade_archery dummy\nscoreboard players set @a glade_snow 0\nscoreboard players set @a glade_archery 0")
# Snowball minigame: detect projectile contact before vanilla removes it.
# Exclude its thrower via the projectile's owner relation. Use player-only
# selectors, so the six native monsters and other entities are unaffected.
# Native vanilla snowball damage remains zero against players.
party_area="x=96,y=-50,z=96,dx=8,dy=3,dz=8"
put("party/snow_hit",[
    "tag @a remove glade_thrower",
    "execute on origin run tag @s add glade_thrower",
    "execute at @s if entity @a[tag=!glade_thrower,tag=glade_party, distance=..1.15,limit=1] run function glade:party/snow_eliminate".replace(", distance",",distance"),
    "tag @a remove glade_thrower"
])
put("party/snow_eliminate",[
    "execute on origin run scoreboard players add @s glade_snow 1",
    "execute at @s as @a[tag=!glade_thrower,tag=glade_party,distance=..1.15,limit=1,sort=nearest] run function glade:party/snow_out",
    "kill @s"
])
put("party/snow_out",[
    "title @s title "+msg("SNOWED OUT!","aqua"),
    "tp @s 95.5 -50 105.5",
    "effect give @s regeneration 2 4 true",
    "clear @s minecraft:snowball",
    sound("block.note_block.pling","@s",.8,1.2)
])
put("party/tick",[
    f"tag @a[{party_area}] add glade_party",
    f"execute as @a[tag=glade_party] unless entity @s[{party_area}] run tag @s remove glade_party",
    f"execute as @a[tag=glade_party] unless items entity @s inventory.* minecraft:snowball unless items entity @s hotbar.* minecraft:snowball run give @s minecraft:snowball 16",
    f"execute as @e[type=minecraft:snowball,{party_area}] at @s run function glade:party/snow_hit",
    "execute as @a[tag=glade_party] run title @s actionbar "+json.dumps({"text":"Snowball eliminations: ","color":"aqua","extra":[{"score":{"name":"@s","objective":"glade_snow"}}]}),
    "execute as @a[x=105,y=-49,z=113,dx=0,dy=1,dz=0,tag=!glade_parkour_done] run title @s title "+msg("PARKOUR COMPLETE!","green"),
    "tag @a[x=105,y=-49,z=113,dx=0,dy=1,dz=0] add glade_parkour_done",
    "execute as @e[type=minecraft:arrow,x=105,y=-50,z=108,dx=10,dy=4,dz=8] at @s if block 114 -50 109 minecraft:target[power=1] run function glade:party/arrow_score"
])
put("party/arrow_score",["execute on origin run scoreboard players add @s glade_archery 1","kill @s"])
put("winter/tick",get("winter/tick").strip()+"\nexecute if score #winter glade matches 1 run function glade:party/tick")
put("winter/trigger",get("winter/trigger").strip()+"\ntag @a remove glade_party\ntag @a remove glade_parkour_done\nstopsound @a master minecraft:block.note_block.chime\nstopsound @a master minecraft:block.note_block.harp")
# Eight written books use modern item components and raw text pages. Books
# are stored in illuminated barrels, with a lectern above as a visual cue.
lore=[
("The Night Before","The village keeps its old bell silent after sunset. The children say the snow remembers every name. Tonight we prepared a feast, but the watchman heard a second bell answering from beyond the walls.","If the bell wakes the maze, follow the distant chimes. Four relays and the drowned passage stand between us and dawn."),
("The Blacksmith's Warning","The forge burns though no wood remains. Something drags iron chains along the corridors, and the bells on its horns never stop ringing.","Every twenty seconds an unfinished relay sings. Follow the sound, but beware the creatures between you and it."),
("Beneath the Frozen Lake","We lowered a lantern into the drowned temple. It vanished before touching the bottom. Something rose toward its light.","Follow each floating stone in order. Never linger for five seconds. If you fall, swim to a ladder. The four marked stones unlock the temple."),
("The Watchman's Journal","The hollow man walks slowly, but his footsteps shake the stones. The winged thing burns red against the sky. I heard them before I saw them.","Listen for each creature's approach. Sound may save you before the darkness takes you."),
("Letters to the Missing","We found four sheltered rooms where the curse could not reach us. Their lamps burned warmly, but every moment inside dimmed their flames.","Each refuge gives two minutes of shared occupied time. Leave it empty to preserve the remaining time. Once extinguished, it will never protect you again."),
("The Forgotten Prayer","The four keepers demanded four different offerings: patience, order, courage and ascent. No single key could appease them all.","Hold the first relay. Step on the second's gold pads in sequence. Defeat the third's guardian. Climb the fourth."),
("The Children's List","The list of gifts has become a list of names. Krampus came not for the wicked, but for everyone who remained after midnight.","Do not mistake the chains for the sound of a relay. Seek food and equipment in illuminated dead-end caches."),
("The Last Christmas","We rang the bell to call the morning. Instead, the world closed around us. Only the eastern gate remained, sealed by the four keepers and the drowned temple.","Complete all four relays and the aquatic trial. When the eastern gate opens, run. The maze will send its hunters after you.")
]
lorebuild=[]
locations=[(114,82)]+[(bounds(r)[0]+3,bounds(r)[1]+3) for r in [themes[3],themes[0],v24_regions[0],themes[2],v24_regions[1],themes[1],v24_regions[2]]]
for (title,page1,page2),(x,z) in zip(lore,locations):
    book={"title":{"raw":title},"author":"The Winter Watch","pages":[{"raw":page1},{"raw":page2}]}
    # SNBT is JSON-compatible for these component compound fields.
    comp=json.dumps(book,ensure_ascii=False,separators=(",",":"))
    lorebuild += [setb(x,-60,z,'barrel{Items:[{Slot:0b,id:"minecraft:written_book",count:1,components:{"minecraft:written_book_content":'+comp+'}}]}'),setb(x,-59,z,"lantern"),setb(x,-61,z,"ochre_froglight")]
put("winter/lore_build",lorebuild)
put("build/v21_finish_inner",get("build/v21_finish_inner").replace(call("winter/party_build"),call("winter/lore_build")+"\n"+call("winter/party_build")).strip())


# v2.5.1: keep the village skyline open; snowball games happen at street level.
put("winter/party_build",[
    # Small flush ice rink in the plaza, away from the central bell.
    fill(97,96,103,100,-61,-61,"packed_ice"),
    setb(97,-61,96,"sea_lantern"),setb(103,-61,100,"sea_lantern"),
    setb(96,-60,96,'barrel{Items:[{Slot:0b,id:"minecraft:snowball",count:16}]}'),
    setb(96,-59,96,"lantern")
])
# All village streets and cottages are eligible for the pre-bell snowball game.
# Keep the entire existing village intact, and return eliminated players
# to the central plaza with a fresh supply of snowballs.
oldarea="x=96,y=-50,z=96,dx=8,dy=3,dz=8"
newarea="x=79,y=-61,z=79,dx=52,dy=25,dz=52"
t=get("party/tick").replace(oldarea,newarea)
t="\n".join(l for l in t.splitlines() if "glade_parkour_done" not in l and "party/arrow_score" not in l)
put("party/tick",t)
put("party/snow_out",get("party/snow_out").replace("95.5 -50 105.5","105.5 -60 102.5").strip())
# Keep the normal decorated village plaza and bell fully unobstructed.


# v2.6 stage 1: authoritative escape gate, objective HUD and relay sky beams.
# Keep the actual exit loaded throughout the round, including when all players
# are still in distant districts. Use a single coordinate source for gate/win.
exitx,exitz=252,105
exitbuild=[
    fill(exitx,exitz-2,exitx,exitz+2,-60,-57,"crying_obsidian"),
    fill(exitx-2,exitz-4,exitx-2,exitz-3,-60,-52,"polished_blackstone_bricks"),
    fill(exitx-2,exitz+3,exitx-2,exitz+4,-60,-52,"polished_blackstone_bricks"),
    fill(exitx-2,exitz-4,exitx-2,exitz+4,-52,-52,"chiseled_polished_blackstone"),
    setb(exitx-2,-53,exitz-3,"shroomlight"),setb(exitx-2,-53,exitz+3,"shroomlight"),
    fill(exitx-2,exitz-5,exitx,exitz-3,-61,-61,"red_nether_bricks"),
    fill(exitx-2,exitz+3,exitx,exitz+5,-61,-61,"red_nether_bricks"),
    fill(exitx-3,exitz-5,exitx-1,exitz-3,-49,-49,"iron_block"),
    setb(exitx-2,-48,exitz-4,"air"),setb(exitx-2,-47,exitz-4,"red_stained_glass")
]
put("round/exit_install",exitbuild)
put("build/ring_finish",get("build/ring_finish").replace("scoreboard players set #ready glade 1",f"forceload add {exitx-16} {exitz-8} {exitx+8} {exitz+8}\n"+call("round/exit_install")+"\nscoreboard players set #ready glade 1").strip())
# Relay beams sit above each objective, independent of the mission furniture.
# One-layer mineral bases activate vanilla beacons. Discovery turns them on;
# completion changes the stained glass to white. No beam before discovery.
relay_names=["Endurance","Sequence","Guardian","Ascension"]
relay_colors=["blue","lime","purple","yellow"]
relay_build=[];relay_reset=[]
beacon_tick=["scoreboard players add #relay_ping glade 1"]
for i,c in enumerate(relays):
    x,z=center(c);u,v=x+1,z+1
    relay_build += [fill(u-1,v-1,u+1,v+1,-49,-49,"iron_block"),setb(u,-48,v,"air"),setb(u,-47,v,relay_colors[i]+"_stained_glass")]
    # Floating support is a compact, deliberately visible relay lantern tower.
    relay_build += [fill(u,v,u,v,-60,-50,"polished_blackstone_bricks")]
    relay_reset += [setb(u,-48,v,"air"),setb(u,-47,v,relay_colors[i]+"_stained_glass"),f"scoreboard players set #discovered{i} glade 0"]
    put(f"relay/discover_{i}",[f"scoreboard players set #discovered{i} glade 1",setb(u,-48,v,"beacon"),"tellraw @a[tag=glade_runner] "+msg("Relay of "+relay_names[i]+" discovered. Look for its sky beam.","gold")])
    put(f"relay/begin_{i}",f"execute if score #discovered{i} glade matches 0 run function glade:relay/discover_{i}\n"+get(f"relay/begin_{i}").strip())
    put(f"relay/{i}",get(f"relay/{i}").strip()+"\n"+setb(u,-48,v,"beacon")+"\n"+setb(u,-47,v,"white_stained_glass")+f"\nscoreboard players set #discovered{i} glade 1")
    patterns=[[(0,"block.bell.use",.65)],[(0,"block.amethyst_block.chime",.9),(8,"block.amethyst_block.chime",1.35)],[(0,"block.note_block.bass",.55),(4,"block.note_block.didgeridoo",.55)],[(0,"block.note_block.bell",1.35),(5,"block.note_block.bell",1.6),(10,"block.note_block.bell",1.9)]][i]
    for offset,snd,pitch in patterns:
        beacon_tick.append(f"execute if score #relay_ping glade matches {1+i*18+offset} if score #relay{i} glade matches 0 positioned {x} -58 {z} run playsound minecraft:{snd} master @a[tag=glade_runner,distance=..96] ~ ~ ~ 6 {pitch} 0")
    beacon_tick.append(f"execute if score #relay{i} glade matches 0 positioned {x} -58 {z} if entity @a[tag=glade_runner,distance=..20] run particle minecraft:end_rod ~ ~ ~ .3 .7 .3 .01 1 normal @a[tag=glade_runner,distance=..20]")
beacon_tick += ["execute if score #relay_ping glade matches 80.. run scoreboard players set #relay_ping glade 0"]
put("relay/beacons",beacon_tick)
put("relay/beam_install",relay_build)
put("relay/beam_reset",relay_reset)
put("build/v21_finish_inner",get("build/v21_finish_inner").replace("forceload remove all\nschedule function glade:build/ring_0",call("relay/beam_install")+"\nforceload remove all\nschedule function glade:build/ring_0").strip())
put("round/init",get("round/init").strip()+"\n"+call("relay/beam_reset")+"\n"+call("round/exit_install")+"\nscoreboard players set #escape glade 0")
# Escape status is derived from BOTH the four relay missions and aquatic trial.
# Once unlocked, maintain the actual gate, not the original core boundary.
put("round/unlock",[
    "execute unless score #keys glade matches 4 run return fail",
    "execute unless score #trial glade matches 4 run return fail",
    "execute if score #escape glade matches 1 run return 0",
    fill(exitx,exitz-2,exitx,exitz+2,-60,-57,"air"),
    setb(exitx-2,-48,exitz-4,"beacon"),
    "tellraw @a[tag=glade_runner] "+msg("EXIT OPEN! East gate: X 252, Y -44, Z 105. Follow the RED beam.","green"),
    'give @a[tag=glade_runner] minecraft:compass[minecraft:lodestone_tracker={target:{dimension:"minecraft:overworld",pos:[252,-44,105]},tracked:false}] 1',
    call("round/escape")
])
# Absolute coordinates embedded in item NBT are already final-world Y.
# Retry the gate opening if requirements were completed by any route.
rt=get("round/tick").splitlines()
rt=[l for l in rt if "function glade:round/win" not in l]
rt += [
    "execute if score #keys glade matches 4 if score #trial glade matches 4 if score #escape glade matches 0 run function glade:round/unlock",
    f"execute if score #escape glade matches 1 if entity @a[tag=glade_runner,x={exitx+1},y=-61,z={exitz-2},dx=6,dy=5,dz=4] run function glade:round/win",
    f"execute if score #escape glade matches 1 if score #relay_ping glade matches 1 positioned {exitx} -58 {exitz} run playsound minecraft:block.bell.resonate master @a[tag=glade_runner,distance=..112] ~ ~ ~ 7 .7 0",
    call("round/objectives")
]
put("round/tick",rt)
# A compact sidebar shows the objective state without blocking the view.
hud=["scoreboard objectives add glade_objectives dummy "+msg("THE FINAL HUNT","dark_red"),"scoreboard objectives setdisplay sidebar glade_objectives"]
for i,name in enumerate(relay_names):
    hud += [f'scoreboard players set "○ {name}" glade_objectives {6-i}',f'execute if score #relay{i} glade matches 1 run scoreboard players reset "○ {name}" glade_objectives',f'execute if score #relay{i} glade matches 1 run scoreboard players set "✓ {name}" glade_objectives {6-i}',f'execute unless score #relay{i} glade matches 1 run scoreboard players reset "✓ {name}" glade_objectives']
hud += ['scoreboard players set "○ Drowned Temple" glade_objectives 2','execute if score #trial glade matches 4 run scoreboard players reset "○ Drowned Temple" glade_objectives','execute if score #trial glade matches 4 run scoreboard players set "✓ Drowned Temple" glade_objectives 2','execute unless score #trial glade matches 4 run scoreboard players reset "✓ Drowned Temple" glade_objectives','scoreboard players set "Exit sealed" glade_objectives 1','execute if score #escape glade matches 1 run scoreboard players reset "Exit sealed" glade_objectives','execute if score #escape glade matches 1 run scoreboard players set "Exit OPEN" glade_objectives 1','execute unless score #escape glade matches 1 run scoreboard players reset "Exit OPEN" glade_objectives']
# Objective creation and display only once at round start, not every tick.
put("round/init",get("round/init").strip()+"\n"+hud[0]+"\n"+hud[1])
put("round/objectives",hud[2:])
for n in ["round/win","stop","winter/arm"]:
    put(n,get(n).strip()+"\nscoreboard objectives setdisplay sidebar")


# v2.6 stage 2: replace the rooflike grid with open-air traversal districts.
# Build in bounded strips; retain a continuous inner perimeter promenade
# and multiple connections into the original maze.
ring=[]
# Four sides are each 42 blocks deep; keep core walls and original entrances.
strips=[(-42,-42,252,-1),(-42,211,252,252),(-42,0,-1,210),(211,0,252,210)]
for x,z,X,Z in strips:
    for u in range(x,X+1,8):
        for v in range(z,Z+1,8):
            U,V=min(u+7,X),min(v+7,Z)
            ring += [fill(u,v,U,V,-79,-62,"stone"),fill(u,v,U,V,-61,-61,"deepslate_tiles"),fill(u,v,U,V,-60,-44,"air")]
# Outer enclosure, with a single gated exit. No overhead lintel grid.
for x,z,X,Z in [(-42,-42,252,-42),(-42,252,252,252),(-42,-41,-42,251),(252,-41,252,251)]:
    for u in range(x,X+1,8):
        for v in range(z,Z+1,8):
            ring.append(fill(u,v,min(u+7,X),min(v+7,Z),-60,-49,"stone_bricks"))
# Create a series of twelve substantial set pieces around the perimeter.
# Each occupies a 24x24 footprint with a protected bypass along the core.
sites=[
("Frozen Ravine",20,-23,"ice"),("Ruined Observatory",85,-23,"temple"),("The Chasm",150,-23,"chasm"),
("Abandoned Chapel",230,18,"temple"),("The Burning Crossing",230,73,"lava"),("Bone Field",230,140,"bone"),("Corrupted Christmas",230,190,"sculk"),
("Collapsed Bridge",180,230,"chasm"),("Frozen Waterfall",105,230,"ice"),("Ashen Altar",30,230,"lava"),
("Forgotten Camp",-23,155,"camp"),("Graveyard",-23,50,"bone")]
for i,(name,x,z,kind) in enumerate(sites):
    a,b,A,B=x-11,z-11,x+11,z+11
    floor={"ice":"packed_ice","temple":"cut_sandstone","chasm":"polished_deepslate","lava":"polished_blackstone_bricks","bone":"soul_soil","sculk":"deepslate_tiles","camp":"mossy_cobblestone"}[kind]
    for u in range(a,A+1,6):
        for v in range(b,B+1,6):
            ring.append(fill(u,v,min(u+5,A),min(v+5,B),-61,-61,floor))
    if kind in ("chasm","lava","ice"):
        # A deep longitudinal fissure with a broken bridge: a three-block
        # horizontal jump, clearly marked edges, plus a wider bypass.
        for u in range(x-4,x+5):
            for v in range(z-9,z+10,5):
                ring.append(fill(u,v,u,min(v+4,z+9),-78,-61,"air"))
                ring.append(fill(u,v,u,min(v+4,z+9),-79,-79,"lava" if kind=="lava" else "pointed_dripstone[vertical_direction=up]"))
        for u in [x-4,x-3,x+1,x+2,x+5]:
            ring.append(fill(u,z-1,u,z+1,-61,-61,"packed_ice" if kind=="ice" else "cracked_stone_bricks"))
        for u in [x-5,x+5]:
            ring += [setb(u,-61,z,"ochre_froglight"),setb(u,-60,z+2,"lantern")]
        # Low side rails signal the drop without obstructing jumping.
        for v in [z-2,z+2]:
            ring += [setb(x-5,-60,v,"polished_blackstone_brick_wall"),setb(x+5,-60,v,"polished_blackstone_brick_wall")]
    else:
        for u,v in [(a+3,b+3),(A-3,b+3),(a+3,B-3),(A-3,B-3)]:
            material={"temple":"cut_sandstone","bone":"bone_block","sculk":"sculk","camp":"spruce_log"}[kind]
            ring += [fill(u,v,u,v,-60,-54,material),setb(u,-53,v,"soul_lantern"),setb(u+1,-61,v+1,"ochre_froglight")]
        if kind=="bone":
            ring += [fill(x-3,z,x+3,z,-60,-60,"bone_block"),fill(x-2,z,x+2,z,-59,-56,"bone_block"),setb(x-1,-57,z,"black_concrete"),setb(x+1,-57,z,"black_concrete"),setb(x,-59,z,"black_concrete")]
            for u in [x-7,x+7]:
                for v in [z-5,z,z+5]:
                    ring += [setb(u,-60,v,"cobbled_deepslate_wall"),setb(u,-61,v+1,"coarse_dirt"),setb(u,-60,v+1,"skeleton_skull")]
        elif kind=="temple":
            ring += [fill(x-3,z-3,x+3,z+3,-60,-60,"smooth_sandstone"),fill(x-2,z-2,x+2,z+2,-59,-59,"cut_sandstone"),setb(x,-58,z,"chiseled_sandstone")]
        elif kind=="sculk":
            for u in range(x-7,x+8,3):
                ring += [setb(u,-61,z,"sculk"),setb(u,-60,z,"sculk_catalyst"),setb(u,-60,z+2,"sculk_shrieker[can_summon=false]")]
            ring += [fill(x,z-4,x,z-4,-60,-54,"spruce_log"),fill(x-2,z-6,x+2,z-2,-56,-56,"spruce_leaves[persistent=true]"),setb(x,-53,z-4,"redstone_block")]
        elif kind=="camp":
            ring += [setb(x,-60,z,"campfire"),setb(x-2,-60,z,"spruce_stairs[facing=east]"),setb(x+2,-60,z,"spruce_stairs[facing=west]"),setb(x,-60,z+3,"barrel")]
    # Supply caches and lantern markers at the edge, never in the gap.
    ring += [setb(a+1,-60,b+1,'barrel{Items:[{Slot:0b,id:"minecraft:bread",count:6},{Slot:1b,id:"minecraft:arrow",count:8}]}'),setb(a+1,-59,b+1,"lantern")]
    for u in range(a+1,A,5):
        for v in [b+1,B-1]:
            ring.append(setb(u,-61,v,"ochre_froglight"))
    ring.append(setb(a+2,-60,b+1,"spruce_sign"+'{front_text:{messages:['+','.join(json.dumps(t) for t in ["",name[:15],name[15:],""]) +']}}'))
# Add continuous light markers along the inner promenade, avoiding the sites.
for k in range(-35,246,8):
    for x,z in [(k,-3),(k,213),(-3,k),(213,k)]:
        ring.append(setb(x,-61,z,"ochre_froglight"))
# Restore access from old maze at all former connections and open a
# well-lit walkway from the core to the eastern gate.
for k in [5,12,22,30]:
    for a,b in [((-1,k),(0,k)),((34,k),(35,k)),((k,-1),(k,0)),((k,34),(k,35))]:
        u,v,U,V=arch(wall(edge(a,b)))
        ring.append(fill(u,v,U,V,-60,-49,"air"))
ring += [fill(210,103,251,107,-60,-49,"air"),fill(210,103,251,107,-61,-61,"polished_blackstone_bricks"),fill(252,103,252,107,-60,-57,"crying_obsidian"),fill(253,103,259,107,-79,-62,"stone"),fill(253,103,259,107,-61,-61,"snow_block")]
for x in range(213,251,6):ring.append(setb(x,-61,105,"ochre_froglight"))
# Edge grading beyond perimeter.
for d in range(1,4):
    for x,z,X,Z in [(-45,-42-d,255,-42-d),(-45,252+d,255,252+d),(-42-d,-42,-42-d,252),(252+d,-42,252+d,252)]:
        for u in range(x,X+1,8):
            for v in range(z,Z+1,8):
                ring += [fill(u,v,min(u+7,X),min(v+7,Z),-79,-62-d,"stone"),fill(u,v,min(u+7,X),min(v+7,Z),-61-d,-61-d,"snow_block")]
# Execute in original order, with each command split at chunk boundaries.
# This prevents later base-floor commands from overwriting finished sites,
# and ensures no command writes into an unloaded neighboring chunk.
split=[]
for cmd in ring:
    q=cmd.split()
    if q[0]=="fill":
        x,y,z,X,Y,Z=map(int,q[1:7]);mat=" ".join(q[7:])
        for cx in range(x//16,X//16+1):
            for cz in range(z//16,Z//16+1):
                split.append((cx,cz,fill(max(x,cx*16),max(z,cz*16),min(X,cx*16+15),min(Z,cz*16+15),y,Y,mat)))
    else:
        x,y,z=map(int,q[1:4]);split.append((x//16,z//16,cmd))
groups=collections.defaultdict(list)
for cx,cz,cmd in split:groups[(cx,cz)].append(cmd)
batches=sorted(groups.items())
for i,((cx,cz),cmds) in enumerate(batches):
    x,z=cx*16,cz*16
    chunk_pos=f"{x} {z}"
    put(f"build/ring_{i}",[f"forceload add {chunk_pos}",*cmds,f"forceload remove {chunk_pos}"]+([f"schedule function glade:build/ring_{i+1} 1t replace"] if i+1<len(batches) else [call("build/ring_finish")]))
# Fatal falls in marked fissures only; normal aquatic recovery is unaffected.
fall=[]
for name,x,z,kind in sites:
    if kind in ("chasm","lava","ice"):
        fall.append(f"kill @a[tag=glade_runner,x={x-4},y=-79,z={z-9},dx=8,dy=5,dz=18]")
put("winter/ravine_tick",fall)
put("round/tick",get("round/tick").strip()+"\n"+call("winter/ravine_tick"))


# v2.6 stage 3: correct scoreboard fake-player names (single tokens),
# strengthen native movement, and vary localized approach audio.
hud_lines=get("round/objectives")
for name in relay_names+["Drowned Temple"]:
    hud_lines=hud_lines.replace('"○ '+name+'"',"○_"+name.replace(" ","_")).replace('"✓ '+name+'"',"✓_"+name.replace(" ","_"))
hud_lines=hud_lines.replace('"Exit sealed"',"Exit_sealed").replace('"Exit OPEN"',"Exit_OPEN")
put("round/objectives",hud_lines.strip())
p=java/"Glade.java";j=p.read_text()
# Increase all registered hunter movement and follow range, independent of
# the prior literal balancing passes.
def boost_stats(m):
    hp,spd,dmg,follow,kb=m.groups()
    return f"Hunter.stats({hp},{min(.42,float(spd)*1.25):.3f},{dmg},{max(36,int(float(follow)*1.3))},{kb})"
j,n=re.subn(r"Hunter\.stats\((\d+),\s*([\d.]+),\s*([\d.]+),\s*([\d.]+),\s*([\d.]+)\)",boost_stats,j)
assert n>=6,("Hunter attribute registrations",n)
p.write_text(j)
p=java/"Hunter.java";j=p.read_text()
j=j.replace("new MeleeAttackGoal(this,1.0,true)","new MeleeAttackGoal(this,1.15,true)")
j=j.replace("aquatic?.19:.28","aquatic?.26:.36").replace("aquatic?324:1600","aquatic?625:2500").replace("gladeAudioCooldown=45+random.nextInt(45);","gladeAudioCooldown=65+random.nextInt(100);")
# Occasional Stalker sprint during an active chase, not while wandering.
j=j.replace("  super.tick();","""  super.tick();
  if (level() instanceof ServerLevel chaseLevel && isAlive() && getType()==Glade.STALKER.get() && getTarget()!=null && tickCount%120==0)
   addEffect(new MobEffectInstance(MobEffects.SPEED,30,0,false,false,true));""",1)
p.write_text(j)
variants={
"hollow":[("entity.iron_golem.step",.8,.55),("entity.ravager.ambient",.65,.6),("entity.zombie.ambient",.65,.5)],
"stalker":[("entity.spider.step",.8,1.25),("entity.spider.ambient",.6,1.4),("entity.phantom.ambient",.65,1.3)],
"griever":[("entity.zombie.attack_iron_door",.65,.6),("entity.hoglin.ambient",.7,.65),("entity.ravager.step",.85,.8)],
"krampus":[("block.chain.step",.65,.55),("block.bell.use",.55,.55),("entity.warden.ambient",.7,.65),("entity.ravager.ambient",.65,.5)],
"lurker":[("entity.drowned.ambient_water",.75,.65),("entity.guardian.ambient",.65,.6),("entity.guardian.flop",.7,.7)],
"angel":[("entity.phantom.flap",.75,.65),("entity.ghast.ambient",.65,.8),("entity.phantom.ambient",.65,.55)]
}
for kind,opts in variants.items():
    lines=[f"execute store result score #audio_variant glade run random value 0..{len(opts)-1}"]
    for k,(snd,vol,pitch) in enumerate(opts):
        lines.append(f"execute if score #audio_variant glade matches {k} run playsound minecraft:{snd} hostile @a[distance=..28] ~ ~ ~ {vol} {pitch} 0")
    put(f"audio/{kind}/approach",lines)


# v2.6 integration: guarantee relay bases/sky paths and reset discovery
# even in a freshly generated world before the first round starts.
beam_install=get("relay/beam_install").splitlines()
for c in relays:
    x,z=center(c);u,v=x+1,z+1
    beam_install += [fill(u,v,u,v,-46,20,"air")]
put("relay/beam_install",beam_install)
put("build/ring_finish",get("build/ring_finish").replace(call("round/exit_install"),call("relay/beam_install")+"\n"+call("relay/beam_reset")+"\n"+call("round/exit_install")).strip())
# Keep relay platform chunks loaded even if a beacon base crosses a chunk
# boundary. Load the full escape corridor and pursuit spawn positions too.
rf=get("build/ring_finish")
for c in relays:
    x,z=center(c)
    rf=rf.replace(f"forceload add {x} {z}\n",f"forceload add {x-1} {z-1} {x+2} {z+2}\n")
rf=rf.replace("scoreboard players set #ready glade 1","forceload add 180 96 207 119\nscoreboard players set #ready glade 1")
put("build/ring_finish",rf.strip())
# Preserve the east exit path when perimeter grading runs after its build.
put("round/exit_install",get("round/exit_install").strip()+"\n"+fill(253,103,259,107,-61,-61,"snow_block"))
# Initialize discovery state at setup as well as round start; use the
# independent discovery flag rather than the challenge's retry state.
for i,c in enumerate(relays):
    x,z=center(c)
    put("relay/beacons",get("relay/beacons").strip()+f"\nexecute if score #relay{i} glade matches 0 if score #discovered{i} glade matches 0 positioned {x} -60 {z} if entity @a[tag=glade_runner,distance=..7] run function glade:relay/discover_{i}")


# v2.6.1: optional aquatic course, reliable physical contact and relay clearance.
put("round/unlock",[l for l in get("round/unlock").splitlines() if "unless score #trial" not in l])
put("round/tick",get("round/tick").replace("if score #keys glade matches 4 if score #trial glade matches 4","if score #keys glade matches 4").strip())
# Use position relative to the actual player's feet; no zero-volume selector.
# Only the four marked checkpoints are required, not every intervening tile.
old=[l for l in get("winter/trial_tick").splitlines() if "run function glade:winter/course_" not in l]
marked=sorted(marks)
for stage,i in enumerate(marked):
    x,z,y=course[i]
    old.append(f"execute if score #trial_lock glade matches 1 if score #course glade matches {stage} as @a[tag=glade_runner] at @s if block ~ ~-0.15 ~ {'emerald_block' if i==count-1 else 'gold_block'} positioned {x+.5} {y+1} {z+.5} if entity @s[distance=..1.15] run function glade:winter/course_{i}")
    put(f"winter/course_{i}",[f"scoreboard players set #course glade {stage+1}",f"scoreboard players set #trial glade {stage+1}","tellraw @a[tag=glade_runner] "+msg(f"Drowned Temple checkpoint {stage+1}/4","aqua")]+([call("winter/trial_open"),"kill @e[tag=glade_aquatic]"] if stage==3 else []))
put("winter/trial_tick",old)
# Five seconds of actual contact; test both platform blocks individually.
float_tick=[]
for i,(x,z,y) in enumerate(course):
    if i in marks:continue
    px,pz,py=course[i-1]
    u=x+(1 if px>x else -1 if px<x else 0);v=z+(1 if pz>z else -1 if pz<z else 0)
    sc=f"#float{i}";occ=f"#occupied{i}"
    float_tick.append(f"scoreboard players set {occ} glade 0")
    for a,b in set([(x,z),(u,v)]):
        float_tick.append(f"execute as @a[tag=glade_runner] at @s if block ~ ~-0.15 ~ dark_prismarine positioned {a+.5} {y+1} {b+.5} if entity @s[distance=..0.85] run scoreboard players set {occ} glade 1")
    float_tick += [f"execute if score {sc} glade matches 0..99 if score {occ} glade matches 1 run scoreboard players add {sc} glade 1",f"execute if score {sc} glade matches 1..99 if score {occ} glade matches 0 run scoreboard players set {sc} glade 0",f"execute if score {sc} glade matches 100 run function glade:winter/float_drop_{i}",f"execute if score {sc} glade matches 101.. run scoreboard players add {sc} glade 1",f"execute if score {sc} glade matches 180.. if score {occ} glade matches 0 run function glade:winter/float_reset_{i}"]
put("winter/float_tick",float_tick)
# Reapply marked blocks after widened platforms; never overwrite checkpoints.
put("winter/cistern",get("winter/cistern").strip()+"\n"+"\n".join(setb(course[i][0],course[i][2],course[i][1],"emerald_block" if i==count-1 else "gold_block") for i in marked))
# An accessible exit pad at the basin entrance cancels the optional trial.
# No death or reset of relay progress necessary.
put("winter/trial_lock",get("winter/trial_lock").replace("Follow the illuminated platforms in order. Every landing counts. Reach all four gold/emerald checkpoints.","Optional trial: reach the four marked checkpoints in order. Step on the redstone pad near the first landing to abandon.").strip())
# Allow voluntary retreat via the first landing after a short grace period,
# only when the player steps onto a separate marked pad beside it.
x,z,y=course[0]
abortx=x-2
put("winter/cistern",get("winter/cistern").strip()+"\n"+setb(abortx,y,z,"redstone_block")+"\n"+fill(abortx,z,abortx,z,y+1,y+2,"air"))
put("winter/trial_tick",get("winter/trial_tick").strip()+f"\nexecute if score #trial_lock glade matches 1 as @a[tag=glade_runner] at @s if block ~ ~-0.15 ~ redstone_block positioned {abortx+.5} {y+1} {z+.5} if entity @s[distance=..1.15] run function glade:winter/trial_abort")
# Keep overhead beacon base, but remove the obstructing support column
# from both Sequence pads and reserve player headroom.
clear=[]
x,z=center(relays[1])
for u,v in [(x-1,z-1),(x+1,z+1)]:
    clear += [setb(u,-61,v,"gold_block"),fill(u,v,u,v,-60,-57,"air")]
put("relay/clearance",clear)
put("build/ring_finish",get("build/ring_finish").replace(call("relay/beam_reset"),call("relay/clearance")+"\n"+call("relay/beam_reset")).strip())
# Lower only creature-specific audio, not relay signals.
for kind in variants:
    for phase,factor in [("approach",.65),("hurt",.8),("death",.85)]:
        n=f"audio/{kind}/{phase}"
        put(n,re.sub(r"(~ ~ ~ )([\d.]+)( [\d.]+ 0)",lambda m:m[1]+str(round(float(m[2])*factor,3))+m[3],get(n)).strip())
# Sidebar uses display names and blank number formatting, supported by modern Minecraft.
hud=['scoreboard objectives modify glade_objectives numberformat blank']
for i,name in enumerate(relay_names):
    k=f"relay_{i}"
    hud += [f"scoreboard players set {k} glade_objectives {5-i}",f"scoreboard players display name {k} glade_objectives "+msg("○ "+name,"gray"),f"execute if score #relay{i} glade matches 1 run scoreboard players display name {k} glade_objectives "+msg("✓ "+name,"green")]
hud += ["scoreboard players set exit_status glade_objectives 1","scoreboard players display name exit_status glade_objectives "+msg("EXIT SEALED","red"),"execute if score #escape glade matches 1 run scoreboard players display name exit_status glade_objectives "+msg("EXIT UNLOCKED","green")]
put("round/objectives",hud)


# v2.6.1 perimeter: irregular broken crosswalls outside each site footprint.
# Keep the inner promenade and outer bypass clear; no obstruction at exit.
# Append to existing chunk-local batches before their unload commands.
additions=[]
for side in range(4):
    for k in [0,45,110,167,208]:
        if side<2:
            x,z=k,(-36 if side==0 else 246)
            for a,b in [(0,8),(12,20)]:
                additions.append(fill(x,z+a*(1 if side==0 else -1),x,z+b*(1 if side==0 else -1),-60,-54,"mossy_stone_bricks") if side==0 else fill(x,z-b,x,z-a,-60,-54,"mossy_stone_bricks"))
        else:
            if 88<=k<=120:continue
            x,z=(-36 if side==2 else 246),k
            for a,b in [(0,8),(12,20)]:
                additions.append(fill(x+a,z,x+b,z,-60,-54,"cracked_stone_bricks") if side==2 else fill(x-b,z,x-a,z,-60,-54,"cracked_stone_bricks"))
# Reinforce the continuous external boundary after all terrain operations.
for x,z,X,Z in [(-42,-42,252,-42),(-42,252,252,252),(-42,-41,-42,251),(252,-41,252,102),(252,108,252,251)]:
    additions.append(fill(x,z,X,Z,-60,-49,"stone_bricks"))
# Reuse the existing chunk batches and keep their scheduling unchanged.
extra_by_chunk=collections.defaultdict(list)
for cmd in additions:
    q=cmd.split();x,y,z,X,Y,Z=map(int,q[1:7]);mat=" ".join(q[7:])
    for cx in range(x//16,X//16+1):
        for cz in range(z//16,Z//16+1):
            extra_by_chunk[(cx,cz)].append(fill(max(x,cx*16),max(z,cz*16),min(X,cx*16+15),min(Z,cz*16+15),y,Y,mat))
for i,((cx,cz),cmds) in enumerate(batches):
    n=f"build/ring_{i}"
    lines=get(n).splitlines()
    if (cx,cz) in extra_by_chunk:
        idx=next(k for k,l in enumerate(lines) if l.startswith("forceload remove "))
        lines[idx:idx]=extra_by_chunk.pop((cx,cz))
        put(n,lines)
assert not extra_by_chunk,extra_by_chunk.keys()


# v2.6.2 stage 1: connected perimeter maze on a coarse, irregular grid.
# Every cell is reachable. Large sites remain open chambers; only selected
# edges are closed, without enclosing or obstructing the existing set pieces.
rr62=random.Random(262)
# 7-block pitch, 6-block clear corridors, six rows around core.
rc={(a,b) for a in range(-6,36) for b in range(-6,36) if not (0<=a<30 and 0<=b<30)}
def adj62(c):
    a,b=c
    return [n for n in [(a-1,b),(a+1,b),(a,b-1),(a,b+1)] if n in rc]
seen62={min(rc)};stack62=[min(rc)];open62=set()
while stack62:
    c=stack62[-1];opts=sorted(n for n in adj62(c) if n not in seen62)
    if not opts:stack62.pop();continue
    n=rr62.choice(opts);seen62.add(n);stack62.append(n);open62.add(edge(c,n))
assert seen62==rc
all62={edge(c,n) for c in rc for n in adj62(c)}
extra62=sorted(all62-open62);rr62.shuffle(extra62)
open62.update(extra62[:len(extra62)//5])
pal62={
"ice":(["packed_ice","snow_block","polished_diorite","blue_ice"],["stone_bricks","packed_ice","polished_diorite","spruce_planks"]),
"temple":(["cut_sandstone","smooth_sandstone","terracotta","sandstone"],["sandstone","cut_sandstone","chiseled_sandstone","smooth_sandstone"]),
"chasm":(["polished_deepslate","cobbled_deepslate","tuff_bricks","gravel"],["deepslate_bricks","cracked_deepslate_bricks","tuff_bricks","polished_deepslate"]),
"lava":(["polished_blackstone_bricks","basalt","blackstone","cracked_polished_blackstone_bricks"],["blackstone","polished_blackstone_bricks","basalt","cracked_polished_blackstone_bricks"]),
"bone":(["soul_soil","cobbled_deepslate","coarse_dirt","polished_blackstone"],["deepslate_bricks","bone_block","polished_blackstone_bricks","cracked_deepslate_bricks"]),
"sculk":(["deepslate_tiles","sculk","warped_planks","polished_deepslate"],["deepslate_tiles","sculk","warped_planks","cracked_deepslate_tiles"]),
"camp":(["moss_block","rooted_dirt","mossy_cobblestone","coarse_dirt"],["mossy_stone_bricks","cobblestone","mossy_cobblestone","spruce_log"])}
# v2.6.6 environmental districts: additional anchors do not reserve chambers
# or modify the perimeter maze graph.
pal62.update({
"grove":(["rooted_dirt","moss_block","coarse_dirt","mossy_cobblestone","cherry_planks"],["mossy_stone_bricks","stripped_cherry_log","cherry_leaves[persistent=true]","mossy_cobblestone"]),
"crystal":(["calcite","polished_diorite","amethyst_block","smooth_basalt"],["smooth_basalt","calcite","amethyst_block","budding_amethyst"]),
"crimson":(["crimson_nylium","nether_bricks","crimson_planks","red_nether_bricks"],["blackstone","red_nether_bricks","crimson_hyphae","nether_wart_block"]),
"catacomb":(["smooth_sandstone","brown_terracotta","cut_sandstone","chiseled_sandstone"],["sandstone","bone_block","chiseled_sandstone","brown_terracotta"]),
"marsh":(["packed_mud","mud_bricks","moss_block","muddy_mangrove_roots"],["mud_bricks","mangrove_roots","stripped_mangrove_log","mossy_stone_bricks"]),
"foundry":(["tuff_bricks","waxed_exposed_cut_copper","polished_tuff","waxed_oxidized_cut_copper"],["tuff_bricks","waxed_oxidized_copper","waxed_cut_copper","chiseled_tuff_bricks"])})
district66=[("Forgotten Grove",-23,100,"grove"),("Crystal Caverns",52,-23,"crystal"),("Crimson Woods",195,-23,"crimson"),("Forgotten Catacombs",230,112,"catacomb"),("Rotting Marsh",145,230,"marsh"),("Abandoned Foundry",-23,205,"foundry")]
def biome62(x,z):return min(sites+district66,key=lambda p:(p[1]-x)**2+(p[2]-z)**2)[3]
rr66=random.Random(266)
lights66={"grove":"pearlescent_froglight","crystal":"sea_lantern","crimson":"shroomlight","catacomb":"ochre_froglight","marsh":"verdant_froglight","foundry":"waxed_copper_bulb[lit=true]","ice":"sea_lantern","temple":"ochre_froglight","chasm":"ochre_froglight","lava":"shroomlight","bone":"ochre_froglight","sculk":"sea_lantern","camp":"verdant_froglight"}
def site62(x,z,X,Z):
    return any(x<=u+12 and X>=u-12 and z<=v+12 and Z>=v-12 for _,u,v,_ in sites)
def escape62(x,z,X,Z):return X>=210 and z<=109 and Z>=101
# Discard v2.6.1 isolated crosswalls by clearing only the non-site perimeter
# volume before rebuilding. Site interiors, core and exit path stay untouched.
new62=[]
for a,b in sorted(rc):
    x,z=a*7,b*7;X,Z=x+6,z+6
    # Never touch the actual external boundary or the core.
    x,z=max(x,-41),max(z,-41);X,Z=min(X,251),min(Z,251)
    if x>X or z>Z or site62(x,z,X,Z) or escape62(x,z,X,Z):continue
    new62 += [fill(x,z,X,Z,-60,-44,"air")]
    floors,walls=pal62[biome62(x,z)]
    for u in range(x,X+1,2):
        for v in range(z,Z+1,2):
            new62.append(fill(u,v,min(u+1,X),min(v+1,Z),-61,-61,(lambda sampled: sampled if rr66.random()<.48 else floors[0])(rr62.choice(floors))))
    kind66=biome62(x,z)
    new62.append(setb((x+X)//2,-61,(z+Z)//2,lights66[kind66]))
    # A sparse eye-level light supplements the existing floor fixture.
    if (a+2*b)%3==0:
        new62.append(setb((x+X)//2,-59,(z+Z)//2,"light[level=13]"))
# Full-height connected walls with weathered cap, base trim and no overhead
# arches. Merge nearby cells into the existing environmental chambers.
for c,n in sorted(all62-open62):
    a,b=c;u,v=n
    if a!=u:x,z,X,Z=max(a,u)*7,b*7,max(a,u)*7,b*7+6
    else:x,z,X,Z=a*7,max(b,v)*7,a*7+6,max(b,v)*7
    if (0<=x<=210 and 0<=z<=210 and 0<=X<=210 and 0<=Z<=210) or site62(x,z,X,Z) or escape62(x,z,X,Z):continue
    # Avoid any continuous perimeter bypass by connecting crosswalls to
    # the existing core or exterior wall where the coarse grid meets it.
    floors,walls=pal62[biome62(x,z)]
    new62 += [fill(x,z,X,Z,-60,-49,walls[0]),fill(x,z,X,Z,-60,-59,walls[1]),fill(x,z,X,Z,-50,-49,walls[2])]
    for u in range(x,X+1,2):
        for v in range(z,Z+1,2):
            new62.append(setb(u,-55,v,rr62.choice(walls)))
# Seal old unnecessary continuous-open promenades with staggered baffles.
# Keep the established core entrances and the new graph reachable.
# Chunk-local insertion preserves the verified setup sequence.
extra62groups=collections.defaultdict(list)
for cmd in new62:
    q=cmd.split()
    if q[0]=="fill":
        x,y,z,X,Y,Z=map(int,q[1:7]);mat=" ".join(q[7:])
        for cx in range(x//16,X//16+1):
            for cz in range(z//16,Z//16+1):
                extra62groups[(cx,cz)].append(fill(max(x,cx*16),max(z,cz*16),min(X,cx*16+15),min(Z,cz*16+15),y,Y,mat))
    else:
        x,y,z=map(int,q[1:4]);extra62groups[(x//16,z//16)].append(cmd)
for i,((cx,cz),cmds) in enumerate(batches):
    n=f"build/ring_{i}";lines=get(n).splitlines()
    if (cx,cz) in extra62groups:
        k=next(k for k,l in enumerate(lines) if l.startswith("forceload remove "))
        lines[k:k]=extra62groups.pop((cx,cz));put(n,lines)
# Boundary-touching commands may land in an otherwise core-only chunk.
# Append bounded extra batches, rather than silently discarding them.
if extra62groups:
    last=len(batches)-1
    n=f"build/ring_{last}"
    lines=get(n).splitlines()
    lines[-1]=f"schedule function glade:build/ring_{last+1} 1t replace"
    put(n,lines)
    remaining=sorted(extra62groups.items())
    for j,((cx,cz),cmds) in enumerate(remaining,last+1):
        pos=f"{cx*16} {cz*16}"
        put(f"build/ring_{j}",[f"forceload add {pos}",*cmds,f"forceload remove {pos}",f"schedule function glade:build/ring_{j+1} 1t replace" if j<last+len(remaining) else call("build/ring_finish")])


# v2.6.2 stage 2: 30 small loot shelters at safe corridor interiors.
# Avoid reserved chambers, objectives, exit corridor and wall boundaries.
candidates62=[c for c in sorted(rc) if not site62(c[0]*7,c[1]*7,c[0]*7+6,c[1]*7+6) and not escape62(c[0]*7,c[1]*7,c[0]*7+6,c[1]*7+6)]
rr62.shuffle(candidates62)
chosen62=[]
for c in candidates62:
    if all(abs(c[0]-d[0])+abs(c[1]-d[1])>=3 for d in chosen62):
        chosen62.append(c)
    if len(chosen62)==30:break
assert len(chosen62)==30
loot62=[]
for i,(a,b) in enumerate(chosen62):
    x,z=a*7+2,b*7+2
    kind=biome62(x,z);floors,walls=pal62[kind]
    # Compact open-front alcove, 3x3 footprint, with 2-block clear bypass.
    loot62 += [fill(x,z,x+2,z+2,-61,-61,floors[0]),fill(x,z,x+2,z,-60,-57,walls[0]),fill(x,z+2,x,z+2,-60,-57,walls[1]),fill(x+2,z+2,x+2,z+2,-60,-57,walls[2]),fill(x,z,x+2,z+2,-57,-57,walls[3]),setb(x+1,-60,z+1,"barrel{Items:"+[
    '[{Slot:0b,id:"minecraft:bread",count:5},{Slot:1b,id:"minecraft:torch",count:8}]',
    '[{Slot:0b,id:"minecraft:arrow",count:10},{Slot:1b,id:"minecraft:cooked_beef",count:3}]',
    '[{Slot:0b,id:"minecraft:golden_apple",count:1},{Slot:1b,id:"minecraft:bread",count:2}]',
    '[{Slot:0b,id:"minecraft:shield",count:1},{Slot:1b,id:"minecraft:torch",count:6}]',
    '[{Slot:0b,id:"minecraft:baked_potato",count:5},{Slot:1b,id:"minecraft:arrow",count:6}]'
    ][i%5]+"}"),setb(x+1,-58,z+2,"soul_lantern" if kind in ("bone","sculk") else "lantern")]
    accent={"ice":"snow_block","temple":"chiseled_sandstone","chasm":"tuff_bricks","lava":"magma_block","bone":"bone_block","sculk":"sculk","camp":"moss_block","grove":"moss_block","crystal":"amethyst_block","crimson":"crimson_nylium","catacomb":"chiseled_sandstone","marsh":"packed_mud","foundry":"waxed_oxidized_cut_copper"}[kind]
    loot62.append(setb(x+1,-61,z+3,accent))
# Append loot batches after the final existing ring batch.
idx62=0
while (root/f"build/ring_{idx62+1}.mcfunction").exists() and "schedule function glade:build/ring_" in get(f"build/ring_{idx62}"):idx62+=1
# Find the actual terminal batch; obsolete generated files can remain.
n=f"build/ring_{idx62}"
assert call("build/ring_finish") in get(n)
put(n,get(n).replace(call("build/ring_finish"),"schedule function glade:build/loot62_0 1t replace").strip())
lg62=collections.defaultdict(list)
for cmd in loot62:
    q=cmd.split()
    if q[0]=="fill":
        x,y,z,X,Y,Z=map(int,q[1:7])
        for cx in range(x//16,X//16+1):
            for cz in range(z//16,Z//16+1):
                lg62[(cx,cz)].append(fill(max(x,cx*16),max(z,cz*16),min(X,cx*16+15),min(Z,cz*16+15),y,Y," ".join(q[7:])))
    else:
        x,y,z=map(int,q[1:4]);lg62[(x//16,z//16)].append(cmd)
lb62=sorted(lg62.items())
for i,((cx,cz),cmds) in enumerate(lb62):
    pos=f"{cx*16} {cz*16}"
    put(f"build/loot62_{i}",[f"forceload add {pos}",*cmds,f"forceload remove {pos}",f"schedule function glade:build/loot62_{i+1} 1t replace" if i+1<len(lb62) else call("build/ring_finish")])


# v2.6.2 stage 3: ceremonial bridge and winter sanctuary outside the maze.
# Existing gate stays at x252. Victory moves to the sanctuary entrance.
san62=[]
# Clear the approach and build a five-block-wide unobstructed bridge.
san62 += [fill(246,103,251,107,-60,-49,"air"),fill(246,103,251,107,-61,-61,"smooth_quartz")]
san62 += [fill(253,91,284,119,-78,-61,"air"),fill(253,91,284,119,-79,-79,"packed_ice")]
san62 += [fill(253,102,284,108,-62,-61,"smooth_quartz"),fill(253,102,284,102,-60,-60,"quartz_bricks"),fill(253,108,284,108,-60,-60,"quartz_bricks")]
for x in range(254,285,5):
    for z in [102,108]:
        san62 += [setb(x,-59,z,"chiseled_quartz_block"),setb(x,-58,z,"lantern")]
    san62.append(setb(x,-61,105,"sea_lantern"))
# Piers and arch-like stepped supports below the deck.
for x in [255,264,273,282]:
    for z in [102,108]:
        san62.append(fill(x,z,x+1,z,-78,-63,"quartz_bricks"))
# Sanctuary: raised snowy terrace, central ceremonial avenue and pavilion.
san62 += [fill(285,84,320,126,-79,-62,"stone"),fill(285,84,320,126,-61,-61,"snow_block"),fill(285,84,320,126,-60,-44,"air"),fill(285,101,320,109,-61,-61,"smooth_quartz")]
for x in range(286,320,4):
    for z in [101,109]:
        san62 += [setb(x,-61,z,"gold_block"),setb(x,-60,z,"quartz_pillar"),setb(x,-59,z,"lantern")]
# White-and-gold ceremonial arch spans the route well above player height.
for z in [99,111]:
    san62 += [fill(288,z,290,z+1,-60,-50,"quartz_pillar"),fill(288,z,290,z+1,-50,-50,"gold_block")]
san62 += [fill(288,99,290,112,-49,-49,"quartz_bricks"),fill(289,101,289,110,-48,-48,"smooth_quartz"),setb(289,-47,105,"gold_block")]
# Two frozen fountains flank the central avenue.
for z in [93,117]:
    san62 += [fill(300,z-3,306,z+3,-61,-61,"quartz_bricks"),fill(301,z-2,305,z+2,-60,-60,"packed_ice"),fill(303,z,303,z,-59,-56,"quartz_pillar"),setb(303,-55,z,"sea_lantern")]
# Snowy trees and glowing gardens arranged symmetrically off the route.
for x in [292,310,316]:
    for z in [88,122]:
        san62 += [fill(x,z,x,z,-60,-55,"spruce_log")]
        for y,r in [(-58,2),(-57,2),(-56,1),(-55,1),(-54,0)]:
            san62.append(fill(x-r,z-r,x+r,z+r,y,y,"spruce_leaves[persistent=true]"))
        san62 += [setb(x,-53,z,"snow_block"),setb(x+1,-59,z,"ochre_froglight")]
# Open pavilion frames the final view without blocking the avenue.
for x in [313,319]:
    for z in [98,112]:
        san62 += [fill(x,z,x,z,-60,-50,"quartz_pillar"),setb(x,-49,z,"gold_block")]
san62 += [fill(312,97,320,113,-48,-48,"quartz_bricks"),fill(313,98,319,112,-47,-47,"smooth_quartz"),fill(314,99,318,111,-46,-46,"quartz_bricks")]
# Low terrace rail, leaving the bridge entrance open.
for x,z,X,Z in [(285,84,320,84),(285,126,320,126),(320,85,320,125),(285,85,285,101),(285,109,285,125)]:
    san62.append(fill(x,z,X,Z,-60,-60,"quartz_bricks"))
# Construction uses chunk-local scheduled batches and explicitly loaded terrain.
sg62=collections.defaultdict(list)
for cmd in san62:
    q=cmd.split()
    if q[0]=="fill":
        x,y,z,X,Y,Z=map(int,q[1:7])
        for cx in range(x//16,X//16+1):
            for cz in range(z//16,Z//16+1):
                sg62[(cx,cz)].append(fill(max(x,cx*16),max(z,cz*16),min(X,cx*16+15),min(Z,cz*16+15),y,Y," ".join(q[7:])))
    else:
        x,y,z=map(int,q[1:4]);sg62[(x//16,z//16)].append(cmd)
sb62=sorted(sg62.items())
lastloot=f"build/loot62_{len(lb62)-1}"
put(lastloot,get(lastloot).replace(call("build/ring_finish"),"schedule function glade:build/sanctuary62_0 1t replace").strip())
for i,((cx,cz),cmds) in enumerate(sb62):
    pos=f"{cx*16} {cz*16}"
    put(f"build/sanctuary62_{i}",[f"forceload add {pos}",*cmds,f"forceload remove {pos}",f"schedule function glade:build/sanctuary62_{i+1} 1t replace" if i+1<len(sb62) else call("build/ring_finish")])
# Keep the gate/reset behavior; no trap or wall routine targets the bridge.
# Extend the round bounds and move victory beyond the far end of the bridge.
rt=get("round/tick").replace("dx=304,dy=65,dz=300","dx=365,dy=65,dz=300")
rt=rt.replace("x=253,y=-61,z=103,dx=6,dy=5,dz=4","x=291,y=-61,z=102,dx=28,dy=7,dz=6")
put("round/tick",rt.strip())
put("build/ring_finish",get("build/ring_finish").replace("scoreboard players set #ready glade 1","forceload add 253 96 319 111\nscoreboard players set #ready glade 1").strip())
# Keep gate reset from repainting the first bridge span.
put("round/exit_install",[l for l in get("round/exit_install").splitlines() if not l.startswith("fill 253 -61 103 259 -61 107")])


# v2.6.3 stage 1: individual completion, per-round statistics and ceremony.
# Stats use deltas from the beginning of the hunt, not lifetime totals.
stats63=[
 ("death","deathCount","Most Deaths","The Unfortunate Soul"),
 ("hurt","minecraft.custom:minecraft.damage_taken","Most Damage Received","The Punching Bag"),
 ("hit","minecraft.custom:minecraft.damage_dealt","Most Damage Dealt","The Destroyer"),
 ("walk","minecraft.custom:minecraft.walk_one_cm","Greatest Walking Distance (cm)","The Marathon Runner"),
 ("fall","minecraft.custom:minecraft.fall_one_cm","Greatest Distance Fallen (cm)","The Frequent Flyer"),
 ("loot","minecraft.custom:minecraft.open_barrel","Most Barrel Openings","The Loot Goblin")]
obj63=["scoreboard objectives add g63_"+k+" "+criterion for k,criterion,_,_ in stats63]
obj63 += ["scoreboard objectives add g63_b"+k+" dummy" for k,_,_,_ in stats63]
obj63 += ["scoreboard objectives add g63_d"+k+" dummy" for k,_,_,_ in stats63]
obj63 += ["scoreboard objectives add g63_order dummy"]
put("finale/objectives",obj63)
init63=[call("finale/objectives"),"tag @a remove g63_done","tag @a remove g63_roster","tag @a[tag=glade_runner] add g63_roster","scoreboard players set #g63_active glade 0","scoreboard players set #g63_clock glade 0","scoreboard players set #g63_order glade 0"]
for k,_,_,_ in stats63:
    init63 += [f"scoreboard players add @a[tag=g63_roster] g63_{k} 0",f"execute as @a[tag=g63_roster] run scoreboard players operation @s g63_b{k} = @s g63_{k}",f"scoreboard players set @a[tag=g63_roster] g63_d{k} 0"]
put("finale/init",init63)
put("round/init",get("round/init").strip()+"\n"+call("finale/init"))
snap63=[f"scoreboard players operation @s g63_d{k} = @s g63_{k}" for k,_,_,_ in stats63]
snap63 += [f"scoreboard players operation @s g63_d{k} -= @s g63_b{k}" for k,_,_,_ in stats63]
put("finale/snapshot",snap63)
put("finale/finish",[
 call("finale/snapshot"),"scoreboard players add #g63_order glade 1","scoreboard players operation @s g63_order = #g63_order glade",
 "tag @s add g63_done","tag @s remove glade_runner","effect give @s resistance infinite 4 true","effect give @s saturation 2 4 true",
 "title @s title "+msg("YOU ESCAPED","gold"),"title @s subtitle "+msg("Wait for your fellow survivors.","aqua"),
 "tellraw @a "+json.dumps([{"selector":"@s"},{"text":" reached the sanctuary!","color":"green"}])])
rt=get("round/tick").splitlines()
rt=[l.replace("if entity @a[tag=glade_runner,x=291","as @a[tag=glade_runner,x=291").replace("run function glade:round/win","run function glade:finale/finish") if "run function glade:round/win" in l else l for l in rt]
put("round/tick",rt+["execute if entity @a[tag=g63_done,tag=g63_roster] unless entity @a[tag=g63_roster,tag=!g63_done] if score #g63_active glade matches 0 run function glade:finale/start"])
# A disconnected participant is omitted from the online completion quorum.
# Only the registered host can force a ceremony if a participant is stuck.
put("finale/force",["execute if entity @s[tag=glade_host] if score #state glade matches 1 if score #g63_active glade matches 0 run function glade:finale/start"])
put("finale/start",[
 "execute as @a[tag=g63_roster,tag=!g63_done] run function glade:finale/snapshot",
 "scoreboard players set #g63_active glade 1","scoreboard players set #g63_clock glade 0",
 "scoreboard players set #state glade 0","kill @e[tag=glade_mob]","tag @a[tag=g63_roster] remove glade_runner",
 "tp @a[tag=g63_roster] 305 -60 105","effect give @a[tag=g63_roster] resistance infinite 4 true",
 "stopsound @a[tag=g63_roster]","scoreboard objectives setdisplay sidebar",
 "title @a[tag=g63_roster] times 10 65 15",
 sound("music.end","@a[tag=g63_roster]",.65,1)])
timeline63=[]
def slide63(t,heading,sub):
    n=f"finale/slide_{t}"
    put(n,["title @a[tag=g63_roster] subtitle "+msg(sub,"white"),"title @a[tag=g63_roster] title "+msg(heading,"gold"),sound("block.note_block.chime","@a[tag=g63_roster]",.7,1)])
    timeline63.append(f"execute if score #g63_clock glade matches {t} run function glade:{n}")
slide63(1,"WINTER HUNT COMPLETE","THE GLADE")
for i,role in enumerate(["Created by:","Produced by:","Directed by:","World Design by:","Executive Producer:","Department of Questionable Decisions:","Human Resources:"]):
    slide63(100+i*80,role,"dashfx_")
# Rank online roster members by their frozen per-round deltas. Show all ties
# in chat and a selector-based award title; no fake names or invented values.
awards63=[(k,label,fun,False) for k,_,label,fun in stats63]+[("death","Fewest Deaths","Against All Odds",True)]
for i,(k,label,fun,low) in enumerate(awards63):
    t=680+i*90;n=f"finale/award_{i}";obj="g63_d"+k
    lines=["tag @a remove g63_award",f"scoreboard players set #g63_best glade {2147483647 if low else 0}",f"execute as @a[tag=g63_roster] run scoreboard players operation #g63_best glade {'<' if low else '>'} @s {obj}",f"execute as @a[tag=g63_roster] if score @s {obj} = #g63_best glade run tag @s add g63_award"]
    cond="if entity @a[tag=g63_award]" if low else "if score #g63_best glade matches 1.."
    lines += [f"execute {cond} run title @a[tag=g63_roster] subtitle "+json.dumps([{"selector":"@a[tag=g63_award]"},{"text":" — "},{"score":{"name":"#g63_best","objective":"glade"}}]),f"execute {cond} run title @a[tag=g63_roster] title "+msg(label,"gold"),f"execute {cond} run tellraw @a[tag=g63_roster] "+json.dumps([{"text":fun+": ","color":"gold"},{"selector":"@a[tag=g63_award]"},{"text":" — "},{"score":{"name":"#g63_best","objective":"glade"}}])]
    put(n,lines);timeline63.append(f"execute if score #g63_clock glade matches {t} run function glade:{n}")
for i,(label,op,initial) in enumerate([("First to Finish","<",2147483647),("Last to Finish",">",0)]):
    t=1310+i*90;n=f"finale/order_{i}"
    put(n,["tag @a remove g63_award",f"scoreboard players set #g63_best glade {initial}",f"execute as @a[tag=g63_roster,tag=g63_done] run scoreboard players operation #g63_best glade {op} @s g63_order","execute as @a[tag=g63_roster,tag=g63_done] if score @s g63_order = #g63_best glade run tag @s add g63_award","title @a[tag=g63_roster] subtitle "+json.dumps({"selector":"@a[tag=g63_award]"}),"title @a[tag=g63_roster] title "+msg(label,"gold")])
    timeline63.append(f"execute if score #g63_clock glade matches {t} run function glade:{n}")
slide63(1500,"Thank you for playing.","A dashfx_ production.")
put("finale/return",["scoreboard players set #g63_active glade 0","effect clear @a[tag=g63_roster] resistance","tp @a[tag=g63_roster] 105 -59 105","title @a[tag=g63_roster] subtitle "+msg("","white"),"title @a[tag=g63_roster] title "+msg("Try Again?","red"),"tag @a remove g63_roster","tag @a remove g63_done"])
put("finale/tick",["scoreboard players add #g63_clock glade 1",*timeline63,"execute if score #g63_clock glade matches 1600.. run function glade:finale/return"])
put("tick",get("tick").strip()+"\nexecute if score #g63_active glade matches 1 run function glade:finale/tick")
put("stop",get("stop").strip()+"\nscoreboard players set #g63_active glade 0\neffect clear @a[tag=g63_roster] resistance\ntag @a remove g63_roster\ntag @a remove g63_done")

# Translate absolute Y coordinates in all generated Minecraft functions.
# Existing absolute coordinates are negative Y values; selectors and position triples are covered.
# Avoid changing scores, durations, pitch, NBT or relative coordinates.
def elevate(line):
    line=re.sub(r'(?<![A-Za-z0-9_])y=(-[4-7]\d)(?=[,\]])',lambda m:"y="+str(int(m.group(1))+16),line)
    line=re.sub(r'(?<![\w.~^])(-?\d+(?:\.\d+)?) (-[4-7]\d(?:\.\d+)?) (-?\d+(?:\.\d+)?)(?= |$)',lambda m:m.group(1)+" "+str(float(m.group(2))+16 if "." in m.group(2) else int(m.group(2))+16)+" "+m.group(3),line)
    return line
for file in root.rglob("*.mcfunction"):
    file.write_text("\n".join(elevate(line) for line in file.read_text().splitlines())+"\n")

# v2.6.3 stage 2: grand ice palace on landscaped grounds.
# Absolute Y here is already world-space; insert AFTER elevation pass.
# Preserve the bridge and ceremonial entry; expand the terrace eastwards.
castle63=[]
def cf(x,z,X,Z,y,Y,b):castle63.append(fill(x,z,X,Z,y,Y,b))
def cb(x,y,z,b):castle63.append(setb(x,y,z,b))
# Terraced hillside instead of exposed rectangular platform.
for k in range(18):
    cf(285-k//2,68-k,404+k,142+k,-63+k,-63+k,"stone" if k<15 else "snow_block")
# Level the playable grounds and clear the old pavilion.
cf(285,68,404,142,-45,-45,"snow_block")
cf(291,69,403,141,-44,-22,"air")
cf(285,102,365,108,-45,-45,"smooth_quartz")
for x in range(290,361,5):
    cb(x,-45,105,"sea_lantern")
# Palace footprint: west-facing facade with central nave and side wings.
# Hollow rooms, bright windows, stepped cornices and layered blue roofs.
def room63(x,z,X,Z,h):
    cf(x,z,X,Z,-44,-44+h,"packed_ice")
    cf(x+1,z+1,X-1,Z-1,-44,-45+h,"air")
    cf(x,z,X,Z,-45,-45,"quartz_bricks")
    for y in [-40,-32,-44+h]:
        if y<=-44+h:
            for a,b,A,B in [(x,z,X,z),(x,Z,X,Z),(x,z,x,Z),(X,z,X,Z)]:
                cf(a,b,A,B,y,y,"quartz_bricks")
    for v in range(z+3,Z-2,5):
        for y in range(-39,-44+h-3,9):
            cf(x,v,x,v+1,y,y+3,"light_blue_stained_glass")
            cf(X,v,X,v+1,y,y+3,"light_blue_stained_glass")
            cb(x+1,y+1,v,"sea_lantern")
    for u in range(x+3,X-2,6):
        for y in range(-39,-44+h-3,9):
            cf(u,z,u+1,z,y,y+3,"light_blue_stained_glass")
            cf(u,Z,u+1,Z,y,y+3,"light_blue_stained_glass")
    for k in range(min((Z-z)//2,9)):
        cf(x+k//2,z+k,X-k//2,Z-k,-43+h+k,-43+h+k,"blue_ice" if k%3 else "quartz_bricks")
room63(349,94,393,116,25)
room63(350,78,385,94,18)
room63(350,116,385,132,18)
# Eight stepped octagonal towers, rising above the central roof.
def tower63(x,z,r,h):
    for a in range(-r,r+1):
        for b in range(-r,r+1):
            if abs(a)+abs(b)>r*1.5:continue
            border=abs(a)==r or abs(b)==r or abs(a)+abs(b)>r*1.5-1
            cf(x+a,z+b,x+a,z+b,-44,-44+h,"packed_ice" if border else "air")
            if border:
                for y in range(-36,-44+h,9):cb(x+a,y,z+b,"quartz_bricks")
    for y in range(-39,-44+h-3,9):
        for a,b in [(-r,0),(r,0),(0,-r),(0,r)]:
            cf(x+a,z+b,x+a,z+b,y,y+3,"cyan_stained_glass")
            cb(x+a-(1 if a>0 else -1 if a<0 else 0),y+1,z+b-(1 if b>0 else -1 if b<0 else 0),"sea_lantern")
    for k in range(r+1):
        rad=r-k
        for a in range(-rad,rad+1):
            for b in range(-rad,rad+1):
                if abs(a)+abs(b)<=rad*1.5:
                    cf(x+a,z+b,x+a,z+b,-43+h+2*k,-42+h+2*k,"quartz_bricks" if k==0 else "blue_ice")
    cb(x,-41+h+2*r,z,"sea_lantern")
    cb(x,-40+h+2*r,z,"end_rod")
for x,z,r,h in [(349,80,6,29),(349,130,6,29),(385,80,5,33),(385,130,5,33),(391,95,6,43),(391,115,6,39),(366,91,4,30),(366,119,4,30)]:
    tower63(x,z,r,h)
# Main entrance remains an open 7-block passage into the lit throne hall.
cf(349,102,393,108,-44,-37,"air")
cf(349,102,393,108,-45,-45,"smooth_quartz")
for z in [100,110]:
    cf(348,z,348,z,-44,-33,"quartz_pillar")
cf(348,100,348,110,-33,-33,"quartz_bricks")
for x in range(354,392,6):
    for z in [97,113]:
        cf(x,z,x,z,-44,-24,"quartz_pillar")
        cb(x,-35,z,"sea_lantern")
    cb(x,-45,105,"sea_lantern")
# Festive avenue: real tiered trees with colorful ornaments and illuminated stars.
def tree63(x,z,h):
    cf(x,z,x,z,-44,-44+h,"spruce_log")
    for k in range(3,h):
        r=max(1,(h-k)//3+1)
        for a in range(-r,r+1):
            for b in range(-r,r+1):
                if abs(a)+abs(b)<=r*1.6:
                    cb(x+a,-44+k,z+b,"spruce_leaves[persistent=true]")
        if k%2==0:
            for a,b in [(r,0),(-r,0),(0,r),(0,-r)]:
                cb(x+a,-44+k,z+b,["red_wool","gold_block","sea_lantern","lime_wool"][(k+a+b)%4])
    cb(x,-44+h,z,"gold_block")
    cb(x,-43+h,z,"end_rod")
for x in [301,323,338]:
    for z in [88,122]:tree63(x,z,13 if x==323 else 10)
# Garland stripe across palace facade, away from entrance.
for z in range(86,125):
    if 100<=z<=110:continue
    cb(348,-35,z,"spruce_leaves[persistent=true]")
    if z%3==0:cb(347,-35,z,"red_wool" if z%2 else "ochre_froglight")
# Side gardens and glowing frozen pools.
for z in [87,123]:
    cf(309,z-3,317,z+3,-45,-45,"quartz_bricks")
    cf(310,z-2,316,z+2,-44,-44,"blue_ice")
    cb(313,-43,z,"sea_lantern")
# Central arrival remains clear and visible from the bridge.
cf(285,103,347,107,-44,-42,"air")
# v2.6.4: illuminated flush extraction mosaic inside the central nave.
cf(363,101,371,109,-45,-45,"quartz_bricks")
cf(364,102,370,108,-45,-45,"emerald_block")
for x,z in [(364,102),(364,108),(370,102),(370,108),(367,105)]:
    cb(x,-45,z,"sea_lantern")
# Chunk-local batches are placed after the original sanctuary generation.
cg63=collections.defaultdict(list)
for cmd in castle63:
    q=cmd.split()
    if q[0]=="fill":
        x,y,z,X,Y,Z=map(int,q[1:7])
        for cx in range(x//16,X//16+1):
            for cz in range(z//16,Z//16+1):
                cg63[(cx,cz)].append(fill(max(x,cx*16),max(z,cz*16),min(X,cx*16+15),min(Z,cz*16+15),y,Y," ".join(q[7:])))
    else:
        x,y,z=map(int,q[1:4]);cg63[(x//16,z//16)].append(cmd)
cl63=sorted(cg63.items())
n=f"build/sanctuary62_{len(sb62)-1}"
put(n,get(n).replace(call("build/ring_finish"),"schedule function glade:build/castle63_0 1t replace").strip())
for i,((cx,cz),cmds) in enumerate(cl63):
    pos=f"{cx*16} {cz*16}"
    put(f"build/castle63_{i}",[f"forceload add {pos}",*cmds,f"forceload remove {pos}",f"schedule function glade:build/castle63_{i+1} 1t replace" if i+1<len(cl63) else call("build/ring_finish")])
# Finish inside the palace rather than at the former small pavilion.
rt=get("round/tick").replace("x=291,y=-45,z=102,dx=28,dy=7,dz=6","x=355,y=-45,z=102,dx=35,dy=7,dz=6").replace("dx=365,dy=65,dz=300","dx=460,dy=65,dz=300")
put("round/tick",rt.strip())
put("finale/start",get("finale/start").replace("305 -44 105","367 -44 105").strip())


# v2.6.3 stage 3: continuous winter mountain skyline outside playable terrain.
# Actual world coordinates. Stay clear of the entire maze, bridge and palace.
import math
land63=[]
def lf(x,z,X,Z,y,Y,b):land63.append(fill(x,z,X,Z,y,Y,b))
def ls(x,y,z,b):land63.append(setb(x,y,z,b))
lr63=random.Random(6303)
# A closed rectangular mountain belt with rounded, varying ridges.
# Inner foothills start at least 12 blocks beyond the maze and palace.
# Keep all construction outside the playable footprint.
def ridge63(t,phase):
    return int(29+10*math.sin(t/29+phase)+7*math.sin(t/13-phase)+4*math.sin(t/7+phase))
def outside63(x,z):
    return not (-43<=x<=252 and -43<=z<=253) and not (253<=x<=420 and 48<=z<=162)
# 4x4 terraced terrain columns, with overlapping ridge profiles at corners.
for x in range(-100,481,4):
    for z in range(-100,313,4):
        d=min(x+100,480-x,z+100,312-z)
        if d>48:continue
        if not all(outside63(a,b) for a in (x,x+3) for b in (z,z+3)):continue
        side=min(range(4),key=lambda i:[x+100,480-x,z+100,312-z][i])
        t=z if side<2 else x
        peak=ridge63(t,side*1.6)
        # High ridge 16 blocks inside outer boundary, foothills taper inward.
        profile=max(0.12,1-abs(d-16)/37)
        top=-61+int(peak*profile)+lr63.randrange(0,3)
        lf(x,z,x+3,z+3,-63,top-3,"stone")
        lf(x,z,x+3,z+3,top-2,top-1,lr63.choice(["andesite","stone","packed_ice","stone"]))
        lf(x,z,x+3,z+3,top,top,"snow_block")
        # Dark evergreen silhouettes on the inward-facing slopes.
        if 28<=d<=48 and lr63.random()<.24:
            a,b=x+1,z+1;h=lr63.randrange(5,10)
            lf(a,b,a,b,top+1,top+h,"spruce_log")
            for k in range(2,h+1):
                r=2 if k<h-2 else 1 if k<h else 0
                for u in range(-r,r+1):
                    for v in range(-r,r+1):
                        if abs(u)+abs(v)<=r+1:
                            ls(a+u,top+k,b+v,"spruce_leaves[persistent=true]")
            ls(a,top+h+1,b,"snow")
# Sculpt localized slopes immediately around the palace base; do not cover
# the promenade, castle, or the five-wide bridge crossing.
for x in range(277,421,4):
    for z in list(range(48,68,4))+list(range(144,164,4)):
        near=min(abs(z-68),abs(z-144))
        top=-46-min(14,near//2)+int(2*math.sin(x/11))
        lf(x,z,x+3,z+3,-63,top-1,"stone")
        lf(x,z,x+3,z+3,top,top,"snow_block")
        if lr63.random()<.5:
            a,b=x+1,z+1
            lf(a,b,a,b,top+1,top+7,"spruce_log")
            for k,r in [(3,2),(4,2),(5,1),(6,1),(7,0)]:
                lf(a-r,b-r,a+r,b+r,top+k,top+k,"spruce_leaves[persistent=true]")
            ls(a,top+8,b,"snow")
# Group commands by chunk and schedule in small sequential batches.
# This avoids loading the entire 580x412 landscape simultaneously.
mg63=collections.defaultdict(list)
for cmd in land63:
    q=cmd.split()
    if q[0]=="fill":
        x,y,z,X,Y,Z=map(int,q[1:7])
        for cx in range(x//16,X//16+1):
            for cz in range(z//16,Z//16+1):
                mg63[(cx,cz)].append(fill(max(x,cx*16),max(z,cz*16),min(X,cx*16+15),min(Z,cz*16+15),y,Y," ".join(q[7:])))
    else:
        x,y,z=map(int,q[1:4]);mg63[(x//16,z//16)].append(cmd)
ml63=sorted(mg63.items())
n=f"build/castle63_{len(cl63)-1}"
put(n,get(n).replace(call("build/ring_finish"),"schedule function glade:build/mountain63_0 1t replace").strip())
for i,((cx,cz),cmds) in enumerate(ml63):
    pos=f"{cx*16} {cz*16}"
    put(f"build/mountain63_{i}",[f"forceload add {pos}",*cmds,f"forceload remove {pos}",f"schedule function glade:build/mountain63_{i+1} 1t replace" if i+1<len(ml63) else call("build/ring_finish")])


# v2.6.3 stage 4: per-player monster kills, distinct cache visits, relay participation.
adv63=root.parent/"advancement"/"finale"
adv63.mkdir(parents=True,exist_ok=True)
def advancement63(name,trigger,conditions,reward):
    (adv63/(name+".json")).write_text(json.dumps({"criteria":{"event":{"trigger":trigger,"conditions":conditions}},"rewards":{"function":"glade:"+reward}}))
# Use native per-entity kill scoreboards instead of fragile advancement predicates.
killtypes63=["griever","stalker","hollow","krampus","lurker","angel"]
for i,kind in enumerate(killtypes63):
    put("finale/objectives",get("finale/objectives").strip()+f"\nscoreboard objectives add g63_k{i} minecraft.killed:glade.{kind}\nscoreboard objectives add g63_bk{i} dummy")
    put("finale/init",get("finale/init").strip()+f"\nscoreboard players add @a[tag=g63_roster] g63_k{i} 0\nexecute as @a[tag=g63_roster] run scoreboard players operation @s g63_bk{i} = @s g63_k{i}")
put("finale/snapshot",get("finale/snapshot").strip()+"\nscoreboard players set @s g63_dkill 0\n"+"\n".join(f"scoreboard players operation @s g63_dkill += @s g63_k{i}\nscoreboard players operation @s g63_dkill -= @s g63_bk{i}" for i in range(6)))
for i,(a,b) in enumerate(chosen62):
    x,z=a*7+3,b*7+3
    advancement63("cache_"+str(i),"minecraft:default_block_use",{"location":{"type":"minecraft:location_check","predicate":{"position":{"x":{"min":x,"max":x+1},"y":{"min":-44,"max":-43},"z":{"min":z,"max":z+1}},"block":{"blocks":["minecraft:barrel"]}}}},"finale/cache_"+str(i))
    put("finale/cache_"+str(i),["execute if score #state glade matches 1 if entity @s[tag=glade_runner] run scoreboard players add @s g63_dcache 1",f"execute unless entity @s[tag=glade_runner] run advancement revoke @s only glade:finale/cache_{i}"])
for i,c in enumerate(relays):
    x,z=center(c)
    n=f"relay/{i}"
    put(n,[f"execute if score #relay{i} glade matches 0 positioned {x} -44 {z} as @a[tag=glade_runner,distance=..12] run scoreboard players add @s g63_drelay 1",*get(n).splitlines()])
put("finale/objectives",get("finale/objectives").strip()+"\n"+"\n".join("scoreboard objectives add g63_d"+k+" dummy" for k in ["kill","cache","relay"]))
put("finale/init",get("finale/init").strip()+"\n"+"\n".join("scoreboard players set @a[tag=g63_roster] g63_d"+k+" 0" for k in ["kill","cache","relay"])+"\n"+"\n".join(f"advancement revoke @a[tag=g63_roster] only glade:finale/cache_{i}" for i in range(30)))
extraawards63=[]
for i,(k,label) in enumerate([("kill","Most Monsters Slain"),("cache","Most Unique Supply Caches"),("relay","Most Relay Completions Assisted")]):
    t=1500+i*90;n=f"finale/extra_{i}";obj="g63_d"+k
    put(n,["tag @a remove g63_award","scoreboard players set #g63_best glade 0",f"execute as @a[tag=g63_roster] run scoreboard players operation #g63_best glade > @s {obj}",f"execute as @a[tag=g63_roster] if score @s {obj} = #g63_best glade run tag @s add g63_award","execute if score #g63_best glade matches 1.. run title @a[tag=g63_roster] subtitle "+json.dumps([{"selector":"@a[tag=g63_award]"},{"text":" — "},{"score":{"name":"#g63_best","objective":"glade"}}]),"execute if score #g63_best glade matches 1.. run title @a[tag=g63_roster] title "+msg(label,"gold")])
    extraawards63.append(f"execute if score #g63_clock glade matches {t} run function glade:{n}")
ft=get("finale/tick").replace("matches 1500 run function glade:finale/slide_1500","matches 1790 run function glade:finale/slide_1500").replace("matches 1600..","matches 1890..")
put("finale/tick",ft.strip()+"\n"+"\n".join(extraawards63))
celebrate63=[]
for t,note in zip([1,5,9,13,21,29,37,45],[1,1.26,1.5,2,1.5,1.26,1.5,2]):
    celebrate63.append(f"execute if score #g63_clock glade matches {t} run "+sound("block.note_block.bell","@a[tag=g63_roster]",.8,note))
for t in [10,30,50,1790]:
    for x,z in [(360,98),(376,112)]:
        celebrate63.append(f"execute if score #g63_clock glade matches {t} run particle minecraft:firework {x} -31 {z} 2 3 2 .15 80 force @a[tag=g63_roster]")
put("finale/tick",get("finale/tick").strip()+"\n"+"\n".join(celebrate63))


# v2.6.3 construction diagnostics: stage and completed chunk batch number.
# Keep telemetry lightweight and visible to headless CI or a server operator.
for prefix,stage in [("v21_",1),("ring_",2),("loot62_",3),("sanctuary62_",4),("castle63_",5),("mountain63_",6)]:
    for file in (root/"build").glob(prefix+"*.mcfunction"):
        if not file.stem[len(prefix):].isdigit():continue
        n=int(file.stem[len(prefix):])
        lines=file.read_text().splitlines()
        lines.insert(0,f"scoreboard players set #build_stage glade {stage}")
        lines.insert(1,f"scoreboard players set #build_batch glade {n}")
        file.write_text("\n".join(lines)+"\n")
put("build/ring_finish",get("build/ring_finish").strip()+"\nscoreboard players set #build_stage glade 7")

# Expand native aquatic AI bounds and preserve vertical confinement.
p=java/"Hunter.java";j=p.read_text()
j=j.replace("candidate.getX()<97 || candidate.getX()>114 || candidate.getZ()<25 || candidate.getZ()>42",f"candidate.getX()<{ax} || candidate.getX()>{bx+1} || candidate.getZ()<{az} || candidate.getZ()>{bz+1}")
j=j.replace("victim.getX()<97 || victim.getX()>114 || victim.getZ()<25 || victim.getZ()>42",f"victim.getX()<{ax} || victim.getX()>{bx+1} || victim.getZ()<{az} || victim.getZ()>{bz+1}")
p.write_text(j)
# Version the structural revision separately from the original tested candidate.
for p in [Path("build.gradle"),Path("src/main/resources/META-INF/neoforge.mods.toml")]:
    p.write_text(p.read_text().replace("2.2.0-alpha","2.6.3-alpha"))


# v2.3 creature art pass: preserve existing animated bones and add bespoke geometry.
# Allocate separate UV islands per cuboid, including existing geometry, to prevent
# all faces sharing the same noisy texture. Each creature gets its own material atlas.
art={
 "griever":((55,58,63),(123,132,139),(191,52,30),[(0,3,0),(2,4,0)]),
 "stalker":((34,28,48),(95,72,112),(193,156,245),[(0,3,0),(2,4,0)]),
 "hollow":((61,57,48),(136,126,99),(230,105,26),[(0,3,0),(2,4,0)]),
 "krampus":((65,35,26),(144,115,75),(250,58,32),[(0,3,0),(2,4,0)]),
 "lurker":((18,57,61),(63,119,112),(103,245,213),[(0,3,0),(2,4,0)]),
 "angel":((49,20,26),(137,48,56),(255,48,48),[(0,3,0),(2,4,0)])
}
def detail_cube(o,sz,material,rotation=None,pivot=None):
    c={"origin":o,"size":sz,"uv":[0,0],"_material":material}
    if rotation:c["rotation"]=rotation;c["pivot"]=pivot or [o[k]+sz[k]/2 for k in range(3)]
    return c
for name,(dark,light,glow,_) in art.items():
    modelpath=assets/f"geckolib/models/entity/{name}.geo.json"
    model=json.loads(modelpath.read_text());g=model["minecraft:geometry"][0];bs=g["bones"]
    original={b["name"]:b for b in bs}
    def attach(parent,items):
        if parent not in original:return
        original[parent].setdefault("cubes",[]).extend(items)
    def bodybounds(b):
        cs=b.get("cubes",[])
        if not cs:return None
        lo=[min(c["origin"][k] for c in cs) for k in range(3)]
        hi=[max(c["origin"][k]+c["size"][k] for c in cs) for k in range(3)]
        return lo,hi
    for bn,b in list(original.items()):
        bb=bodybounds(b)
        if not bb:continue
        lo,hi=bb;w,h,d=[max(1,hi[k]-lo[k]) for k in range(3)]
        mid=[(lo[k]+hi[k])/2 for k in range(3)]
        if "head" in bn.lower():
            # Recessed dark face, raised glowing eyes, individual jagged teeth.
            y=lo[1]+h*.62;z=lo[2]-1.1
            attach(bn,[detail_cube([mid[0]-w*.36,y-1,z],[w*.72,3,1.2],"shadow")])
            for side in [-1,1]:
                attach(bn,[detail_cube([mid[0]+side*w*.22-1,y,z-.35],[2,1.4,.8],"glow")])
            for i in range(5):
                attach(bn,[detail_cube([mid[0]-w*.3+i*w*.13,lo[1]+h*.12,lo[2]-.7],[.7,1.6+(i%2),1],"bone")])
            if name in ("griever","stalker","hollow","krampus"):
                for side in [-1,1]:
                    attach(bn,[detail_cube([mid[0]+side*w*.38-1,hi[1]-.5,mid[2]],[2,3 if name=="stalker" else 5,2],"bone",[0,0,side*-22])])
        if bn.lower() in ("body","torso","chest"):
            # Anatomical ribs and torn overlapping armor on the front, raised spine behind.
            for i in range(4):
                y=lo[1]+h*(.19+i*.16)
                for side in [-1,1]:
                    attach(bn,[detail_cube([mid[0]+side*w*.20-w*.17,y,lo[2]-.8],[w*.34,1.3,1.4],"bone" if name in ("hollow","angel") else "plate",[0,0,side*12])])
            for i in range(4):
                attach(bn,[detail_cube([mid[0]-1,lo[1]+h*(.18+i*.19),hi[2]-.2],[2,2,2],"plate")])
        if "arm" in bn.lower() or "hand" in bn.lower():
            for i in range(3):
                attach(bn,[detail_cube([lo[0]+w*(.15+i*.3),lo[1]-2.3,lo[2]+d*.2],[max(.7,w*.18),3,1.2],"bone")])
        if "leg" in bn.lower():
            attach(bn,[detail_cube([lo[0]-.3,lo[1]+h*.35,lo[2]-.7],[w+.6,2,1.3],"plate")])
        if name=="lurker" and ("fin" in bn or "tail" in bn):
            for i in range(4):
                attach(bn,[detail_cube([lo[0]+w*i/4,hi[1]-.3,mid[2]],[max(1,w/5),2+i%2,1],"bone")])
        if name=="angel" and "wing" in bn:
            for i in range(7):
                attach(bn,[detail_cube([lo[0]+w*i/7,lo[1]-3-i%3,mid[2]],[max(1,w/8),5+i%3,1.5],"bone",[0,0,(-1 if "left" in bn else 1)*8])])
    # Individual packed box UVs, with directional face shading and patterned pixels.
    # 512px atlas permits distinct faces even for the broad wings and body.
    size=512; atlas=bytearray(size*size*4); px=py=1;rowh=0
    rr=random.Random("winter_v23_"+name)
    for b in bs:
        for c in b.get("cubes",[]):
            material=c.pop("_material","skin")
            W,H,D=[max(1,int(__import__("math").ceil(v))) for v in c["size"]]
            tw=2*(W+D)+2;th=H+D+2
            if px+tw>=size:px=1;py+=rowh+1;rowh=0
            assert py+th<size,(name,"atlas overflow")
            c["uv"]=[px,py];rowh=max(rowh,th)
            base={"skin":dark,"plate":light,"bone":tuple(min(255,int(v*.65+90)) for v in light),"shadow":(12,10,16),"glow":glow}[material]
            for v in range(th-1):
                for u in range(tw-1):
                    shade=1.10 if v<D else (.78 if u<D else 1 if u<D+W else .9)
                    ridge=7 if (u+v)%5==0 else -7 if (u*3+v)%11==0 else 0
                    if material=="skin" and (u*7+v*3)%29<2:ridge+=30
                    if material=="plate" and (u==0 or v==0 or u==tw-3):ridge+=25
                    noise=0 if material=="glow" else rr.randint(-8,8)
                    color=[max(0,min(255,int(k*shade+ridge+noise))) for k in base]
                    pos=((py+v)*size+px+u)*4;atlas[pos:pos+4]=bytes(color+[255])
            px+=tw+1
    g["description"]["texture_width"]=size;g["description"]["texture_height"]=size
    modelpath.write_text(json.dumps(model))
    raw=b"".join(b"\0"+bytes(atlas[y*size*4:(y+1)*size*4]) for y in range(size))
    (assets/f"textures/entity/{name}.png").write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",size,size,8,6,0,0,0))+chunk(b"IDAT",zlib.compress(raw))+chunk(b"IEND",b""))


# Repair Hollow locomotion by matching real model bone names, not assumed names.
hp=assets/"geckolib/models/entity/hollow.geo.json"
ap=assets/"geckolib/animations/entity/hollow.animation.json"
hm=json.loads(hp.read_text())["minecraft:geometry"][0]["bones"]
ha=json.loads(ap.read_text())
legs=[b for b in hm if "leg" in b["name"].lower() or "thigh" in b["name"].lower()]
assert len(legs)>=2,("Hollow locomotion bones",[b["name"] for b in hm])
walkkeys=[k for k in ha["animations"] if "walk" in k.lower() or "run" in k.lower()]
assert walkkeys,("Hollow locomotion animation",list(ha["animations"]))
for k in walkkeys:
    a=ha["animations"][k];a["loop"]=True;a["animation_length"]=.72
    for i,b in enumerate(legs):
        v=32 if b["pivot"][0]>=0 else -32
        a.setdefault("bones",{})[b["name"]]={"rotation":{"0.0":[v,0,0],"0.18":[0,0,0],"0.36":[-v,0,0],"0.54":[0,0,0],"0.72":[v,0,0]}}
    for b in hm:
        if b["name"].lower() in ("body","torso"):
            a["bones"][b["name"]]={"rotation":{"0.0":[3,0,-2],"0.36":[3,0,2],"0.72":[3,0,-2]}}
ap.write_text(json.dumps(ha))

# v2.6.4 phase A: remove the voluntary redstone abort pad and scope
# trial instructions to individual participants, once per round.
cistern64=get("winter/cistern").splitlines()
# Identify the exact generated pad command from the original course coordinates.
px64,pz64,py64=course[0]
pad64=elevate(setb(px64-2,py64,pz64,"redstone_block"))
assert cistern64.count(pad64)==1, ("aquatic abort pad",pad64)
# Clear only the old pad, including when rebuilding a previously generated world.
put("winter/cistern",[("execute if block "+ " ".join(pad64.split()[1:4])+" redstone_block run "+" ".join(pad64.split()[:-1])+" air") if l==pad64 else l for l in cistern64])
tt64=get("winter/trial_tick").splitlines()
abort64=[l for l in tt64 if "redstone_block" in l and "winter/trial_abort" in l]
assert len(abort64)==1,abort64
put("winter/trial_lock",[l for l in get("winter/trial_lock").splitlines() if not ("title @a" in l or "tellraw @a" in l)])
put("winter/trial_instructions",[
    "tag @s add g64_aquatic_seen",
    "title @s title "+msg("AQUATIC TRIAL","aqua"),
    "tellraw @s "+msg("Reach the four marked checkpoints in order to reopen the gates.","yellow")
])
put("winter/trial_tick",[l for l in tt64 if l not in abort64]+[
    elevate(f"execute if score #trial_lock glade matches 1 as @a[tag=glade_runner,tag=!g64_aquatic_seen,{district}] run function glade:winter/trial_instructions")
])
put("round/init",get("round/init").strip()+"\ntag @a remove g64_aquatic_seen")
# Preserve automatic recovery when the district is empty; only the pad is removed.

# Shorten ceremony headings and keep numerical details in chat.
short64=["Most Deaths","Most Damage Taken","Most Damage Dealt","Longest Walk","Longest Fall","Most Barrels","Fewest Deaths"]
for i,label in enumerate(short64):
    n=f"finale/award_{i}"
    lines=get(n).splitlines()
    put(n,[l.split(" run title ")[0]+" run title @a[tag=g63_roster] title "+msg(label,"gold") if " run title " in l and " title " in l.split(" run title ",1)[1] else l for l in lines])
for i,label in enumerate(["Most Kills","Most Caches","Most Relays"]):
    n=f"finale/extra_{i}"
    lines=get(n).splitlines()
    put(n,[l.split(" run title ")[0]+" run title @a[tag=g63_roster] title "+msg(label,"gold") if " run title " in l and " title " in l.split(" run title ",1)[1] else l for l in lines])
put("finale/slide_1900",["title @a[tag=g63_roster] subtitle "+msg("Thank you for all the support!","white"),"title @a[tag=g63_roster] title "+msg("200+ FOLLOWERS","gold")])
put("finale/slide_2000",["title @a[tag=g63_roster] subtitle "+msg("From dashfx_ and THE LOOP","white"),"title @a[tag=g63_roster] title "+msg("Happy Holidays!","green")])
ft64=get("finale/tick").replace("matches 1890..","matches 2100..")
put("finale/tick",ft64.strip()+"\nexecute if score #g63_clock glade matches 1900 run function glade:finale/slide_1900\nexecute if score #g63_clock glade matches 2000 run function glade:finale/slide_2000")
# Keep candidate version separate until the complete finale passes runtime checks.
for p in [Path("build.gradle"),Path("src/main/resources/META-INF/neoforge.mods.toml")]:
    p.write_text(p.read_text().replace("2.6.3-alpha","2.6.4-alpha"))

# v2.6.4 phase B: stage the land-capable hunters on the bridge.
# The aquatic Lurker retains its water-only contract until a bridge basin is added.
bridge64=[("griever",258,104),("stalker",263,106),("hollow",268,104),("krampus",273,106),("angel",279,105)]
stage64=["scoreboard players set #stand64 glade 1",
    "kill @e[tag=g64_bridge]",
    "forceload add 253 96 319 111"]
for kind,x,z in bridge64:
    stage64.append(f'summon glade:{kind} {x+.5} {-42 if kind=="angel" else -44} {z+.5} {{Tags:["glade_mob","g64_bridge","g64_wait"],NoAI:1b,PersistenceRequired:1b}}')
put("finale/bridge_stage",stage64)
put("finale/bridge_release",[
    "scoreboard players set #stand64 glade 2",
    "execute as @e[tag=g64_wait] run data merge entity @s {NoAI:0b}",
    "tag @e[tag=g64_wait] remove g64_wait",
    "title @a[tag=glade_runner] subtitle "+msg("Fight through or run.","red"),
    "title @a[tag=glade_runner] title "+msg("THE FINAL STAND","dark_red"),
    sound("entity.warden.roar","@a[tag=glade_runner]",1,.65),
    sound("music.dragon","@a[tag=glade_runner]",.85,1)
])
put("round/escape",get("round/escape").strip()+"\n"+call("finale/bridge_stage"))
put("round/init",get("round/init").strip()+"\nscoreboard players set #stand64 glade 0\nkill @e[tag=g64_bridge]")
# Protect the palace itself; formal extraction requires standing on the mosaic.
palace64="x=350,y=-44,z=94,dx=42,dy=22,dz=22"
extract64="x=364,y=-44,z=102,dx=6,dy=3,dz=6"
rt64=get("round/tick").splitlines()
finish64=[l for l in rt64 if "run function glade:finale/finish" in l]
assert len(finish64)==1,finish64
rt64=[l for l in rt64 if l not in finish64]
quorum64=next(i for i,l in enumerate(rt64) if "run function glade:finale/start" in l)
rt64[quorum64:quorum64]=[
    "execute if score #stand64 glade matches 1 if entity @a[tag=glade_runner,x=247,y=-49,z=98,dx=12,dy=14,dz=14] run function glade:finale/bridge_release",
    f"execute if score #escape glade matches 1 run effect give @a[tag=glade_runner,{palace64}] resistance 2 4 true",
    f"execute if score #escape glade matches 1 run tp @e[tag=glade_mob,{palace64}] 342.5 -44 105.5",
    "execute if score #escape glade matches 1 positioned 367 -43 105 if entity @a[tag=glade_runner,distance=..30] run particle minecraft:end_rod ~ ~ ~ 3 .8 3 .02 8 normal @a[distance=..30]",
    f"execute if score #escape glade matches 1 as @a[tag=glade_runner,tag=g63_roster,{extract64}] run function glade:finale/finish"
]
put("round/tick",rt64)
put("finale/start",get("finale/start").strip()+"\nscoreboard players set #stand64 glade 0")
put("stop",get("stop").strip()+"\nscoreboard players set #stand64 glade 0\nkill @e[tag=g64_bridge]")
# The extraction floor spans two chunks; keep the nave loaded after setup.
put("build/ring_finish",get("build/ring_finish").replace("scoreboard players set #ready glade 1","forceload add 352 96 383 111\nscoreboard players set #ready glade 1"))
# Native flight ignores vanilla NoAI, so explicitly stop custom pursuit while staged.
p=java/"Hunter.java";j=p.read_text()
needle="  super.tick();"
assert needle in j
j=j.replace(needle,needle+"\n  if (level() instanceof ServerLevel && getTags().contains(\"g64_wait\")) { setDeltaMovement(0,0,0); return; }",1)
# Finished players are no longer eligible for native flying pursuit or spines.
j=j.replace("!candidate.isAlive() || candidate.isSpectator() || candidate.isCreative()","!candidate.isAlive() || candidate.isSpectator() || candidate.isCreative() || candidate.getTags().contains(\"g63_done\")")
j=j.replace("!victim.isAlive() || victim.isCreative() || victim.isSpectator()","!victim.isAlive() || victim.isCreative() || victim.isSpectator() || victim.getTags().contains(\"g63_done\")")
p.write_text(j)

# v2.6.4 phase C: register four original native hunters.
new64=[
 ("imp","The Imp",.75,1.65,28,.39,4,46,.05),
 ("frost_revenant","The Frost Revenant",1.25,1.65,48,.36,6,48,.25),
 ("dread_sovereign","The Dread Sovereign",1.2,2.6,62,.28,8,48,.35),
 ("abyssal_maw","The Abyssal Maw",1.65,2.0,92,.22,14,40,.8)]
p=java/"Glade.java";j=p.read_text()
anchor64=" private static DeferredHolder<EntityType<?>,EntityType<Hunter>> register("
assert j.count(anchor64)==1
j=j.replace(anchor64,"".join(f' public static final DeferredHolder<EntityType<?>,EntityType<Hunter>> {n.upper()} = register("{n}",{w}f,{h}f);\n' for n,_,w,h,*_ in new64)+anchor64)
anchor64="  e.put(HOLLOW.get(),"
assert j.count(anchor64)==1
j=j.replace(anchor64,"".join(f"  e.put({n.upper()}.get(),Hunter.stats({hp},{spd},{dmg},{follow},{kb}).build());\n" for n,_,w,h,hp,spd,dmg,follow,kb in new64)+anchor64)
p.write_text(j)
p=java/"Client.java";j=p.read_text()
anchor64="  e.registerEntityRenderer(Glade.HOLLOW.get(),"
assert j.count(anchor64)==1
j=j.replace(anchor64,"".join(f"  e.registerEntityRenderer(Glade.{n.upper()}.get(),c->new GeoEntityRenderer<>(c,Glade.{n.upper()}.get()));\n" for n,*_ in new64)+anchor64)
p.write_text(j)
# Original articulated voxel geometry with material-specific packed UVs.
def creature64(name,parts,motion,palette):
    bones64=[]
    atlas64=bytearray(512*512*4);u=v=1;rh=0
    rand64=random.Random("finalstand_"+name)
    for bn,pivot,parent,cubes in parts:
        b={"name":bn,"pivot":pivot,"cubes":[]}
        if parent:b["parent"]=parent
        for o,sz,mat in cubes:
            W,H,D=[int(math.ceil(a)) for a in sz]
            tw=2*(W+D)+2;th=H+D+2
            if u+tw>=512:u=1;v+=rh+1;rh=0
            assert v+th<512,(name,"texture atlas")
            b["cubes"].append({"origin":o,"size":sz,"uv":[u,v]})
            color=palette[mat]
            for yy in range(th-1):
                for xx in range(tw-1):
                    shade=1.1 if yy<D else .78 if xx<D else 1 if xx<D+W else .9
                    noise=0 if mat=="glow" else rand64.randint(-12,12)
                    rgba=[max(0,min(255,int(c*shade+noise))) for c in color]+[255]
                    offset=((v+yy)*512+u+xx)*4;atlas64[offset:offset+4]=bytes(rgba)
            u+=tw+1;rh=max(rh,th)
        bones64.append(b)
    geo64={"format_version":"1.12.0","minecraft:geometry":[{"description":{"identifier":"geometry."+name,"texture_width":512,"texture_height":512,"visible_bounds_width":8,"visible_bounds_height":6,"visible_bounds_offset":[0,1.5,0]},"bones":bones64}]}
    (assets/f"geckolib/models/entity/{name}.geo.json").write_text(json.dumps(geo64))
    anim64={}
    for action,period,scale in [("idle",2.4,.15),("walk",.65,1),("attack",.65,1.5)]:
        tracks={}
        for bn,xyz in motion.items():
            if action=="attack":
                keys={"0.0":[0,0,0],".18":[a*scale for a in xyz],".38":[-a*scale for a in xyz],".65":[0,0,0]}
            else:
                keys={"0.0":[a*scale for a in xyz],str(period/4):[0,0,0],str(period/2):[-a*scale for a in xyz],str(period*3/4):[0,0,0],str(period):[a*scale for a in xyz]}
            tracks[bn]={"rotation":keys}
        anim64[action]={"loop":action!="attack","animation_length":period,"bones":tracks}
    (assets/f"geckolib/animations/entity/{name}.animation.json").write_text(json.dumps({"format_version":"1.8.0","animations":anim64}))
    raw=b"".join(b"\0"+bytes(atlas64[y*512*4:(y+1)*512*4]) for y in range(512))
    (assets/f"textures/entity/{name}.png").write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",512,512,8,6,0,0,0))+chunk(b"IDAT",zlib.compress(raw))+chunk(b"IEND",b""))
def c64(x,y,z,w,h,d,m="skin"):return ([x,y,z],[w,h,d],m)
root64=("root",[0,0,0],None,[])
red64={"skin":(133,39,35),"bone":(56,60,65),"glow":(255,104,42),"shadow":(23,12,17),"plate":(91,26,34)}
blue64={"skin":(25,48,86),"bone":(160,213,221),"glow":(42,240,255),"shadow":(10,18,38),"plate":(43,102,145)}
dark64={"skin":(38,43,49),"bone":(106,118,126),"glow":(28,240,230),"shadow":(12,15,22),"plate":(64,78,89)}
imp64=[root64,("body",[0,10,0],"root",[c64(-4,10,-3,8,9,6),c64(-3,12,-4,6,3,1,"plate")]),("head",[0,19,0],"body",[c64(-4,19,-4,8,7,8),c64(-3,23,-5,2,1,1,"glow"),c64(1,23,-5,2,1,1,"glow"),c64(-5,25,-1,2,5,2,"bone"),c64(3,25,-1,2,5,2,"bone"),c64(-6,29,0,2,2,2,"bone"),c64(4,29,0,2,2,2,"bone")])]
imotion64={"head":[5,8,0],"body":[4,0,0]}
for side,sign in [("left",1),("right",-1)]:
    x=sign*5
    imp64.append((side+"_arm",[x,18,0],"body",[c64(x-1.5,8,-2,3,10,4),c64(x-1.5,6,-2,1,3,2,"bone"),c64(x+.5,6,-2,1,3,2,"bone")]))
    x=sign*2.5
    imp64.append((side+"_leg",[x,10,0],"root",[c64(x-1.5,2,-1,3,8,3),c64(x-2,0,-3,4,3,5,"bone")]))
    x=sign*4
    imp64.append((side+"_wing",[x,17,3],"body",[c64(x if sign>0 else x-7,13,3,7,6,1,"shadow"),c64(x+5 if sign>0 else x-10,10,3,5,5,1,"bone"),c64(x+2 if sign>0 else x-6,9,3,4,4,1,"plate")]))
    imotion64.update({side+"_arm":[sign*32,0,0],side+"_leg":[-sign*38,0,0],side+"_wing":[0,sign*32,sign*12]})
creature64("imp",imp64,imotion64,red64)
# Quadrupedal silhouettes with independent legs, jaws and tails.
def beast64(name,heavy):
    w=8 if heavy else 6;h=10 if heavy else 8;d=20 if heavy else 15
    b=[root64,("body",[0,13,0],"root",[c64(-w,8,-d//2,2*w,h,d),c64(-w+1,8+h,-d//2+2,2*w-2,3,d-4,"plate")]),("head",[0,14,-d//2],"body",[c64(-w+1,12,-d//2-10,2*w-2,9,11,"plate"),c64(-w+2,17,-d//2-11,3,2,1,"glow"),c64(w-5,17,-d//2-11,3,2,1,"glow")]),("jaw",[0,12,-d//2],"head",[c64(-w+1,8,-d//2-11,2*w-2,4,12,"skin")]+[c64(x,12,-d//2-10,1,3,2,"bone") for x in range(-w+2,w-2,2)])]
    motion={"jaw":[28 if heavy else 15,0,0],"head":[8,6,0],"body":[3,0,2]}
    for side,sign in [("left",1),("right",-1)]:
        for end,z in [("front",-d//2+3),("rear",d//2-4)]:
            x=sign*(w-1);n=side+"_"+end+"_leg"
            b.append((n,[x,10,z],"body",[c64(x-2,2,z-2,4,10,4,"bone" if heavy else "skin"),c64(x-3,0,z-4,6,3,6,"plate"),c64(x-2,0,z-5,4,2,1,"glow")]))
            motion[n]=[sign*(1 if end=="front" else -1)*32,0,0]
    for i in range(3 if heavy else 5):
        x=(i-(1 if heavy else 2))*3;n="tail_"+str(i);m=n+"_tip"
        b.append((n,[x,12,d//2],"body",[c64(x-1.5,10,d//2,3,4,9,"plate")]))
        b.append((m,[x,12,d//2+8],n,[c64(x-1,11,d//2+8,2,3,7,"glow")]))
        motion[n]=[8+i*3,(-1)**i*(12+i*4),0];motion[m]=[20,(-1)**i*25,0]
    for i in range(5):
        z=-d//2+2+i*3
        b[1][3].extend([c64(-w-1,9,z,2,h-1,1,"bone"),c64(w-1,9,z,2,h-1,1,"bone"),c64(-1,8+h+2,z,2,3,2,"glow")])
    creature64(name,b,motion,blue64)
beast64("frost_revenant",False)
beast64("abyssal_maw",True)
sov64=[root64,("body",[0,19,0],"root",[c64(-5,14,-3,10,12,6,"shadow")]+[c64(-6,15+i*3,-4,12,2,7,"bone") for i in range(4)])]
sm64={"body":[4,0,3]}
for i,x in enumerate([-8,0,8]):
    n="head_"+str(i)
    sov64.append((n,[x,27,0],"body",[c64(x-3,27,-3,6,7,6,"skin"),c64(x-2,30,-4,1,2,1,"glow"),c64(x+1,30,-4,1,2,1,"glow"),c64(x-3,33,0,1,4,2,"bone"),c64(x+2,33,0,1,4,2,"bone")]))
    sm64[n]=[4+i*2,(-1)**i*16,0]
for side,sign in [("left",1),("right",-1)]:
    for i in range(2):
        x=sign*6;y=23-i*7;n=side+"_arm_"+str(i);m=n+"_forearm"
        sov64.append((n,[x,y,0],"body",[c64(x-1,y-6,-1,2,7,2,"bone")]))
        sov64.append((m,[x,y-6,0],n,[c64(x-1,y-12,-1,2,6,2,"plate"),c64(x-2,y-14,-2,4,3,4,"glow")]))
        sm64[n]=[sign*30,0,sign*25];sm64[m]=[45,0,0]
for i in range(4):
    n="spine_"+str(i);y=14-i*3
    sov64.append((n,[0,y,0],"body" if i==0 else "spine_"+str(i-1),[c64(-1.5,y-3,-1.5,3,3,3,"bone")]))
    sm64[n]=[5,(-1)**i*10,0]
creature64("dread_sovereign",sov64,sm64,dark64)
ll64=json.loads(lang.read_text()) if lang.exists() else {}
for n,label,*_ in new64:ll64["entity.glade."+n]=label
lang.parent.mkdir(parents=True,exist_ok=True);lang.write_text(json.dumps(ll64))
# Add the four new creatures to the staged encounter and existing hunt escalation.
stage64=get("finale/bridge_stage").splitlines()
for i,(n,*_) in enumerate(new64):
    x=282+i*3;z=104+(i%2)*2
    stage64.append(f'summon glade:{n} {x+.5} {-42 if n=="dread_sovereign" else -44} {z+.5} {{Tags:["glade_mob","g64_bridge","g64_wait"],NoAI:1b,PersistenceRequired:1b}}')
put("finale/bridge_stage",stage64)
# Include new types in per-round kill totals.
for i,(n,*_) in enumerate(new64,6):
    put("finale/objectives",get("finale/objectives").strip()+f"\nscoreboard objectives add g63_k{i} minecraft.killed:glade.{n}\nscoreboard objectives add g63_bk{i} dummy")
    put("finale/init",get("finale/init").strip()+f"\nscoreboard players add @a[tag=g63_roster] g63_k{i} 0\nexecute as @a[tag=g63_roster] run scoreboard players operation @s g63_bk{i} = @s g63_k{i}")
    put("finale/snapshot",get("finale/snapshot").strip()+f"\nscoreboard players operation @s g63_dkill += @s g63_k{i}\nscoreboard players operation @s g63_dkill -= @s g63_bk{i}")
# Existing ground AI supplies movement, line-of-sight melee and health bars.
p=java/"Hunter.java";j=p.read_text()
j=j.replace("getType() == Glade.STALKER.get() && target instanceof Player player && !player.hasEffect(MobEffects.DARKNESS)","getType() == Glade.STALKER.get() && target instanceof Player player && !player.hasEffect(MobEffects.DARKNESS)")
anchor64="  return hit;"
assert anchor64 in j
j=j.replace(anchor64,"  if (hit && getType()==Glade.FROST_REVENANT.get() && target instanceof Player frostTarget && !frostTarget.hasEffect(MobEffects.MOVEMENT_SLOWDOWN)) frostTarget.addEffect(new MobEffectInstance(MobEffects.MOVEMENT_SLOWDOWN,45,0,false,false,true));\n"+anchor64,1)
# Sovereign uses the existing collision-aware flying controller; ranged behavior is a later pass.
j=j.replace("getType()==Glade.LURKER.get() || getType()==Glade.ANGEL.get()","getType()==Glade.LURKER.get() || getType()==Glade.ANGEL.get() || getType()==Glade.DREAD_SOVEREIGN.get()")
p.write_text(j)
for n,*_ in new64:
    for kind64,suffix64 in [("models","geo"),("animations","animation")]:
        assert (assets/f"geckolib/{kind64}/entity/{n}.{suffix64}.json").exists()
    assert (assets/f"textures/entity/{n}.png").exists()

# v2.6.4 phase D: native 26.1 API compatibility and combat behavior.
p=java/"Hunter.java";j=p.read_text().replace("getTags().contains(","entityTags().contains(")
# Stop all direct melee damage against completed players and staged hunters.
needle64="if (!hasLineOfSight(target)) return false;"
assert needle64 in j
j=j.replace(needle64,needle64+"\n  if (target.entityTags().contains(\"g63_done\") || entityTags().contains(\"g64_wait\")) return false;")
# Imp: short forward hop only while grounded and pursuing visible prey.
needle64="  super.tick();"
assert needle64 in j
j=j.replace(needle64,needle64+'''
  if (level() instanceof ServerLevel && !entityTags().contains("g64_wait") && getType()==Glade.IMP.get() && onGround() && tickCount%45==0 && getTarget()!=null && hasLineOfSight(getTarget()) && distanceToSqr(getTarget())>4 && distanceToSqr(getTarget())<36) {
   var hop=getTarget().position().subtract(position());
   var horizontal=new net.minecraft.world.phys.Vec3(hop.x,0,hop.z).normalize().scale(.34);
   setDeltaMovement(horizontal.x,.30,horizontal.z);
  }
''',1)
# Limit nonaquatic flight relative to the target and the arena's roofline.
# Final world floor is -45; standard wall top is approximately -33.
needle64="    var offset=prey.position().add(0,aquatic?0.6:1.1,0).subtract(position());"
assert needle64 in j
j=j.replace(needle64,'''    double desiredY=aquatic?prey.getY()+.6:Math.min(prey.getY()+2.2,Math.min(prey.getY()+5.0,-35.5));
    var offset=new net.minecraft.world.phys.Vec3(prey.getX()-getX(),desiredY-getY(),prey.getZ()-getZ());''')
needle64="    if (winterLevel.noCollision(this,getBoundingBox().move(step))) setDeltaMovement(step);"
assert needle64 in j
j=j.replace(needle64,'''    if (!aquatic) {
     double cap=Math.min(prey.getY()+5.0,-35.5);
     double dy=Math.max(-.35,Math.min(.35,step.y));
     if(getY()>cap)dy=-.35;
     else dy=Math.min(dy,cap-getY());
     step=new net.minecraft.world.phys.Vec3(step.x,dy,step.z);
    }
'''+needle64)
# A visible ranged pulse from the Sovereign, only against its visible active target.
needle64="    if (best<4 && tickCount%24==0) doHurtTarget(winterLevel,prey);"
assert needle64 in j
j=j.replace(needle64,'''    if (getType()==Glade.DREAD_SOVEREIGN.get() && best>=16 && best<=144 && tickCount%90==0 && hasLineOfSight(prey)){
     var start=position().add(0,1.2,0);
     var end=prey.getEyePosition();
     for(int i=0;i<=16;i++){
      var at=start.add(end.subtract(start).scale(i/16.0));
      winterLevel.sendParticles(net.minecraft.core.particles.ParticleTypes.SOUL_FIRE_FLAME,at.x,at.y,at.z,2,.08,.08,.08,0);
     }
     prey.hurtServer(winterLevel,damageSources().mobAttack(this),5.0f);
     triggerAnim("motion","strike");
    }
'''+needle64)
p.write_text(j)
# Dedicated side basin preserves the Lurker's water-only movement.
# It is outside the walking lane and does not impose an extra objective.
put("finale/bridge_pool",[
    fill(263,109,271,116,-50,-50,"packed_ice"),
    fill(263,109,271,116,-49,-45,"water"),
    fill(263,109,271,109,-49,-45,"glass"),
    fill(263,116,271,116,-49,-45,"glass"),
    fill(263,110,263,115,-49,-45,"glass"),
    fill(271,110,271,115,-49,-45,"glass")
])
put("build/ring_finish",get("build/ring_finish").replace("scoreboard players set #ready glade 1",call("finale/bridge_pool")+"\nscoreboard players set #ready glade 1"))
put("finale/bridge_stage",get("finale/bridge_stage").strip()+"\n"+'summon glade:lurker 267.5 -47 112.5 {Tags:["glade_mob","g64_bridge","g64_wait"],NoAI:1b,PersistenceRequired:1b}')
# Bridge Lurker uses the dedicated basin bounds, not the original Drowned Temple.
p=java/"Hunter.java";j=p.read_text()
needle64="    if (aquatic && (candidate.getX()<"
lines64=j.splitlines()
found64=0
for i,l in enumerate(lines64):
    if needle64 in l:
        condition=l.split("if (aquatic && (",1)[1].rsplit(")) continue;",1)[0]
        lines64[i]="    if (aquatic && (entityTags().contains(\"g64_bridge\") ? (candidate.getX()<264 || candidate.getX()>271 || candidate.getZ()<110 || candidate.getZ()>116) : ("+condition+"))) continue;"
        found64+=1
assert found64==1,found64
j="\n".join(lines64)+"\n"
# Keep its attack confined to the same pool.
lines64=j.splitlines()
for i,l in enumerate(lines64):
    if "if(victim.getX()<" in l and "continue;" in l:
        cond=l.strip()[3:].rsplit(")continue;",1)[0]
        lines64[i]="       if(entityTags().contains(\"g64_bridge\") ? (victim.getX()<264 || victim.getX()>271 || victim.getZ()<110 || victim.getZ()>116) : ("+cond+"))continue;"
p.write_text("\n".join(lines64)+"\n")
# Add the new ground and flying types to normal hunt escalation as well.
esc64=get("horror/escalate").splitlines()
for i,(n,*_) in enumerate(new64):
    x,z=center(sorted(outer)[(i*137+63)%len(outer)])
    esc64.append(f'execute if score #v24_elapsed glade matches {4800+i*1800} if score #hunt glade matches 1 if score #v24_population glade matches ..29 run summon glade:{n} {x+.5} -44 {z+.5} {{Tags:["glade_mob","glade_patrol"],PersistenceRequired:1b}}')
put("horror/escalate",esc64)

# v2.6.4 integration: 26.1 effect name and concise ceremony presentation.
p=java/"Hunter.java";j=p.read_text().replace("MobEffects.MOVEMENT_SLOWDOWN","MobEffects.SLOWNESS")
p.write_text(j)
# Render the registered host by the creator name; preserve other usernames and ties.
def award_names64():
    return [{"selector":"@a[tag=g63_award,tag=!glade_host]","separator":{"text":", "}},{"selector":"@a[tag=g63_award,tag=glade_host]","separator":{"text":", "}}]
# Use per-winner chat lines to avoid ambiguous separators when a selector is empty.
for n in [f"finale/award_{i}" for i in range(7)]+[f"finale/extra_{i}" for i in range(3)]+[f"finale/order_{i}" for i in range(2)]:
    lines=get(n).splitlines()
    display=[]
    for l in lines:
        if " run tellraw " in l or " run title " in l and " subtitle " in l:
            continue
        if l.startswith("title ") and " subtitle " in l:continue
        display.append(l)
    # Conditional host-only versus other-only subtitle; ties are detailed in chat.
    display += [
        "execute if entity @a[tag=g63_award,tag=glade_host] run title @a[tag=g63_roster] subtitle "+msg("dashfx_","white"),
        "execute unless entity @a[tag=g63_award,tag=glade_host] if entity @a[tag=g63_award] run title @a[tag=g63_roster] subtitle "+json.dumps({"selector":"@a[tag=g63_award]"}),
        "execute as @a[tag=g63_award,tag=!glade_host] run tellraw @a[tag=g63_roster] "+json.dumps([{"selector":"@s"},{"text":" — "},{"score":{"name":"#g63_best","objective":"glade"}}]),
        "execute if entity @a[tag=g63_award,tag=glade_host] run tellraw @a[tag=g63_roster] "+json.dumps([{"text":"dashfx_ — "},{"score":{"name":"#g63_best","objective":"glade"}}])
    ]
    # Send subtitles before the title, ensuring the displayed title uses the current subtitle.
    title64=[l for l in display if " title " in l and " subtitle " not in l and "title @a" in l]
    display=[l for l in display if l not in title64]+title64
    put(n,display)
# Keep the special death award's requested flavor.
put("finale/award_0",get("finale/award_0").strip()+"\nexecute if score #g63_best glade matches 1.. run tellraw @a[tag=g63_roster] "+msg("The Unfortunate Soul — At least you were consistent.","gold"))
# Explicitly protect staged mobs against gravity until the formation is released.
put("finale/bridge_stage",get("finale/bridge_stage").replace("NoAI:1b,PersistenceRequired","NoAI:1b,NoGravity:1b,PersistenceRequired"))
put("finale/bridge_release",get("finale/bridge_release").replace("{NoAI:0b}","{NoAI:0b,NoGravity:0b}"))

# v2.6.5 phase A: independent, monotonic final encounter state.
# Use guarded entry functions and unconditionally set the latch before spawning.
# State 0 = dormant, 1 = waiting, 2 = released, 3 = ended.
put("finale/bridge_stage",[
    "execute unless score #keys glade matches 4 run return 0",
    "execute if score #stand65 glade matches 1.. run return 0",
    "scoreboard players set #stand65 glade 1",
    "scoreboard players set #stand64 glade 1",
    "forceload add 253 96 347 111",
    "forceload add 288 80 335 95",
    "forceload add 288 112 335 127",
    call("finale/bridge_spawn_once")
])
formation65=[
 ("griever",258,104),("stalker",264,106),("hollow",275,104),
 ("krampus",292,105),("imp",298,101),("frost_revenant",309,107),
 ("abyssal_maw",331,105),("stalker",300,95),("imp",316,115),
 ("griever",326,99),("hollow",338,108),("krampus",335,95)]
spawn65=[]
for kind,x,z in formation65:
    # Do not summon inside a decorative tree, column or solid terrain.
    spawn65.append(f'execute if block {x} -44 {z} air if block {x} -43 {z} air unless block {x} -45 {z} air run summon glade:{kind} {x+.5} -44 {z+.5} {{Tags:["glade_mob","g64_bridge","g64_wait"],NoAI:1b,NoGravity:1b,PersistenceRequired:1b}}')
put("finale/bridge_spawn_once",spawn65)
release65=get("finale/bridge_release").splitlines()
put("finale/bridge_release",[
    "execute unless score #stand65 glade matches 1 run return 0",
    "scoreboard players set #stand65 glade 2",
    *release65
])
# Escape function may be invoked from relays, trial completion, or direct commands.
# Independently guard it rather than trusting every caller.
put("round/escape",[
    "execute unless score #keys glade matches 4 run return 0",
    "execute if score #escape glade matches 1.. run return 0",
    "scoreboard players set #escape glade 1",
    "tellraw @a[tag=glade_runner] "+msg("The east gate is open. The Final Stand awaits.","gold"),
    call("finale/bridge_stage")
])
rt65=get("round/tick").splitlines()
rt65=[l for l in rt65 if "run function glade:finale/bridge_release" not in l]
rt65 += [
    "execute if score #keys glade matches 4 unless score #stand65 glade matches 1.. run function glade:finale/bridge_stage",
    "execute if score #stand65 glade matches 1 if entity @a[tag=glade_runner,x=241,y=-49,z=94,dx=22,dy=15,dz=22] run function glade:finale/bridge_release"
]
put("round/tick",rt65)
# Only a new round can clear the latch. Ending a round cannot re-arm the finale.
put("round/init",get("round/init").strip()+"\nscoreboard players set #stand65 glade 0")
for n in ["finale/start","stop","round/dawn","round/win"]:
    put(n,get(n).strip()+"\nscoreboard players set #stand65 glade 3\nkill @e[tag=g64_bridge]")
# Remove the bridge-only pool; Lurker remains exclusive to its original trial.
put("build/ring_finish",[l for l in get("build/ring_finish").splitlines() if "function glade:finale/bridge_pool" not in l])
# Reset old pool geometry when rebuilding an earlier version.
put("finale/bridge_pool",[
    fill(263,109,271,116,-49,-45,"air")
])
put("build/ring_finish",get("build/ring_finish").replace("scoreboard players set #ready glade 1",call("finale/bridge_pool")+"\nscoreboard players set #ready glade 1"))
# No repetitive palace-boundary teleport loop: prevent hunters from attacking
# players in the protected nave, with a modest outward push only at the entrance.
rt65=get("round/tick").splitlines()
rt65=[l for l in rt65 if not ("tp @e[tag=glade_mob" in l and "342.5 -44 105.5" in l)]
put("round/tick",rt65)
p=java/"Hunter.java";j=p.read_text()
needle65='if (!hasLineOfSight(target)) return false;'
assert needle65 in j
j=j.replace(needle65,needle65+"\n  if (target.getX()>=350 && target.getX()<=393 && target.getZ()>=94 && target.getZ()<=116) return false;")
j=j.replace("if (!candidate.isAlive() || candidate.isSpectator()", "if (candidate.getX()>=350 && candidate.getX()<=393 && candidate.getZ()>=94 && candidate.getZ()<=116) continue;\n    if (!candidate.isAlive() || candidate.isSpectator()")
p.write_text(j)
for p in [Path("build.gradle"),Path("src/main/resources/META-INF/neoforge.mods.toml")]:
    p.write_text(p.read_text().replace("2.6.4-alpha","2.6.5-alpha"))

# v2.6.5 phase B: bounded, player-scaled roaming hunter population.
# Count loaded roaming hunters separately from scripted encounters and finale.
# Retire remote roaming hunters when they next load, before they can accumulate.
roaming65=["griever","stalker","hollow","krampus","imp","frost_revenant","abyssal_maw","dread_sovereign"]
put("horror/spawn",["difficulty normal","scoreboard players set #spawn65 glade 0",call("winter/encounters"),call("horror/population65"),call("horror/released")])
put("winter/encounters",[l for l in get("winter/encounters").splitlines() if "summon " not in l and "glade_aquatic" not in l and "glade_krampus" not in l])
put("horror/escalate",[
    "scoreboard players add #v24_elapsed glade 1",
    "scoreboard players remove #horror_wait glade 1",
    "execute if score #horror_wait glade matches ..0 run function glade:horror/random_event",
    "execute if score #hunt glade matches 1 run scoreboard players remove #spawn65 glade 1",
    "execute if score #hunt glade matches 1 if score #spawn65 glade matches ..0 run function glade:horror/population65"
])
put("round/init",get("round/init").strip()+"\nscoreboard players set #spawn65 glade 0")
put("horror/population65",[
    "scoreboard players set #spawn65 glade 40",
    "execute store result score #players65 glade if entity @a[tag=glade_runner,gamemode=!spectator,gamemode=!creative]",
    "scoreboard players set #five65 glade 5",
    "scoreboard players operation #target65 glade = #players65 glade",
    "scoreboard players operation #target65 glade *= #five65 glade",
    "execute if score #target65 glade matches 61.. run scoreboard players set #target65 glade 60",
    "execute as @e[tag=g65_roamer] at @s unless entity @a[tag=glade_runner,distance=..100] run kill @s",
    "execute store result score #count65 glade if entity @e[tag=g65_roamer]",
    "execute if score #count65 glade < #target65 glade as @a[tag=glade_runner,gamemode=!spectator,gamemode=!creative,sort=random,limit=1] at @s run function glade:horror/choose65"
])
# Try up to six random offsets around a runner, without forcing chunks.
# Terrain checks reject blocked cells, unsafe districts and unoccupied chunks.
put("horror/choose65",[
    "scoreboard players set #placed65 glade 0",
    *[f"execute if score #placed65 glade matches 0 run function glade:horror/attempt65" for _ in range(6)]
])
offsets65=[(x,z) for x in range(-42,43,7) for z in range(-42,43,7) if 20<=math.hypot(x,z)<=44]
put("horror/attempt65",[
    f"execute store result score #offset65 glade run random value 0..{len(offsets65)-1}",
    *[f"execute if score #offset65 glade matches {i} positioned ~{x} -44 ~{z} run function glade:horror/check65" for i,(x,z) in enumerate(offsets65)]
])
# Exclude the entire village and every temporary sanctuary footprint.
checks65=["execute unless entity @a[tag=glade_runner,distance=..64] run return 0",
    "execute if entity @a[distance=..16] run return 0",
    "execute if entity @e[tag=g65_roamer,distance=..6] run return 0",
    "execute unless block ~ ~ ~ air run return 0",
    "execute unless block ~ ~1 ~ air run return 0",
    "execute unless block ~ ~2 ~ air run return 0",
    "execute if block ~ ~-1 ~ air run return 0",
    "execute if block ~ ~-1 ~ lava run return 0",
    "execute if block ~ ~-1 ~ water run return 0"]
# Position tests use a temporary marker, never the executing player's location.
checks65 += ["summon minecraft:marker ~ ~ ~ {Tags:[\"g65_spawn_probe\"]}",
    "execute as @e[type=minecraft:marker,tag=g65_spawn_probe,distance=..1,limit=1] at @s run function glade:horror/validate65",
    "kill @e[type=minecraft:marker,tag=g65_spawn_probe,distance=..1]"]
put("horror/check65",checks65)
validate65=["execute unless entity @s[x=-40,y=-44,z=-40,dx=290,dy=0,dz=290] run return 0",
    "execute if entity @s[x=77,y=-44,z=77,dx=56,dy=0,dz=56] run return 0",
    f"execute if entity @s[x={tx-1},y=-44,z={tz-1},dx={TX-tx+2},dy=0,dz={TZ-tz+2}] run return 0"]
for sh in shelters:
    x,z,X,Z=bounds(sh)
    validate65.append(f"execute if entity @s[x={x-2},y=-44,z={z-2},dx={X-x+4},dy=0,dz={Z-z+4}] run return 0")
validate65 += [f"execute store result score #kind65 glade run random value 0..{len(roaming65)-1}"]
for i,n in enumerate(roaming65):
    validate65.append(f'execute if score #kind65 glade matches {i} run summon glade:{n} ~ ~ ~ {{Tags:["glade_mob","g65_roamer"],PersistenceRequired:1b}}')
validate65 += ["scoreboard players set #placed65 glade 1","effect give @e[tag=g65_roamer,distance=..3] fire_resistance infinite 0 true"]
put("horror/validate65",validate65)
# Water breathing plus an explicit submerged spawn pocket fixes suffocation
# and avoids the original pillar-adjacent spawn point.
sx65,sz65=ax+5,az+5
sy65=-53
put("winter/lurker_spawn",[
    "execute if score #lurker_spawned glade matches 1 run return 0",
    "execute if entity @e[tag=glade_aquatic] run return 0",
    f"execute unless block {sx65} {sy65} {sz65} water run return 0",
    f"execute unless block {sx65} {sy65+1} {sz65} water run return 0",
    f'summon glade:lurker {sx65+.5} {sy65} {sz65+.5} {{Tags:["glade_mob","glade_aquatic"],PersistenceRequired:1b,Air:300s}}',
    "effect give @e[tag=glade_aquatic] water_breathing infinite 0 true",
    "scoreboard players set #lurker_spawned glade 1"
])
put("winter/cistern",get("winter/cistern").strip()+"\n"+fill(sx65-1,sz65-1,sx65+1,sz65+1,sy65-1,sy65+2,"water"))
put("winter/aquatic_tick",[
    f"execute as @a[tag=glade_runner,x={ax},y=-56,z={az},dx={bx-ax},dy=12,dz={bz-az}] at @s if block ~ ~ ~ water run effect give @s dolphins_grace 2 0 true",
    "execute if score #trial_lock glade matches 1 if score #lurker_spawned glade matches 0 run function glade:winter/lurker_spawn",
    "effect give @e[tag=glade_aquatic] water_breathing 5 0 true",
    f"execute as @e[tag=glade_aquatic] at @s unless block ~ ~ ~ water run tp @s {sx65+.5} {sy65} {sz65+.5}"
])
# Loot tables: a guaranteed supply roll plus a less frequent equipment roll.
lootroot65=root.parent/"loot_table"
def entry65(name,weight=1,count=None):
    e={"type":"minecraft:item","name":"minecraft:"+name,"weight":weight}
    if count:e["functions"]=[{"function":"minecraft:set_count","count":{"type":"minecraft:uniform","min":count[0],"max":count[1]}}]
    return e
def table65(path,pools,kind):
    f=lootroot65/(path+".json");f.parent.mkdir(parents=True,exist_ok=True)
    f.write_text(json.dumps({"type":"minecraft:"+kind,"pools":pools}))
def pool65(items,rolls=1):
    return {"rolls":rolls,"entries":items}
common65=[entry65("cooked_beef",5,(3,7)),entry65("cooked_chicken",4,(3,7)),entry65("arrow",5,(8,20)),entry65("baked_potato",4,(4,9)),entry65("golden_apple",2)]
gear65=[entry65("iron_sword",5),entry65("iron_axe",3),entry65("iron_chestplate",3),entry65("iron_leggings",3),entry65("shield",4),entry65("bow",3),entry65("crossbow",2),entry65("diamond_sword",1),entry65("diamond_chestplate",1),entry65("golden_apple",4,(1,2))]
table65("chests/winter_supply",[pool65(common65,2),pool65(gear65)],"chest")
for kind in ["griever","stalker","hollow","krampus","lurker","angel","imp","frost_revenant","dread_sovereign","abyssal_maw"]:
    rare=kind in ("hollow","krampus","abyssal_maw","dread_sovereign")
    table65("entities/"+kind,[pool65(common65),pool65(gear65+[{"type":"minecraft:empty","weight":8 if rare else 35}])],"entity")
# Assign the random loot table to the existing thirty caches without moving them.
for f in (root/"build").glob("loot62_*.mcfunction"):
    t=f.read_text()
    t=re.sub(r'barrel\{Items:.*\}', 'barrel{LootTable:"glade:chests/winter_supply"}',t)
    f.write_text(t)
# Refill once per round, only when each cache chunk is loaded, to avoid
# permanently keeping all cache chunks active or granting repeated loot.
put("round/init",get("round/init").strip()+"\nscoreboard players add #loot_round65 glade 1")
refresh65=[]
for i,(a,b) in enumerate(chosen62):
    x,z=a*7+3,b*7+3
    n=f"loot/refill_{i}"
    put(n,[f'data merge block {x} -44 {z} {{Items:[],LootTable:"glade:chests/winter_supply"}}',f"scoreboard players operation #cache65_{i} glade = #loot_round65 glade"])
    refresh65.append(f"execute unless score #cache65_{i} glade = #loot_round65 glade if block {x} -44 {z} barrel run function glade:{n}")
put("loot/refill",refresh65)
put("horror/population65",get("horror/population65").strip()+"\n"+call("loot/refill"))

# v2.6.5 phase C: compact original ceremony typography.
# A custom bitmap face replaces vanilla's oversized title glyphs without
# changing the player's global GUI scale. The face is authored here, not copied.
glyph65={
"A":["010","101","111","101","101"],"B":["110","101","110","101","110"],
"C":["011","100","100","100","011"],"D":["110","101","101","101","110"],
"E":["111","100","110","100","111"],"F":["111","100","110","100","100"],
"G":["011","100","101","101","011"],"H":["101","101","111","101","101"],
"I":["111","010","010","010","111"],"J":["001","001","001","101","010"],
"K":["101","101","110","101","101"],"L":["100","100","100","100","111"],
"M":["101","111","111","101","101"],"N":["110","101","101","101","101"],
"O":["010","101","101","101","010"],"P":["110","101","110","100","100"],
"Q":["010","101","101","111","011"],"R":["110","101","110","101","101"],
"S":["011","100","010","001","110"],"T":["111","010","010","010","010"],
"U":["101","101","101","101","111"],"V":["101","101","101","101","010"],
"W":["101","101","111","111","101"],"X":["101","101","010","101","101"],
"Y":["101","101","010","010","010"],"Z":["111","001","010","100","111"],
"0":["111","101","101","101","111"],"1":["010","110","010","010","111"],
"2":["110","001","010","100","111"],"3":["110","001","010","001","110"],
"4":["101","101","111","001","001"],"5":["111","100","110","001","110"],
"6":["011","100","110","101","010"],"7":["111","001","010","010","010"],
"8":["010","101","010","101","010"],"9":["010","101","011","001","110"],
"?":["110","001","010","000","010"],"!":["010","010","010","000","010"],
"+":["000","010","111","010","000"],"'":["010","010","000","000","000"],
",":["000","000","000","010","100"],".":["000","000","000","000","010"],
":":["000","010","000","010","000"],"-":["000","000","111","000","000"]}
chars65="".join(glyph65)
# 3x5 glyphs with a transparent separator column. Title renderer magnifies
# them, but their total width is less than half of vanilla title typography.
w65=len(chars65)*4;h65=5;pixels65=bytearray(w65*h65*4)
for i,c in enumerate(chars65):
    for y,row in enumerate(glyph65[c]):
        for x,on in enumerate(row):
            if on=="1":
                p65=(y*w65+i*4+x)*4;pixels65[p65:p65+4]=bytes([255,255,255,255])
fonttex65=assets/"textures/font/ceremony.png";fonttex65.parent.mkdir(parents=True,exist_ok=True)
raw65=b"".join(b"\0"+bytes(pixels65[y*w65*4:(y+1)*w65*4]) for y in range(h65))
fonttex65.write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",w65,h65,8,6,0,0,0))+chunk(b"IDAT",zlib.compress(raw65))+chunk(b"IEND",b""))
font65=assets/"font/ceremony.json";font65.parent.mkdir(parents=True,exist_ok=True)
font65.write_text(json.dumps({"providers":[{"type":"space","advances":{" ":2}},{"type":"bitmap","file":"glade:font/ceremony.png","height":5,"ascent":5,"chars":[chars65]}]}))
# Short, readable on-screen labels; full descriptions go to chat.
def ceremony65(label,color="gold"):
    label=label.upper()
    assert all(c in glyph65 or c==" " for c in label),label
    assert len(label)<=25,label
    return json.dumps({"text":label,"font":"glade:ceremony","color":color})
roles65={1:("HUNT COMPLETE","THE GLADE"),100:("CREATED BY","dashfx_"),180:("PRODUCED BY","dashfx_"),260:("DIRECTED BY","dashfx_"),340:("WORLD DESIGN","dashfx_"),420:("EXECUTIVE PRODUCER","dashfx_"),500:("BAD DECISIONS DEPT","dashfx_"),580:("HUMAN RESOURCES","dashfx_"),1500:("THANK YOU","A dashfx_ production."),1900:("200+ FOLLOWERS","Thank you for the support!"),2000:("HAPPY HOLIDAYS!","From dashfx_ and THE LOOP")}
for t,(head,sub) in roles65.items():
    put(f"finale/slide_{t}",["title @a[tag=g63_roster] subtitle "+msg(sub,"white"),"title @a[tag=g63_roster] title "+ceremony65(head,"green" if t==2000 else "gold"),sound("block.note_block.chime","@a[tag=g63_roster]",.7,1)])
awards65=[
("award_0","THE NAUGHTY LIST","Most deaths","Even Krampus started feeling bad."),
("award_1","SANTAS PUNCHING BAG","Most damage taken","You really took one for the team."),
("award_2","VIOLENT NIGHT","Most damage dealt","Silent night was never an option."),
("award_3","DASHING IN THE SNOW","Longest walk (cm)","Did you get your steps in?"),
("award_4","SLEIGH CRASH","Longest fall (cm)","Reindeer not included."),
("award_5","PRESENT INSPECTOR","Most barrel openings","Santa noticed the missing gifts."),
("award_6","CHRISTMAS MIRACLE","Fewest deaths","Somehow still on the nice list."),
("extra_0","KRAMPUS NIGHTMARE","Most monsters killed","Even the monsters checked under their beds."),
("extra_1","THE GIFT GOBLIN","Most unique caches","Sharing is apparently optional."),
("extra_2","NORTH POLE EMPLOYEE","Most relay assists","Employee of the month. No paid time off."),
("order_0","SLEIGH SPEEDRUNNER","First to finish","Rudolph could not keep up."),
("order_1","FASHIONABLY FROZEN","Last to finish","At least you made an entrance.")]
for suffix,heading,metric,joke in awards65:
    n="finale/"+suffix
    # Keep existing ranking and frozen-stat logic; replace only presentation.
    logic=[l for l in get(n).splitlines() if "title @a" not in l and "tellraw @a" not in l]
    cond="if entity @a[tag=g63_award]"
    # Skip zero-value high awards; allow legitimate zero-death low awards.
    if suffix not in ("award_6","order_0","order_1"):cond+=" if score #g63_best glade matches 1.."
    logic += [
        f"execute {cond} run title @a[tag=g63_roster] subtitle "+msg(metric,"aqua"),
        f"execute {cond} run title @a[tag=g63_roster] title "+ceremony65(heading),
        f"execute {cond} run tellraw @a[tag=g63_roster] "+msg(heading+" | "+metric,"gold"),
        f"execute {cond} as @a[tag=g63_award,tag=!glade_host] run tellraw @a[tag=g63_roster] "+json.dumps([{"selector":"@s","color":"white"},{"text":" — ","color":"gray"},{"score":{"name":"#g63_best","objective":"glade"},"color":"aqua"}]),
        f"execute {cond} if entity @a[tag=g63_award,tag=glade_host] run tellraw @a[tag=g63_roster] "+json.dumps([{"text":"dashfx_ — ","color":"white"},{"score":{"name":"#g63_best","objective":"glade"},"color":"aqua"}]),
        f"execute {cond} run tellraw @a[tag=g63_roster] "+msg(joke,"gray"),
        f"execute {cond} run "+sound("block.note_block.chime","@a[tag=g63_roster]",.7,1)]
    put(n,logic)
# Preserve award timing, palette and final return, but compact the return title.
put("finale/return",get("finale/return").replace(msg("Try Again?","red"),ceremony65("TRY AGAIN?","red")))
# Keep the literal mixed-case phrase for existing smoke test and chat readability.
put("finale/return",get("finale/return").replace("tag @a remove g63_roster","tellraw @a[tag=g63_roster] "+msg("Try Again?","red")+"\ntag @a remove g63_roster"))

# v2.6.5 phase D: native player-death mimic event.
# Use an ordinary zombie for the first integration pass, with an owner marker
# and a synchronized head profile. Full player-skin body rendering is separate.
p=java/"Glade.java";j=p.read_text()
anchor65="bus.addListener(this::attributes);"
assert j.count(anchor65)==1
j=j.replace(anchor65,anchor65+" net.neoforged.neoforge.common.NeoForge.EVENT_BUS.addListener(Mimics::onDeath);")
p.write_text(j)
(java/"Mimics.java").write_text('''package glade;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.server.level.ServerLevel;
import net.neoforged.neoforge.event.entity.living.LivingDeathEvent;
public final class Mimics {
 private Mimics(){}
 public static void onDeath(LivingDeathEvent event){
  if (!(event.getEntity() instanceof ServerPlayer victim)) return;
  if (!(victim.level() instanceof ServerLevel level)) return;
  if (!victim.entityTags().contains("glade_runner") || victim.entityTags().contains("g63_done")) return;
  if (!(event.getSource().getEntity() instanceof Hunter killer)) return;
  if (!killer.entityTags().contains("glade_mob")) return;
  double x=victim.getX(),y=victim.getY(),z=victim.getZ();
  if (x>=77 && x<=133 && z>=77 && z<=133) return;
  if (x>=350 && x<=393 && z>=94 && z<=116) return;
  String owner="m66_"+victim.getUUID().toString().replace("-","");
  String name=victim.getGameProfile().name();
  if (!name.matches("[A-Za-z0-9_]{1,16}")) return;
  String pos=x+" "+y+" "+z;
  var server=level.getServer();
  var source=server.createCommandSourceStack().withLevel(level).withSuppressedOutput();
  // A per-owner capped scoreboard is reset on round start. The native
  // command uses the validated game profile name only, never arbitrary text.
  server.getCommands().performPrefixedCommand(source,"scoreboard players add "+owner+" glade 0");
  String command="execute if score #state glade matches 1 if score "+owner+" glade matches ..1 positioned "+pos+" run function glade:mimic/spawn with storage glade:mimic data";
  // The storage object is populated and consumed synchronously on the server.
  server.getCommands().performPrefixedCommand(source,"data modify storage glade:mimic data set value {owner:\\""+owner+"\\",name:\\""+name+"\\"}");
  server.getCommands().performPrefixedCommand(source,command);
 }
}
''')
# Macro values are restricted to UUID-derived and validated Minecraft names.
put("mimic/spawn",[
    "$summon minecraft:zombie ~ ~ ~ {Tags:[\"glade_mob\",\"g65_mimic\",\"$(owner)\",\"g65_new_mimic\"],PersistenceRequired:1b,CanPickUpLoot:0b,CustomNameVisible:0b,IsBaby:0b}",
    "attribute @e[type=zombie,tag=g65_new_mimic,limit=1,sort=nearest] minecraft:max_health base set 10",
    "attribute @e[type=zombie,tag=g65_new_mimic,limit=1,sort=nearest] minecraft:armor base set 0",
    "data modify entity @e[type=zombie,tag=g65_new_mimic,limit=1,sort=nearest] Health set value 10.0f",
    '$item replace entity @e[type=zombie,tag=g65_new_mimic,limit=1,sort=nearest] armor.head with minecraft:player_head[minecraft:profile={name:"$(name)"}]',
    "item replace entity @e[type=zombie,tag=g65_new_mimic,limit=1,sort=nearest] armor.chest with air",
    "item replace entity @e[type=zombie,tag=g65_new_mimic,limit=1,sort=nearest] armor.legs with air",
    "item replace entity @e[type=zombie,tag=g65_new_mimic,limit=1,sort=nearest] armor.feet with air",
    "item replace entity @e[type=zombie,tag=g65_new_mimic,limit=1,sort=nearest] weapon.mainhand with air",
    "item replace entity @e[type=zombie,tag=g65_new_mimic,limit=1,sort=nearest] weapon.offhand with air",
    "data merge entity @e[type=zombie,tag=g65_new_mimic,limit=1,sort=nearest] {DropChances:{head:0.0f}}",
    "tag @e[tag=g65_new_mimic] remove g65_new_mimic",
    "$scoreboard players add $(owner) glade 1"
])
# The cap counts spawned mimics per player per round, not just currently alive.
# A conservative global cap is independent of the per-player cap.
put("mimic/spawn",["execute store result score #mimic_count65 glade if entity @e[tag=g65_mimic]","execute if score #mimic_count65 glade matches 20.. run return 0",*get("mimic/spawn").splitlines()])
# Use a dedicated objective for round-local per-owner counters.
p=java/"Mimics.java";j=p.read_text().replace('"+owner+" glade 0"','"+owner+" g65_mimics 0"').replace('"+owner+" glade matches ..1','"+owner+" g65_mimics matches ..1')
p.write_text(j)
put("mimic/spawn",get("mimic/spawn").replace("$(owner) glade 1","$(owner) g65_mimics 1"))
put("round/init",get("round/init").strip()+"\nscoreboard objectives add g65_mimics dummy\nscoreboard players reset * g65_mimics\nkill @e[tag=g65_mimic]")
for n in ["stop","round/dawn","round/win","finale/start"]:
    put(n,get(n).strip()+"\nkill @e[tag=g65_mimic]")

# v2.6.5 phase E: dedicated zombie-derived mimic, synchronized profile carrier.
# The head item is used as an internal profile carrier, hidden by the renderer.
p=java/"Glade.java";j=p.read_text()
anchor65=" private static DeferredHolder<EntityType<?>,EntityType<Hunter>> register("
assert anchor65 in j
j=j.replace(anchor65,''' public static final DeferredHolder<EntityType<?>,EntityType<net.minecraft.world.entity.monster.zombie.Zombie>> MIMIC = TYPES.registerEntityType("mimic",net.minecraft.world.entity.monster.zombie.Zombie::new,MobCategory.MONSTER,b->b.sized(.6f,1.95f).fireImmune());
'''+anchor65)
anchor65="  e.put(HOLLOW.get(),"
assert anchor65 in j
j=j.replace(anchor65,"  e.put(MIMIC.get(),net.minecraft.world.entity.monster.zombie.Zombie.createAttributes().build());\n"+anchor65)
p.write_text(j)
# Minecraft's normal zombie renderer supplies walking and attack motion.
# Its render state carries the resolved texture and the matching model type.
(java/"MimicRenderer.java").write_text('''package glade;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.entity.EntityRendererProvider;
import net.minecraft.client.renderer.entity.HumanoidMobRenderer;
import net.minecraft.client.renderer.entity.state.HumanoidRenderState;
import net.minecraft.client.model.player.PlayerModel;
import net.minecraft.client.model.geom.ModelLayers;
import net.minecraft.resources.Identifier;
import net.minecraft.world.entity.monster.zombie.Zombie;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.core.component.DataComponents;
import net.minecraft.client.resources.DefaultPlayerSkin;
public final class MimicRenderer extends HumanoidMobRenderer<Zombie,MimicRenderer.State,PlayerModel> {
 public static final class State extends HumanoidRenderState {
  public Identifier skin=DefaultPlayerSkin.getDefaultTexture();
 }
 public MimicRenderer(EntityRendererProvider.Context context){
  super(context,new PlayerModel(context.bakeLayer(ModelLayers.PLAYER),false),.45f);
 }
 @Override public State createRenderState(){return new State();}
 @Override public Identifier getTextureLocation(State state){return state.skin;}
 @Override public void extractRenderState(Zombie entity,State state,float partialTick){
  super.extractRenderState(entity,state,partialTick);
  state.skin=DefaultPlayerSkin.getDefaultTexture();
  var profile=entity.getItemBySlot(EquipmentSlot.HEAD).get(DataComponents.PROFILE);
  if(profile!=null){
   var connection=Minecraft.getInstance().getConnection();
   if(connection!=null){
    var info=connection.getPlayerInfo(profile.name().orElse(""));
    if(info!=null)state.skin=info.getSkin().body().texturePath();
   }
  }
 }
}
''')
p=java/"Client.java";j=p.read_text()
anchor65="  e.registerEntityRenderer(Glade.HOLLOW.get(),"
assert anchor65 in j
j=j.replace(anchor65,"  e.registerEntityRenderer(Glade.MIMIC.get(),MimicRenderer::new);\n"+anchor65)
p.write_text(j)
put("mimic/spawn",get("mimic/spawn").replace("minecraft:zombie","glade:mimic").replace("type=zombie","type=glade:mimic"))
# Count living copies instead of limiting lifetime deaths; preserve global cap.
p=java/"Mimics.java";j=p.read_text()
j=j.replace('if score "+owner+" g65_mimics matches ..1','if score "+owner+" g65_mimics matches ..1')
anchor65='  String command="execute if score'
assert anchor65 in j
j=j.replace(anchor65,'  server.getCommands().performPrefixedCommand(source,"execute store result score "+owner+" g65_mimics if entity @e[type=glade:mimic,tag="+owner+"]");\n'+anchor65)
p.write_text(j)
# Never drop the profile carrier, and never turn into a drowned.
put("mimic/spawn",get("mimic/spawn").replace("IsBaby:0b","IsBaby:0b,DrownedConversionTime:-1"))
# Preserve human-readable language entries without a visible custom name.
ll65=json.loads(lang.read_text());ll65["entity.glade.mimic"]="Mimic";lang.write_text(json.dumps(ll65))

# v2.6.5 phase F2: use the exact AvatarRenderState generic required by
# PlayerModel, and a renderer without the zombie equipment/head layers.
(java/"MimicRenderer.java").write_text('''package glade;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.entity.EntityRendererProvider;
import net.minecraft.client.renderer.entity.HumanoidMobRenderer;
import net.minecraft.client.renderer.entity.LivingEntityRenderer;
import net.minecraft.client.renderer.entity.state.AvatarRenderState;
import net.minecraft.client.model.player.PlayerModel;
import net.minecraft.client.model.geom.ModelLayers;
import net.minecraft.resources.Identifier;
import net.minecraft.world.entity.monster.zombie.Zombie;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.core.component.DataComponents;
import net.minecraft.client.resources.DefaultPlayerSkin;
public final class MimicRenderer extends LivingEntityRenderer<Zombie,AvatarRenderState,PlayerModel> {
 private final PlayerModel wide,slim;
 private final java.util.Map<String,net.minecraft.world.entity.player.PlayerSkin> skins=new java.util.HashMap<>();
 public MimicRenderer(EntityRendererProvider.Context context){
  super(context,new PlayerModel(context.bakeLayer(ModelLayers.PLAYER),false),.45f);
  wide=model;
  slim=new PlayerModel(context.bakeLayer(ModelLayers.PLAYER_SLIM),true);
 }
 @Override public AvatarRenderState createRenderState(){return new AvatarRenderState();}
 @Override public Identifier getTextureLocation(AvatarRenderState state){return state.skin.body().texturePath();}
 @Override protected boolean shouldShowName(Zombie entity,double distance){return false;}
 @Override public void extractRenderState(Zombie entity,AvatarRenderState state,float partialTick){
  super.extractRenderState(entity,state,partialTick);
  HumanoidMobRenderer.extractHumanoidRenderState(entity,state,partialTick,itemModelResolver);
  state.skin=DefaultPlayerSkin.getDefaultSkin();
  var profile=entity.getItemBySlot(EquipmentSlot.HEAD).get(DataComponents.PROFILE);
  if(profile!=null){
   String name=profile.name().orElse("");
   var connection=Minecraft.getInstance().getConnection();
   if(connection!=null){
    var info=connection.getPlayerInfo(name);
    if(info!=null)skins.put(name,info.getSkin());
   }
   state.skin=skins.getOrDefault(name,state.skin);
  }
  state.showHat=true;state.showJacket=true;state.showLeftPants=true;state.showRightPants=true;
  state.showLeftSleeve=true;state.showRightSleeve=true;state.showCape=false;
 }
 @Override public void submit(AvatarRenderState state,com.mojang.blaze3d.vertex.PoseStack pose,net.minecraft.client.renderer.SubmitNodeCollector collector,net.minecraft.client.renderer.state.level.CameraRenderState camera){
  model=state.skin.model().name().equals("SLIM")?slim:wide;
  super.submit(state,pose,collector,camera);
 }
}
''')
# v2.6.6 phase A: collision-box flight ceiling, ranged casting, mimic infection.
p=java/"Hunter.java";j=p.read_text()
# Enforce ceiling before movement as well as after vanilla physics, including idle.
# Wall coordinates are elevated by 16 during generation: final walls end at -33, with top plane -32. Keep one block of clearance.
anchor66="  super.tick();"
assert anchor66 in j
j=j.replace(anchor66,'''  boolean ceiling66=getType()==Glade.ANGEL.get() || getType()==Glade.DREAD_SOVEREIGN.get();
  double roof66=-33.0;
  if (level() instanceof ServerLevel && ceiling66) {
   double excess=getBoundingBox().maxY-roof66;
   if(excess>0){setPos(getX(),getY()-excess,getZ());setDeltaMovement(0,0,0);}
   if(getBoundingBox().maxY+getDeltaMovement().y>roof66)setDeltaMovement(getDeltaMovement().x,0,getDeltaMovement().z);
  }
  super.tick();
  if (level() instanceof ServerLevel && ceiling66 && getBoundingBox().maxY>roof66) {
   setPos(getX(),getY()-(getBoundingBox().maxY-roof66),getZ());
   setDeltaMovement(0,0,0);
  }
''',1)
j=j.replace("Math.min(prey.getY()+5.0,-35.5)","Math.min(prey.getY()+5.0,roof66-getBbHeight())")
# Keep a caster at a horizontal stand-off distance, not directly overhead.
anchor66="    if (best<4) step=step.scale(.25);"
assert anchor66 in j
j=j.replace(anchor66,'''    if(getType()==Glade.DREAD_SOVEREIGN.get()){
     var flat=new net.minecraft.world.phys.Vec3(prey.getX()-getX(),0,prey.getZ()-getZ());
     double distance=flat.length();
     var direction=distance>.05?flat.normalize():new net.minecraft.world.phys.Vec3(1,0,0);
     double advance=distance>8?.25:distance<4?-.20:0;
     step=new net.minecraft.world.phys.Vec3(direction.x*advance,Math.max(-.24,Math.min(.24,desiredY-getY())),direction.z*advance);
    }
'''+anchor66)
# The old minimum squared range of 16 prevented attacks directly below it.
# Use a sight-checked burst at every distance within range, including close combat.
assert "best>=16 && best<=144 && tickCount%90==0" in j
j=j.replace("best>=16 && best<=144 && tickCount%90==0","best<=196 && tickCount%55==0")
j=j.replace("prey.hurtServer(winterLevel,damageSources().mobAttack(this),5.0f);","prey.hurtServer(winterLevel,damageSources().mobAttack(this),best<16?4.0f:6.0f);")
p.write_text(j)
# Remove the old high spawn point. A manually summoned flyer is clamped too.
put("winter/angel_spawn",re.sub(r'(summon glade:angel -?\d+(?:\.\d+)? )-?\d+(?:\.\d+)?( )',r'\g<1>-43\2',get("winter/angel_spawn")))
# Accept native Mimics as killers as well as all native hunters, including
# manually summoned test entities. Round and victim eligibility still apply.
p=java/"Mimics.java";j=p.read_text()
old='''  if (!(event.getSource().getEntity() instanceof Hunter killer)) return;
  if (!killer.entityTags().contains("glade_mob")) return;'''
assert old in j
j=j.replace(old,'''  var killer=event.getSource().getEntity();
  if (killer==null || (!(killer instanceof Hunter) && killer.getType()!=Glade.MIMIC.get())) return;''')
p.write_text(j)
for p in [Path("build.gradle"),Path("src/main/resources/META-INF/neoforge.mods.toml")]:
    p.write_text(p.read_text().replace("2.6.5-alpha","2.6.6-alpha"))

# v2.6.6 phase B: independent fox-spirit and skeletal crocodilian rigs.
# Each model uses distinct materials, independent articulated limbs and attack tracks.
frost66={"skin":(158,217,245),"bone":(234,249,255),"glow":(125,249,255),"shadow":(45,91,122),"plate":(92,157,193)}
maw66={"skin":(52,69,76),"bone":(168,182,190),"glow":(0,191,165),"shadow":(35,28,31),"plate":(122,31,31)}
f66=[root64,
 ("body",[0,15,0],"root",[c64(-4,13,-7,8,6,15),c64(-3,12,-5,6,2,10,"bone"),c64(-5,14,-9,10,8,5,"bone")]),
 ("neck",[0,18,-7],"body",[c64(-3,17,-10,6,6,5),c64(-4,15,-11,8,5,4,"bone")]),
 ("head",[0,22,-10],"neck",[c64(-3.5,21,-14,7,6,7),c64(-2,21,-19,4,3,6,"bone"),c64(-1,23,-20,2,2,1,"shadow"),c64(-4,24,-15,1,1,3,"glow"),c64(3,24,-15,1,1,3,"glow")])]
fm66={"body":[3,0,2],"neck":[-4,0,0],"head":[4,6,0]}
for sign,side in [(1,"left"),(-1,"right")]:
    x=sign*2.5
    f66.append((side+"_ear",[x,26,-10],"head",[c64(x-1.5,26,-11,3,5,2,"bone"),c64(x-1,31,-10.5,2,3,1,"skin"),c64(x-.5,27,-12,1,4,1,"shadow")]))
    fm66[side+"_ear"]=[4,0,sign*7]
    for end,z in [("front",-6),("rear",6)]:
        name=side+"_"+end
        f66.append((name,[x,15,z],"body",[c64(x-1.5,7,z-1.5,3,9,3,"skin")]))
        f66.append((name+"_shin",[x,8,z],name,[c64(x-1,1,z-1,2,8,2,"bone"),c64(x-1.5,0,z-3,3,2,4,"shadow")]))
        phase=sign*(1 if end=="front" else -1)
        fm66[name]=[phase*38,0,0];fm66[name+"_shin"]=[-phase*22,0,0]
# Five distinct long, spreading, tapered tails with independent joints.
for i in range(5):
    name="tail_"+str(i);x=(i-2)*1.8
    f66.append((name,[x,16,8],"body",[c64(x-1.5,15,7,3,3,9,"skin")]))
    f66.append((name+"_mid",[x,16,15],name,[c64(x-2,14,15,4,4,9,"bone")]))
    f66.append((name+"_tip",[x,16,23],name+"_mid",[c64(x-1.5,15,23,3,3,6,"skin"),c64(x-.5,16,29,1,1,3,"glow")]))
    fm66[name]=[-18,(i-2)*22,0];fm66[name+"_mid"]=[-12,(i-2)*8,0];fm66[name+"_tip"]=[-15,(-1)**i*9,0]
creature64("frost_revenant",f66,fm66,frost66)
# Crocodilian chassis: low exposed spine and ribs, one long articulated tail.
m66=[root64,("body",[0,9,0],"root",[c64(-6,6,-12,12,6,24,"shadow"),c64(-3,12,-12,6,3,25,"bone")]),
 ("neck",[0,10,-12],"body",[c64(-7,7,-16,14,8,7,"skin")]),
 ("head",[0,10,-15],"neck",[c64(-8,9,-23,16,8,10,"bone"),c64(-7,9,-34,14,5,13,"skin"),c64(-6,13,-35,12,2,3,"bone"),c64(-8,13,-23,2,2,3,"glow"),c64(6,13,-23,2,2,3,"glow")]),
 ("jaw",[0,8,-17],"head",[c64(-7,4,-34,14,3,17,"bone"),c64(-5,7,-33,10,1,15,"plate")]+[c64(x,7,z,1,3,1,"bone") for x in (-6,5) for z in range(-32,-18,3)])]
mm66={"body":[1,0,3],"neck":[3,3,0],"head":[3,0,0],"jaw":[8,0,0]}
for z in range(-10,12,4):
    m66[1][3].extend([c64(-8,6,z,2,7,2,"bone"),c64(6,6,z,2,7,2,"bone"),c64(-7,12,z,14,2,2,"bone"),c64(-1,15,z,2,3,2,"glow")])
for sign,side in [(1,"left"),(-1,"right")]:
    for end,z in [("front",-9),("rear",8)]:
        x=sign*7;name=side+"_"+end
        m66.append((name,[x,8,z],"body",[c64(x-3,4,z-3,6,5,6,"skin")]))
        m66.append((name+"_claw",[x,5,z],name,[c64(x-3,0,z-4,6,5,8,"bone")]+[c64(x+u,0,z-6,1,2,3,"shadow") for u in (-2,0,2)]))
        mm66[name]=[sign*(1 if end=="front" else -1)*19,0,0];mm66[name+"_claw"]=[-sign*9,0,0]
parent="body";z=12
for i,(w,h,length) in enumerate([(10,7,9),(7,5,9),(4,4,8),(2,2,7)]):
    name="tail_"+str(i)
    m66.append((name,[0,9,z],parent,[c64(-w/2,9-h/2,z,w,h,length,"skin"),c64(-1,9+h/2,z,2,2,length,"bone")]))
    mm66[name]=[2,12+i*6,0];parent=name;z+=length
creature64("abyssal_maw",m66,mm66,maw66)
# Override generic animation generator with individualized motion timing.
def track66(period,poses):
    return {str(round(period*i/(len(poses)-1),3)):pose for i,pose in enumerate(poses)}
def animation66(name,period,idle,walk,attack,attacklen):
    path=assets/f"geckolib/animations/entity/{name}.animation.json"
    def tracks(data,length):
        return {bone:{channel:track66(length,poses) for channel,poses in channels.items()} for bone,channels in data.items()}
    path.write_text(json.dumps({"format_version":"1.8.0","animations":{
      "idle":{"loop":True,"animation_length":2.8,"bones":tracks(idle,2.8)},
      "walk":{"loop":True,"animation_length":period,"bones":tracks(walk,period)},
      "attack":{"loop":False,"animation_length":attacklen,"bones":tracks(attack,attacklen)}}}))
def wave66(motion,amp=1):
    return {name:{"rotation":[[a*amp for a in xyz],[0,0,0],[-a*amp for a in xyz],[0,0,0],[a*amp for a in xyz]]} for name,xyz in motion.items()}
fw66=wave66({k:v for k,v in fm66.items() if not k.startswith("tail_")})
fi66=wave66({"head":[3,5,0],"neck":[2,0,0]})
for i in range(5):
    name="tail_"+str(i);spread=(i-2)*22
    fi66[name]={"rotation":[[-22,spread,0],[-12,spread+8,0],[-22,spread,0],[-30,spread-8,0],[-22,spread,0]]}
    fw66[name]={"rotation":[[-10,spread,0],[-22,spread+7,0],[-10,spread,0],[-5,spread-7,0],[-10,spread,0]]}
    for data in (fi66,fw66):
        data[name+"_mid"]={"rotation":[[-12,0,0],[-20,8,0],[-12,0,0],[0,-8,0],[-12,0,0]]}
        data[name+"_tip"]={"rotation":[[-10,0,0],[-18,5,0],[-10,0,0],[5,-5,0],[-10,0,0]]}
fw66["root"]={"position":[[0,0,0],[0,1.2,0],[0,0,0],[0,1.2,0],[0,0,0]]}
fa66={"body":{"rotation":[[0,0,0],[-12,0,0],[16,0,0],[0,0,0]]},"head":{"rotation":[[0,0,0],[-18,0,0],[25,0,0],[0,0,0]]},"root":{"position":[[0,0,0],[0,1,0],[0,2,-2],[0,0,0]]}}
animation66("frost_revenant",.48,fi66,fw66,fa66,.48)
mw66=wave66({k:v for k,v in mm66.items() if k!="jaw"})
mw66["jaw"]={"rotation":[[3,0,0],[6,0,0],[3,0,0],[0,0,0],[3,0,0]]}
mw66["root"]={"position":[[0,0,0],[0,.4,0],[0,0,0],[0,.4,0],[0,0,0]]}
mi66=wave66({"head":[2,0,0],"body":[0,0,1],"tail_0":[0,6,0],"tail_1":[0,8,0],"tail_2":[0,10,0]})
ma66={"jaw":{"rotation":{"0":[0,0,0]}}}
ma66={"jaw":{"rotation":[[0,0,0],[48,0,0],[55,0,0],[0,0,0],[0,0,0]]},"head":{"rotation":[[0,0,0],[-12,0,0],[-8,0,0],[15,0,0],[0,0,0]]},"neck":{"rotation":[[0,0,0],[-8,0,0],[0,0,0],[10,0,0],[0,0,0]]}}
animation66("abyssal_maw",1.15,mi66,mw66,ma66,.95)
# Match physical collision heights to the new silhouettes without enlarging
# the ground footprint enough to block ordinary corridor navigation.
p=java/"Glade.java";j=p.read_text()
assert 'register("frost_revenant",1.25f,1.65f)' in j
assert 'register("abyssal_maw",1.65f,2.0f)' in j
j=j.replace('register("frost_revenant",1.25f,1.65f)','register("frost_revenant",1.05f,2.1f)').replace('register("abyssal_maw",1.65f,2.0f)','register("abyssal_maw",1.75f,1.25f)')
p.write_text(j)

# v2.6.6 phase C: four independently shaped land hunters.
def palette66(*colors):
    return dict(zip(("skin","bone","glow","shadow","plate"),colors))
# Griever: massive gorilla-like brute, knuckle-heavy arms, exposed red core.
g66=[root64,("body",[0,23,0],"root",[c64(-9,19,-5,18,17,11),c64(-12,29,-5,24,7,10,"plate"),c64(-5,20,-6,10,10,1,"shadow"),c64(-2,23,-7,4,6,1,"glow")]),("head",[0,33,-2],"body",[c64(-5,33,-7,10,8,8,"bone"),c64(-4,37,-8,3,2,1,"glow"),c64(1,37,-8,3,2,1,"glow"),c64(-4,32,-8,8,3,5,"shadow")])]
gm66={"body":[5,0,5],"head":[4,5,0]}
for side,sign in [("left",1),("right",-1)]:
    x=sign*12;n=side+"_arm"
    g66.append((n,[x,31,0],"body",[c64(x-4,17,-4,8,15,9,"skin")]))
    g66.append((n+"_fist",[x,18,0],n,[c64(x-5,4,-5,10,15,10,"plate"),c64(x-5,3,-6,10,5,10,"bone")]))
    x=sign*5;k=side+"_leg"
    g66.append((k,[x,20,0],"root",[c64(x-4,5,-4,8,16,9),c64(x-4,0,-7,8,6,12,"plate")]))
    gm66[n]=[sign*22,0,0];gm66[n+"_fist"]=[sign*12,0,0];gm66[k]=[-sign*24,0,0]
creature64("griever",g66,gm66,palette66((59,59,66),(142,143,151),(198,40,40),(24,24,28),(81,80,88)))
gw66=wave66(gm66);gw66["root"]={"position":[[0,0,0],[0,.8,0],[0,0,0],[0,.8,0],[0,0,0]]}
ga66={"body":{"rotation":[[0,0,0],[-14,0,0],[28,0,0],[0,0,0]]}}
for side in ("left","right"):
    ga66[side+"_arm"]={"rotation":[[0,0,0],[-105,0,0],[38,0,0],[0,0,0]]}
animation66("griever",1.05,wave66({"body":[2,0,1],"head":[2,3,0]}),gw66,ga66,1.0)
# Stalker: narrow insectoid biped with angular, multi-jointed limbs.
s66=[root64,("body",[0,25,0],"root",[c64(-3,23,-2,6,12,5),c64(-5,31,-3,10,4,6,"plate"),c64(-2,25,-3,4,6,1,"shadow")]),("neck",[0,34,0],"body",[c64(-1.5,34,-1.5,3,7,3,"bone")]),("head",[0,41,0],"neck",[c64(-3,41,-4,6,6,6,"skin"),c64(-3,44,-5,2,1,1,"glow"),c64(1,44,-5,2,1,1,"glow"),c64(-1,40,-5,2,3,1,"shadow")])]
smove66={"body":[8,0,5],"head":[8,18,9],"neck":[4,5,0]}
for side,sign in [("left",1),("right",-1)]:
    x=sign*5;n=side+"_arm"
    s66.append((n,[x,33,0],"body",[c64(x-1,20,-1,2,14,2,"bone")]))
    s66.append((n+"_forearm",[x,20,0],n,[c64(x-1,8,-1,2,13,2,"skin"),c64(x-2,5,-2,4,4,3,"plate")]+[c64(x+u,1,-2,1,5,1,"bone") for u in (-2,0,2)]))
    x=sign*2.5;k=side+"_leg"
    s66.append((k,[x,24,0],"root",[c64(x-1.5,12,-1,3,13,3)]))
    s66.append((k+"_shin",[x,12,0],k,[c64(x-1,1,0,2,12,2,"bone"),c64(x-1.5,0,-3,3,2,5,"plate")]))
    smove66[n]=[sign*46,0,sign*8];smove66[n+"_forearm"]=[-sign*25,0,0];smove66[k]=[-sign*49,0,0];smove66[k+"_shin"]=[sign*32,0,0]
creature64("stalker",s66,smove66,palette66((47,54,59),(122,138,147),(229,57,53),(17,25,29),(90,106,114)))
si66={"head":{"rotation":[[0,0,0],[0,0,0],[9,28,-12],[9,28,-12],[0,0,0]]},"neck":{"rotation":[[0,0,0],[0,0,0],[6,-12,0],[0,0,0]]}}
sa66={side+"_arm":{"rotation":[[0,0,0],[-70,0,0],[-110,0,0],[0,0,0]]} for side in ("left","right")}
sa66["body"]={"rotation":[[0,0,0],[-8,0,0],[26,0,0],[0,0,0]]}
animation66("stalker",.39,si66,wave66(smove66),sa66,.38)
# Hollow: squat, armored undead knight with a shattered helm and split chest.
h66=[root64,("body",[0,17,0],"root",[c64(-7,17,-4,14,14,9,"shadow"),c64(-8,23,-5,6,9,2,"plate"),c64(2,23,-5,6,9,2,"plate"),c64(-2,22,-5,4,9,1,"glow"),c64(-8,16,-5,16,5,11,"plate")]),("head",[0,31,0],"body",[c64(-4,31,-4,8,7,8,"bone"),c64(-5,34,-5,10,4,10,"plate"),c64(-5,31,-5,2,4,10,"plate"),c64(3,32,-5,2,3,10,"plate"),c64(-3,34,-5,6,1,1,"glow")])]
hm66={"body":[1,0,2],"head":[1,2,0]}
for side,sign in [("left",1),("right",-1)]:
    x=sign*9;n=side+"_arm"
    h66.append((n,[x,28,0],"body",[c64(x-4,24,-5,8,7,10,"plate"),c64(x-2,12,-2,4,13,5,"bone"),c64(x-3,9,-3,6,7,7,"skin")]))
    if sign<0:h66[-1][3].append(c64(x-5,8,-7,10,15,3,"plate"))
    x=sign*4;k=side+"_leg"
    h66.append((k,[x,17,0],"root",[c64(x-3,4,-3,6,14,7,"plate"),c64(x-3,0,-6,6,5,10,"skin")]))
    hm66[n]=[sign*12,0,0];hm66[k]=[-sign*20,0,0]
creature64("hollow",h66,hm66,palette66((78,91,98),(191,199,204),(76,175,80),(30,42,34),(62,73,80)))
hw66=wave66(hm66)
hw66["left_leg"]={"rotation":[[0,0,0],[20,0,0],[20,0,0],[-9,0,0],[0,0,0]]}
hw66["right_leg"]={"rotation":[[-15,0,0],[-15,0,0],[18,0,0],[18,0,0],[-15,0,0]]}
animation66("hollow",1.38,wave66({"head":[1,3,0]}),hw66,{"right_arm":{"rotation":[[0,0,0],[-95,0,0],[30,0,0],[0,0,0]]},"body":{"rotation":[[0,0,0],[0,-18,0],[0,22,0],[0,0,0]]}},1.1)
# Krampus: horned goat demon, cloven hooves, fur mantle and red sack.
k66=[root64,("body",[0,26,0],"root",[c64(-6,23,-4,12,17,9),c64(-9,33,-5,18,8,12,"shadow"),c64(-7,27,5,14,14,8,"plate")]),("head",[0,39,-1],"body",[c64(-4,39,-5,8,9,8,"skin"),c64(-3,39,-10,6,5,6,"bone"),c64(-3,45,-6,2,2,1,"glow"),c64(1,45,-6,2,2,1,"glow"),c64(-2,33,-7,4,7,4,"shadow")])]
km66={"body":[8,0,4],"head":[8,7,0]}
for side,sign in [("left",1),("right",-1)]:
    x=sign*4
    k66.append((side+"_horn",[x,46,0],"head",[c64(x-1.5,46,-1,3,7,3,"bone"),c64(x-2.5,52,0,5,3,5,"bone"),c64(sign*7-1,51,3,2,3,6,"bone")]))
    x=sign*8;n=side+"_arm"
    k66.append((n,[x,35,0],"body",[c64(x-2.5,21,-3,5,15,6,"skin"),c64(x-3,14,-3,6,8,6,"shadow")]+[c64(x+u,10,-4,1,5,2,"bone") for u in (-2,0,2)]))
    x=sign*4;k=side+"_leg"
    k66.append((k,[x,25,0],"root",[c64(x-2,13,-3,4,13,6,"skin")]))
    k66.append((k+"_hock",[x,14,2],k,[c64(x-1.5,5,1,3,10,4,"shadow"),c64(x-2,0,-2,4,6,6,"bone"),c64(x-.5,0,-3,1,4,1,"shadow")]))
    km66[n]=[sign*32,0,0];km66[k]=[sign*37,0,0];km66[k+"_hock"]=[-sign*25,0,0]
creature64("krampus",k66,km66,palette66((43,29,23),(200,178,138),(255,112,67),(28,20,18),(158,27,50)))
kw66=wave66(km66);kw66["root"]={"position":[[0,0,0],[0,1.5,0],[0,3,0],[0,1.5,0],[0,0,0]]}
ka66={"head":{"rotation":[[0,0,0],[-18,0,0],[25,0,0],[0,0,0]]},"body":{"rotation":[[0,0,0],[-10,0,0],[25,0,0],[0,0,0]]}}
for side in ("left","right"):ka66[side+"_arm"]={"rotation":[[0,0,0],[-85,0,0],[35,0,0],[0,0,0]]}
animation66("krampus",.72,wave66({"head":[6,10,0],"body":[3,0,2]}),kw66,ka66,.72)

# v2.6.6 phase D: remaining four bespoke creature rigs.
# Angel: torn robes, fractured halo, hinged skeletal wings.
a66=[root64,("body",[0,22,0],"root",[c64(-4,21,-3,8,12,6,"skin"),c64(-5,28,-4,10,4,8,"plate"),c64(-2,23,-4,4,8,1,"glow")]),("head",[0,33,0],"body",[c64(-3,33,-3,6,7,6,"bone"),c64(-2,36,-4,4,1,1,"glow")]),("halo",[0,43,0],"head",[c64(-7,43,-1,5,1,2,"plate"),c64(2,43,-1,5,1,2,"plate"),c64(-7,41,0,1,3,5,"plate"),c64(6,41,0,1,3,5,"plate")])]
am66={"body":[3,0,3],"head":[2,4,0],"halo":[0,8,4]}
for side,sign in [("left",1),("right",-1)]:
    x=sign*5;n=side+"_wing"
    a66.append((n,[x,29,3],"body",[c64(x if sign>0 else x-12,27,3,12,4,3,"bone"),c64(x if sign>0 else x-13,18,4,13,10,2,"shadow")]))
    x2=sign*17
    a66.append((n+"_outer",[x2,29,4],n,[c64(x2 if sign>0 else x2-11,25,4,11,4,2,"bone")]+[c64(x2+sign*i*2-(2 if sign<0 else 0),12+i*2,5,2,13-i,2,"skin" if i%2 else "shadow") for i in range(5)]))
    a66.append((side+"_arm",[sign*5,30,0],"body",[c64(sign*6-1.5,15,-2,3,15,4,"bone"),c64(sign*6-2,12,-3,4,4,4,"skin")]))
    a66.append((side+"_robe",[sign*2,22,0],"body",[c64(sign*3-3,6,-3,6,17,6,"shadow"),c64(sign*3-2,2,-1,4,6,3,"skin")]))
    am66[n]=[0,sign*25,sign*14];am66[n+"_outer"]=[0,sign*20,sign*12];am66[side+"_robe"]=[8,0,sign*6];am66[side+"_arm"]=[5,0,sign*4]
creature64("angel",a66,am66,palette66((94,11,21),(176,141,87),(255,61,110),(42,15,20),(118,83,52)))
ai66=wave66(am66,.35);ai66["root"]={"position":[[0,0,0],[0,1.4,0],[0,0,0],[0,-1.4,0],[0,0,0]]}
aw66=wave66(am66);aw66["body"]={"rotation":[[12,0,0],[17,0,0],[12,0,0],[7,0,0],[12,0,0]]}
aa66={"body":{"rotation":[[0,0,0],[-15,0,0],[35,0,0],[0,0,0]]}}
for side,sign in [("left",1),("right",-1)]:
    aa66[side+"_wing"]={"rotation":[[0,0,0],[0,sign*10,sign*35],[0,-sign*40,-sign*20],[0,0,0]]}
    aa66[side+"_arm"]={"rotation":[[0,0,0],[-60,0,0],[-110,0,0],[0,0,0]]}
animation66("angel",1.3,ai66,aw66,aa66,.8)
# Lurker: elongated eel-like swimmer with gills, fins, segmented tail.
l66=[root64,("body",[0,11,0],"root",[c64(-4,7,-8,8,8,18),c64(-3,6,-8,6,2,17,"bone"),c64(-1,15,-7,2,5,14,"plate")]),("head",[0,11,-8],"body",[c64(-5,8,-17,10,8,10,"skin"),c64(-4,12,-19,8,4,4,"plate"),c64(-5,13,-18,1,2,3,"glow"),c64(4,13,-18,1,2,3,"glow")]),("jaw",[0,9,-10],"head",[c64(-4,5,-20,8,3,11,"shadow")]+[c64(x,8,z,1,2,1,"bone") for x in (-3,2) for z in range(-19,-10,3)])]
lm66={"body":[0,8,4],"head":[0,-9,0],"jaw":[5,0,0]}
for side,sign in [("left",1),("right",-1)]:
    x=sign*4;n=side+"_fin"
    l66.append((n,[x,10,-2],"body",[c64(x if sign>0 else x-8,9,-4,8,1,7,"plate"),c64(x+sign*6-(3 if sign<0 else 0),9,0,3,1,5,"glow")]))
    lm66[n]=[0,0,sign*25]
    for z in (-6,-3,0):l66[1][3].append(c64(x-(1 if sign<0 else 0),9,z,1,4,1,"glow"))
parent="body";z=9
for i,(w,h,d) in enumerate([(7,7,9),(5,5,9),(3,3,8),(2,2,6)]):
    n="tail_"+str(i);l66.append((n,[0,11,z],parent,[c64(-w/2,11-h/2,z,w,h,d,"skin"),c64(-1,11+h/2,z,2,3,d,"plate")]))
    lm66[n]=[0,12+i*7,0];parent=n;z+=d
l66.append(("fluke",[0,11,z],parent,[c64(-1,3,z,2,16,7,"plate"),c64(-1,1,z+5,2,5,4,"glow"),c64(-1,16,z+5,2,5,4,"glow")]))
lm66["fluke"]=[0,35,0]
creature64("lurker",l66,lm66,palette66((31,77,90),(143,186,196),(0,188,212),(13,31,36),(24,112,128)))
lw66=wave66(lm66)
for i in range(4):
    n="tail_"+str(i)
    lw66[n]={"rotation":track66(.8,[[0,0,0],[0,10,0]])} if False else {"rotation":[[0,round(math.sin((k/4-i*.16)*2*math.pi)*(12+i*7),2),0] for k in range(5)]}
la66={"jaw":{"rotation":[[0,0,0],[40,0,0],[0,0,0],[0,0,0]]},"head":{"rotation":[[0,0,0],[-8,0,0],[10,0,0],[0,0,0]]},"body":{"rotation":[[0,0,0],[-5,0,0],[8,0,0],[0,0,0]]}}
animation66("lurker",.8,wave66(lm66,.35),lw66,la66,.55)
# Imp: tiny hunched goblin demon with bat ears, barbed tail and wings.
i66=[root64,("body",[0,9,0],"root",[c64(-3,8,-3,6,7,6,"skin"),c64(-2,9,-4,4,4,1,"plate")]),("head",[0,15,-1],"body",[c64(-5,15,-6,10,8,8,"skin"),c64(-4,19,-7,3,2,1,"glow"),c64(1,19,-7,3,2,1,"glow"),c64(-3,15,-7,6,2,2,"shadow")]),("tail",[0,9,3],"body",[c64(-1,8,3,2,2,7,"skin")]),("tail_tip",[0,9,10],"tail",[c64(-1,8,10,2,2,6,"skin"),c64(-3,7,15,6,4,2,"plate")])]
im66={"body":[8,0,6],"head":[6,10,0],"tail":[12,25,0],"tail_tip":[8,30,0]}
for side,sign in [("left",1),("right",-1)]:
    x=sign*5
    i66.append((side+"_ear",[x,21,-2],"head",[c64(x if sign>0 else x-5,19,-3,5,3,2,"plate"),c64(sign*8-1,22,-2,2,3,2,"skin")]))
    i66.append((side+"_horn",[sign*3,23,0],"head",[c64(sign*3-1,23,-1,2,4,2,"bone"),c64(sign*3-1,26,0,2,2,3,"bone")]))
    i66.append((side+"_arm",[sign*4,14,0],"body",[c64(sign*4-1.5,5,-2,3,10,3,"skin"),c64(sign*4-2,3,-3,4,3,4,"bone")]))
    i66.append((side+"_leg",[sign*2,9,0],"root",[c64(sign*2-1.5,2,-1,3,7,3,"skin"),c64(sign*2-2,0,-4,4,3,6,"shadow")]))
    i66.append((side+"_wing",[sign*3,13,3],"body",[c64(sign*3-(7 if sign<0 else 0),9,3,7,6,1,"shadow"),c64(sign*7-1,15,3,2,3,1,"bone")]))
    im66[side+"_wing"]=[0,sign*40,sign*20];im66[side+"_arm"]=[sign*35,0,0];im66[side+"_leg"]=[-sign*45,0,0];im66[side+"_ear"]=[0,0,sign*12]
creature64("imp",i66,im66,palette66((183,28,28),(93,64,55),(255,112,67),(42,18,21),(120,33,25)))
iw66=wave66(im66);iw66["root"]={"position":[[0,0,0],[0,2,0],[0,0,0],[0,2,0],[0,0,0]]}
ia66={"body":{"rotation":[[0,0,0],[-20,0,0],[35,0,0],[0,0,0]]},"root":{"position":[[0,0,0],[0,2,0],[0,4,-1],[0,0,0]]}}
for side in ("left","right"):ia66[side+"_arm"]={"rotation":[[0,0,0],[-90,0,0],[45,0,0],[0,0,0]]}
animation66("imp",.32,wave66(im66,.25),iw66,ia66,.45)
# Sovereign: three crowned skulls, a floating central relic and four ritual arms.
d66=[root64,("body",[0,22,0],"root",[c64(-5,17,-4,10,12,8,"shadow"),c64(-7,25,-5,14,5,10,"plate"),c64(-3,19,-5,6,6,2,"glow"),c64(-1,10,-1,2,7,2,"bone")]),("relic",[0,15,0],"body",[c64(-2,10,-2,4,5,4,"glow"),c64(-3,9,-3,6,1,6,"bone")])]
dm66={"body":[2,0,3],"relic":[0,35,0]}
for i,x in enumerate((-9,0,9)):
    n="head_"+str(i);y=31+(4 if i==1 else 0)
    d66.append((n,[x,y,0],"body",[c64(x-3,y,-3,6,7,6,"bone"),c64(x-2,y+4,-4,1,2,1,"glow"),c64(x+1,y+4,-4,1,2,1,"glow"),c64(x-3,y+7,-3,6,2,6,"plate"),c64(x-3,y+9,-3,1,3,1,"plate"),c64(x+2,y+9,-3,1,3,1,"plate"),c64(x-1,y+9,-3,2,4,1,"plate")]))
    dm66[n]=[3,(-1)**i*12,0]
for side,sign in [("left",1),("right",-1)]:
    for i in range(2):
        x=sign*(7+i*3);y=26-i*8;n=side+"_arm_"+str(i)
        d66.append((n,[sign*6,y,0],"body",[c64(min(x,sign*6)-1,y-2,-1,abs(x-sign*6)+3,3,3,"bone"),c64(x-1,y-8,-1,2,7,2,"bone")]))
        d66.append((n+"_hand",[x,y-7,0],n,[c64(x-2,y-11,-2,4,4,4,"plate"),c64(x-1,y-12,-3,2,2,2,"glow")]))
        dm66[n]=[10,0,sign*(18+i*12)];dm66[n+"_hand"]=[20,0,0]
for i in range(3):
    d66.append(("fragment_"+str(i),[0,9-i*3,0],"body",[c64(-2+i*.5,7-i*3,-2,4-i,2,4-i,"bone")]))
    dm66["fragment_"+str(i)]=[4,18+i*10,0]
creature64("dread_sovereign",d66,dm66,palette66((44,49,58),(154,167,179),(0,229,255),(17,22,27),(65,51,96)))
di66=wave66(dm66,.5);di66["root"]={"position":[[0,0,0],[0,1,0],[0,0,0],[0,-1,0],[0,0,0]]}
dw66=wave66(dm66,.8);dw66["body"]={"rotation":[[0,0,0],[4,0,0],[0,0,0],[-4,0,0],[0,0,0]]}
da66={"relic":{"rotation":[[0,0,0],[0,90,0],[0,180,0],[0,270,0],[0,360,0]]}}
for side,sign in [("left",1),("right",-1)]:
    for i in range(2):
        n=side+"_arm_"+str(i)
        da66[n]={"rotation":[[0,0,0],[-45,0,sign*35],[-90,0,sign*20],[-90,0,0],[0,0,0]]}
        da66[n+"_hand"]={"rotation":[[0,0,0],[30,0,0],[-40,0,0],[0,0,0],[0,0,0]]}
animation66("dread_sovereign",1.8,di66,dw66,da66,.9)
# Validate all new rigs have unique geometry, textures and animation timing.
names66=("griever","stalker","hollow","krampus","angel","lurker","imp","frost_revenant","dread_sovereign","abyssal_maw")
for name in names66:
    geom=json.loads((assets/f"geckolib/models/entity/{name}.geo.json").read_text())["minecraft:geometry"][0]["bones"]
    bones={b["name"] for b in geom}
    assert len(bones)==len(geom) and all(b.get("parent") in bones or not b.get("parent") for b in geom),name
    anim=json.loads((assets/f"geckolib/animations/entity/{name}.animation.json").read_text())["animations"]
    assert set(anim)=={"idle","walk","attack"},name
    assert all(set(a["bones"])<=bones for a in anim.values()),name
assert len({(assets/f"textures/entity/{n}.png").read_bytes() for n in names66})==10

# v2.6.7: don't declare a hunt over merely because initial spawning failed.
# Spawn checks accept invisible lighting, and retry until a real hunter exists.
p66=get("horror/check65")
for y66 in ("~","~1","~2"):
    p66=p66.replace(f"execute unless block ~ {y66} ~ air run return 0",f"execute unless block ~ {y66} ~ air unless block ~ {y66} ~ minecraft:light run return 0")
put("horror/check65",p66.strip())
# A vertical zero-width selector can reject marker positions on its boundary.
put("horror/validate65",get("horror/validate65").replace("dy=0","dy=2").replace("y=-44","y=-45").strip())
put("horror/spawn",["difficulty normal","scoreboard players set #spawn65 glade 0","scoreboard players set #released67 glade 0","scoreboard players set #hunt glade 1",call("winter/encounters"),call("horror/population65")])
pop67=get("horror/population65").splitlines()
pop67 += ["execute if score #released67 glade matches 0 if entity @e[tag=glade_mob] run function glade:horror/released","execute if entity @e[tag=glade_mob] run scoreboard players set #released67 glade 1","execute store result score #mobs glade if entity @e[tag=glade_mob]"]
put("horror/population65",pop67)
# Keep legacy disappearance checks from ending an active replenishing hunt.
# Preserve timer-based dawn, win and explicit stop cleanup.
for f67 in [root/"round/tick.mcfunction",root/"horror/tick.mcfunction"]:
    if not f67.exists():continue
    lines67=f67.read_text().splitlines()
    print("HUNT DIAGNOSTICS",f67,[l for l in lines67 if "#hunt" in l or "#mobs" in l or "horror/" in l])
    for i67,line67 in enumerate(lines67):
        if ("unless entity @e[tag=glade_mob]" in line67 or "#mobs glade matches 0" in line67 or "#mobs glade matches ..0" in line67) and line67.startswith("execute ") and " run " in line67:
            if any(t67 in line67.lower() for t67 in ("horror/","set #hunt","difficulty peaceful","disappeared")):
                lines67[i67]="execute unless score #hunt glade matches 1 "+line67[len("execute "):]
    f67.write_text("\n".join(lines67)+"\n")
put("round/init",get("round/init").strip()+"\nscoreboard players set #released67 glade 0")
for p in [Path("build.gradle"),Path("src/main/resources/META-INF/neoforge.mods.toml")]:
    p.write_text(p.read_text().replace("2.6.6-alpha","2.6.7-alpha"))

# v2.6.8 phase A: escape HUD, award reveal, and quiet ceremony lifecycle.
# The shared scoreboard is used by the remaining runners until the quorum finishes.
old68=get("round/objectives").splitlines()
put("round/objectives_hunt68",old68)
put("round/objectives_escape68",[
    *[f"scoreboard players reset relay_{i} glade_objectives" for i in range(4)],
    "scoreboard objectives modify glade_objectives displayname "+msg("ESCAPE","gold"),
    "scoreboard players set exit_status glade_objectives 1",
    "scoreboard players display name exit_status glade_objectives "+msg("Reach the castle sanctuary","green")])
put("round/objectives",[
    "execute if score #escape glade matches 1 run function glade:round/objectives_escape68",
    "execute unless score #escape glade matches 1 run scoreboard objectives modify glade_objectives displayname "+msg("THE FINAL HUNT","dark_red"),
    "execute unless score #escape glade matches 1 run function glade:round/objectives_hunt68"])
# Award subtitles can hold a selector and score component without relying on chat.
# Retain every tied player via the existing award tag; format damage in health points.
for suffix,heading,metric,joke in awards65:
    n="finale/"+suffix
    lines=get(n).splitlines()
    damage=suffix in ("award_1","award_2")
    for i,line in enumerate(lines):
        if " run title @a[tag=g63_roster] subtitle " not in line:continue
        prefix=line.split(" run title ",1)[0]
        units={"award_0":" deaths","award_1":" damage taken","award_2":" damage dealt","award_3":" cm walked","award_4":" cm fallen","award_5":" barrels opened","award_6":" deaths","extra_0":" kills","extra_1":" caches","extra_2":" assists","order_0":" place","order_1":" place"}[suffix]
        value=[{"score":{"name":"#g63_best","objective":"glade"},"color":"aqua"}]
        if damage:
            lines[i:i]=[
                "scoreboard players set #ten68 glade 10",
                "scoreboard players operation #damage68 glade = #g63_best glade",
                "scoreboard players operation #damage68 glade /= #ten68 glade",
                "scoreboard players operation #fraction68 glade = #g63_best glade",
                "scoreboard players operation #fraction68 glade %= #ten68 glade"]
            i+=5
            value=[{"score":{"name":"#damage68","objective":"glade"},"color":"aqua"},{"text":".","color":"aqua"},{"score":{"name":"#fraction68","objective":"glade"},"color":"aqua"}]
        subtitle=[{"selector":"@a[tag=g63_award]","color":"white","separator":{"text":", ","color":"gray"}},{"text":" — ","color":"gray"}]+value+[{"text":units,"color":"aqua"}]
        lines[i]=prefix+" run title @a[tag=g63_roster] subtitle "+json.dumps(subtitle)
        break
    put(n,lines)
# Guard global winter encounter ticks as well as the individual spawn entry points.
# The winter tick is registered independently of the main round tick.
for n in ("winter/angel_spawn","winter/lurker_spawn","horror/spawn","horror/population65","horror/escalate","horror/random_event","winter/encounters","winter/angel_tick","winter/aquatic_tick"):
    f=root/(n+".mcfunction")
    if f.exists():
        put(n,["execute if score #g63_active glade matches 1 run return 0","execute unless score #state glade matches 1 run return 0",*get(n).splitlines()])
# Lock down before the first kill, and stop encounter sounds before starting music.
lines68=get("finale/start").splitlines()
idx68=next(i for i,l in enumerate(lines68) if l=="scoreboard players set #state glade 0")
lines68[idx68+1:idx68+1]=[
    "scoreboard players set #hunt glade 0",
    "scoreboard players set #angel glade 0",
    "scoreboard players set #angel_time glade 0",
    "scoreboard players set #lurker_spawned glade 1",
    "scoreboard players set #trial_lock glade 0",
    "scoreboard players set #released67 glade 0",
    "scoreboard players set #stand65 glade 3"]
# Cancel scheduled spawn functions if any exist; don't cancel construction or credits.
spawn68=set()
for f in root.rglob("*.mcfunction"):
    for target in re.findall(r"schedule function glade:([a-z0-9_/]+)",f.read_text()):
        if target.startswith(("horror/","winter/angel","winter/lurker")):spawn68.add(target)
lines68[idx68+8:idx68+8]=[f"schedule clear glade:{target}" for target in sorted(spawn68)]
put("finale/start",lines68)
# Native monster audio and movement must not continue for a dying hunter in the ceremony.
p=java/"Hunter.java";j=p.read_text()
# Do not use a repeated kill loop: entry points are blocked instead.
# Keep version consistent with artifact metadata.
for p in [Path("build.gradle"),Path("src/main/resources/META-INF/neoforge.mods.toml")]:
    p.write_text(p.read_text().replace("2.6.7-alpha","2.6.8-alpha"))

# v2.6.8 phase B: sculpted ground titans. Preserve existing animation bones,
# replace broad cuboids with tapered overlapping anatomical sections.
def titan68(name,parts,motion,palette,angles,details):
    creature64(name,parts,motion,palette)
    path=assets/f"geckolib/models/entity/{name}.geo.json"
    data=json.loads(path.read_text());bones=data["minecraft:geometry"][0]["bones"]
    # Rotate individual cuboids around their own centers; GeckoLib supports
    # cube pivot/rotation in geometry 1.12.0.
    for bone in bones:
        for idx,cube in enumerate(bone["cubes"]):
            rotation=angles.get((bone["name"],idx))
            if rotation:
                cube["pivot"]=[o+d/2 for o,d in zip(cube["origin"],cube["size"])]
                cube["rotation"]=rotation
    path.write_text(json.dumps(data))
    # Paint material-specific scratches, grooves and edge highlights onto UVs.
    # Decode our own RGBA PNG (filter zero), preserving alpha and atlas layout.
    texture=assets/f"textures/entity/{name}.png"
    raw=texture.read_bytes();off=8;payload=b""
    while off<len(raw):
        length=struct.unpack(">I",raw[off:off+4])[0];typ=raw[off+4:off+8]
        if typ==b"IDAT":payload+=raw[off+8:off+8+length]
        off+=length+12
    rows=zlib.decompress(payload);stride=512*4+1
    pixels=bytearray(b"".join(rows[y*stride+1:(y+1)*stride] for y in range(512)))
    rr=random.Random("sculpted68_"+name)
    for bone,part in zip(bones,parts):
        for cube,(_,size,material) in zip(bone["cubes"],part[3]):
            u,v=cube["uv"];w,h,d=map(math.ceil,size)
            if material=="glow":continue
            # Restrict texture detailing to the actual occupied UV island.
            for yy in range(v,v+h+d):
                for xx in range(u,u+2*(w+d)):
                    q=(yy*512+xx)*4
                    if pixels[q+3]!=255:continue
                    delta=0
                    if (xx-u) in (0,d,d+w,2*d+w,2*(w+d)-1) or yy-v in (d,d+h-1):delta+=11
                    if material=="bone" and (xx+2*yy)%11==0:delta-=19
                    if material=="plate" and (xx+3*yy)%17==0:delta-=25
                    if material=="skin" and details=="fur":delta+=10 if (xx+yy//3)%3==0 else -7
                    if material=="skin" and details=="muscle":delta+=12 if (xx+yy//2)%7==0 else -3
                    if rr.random()<.025:delta-=30
                    for k in range(3):pixels[q+k]=max(0,min(255,pixels[q+k]+delta))
    scan=b"".join(b"\0"+bytes(pixels[y*2048:(y+1)*2048]) for y in range(512))
    texture.write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",512,512,8,6,0,0,0))+chunk(b"IDAT",zlib.compress(scan))+chunk(b"IEND",b""))
def bone68(name,pivot,parent,*cubes):return (name,pivot,parent,list(cubes))
def c68(x,y,z,w,h,d,m="skin"):return c64(x,y,z,w,h,d,m)
# Griever: wedge-shaped ribcage, sunken face, hunched back, knuckle joints.
gr68=[root64,
 bone68("body",[0,23,0],"root",c68(-5,18,-3,10,6,8),c68(-7,23,-4,14,6,10),c68(-9,28,-5,18,6,11),c68(-7,33,-4,14,4,9),c68(-4,36,0,8,3,5,"plate"),c68(-5,24,-5,10,8,1,"shadow"),c68(-2,26,-6,4,4,2,"glow"),c68(-6,25,-6,2,7,2,"bone"),c68(4,25,-6,2,7,2,"bone"),c68(-3,30,-6,6,2,2,"bone")),
 bone68("head",[0,33,-2],"body",c68(-4,33,-7,8,5,7,"bone"),c68(-3,38,-5,6,3,5,"skin"),c68(-4,35,-8,3,1,1,"glow"),c68(1,35,-8,3,1,1,"glow"),c68(-3,32,-8,6,2,5,"shadow"),c68(-2,32,-9,1,2,1,"bone"),c68(1,32,-9,1,2,1,"bone"))]
grrot={("body",7):[0,0,-24],("body",8):[0,0,24],("body",4):[-18,0,0],("head",1):[12,0,0]}
for side,sign in [("left",1),("right",-1)]:
    x=sign*12;n=side+"_arm"
    gr68.append(bone68(n,[x,31,0],"body",c68(x-4,27,-4,8,7,8,"plate"),c68(x-3.5,21,-3,7,8,7),c68(x-2.5,17,-2.5,5,5,6,"skin")))
    grrot[(n,0)]=[0,0,sign*23]
    n+="_fist"
    gr68.append(bone68(n,[x,18,0],side+"_arm",c68(x-3,12,-3,6,7,7),c68(x-4,6,-4,8,8,8,"plate"),c68(x-3,3,-5,6,5,7,"bone"),*[c68(x+u,3,-6,1.4,3,2,"shadow") for u in (-2.5,-.5,1.5)]))
    x=sign*5;n=side+"_leg"
    gr68.append(bone68(n,[x,20,0],"root",c68(x-3.5,13,-3,7,8,7),c68(x-2.5,6,-2,5,8,6,"plate"),c68(x-3,1,-5,6,6,8),*[c68(x+u,0,-6,1.5,3,3,"bone") for u in (-2.5,-.5,1.5)]))
    grrot[(n,0)]=[0,0,-sign*10]
titan68("griever",gr68,gm66,palette66((48,44,43),(146,125,111),(255,57,32),(19,17,19),(73,62,58)),grrot,"muscle")
animation66("griever",1.05,wave66({"body":[2,0,1],"head":[2,3,0]}),gw66,ga66,1.0)
# Hollow: open ribcage, ruined overlapping armor scales and uneven pauldrons.
ho68=[root64,
 bone68("body",[0,17,0],"root",c68(-4,17,-3,8,4,6,"shadow"),c68(-3,21,-2,6,9,5,"shadow"),c68(-1,21,-4,2,9,2,"glow"),c68(-6,23,-4,4,7,3,"plate"),c68(2,23,-4,4,7,3,"plate"),c68(-5,29,-3,10,3,6,"bone"),c68(-6,17,-4,12,3,8,"plate"),c68(-4,20,-5,3,2,1,"bone"),c68(1,20,-5,3,2,1,"bone")),
 bone68("head",[0,31,0],"body",c68(-3,31,-3,6,6,6,"bone"),c68(-4,35,-4,8,3,8,"plate"),c68(-4,32,-4,2,4,7,"plate"),c68(2,33,-4,2,3,7,"plate"),c68(-2,34,-4.5,4,1,1,"glow"),c68(-3,31,-5,2,3,2,"plate"),c68(2,38,-2,1,3,2,"bone"))]
horot={("body",3):[0,-20,-14],("body",4):[0,20,14],("head",6):[0,0,-24]}
for side,sign in [("left",1),("right",-1)]:
    x=sign*9;n=side+"_arm"
    cubes=[c68(x-3,24,-3,6,6,6,"plate"),c68(x-2,16,-2,4,9,4,"bone"),c68(x-2.5,10,-3,5,7,5,"skin"),c68(x-3,9,-4,6,3,6,"plate")]
    if sign<0:cubes.extend([c68(x-5,27,-4,9,4,8,"plate"),c68(x-5,23,-4,3,5,7,"plate"),c68(x-4,19,-4,2,5,6,"bone")])
    else:cubes.append(c68(x-2,27,-2,4,4,5,"bone"))
    ho68.append(bone68(n,[x,28,0],"body",*cubes));horot[(n,0)]=[0,0,sign*25]
    x=sign*4;n=side+"_leg"
    ho68.append(bone68(n,[x,17,0],"root",c68(x-2,11,-2,4,7,4,"bone"),c68(x-3,9,-4,6,5,5,"plate"),c68(x-2.5,3,-2,5,7,5,"skin"),c68(x-3,0,-5,6,4,8,"plate")))
    horot[(n,1)]=[15,0,0]
titan68("hollow",ho68,hm66,palette66((65,74,71),(157,164,145),(93,235,105),(19,34,26),(79,89,78)),horot,"armor")
animation66("hollow",1.38,wave66({"head":[1,3,0]}),hw66,{"right_arm":{"rotation":[[0,0,0],[-95,0,0],[30,0,0],[0,0,0]]},"body":{"rotation":[[0,0,0],[0,-18,0],[0,22,0],[0,0,0]]}},1.1)
# Krampus: tapered goat anatomy, sweeping segmented horns, jagged fur mantle.
kr68=[root64,
 bone68("body",[0,26,0],"root",c68(-4,23,-3,8,7,7),c68(-5,29,-4,10,7,8),c68(-6,34,-4,12,5,8,"shadow"),c68(-4,38,-2,8,3,6,"skin"),c68(-5,29,4,10,12,7,"plate"),c68(-4,27,5,8,3,5,"plate"),c68(-3,41,4,6,3,4,"plate"),*[c68(x,34-(i%2)*2,-5,2,6,3,"shadow") for i,x in enumerate(range(-6,6,2))]),
 bone68("head",[0,39,-1],"body",c68(-3,39,-5,6,7,7),c68(-2.5,40,-9,5,4,5,"bone"),c68(-1.5,40,-11,3,2,2,"shadow"),c68(-3,44,-6,2,1,1,"glow"),c68(1,44,-6,2,1,1,"glow"),c68(-2,35,-7,4,5,3,"shadow"),c68(-1,32,-7,2,4,2,"shadow"),c68(-5,43,-2,3,2,3,"skin"),c68(2,43,-2,3,2,3,"skin"))]
krrot={("body",4):[-14,0,0],("head",7):[0,0,30],("head",8):[0,0,-30]}
for side,sign in [("left",1),("right",-1)]:
    x=sign*4;n=side+"_horn"
    kr68.append(bone68(n,[x,46,0],"head",c68(x-1.7,45,-1,3.4,5,3.4,"bone"),c68(x+sign*1.4-1.4,49,0,2.8,5,2.8,"bone"),c68(x+sign*3-1.1,52,2,2.2,4,2.2,"bone"),c68(x+sign*4-.7,54,5,1.4,3,1.4,"bone"),c68(x+sign*4-.4,54,7,.8,2,.8,"bone")))
    for i,ang in enumerate([(10,0,-sign*20),(25,0,-sign*35),(55,0,-sign*35),(85,0,-sign*10),(120,0,0)]):krrot[(n,i)]=list(ang)
    x=sign*8;n=side+"_arm"
    kr68.append(bone68(n,[x,35,0],"body",c68(x-2.5,29,-2.5,5,8,5,"shadow"),c68(x-1.8,21,-2,3.6,9,4),c68(x-2.2,14,-2.4,4.4,8,4.8,"shadow"),c68(x-2,11,-3,4,4,4),*[c68(x+u,8,-4,1,4,2,"bone") for u in (-1.7,-.4,.9)]))
    krrot[(n,0)]=[0,0,sign*18]
    x=sign*4;n=side+"_leg"
    kr68.append(bone68(n,[x,25,0],"root",c68(x-2.5,19,-3,5,7,6),c68(x-1.7,13,-1,3.4,8,4,"shadow")))
    krrot[(n,0)]=[-20,0,0];krrot[(n,1)]=[20,0,0]
    kr68.append(bone68(n+"_hock",[x,14,2],n,c68(x-1.4,6,1,2.8,9,3,"skin"),c68(x-1.8,1,-2,3.6,6,4,"shadow"),c68(x-2,0,-3,1.7,3,5,"bone"),c68(x+.3,0,-3,1.7,3,5,"bone")))
    krrot[(n+"_hock",0)]=[-28,0,0]
titan68("krampus",kr68,km66,palette66((55,35,25),(192,160,114),(255,124,36),(28,20,17),(131,22,40)),krrot,"fur")
animation66("krampus",.72,wave66({"head":[6,10,0],"body":[3,0,2]}),kw66,ka66,.72)
for name in ("griever","hollow","krampus"):
    geo=json.loads((assets/f"geckolib/models/entity/{name}.geo.json").read_text())["minecraft:geometry"][0]["bones"]
    assert sum(len(b["cubes"]) for b in geo)>=30,name
    assert sum("rotation" in c for b in geo for c in b["cubes"])>=5,name

# v2.6.8 phase C: sculpted aerial monsters and crocodilian apex predator.
# Angel: open wing framework with individually angled torn feathers, slender
# torso and separate robe strips instead of a rectangular wing membrane.
an68=[root64,
 bone68("body",[0,22,0],"root",c68(-2.5,21,-2,5,5,4,"skin"),c68(-3,26,-2.5,6,4,5,"skin"),c68(-4,30,-3,8,2,6,"plate"),c68(-1,24,-3,2,6,1,"glow"),c68(-3,28,-3,2,4,1,"bone"),c68(1,28,-3,2,4,1,"bone")),
 bone68("head",[0,33,0],"body",c68(-2.5,33,-2.5,5,5,5,"bone"),c68(-2,38,-2,4,2,4,"skin"),c68(-1.5,32,-3,3,2,3,"bone"),c68(-2,36,-3,1.5,1,1,"glow"),c68(.5,36,-3,1.5,1,1,"glow")),
 bone68("halo",[0,43,0],"head",*[c68(math.cos(i*math.pi/4)*5-.7,43,math.sin(i*math.pi/4)*5-.7,1.4,1,3,"plate") for i in (0,1,2,4,5,6,7)])]
ar68={("body",4):[0,0,-20],("body",5):[0,0,20]}
for idx,i in enumerate((0,1,2,4,5,6,7)):ar68[("halo",idx)]=[0,-i*45,0]
for side,sign in (("left",1),("right",-1)):
    x=sign*5;n=side+"_wing"
    cubes=[c68(min(x,x+sign*11),28,3,11,2,2,"bone"),c68(min(x+sign*5,x+sign*12),25,4,7,1.5,1.5,"bone")]
    for i in range(5):
        u=x+sign*(1+i*2)
        cubes.append(c68(u-1,17+i,4,2,12-i*.7,1.2,"skin" if i%2 else "shadow"))
    an68.append(bone68(n,[x,29,3],"body",*cubes))
    ar68[(n,0)]=[0,0,sign*15];ar68[(n,1)]=[0,0,-sign*30]
    for i in range(5):ar68[(n,i+2)]=[8+i*3,0,sign*(12+i*4)]
    x2=sign*17;n2=n+"_outer"
    cubes=[c68(min(x2,x2+sign*10),27,4,10,1.7,1.7,"bone")]
    for i in range(6):
        u=x2+sign*(i*1.7);length=15-i*1.3
        cubes.append(c68(u-.85,28-length,5,1.7,length,1.1,"skin" if i%2 else "shadow"))
    an68.append(bone68(n2,[x2,29,4],n,*cubes))
    ar68[(n2,0)]=[0,0,sign*24]
    for i in range(6):ar68[(n2,i+1)]=[8,0,sign*(18+i*4)]
    x=sign*5;n=side+"_arm"
    an68.append(bone68(n,[x,30,0],"body",c68(x-1.25,22,-1,2.5,9,3,"bone"),c68(x-.9,15,-1,1.8,8,2,"skin"),c68(x-1.5,12,-2,3,4,3,"bone"),*[c68(x+u,9,-2, .7,4,1,"skin") for u in (-1.1,-.3,.5)]))
    ar68[(n,0)]=[0,0,sign*9];ar68[(n,1)]=[-12,0,sign*4]
    n=side+"_robe"
    an68.append(bone68(n,[sign*2,22,0],"body",*[c68(sign*2+u-1,3+(i%3)*2,-2+(i%2)*2,2,18-(i%3)*2,2,"shadow" if i%2 else "skin") for i,u in enumerate((-2,0,2))]))
    for i in range(3):ar68[(n,i)]=[(-1)**i*10,0,sign*(5+i*6)]
titan68("angel",an68,am66,palette66((105,20,35),(185,158,116),(255,49,90),(38,15,25),(148,107,58)),ar68,"armor")
animation66("angel",1.3,ai66,aw66,aa66,.8)
# Sovereign: floating skulls linked only by thin ceremonial skeletal struts.
# The exposed relic is surrounded by rotating-looking angled metal fragments.
ds68=[root64,
 bone68("body",[0,22,0],"root",c68(-1.5,17,-1.5,3,10,3,"shadow"),c68(-5,25,-2,10,2,4,"bone"),c68(-1,17,-4,2,7,2,"glow"),*[c68(x,21,-3,1.4,6,1.4,"bone") for x in (-4,-2,2,4)]),
 bone68("relic",[0,15,0],"body",c68(-1.7,12,-1.7,3.4,3.4,3.4,"glow"),c68(-3,11,-3,6,1,1,"plate"),c68(-3,11,2,6,1,1,"plate"),c68(-3,11,-2,1,1,4,"plate"),c68(2,11,-2,1,1,4,"plate"))]
dr68={("relic",0):[35,45,0]}
for i,x in enumerate((-9,0,9)):
    n="head_"+str(i);y=31+(4 if i==1 else 0)
    ds68.append(bone68(n,[x,y,0],"body",c68(x-2.5,y+2,-2.5,5,4.5,5,"bone"),c68(x-1.8,y,-2,3.6,2.5,4,"bone"),c68(x-2,y+3,-3,1.3,1.5,1,"glow"),c68(x+.7,y+3,-3,1.3,1.5,1,"glow"),c68(x-.5,y+1,-3,1,1,1,"shadow"),c68(x-2.5,y+6,-2.5,5,1,5,"plate"),*[c68(x+u,y+7,-2.5,.9,3+(u==0),1,"plate") for u in (-2,0,2)]))
    for j in (6,8):dr68[(n,j)]=[0,0,(-1 if j==6 else 1)*18]
for side,sign in (("left",1),("right",-1)):
    for i in range(2):
        x=sign*(7+i*3);y=26-i*8;n=side+"_arm_"+str(i)
        ds68.append(bone68(n,[sign*6,y,0],"body",c68(min(x,sign*6)-.6,y-2,-.6,abs(x-sign*6)+1.2,1.4,1.4,"bone"),c68(x-.7,y-7,-.7,1.4,6,1.4,"bone"),c68(x-1,y-8,-1,2,2,2,"plate")))
        dr68[(n,0)]=[0,0,sign*22]
        ds68.append(bone68(n+"_hand",[x,y-7,0],n,c68(x-1.5,y-10,-1.5,3,3,3,"bone"),*[c68(x+u,y-13,-2,.6,3.5,1,"bone") for u in (-1.2,-.4,.4,1.2)],c68(x-.7,y-10,-2.5,1.4,1.4,1,"glow")))
        for j in range(1,5):dr68[(n+"_hand",j)]=[20,0,(j-2.5)*9]
for i in range(3):
    n="fragment_"+str(i);y=7-i*3
    ds68.append(bone68(n,[0,9-i*3,0],"body",c68(-1.5+i*.25,y,-1.5+i*.25,3-i*.5,2,3-i*.5,"bone")))
    dr68[(n,0)]=[24+i*12,35+i*15,12]
titan68("dread_sovereign",ds68,dm66,palette66((34,38,48),(177,185,184),(0,229,255),(14,18,26),(82,65,118)),dr68,"armor")
animation66("dread_sovereign",1.8,di66,dw66,da66,.9)
# Maw: separate ribs around a narrow spine, long tapered skull, segmented
# jaw and diagonal limb anatomy. Keep original locomotion bone names.
mw68parts=[root64,
 bone68("body",[0,9,0],"root",c68(-2,9,-13,4,4,26,"bone"),c68(-3,6,-10,6,4,20,"shadow"),c68(-5,8,-12,10,5,5,"skin"),c68(-4,8,7,8,4,6,"skin")),
 bone68("neck",[0,10,-12],"body",c68(-4,8,-17,8,5,7,"skin"),c68(-2,13,-17,4,3,6,"bone")),
 bone68("head",[0,10,-15],"neck",c68(-6,9,-23,12,7,8,"bone"),c68(-5,9,-29,10,5,7,"skin"),c68(-3.8,9,-35,7.6,3.5,7,"bone"),c68(-2.5,10,-36,5,2,2,"skin"),c68(-6,13,-24,1,1.5,3,"glow"),c68(5,13,-24,1,1.5,3,"glow"),c68(-5,15,-23,3,2,4,"bone"),c68(2,15,-23,3,2,4,"bone")),
 bone68("jaw",[0,8,-17],"head",c68(-5,5,-25,10,2.5,9,"bone"),c68(-4,5,-35,8,2,11,"bone"),c68(-3,7,-33,6,1,12,"plate"),*[c68(x,7,z,.9,2.5,1,"bone") for z in range(-34,-19,3) for x in (-3.5,2.6)])]
mr68={("head",6):[0,0,-20],("head",7):[0,0,20]}
for z in range(-9,10,3):
    width=5.8-abs(z)*.10
    for sign in (-1,1):
        idx=len(mw68parts[1][3])
        mw68parts[1][3].extend([c68(sign*width-1,8,z,2,6,1.5,"bone"),c68(sign*width*.65-1,5,z,2,4,1.5,"bone")])
        mr68[("body",idx)]=[0,0,sign*28];mr68[("body",idx+1)]=[0,0,-sign*36]
    idx=len(mw68parts[1][3]);mw68parts[1][3].append(c68(-.8,13,z,1.6,3,2,"bone"));mr68[("body",idx)]=[-24,0,0]
for side,sign in (("left",1),("right",-1)):
    for end,z in (("front",-9),("rear",8)):
        x=sign*7;n=side+"_"+end
        mw68parts.append(bone68(n,[x,8,z],"body",c68(x-2.5,5,z-2.5,5,5,5,"skin"),c68(x-1.7,3,z-1.7,3.4,4,3.4,"bone")))
        mr68[(n,0)]=[0,0,sign*25]
        mw68parts.append(bone68(n+"_claw",[x,5,z],n,c68(x-2,1,z-3,4,4,5,"skin"),*[c68(x+u,0,z-5,1,2,3,"bone") for u in (-1.6,0,1.6)]))
        for j in range(1,4):mr68[(n+"_claw",j)]=[12,0,(j-2)*12]
parent="body";z=12
for i,(w,h,length) in enumerate(((7,6,9),(5,4,9),(3.5,3,8),(1.5,1.5,7))):
    n="tail_"+str(i)
    mw68parts.append(bone68(n,[0,9,z],parent,c68(-w/2,9-h/2,z,w,h,length,"skin"),c68(-.8,9+h/2,z,1.6,1.5,length-1,"bone")))
    parent=n;z+=length
titan68("abyssal_maw",mw68parts,mm66,palette66((43,55,57),(171,177,160),(0,191,165),(24,31,31),(109,29,31)),mr68,"muscle")
animation66("abyssal_maw",1.15,mi66,mw66,ma66,.95)
for name in ("angel","dread_sovereign","abyssal_maw"):
    geo=json.loads((assets/f"geckolib/models/entity/{name}.geo.json").read_text())["minecraft:geometry"][0]["bones"]
    anim=json.loads((assets/f"geckolib/animations/entity/{name}.animation.json").read_text())["animations"]
    assert sum(len(b["cubes"]) for b in geo)>=35,name
    assert sum("rotation" in c for b in geo for c in b["cubes"])>=8,name
    assert all(set(a["bones"])<={b["name"] for b in geo} for a in anim.values()),name

# v2.6.8 phase D1: round-local torch allocation and finite supply economy.
# Reserve colors by scoreboard identity, not current online player count.
# The native colored block/item layer is added in the subsequent phase.
torchcolors68=[
 ("Red","#FF3333"),("Blue","#3388FF"),("Green","#33DD55"),("Purple","#AA55FF"),
 ("Orange","#FF8800"),("Cyan","#33DDDD"),("Pink","#FF66BB"),("Yellow","#FFDD33"),
 ("White","#EEEEEE"),("Lime","#AAEE22"),("Magenta","#DD33DD"),("Teal","#008877")]
put("torch/init",[
    "scoreboard objectives add g68_color dummy",
    "scoreboard objectives add g68_torchround dummy",
    "scoreboard objectives add g68_placed dummy",
    "scoreboard players add #torch_epoch68 glade 1",
    "scoreboard players set #torch_next68 glade 0",
    "scoreboard players reset * g68_color",
    "scoreboard players reset * g68_placed",
    "execute as @a[tag=glade_runner] run function glade:torch/assign"])
# Epoch is separate from color so repeated enrollment cannot give a second stack.
put("torch/assign",[
    "execute unless score #state glade matches 1 run return 0",
    "execute if score @s g68_torchround = #torch_epoch68 glade run return 0",
    "execute if score #torch_next68 glade matches 12.. run return run tellraw @s "+msg("All twelve torch colors are already assigned.","red"),
    "scoreboard players operation @s g68_torchround = #torch_epoch68 glade",
    "scoreboard players add #torch_next68 glade 1",
    "scoreboard players operation @s g68_color = #torch_next68 glade",
    "scoreboard players set @s g68_placed 0",
    # Remove previous round's unused supplies once, not on respawn.
    "clear @s minecraft:torch",
    "give @s minecraft:torch 32",
    *[f"execute if score @s g68_color matches {i} run tellraw @s "+json.dumps([{"text":"Your trail color: ","color":"gray"},{"text":name,"color":color},{"text":" — 32 starting torches.","color":"white"}]) for i,(name,color) in enumerate(torchcolors68,1)]])
put("round/init",get("round/init").strip()+"\n"+call("torch/init"))
put("torch/tick",[
    "execute unless score #state glade matches 1 run return 0",
    "execute if score #g63_active glade matches 1 run return 0",
    "execute as @a[tag=glade_runner,gamemode=!spectator] unless score @s g68_torchround = #torch_epoch68 glade if score #torch_next68 glade matches ..11 run function glade:torch/assign"])
put("tick",get("tick").strip()+"\n"+call("torch/tick"))
# Each supply cache has a 70% chance of rolling a torch reward. Conditional
# amounts follow the agreed 30/40/20/10 distribution, not independent rolls.
loot68=lootroot65/"chests/winter_supply.json"
data68=json.loads(loot68.read_text())
entries68=[{"type":"minecraft:item","name":"minecraft:torch","weight":weight,"functions":[{"function":"minecraft:set_count","count":amount}]} for amount,weight in ((4,30),(8,40),(12,20),(16,10))]
data68["pools"].append({"rolls":1,"conditions":[{"condition":"minecraft:random_chance","chance":.7}],"entries":entries68})
loot68.write_text(json.dumps(data68))
assert len(torchcolors68)==len({color for _,color in torchcolors68})==12

# v2.6.8 phase D2: native standing and wall torch variants.
p=java/"Glade.java";j=p.read_text()
anchor68=" private static DeferredHolder<EntityType<?>,EntityType<Hunter>> register("
assert anchor68 in j
reg68=[
' private static final DeferredRegister.Blocks TRAIL_BLOCKS = DeferredRegister.createBlocks("glade");',
' private static final DeferredRegister.Items TRAIL_ITEMS = DeferredRegister.createItems("glade");']
for name,color in torchcolors68:
    key=name.lower()+"_torch";field=key.upper()
    reg68 += [
      f' public static final net.neoforged.neoforge.registries.DeferredBlock<net.minecraft.world.level.block.TorchBlock> {field} = TRAIL_BLOCKS.registerBlock("{key}",p->new net.minecraft.world.level.block.TorchBlock(net.minecraft.core.particles.ParticleTypes.FLAME,p),()->net.minecraft.world.level.block.state.BlockBehaviour.Properties.ofFullCopy(net.minecraft.world.level.block.Blocks.TORCH));',
      f' public static final net.neoforged.neoforge.registries.DeferredBlock<net.minecraft.world.level.block.WallTorchBlock> WALL_{field} = TRAIL_BLOCKS.registerBlock("wall_{key}",p->new net.minecraft.world.level.block.WallTorchBlock(net.minecraft.core.particles.ParticleTypes.FLAME,p),()->net.minecraft.world.level.block.state.BlockBehaviour.Properties.ofFullCopy(net.minecraft.world.level.block.Blocks.WALL_TORCH).overrideLootTable(java.util.Optional.of(net.minecraft.resources.ResourceKey.create(net.minecraft.core.registries.Registries.LOOT_TABLE,net.minecraft.resources.Identifier.fromNamespaceAndPath("glade","blocks/{key}")))));',
      f' public static final net.neoforged.neoforge.registries.DeferredItem<net.minecraft.world.item.StandingAndWallBlockItem> ITEM_{field} = TRAIL_ITEMS.registerItem("{key}",p->new net.minecraft.world.item.StandingAndWallBlockItem({field}.get(),WALL_{field}.get(),net.minecraft.core.Direction.DOWN,p));']
j=j.replace(anchor68,"\n".join(reg68)+"\n"+anchor68)
assert "bus.addListener(this::attributes);" in j
j=j.replace("bus.addListener(this::attributes);","TRAIL_BLOCKS.register(bus); TRAIL_ITEMS.register(bus); bus.addListener(this::attributes);")
p.write_text(j)
def json68(path,data):
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(data))
for name,color in torchcolors68:
    key=name.lower()+"_torch";rgb=tuple(int(color[i:i+2],16) for i in (1,3,5))
    # Pixel-art colored flame with bright core, brown handle and dark rim.
    pix=bytearray(16*16*4)
    for y in range(16):
        for x in range(16):
            rgba=None
            if y>=6 and x in (7,8):rgba=(103+(x-7)*36,65+(x-7)*18,35,255)
            if y in (3,4,5,6) and 6<=x<=9:rgba=(*rgb,255)
            if y in (1,2) and x in (7,8):rgba=(*rgb,255)
            if y==0 and x==7:rgba=(*rgb,255)
            if y in (3,4) and x in (7,8):rgba=(*(min(255,int(c*.4+153)) for c in rgb),255)
            if rgba:pix[(y*16+x)*4:(y*16+x)*4+4]=bytes(rgba)
    tex=assets/f"textures/block/{key}.png";tex.parent.mkdir(parents=True,exist_ok=True)
    scan=b"".join(b"\0"+bytes(pix[y*64:(y+1)*64]) for y in range(16))
    tex.write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",16,16,8,6,0,0,0))+chunk(b"IDAT",zlib.compress(scan))+chunk(b"IEND",b""))
    json68(assets/f"models/block/{key}.json",{"parent":"minecraft:block/template_torch","textures":{"torch":"glade:block/"+key},"render_type":"minecraft:cutout"})
    json68(assets/f"models/block/wall_{key}.json",{"parent":"minecraft:block/template_torch_wall","textures":{"torch":"glade:block/"+key},"render_type":"minecraft:cutout"})
    json68(assets/f"blockstates/{key}.json",{"variants":{"":{"model":"glade:block/"+key}}})
    json68(assets/f"blockstates/wall_{key}.json",{"variants":{"facing="+face:{"model":"glade:block/wall_"+key,"y":rot} for face,rot in (("east",0),("south",90),("west",180),("north",270))}})
    json68(assets/f"models/item/{key}.json",{"parent":"minecraft:item/generated","textures":{"layer0":"glade:block/"+key}})
    json68(assets/f"items/{key}.json",{"model":{"type":"minecraft:model","model":"glade:item/"+key}})
    json68(lootroot65/f"blocks/{key}.json",{"type":"minecraft:block","pools":[{"rolls":1,"entries":[{"type":"minecraft:item","name":"glade:"+key}]}]})
    json68(lootroot65/f"blocks/wall_{key}.json",{"type":"minecraft:block","pools":[{"rolls":1,"entries":[{"type":"minecraft:item","name":"glade:"+key}]}]})
    ll64=json.loads(lang.read_text())
    ll64["block.glade."+key]=name+" Trail Torch";ll64["block.glade.wall_"+key]=name+" Trail Torch"
    lang.write_text(json.dumps(ll64))
# Use the assigned native item for the starting stack. Conversion of cache
# torches and death preservation are implemented in the next integration pass.
assign68=get("torch/assign").splitlines()
idx68=assign68.index("give @s minecraft:torch 32")
assign68[idx68:idx68+1]=[f"execute if score @s g68_color matches {i} run give @s glade:{name.lower()}_torch 32" for i,(name,color) in enumerate(torchcolors68,1)]
put("torch/assign",assign68)
# v2.6.8 D3: conserve actual stack counts on conversion and death.
# Use native inventory slots rather than clear/give loops to avoid overflow.
p=java/"Glade.java";j=p.read_text()
anchor68=" private static DeferredHolder<EntityType<?>,EntityType<Hunter>> register("
items68=",".join("ITEM_"+name.upper()+"_TORCH.get()" for name,_ in torchcolors68)
native68=''' private static net.minecraft.world.item.Item[] trailItems68(){return new net.minecraft.world.item.Item[]{ITEMS68};}
 private static boolean isTrail68(net.minecraft.world.item.ItemStack stack){
  for(var item:trailItems68()) if(stack.is(item)) return true;
  return false;
 }
 private static final java.util.Map<java.util.UUID,java.util.List<net.minecraft.world.item.ItemStack>> heldTrail68=new java.util.HashMap<>();
 private static void keepTrail68(net.neoforged.neoforge.event.entity.living.LivingDropsEvent event){
  if(!(event.getEntity() instanceof net.minecraft.server.level.ServerPlayer player) || !player.entityTags().contains("glade_runner"))return;
  var saved=new java.util.ArrayList<net.minecraft.world.item.ItemStack>();
  event.getDrops().removeIf(drop->{if(isTrail68(drop.getItem())||drop.getItem().is(net.minecraft.world.item.Items.TORCH)){saved.add(drop.getItem().copy());return true;}return false;});
  if(!saved.isEmpty())heldTrail68.put(player.getUUID(),saved);
 }
 private static void restoreTrail68(net.neoforged.neoforge.event.entity.player.PlayerEvent.PlayerRespawnEvent event){
  if(!(event.getEntity() instanceof net.minecraft.server.level.ServerPlayer player))return;
  var saved=heldTrail68.remove(player.getUUID());
  if(saved!=null)for(var stack:saved){player.getInventory().add(stack);if(!stack.isEmpty())heldTrail68.computeIfAbsent(player.getUUID(),id->new java.util.ArrayList<>()).add(stack);}
 }
 private static void convertTrail68(net.neoforged.neoforge.event.tick.PlayerTickEvent.Post event){
  if(!(event.getEntity() instanceof net.minecraft.server.level.ServerPlayer player)||!player.entityTags().contains("glade_runner")||player.tickCount%10!=0)return;
  var board=((net.minecraft.server.level.ServerLevel)player.level()).getServer().getScoreboard();
  var obj=board.getObjective("g68_color");if(obj==null)return;
  var score=board.getPlayerScoreInfo(player,obj);if(score==null)return;
  int color=score.value();if(color<1||color>12)return;
  var desired=trailItems68()[color-1];var inv=player.getInventory();
  for(int slot=0;slot<inv.getContainerSize();slot++){
   var old=inv.getItem(slot);
   if(old.isEmpty()||(!old.is(net.minecraft.world.item.Items.TORCH)&&!isTrail68(old)))continue;
   if(!old.is(desired))inv.setItem(slot,new net.minecraft.world.item.ItemStack(desired,old.getCount()));
  }
 }
'''.replace("ITEMS68",items68)
j=j.replace(anchor68,native68+anchor68)
j=j.replace("TRAIL_BLOCKS.register(bus); TRAIL_ITEMS.register(bus);","TRAIL_BLOCKS.register(bus); TRAIL_ITEMS.register(bus); net.neoforged.neoforge.common.NeoForge.EVENT_BUS.addListener(Glade::keepTrail68); net.neoforged.neoforge.common.NeoForge.EVENT_BUS.addListener(Glade::restoreTrail68); net.neoforged.neoforge.common.NeoForge.EVENT_BUS.addListener(Glade::convertTrail68);")
p.write_text(j)
# Remove leftovers of every prior color only when a new epoch is assigned.
lines68=get("torch/assign").splitlines()
idx68=lines68.index("clear @s minecraft:torch")+1
lines68[idx68:idx68]=["clear @s glade:"+name.lower()+"_torch" for name,_ in torchcolors68]
put("torch/assign",lines68)
# D4: grant only the trail torch items permission to attach to blocks in
# adventure mode and permit breaking only the corresponding trail color.
# Components are on the registered item defaults, so all obtained stacks work.
p=java/"Glade.java";j=p.read_text()
# Use a command-side item modifier to apply adventure predicates without
# depending on unstable native constructors.
modifier68=Path("src/main/resources/data/glade/item_modifier")
for name,color in torchcolors68:
    key=name.lower()+"_torch"
    json68(modifier68/(key+".json"),{"function":"minecraft:set_components","components":{"minecraft:can_place_on":{"predicates":[{}]},"minecraft:can_break":{"predicates":[{"blocks":["glade:"+key,"glade:wall_"+key]}]}}})
# Apply only when the stack lacks placement permission, retaining count and
# avoiding repeated network inventory updates.
lines68=get("torch/tick").splitlines()
lines68.append("execute as @a[tag=glade_runner] run function glade:torch/permissions")
put("torch/tick",lines68)
perm68=[]
for slot in [*[f"hotbar.{i}" for i in range(9)],*[f"inventory.{i}" for i in range(27)],"weapon.offhand"]:
    for name,color in torchcolors68:
        key=name.lower()+"_torch"
        perm68.append(f"execute if items entity @s {slot} glade:{key}[!minecraft:can_place_on] run item modify entity @s {slot} glade:{key}")
put("torch/permissions",perm68)
# A dropped torch restored into a full inventory remains pending and is
# retried on subsequent ticks instead of silently vanishing.
j=j.replace("var desired=trailItems68()[color-1];var inv=player.getInventory();","var desired=trailItems68()[color-1];var inv=player.getInventory(); var pending=heldTrail68.remove(player.getUUID()); if(pending!=null)for(var stack:pending){inv.add(stack);if(!stack.isEmpty())heldTrail68.computeIfAbsent(player.getUUID(),id->new java.util.ArrayList<>()).add(stack);}")
p.write_text(j)
# D5: placement statistic, trail cleanup and colored particles.
# In 26.1 item modifiers are registry-dispatched by type.
for f in modifier68.glob("*_torch.json"):
    d=json.loads(f.read_text());d["type"]=d.pop("function");json68(f,d)
# Count successful block placements rather than right clicks or inventory uses.
p=java/"Glade.java";j=p.read_text()
anchor68=" private static net.minecraft.world.item.Item[] trailItems68()"
assert anchor68 in j
native68=''' private static final java.util.Map<net.minecraft.core.BlockPos,Integer> trailPositions68=new java.util.HashMap<>();
 private static void placedTrail68(net.neoforged.neoforge.event.level.BlockEvent.EntityPlaceEvent event){
  if(!(event.getEntity() instanceof net.minecraft.server.level.ServerPlayer player)||!player.entityTags().contains("glade_runner"))return;
  var level=(net.minecraft.server.level.ServerLevel)player.level();
  var id=net.minecraft.core.registries.BuiltInRegistries.BLOCK.getKey(event.getPlacedBlock().getBlock());
  if(!id.getNamespace().equals("glade")||!id.getPath().endsWith("_torch"))return;
  var server=level.getServer();var source=server.createCommandSourceStack().withLevel(level).withSuppressedOutput();
  server.getCommands().performPrefixedCommand(source,"scoreboard players add "+player.getScoreboardName()+" g68_placed 1");
  trailPositions68.put(event.getPos().immutable(),0);
 }
'''
j=j.replace(anchor68,native68+anchor68)
j=j.replace("NeoForge.EVENT_BUS.addListener(Glade::convertTrail68);","NeoForge.EVENT_BUS.addListener(Glade::convertTrail68); net.neoforged.neoforge.common.NeoForge.EVENT_BUS.addListener(Glade::placedTrail68);")
p.write_text(j)
# Track locations using persistent marker entities rather than scanning the maze.
# Marker lives in the same chunk as its torch and is cleaned when that chunk loads.
j=p.read_text()
j=j.replace("trailPositions68.put(event.getPos().immutable(),0);",'''var pos=event.getPos();
  server.getCommands().performPrefixedCommand(source,"execute positioned "+pos.getX()+" "+pos.getY()+" "+pos.getZ()+" unless entity @e[type=minecraft:marker,tag=g68_trail,distance=..0.2] run summon minecraft:marker ~ ~ ~ {Tags:[\\"g68_trail\\"]}");
  server.getCommands().performPrefixedCommand(source,"execute positioned "+pos.getX()+" "+pos.getY()+" "+pos.getZ()+" run scoreboard players operation @e[type=minecraft:marker,tag=g68_trail,distance=..0.2,limit=1] g68_torchround = #torch_epoch68 glade");''')
j=j.replace(" private static final java.util.Map<net.minecraft.core.BlockPos,Integer> trailPositions68=new java.util.HashMap<>();\n","")
p.write_text(j)
tag68=Path("src/main/resources/data/glade/tags/block/trail_torches.json")
json68(tag68,{"values":["glade:"+prefix+name.lower()+"_torch" for name,_ in torchcolors68 for prefix in ("","wall_")]})
put("torch/cleanup_marker",[
    "execute if block ~ ~ ~ #glade:trail_torches run setblock ~ ~ ~ minecraft:air",
    "kill @s"])
put("torch/marker_tick",[
    "execute unless score @s g68_torchround = #torch_epoch68 glade run return run function glade:torch/cleanup_marker",
    "execute unless block ~ ~ ~ #glade:trail_torches run return run kill @s",
    *[f"execute if block ~ ~ ~ glade:{prefix}{name.lower()}_torch run particle minecraft:dust{{color:[{','.join(str(round(int(color[i:i+2],16)/255,3)) for i in (1,3,5))}],scale:0.55}} ~0.5 ~{0.7 if not prefix else 0.8} ~0.5 0.02 0.03 0.02 0 1 normal @a[distance=..24]" for name,color in torchcolors68 for prefix in ("","wall_")]])
put("tick",get("tick").strip()+"\nexecute as @e[type=minecraft:marker,tag=g68_trail] at @s run function glade:torch/marker_tick")
# Add one dedicated award before the closing thank-you, shifting later slides.
cond68="if score #g63_best glade matches 1.."
sub68=[{"selector":"@a[tag=g63_award]","color":"white"},{"text":" — ","color":"gray"},{"score":{"name":"#g63_best","objective":"glade"},"color":"aqua"},{"text":" torches placed","color":"aqua"}]
put("finale/torch_award",[
    "tag @a remove g63_award",
    "scoreboard players set #g63_best glade 0",
    "execute as @a[tag=g63_roster] run scoreboard players operation #g63_best glade > @s g68_placed",
    "execute as @a[tag=g63_roster] if score @s g68_placed = #g63_best glade run tag @s add g63_award",
    f"execute {cond68} run title @a[tag=g63_roster] subtitle "+json.dumps(sub68),
    f"execute {cond68} run title @a[tag=g63_roster] title "+ceremony65("LIGHT OF CHRISTMAS"),
    f"execute {cond68} run tellraw @a[tag=g63_roster] "+json.dumps([{"text":"LIGHT OF CHRISTMAS: ","color":"gold"}]+sub68),
    f"execute {cond68} run tellraw @a[tag=g63_roster] "+msg("Someone took decorating the maze a little too seriously.","gray"),
    f"execute {cond68} run "+sound("block.note_block.chime","@a[tag=g63_roster]",.7,1)])
ft68=get("finale/tick")
for old,new in ((2100,2190),(2000,2090),(1900,1990),(1790,1880)):
    ft68=ft68.replace(f"matches {old}",f"matches {new}")
put("finale/tick",ft68.strip()+"\nexecute if score #g63_clock glade matches 1790 run function glade:finale/torch_award")
# D6: 26.1 adventure predicates use a single block predicate object.
for f in modifier68.glob("*_torch.json"):
    d=json.loads(f.read_text())
    for key in ("minecraft:can_place_on","minecraft:can_break"):
        d["components"][key]=d["components"][key]["predicates"][0]
    json68(f,d)
# Persist the pending torch count in the world scoreboard, rather than a
# process-local map. Restoring only subtracts the quantity actually inserted.
p=java/"Glade.java";j=p.read_text()
start=j.index(" private static final java.util.Map<java.util.UUID,java.util.List<net.minecraft.world.item.ItemStack>> heldTrail68")
end=j.index(" private static void convertTrail68",start)
j=j[:start]+''' private static void keepTrail68(net.neoforged.neoforge.event.entity.living.LivingDropsEvent event){
  if(!(event.getEntity() instanceof net.minecraft.server.level.ServerPlayer player)||!player.entityTags().contains("glade_runner"))return;
  int[] count={0};
  event.getDrops().removeIf(drop->{if(isTrail68(drop.getItem())||drop.getItem().is(net.minecraft.world.item.Items.TORCH)){count[0]+=drop.getItem().getCount();return true;}return false;});
  if(count[0]>0){
   var level=(net.minecraft.server.level.ServerLevel)player.level();var server=level.getServer();
   server.getCommands().performPrefixedCommand(server.createCommandSourceStack().withLevel(level).withSuppressedOutput(),"scoreboard players add "+player.getScoreboardName()+" g68_pending "+count[0]);
  }
 }
 private static void restoreTrail68(net.neoforged.neoforge.event.entity.player.PlayerEvent.PlayerRespawnEvent event){}
'''+j[end:]
start=j.index(" var pending=heldTrail68.remove")
end=j.index("\n",start)
j=j[:start]+''' var pendingObj=board.getObjective("g68_pending");
  if(pendingObj!=null && player.isAlive()){
   var pendingScore=board.getPlayerScoreInfo(player,pendingObj);
   if(pendingScore!=null && pendingScore.value()>0){
    int count=Math.min(64,pendingScore.value());var stack=new net.minecraft.world.item.ItemStack(desired,count);inv.add(stack);
    int inserted=count-stack.getCount();
    if(inserted>0){var level=(net.minecraft.server.level.ServerLevel)player.level();var server=level.getServer();
     server.getCommands().performPrefixedCommand(server.createCommandSourceStack().withLevel(level).withSuppressedOutput(),"scoreboard players remove "+player.getScoreboardName()+" g68_pending "+inserted);}
   }
  }'''+j[end:]
p.write_text(j)
lines68=get("torch/init").splitlines()
lines68.insert(0,"scoreboard objectives add g68_pending dummy")
lines68.insert(-1,"scoreboard players reset * g68_pending")
put("torch/init",lines68)
# v2.7 phase A1: retain the proven 26.1 platform; improve the imp and
# cap pursuit attributes of the fastest ground hunters.
imp70=[root64,
 bone68("body",[0,9,0],"root",c68(-2,7,-2,4,4,4),c68(-3,10,-2.5,6,5,5),c68(-2,12,-3,4,3,2,"plate"),c68(-1,9,-3,2,3,1,"shadow")),
 bone68("head",[0,15,-1],"body",c68(-4,15,-5,8,6,7),c68(-3,20,-4,6,3,5,"plate"),c68(-2.5,15,-7,5,3,3,"shadow"),c68(-3,18,-6,2,1.5,1,"glow"),c68(1,18,-6,2,1.5,1,"glow"),c68(-2,16,-7,1,2,1,"bone"),c68(1,16,-7,1,2,1,"bone")),
 bone68("tail",[0,9,3],"body",c68(-.8,8,3,1.6,1.6,6)),
 bone68("tail_tip",[0,9,9],"tail",c68(-.55,8.5,9,1.1,1.1,5),c68(-1.5,8,13,3,2,2,"plate"),c68(-.5,8.5,15,1,1,2,"bone"))]
ir70={("body",1):[-12,0,0],("tail",0):[-16,0,0],("tail_tip",1):[0,45,0]}
for side,sign in (("left",1),("right",-1)):
    x=sign*4;n=side+"_ear"
    imp70.append(bone68(n,[x,20,-2],"head",c68(min(x,x+sign*4),19,-2,4,2,1.5,"skin"),c68(sign*7-.6,20,-2,1.2,3,1.2,"plate")))
    ir70[(n,0)]=[0,0,sign*25]
    x=sign*3;n=side+"_horn"
    imp70.append(bone68(n,[x,22,0],"head",c68(x-1,21,-1,2,3,2,"bone"),c68(x+sign-.75,24,0,1.5,3,1.5,"bone"),c68(x+sign*2-.4,26,1,.8,2,.8,"bone")))
    ir70[(n,0)]=[0,0,-sign*18];ir70[(n,1)]=[35,0,-sign*30];ir70[(n,2)]=[60,0,-sign*25]
    x=sign*4;n=side+"_arm"
    imp70.append(bone68(n,[x,14,0],"body",c68(x-1.2,9,-1.5,2.4,5,3),c68(x-1,5,-2,2,5,2.5,"plate"),c68(x-1.5,3,-2.5,3,3,3),*[c68(x+u,1,-3,.65,3,1,"bone") for u in (-1.1,-.3,.5)]))
    ir70[(n,0)]=[0,0,sign*12];ir70[(n,1)]=[-15,0,0]
    x=sign*2;n=side+"_leg"
    imp70.append(bone68(n,[x,9,0],"root",c68(x-1.4,5,-2,2.8,4,3),c68(x-1,2,-.5,2,4,2,"shadow"),c68(x-1.5,0,-3,3,2,4,"plate"),c68(x-1.2,0,-4,.8,1.5,2,"bone"),c68(x+.4,0,-4,.8,1.5,2,"bone")))
    ir70[(n,0)]=[-22,0,0];ir70[(n,1)]=[25,0,0]
    x=sign*3;n=side+"_wing"
    imp70.append(bone68(n,[x,13,3],"body",c68(min(x,x+sign*7),13,3,7,1,1,"bone"),c68(min(x,x+sign*6),9,3,6,4,.8,"shadow"),c68(sign*7-.6,8,3,1.2,5,1,"plate"),c68(sign*9-.5,9,3,1,4,1,"bone")))
    ir70[(n,0)]=[0,0,sign*20];ir70[(n,2)]=[0,0,-sign*25]
titan68("imp",imp70,im66,palette66((144,37,28),(173,128,93),(255,126,46),(36,14,20),(89,30,29)),ir70,"muscle")
animation66("imp",.46,wave66(im66,.25),iw66,ia66,.45)
p=java/"Glade.java";j=p.read_text()
def speed70(m):
    original=m.group(0)
    speed=float(m.group(3))
    return m.group(1)+m.group(2)+str(min(speed,.32))
j,n70=re.subn(r'(e\.put\((?:STALKER|IMP|FROST_REVENANT)\.get\(\),Hunter\.stats\()(\d+,\s*)([.\d]+)',speed70,j)
assert n70==3,n70
p.write_text(j)
# Colored aura on live custom hunters, including manually summoned test mobs.
# Emissive texture layer is separate from this server-side visible effect.
aura70={"griever":"dark_red","stalker":"gray","hollow":"green","krampus":"dark_red","imp":"gold","frost_revenant":"aqua","abyssal_maw":"dark_aqua","dread_sovereign":"dark_purple","lurker":"blue","angel":"red","mimic":"dark_gray"}
lines70=[]
for kind,color in aura70.items():
    team="g70_"+kind[:10]
    lines70.extend([f"team add {team}",f"team modify {team} color {color}",f"team modify {team} collisionRule never"])
put("horror/aura_init70",lines70)
put("horror/aura70",[
    "execute if score #g63_active glade matches 1 run return 0",
    *[line for kind in aura70 for line in (f"team join g70_{kind[:10]} @e[type=glade:{kind},team=!g70_{kind[:10]}]",f"effect give @e[type=glade:{kind}] glowing 2 0 true")]])
put("round/init",get("round/init").strip()+"\n"+call("horror/aura_init70"))
put("tick",get("tick").strip()+"\nscoreboard players add #aura70 glade 1\nexecute if score #aura70 glade matches 20.. run function glade:horror/aura70\nexecute if score #aura70 glade matches 20.. run scoreboard players set #aura70 glade 0")
# v2.7 A2: emissive masks derived from the exact material UVs.
# The renderer layer uses the GeckoLib glowing texture convention.
material70={"griever":gr68,"stalker":s66,"hollow":ho68,"krampus":kr68,
 "imp":imp70,"frost_revenant":f66,"abyssal_maw":mw68parts,
 "dread_sovereign":ds68,"lurker":l66,"angel":an68}
for name,parts in material70.items():
    source=assets/f"textures/entity/{name}.png"
    raw=source.read_bytes();pos=8;payload=b""
    while pos<len(raw):
        length=struct.unpack(">I",raw[pos:pos+4])[0]
        if raw[pos+4:pos+8]==b"IDAT":payload+=raw[pos+8:pos+8+length]
        pos+=length+12
    scan=zlib.decompress(payload)
    assert len(scan)==512*2049 and all(scan[y*2049]==0 for y in range(512)),name
    pixels=b"".join(scan[y*2049+1:(y+1)*2049] for y in range(512))
    mask=bytearray(len(pixels))
    bones=json.loads((assets/f"geckolib/models/entity/{name}.geo.json").read_text())["minecraft:geometry"][0]["bones"]
    for bone,part in zip(bones,parts):
        assert bone["name"]==part[0],name
        for cube,(_,size,material) in zip(bone["cubes"],part[3]):
            if material!="glow":continue
            u,v=cube["uv"];w,h,d=map(math.ceil,size)
            for y in range(v,v+h+d):
                for x in range(u,u+2*(w+d)):
                    q=(y*512+x)*4
                    mask[q:q+4]=pixels[q:q+4]
    assert any(mask[3::4]),name
    scan=b"".join(b"\0"+bytes(mask[y*2048:(y+1)*2048]) for y in range(512))
    source.with_name(name+"_glowmask.png").write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",512,512,8,6,0,0,0))+chunk(b"IDAT",zlib.compress(scan))+chunk(b"IEND",b""))
# Register a GeckoLib AutoGlowingGeoLayer on each native hunter renderer.
# Keep the profile-based mimic renderer intact; it is intentionally disguised.
p=java/"Client.java";j=p.read_text()
j,n70=re.subn(r'c->new GeoEntityRenderer<>\(c,(Glade\.[A-Z_]+\.get\(\))\)',r'c->{var renderer=new GeoEntityRenderer<>(c,\1);return renderer;}',j)
assert n70==10,n70
p.write_text(j)
# Prefer local emissive materials rather than through-wall outlines for
# roaming hunters. Keep the original Fallen Angel special encounter outline.
put("horror/aura70",[
    "execute if score #g63_active glade matches 1 run return 0",
    *[f"effect clear @e[type=glade:{kind}] glowing" for kind in aura70 if kind!="angel"]])
# v2.7 B1: build an isolated winter island in the actual End, away from
# the vanilla dragon arena. Chunk-sized staged construction keeps each fill
# below the command limit and waits for forced chunks to become available.
endrng70=random.Random(27001)
endx70,endz70=4096,4096
endbuild70=[]
for cx in range(-6,7):
    for cz in range(-6,7):
        x=endx70+cx*16;z=endz70+cz*16
        cmds=[]
        for dx in range(0,16,4):
            for dz in range(0,16,4):
                a,b=x+dx,z+dz
                rx,rz=a+2-endx70,b+2-endz70
                d=math.hypot(rx,rz)
                if d>103+3*math.sin(math.atan2(rz,rx)*5):continue
                h=80+int(2*math.sin(rx/14)+2*math.cos(rz/18))
                if abs(rx)<42 and abs(rz)<48:h=80
                if d>70:
                    h+=int((d-70)*.82+6*math.sin(rx/8)*math.cos(rz/11))
                bottom= max(43,74-int((103-d)*.25))
                cmds.extend([fill(a,b,a+3,b+3,bottom,h-2,"stone"),fill(a,b,a+3,b+3,h-1,h-1,"packed_ice" if d>85 else "dirt"),fill(a,b,a+3,b+3,h,h,"snow_block")])
                # Irregular icy summit cap and scattered snowy spruce.
                if d>81 and h>95:cmds.append(fill(a,b,a+3,b+3,h-1,h,"packed_ice"))
                if 48<d<78 and endrng70.random()<.21:
                    tx,tz=a+1,b+1;th=endrng70.randint(5,8)
                    cmds.append(fill(tx,tz,tx,tz,h+1,h+th,"spruce_log"))
                    for yy in range(3,th+1):
                        w=1 if yy>=th-1 else 2
                        # Keep foliage within this forced chunk.
                        cmds.append(fill(max(x,tx-w),max(z,tz-w),min(x+15,tx+w),min(z+15,tz+w),h+yy,h+yy,"spruce_leaves[persistent=true]"))
                        if yy==th:cmds.append(setb(tx,h+yy+1,tz,"snow_block"))
                # Frozen pools on the lower terraces, outside the central plaza.
                if ((rx+54)**2+(rz-18)**2<13**2 or (rx-54)**2+(rz+18)**2<12**2):
                    cmds.extend([fill(a,b,a+3,b+3,h-1,h-1,"blue_ice"),fill(a,b,a+3,b+3,h,h,"packed_ice")])
        if cmds:endbuild70.append((x,z,cmds))
# Build controls are intentionally separate from the overworld setup.
put("end70/prepare",[
    "execute if score #endbuild70 glade matches 1 run return 0",
    "scoreboard players set #endready70 glade 0",
    "scoreboard players set #endbuild70 glade 1",
    "tellraw @a "+msg("Preparing the winter sanctuary in the End.","aqua"),
    call("end70/load_0")])
for i,(x,z,cmds) in enumerate(endbuild70):
    put(f"end70/load_{i}",[f"execute in minecraft:the_end run forceload add {x} {z}",f"schedule function glade:end70/terrain_{i} 5t replace"])
    put(f"end70/terrain_{i}",[
        *["execute in minecraft:the_end run "+c for c in cmds],
        f"execute in minecraft:the_end run forceload remove {x} {z}",
        call(f"end70/load_{i+1}") if i+1<len(endbuild70) else call("end70/terrain_done")])
put("end70/terrain_done",[
    "scoreboard players set #endbuild70 glade 0",
    "scoreboard players set #endready70 glade 1",
    "tellraw @a "+msg("Winter sanctuary terrain is ready.","green")])
# Deliberately do not redirect extraction until the palace and arrival
# platform are constructed and tested.
assert len(endbuild70)>100
# v2.7 B2: detailed vanilla winter architecture. Coordinates are relative
# to the isolated End island; all structure commands are clipped per chunk.
endarch70=[]
def ef70(x,z,X,Z,y,Y,block):
    assert x<=X and z<=Z and y<=Y
    for xx in range(x,X+1,16):
        for zz in range(z,Z+1,16):
            endarch70.append((xx,zz,min(xx+15,X),min(zz+15,Z),y,Y,block))
def eb70(x,y,z,block):ef70(x,z,x,z,y,y,block)
# Arrival promenade and central celebration plaza.
ef70(-41,-47,41,47,81,111,"air")
ef70(-5,-46,5,42,80,80,"polished_andesite")
ef70(-18,2,18,31,80,80,"smooth_quartz")
for x in range(-18,19,6):
    for z in range(2,32,6):
        eb70(x,80,z,"sea_lantern")
for x in (-7,7):
    for z in range(-42,42,8):
        ef70(x,z,x,z,81,84,"dark_oak_fence")
        eb70(x,85,z,"lantern")
# Palace at the northern end: white stone, blue roofs and warm gold trim.
ef70(-29,-43,29,-13,80,80,"polished_diorite")
ef70(-25,-40,25,-16,81,102,"quartz_bricks")
ef70(-23,-38,23,-18,82,101,"air")
ef70(-24,-39,24,-17,81,81,"smooth_quartz")
ef70(-24,-39,24,-17,102,102,"dark_prismarine")
ef70(-4,-16,4,-16,82,89,"air")
for x in range(-20,21,8):
    for z in (-40,-16):
        ef70(x-1,z,x+1,z,86,95,"light_blue_stained_glass")
        ef70(x-2,z,x-2,z,83,101,"quartz_pillar")
        ef70(x+2,z,x+2,z,83,101,"quartz_pillar")
for z in range(-34,-20,7):
    for x in (-25,25):
        ef70(x,z-1,x,z+1,86,95,"light_blue_stained_glass")
# Four corner towers and one taller central spire.
for tx,tz,radius,height in [(-25,-40,5,110),(25,-40,5,110),(-25,-16,5,110),(25,-16,5,110),(0,-34,6,119)]:
    ef70(tx-radius,tz-radius,tx+radius,tz+radius,81,height,"quartz_bricks")
    ef70(tx-radius+1,tz-radius+1,tx+radius-1,tz+radius-1,82,height-1,"air")
    for y in range(88,height-1,7):
        for x,z in ((tx-radius,tz),(tx+radius,tz),(tx,tz-radius),(tx,tz+radius)):
            eb70(x,y,z,"light_blue_stained_glass")
            eb70(x,y+1,z,"light_blue_stained_glass")
    ef70(tx-radius-1,tz-radius-1,tx+radius+1,tz+radius+1,height,height,"gold_block")
    for k in range(radius+1):
        rr=radius+1-k
        ef70(tx-rr,tz-rr,tx+rr,tz+rr,height+1+k*2,height+2+k*2,"dark_prismarine")
    eb70(tx,height+3+radius*2,tz,"sea_lantern")
# Main hall furnishings, accessible from the south entrance.
ef70(-2,-37,2,-18,81,81,"red_carpet")
for x in (-15,15):
    ef70(x-3,-34,x+3,-23,82,82,"dark_oak_planks")
    for z in range(-33,-23,2):
        eb70(x-4,82,z,"spruce_stairs[facing=east]")
        eb70(x+4,82,z,"spruce_stairs[facing=west]")
        eb70(x,83,z,"flower_pot")
for x in (-10,10):
    for z in (-34,-22):
        ef70(x,z,x,z,98,100,"iron_chain")
        eb70(x,97,z,"lantern")
# Ten furnished cottages, individually varied roof and trim colors.
for side in (-1,1):
    for i,z in enumerate((-3,7,17,27,37)):
        x=side*30;lo=x-5;hi=x+5;front=z-4;back=z+4
        wall=("spruce_planks","dark_oak_planks","stripped_spruce_log","bricks","white_terracotta")[i]
        roof=("dark_prismarine","red_nether_bricks","dark_oak_planks","bricks","spruce_planks")[i]
        ef70(lo,front,hi,back,80,80,"stone_bricks")
        ef70(lo,front,hi,back,81,85,wall)
        ef70(lo+1,front+1,hi-1,back-1,81,85,"air")
        doorx=hi if side<0 else lo
        ef70(doorx,z,doorx,z,81,82,"air")
        for zz in (front,back):
            ef70(x-1,zz,x+1,zz,83,84,"glass_pane")
        for xx in (lo,hi):
            for zz in (front,back):ef70(xx,zz,xx,zz,81,85,"stripped_dark_oak_log")
        for k in range(5):
            ef70(lo-1+k,front-1,lo-1+k,back+1,86+k,86+k,roof)
            ef70(hi+1-k,front-1,hi+1-k,back+1,86+k,86+k,roof)
            ef70(lo+k,front,hi-k,front,86+k,86+k,wall)
            ef70(lo+k,back,hi-k,back,86+k,86+k,wall)
            if k%2==0:
                ef70(lo-1+k,front-1,lo-1+k,back+1,87+k,87+k,"snow_block")
                ef70(hi+1-k,front-1,hi+1-k,back+1,87+k,87+k,"snow_block")
        ef70(x-1,front-1,x+1,back+1,91,91,roof)
        ef70(x+2,back-1,x+3,back,86,93,"bricks")
        eb70(x+2,94,back-1,"campfire")
        eb70(x,85,z,"lantern")
        eb70(x-3,81,z-2,"bookshelf")
        eb70(x-2,81,z-2,"barrel")
        eb70(x+2,81,z+2,"spruce_stairs[facing=west]")
        eb70(x+1,81,z+2,"spruce_planks")
        eb70(x+1,82,z+2,"flower_pot")
        ef70(x-1,z-1,x+1,z+1,81,81,"red_carpet")
        eb70(doorx,84,z,"lantern")
        ef70(min(doorx,side*19),z,max(doorx,side*19),z,80,80,"polished_andesite")
# The central Christmas tree has stepped irregular evergreen branches,
# inset colored ornaments, gold star and wrapped gifts.
ef70(-1,17,1,19,81,103,"spruce_log")
for y in range(84,104):
    rr=max(1,9-(y-84)//3)
    for x in range(-rr,rr+1):
        for z in range(18-rr,19+rr):
            if math.hypot(x,z-18)<=rr+.35 and (y%3!=0 or abs(x)+abs(z-18)<rr):
                block="spruce_leaves[persistent=true]"
                if abs(math.hypot(x,z-18)-rr)<1 and endrng70.random()<.12:
                    block=endrng70.choice(["redstone_block","gold_block","blue_ice","sea_lantern"])
                eb70(x,y,z,block)
ef70(0,18,0,18,104,108,"gold_block")
ef70(-2,18,2,18,106,106,"gold_block")
ef70(0,16,0,20,106,106,"gold_block")
for i,(x,z) in enumerate([(-7,13),(7,13),(-5,23),(5,23),(-9,18),(9,18)]):
    ef70(x,z,x+2,z+2,81,82,("red_wool","green_wool","blue_wool")[i%3])
    ef70(x+1,z,x+1,z+2,83,83,"yellow_wool")
    ef70(x,z+1,x+2,z+1,83,83,"yellow_wool")
# Keep all pieces ordered within each chunk, even for walls and roofs that
# cross chunk boundaries. Force and release only the current chunk.
archchunks70={}
for x,z,X,Z,y,Y,block in endarch70:
    for cx in range(x//16,X//16+1):
        for cz in range(z//16,Z//16+1):
            a,b=max(x,cx*16),max(z,cz*16)
            A,B=min(X,cx*16+15),min(Z,cz*16+15)
            archchunks70.setdefault((cx,cz),[]).append(fill(endx70+a,endz70+b,endx70+A,endz70+B,y,Y,block))
arch70=sorted(archchunks70.items())
put("end70/terrain_done",[call("end70/arch_load_0")])
for i,((cx,cz),cmds) in enumerate(arch70):
    x,z=endx70+cx*16,endz70+cz*16
    put(f"end70/arch_load_{i}",[f"execute in minecraft:the_end run forceload add {x} {z}",f"schedule function glade:end70/arch_build_{i} 5t replace"])
    put(f"end70/arch_build_{i}",[*["execute in minecraft:the_end run "+c for c in cmds],f"execute in minecraft:the_end run forceload remove {x} {z}",call(f"end70/arch_load_{i+1}") if i+1<len(arch70) else call("end70/ready")])
put("end70/ready",["scoreboard players set #endbuild70 glade 0","scoreboard players set #endready70 glade 1","tellraw @a "+msg("Winter sanctuary and palace are ready.","green")])
assert len(arch70)>20
# v2.7 C1: dimension-aware extraction and ceremony.
# Only a fully constructed sanctuary is eligible for teleportation.
# Retain the original overworld ending as a fallback during development.
arrival70=f"{endx70} 82 {endz70+5}"
stage70=f"{endx70} 82 {endz70+35}"
put("end70/arrive",[
    "execute in minecraft:the_end run tp @s "+arrival70+" 180 0",
    "effect give @s resistance infinite 4 true",
    "effect give @s saturation infinite 0 true",
    "effect give @s slow_falling 10 0 true",
    "title @s subtitle "+msg("Explore while your fellow survivors escape.","aqua"),
    "title @s title "+msg("WINTER SANCTUARY","gold")])
put("finale/finish",get("finale/finish").strip()+"\nexecute if score #endready70 glade matches 1 run function glade:end70/arrive")
# Ceremony starts only after the existing online roster quorum completes.
# Preserve scores frozen at each individual player's extraction.
lines70=get("finale/start").splitlines()
for i,l in enumerate(lines70):
    if l.startswith("tp @a[tag=g63_roster]"):
        lines70[i]="execute unless score #endready70 glade matches 1 run "+l
        lines70.insert(i+1,"execute if score #endready70 glade matches 1 in minecraft:the_end run tp @a[tag=g63_roster] "+stage70+" 180 0")
        break
put("finale/start",lines70)
# Explicit dimension on return is required; bare tp would remain in the End.
lines70=get("finale/return").splitlines()
for i,l in enumerate(lines70):
    if l.startswith("tp @a[tag=g63_roster]"):
        lines70[i]="execute in minecraft:overworld run "+l
        break
lines70.insert(1,"effect clear @a[tag=g63_roster] saturation")
put("finale/return",lines70)
# Send celebration particles to the actual ceremony location.
ft70=get("finale/tick").splitlines();new70=[]
for l in ft70:
    if "run particle minecraft:firework" in l:
        pre,particle=l.split(" run particle ",1)
        new70.append(pre+" unless score #endready70 glade matches 1 run particle "+particle)
        new70.append(pre+f" if score #endready70 glade matches 1 in minecraft:the_end run particle minecraft:firework {endx70} 95 {endz70+18} 8 5 8 .15 80 force @a[tag=g63_roster]")
    else:new70.append(l)
put("finale/tick",new70)
# Keep escaped players away from void and hostile vanilla End encounters.
put("end70/protect",[
    "execute unless score #endready70 glade matches 1 run return 0",
    "execute in minecraft:the_end as @a[tag=g63_roster,tag=g63_done,x=4000,y=0,z=4000,dx=192,dy=65,dz=192] run tp @s "+arrival70,
    "execute in minecraft:the_end positioned "+arrival70+" run kill @e[type=minecraft:enderman,distance=..115]",
    "execute in minecraft:the_end positioned "+arrival70+" run kill @e[type=minecraft:shulker,distance=..115]",
    "execute in minecraft:the_end positioned "+arrival70+" run particle minecraft:snowflake ~ ~12 ~ 28 9 28 .01 35 normal @a[distance=..100]"])
put("tick",get("tick").strip()+"\nexecute if entity @a[tag=g63_done] if score #aura70 glade matches 0 run function glade:end70/protect")
# Start background End construction after overworld generation, but do not
# block the stable extraction fallback if it is unfinished.
put("build/ring_finish",get("build/ring_finish").strip()+"\nexecute unless score #endready70 glade matches 1 run function glade:end70/prepare")
# v2.7 D1: the World Ender is an original, cinematic-only giant.
# Build at manageable model scale, then enlarge using the entity scale
# attribute. A 60 model-unit silhouette at scale 32 is ~120 blocks tall.
world70=[root64,
 bone68("body",[0,25,0],"root",c68(-8,19,-5,16,11,13),c68(-10,29,-6,20,12,14,"plate"),c68(-8,40,-5,16,8,12),c68(-5,27,-8,10,15,3,"bone"),c68(-4,40,-8,8,5,3,"plate")),
 bone68("neck",[0,45,0],"body",c68(-6,44,-5,12,9,10),c68(-5,49,-7,10,7,9,"plate")),
 bone68("head",[0,53,-4],"neck",c68(-6,52,-10,12,7,11),c68(-5,53,-15,10,4,7,"plate"),c68(-4,55,-16,8,2,3,"shadow"),c68(-6,56,-11,2,2,3,"glow"),c68(4,56,-11,2,2,3,"glow"),c68(-6,58,-8,4,2,6,"plate"),c68(2,58,-8,4,2,6,"plate")),
 bone68("jaw",[0,52,-5],"head",c68(-5,49,-16,10,3,12,"skin"),c68(-4,52,-14,8,1,8,"glow"),*[c68(x,52,-15,1,2,1,"bone") for x in (-4,-2,0,2,4)])]
wr70={("body",2):[-10,0,0],("neck",1):[15,0,0]}
wm70={"body":[1.5,0,1],"neck":[2,2,0],"head":[2,3,0],"jaw":[4,0,0]}
for side,sign in (("left",1),("right",-1)):
    x=sign*8;n=side+"_leg"
    world70.append(bone68(n,[x,25,1],"root",c68(x-4,14,-4,8,13,9,"plate"),c68(x-3,5,-2,6,11,7),c68(x-4,0,-7,8,6,13,"plate"),*[c68(x+u,0,-9,2,3,4,"bone") for u in (-3,0,3)]))
    wr70[(n,0)]=[-17,0,sign*7];wr70[(n,1)]=[15,0,0]
    x=sign*11;n=side+"_arm"
    world70.append(bone68(n,[x,41,0],"body",c68(x-3,34,-3,6,9,7,"plate"),c68(x-2.5,27,-6,5,9,5),c68(x-3,25,-8,6,4,5,"skin"),*[c68(x+u,23,-9,1.3,4,2,"bone") for u in (-2,0,2)]))
    wr70[(n,0)]=[0,0,sign*17];wr70[(n,1)]=[-30,0,0]
    wm70[n]=[4,0,sign*2]
# Layered back plates, with bright narrow cores and dark armored edges.
for i,(y,z,h) in enumerate([(25,8,7),(32,8,9),(39,7,11),(46,6,10),(53,3,6)]):
    n=f"spine_{i}"
    world70.append(bone68(n,[0,y,z],"body" if i<4 else "neck",c68(-2,y,z,4,h,7,"plate"),c68(-.8,y+1,z+4,1.6,h-1,3,"glow"),c68(-1,y+h-1,z+3,2,3,3,"glow")))
    wr70[(n,0)]=[30,0,0];wr70[(n,1)]=[30,0,0]
parent="body"
for i in range(7):
    z=7+i*7;y=max(5,22-i*3);w=max(2,9-i)
    n=f"tail_{i}"
    world70.append(bone68(n,[0,y,z],parent,c68(-w/2,y-w/2,z,w,w,8,"plate"),c68(-1,y+w/2,z+2,2,max(2,6-i),4,"glow")))
    wm70[n]=[0,3+i,0];parent=n
titan68("world_ender",world70,wm70,palette66((45,48,53),(138,152,161),(58,218,255),(15,20,27),(65,77,87)),wr70,"armor")
animation66("world_ender",3.4,wave66(wm70,.3),wave66(wm70,.6),{"jaw":{"rotation":[[0,0,0],[35,0,0],[35,0,0],[0,0,0]]},"head":{"rotation":[[0,0,0],[-12,0,0],[0,0,0],[0,0,0]]}},5.0)
geo70=assets/"geckolib/models/entity/world_ender.geo.json"
g70=json.loads(geo70.read_text())
g70["minecraft:geometry"][0]["description"].update({"visible_bounds_width":12,"visible_bounds_height":8,"visible_bounds_offset":[0,2,0]})
geo70.write_text(json.dumps(g70))
# Register using the same native hunter renderer; no AI or damage in cinematic.
p=java/"Glade.java";j=p.read_text()
anchor70=" private static DeferredHolder<EntityType<?>,EntityType<Hunter>> register("
assert j.count(anchor70)==1
j=j.replace(anchor70,' public static final DeferredHolder<EntityType<?>,EntityType<Hunter>> WORLD_ENDER = register("world_ender",1.4f,3.8f);\n'+anchor70)
j=j.replace("  e.put(HOLLOW.get(),","  e.put(WORLD_ENDER.get(),Hunter.stats(100,.01,0,1,1).build());\n  e.put(HOLLOW.get(),")
p.write_text(j)
p=java/"Client.java";j=p.read_text()
anchor70="  e.registerEntityRenderer(Glade.HOLLOW.get(),"
assert j.count(anchor70)==1
j=j.replace(anchor70,"  e.registerEntityRenderer(Glade.WORLD_ENDER.get(),c->new GeoEntityRenderer<>(c,Glade.WORLD_ENDER.get()));\n"+anchor70)
p.write_text(j)
put("end70/world_ender_test",[
    f"execute in minecraft:the_end run summon glade:world_ender {endx70} 90 {endz70+88} {{NoAI:1b,Invulnerable:1b,Silent:1b,PersistenceRequired:1b,Tags:[\"g70_kaiju\"]}}",
    "execute in minecraft:the_end as @e[tag=g70_kaiju] run attribute @s minecraft:scale base set 32",
    "execute in minecraft:the_end as @e[tag=g70_kaiju] run data merge entity @s {Rotation:[180f,0f]}"])
put("end70/world_ender_clear",["execute in minecraft:the_end run kill @e[tag=g70_kaiju]"])
# v2.7 D2: post-credits awakening sequence. Keep the giant anchored
# and rise it by teleport rather than pathfinding through the island.
put("end70/awaken",[
    "execute unless score #endready70 glade matches 1 run return 0",
    "execute in minecraft:the_end run forceload add 4080 4176 4111 4191",
    "stopsound @a[tag=g63_roster]",
    "title @a[tag=g63_roster] times 10 50 15",
    "title @a[tag=g63_roster] subtitle "+msg("Something is moving beyond the mountains.","gray"),
    "title @a[tag=g63_roster] title "+msg("","white"),
    "execute as @a[tag=g63_roster] at @s run playsound minecraft:entity.warden.heartbeat master @s ~ ~ ~ 1 .55",
    "execute as @a[tag=g63_roster] at @s run playsound minecraft:entity.ender_dragon.growl master @s ~ ~ ~ 2 .5",
    "execute in minecraft:the_end run kill @e[tag=g70_kaiju]",
    f"execute in minecraft:the_end run summon glade:world_ender {endx70} -35 {endz70+88} {{NoAI:1b,Invulnerable:1b,Silent:1b,NoGravity:1b,PersistenceRequired:1b,Tags:[\"g70_kaiju\"],Rotation:[180f,0f]}}",
    "execute in minecraft:the_end as @e[tag=g70_kaiju] run attribute @s minecraft:scale base set 32"])
put("end70/rise",[
    "execute in minecraft:the_end as @e[tag=g70_kaiju] at @s run tp @s ~ ~0.65 ~ 180 0",
    "execute in minecraft:the_end positioned 4096 105 4184 run particle minecraft:cloud ~ ~ ~ 16 3 12 .07 24 force @a[tag=g63_roster]"])
put("end70/roar",[
    "execute as @a[tag=g63_roster] at @s run playsound minecraft:entity.ender_dragon.growl master @s ~ ~ ~ 4 .5",
    "execute as @a[tag=g63_roster] at @s run playsound minecraft:entity.warden.roar master @s ~ ~ ~ 2 .55",
    "title @a[tag=g63_roster] times 5 60 15",
    "title @a[tag=g63_roster] title "+msg("THE WORLD ENDER","dark_aqua")])
put("end70/rumble",[
    "execute as @a[tag=g63_roster] at @s run playsound minecraft:block.basalt.break master @s ~ ~ ~ 1 .5",
    "execute as @a[tag=g63_roster] at @s run particle minecraft:cloud ~ ~.2 ~ 5 .1 5 .03 12 normal @s"])
# Layer charge particles from the tail toward the head, in discrete
# phases. Actual fullbright render layer remains a separate client task.
for i in range(6):
    z=4184+min(46,(5-i)*9);y=96+i*16
    put(f"end70/charge_{i}",[
        f"execute in minecraft:the_end positioned 4096 {y} {z} run particle minecraft:dust{{color:[0.1,0.75,1.0],scale:4.0}} ~ ~ ~ 4 5 4 .01 90 force @a[tag=g63_roster]",
        f"execute as @a[tag=g63_roster] at @s run playsound minecraft:block.beacon.ambient master @s ~ ~ ~ 1 {0.6+i*.16:.2f}"])
ft70=get("finale/tick").splitlines()
ft70=[l.replace("matches 2190..","matches 2190.. unless score #endready70 glade matches 1") if "run function glade:finale/return" in l else l for l in ft70]
assert any("unless score #endready70" in l and "finale/return" in l for l in ft70)
ft70.extend([
    "execute if score #endready70 glade matches 1 if score #g63_clock glade matches 2190 run function glade:end70/awaken",
    "execute if score #endready70 glade matches 1 if score #g63_clock glade matches 2200..2391 run function glade:end70/rise",
    *[f"execute if score #endready70 glade matches 1 if score #g63_clock glade matches {t} run function glade:end70/rumble" for t in range(2195,2390,20)],
    "execute if score #endready70 glade matches 1 if score #g63_clock glade matches 2400 run function glade:end70/roar",
    *[f"execute if score #endready70 glade matches 1 if score #g63_clock glade matches {2430+i*15} run function glade:end70/charge_{i}" for i in range(6)],
    "execute if score #endready70 glade matches 1 if score #g63_clock glade matches 2580.. run function glade:finale/return"])
put("finale/tick",ft70)
put("finale/return",[
    "execute in minecraft:the_end run kill @e[tag=g70_kaiju]",
    "execute in minecraft:the_end run forceload remove 4080 4176 4111 4191",
    *get("finale/return").splitlines()])
# v2.7 E: directed beam, scripted impact and deterministic restoration.
# Face the palace to the north (yaw 180); the audience faces south.
# The End minimum build height is zero, so start the giant at y=1
# rather than below the void damage threshold and rise to y=89.
put("end70/awaken",get("end70/awaken").replace("4096 -35 4184","4096 1 4184").strip()+"\nexecute in minecraft:the_end as @a[tag=g63_roster] at @s run tp @s ~ ~ ~ 0 0")
put("end70/rise",get("end70/rise").replace("~0.65","~0.46").strip())
# Position beam from the approximate scaled mouth to the palace facade.
# Sample overlapping points along its path, with a bright core and cyan halo.
beam70=[]
for i in range(65):
    t=i/64
    x=4096;y=196+(94-196)*t;z=4154+(4079-4154)*t
    beam70.extend([
        f"execute in minecraft:the_end run particle minecraft:dust{{color:[0.82,0.97,1.0],scale:3.0}} {x} {y:.2f} {z:.2f} .6 .6 .6 0 3 force @a[tag=g63_roster]",
        f"execute in minecraft:the_end run particle minecraft:dust{{color:[0.02,0.65,1.0],scale:4.0}} {x} {y:.2f} {z:.2f} 1.8 1.8 1.8 0 3 force @a[tag=g63_roster]"])
put("end70/beam",beam70)
put("end70/fire",[
    "execute as @a[tag=g63_roster] at @s run playsound minecraft:entity.warden.sonic_boom master @s ~ ~ ~ 2 .6",
    "execute as @a[tag=g63_roster] at @s run playsound minecraft:entity.ender_dragon.growl master @s ~ ~ ~ 2 .5",
    "execute as @a[tag=g63_roster] at @s run playsound minecraft:block.beacon.power_select master @s ~ ~ ~ 2 .5",
    call("end70/beam")])
# Controlled visual damage only: remove parts of the palace facade and
# cottage roofs, add debris and smoke, never use real explosions or fire.
damage70=[
    (-18,-16,-13,-15,92,99),(-5,-16,5,-15,91,101),(13,-16,18,-15,90,100),
    (-27,-19,-23,-14,103,109),(23,-19,27,-14,103,109),
    (-33,3,-28,8,88,91),(28,13,33,18,88,91),(-33,23,-28,28,88,91)]
for i,(x,z,X,Z,y,Y) in enumerate(damage70):
    put(f"end70/impact_{i}",[
        f"execute in minecraft:the_end run forceload add {endx70+x} {endz70+z} {endx70+X} {endz70+Z}",
        "execute in minecraft:the_end run "+fill(endx70+x,endz70+z,endx70+X,endz70+Z,y,Y,"air"),
        f"execute in minecraft:the_end run particle minecraft:explosion_emitter {endx70+(x+X)/2} {(y+Y)/2} {endz70+(z+Z)/2} 1 1 1 0 3 force @a[tag=g63_roster]",
        f"execute in minecraft:the_end run particle minecraft:campfire_cosy_smoke {endx70+(x+X)/2} {Y} {endz70+(z+Z)/2} 2 2 2 .02 40 force @a[tag=g63_roster]",
        "execute as @a[tag=g63_roster] at @s run playsound minecraft:entity.generic.explode master @s ~ ~ ~ .8 .65"])
put("end70/blackout",[
    "stopsound @a[tag=g63_roster]",
    "effect give @a[tag=g63_roster] blindness 4 0 true",
    "effect give @a[tag=g63_roster] darkness 4 0 true",
    "title @a[tag=g63_roster] clear"])
# Once everyone is home, restore damaged structures using the existing
# deterministic architecture builder, not the full terrain generation.
put("end70/restore",[
    "scoreboard players set #endready70 glade 0",
    "scoreboard players set #endbuild70 glade 1",
    call("end70/arch_load_0")])
ft70=get("finale/tick").splitlines()
ft70=[l.replace("matches 2580..","matches 2710..") if "run function glade:finale/return" in l else l for l in ft70]
ft70.extend([
    "execute if score #endready70 glade matches 1 if score #g63_clock glade matches 2530 run function glade:end70/fire",
    "execute if score #endready70 glade matches 1 if score #g63_clock glade matches 2531..2640 run function glade:end70/beam",
    *[f"execute if score #endready70 glade matches 1 if score #g63_clock glade matches {2550+i*10} run function glade:end70/impact_{i}" for i in range(len(damage70))],
    "execute if score #endready70 glade matches 1 if score #g63_clock glade matches 2660 run function glade:end70/blackout"])
put("finale/tick",ft70)
put("finale/return",get("finale/return").strip()+"\nexecute if score #endready70 glade matches 1 run function glade:end70/restore")
# Block new rounds until restoration completes, if the end was constructed.
# Do not modify the original registration / host-only bell requirements.
# v2.7 integration: guard the host against starting during reconstruction.
put("winter/arm",[
    "execute if score #endbuild70 glade matches 1 run tellraw @s "+msg("The winter sanctuary is being prepared. Arm the bell once it is ready.","yellow"),
    "execute if score #endbuild70 glade matches 1 run return 0",
    *get("winter/arm").splitlines()])
# Preserve the original fallback when End generation has not started.
# Release all affected impact chunks after reconstruction, including chunks
# that were explicitly loaded for the attack.
put("end70/ready",get("end70/ready").strip()+"\nexecute in minecraft:the_end run forceload remove 4080 4176 4111 4191")
# Maintain visible, proximity-limited glow accents pending the client layer.
# Particles do not render a persistent silhouette through maze walls.
glowpoints70={"griever":(1.9,"1.0,0.15,0.08"),"stalker":(.8,"1.0,0.18,0.12"),"hollow":(1.9,"0.3,1.0,0.35"),"krampus":(2.1,"1.0,0.4,0.1"),"imp":(1.2,"1.0,0.42,0.12"),"frost_revenant":(1.65,"0.2,0.85,1.0"),"abyssal_maw":(.75,"0.0,0.85,0.65"),"dread_sovereign":(2.1,"0.1,0.9,1.0"),"lurker":(.6,"0.0,0.8,1.0"),"angel":(1.7,"1.0,0.1,0.25"),"mimic":(1.55,"0.8,0.1,0.1")}
put("horror/localglow70",[
    "execute if score #g63_active glade matches 1 run return 0",
    *[f"execute as @e[type=glade:{n}] at @s if entity @a[distance=..24] run particle minecraft:dust{{color:[{color}],scale:0.45}} ~ ~{y} ~ .17 .12 .17 0 3 normal @a[distance=..24]" for n,(y,color) in glowpoints70.items()]])
put("tick",get("tick").strip()+"\nexecute if score #aura70 glade matches 0 run function glade:horror/localglow70")
# v2.7.1: GeckoLib's modern fluent layer registration.
# Explicitly use the intersection render state through a generic helper.
p=java/"Client.java";j=p.read_text()
j=re.sub(r'c->\{var renderer=new GeoEntityRenderer<>\(c,(Glade\.[A-Z_]+\.get\(\))\);return renderer;\}',r'c->new GeoEntityRenderer<>(c,\1).withRenderLayer(com.geckolib.renderer.layer.builtin.AutoGlowingGeoLayer::new)',j)
# Keep World Ender baseline renderer until its dedicated mask is generated.
assert j.count("withRenderLayer(")==10,j
p.write_text(j)
# v2.7.1b: use the renderer's raw layer factory boundary, since the
# vanilla EntityRenderState type does not statically express GeckoLib's
# injected GeoRenderState interface. The runtime state is supplied by GeckoLib.
p=java/"Client.java";j=p.read_text()
j=j.replace("com.geckolib.renderer.layer.builtin.AutoGlowingGeoLayer::new","renderer->new com.geckolib.renderer.layer.builtin.AutoGlowingGeoLayer(renderer)")
assert j.count("withRenderLayer(")==10
# Apply the same layer to the kaiju and derive its mask from material UVs.
j=j.replace("c->new GeoEntityRenderer<>(c,Glade.WORLD_ENDER.get())","c->new GeoEntityRenderer<>(c,Glade.WORLD_ENDER.get()).withRenderLayer(renderer->new com.geckolib.renderer.layer.builtin.AutoGlowingGeoLayer(renderer))")
p.write_text(j)
name="world_ender"
source=assets/f"textures/entity/{name}.png"
raw=source.read_bytes();pos=8;payload=b""
while pos<len(raw):
    length=struct.unpack(">I",raw[pos:pos+4])[0]
    if raw[pos+4:pos+8]==b"IDAT":payload+=raw[pos+8:pos+8+length]
    pos+=length+12
scan=zlib.decompress(payload)
assert len(scan)==512*2049
pixels=b"".join(scan[y*2049+1:(y+1)*2049] for y in range(512))
mask=bytearray(len(pixels))
bones=json.loads(geo70.read_text())["minecraft:geometry"][0]["bones"]
for bone,part in zip(bones,world70):
    assert bone["name"]==part[0]
    for cube,(_,size,material) in zip(bone["cubes"],part[3]):
        if material!="glow":continue
        u,v=cube["uv"];w,h,d=map(math.ceil,size)
        for y in range(v,v+h+d):
            for x in range(u,u+2*(w+d)):
                q=(y*512+x)*4;mask[q:q+4]=pixels[q:q+4]
assert any(mask[3::4])
scan=b"".join(b"\0"+bytes(mask[y*2048:(y+1)*2048]) for y in range(512))
source.with_name(name+"_glowmask.png").write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",512,512,8,6,0,0,0))+chunk(b"IDAT",zlib.compress(scan))+chunk(b"IEND",b""))
# v2.7.2 A: shared hidden portal transition and false victory.
# Keep each escaped player in the overworld until the roster is complete.
put("finale/finish",get("finale/finish").replace("execute if score #endready70 glade matches 1 run function glade:end70/arrive","").strip())
# Build a supported concealed portal-like chamber under the existing mosaic.
# A custom gateway trigger routes directly to the sanctuary, not the dragon arena.
put("end72/portal_prepare",[
    "execute in minecraft:overworld run fill 364 -52 102 370 -45 108 obsidian",
    "execute in minecraft:overworld run fill 365 -51 103 369 -45 107 air",
    "execute in minecraft:overworld run fill 365 -51 103 369 -51 107 black_concrete",
    "execute in minecraft:overworld run fill 365 -52 103 369 -52 107 crying_obsidian",
    "execute in minecraft:overworld run fill 365 -45 103 369 -45 107 polished_deepslate",
    "execute in minecraft:the_end run forceload add 4080 4096 4111 4127"])
put("end72/portal_begin",[
    "execute if score #g63_active glade matches 1 run return 0",
    "execute if score #portal72 glade matches 1.. run return 0",
    "execute unless score #endready70 glade matches 1 run function glade:finale/start",
    "execute unless score #endready70 glade matches 1 run return 0",
    "execute as @a[tag=g63_roster,tag=!g63_done] run function glade:finale/snapshot",
    "scoreboard players set #state glade 0",
    "scoreboard players set #hunt glade 0",
    "kill @e[tag=glade_mob]",
    "tag @a[tag=g63_roster] remove glade_runner",
    call("end72/portal_prepare"),
    "execute in minecraft:overworld run tp @a[tag=g63_roster] 367.5 -44 105.5 0 0",
    "effect give @a[tag=g63_roster] resistance 15 4 true",
    "scoreboard players set #portal72 glade 1",
    sound("block.piston.extend","@a[tag=g63_roster]",1,.55)])
put("end72/portal_open",[
    "execute in minecraft:overworld run fill 365 -45 103 369 -45 107 air",
    "execute in minecraft:overworld positioned 367 -50 105 run particle minecraft:reverse_portal ~ ~ ~ 2 1 2 .1 120 force @a[tag=g63_roster]",
    sound("block.end_portal.spawn","@a[tag=g63_roster]",1,.7)])
put("end72/portal_tick",[
    "scoreboard players add #portal72 glade 1",
    "execute if score #portal72 glade matches 30 run function glade:end72/portal_open",
    "execute if score #portal72 glade matches 45..79 in minecraft:overworld as @a[tag=g63_roster,x=365,y=-52,z=103,dx=4,dy=3,dz=4] run function glade:end70/arrive",
    "execute if score #portal72 glade matches 80 run function glade:finale/start",
    "execute if score #portal72 glade matches 80 run scoreboard players set #portal72 glade 0"])
# Replace the existing completion quorum and host force entry, not the
# headless finale/start function used by existing regression tests.
for n in ("round/tick","finale/force"):
    put(n,get(n).replace("run function glade:finale/start","run function glade:end72/portal_begin").strip())
put("round/init",get("round/init").strip()+"\nscoreboard players set #portal72 glade 0")
put("tick",get("tick").strip()+"\nexecute if score #portal72 glade matches 1.. run function glade:end72/portal_tick")
put("stop",get("stop").strip()+"\nscoreboard players set #portal72 glade 0")
# Escape progress uses online roster counts, preserving original award snapshots.
put("end72/wait",[
    "scoreboard players set #escaped72 glade 0",
    "scoreboard players set #total72 glade 0",
    "execute as @a[tag=g63_roster] run scoreboard players add #total72 glade 1",
    "execute as @a[tag=g63_roster,tag=g63_done] run scoreboard players add #escaped72 glade 1",
    "title @a[tag=g63_done] actionbar "+json.dumps([{"text":"Escaped: ","color":"gold"},{"score":{"name":"#escaped72","objective":"glade"}},{"text":" / "},{"score":{"name":"#total72","objective":"glade"}}])])
put("tick",get("tick").strip()+"\nexecute if score #state glade matches 1 if entity @a[tag=g63_done] if score #aura70 glade matches 0 run function glade:end72/wait")
# Adapt the existing six Christmas note-block arrangements, retaining
# their melodies but slowing, detuning and layering hollow bell echoes.
for i in range(6):
    lines=[]
    for line in get(f"winter/song_{i}").splitlines():
        m=re.search(r"matches (\d+) run (.*playsound minecraft:)(\S+) (.*) ([\d.]+) ([\d.]+)$",line)
        if not m:continue
        t,_,instrument,_,vol,pitch=m.groups()
        tt=1+(int(t)-1)*2
        p=max(.5,min(2,float(pitch)*.67))
        lines.append(f"execute if score #haunt_clock72 glade matches {tt} run "+sound("block.note_block.chime","@a[tag=g63_roster]",.38,round(p,4)))
        if instrument.endswith("harp"):
            lines.append(f"execute if score #haunt_clock72 glade matches {tt+5} run "+sound("block.note_block.bell","@a[tag=g63_roster]",.18,round(max(.5,p*.94),4)))
    assert lines,i
    put(f"end72/song_{i}",lines)
put("end72/music",[
    "scoreboard players add #haunt_clock72 glade 1",
    *[f"execute if score #haunt_song72 glade matches {i} run function glade:end72/song_{i}" for i in range(6)],
    "execute if score #haunt_clock72 glade matches 680.. run scoreboard players add #haunt_song72 glade 1",
    "execute if score #haunt_clock72 glade matches 680.. run scoreboard players set #haunt_clock72 glade 0",
    "execute if score #haunt_song72 glade matches 6.. run scoreboard players set #haunt_song72 glade 0"])
# All post-ceremony apocalypse timestamps move 1200 ticks (60 seconds).
# Existing overworld fallback remains at 2190.
ft72=[]
for line in get("finale/tick").splitlines():
    if "if score #endready70 glade matches 1" in line and ("glade:end70/" in line or "glade:finale/return" in line):
        line=re.sub(r"(#g63_clock glade matches )(\d+)(?:\.\.(\d*))?",lambda m:m[1]+str(int(m[2])+1200)+(".."+(str(int(m[3])+1200) if m[3] else "") if m[3] is not None else ""),line)
    ft72.append(line)
ft72.append("execute if score #endready70 glade matches 1 if score #g63_clock glade matches 1..3389 run function glade:end72/music")
put("finale/tick",ft72)
lines72=[]
for l in get("finale/start").splitlines():
    if "playsound minecraft:music.end" in l:l="execute unless score #endready70 glade matches 1 run "+l
    lines72.append(l)
lines72.extend(["scoreboard players set #haunt_clock72 glade 0","scoreboard players set #haunt_song72 glade 0"])
put("finale/start",lines72)
put("end70/roar",[l for l in get("end70/roar").splitlines() if "title " not in l])
put("finale/return",get("finale/return").strip()+"\nexecute in minecraft:overworld run fill 365 -45 103 369 -45 107 polished_deepslate\nexecute in minecraft:the_end run forceload remove 4080 4096 4111 4127")
# v2.7.2 B: guaranteed viewing lane and supported lighting.
# Move the audience to the north side of the island facing south.
# Move the tree out of the central sightline, and remove the south ridge
# within the reveal corridor. Build a flat viewing platform with rails.
put("end72/view_lane",[
    "execute in minecraft:the_end run forceload add 4080 4096 4111 4191",
    "execute in minecraft:the_end run fill 4080 81 4128 4111 126 4143 air",
    "execute in minecraft:the_end run fill 4080 81 4144 4111 126 4159 air",
    "execute in minecraft:the_end run fill 4080 81 4160 4111 126 4175 air",
    "execute in minecraft:the_end run fill 4080 81 4176 4111 126 4191 air",
    "execute in minecraft:the_end run fill 4085 80 4128 4107 80 4167 polished_andesite",
    "execute in minecraft:the_end run fill 4084 81 4128 4084 81 4167 quartz_bricks",
    "execute in minecraft:the_end run fill 4108 81 4128 4108 81 4167 quartz_bricks",
    "execute in minecraft:the_end run fill 4084 81 4168 4108 81 4168 quartz_bricks"])
# A nearer giant reduces the render-distance and entity-tracking problem.
# The giant is cinematic only, and its feet are initially below the terrain.
put("end70/awaken",get("end70/awaken").replace("4096 1 4184","4096 1 4172").replace("4080 4176 4111 4191","4080 4160 4111 4191").replace("execute in minecraft:the_end as @a[tag=g63_roster] at @s run tp @s ~ ~ ~ 0 0","execute in minecraft:the_end run tp @a[tag=g63_roster] 4096 82 4135 0 -30").strip()+"\nexecute in minecraft:the_end positioned 4096 90 4172 run particle minecraft:flash{color:[1.0,1.0,1.0,1.0]} ~ ~ ~ 0 0 0 0 1 force @a[tag=g63_roster]\n"+sound("entity.lightning_bolt.thunder","@a[tag=g63_roster]",1,.65))
# Avoid clipping the giant into a distant mountain, and retain its
# chunk tickets until the cinematic is done.
put("end70/rise",get("end70/rise").replace("4096 105 4184","4096 105 4172").strip())
# Make the lane part of every build and restoration. A separate delayed
# stage allows the forced chunks to load before the fills.
put("end72/lane_load",["execute in minecraft:the_end run forceload add 4080 4096 4111 4191","schedule function glade:end72/lane_finish 20t replace"])
ready72=get("end70/ready").splitlines()
put("end70/ready",[call("end72/lane_load")])
put("end72/lane_finish",[call("end72/view_lane"),*ready72,"execute in minecraft:the_end run forceload remove 4080 4096 4111 4191"])
# Lanterns in the exterior extraction region are replaced with solid
# froglights, avoiding detached items when supports change.
for f in root.glob("build/*.mcfunction"):
    updated=[]
    for line in f.read_text().splitlines():
        m=re.match(r"(setblock|fill) (-?\d+) (-?\d+) (-?\d+)(?: (-?\d+) (-?\d+) (-?\d+))? (?:minecraft:)?lantern(?:\[[^\]]+\])?(.*)$",line)
        if m and int(m[2])>=253 and int(m[2])<=392:
            line=re.sub(r"(?:minecraft:)?lantern(?:\[[^\]]+\])?","minecraft:ochre_froglight",line)
        updated.append(line)
    f.write_text("\n".join(updated)+"\n")
# Replace unsupported lantern placements in the End cottages and palace.
# Froglights provide warm light even if the nearby wall is destroyed.
for f in root.glob("end70/arch_build_*.mcfunction"):
    f.write_text(re.sub(r"\blantern(?:\[[^\]]+\])?(?=\s|$)","ochre_froglight",f.read_text()))
# Increase localized glow strength and differentiate every hunter.
glow72={"griever":(1.9,"1.0,0.12,0.12"),"stalker":(.8,"0.95,0.95,0.95"),"hollow":(1.9,"0.33,1.0,0.33"),"krampus":(2.1,"1.0,0.46,0.0"),"imp":(1.2,"1.0,0.87,0.2"),"frost_revenant":(1.65,"0.33,0.8,1.0"),"abyssal_maw":(.75,"0.0,0.9,0.66"),"dread_sovereign":(2.1,"0.73,0.33,1.0"),"lurker":(.6,"0.2,0.47,1.0"),"angel":(1.7,"1.0,0.13,0.27"),"mimic":(1.55,"1.0,0.4,0.67")}
put("horror/localglow70",[
    "execute if score #g63_active glade matches 1 run return 0",
    *[f"execute as @e[type=glade:{n}] at @s if entity @a[distance=..32] run particle minecraft:dust{{color:[{color}],scale:0.8}} ~ ~{y} ~ .15 .08 .15 0 5 normal @a[distance=..32]" for n,(y,color) in glow72.items()]])
# Update the emissive masks and their corresponding base texture pixels
# using the same chosen palette. This preserves the detailed geometry.
for name,(height,color) in glow72.items():
    maskpath=assets/f"textures/entity/{name}_glowmask.png"
    if not maskpath.exists():continue
    def decode72(path):
        raw=path.read_bytes();pos=8;payload=b""
        while pos<len(raw):
            length=struct.unpack(">I",raw[pos:pos+4])[0]
            if raw[pos+4:pos+8]==b"IDAT":payload+=raw[pos+8:pos+8+length]
            pos+=length+12
        scan=zlib.decompress(payload)
        return bytearray(b"".join(scan[y*2049+1:(y+1)*2049] for y in range(512)))
    def encode72(path,pixels):
        scan=b"".join(b"\0"+bytes(pixels[y*2048:(y+1)*2048]) for y in range(512))
        path.write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",512,512,8,6,0,0,0))+chunk(b"IDAT",zlib.compress(scan))+chunk(b"IEND",b""))
    basepath=assets/f"textures/entity/{name}.png"
    mask=decode72(maskpath);base=decode72(basepath)
    rgb=bytes(round(float(c)*255) for c in color.split(","))
    for q in range(0,len(mask),4):
        if mask[q+3]:
            mask[q:q+3]=rgb;base[q:q+3]=rgb
    encode72(maskpath,mask);encode72(basepath,base)
# v2.7.2 C: apocalypse spectacle. Use visual-only lightning and
# deterministic meteor trails; avoid actual damage or persistent fire.
# Move viewers to the side of the palace-to-kaiju beam, facing the reveal.
# The creature faces north; its front is the negative model Z direction.
# Use a near reveal point, stable chunk tickets, and a dramatic head rise.
put("end70/awaken",get("end70/awaken").replace("4096 82 4135 0 -30","4087 82 4135 -14 -25").strip()+"\nexecute in minecraft:the_end run forceload add 4080 4128 4111 4191")
# The scaled creature's head is around 108 blocks above its origin.
# Anchor the beam to its final position, with a broad white core and cyan halo.
beam72=[]
for i in range(82):
    t=i/81
    y=196+(94-196)*t;z=4144+(4079-4144)*t
    beam72.extend([
        f"execute in minecraft:the_end run particle minecraft:dust{{color:[0.93,0.99,1.0],scale:3.8}} 4096 {y:.2f} {z:.2f} .65 .65 .65 0 4 force @a[tag=g63_roster]",
        f"execute in minecraft:the_end run particle minecraft:dust{{color:[0.05,0.65,1.0],scale:4.0}} 4096 {y:.2f} {z:.2f} 2.1 2.1 2.1 0 4 force @a[tag=g63_roster]"])
put("end70/beam",beam72)
# Lightning is visual particles along a jagged column, with thunder;
# avoids fire, damage and conversion of nearby living entities.
for i,(x,z) in enumerate([(4062,4153),(4130,4154),(4050,4115),(4141,4117),(4073,4182),(4120,4178)]):
    rng=random.Random(7200+i);lx=x;lz=z;cmd=[]
    for y in range(84,191,3):
        lx+=rng.choice((-1,0,1));lz+=rng.choice((-1,0,1))
        cmd.append(f"execute in minecraft:the_end run particle minecraft:end_rod {lx} {y} {lz} .3 1.5 .3 0 7 force @a[tag=g63_roster]")
    cmd.extend([f"execute in minecraft:the_end run particle minecraft:flash{{color:[1.0,1.0,1.0,1.0]}} {x} 100 {z} 0 0 0 0 1 force @a[tag=g63_roster]",sound("entity.lightning_bolt.thunder","@a[tag=g63_roster]",.85,.7)])
    put(f"end72/lightning_{i}",cmd)
# Meteor tracks are animated in 24 steps, diagonal from high sky to
# side mountains. Each head has bright fire and a trailing smoke plume.
meteor72=[(4047,4163,4065,4148),(4148,4170,4126,4154),(4051,4126,4061,4117),(4140,4110,4122,4090),(4070,4190,4055,4165),(4123,4190,4140,4164)]
for i,(x,z,X,Z) in enumerate(meteor72):
    for k in range(24):
        t=k/23;px=x+(X-x)*t;pz=z+(Z-z)*t;py=205-(205-94)*t
        put(f"end72/meteor_{i}_{k}",[
            f"execute in minecraft:the_end run particle minecraft:flame {px:.2f} {py:.2f} {pz:.2f} .65 .65 .65 .025 22 force @a[tag=g63_roster]",
            f"execute in minecraft:the_end run particle minecraft:lava {px:.2f} {py:.2f} {pz:.2f} .5 .5 .5 0 5 force @a[tag=g63_roster]",
            f"execute in minecraft:the_end run particle minecraft:large_smoke {px:.2f} {py+4:.2f} {pz:.2f} 1.2 2 1.2 .025 20 force @a[tag=g63_roster]",
            *([f"execute in minecraft:the_end run particle minecraft:explosion_emitter {X} 94 {Z} 1 1 1 0 4 force @a[tag=g63_roster]",sound("entity.generic.explode","@a[tag=g63_roster]",1,.55)] if k==23 else [])])
ft72=get("finale/tick").splitlines()
# 3390 awakening follows the full 60 second post-ceremony pause.
# Delay the beam and destruction by 260 ticks to give the sky events time.
for i,l in enumerate(ft72):
    if any("glade:end70/"+name in l for name in ("fire","beam","impact_","blackout")) or ("if score #endready70 glade matches 1" in l and "glade:finale/return" in l):
        ft72[i]=re.sub(r"(#g63_clock glade matches )(\d+)(?:\.\.(\d*))?",lambda m:m[1]+str(int(m[2])+260)+(".."+(str(int(m[3])+260) if m[3] else "") if m[3] is not None else ""),l)
for i in range(6):
    for t in (3405+i*33,3660+i*31,3990+i*13):
        ft72.append(f"execute if score #endready70 glade matches 1 if score #g63_clock glade matches {t} run function glade:end72/lightning_{i}")
    for k in range(24):
        t=3430+i*68+k*2
        ft72.append(f"execute if score #endready70 glade matches 1 if score #g63_clock glade matches {t} run function glade:end72/meteor_{i}_{k}")
put("finale/tick",ft72)
# Release all reveal tickets after return, not just the old location.
put("finale/return",get("finale/return").strip()+"\nexecute in minecraft:the_end run forceload remove 4080 4128 4111 4191")
# Fix the portal-floor support on replays. Avoid clearing the shaft when
# the fallback overworld ending is being tested.
# A fullwidth floor in the viewing lane covers terrain holes.
# The portal destination remains a scripted gateway, not a vanilla portal.
# v2.7.3 A: independent display beam, physical illumination and
# readable kaiju armor even on clients without working emissive layers.
# Brighten the base texture and add luminous armor seams to the mask.
base73=assets/"textures/entity/world_ender.png"
mask73=assets/"textures/entity/world_ender_glowmask.png"
base=decode72(base73);mask=decode72(mask73)
for bone in json.loads(geo70.read_text())["minecraft:geometry"][0]["bones"]:
    for cube in bone["cubes"]:
        u,v=cube["uv"];w,h,d=map(math.ceil,cube["size"])
        for yy in range(v,v+h+d):
            for xx in range(u,u+2*(w+d)):
                q=(yy*512+xx)*4
                if not base[q+3]:continue
                if mask[q+3]:
                    base[q:q+3]=bytes((105,238,255));mask[q:q+3]=bytes((105,238,255))
                else:
                    for k in range(3):base[q+k]=min(255,int(base[q+k]*1.45+35))
                    if bone["name"]!="jaw" and (xx-u)%9 in (0,1) and (yy-v)%7<5:
                        base[q:q+3]=bytes((40,155,205));mask[q:q+4]=bytes((40,155,205,255))
encode72(base73,base);encode72(mask73,mask)
# Preload all relevant body/beam chunks, including the off-axis lights.
put("end70/awaken",get("end70/awaken").replace("4096 1 4172","4096 1 4172").strip()+"\nexecute in minecraft:the_end run forceload add 4064 4128 4127 4191")
# Real light blocks are placed only into air, and are removed only if
# still light blocks. A fixed final-pose lattice avoids leaving trails.
lights73=[]
for y in range(92,211,7):
    for x in (4077,4085,4096,4107,4115):
        for z in (4143,4153,4163,4173,4183):
            lights73.append((x,y,z))
put("end73/lights_on",[f"execute in minecraft:the_end if block {x} {y} {z} air run setblock {x} {y} {z} light[level=15]" for x,y,z in lights73])
put("end73/lights_off",[f"execute in minecraft:the_end if block {x} {y} {z} light run setblock {x} {y} {z} air" for x,y,z in lights73])
# A fullbright physical display beam is independent of particle settings.
# Construct overlapping segments along the existing mouth-to-palace line.
def display73(x,y,z,block,scale,tag):
    sx,sy,sz=scale
    nbt={"block_state":{"Name":"minecraft:"+block},"brightness":{"block":15,"sky":15},"view_range":4.0,"shadow_radius":0.0,"Tags":[tag],"transformation":{"translation":[-sx/2,-sy/2,-sz/2],"left_rotation":[0.,0.,0.,1.],"scale":[sx,sy,sz],"right_rotation":[0.,0.,0.,1.]}}
    return f"execute in minecraft:the_end run summon minecraft:block_display {x:.3f} {y:.3f} {z:.3f} "+json.dumps(nbt,separators=(",",":"))
beam73=["execute in minecraft:the_end run kill @e[tag=g73_beam]"]
for i in range(76):
    t=i/75;y=196+(94-196)*t;z=4144+(4079-4144)*t
    beam73.append(display73(4096,y,z,"cyan_stained_glass",(3.6,3.6,3.6),"g73_beam"))
    beam73.append(display73(4096,y,z,"sea_lantern",(1.45,2.0,2.0),"g73_beam"))
put("end73/beam_show",beam73)
put("end73/beam_hide",["execute in minecraft:the_end run kill @e[tag=g73_beam]"])
put("end70/fire",[call("end73/beam_show"),*get("end70/fire").splitlines()])
put("end70/blackout",[call("end73/beam_hide"),*get("end70/blackout").splitlines()])
# Keep return and emergency stop deterministic.
for n in ("finale/return","stop"):
    put(n,[call("end73/beam_hide"),call("end73/lights_off"),"execute in minecraft:the_end run forceload remove 4064 4128 4127 4191",*get(n).splitlines()])
# Light up at the end of the rise, before the charge starts.
ft73=get("finale/tick").splitlines()
ft73.append("execute if score #endready70 glade matches 1 if score #g63_clock glade matches 3592 run function glade:end73/lights_on")
put("finale/tick",ft73)
# v2.7.3 B: animate the cinematic creature independently of vanilla AI.
# NoAI suppresses pathfinding, but the GeckoLib strike trigger is explicitly
# sent from the server when the cinematic reaches its charge phase.
p=java/"Hunter.java";j=p.read_text()
anchor73="  super.tick();"
assert j.count(anchor73)==1
j=j.replace(anchor73,anchor73+'''
  if (getType()==Glade.WORLD_ENDER.get()) {
   if (level() instanceof ServerLevel) {
    if (entityTags().contains("g73_strike")) {
     entityTags().remove("g73_strike");
     triggerAnim("motion","strike");
    }
    setDeltaMovement(0,0,0);
   }
   return;
  }
''',1)
p.write_text(j)
# Deliberate, slow breathing, head scanning, arm motion and tail movement.
idle73=wave66(wm70,1.0)
idle73["body"]={"rotation":[[0,0,0],[4,0,2],[0,0,0],[-3,0,-2],[0,0,0]]}
idle73["neck"]={"rotation":[[0,0,0],[-9,8,0],[0,0,0],[6,-8,0],[0,0,0]]}
idle73["head"]={"rotation":[[0,0,0],[-8,12,0],[0,0,0],[5,-12,0],[0,0,0]]}
idle73["jaw"]={"rotation":[[0,0,0],[9,0,0],[0,0,0],[5,0,0],[0,0,0]]}
strike73={
    "body":{"rotation":[[0,0,0],[-7,0,0],[5,0,0],[5,0,0],[0,0,0]]},
    "neck":{"rotation":[[0,0,0],[-12,0,0],[0,0,0],[0,0,0],[0,0,0]]},
    "head":{"rotation":[[0,0,0],[-12,0,0],[0,0,0],[0,0,0],[0,0,0]]},
    "jaw":{"rotation":[[0,0,0],[18,0,0],[36,0,0],[36,0,0],[0,0,0]]},
    "left_arm":{"rotation":[[0,0,0],[-18,0,8],[-10,0,5],[-10,0,5],[0,0,0]]},
    "right_arm":{"rotation":[[0,0,0],[-18,0,-8],[-10,0,-5],[-10,0,-5],[0,0,0]]}}
animation66("world_ender",4.0,idle73,wave66(wm70,1.2),strike73,12.0)
anim73=assets/"geckolib/animations/entity/world_ender.animation.json"
data73=json.loads(anim73.read_text())
# Expand idle keyframe timestamps together with the loop duration.
idleclip73=data73["animations"]["idle"]
for channels in idleclip73["bones"].values():
    for channel,keys in channels.items():
        channels[channel]={str(round(float(t)*2,3)):v for t,v in keys.items()}
idleclip73["animation_length"]=5.6
anim73.write_text(json.dumps(data73))
# Charge trigger precedes the beam so the jaw reaches its firing pose.
put("end73/strike",["execute in minecraft:the_end run tag @e[type=glade:world_ender,tag=g70_kaiju] add g73_strike"])
ft73=get("finale/tick").splitlines()
fire73=next(l for l in ft73 if "run function glade:end70/fire" in l)
firetick73=int(re.search(r"#g63_clock glade matches (\d+)",fire73)[1])
ft73.append(f"execute if score #endready70 glade matches 1 if score #g63_clock glade matches {firetick73-120} run function glade:end73/strike")
put("finale/tick",ft73)
# Preload the complete beam trajectory, not just the creature's body.
put("end70/awaken",get("end70/awaken").strip()+"\nexecute in minecraft:the_end run forceload add 4080 4064 4111 4127")
# Stop must remove the cinematic actor as well as the display entities.
put("stop",[call("end70/world_ender_clear"),*get("stop").splitlines()])
for n in ("stop","finale/return"):
    put(n,[*get(n).splitlines(),"execute in minecraft:the_end run forceload remove 4080 4064 4111 4127"])
# v2.7.3 release metadata: keep the packaged mod and Gradle version aligned.
for p in [Path("build.gradle"),Path("src/main/resources/META-INF/neoforge.mods.toml")]:
    p.write_text(p.read_text().replace("2.6.8-alpha","2.7.3-alpha"))
# v2.7.4: a real luminous voxel beam, independent of display rendering,
# particle settings, client entity tracking and display transformation NBT.
# Keep every placed block individually owned by this effect; never overwrite
# terrain, palace blocks, or the existing light lattice.
beam74={}
for i in range(260):
    t=i/259
    y=round(193+(96-193)*t)
    z=round(4140+(4079-4140)*t)
    for dx in range(-2,3):
        for dy in range(-1,2):
            for dz in range(-1,2):
                if dx*dx+dy*dy+dz*dz>4:continue
                pos=(4096+dx,y+dy,z+dz)
                priority=2 if dx==0 and dy==0 and dz==0 else 1
                beam74[pos]=max(priority,beam74.get(pos,0))
show74=[];hide74=[]
for i,((x,y,z),priority) in enumerate(sorted(beam74.items())):
    block="sea_lantern" if priority==2 else "cyan_stained_glass"
    key=f"#b74_{i}"
    show74.append(f"scoreboard players set {key} glade 0")
    show74.append(f"execute in minecraft:the_end if block {x} {y} {z} air store success score {key} glade run setblock {x} {y} {z} {block}")
    hide74.append(f"execute in minecraft:the_end if score {key} glade matches 1 if block {x} {y} {z} {block} run setblock {x} {y} {z} air")
    hide74.append(f"scoreboard players reset {key} glade")
# Run the cleanup before replacing a prior beam, so a replay cannot lose ownership.
put("end74/beam_hide",hide74)
put("end74/beam_show",[call("end74/beam_hide"),*show74])
# Replace the previous display implementation, while retaining its old cleanup
# for worlds that may contain display entities from the earlier testing build.
put("end73/beam_show",[call("end74/beam_show")])
put("end73/beam_hide",[call("end74/beam_hide"),*get("end73/beam_hide").splitlines()])
# A clear muzzle flash gives the firing point a visible burst.
put("end70/fire",[call("end73/beam_show"),
    "execute in minecraft:the_end run particle minecraft:flash{color:[0.3,0.9,1.0,1.0]} 4096 193 4140 0 0 0 0 3 force @a[tag=g63_roster]",
    *[l for l in get("end70/fire").splitlines() if l!=call("end73/beam_show")]])
# Direct visual diagnostics, usable without replaying the entire ceremony.
put("end74/test_beam",["execute in minecraft:the_end run forceload add 4080 4064 4111 4159",
    "schedule function glade:end74/beam_show 20t replace"])
put("end74/clear_beam",[ "schedule clear glade:end74/beam_show",call("end73/beam_hide")])
# Prevent an outstanding manual test from recreating the beam after stop.
put("stop",["schedule clear glade:end74/beam_show",*get("stop").splitlines()])
# Verify the visible core spans the full trajectory.
assert min(z for x,y,z in beam74)==4078 and max(z for x,y,z in beam74)==4141
assert sum(v==2 for v in beam74.values())>90
for p in [Path("build.gradle"),Path("src/main/resources/META-INF/neoforge.mods.toml")]:
    p.write_text(p.read_text().replace("2.7.3-alpha","2.7.4-alpha"))
# v2.7.5: align both visible beam layers to the same muzzle trajectory.
# The v2.7.4 playtest shows the old start floating above and ahead of the
# animated snout. Extend into the mouth and lower the muzzle endpoint.
# This is a screenshot-guided calibration, not a client bone transform.
muzzle75=(4096,183,4152)
impact75=(4096,96,4079)
# Keep the existing block ownership cleanup for upgraded worlds, then
# install a new trajectory with its own distinct ownership scores.
beam75={}
for i in range(280):
    t=i/279
    x,y,z=[round(a+(b-a)*t) for a,b in zip(muzzle75,impact75)]
    for dx in range(-2,3):
        for dy in range(-1,2):
            for dz in range(-1,2):
                if dx*dx+dy*dy+dz*dz>4:continue
                pos=(x+dx,y+dy,z+dz)
                priority=2 if dx==0 and dy==0 and dz==0 else 1
                beam75[pos]=max(priority,beam75.get(pos,0))
show75=[];hide75=[]
for i,((x,y,z),priority) in enumerate(sorted(beam75.items())):
    block="sea_lantern" if priority==2 else "cyan_stained_glass"
    key=f"#b75_{i}"
    show75.append(f"scoreboard players set {key} glade 0")
    show75.append(f"execute in minecraft:the_end if block {x} {y} {z} air store success score {key} glade run setblock {x} {y} {z} {block}")
    hide75.append(f"execute in minecraft:the_end if score {key} glade matches 1 if block {x} {y} {z} {block} run setblock {x} {y} {z} air")
    hide75.append(f"scoreboard players reset {key} glade")
put("end75/beam_hide",hide75)
put("end74/beam_show",[call("end74/beam_hide"),call("end75/beam_hide"),*show75])
put("end73/beam_hide",[call("end75/beam_hide"),*get("end73/beam_hide").splitlines()])
# The old particle path was independently hardcoded and remained floating
# even when the physical beam was adjusted. Both now share the same points.
particles75=[]
for i in range(90):
    t=i/89
    x,y,z=[a+(b-a)*t for a,b in zip(muzzle75,impact75)]
    for color,scale,spread,count in [("0.93,0.99,1.0",3.8,.55,4),("0.05,0.65,1.0",4.0,1.8,4)]:
        particles75.append(f"execute in minecraft:the_end run particle minecraft:dust{{color:[{color}],scale:{scale}}} {x:.2f} {y:.2f} {z:.2f} {spread} {spread} {spread} 0 {count} force @a[tag=g63_roster]")
put("end70/beam",particles75)
put("end70/fire",get("end70/fire").replace("4096 193 4140","4096 183 4152"))
# Diagnostic marker, relative to the actual actor rather than a camera.
# The host may use this during the firing pose to verify muzzle calibration.
put("end75/muzzle_marker",[
    "execute in minecraft:the_end run particle minecraft:flash{color:[0.3,0.9,1.0,1.0]} 4096 183 4152 0 0 0 0 6 force @a",
    "execute in minecraft:the_end as @e[type=glade:world_ender,tag=g70_kaiju,limit=1] run data get entity @s Pos"])
assert muzzle75 in beam75 and impact75 in beam75
for p in [Path("build.gradle"),Path("src/main/resources/META-INF/neoforge.mods.toml")]:
    p.write_text(p.read_text().replace("2.7.4-alpha","2.7.5-alpha"))
# v2.7.6: the visible beam is part of the animated head geometry.
# Inherit the exact rendered head transform (including scale and yaw).
# Do not draw the old world-space effects, which could visibly float.
g76=json.loads(geo70.read_text())
geometry76=g76["minecraft:geometry"][0]
geometry76["description"].update({"visible_bounds_width":220,"visible_bounds_height":220,"visible_bounds_offset":[0,0,0]})
# Flat UV patches in the existing 512px atlas, reserved after checking
# every original cube's allocated UV rectangle.
used76=set()
for bone in geometry76["bones"]:
    for cube in bone["cubes"]:
        u,v=cube["uv"];w,h,d=map(math.ceil,cube["size"])
        for yy in range(v,v+h+d):
            for xx in range(u,u+2*(w+d)):used76.add((xx,yy))
def patch76(rgb,alpha):
    for y in range(0,510,2):
        for x in range(0,510,2):
            cells=[(x+a,y+b) for a in range(2) for b in range(2)]
            if any(c in used76 for c in cells):continue
            used76.update(cells)
            for xx,yy in cells:
                q=(yy*512+xx)*4
                base76[q:q+4]=bytes((*rgb,alpha));mask76[q:q+4]=bytes((*rgb,alpha))
            return {face:{"uv":[x,y],"uv_size":[2,2]} for face in ("north","south","east","west","up","down")}
    raise AssertionError("No beam texture patch available")
base76=decode72(base73);mask76=decode72(mask73)
core76=patch76((220,255,255),255)
edge76=patch76((45,195,255),255)
# The pivot is at the open mouth, not the entity origin. Beam geometry
# extends down and forward relative to the head, following its animation.
muzzle76=[0,53,-15]
beamBone76={"name":"muzzle_beam","parent":"head","pivot":muzzle76,"rotation":[-35,0,0],"cubes":[]}
for origin,size,uv in [
    ([-.72,52.28,-89],[1.44,1.44,74],core76),
    ([-1.55,52.64,-89],[3.1,.72,74],edge76),
    ([-.36,51.45,-89],[.72,3.1,74],edge76),
    ([-1.8,51.2,-19],[3.6,3.6,4],edge76)]:
    beamBone76["cubes"].append({"origin":origin,"size":size,"uv":uv})
geometry76["bones"].append(beamBone76)
geo70.write_text(json.dumps(g76))
encode72(base73,base76);encode72(mask73,mask76)
# The existing strike starts six seconds before fire. Reveal at six
# seconds, hold through the 5.5-second firing window, hide at completion.
a76=json.loads(anim73.read_text())["animations"]
for clip in ("idle","walk"):
    a76[clip]["bones"]["muzzle_beam"]={"scale":[0,0,0]}
a76["attack"]["bones"]["muzzle_beam"]={"scale":{
    "0.0":[0,0,0],"5.9":[0,0,0],"6.0":[1,1,1],
    "11.5":[1,1,1],"11.6":[0,0,0],"12.0":[0,0,0]}}
anim73.write_text(json.dumps({"format_version":"1.8.0","animations":a76}))
# Remove the detached world-space beam and muzzle flash from the actual
# cinematic. Preserve older cleanup functions for upgrading existing worlds.
put("end70/fire",[l for l in get("end70/fire").splitlines()
    if "end73/beam_show" not in l and "particle minecraft:flash" not in l and "end70/beam" not in l])
put("end70/beam",["# Beam rendered by the animated muzzle bone."])
# The debug command now triggers the same animation on the actual actor.
put("end76/test_beam",[call("end73/strike")])
assert any(b["name"]=="muzzle_beam" and b["parent"]=="head" for b in geometry76["bones"])
for p in [Path("build.gradle"),Path("src/main/resources/META-INF/neoforge.mods.toml")]:
    p.write_text(p.read_text().replace("2.7.5-alpha","2.7.6-alpha"))
# v2.7.7: aim the attached beam through the actual animated head.
# The v2.7.6 playtest confirmed the mouth pivot but exposed an upward
# beam pitch. Neutralize the fixed local tilt and drive the entire
# head/neck assembly down toward the village before lifting it skyward.
beamBone76["rotation"]=[0,0,0]
geo70.write_text(json.dumps(g76))
attack77=a76["attack"]["bones"]
# Positive model pitch points the forward (-Z) snout downward in-game.
# Hold the first target through the initial impact; then sweep up smoothly.
def pitch77(samples):
    return {str(float(t)):[pitch,0,0] for t,pitch in samples}
attack77["head"]["rotation"]=pitch77([
    (0,0),(3,-12),(5.4,36),(6,36),(7.2,36),
    (8.5,13),(9.5,-10),(10.5,-30),(11.5,-36),(12,0)])
attack77["neck"]["rotation"]=pitch77([
    (0,0),(3,-12),(5.4,12),(6,12),(7.2,12),
    (8.5,5),(9.5,-4),(10.5,-12),(11.5,-14),(12,0)])
# Keep the jaw open until the attached beam disappears.
attack77["jaw"]["rotation"]=pitch77([
    (0,0),(3,18),(5.4,36),(6,36),(11.5,36),(11.6,36),(12,0)])
anim73.write_text(json.dumps({"format_version":"1.8.0","animations":a76}))
assert beamBone76["pivot"]==muzzle76 and beamBone76["parent"]=="head"
assert attack77["head"]["rotation"]["6.0"][0]>0
assert attack77["head"]["rotation"]["11.5"][0]<0
for p in [Path("build.gradle"),Path("src/main/resources/META-INF/neoforge.mods.toml")]:
    p.write_text(p.read_text().replace("2.7.6-alpha","2.7.7-alpha"))
# v2.7.8: THE WORLD ENDER — an original levitating celestial horror.
# Preserve the tested head/neck hierarchy, muzzle pivot and firing pitch.
# Build a fresh atlas and rig entirely from original procedural geometry.
atlas78=bytearray(512*512*4); glow78=bytearray(len(atlas78))
palette78={
 "bone":(216,209,194),"ivory":(241,230,204),"void":(23,19,31),
 "gold":(163,138,83),"darkgold":(83,69,52),"cyan":(80,229,255),
 "white":(240,252,255),"blue":(24,111,170),"eye":(216,209,194),
 "iris":(80,229,255),"pupil":(7,12,23)}
rng78=random.Random(278)
tiles78={}
for i,(name,rgb) in enumerate(palette78.items()):
    x=(i%8)*24+2;y=(i//8)*24+2
    for v in range(20):
        for u in range(20):
            noise=rng78.randrange(-10,11) if name in ("bone","ivory","gold","darkgold","void") else 0
            shade=0.83 if u in (0,19) or v in (0,19) else 1.0
            color=tuple(max(0,min(255,int(c*shade+noise))) for c in rgb)
            if name=="eye":
                dx=(u-9.5)/9;dy=(v-9.5)/7
                d=dx*dx+dy*dy
                color=(19,15,26) if d>1 else (226,215,193)
                if d<.42:color=(80,229,255)
                if abs(dx)<.13 and abs(dy)<.65:color=(7,12,23)
            if name=="gold" and (u+v)%9==0:color=(212,176,105)
            p=((y+v)*512+x+u)*4
            atlas78[p:p+4]=bytes((*color,255))
            if name in ("cyan","white","blue","iris") or (name=="eye" and color==(80,229,255)):
                glow78[p:p+4]=bytes((*color,255))
    tiles78[name]={"uv":[x,y],"uv_size":[20,20]}
def cube78(o,sz,mat="bone",rot=None,pivot=None,face=None):
    uv={side:dict(tiles78[mat]) for side in ("north","south","east","west","up","down")}
    if face:uv["north"]=dict(tiles78[face])
    c={"origin":list(o),"size":list(sz),"uv":uv}
    if rot is not None:c.update(rotation=list(rot),pivot=list(pivot or [o[i]+sz[i]/2 for i in range(3)]))
    return c
bones78=[]
def bone78(name,pivot,parent=None,cubes=()):
    b={"name":name,"pivot":list(pivot),"cubes":list(cubes)}
    if parent:b["parent"]=parent
    bones78.append(b);return b
bone78("root",[0,0,0])
body78=bone78("body",[0,25,0],"root",[
 cube78([-5,19,-3],[10,20,9],"void"),cube78([-7,35,-4],[14,10,9],"bone"),
 cube78([-4,17,-4],[8,16,8],"darkgold"),cube78([-3,26,-6],[6,9,2],"cyan"),
 cube78([-2,28,-7],[4,5,2],"white"),cube78([-5,39,-5],[10,4,2],"gold")])
# Separate exposed ribs and floating fragments; absolutely no feet or legs.
for i in range(6):
    y=23+i*3.2;w=3.5+i*.65
    for sign in (-1,1):
        x=sign*(w/2+2)
        body78["cubes"].append(cube78([x-1.1,y,-6],[2.2,4.5,2],"ivory",[0,0,sign*(25+i*2)]))
        body78["cubes"].append(cube78([x-1,y+1,-5.5],[2,1,5],"bone",[0,sign*24,0]))
for i in range(7):
    angle=i*2*math.pi/7;x=math.cos(angle)*(8+(i%2)*2);z=math.sin(angle)*5
    y=18-i*.7;length=8+i%3*3
    bone78(f"shard_{i}",[x,y,z],"root",[
        cube78([x-1.4,y-length,z-1.2],[2.8,length,2.4],"bone",[0,0,(-1)**i*14]),
        cube78([x-.5,y-length-2,z-.5],[1,4,1],"gold")])
# Shoulder armor, long hanging forearms and pointed fingers.
for side,sg in (("left",1),("right",-1)):
    x=sg*8
    bone78(side+"_arm",[x,40,0],"body",[cube78([x-2,31,-2],[4,10,4],"bone"),cube78([x-3,38,-3],[6,4,6],"gold")])
    hand=bone78(side+"_forearm",[x,31,0],side+"_arm",[
        cube78([x-1.3,18,-1.7],[2.6,13,3.4],"void"),cube78([x-1.8,17,-2],[3.6,4,4],"ivory")])
    for j in range(4):
        fx=x-1.5+j
        hand["cubes"].append(cube78([fx,11+j%2, -2],[.7,7-j%2,1.1],"bone",[0,0,sg*(j-1.5)*8]))
# The preserved pitch axes and muzzle location are the same as v2.7.7.
bone78("neck",[0,45,0],"body",[cube78([-4,43,-4],[8,10,8],"void"),cube78([-5,47,-5],[10,4,10],"gold")])
head78=bone78("head",[0,53,-4],"neck",[
 cube78([-5,50,-11],[10,9,8],"void"),cube78([-5,55,-13],[10,5,5],"ivory"),
 cube78([-6,51,-10],[2,7,6],"bone"),cube78([4,51,-10],[2,7,6],"bone"),
 cube78([-4,51,-14],[8,5,1],"void"),cube78([-2,52,-15],[4,2,1],"cyan"),
 cube78([-1,52.5,-15.4],[2,1,1],"white"),cube78([-2,57,-13],[4,2,1],"eye")])
# A splitting four-part face, with dark socket behind the original mouth.
for name,p,o,sz,rot in [
 ("face_left",[-4,53,-13],[-6,50,-15],[3,7,2],[0,0,-18]),
 ("face_right",[4,53,-13],[3,50,-15],[3,7,2],[0,0,18]),
 ("face_crown",[0,57,-13],[-3,55,-15],[6,3,2],[0,0,0]),
 ("jaw",[0,52,-5],[-4,49,-16],[8,3,3],[0,0,0])]:
    bone78(name,p,"head",[cube78(o,sz,"ivory",rot),cube78([o[0]+.4,o[1]+.4,o[2]-.15],[max(.5,sz[0]-.8),.65,.5],"gold")])
# Three wing pairs. Independent proximal and distal sections; each has
# overlapping tapered-feather silhouettes with ocular sockets and gilded edges.
wingnames78=[]
for tier,(y,spread,slope) in enumerate(((46,28,0.70),(35,36,.13),(24,27,-.55))):
    for side,sg in (("left",1),("right",-1)):
        name=f"wing_{tier}_{side}";wingnames78.append((name,tier,sg))
        x=sg*6;z=4+tier*2;mid=x+sg*spread*.54;my=y+slope*spread*.54
        pwing=bone78(name,[x,y,z],"body",[
            cube78([min(x,mid),y-1.8,z],[abs(mid-x),3.6,4],"gold",[0,0,sg*math.degrees(math.atan(slope))],[x,y,z]),
            cube78([x-2,y-2,z-1],[4,4,5],"bone")])
        tip=f"{name}_tip"
        twing=bone78(tip,[mid,my,z],name,[cube78([min(mid,x+sg*spread),my-1.3,z],[spread*.46,2.6,3],"ivory",[0,0,sg*math.degrees(math.atan(slope))],[mid,my,z])])
        for j in range(11):
            q=j/10;fx=x+sg*(3+q*(spread-3));fy=y+slope*(3+q*(spread-3))
            length=(9+8*math.sin(math.pi*q))*(1-.1*tier);width=2.8-1.2*q
            angle=sg*(20+33*q+10*tier)
            dest=pwing if q<.52 else twing
            for k,(w,h,zz,material) in enumerate(((width,length,z-1,"void"),(width*.76,length*.87,z-1.25,"bone"),(width*.30,length*.72,z-1.45,"gold"))):
                dest["cubes"].append(cube78([fx-w/2,fy-h,zz],[w,h,1.0 if k==0 else .65],material,[0,0,angle],[fx,fy,z]))
            if j%2==0:
                dest["cubes"].append(cube78([fx-1.35,fy-3,z-2],[2.7,2.15,1.2],"void",[0,0,angle],[fx,fy,z],"eye"))
# Broken multi-eyed halos. Each segment is tangible original voxel geometry;
# their independent rotation/tilt is baked into the cinematic, never a repeat.
for i,(rad,y,z) in enumerate(((14,57,3),(20,46,11),(26,37,16))):
    ring=bone78(f"halo_{i}",[0,y,z],"body")
    for j in range(24):
        if j in ((3+i)%24,(12+i*2)%24):continue
        a=2*math.pi*j/24;cx=rad*math.cos(a);cy=y+rad*math.sin(a)
        seg=2*math.pi*rad/24*.92
        ring["cubes"].append(cube78([cx-seg/2,cy-1,z-.8],[seg,2,1.6],"gold",[0,0,math.degrees(a)+90]))
        if j%3==0:
            ring["cubes"].append(cube78([cx-1.65,cy-1.2,z-1.6],[3.3,2.4,1.2],"darkgold",face="eye"))
        elif j%2==0:
            ring["cubes"].append(cube78([cx-.7,cy-.6,z-1.35],[1.4,1.2,.8],"cyan"))
# Solid luminous core (overlapping rotated cross-sections, not thin stripes).
# Preserve the exact mouth anchor, forward axis and 74-unit reach.
m78=[0,53,-15]
beam78=bone78("muzzle_beam",m78,"head")
beam78["rotation"]=[0,0,0]
for ang in (0,45,90,135):
    beam78["cubes"].append(cube78([-1.25,51.75,-89],[2.5,2.5,74],"white",[0,0,ang],m78))
# A larger flared muzzle, separate cyan energy sheaths and faceted collars.
for j in range(4):
    radius=2.3+j*.55
    for ang in (0,45):
        beam78["cubes"].append(cube78([-radius/2,53-radius/2,-16-j*1.5],[radius,radius,1.4],"cyan",[0,0,ang],[0,53,-16-j*1.5]))
# Helical energy is actual head-local geometry. Two independently animated
# patterns sit outside the core, with visible gaps and varied segment lengths.
for k in range(2):
    coil=bone78(f"beam_coil_{k}",m78,"muzzle_beam")
    for j in range(44):
        t=j/43;a=math.pi*2*(t*3.5+k*.5)
        x=math.cos(a)*(2.4+k*.9+.7*t);y=53+math.sin(a)*(2.4+k*.9+.7*t);z=-17-70*t
        coil["cubes"].append(cube78([x-.36,y-.36,z-1.4],[.72,.72,2.8],"cyan" if k==0 else "blue",[0,0,math.degrees(a)]))
# Moving cylindrical wavefronts and a compact muzzle flash, independent of
# shaders and still attached to the same animated mouth.
for i in range(3):
    b=bone78(f"beam_wave_{i}",m78,"muzzle_beam")
    for j in range(12):
        a=j*math.pi/6;x=math.cos(a)*3.5;y=53+math.sin(a)*3.5
        b["cubes"].append(cube78([x-.95,y-.5,-16],[1.9,1,.8],"cyan",[0,0,math.degrees(a)+90]))
charge78=bone78("charge_core",m78,"head")
for a in (0,45,90,135):
    charge78["cubes"].append(cube78([-2.4,50.6,-16.3],[4.8,4.8,2.6],"white",[0,0,a],m78))
geometry78={"format_version":"1.12.0","minecraft:geometry":[{"description":{
 "identifier":"geometry.world_ender","texture_width":512,"texture_height":512,
 "visible_bounds_width":240,"visible_bounds_height":240,"visible_bounds_offset":[0,2,0]},"bones":bones78}]}
geo70.write_text(json.dumps(geometry78,separators=(",",":")))
encode72(base73,atlas78);encode72(mask73,glow78)
# Sample eased piecewise tracks at 10 Hz for continuous motion without
# snapping. Each path is authored once and progresses through unique poses.
def eased78(keys):
    keys=[(float(t),list(v)) for t,v in keys]
    result={}
    for (a,v),(b,w) in zip(keys,keys[1:]):
        steps=max(1,math.ceil((b-a)*10))
        for j in range(steps):
            f=j/steps;s=f*f*(3-2*f);t=round(a+(b-a)*f,4)
            result[str(t)]=[round(v[k]+(w[k]-v[k])*s,4) for k in range(3)]
    result[str(keys[-1][0])]=keys[-1][1]
    return result
def rot78(clip,b,keys):clip.setdefault(b,{})["rotation"]=eased78(keys)
def channel78(clip,b,channel,keys):clip.setdefault(b,{})[channel]=eased78(keys)
def scalar78(clip,b,keys):channel78(clip,b,"scale",[(t,[v,v,v]) for t,v in keys])
# Use the actual generated clock; the old strike is not triggered again.
ft78=get("finale/tick").splitlines()
def time78(name):
    l=next(l for l in ft78 if f"run function glade:{name}" in l)
    return int(re.search(r"#g63_clock glade matches (\d+)",l)[1])
awake78=time78("end70/awaken");fire78=time78("end70/fire");black78=time78("end70/blackout")
trigger78=awake78+15;shift78=(fire78-trigger78)/20-6
duration78=max((black78-trigger78)/20+3,shift78+12)
ft78=[l for l in ft78 if "run function glade:end73/strike" not in l]
ft78.append(f"execute if score #endready70 glade matches 1 if score #g63_clock glade matches {trigger78} run function glade:end78/reveal")
put("finale/tick",ft78)
put("end78/reveal",["execute in minecraft:the_end run tag @e[type=glade:world_ender,tag=g70_kaiju] add g78_reveal"])
# Use an explicit second trigger for the uninterrupted reveal; keep the
# established 12s strike as a convenient independent beam test.
p=java/"Hunter.java";j=p.read_text()
anchor78='    if (entityTags().contains("g73_strike")) {'
assert j.count(anchor78)==1
j=j.replace(anchor78,'    if (entityTags().contains("g78_reveal")) {\n     entityTags().remove("g78_reveal");\n     triggerAnim("motion","reveal");\n    }\n'+anchor78)
assert j.count('.triggerableAnim("strike",ATTACK)')==1
j=j.replace('.triggerableAnim("strike",ATTACK)','.triggerableAnim("strike",ATTACK).triggerableAnim("reveal",RawAnimation.begin().thenPlay("reveal"))')
p.write_text(j)
# Smoothly ease physical ascent to the original final elevation, in one
# continuous path rather than changing direction/repeating movement.
rise78=next(l for l in ft78 if "run function glade:end70/rise" in l)
lo78,hi78=map(int,re.search(r"matches (\d+)\.\.(\d+)",rise78).groups())
oldrise78=get("end70/rise").splitlines()
risecommands78=[]
for t in range(lo78,hi78+1):
    f=(t-lo78+1)/(hi78-lo78+1);f=f*f*(3-2*f)
    y=1+.46*(hi78-lo78+1)*f
    risecommands78.append(f"execute if score #g63_clock glade matches {t} in minecraft:the_end as @e[tag=g70_kaiju] run tp @s 4096 {y:.4f} 4172 180 0")
put("end70/rise",risecommands78+[l for l in oldrise78 if "run tp @s" not in l])
# A static idle pose is intentionally non-cyclic. No repeated wing beats
# or idle head sweep; the unique reveal carries the movement.
idle78={"muzzle_beam":{"scale":[0,0,0]},"charge_core":{"scale":[0,0,0]}}
for i in range(3):idle78[f"halo_{i}"]={"rotation":[(i-1)*26,i*15,0]}
short78=json.loads(json.dumps(a76["attack"]["bones"]))
# Add face opening, moving beam rings, spiraling energy and nonrepeating
# emission thickness whilst preserving mouth origin and pitch.
def firevisual78(clip,offset=0):
    def ts(keys):return [(round(t+offset,4),v) for t,v in keys]
    for name,sg in (("face_left",1),("face_right",-1)):
        rot78(clip,name,ts([(0,[0,0,0]),(3,[0,0,0]),(5.6,[0,sg*38,sg*18]),(11.5,[0,sg*38,sg*18]),(12,[0,0,0])]))
    rot78(clip,"face_crown",ts([(0,[0,0,0]),(3,[0,0,0]),(5.6,[-42,0,0]),(11.5,[-42,0,0]),(12,[0,0,0])]))
    scalar78(clip,"charge_core",ts([(0,0),(2.4,0),(3.8,.3),(5.3,.85),(5.9,1.18),(6,.75),(11.5,.6),(11.6,0),(12,0)]))
    # Scale only cross-section in firing phase, not length. Keep initial
    # visible key at 6.0 and final at 12.0 for the direct test.
    channel78(clip,"muzzle_beam","scale",ts([(0,[0,0,0]),(5.9,[0,0,0]),(6,[1,1,1]),(6.65,[1.24,1.24,1]),(7.45,[.96,.96,1]),(8.35,[1.12,1.12,1]),(9.55,[.92,.92,1]),(10.8,[1.18,1.18,1]),(11.5,[1,1,1]),(11.6,[0,0,0]),(12,[0,0,0])]))
    for k in range(2):
        rot78(clip,f"beam_coil_{k}",ts([(0,[0,0,0]),(5.9,[0,0,0]),(7.3,[0,0,(-1)**k*92]),(9.3,[0,0,(-1)**k*212]),(11.6,[0,0,(-1)**k*410]),(12,[0,0,(-1)**k*430])]))
    for i in range(3):
        begin=6+i*.67;finish=min(11.5,begin+2.7)
        channel78(clip,f"beam_wave_{i}","position",ts([(0,[0,0,0]),(begin,[0,0,0]),(finish,[0,0,-68]),(12,[0,0,-68])]))
        scalar78(clip,f"beam_wave_{i}",ts([(0,0),(begin,0),(begin+.2,1.1),(finish-.2,1.5),(finish,0),(12,0)]))
firevisual78(short78)
# The full scene starts folded, gradually unfolds with staggered wing timing,
# then enters the *same* strike keyframes already approved by the user.
full78={}
for b,channels in short78.items():
    # Original head/neck/torso/arms/jaw tracks use numeric 0..12 keys;
    # for the shot, shift them intact. Earlier pose tracks are added below.
    for ch,track in channels.items():
        if isinstance(track,dict):
            full78.setdefault(b,{})[ch]={str(round(float(t)+shift78,4)):v for t,v in track.items()}
for b,channels in full78.items():
    for ch,track in channels.items():
        first=min(track,key=float)
        track["0.0"]=track[first]
# Build non-repeating whole-body animation with varied, eased poses.
for name,tier,sg in wingnames78:
    delay=tier*1.25+(0.8 if sg<0 else 0)
    endopen=14.0+delay
    rot78(full78,name,[(0,[sg*12,-sg*74,sg*(40-tier*8)]),(3+delay,[sg*4,-sg*60,sg*32]),(8+delay,[-tier*4,-sg*25,sg*14]),(endopen,[0,sg*5,0]),(20.5+delay*.25,[5,sg*10,-sg*4]),(shift78+6,[0,sg*3,sg*6]),(shift78+11.5,[-5,-sg*6,-sg*9]),(duration78,[0,0,0])])
    rot78(full78,name+"_tip",[(0,[0,-sg*37,sg*26]),(5+delay,[0,-sg*29,sg*18]),(endopen,[0,0,0]),(22,[8,sg*9,sg*5]),(shift78+7,[0,-sg*10,-sg*7]),(shift78+11.5,[-7,sg*8,sg*8]),(duration78,[0,0,0])])
for i in range(3):
    sign=(-1)**i;angle=(i-1)*26
    rot78(full78,f"halo_{i}",[(0,[angle,i*15,0]),(8,[angle+8,i*15+sign*20,sign*30]),(19,[angle-13,i*15+sign*72,sign*112]),(shift78+6,[angle+9,i*15+sign*140,sign*205]),(duration78,[angle-5,i*15+sign*205,sign*327])])
for i in range(7):
    sign=(-1)**i
    channel78(full78,f"shard_{i}","position",[(0,[0,0,0]),(9+i*.3,[sign*.7,2+i*.3,i*.15]),(19,[sign*1.2,-.7,-.6]),(shift78+6,[sign*.3,1.1,0]),(duration78,[0,-1.3,0])])
    rot78(full78,f"shard_{i}",[(0,[0,0,0]),(12,[sign*12,22+i*5,sign*14]),(24,[sign*-8,40+i*6,sign*-8]),(duration78,[sign*12,70+i*5,0])])
channel78(full78,"root","position",[(0,[0,0,0]),(10,[0,1.1,0]),(18,[0,-.5,0]),(shift78,[0,0,0]),(duration78,[0,0,0])])
# Extra deliberate pre-charge head movement, merging into the exact
# pre-existing attack tracks at shift78 without a second animation trigger.
for name,pre in {
 "head":[(0,[6,0,0]),(6,[1,-9,1]),(12,[-6,12,0]),(19,[5,-4,-2]),(shift78,[0,0,0])],
 "neck":[(0,[8,0,0]),(8,[-3,4,0]),(16,[1,-5,0]),(shift78,[0,0,0])],
 "body":[(0,[5,0,0]),(10,[-3,0,2]),(19,[1,0,-1]),(shift78,[0,0,0])],
 "left_arm":[(0,[-18,0,12]),(13,[-5,0,24]),(21,[-11,0,10]),(shift78,[0,0,0])],
 "right_arm":[(0,[-12,0,-9]),(11,[-7,0,-21]),(20,[-9,0,-14]),(shift78,[0,0,0])]
 }.items():
    full78[name]["rotation"].update(eased78(pre))
for side,sign in (("left",1),("right",-1)):
    rot78(full78,side+"_forearm",[(0,[-14,0,sign*4]),(12,[15,0,sign*8]),(24,[-8,0,sign*14]),(duration78,[3,0,0])])
# Add gentle halo drift even during isolated 12-second beam inspection.
for i in range(3):rot78(short78,f"halo_{i}",[(0,[(i-1)*26,i*15,0]),(6,[(i-1)*22,i*15+25,(-1)**i*60]),(12,[(i-1)*29,i*15+65,(-1)**i*138])])
anim78={"format_version":"1.8.0","animations":{
 "idle":{"loop":True,"animation_length":1,"bones":idle78},
 "walk":{"loop":True,"animation_length":1,"bones":idle78},
 "attack":{"loop":False,"animation_length":12,"bones":short78},
 "reveal":{"loop":False,"animation_length":duration78,"bones":full78}}}
# GeckoLib readers may preserve JSON insertion order. Sort all keyed
# channels explicitly and ignore constant-vector channels.
for clip in anim78["animations"].values():
    for channels in clip["bones"].values():
        for ch,track in channels.items():
            if isinstance(track,dict):
                channels[ch]=dict(sorted(track.items(),key=lambda kv:float(kv[0])))
anim73.write_text(json.dumps(anim78,separators=(",",":")))
# Keep direct test creature in the same location as the cinematic, levitating.
put("end70/world_ender_test",get("end70/world_ender_test").replace("4096 90 4184","4096 90 4172").replace("NoAI:1b,Invulnerable","NoAI:1b,NoGravity:1b,Invulnerable"))
# Release metadata and static validation. Tests prove hierarchy and timing,
# not subjective rendering, which still needs the player's visual check.
assert len(wingnames78)==6 and all(not b["name"].endswith("_leg") for b in bones78)
assert beam78["parent"]=="head" and beam78["pivot"]==m78
assert anim78["animations"]["reveal"]["loop"] is False
assert full78["muzzle_beam"]["scale"][str(round(shift78+6,4))]==[1,1,1]
assert time78("end70/fire")>trigger78
for p in [Path("build.gradle"),Path("src/main/resources/META-INF/neoforge.mods.toml")]:
    p.write_text(p.read_text().replace("2.7.7-alpha","2.7.8-alpha"))
print("World Ender reveal",awake78,trigger78,fire78,black78,"shift",shift78,"duration",duration78,len(bones78),"bones",sum(len(b["cubes"]) for b in bones78),"cubes")
# v2.7.9: reliable native scale, rise, reveal and firing fallback.
# The dedicated-server playtest exposed a normal-size, static creature.
# Do not depend on a one-shot selector or a one-shot animation packet.
p=java/"Glade.java";j=p.read_text()
old79='e.put(WORLD_ENDER.get(),Hunter.stats(100,.01,0,1,1).build());'
assert j.count(old79)==1
j=j.replace(old79,'e.put(WORLD_ENDER.get(),Hunter.stats(100,.01,0,1,1).add(Attributes.SCALE,32.0).build());')
p.write_text(j)
p=java/"Hunter.java";j=p.read_text()
anchor79=' @Override public void registerControllers'
assert j.count(anchor79)==1
j=j.replace(anchor79,' private static final RawAnimation WORLD_REVEAL79=RawAnimation.begin().thenPlay("reveal");\n'+anchor79)
old79='state->state.setAndContinue(state.isMoving()?WALK:IDLE)'
assert j.count(old79)==1
j=j.replace(old79,'state->state.setAndContinue(getType()==Glade.WORLD_ENDER.get()?WORLD_REVEAL79:(state.isMoving()?WALK:IDLE))')
# Preserve the established strike trigger as a reliable secondary way to
# display the fire phase. The new normal reveal does not require any packet.
old79='   if (level() instanceof ServerLevel) {\n    if (entityTags().contains("g78_reveal"))'
assert j.count(old79)==1
j=j.replace(old79,'''   if (level() instanceof ServerLevel) {
    var worldScale79=getAttribute(Attributes.SCALE);
    if (worldScale79!=null && worldScale79.getBaseValue()!=32.0) worldScale79.setBaseValue(32.0);
    setNoGravity(true);
    if (entityTags().contains("g79_scene") && tickCount<=202) {
     double progress79=Math.max(0.0,Math.min(1.0,(tickCount-10)/192.0));
     double smooth79=progress79*progress79*(3.0-2.0*progress79);
     setPos(4096.0,1.0+88.32*smooth79,4172.0);
    }
    if (entityTags().contains("g78_reveal"))''')
p.write_text(j)
# Load chunks first, then spawn the entity. The exact summon, inherited
# scale and movement no longer depend on command selectors during spawning.
awake_lines79=get("end70/awaken").splitlines()
summons79=[l for l in awake_lines79 if "run summon glade:world_ender" in l]
assert len(summons79)==1
summon79=summons79[0].replace('Tags:["g70_kaiju"]','Tags:["g70_kaiju","g79_scene"]')
assert "g79_scene" in summon79
put("end79/spawn",[summon79])
put("end70/awaken",[
    *[l for l in awake_lines79 if l!=summons79[0] and "run attribute @s minecraft:scale base set" not in l],
    "schedule function glade:end79/spawn 10t replace"])
for n in ("stop","finale/return"):
    put(n,["schedule clear glade:end79/spawn",*get(n).splitlines()])
# Physical movement is now native server-side and begins at spawn.
put("end70/rise",[l for l in get("end70/rise").splitlines() if "run tp @s" not in l])
ft79=get("finale/tick").splitlines()
ft79=[l for l in ft79 if "run function glade:end78/reveal" not in l]
ft79.append(f"execute if score #endready70 glade matches 1 if score #g63_clock glade matches {fire78-120} run function glade:end73/strike")
put("finale/tick",ft79)
# Match the revealed pose to the fallback strike, so the established
# animation can take over without snapping wings/halos back to the bind pose.
def sample79(track,t):
    if isinstance(track,list):return track
    keys=sorted((float(k),v) for k,v in track.items())
    if t<=keys[0][0]:return keys[0][1]
    if t>=keys[-1][0]:return keys[-1][1]
    for (a,v),(b,w) in zip(keys,keys[1:]):
        if a<=t<=b:
            f=(t-a)/(b-a)
            return [round(v[k]+(w[k]-v[k])*f,4) for k in range(3)]
for name,channels in full78.items():
    if not (name.startswith(("wing_","halo_","shard_")) or name.endswith("_forearm") or name=="root"):continue
    short78[name]={}
    for ch,track in channels.items():
        if isinstance(track,dict):
            short78[name][ch]={str(round(t/10,4)):sample79(track,shift78+t/10) for t in range(121)}
        else:short78[name][ch]=track
# Auto reveal begins after the 10t delayed spawn, 5t sooner than the old
# packet trigger. Hold initial pose for those 5t to preserve fire timing.
for b,channels in full78.items():
    for ch,track in channels.items():
        if isinstance(track,dict):
            first=sample79(track,0)
            channels[ch]={"0.0":first,**{str(round(float(t)+.25,4)):v for t,v in track.items()}}
anim78["animations"]["reveal"]["animation_length"]=duration78+.25
anim73.write_text(json.dumps(anim78,separators=(",",":")))
# Testing status is separate from cinematic state; no world reset needed.
put("end79/status",[
    "execute in minecraft:the_end as @e[type=glade:world_ender,limit=1] run attribute @s minecraft:scale base get",
    "execute in minecraft:the_end as @e[type=glade:world_ender,limit=1] run data get entity @s Pos",
    "execute in minecraft:the_end as @e[type=glade:world_ender,limit=1] run data get entity @s Tags"])
assert full78["muzzle_beam"]["scale"]["29.5"]==[1,1,1]
assert full78["head"]["rotation"]["29.5"]==short78["head"]["rotation"]["6.0"]
assert ft79.count(f"execute if score #endready70 glade matches 1 if score #g63_clock glade matches {fire78-120} run function glade:end73/strike")==1
for p in [Path("build.gradle"),Path("src/main/resources/META-INF/neoforge.mods.toml")]:
    p.write_text(p.read_text().replace("2.7.8-alpha","2.7.9-alpha"))

# v2.7.10: continuous celestial motion and material/emissive polish.
# Preserve all v2.7.9 entity, stage, body/head and beam endpoint logic.
def motion710(name,t):
    # Same absolute cinematic clock in reveal and fallback strike.
    # Unequal counter-rotations, gradual acceleration, drifting tilt.
    if name.startswith("halo_"):
        i=int(name[-1]); speed=(56,-41,29)[i]; sign=1 if speed>0 else -1
        x=(-26,0,26)[i]+(12+i*3)*math.sin(t*(.13+i*.017)+i*.9)
        y=(15*i)+(-1)**i*(19*math.sin(t*(.095+i*.023)+i*.6))
        z=speed*t+sign*(.12*t*t+9*math.sin(t*.19+i))
        return [round(v,4) for v in (x,y,z)]
    i=int(name[-1]); u=max(0,t-(shift78+.25+5.9))
    z=(105,-143)[i]*u+(-1)**i*1.7*u*u
    return [0,0,round(z,4)]
def motiontrack710(name,start,length):
    # Include the last key explicitly, including fractional clip lengths.
    times=sorted(set([round(k*.05,4) for k in range(int(length*20)+1)]+[round(length,4)]))
    return {str(t):motion710(name,round(t+start,4)) for t in times}
offset710=shift78+.25
for name in ("halo_0","halo_1","halo_2","beam_coil_0","beam_coil_1"):
    full78[name]["rotation"]=motiontrack710(name,0,duration78+.25)
    short78[name]["rotation"]=motiontrack710(name,offset710,12)
    for t in (0,3,6,9,12):
        assert full78[name]["rotation"][str(round(offset710+t,4))]==short78[name]["rotation"][str(float(t))]
    if name.startswith("halo_"):
        z=[v[2] for v in full78[name]["rotation"].values()]
        direction=(1,-1,1)[int(name[-1])]
        assert all((b-a)*direction>0 for a,b in zip(z,z[1:]))
anim73.write_text(json.dumps(anim78,separators=(",",":")))
# Stronger, localized glow and stone/metal surface detail, without
# requiring global shader settings or changing geometry/UV dimensions.
oldglow710=sum(glow78[p+3]>0 for p in range(0,len(glow78),4))
rng710=random.Random(2710)
materials710={
 "bone":(215,210,204),"ivory":(240,232,218),"void":(25,23,35),
 "gold":(177,153,101),"darkgold":(94,82,63)}
def tile710(name,x,y,shade=1):
    for v in range(20):
        for u in range(20):
            p=((y+v)*512+x+u)*4
            mask=None
            if name in materials710:
                base=materials710[name]
                # Fine mineral grain and subtle bevel; no wood-like stripes.
                bevel=1.11 if u==0 or v==0 else .80 if u==19 or v==19 else 1
                noise=rng710.randrange(-6,7)
                rgb=tuple(max(0,min(255,round(c*shade*bevel+noise))) for c in base)
            elif name=="eye":
                dx=(u-9.5)/9;dy=(v-9.5)/7;d=dx*dx+dy*dy
                rgb=(19,15,26)
                if d<=1:rgb=(234,227,214)
                if d<.59:
                    rgb=(104,225,255) if d>.30 else (170,249,255)
                    mask=rgb
                if abs(dx)<.13 and abs(dy)<.65:rgb=(7,12,23);mask=None
                if .08<dx<.35 and -.38<dy<-.12:rgb=(250,255,255);mask=rgb
            else:
                rgb={"cyan":(125,244,255),"white":(252,255,255),"blue":(71,183,245),"iris":(161,248,255),"pupil":(7,12,23)}[name]
                if name in ("cyan","blue","iris"):
                    a=.84+.16*max(0,1-abs(u-9.5)/10)
                    rgb=tuple(round(c*a) for c in rgb)
                if name!="pupil":mask=rgb
            atlas78[p:p+4]=bytes((*rgb,255))
            glow78[p:p+4]=bytes((*mask,255)) if mask else bytes(4)
for name,uv in tiles78.items():
    tile710(name,*uv["uv"])
# Alternate face UVs bake soft depth into the non-emitting materials.
# Front remains the original material placement. Never shade beam, core or eye.
variants710={}
for i,name in enumerate(materials710):
    for j,(side,shade) in enumerate((("side",.84),("top",1.06),("bottom",.75))):
        x=2+i*24;y=74+j*24
        tile710(name,x,y,shade)
        variants710[(name,side)]={"uv":[x,y],"uv_size":[20,20]}
reverse710={tuple(v["uv"]):name for name,v in tiles78.items()}
for bone in bones78:
    for cube in bone["cubes"]:
        for face,v in cube["uv"].items():
            name=reverse710[tuple(v["uv"])]
            if name in materials710 and face!="north":
                cube["uv"][face]=variants710[(name,"top" if face=="up" else "bottom" if face=="down" else "side")]
geo70.write_text(json.dumps(geometry78,separators=(",",":")))
encode72(base73,atlas78);encode72(mask73,glow78)
assert sum(glow78[p+3]>0 for p in range(0,len(glow78),4))>oldglow710
for p in [Path("build.gradle"),Path("src/main/resources/META-INF/neoforge.mods.toml")]:
    p.write_text(p.read_text().replace("2.7.9-alpha","2.7.10-alpha"))

# v2.7.11: bestiary visual overhaul. No behavior, hitbox, rig or animation changes.
# Each existing material is mapped to a bespoke texture atlas and every new
# anatomical detail belongs to its original moving parent bone.
pal711={
 "griever":((73,53,49),(175,142,117),(255,48,48),(25,18,24),(96,74,66)),
 "stalker":((58,69,73),(153,163,157),(240,247,252),(16,25,31),(86,101,108)),
 "hollow":((75,95,83),(190,194,164),(84,255,84),(20,36,30),(84,107,95)),
 "krampus":((76,48,36),(215,183,132),(255,118,15),(29,20,26),(151,35,50)),
 "imp":((166,46,40),(202,151,105),(255,222,51),(36,13,27),(109,39,43)),
 "frost_revenant":((106,170,202),(221,243,250),(84,204,255),(39,75,113),(91,148,190)),
 "abyssal_maw":((61,83,78),(190,197,168),(0,230,168),(24,37,38),(120,45,49)),
 "dread_sovereign":((58,52,77),(204,196,182),(186,84,255),(21,18,32),(110,81,151)),
 "lurker":((37,86,106),(154,185,204),(51,120,255),(12,28,45),(39,114,144)),
 "angel":((126,31,54),(215,186,149),(255,33,69),(39,16,34),(157,113,69))}
style711={"griever":"muscle","stalker":"chitin","hollow":"armor","krampus":"fur",
 "imp":"muscle","frost_revenant":"ice","abyssal_maw":"scale","dread_sovereign":"armor",
 "lurker":"scale","angel":"feather"}
details711={}
def add711(name,b,o,sz,mat,rot=None):
    details711.setdefault(name,[]).append((b,list(o),list(sz),mat,rot))
# Griever: stacked spinal ridges and interlocking ribs around the exposed heart.
for i in range(5):
    add711("griever","body",(-1.6,24+i*2.6,5.5),(3.2,2.8,2.5),"bone",(-25,0,0))
for s in (-1,1):
    side="left" if s>0 else "right";x=s*12
    for i in range(4):
        add711("griever","body",(s*(3.3+i*.65)-.7,24+i*1.5,-7),(1.4,2.7,1.4),"bone",(0,0,s*(35+i*7)))
    for i in range(3):
        add711("griever",side+"_arm_fist",(x-3+i*2,7,-4.7),(1.5,4,1.4),"bone",(10,0,0))
    add711("griever","head",(s*2.4-.9,36,-8.4),(1.8,.9,1.4),"plate",(0,0,s*14))
    add711("griever","head",(s*2.1-.55,32,-9.2),(1.1,2.4,1.1),"bone",(15,0,s*12))
# Stalker: insect carapace, sunken compound eyes, hooked mandibles.
for i in range(5):
    add711("stalker","body",(-2.5,24+i*1.5,2.8),(5,1.3,1.3),"plate",(0,0,0))
for s in (-1,1):
    side="left" if s>0 else "right"
    for i in range(4):
        add711("stalker","body",(s*2.7-.45,24+i*2,-3.1),(.9,2.1,1.4),"bone",(0,0,s*30))
    add711("stalker","head",(s*2-.5,42,-5.4),(1,1,1),"glow")
    add711("stalker","head",(s*2.2-.5,39.2,-5.5),(1,3.2,1.3),"bone",(15,0,-s*26))
    add711("stalker","head",(s*1.4-.4,38.5,-6.4),(.8,1.7,1),"bone",(32,0,-s*20))
    for i in range(3):
        add711("stalker",side+"_arm_forearm",(s*5-.6,12+i*2.2,-1.8),(1.2,1.7,1.1),"plate",(0,0,s*20))
# Hollow: ruined plated knight, chain-mail underlayers, hammered studs, fractured visor.
for s in (-1,1):
    side="left" if s>0 else "right";x=s*9
    for i in range(4):
        add711("hollow","body",(s*4-.65,22+i*1.7,-5.5),(1.3,1.1,.8),"trim",(0,0,s*18))
        add711("hollow",side+"_arm",(x-2+i*1.2,26,-4.4),(.65,.65,.85),"trim")
    for i in range(3):
        add711("hollow",side+"_leg",(s*4-2+i*1.5,10,-4.4),(.8,2,.65),"trim")
    add711("hollow","head",(s*2.7-.45,35,-5.1),(.9,2.6,1.1),"trim",(0,0,s*19))
for x in (-2,-1,0,1):
    add711("hollow","head",(x,32,-4.7),(.65,.75,1),"bone")
# Krampus: coarse fur silhouette, muzzle teeth, weathered harness and bells.
for s in (-1,1):
    side="left" if s>0 else "right"
    for i in range(5):
        add711("krampus","body",(s*(2+i*.75)-.65,31+i*.9,-5.3),(1.3,4,2),"skin",(12,0,s*(17+i*5)))
    for i in range(3):
        add711("krampus",side+"_arm",(s*8-.65,26+i*1.8,-3.1),(1.3,3,1.5),"skin",(10,0,s*18))
    add711("krampus","head",(s*1.8-.45,39,-10.9),(.9,1.7,1),"bone",(10,0,s*8))
    add711("krampus","body",(s*3.2-.6,29,-4.6),(1.2,8,.8),"trim",(0,0,s*11))
    add711("krampus","body",(s*3.4-.7,28,-5.1),(1.4,1.7,1.5),"trim")
for i in range(4):
    add711("krampus","body",(-4,30+i*2.1,10.2),(8,.65,.8),"trim")
# Imp: little hooked horns already articulated; add cheek spines, needle teeth and wing ribs.
for s in (-1,1):
    side="left" if s>0 else "right"
    for i in range(3):
        add711("imp","head",(s*(2.8+i*.25)-.35,15.5+i*1.2,-5.5),(.7,1.5,1.3),"bone",(0,0,s*32))
        add711("imp",side+"_wing",(s*(4+i*1.55)-.3,9.8+i*.65,2.6),(.6,4-i*.45,1),"trim",(0,0,s*24))
    add711("imp",side+"_ear",(s*6-.7,19.6,-2.9),(1.4,1.2,.65),"shadow",(0,0,s*25))
for x in (-1.5,-.5,.5,1.5):
    add711("imp","head",(x-.3,15.4,-7.8),(.6,1.4,.7),"bone",(10,0,0))
for i in range(3):
    add711("imp","body",(-.6,11+i*1.6,2.7),(1.2,1.8,1.4),"bone",(-25,0,0))
# Revenant: angular frost crystals along mane and five jointed tails.
for s in (-1,1):
    side="left" if s>0 else "right"
    for i in range(5):
        add711("frost_revenant","body",(s*(3.5-i*.4)-.65,17+i*.65,-8+i*1.5),(1.3,3.6,1.4),"trim",(18,0,s*(18+i*7)))
    add711("frost_revenant","head",(s*3-.6,24,-15.5),(1.2,2,1.5),"glow",(0,0,s*14))
    add711("frost_revenant",side+"_ear",(s*2.5-.65,27,-12.2),(1.3,2.8,.7),"trim")
for i in range(5):
    x=(i-2)*1.8
    for j in range(3):
        add711("frost_revenant",f"tail_{i}_mid",(x-.65,17.5,16+j*2.2),(1.3,2.8,1.3),"trim",(-28,0,(i-2)*9))
    add711("frost_revenant",f"tail_{i}_tip",(x-.55,16.8,26),(1.1,2.4,1.5),"glow",(-32,0,0))
# Maw: jagged upper teeth, overlapping dorsal osteoderms, articulated tail spikes.
for z in range(-34,-21,3):
    for s in (-1,1):
        add711("abyssal_maw","head",(s*(3.2+(z+34)*.08)-.45,7.2,z),(.9,2.5,1.2),"bone",(15,0,s*7))
for z in range(-10,12,3):
    for s in (-1,1):
        add711("abyssal_maw","body",(s*2.5-.9,12.7,z),(1.8,2.8,2.1),"plate",(-22,0,s*22))
for i,(z,w) in enumerate(((12,7),(21,5),(30,3.5),(38,1.5))):
    for j in range(2):
        add711("abyssal_maw",f"tail_{i}",(-.55,9+w*.5,z+1+j*3),(1.1,2.2-i*.3,1.7),"bone",(-25,0,0))
# Sovereign: miniature fractured orbit around relic, ritual crown teeth and fingers.
for j in range(12):
    if j in (2,8):continue
    a=j*math.pi/6
    add711("dread_sovereign","relic",(4.5*math.cos(a)-.6,14+4.5*math.sin(a)-.4,-1.3),(1.2,.8,1),"trim",(0,0,math.degrees(a)+90))
for i,x in enumerate((-9,0,9)):
    y=31+(4 if i==1 else 0)
    for s in (-1,1):
        add711("dread_sovereign",f"head_{i}",(x+s*2-.4,y+6,-3),(.8,3.5,1),"trim",(0,0,s*28))
    for j in range(3):
        add711("dread_sovereign",f"head_{i}",(x-1+j*.75,y+.6,-3.1),(.5,.8,.7),"bone")
# Lurker: bioluminescent gills, spine barbs, lantern-like face and fin rays.
for s in (-1,1):
    side="left" if s>0 else "right"
    for i in range(5):
        add711("lurker","body",(s*4-.4,10,-6+i*2.5),(.8,3.5,1),"glow",(18,0,0))
    for i in range(4):
        add711("lurker",side+"_fin",(s*(4+i*1.6)-.35,9.6,-3+i*.65),(.7,.8,5-i*.6),"trim")
    add711("lurker","head",(s*4.7-.5,15,-17),(1,2.8,2),"bone",(0,0,s*30))
for x in (-2.5,-1,1,2.5):
    add711("lurker","head",(x-.4,7.5,-18.7),(.8,2.6,1),"bone",(15,0,0))
for i,z in enumerate((9,18,27,35)):
    for j in range(2):
        add711("lurker",f"tail_{i}",(-.55,13-i*.65,z+j*3+1),(1.1,2.5-i*.35,1.5),"trim",(-30,0,0))
# Fallen angel: many eyes along feather vanes, broken halo, skeletal mask.
for s in (-1,1):
    side="left" if s>0 else "right"
    for j in range(5):
        x=s*(6+j*2)
        add711("angel",side+"_wing",(x-.45,23+j*.8,3.4),(.9,2.3,1.1),"trim",(0,0,s*(12+j*4)))
        add711("angel",side+"_wing",(x-.65,26+j*.35,2.9),(1.3,1.15,.8),"eye",(0,0,s*15))
    for j in range(5):
        x=s*(17+j*1.7)
        add711("angel",side+"_wing_outer",(x-.45,17+j*1.2,4.1),(.9,6-j*.65,.8),"bone",(8,0,s*(18+j*4)))
        if j%2==0:add711("angel",side+"_wing_outer",(x-.65,24-j*.4,3.7),(1.3,1.2,.8),"eye")
    add711("angel","head",(s*2-.45,33,-3.7),(.9,2.6,1),"bone",(0,0,s*18))
for j in range(6):
    a=j*math.pi/3
    add711("angel","halo",(math.cos(a)*5-.35,43.8,math.sin(a)*5-.35),(.7,1.9,.7),"glow",(0,0,0))
# Per-face atlas: distinct material textures, baked light, and localized emission.
# Tile variants keep repeated body segments from looking stamped.
for name,parts in material70.items():
    path=assets/f"geckolib/models/entity/{name}.geo.json"
    model=json.loads(path.read_text());bones=model["minecraft:geometry"][0]["bones"]
    byname={b["name"]:b for b in bones}
    original=sum(len(b["cubes"]) for b in bones)
    palette=dict(zip(("skin","bone","glow","shadow","plate"),pal711[name]))
    palette["trim"]=tuple(round(a*.65+b*.35) for a,b in zip(palette["bone"],palette["glow"]))
    palette["eye"]=palette["glow"]
    atlas=bytearray(512*512*4);mask=bytearray(len(atlas));tiles={}
    for k,(mat,base) in enumerate(palette.items()):
        for shadeidx,shade in enumerate((1.0,.83,1.10,.70)):
            for var in range(3):
                idx=k*12+shadeidx*3+var
                tx=(idx%16)*32;ty=(idx//16)*32
                tiles[(mat,shadeidx,var)]={"uv":[tx+1,ty+1],"uv_size":[30,30]}
                rng=random.Random(f"bestiary711-{name}-{mat}-{shadeidx}-{var}")
                for v in range(32):
                    for u in range(32):
                        x=u-1;y=v-1
                        mineral=math.sin(x*.31+y*.19+var)*3 + math.sin(y*.83-x*.19)*2
                        d=0;em=None
                        if mat=="glow":
                            q=max(0,1-abs(x-14.5)/16)
                            col=tuple(round(c*(.76+.24*q)+(255-c)*.50*q*q) for c in base)
                            em=col
                        elif mat=="eye":
                            dx=(x-14.5)/14;dy=(y-14.5)/9
                            r=dx*dx+dy*dy
                            col=(20,16,26) if r>1 else palette["bone"]
                            if r<.52:
                                col=base;em=base
                            if abs(dx)<.12 and r<.45:col=(9,7,14);em=None
                            if .12<dx<.35 and -.40<dy<-.15:col=(255,255,255);em=col
                        else:
                            if mat in ("plate","trim"):
                                d+=13 if x in (0,1,28,29) or y in (0,1,28,29) else 0
                                d-=15 if x in (3,26) or y in (3,26) else 0
                                if (x-5)**2+(y-5)**2<3 or (x-24)**2+(y-24)**2<3:d+=25
                                if (x+2*y+var*7)%31==0:d-=18
                            elif mat=="bone":
                                d+=11*math.sin(x*.25)+5*math.sin(y*.38)
                                if (x+y//3+var*5)%23==0:d-=17
                            elif mat=="skin":
                                style=style711[name]
                                if style=="fur":d+=12*math.sin(x*1.5+y*.2)+5*math.sin(x*.4-y*.5)
                                elif style in ("scale","chitin"):d+=13 if (y%6==0 or (x+3*(y//6))%8==0) else -3
                                elif style=="ice":d+=12*math.sin((x+y)*.29)+8*math.cos((x-y)*.17)
                                elif style=="feather":d+=9*math.sin(x*.8)+8*math.sin((x-y)*.22)
                                else:d+=10*math.sin(x*.65+y*.12)+5*math.cos(x*.2-y*.6)
                            col=tuple(max(0,min(255,round(c*shade+d+mineral+rng.randrange(-4,5)))) for c in base)
                        pos=((ty+v)*512+tx+u)*4
                        atlas[pos:pos+4]=bytes((*col,255))
                        if em:mask[pos:pos+4]=bytes((*em,255))
    def uv711(mat,var):
        return {face:dict(tiles[(mat,si,var)]) for face,si in (("north",0),("south",1),("east",1),("west",1),("up",2),("down",3))}
    for bone,part in zip(bones,parts):
        assert bone["name"]==part[0] and len(bone["cubes"])==len(part[3]),name
        for i,(cube,(_,_,mat)) in enumerate(zip(bone["cubes"],part[3])):
            cube["uv"]=uv711(mat,i%3)
    for i,(b,o,sz,mat,rot) in enumerate(details711[name]):
        assert b in byname and min(sz)>0,(name,b)
        cube={"origin":o,"size":sz,"uv":uv711(mat,i%3)}
        if rot:cube.update(rotation=rot,pivot=[round(o[k]+sz[k]/2,4) for k in range(3)])
        byname[b]["cubes"].append(cube)
    assert sum(len(b["cubes"]) for b in bones)==original+len(details711[name])
    assert len(details711[name])>=20,(name,len(details711[name]))
    path.write_text(json.dumps(model,separators=(",",":")))
    encode72(assets/f"textures/entity/{name}.png",atlas)
    encode72(assets/f"textures/entity/{name}_glowmask.png",mask)
    print("Bestiary polish",name,original,"->",original+len(details711[name]),"cubes")
for p in [Path("build.gradle"),Path("src/main/resources/META-INF/neoforge.mods.toml")]:
    p.write_text(p.read_text().replace("2.7.10-alpha","2.7.11-alpha"))

# v2.7.12: restart-safe hunt and cooperative Final Stand.
# A stale loaded mob must never prevent the hunt from starting. Retry after
# the minute boundary, rather than depending on precisely one game tick.
rt712=get("round/tick").splitlines()
old712=[l for l in rt712 if "run function glade:horror/spawn" in l]
assert len(old712)==1
put("horror/start712",["execute unless score #hunt glade matches 1 if score #clock glade matches 1200..14399 run function glade:horror/spawn"])
rt712[rt712.index(old712[0])]=call("horror/start712")
# A round still in the escape stage must not wipe its bridge enemies at dawn.
rt712=[l.replace("if score #clock glade matches 14400.. run function glade:round/dawn","if score #clock glade matches 14400.. unless score #escape glade matches 1 run function glade:round/dawn") for l in rt712]
# Keep the native randomized near-player attempts, but try a deterministic
# set of known corridor centers if none of the random offsets is passable.
# All original exclusion, terrain, player-distance and crowd checks remain.
# Outside the original grid use the ring's 8-block cell centers.
pool712=set(center(c) for c in eligible)
pool712.update((x,z) for x in range(-38,243,16) for z in range(-38,243,16) if x<0 or x>210 or z<0 or z>210)
# Sample the original cells on a 12-block lattice; use a second staggered set
# so each district has multiple candidates even during a solo run.
pool712=sorted((x,z) for x,z in pool712 if x<0 or x>210 or z<0 or z>210 or ((x//6+z//6)%3==0))
random.Random(2712).shuffle(pool712)
assert len(pool712)>100
put("horror/fallback712",[
    *[f"execute if score #placed65 glade matches 0 positioned {x+.5} -44 {z+.5} if loaded ~ ~ ~ if entity @a[tag=glade_runner,gamemode=!creative,gamemode=!spectator,distance=18..48] run function glade:horror/check65" for x,z in pool712]])
put("horror/choose65",get("horror/choose65").strip()+"\nexecute if score #placed65 glade matches 0 run function glade:horror/fallback712")
# Don't count mobs outside the Overworld; and don't treat an attempted summon
# as a successful one if a spawn or entity load actually failed.
valid712=get("horror/validate65").splitlines()
valid712=[l.replace('Tags:["glade_mob","g65_roamer"]','Tags:["glade_mob","g65_roamer","g712_new"]') if "run summon glade:" in l else l for l in valid712]
valid712=[l.replace("scoreboard players set #placed65 glade 1","execute if entity @e[tag=g712_new,distance=..2] run scoreboard players set #placed65 glade 1") for l in valid712]
valid712.append("tag @e[tag=g712_new,distance=..2] remove g712_new")
put("horror/validate65",valid712)
# Reset explicit hunt state regardless of whether any entity was loaded.
put("stop",get("stop").strip()+"\nscoreboard players set #hunt glade 0\nscoreboard players set #spawn65 glade 0\nscoreboard players set #released67 glade 0")
put("horror/status712",[
    *[f"scoreboard players get {score} glade" for score in ("#state","#clock","#hunt","#players65","#target65","#count65","#placed65","#released67")],
    "execute in minecraft:overworld store result score #live712 glade if entity @e[tag=g65_roamer]",
    "scoreboard players get #live712 glade"])
# The Final Stand: two shared defense checkpoints, with persistent progress.
# Keep the existing bridge formation and original geometry. Do not require
# kills, which could strand solo players or leave a hidden mob hard-locking the run.
zones712=("x=274,y=-45,z=102,dx=7,dy=4,dz=6","x=326,y=-45,z=101,dx=8,dy=4,dz=8")
goal712=(200,240)
for f in ("round/init","stop","finale/start","finale/return"):
    put(f,get(f).strip()+"\nscoreboard players set #bridge712_phase glade 0\nscoreboard players set #bridge712_hold glade 0\nscoreboard players set #bridge712_wave glade 0")
put("finale/bridge_release",[
    *[l for l in get("finale/bridge_release").splitlines() if "Fight through or run." not in l],
    "scoreboard players set #bridge712_phase glade 1",
    "scoreboard players set #bridge712_hold glade 0",
    "scoreboard players set #bridge712_wave glade 0",
    "title @a[tag=glade_runner] subtitle "+msg("Hold the bridge signal to open the route.","gold"),
    "tellraw @a[tag=glade_runner] "+msg("FINAL STAND: Reach the gold signal on the bridge (X 278), hold it for 10 seconds, then defend the courtyard.","gold")])
# Reinforcements are one-shot and use the same verified spawn route checks.
# They spawn behind or ahead of the defense point, never under a runner.
for phase,spots in ((1,[("stalker",264,106,1),("imp",292,105,1),("griever",258,104,4),("hollow",298,101,7)]),
                    (2,[("imp",309,107,1),("frost_revenant",338,108,1),("griever",316,115,4),("hollow",335,95,7)])):
    waves712=["scoreboard players set #bridge712_wave glade 1",
        "execute store result score #bridge712_players glade if entity @a[tag=glade_runner,gamemode=!spectator,gamemode=!creative]"]
    for kind,x,z,limit in spots:
        waves712.append(f'execute if score #bridge712_players glade matches {limit}.. positioned {x+.5} -44 {z+.5} if block ~ ~ ~ air if block ~ ~1 ~ air unless block ~ ~-1 ~ air unless entity @a[distance=..6] run summon glade:{kind} ~ ~ ~ {{Tags:["glade_mob","g64_bridge"],PersistenceRequired:1b}}')
    waves712.append(sound("entity.warden.heartbeat","@a[tag=glade_runner]",.9,.7))
    put(f"finale/bridge_wave712_{phase}",waves712)
for i,(zone,goal,x) in enumerate(zip(zones712,goal712,(278,330)),1):
    sel=f"@a[tag=glade_runner,gamemode=!creative,gamemode=!spectator,{zone}]"
    lines=[
        f"execute if entity {sel} run scoreboard players add #bridge712_hold glade 1",
        f"execute if score #bridge712_hold glade matches 40.. if score #bridge712_wave glade matches 0 run function glade:finale/bridge_wave712_{i}",
        f"execute if score #aura70 glade matches 0 positioned {x} -43.5 105 run particle minecraft:dust{{color:[1.0,0.7,0.12],scale:1.4}} ~ ~ ~ 2.3 .15 2.3 0 20 force @a[tag=glade_runner,distance=..48]",
        f"execute if score #aura70 glade matches 0 positioned {x} -42 105 run particle minecraft:end_rod ~ ~ ~ .5 2 .5 .02 8 force @a[tag=glade_runner,distance=..64]",
        f"execute if score #bridge712_hold glade matches {goal}.. run function glade:finale/bridge_complete712_{i}"]
    put(f"finale/bridge_hold712_{i}",lines)
    complete=[
        f"scoreboard players set #bridge712_phase glade {i+1}",
        "scoreboard players set #bridge712_hold glade 0",
        "scoreboard players set #bridge712_wave glade 0",
        sound("block.beacon.activate","@a[tag=glade_runner]",1.0,1.2)]
    if i==1:complete += ["give @a[tag=glade_runner] golden_apple 1",
        "title @a[tag=glade_runner] title "+msg("BRIDGE SECURED","green"),
        "tellraw @a[tag=glade_runner] "+msg("Push to the courtyard signal (X 330). Hold it for 12 seconds.","gold")]
    else:complete += ["title @a[tag=glade_runner] title "+msg("SANCTUARY OPEN","green"),
        "tellraw @a[tag=glade_runner] "+msg("The sanctuary portal is unlocked. Run to the castle mosaic!","green")]
    put(f"finale/bridge_complete712_{i}",complete)
# Shared objective status (seconds remaining, rounded up); when nobody
# occupies the ring its charge pauses rather than resetting.
hud712=get("round/objectives_escape68").splitlines()
hud712.extend([
    "scoreboard players set #bridge712_twenty glade 20",
    "execute if score #bridge712_phase glade matches 1 run scoreboard players set exit_status glade_objectives 219",
    "execute if score #bridge712_phase glade matches 2 run scoreboard players set exit_status glade_objectives 259",
    "execute if score #bridge712_phase glade matches 1..2 run scoreboard players operation exit_status glade_objectives -= #bridge712_hold glade",
    "execute if score #bridge712_phase glade matches 1..2 run scoreboard players operation exit_status glade_objectives /= #bridge712_twenty glade",
    "execute if score #bridge712_phase glade matches 1 run scoreboard players display name exit_status glade_objectives "+msg("Hold bridge • X 278", "gold"),
    "execute if score #bridge712_phase glade matches 2 run scoreboard players display name exit_status glade_objectives "+msg("Hold courtyard • X 330","gold")])
put("round/objectives_escape68",hud712)
# Complete only after both checkpoints; respect existing player extraction and
# roster logic. Even if a runner crosses the palace early, show clear guidance.
rt712=[l.replace("if score #escape glade matches 1 as @a[tag=glade_runner,tag=g63_roster,x=364","if score #escape glade matches 1 if score #bridge712_phase glade matches 3 as @a[tag=glade_runner,tag=g63_roster,x=364") if "run function glade:finale/finish" in l else l for l in rt712]
rt712.extend([
    "execute if score #stand65 glade matches 2 if score #bridge712_phase glade matches 1 run function glade:finale/bridge_hold712_1",
    "execute if score #stand65 glade matches 2 if score #bridge712_phase glade matches 2 run function glade:finale/bridge_hold712_2",
    "execute if score #escape glade matches 1 if score #bridge712_phase glade matches ..2 if score #aura70 glade matches 0 run title @a[tag=glade_runner,x=364,y=-44,z=102,dx=6,dy=3,dz=6] actionbar "+msg("Secure both defense signals before escaping.","red")])
put("round/tick",rt712)
# Native /reset and /arm behavior continues to work; diagnostics can be run
# from chat or console without altering round state.
assert "#clock glade matches 1200..14399" in get("horror/start712") and "unless entity" not in get("horror/start712")
assert any("#bridge712_phase glade matches 3" in l and "finale/finish" in l for l in rt712)
for p in [Path("build.gradle"),Path("src/main/resources/META-INF/neoforge.mods.toml")]:
    p.write_text(p.read_text().replace("2.7.11-alpha","2.7.12-alpha"))

# v2.8: Cursed Labyrinth — a separate experimental version of the base.
# Preserve all surface corridors, relay beacon coordinates, water trial,
# hunters, bridge defenses, and finale. Add four playable service chambers
# beneath the existing relay landmarks, with shared solo-capable objectives.
names28=("Drowned Vault","Bone Crypt","Infernal Engine","Frozen Heart")
desc28=(
 "Activate three valves, drain the basin, then touch the exposed emerald seal.",
 "Read the three colored wall runes left to right. Touch the matching floor plates in order.",
 "Activate three copper switches. Cross the forge lanes when the red warning lamps go dark.",
 "Climb the three icy crystal platforms, collect each fragment, then touch the emerald seal.")
centers28=[center(c) for c in relays]
def msg28(t,c="gold"):return msg(t,c)
def loc28(x,y,z,r=.80):
    return f"positioned {x+.5} {y} {z+.5} as @a[tag=glade_runner,gamemode=!creative,gamemode=!spectator,distance=..{r}]"
def roomsel28(x,z):
    return f"@a[tag=glade_runner,gamemode=!creative,gamemode=!spectator,x={x-6},y=-59,z={z-6},dx=12,dy=11,dz=12]"
def spot28(i,x,y,z,callname):
    return f"execute if score #relay{i} glade matches 0 {loc28(x,y,z)} run function glade:{callname}"
def piece28(x,y,z,b):return setb(x,y,z,b)
palette28=(
 ("prismarine_bricks","dark_prismarine","sea_lantern","prismarine"),
 ("deepslate_tiles","polished_blackstone_bricks","ochre_froglight","bone_block"),
 ("polished_blackstone_bricks","nether_bricks","shroomlight","cut_copper"),
 ("packed_ice","polished_deepslate","sea_lantern","blue_ice"))
install28=[];reset28=[];ticks28=[]
for i,(x,z) in enumerate(centers28):
    floor,wall,light,accent=palette28[i]
    # Shell lies under the maze floor, above the minimum build height.
    # No trap or wall is intentionally altered above y=-47.
    build28=[
      fill(x-7,z-7,x+7,z+7,-58,-47,wall),
      fill(x-6,z-6,x+6,z+6,-57,-48,"air"),
      fill(x-6,z-6,x+6,z+6,-57,-57,floor),
      fill(x-6,z-6,x+6,z+6,-48,-48,wall)]
    for dx,dz in ((-6,-6),(6,-6),(-6,6),(6,6)):
        build28 += [fill(x+dx,z+dz,x+dx,z+dz,-56,-49,accent),piece28(x+dx,-50,z+dz,light)]
    for dx,dz in ((-5,0),(5,0),(0,-5),(0,5)):
        build28 += [piece28(x+dx,-57,z+dz,light),piece28(x+dx,-49,z+dz,light)]
    # Entry at the original relay and return at the chamber's south edge.
    # Preserve the old visible relay center/beam and its tested existing pads.
    build28 += [piece28(x-1,-45,z+1,"lodestone"),fill(x-1,z+1,x-1,z+1,-44,-42,"air"),
                piece28(x,-57,z+6,"crying_obsidian"),piece28(x,-56,z+6,"air")]
    put(f"maze28/build_{i}",build28)
    install28.extend([f"forceload add {x-7} {z-7} {x+7} {z+7}",call(f"maze28/build_{i}")])
    # Keep the room chunks loaded alongside each existing relay. Only ~16
    # extra chunks in total around these four objectives.
    reset28 += [f"scoreboard players set #r28_{i}_step glade 0",f"scoreboard players set #r28_{i}_lock glade 0"]
    put(f"maze28/enter_{i}",[
        f"execute if score #relay{i} glade matches 1 run return 0",
        f"execute if score #discovered{i} glade matches 0 run function glade:relay/discover_{i}",
        f"tp @s {x+.5} -56 {z+4.5} 180 0",
        "effect give @s slow_falling 2 0 true",
        "title @s title "+msg28(names28[i],"aqua"),
        "tellraw @s "+msg28(desc28[i]),
        "tellraw @s "+msg28("Step on the purple return seal at the south wall to leave. Team progress is saved.","gray")])
    put(f"maze28/leave_{i}",[f"tp @s {x-.5} -44 {z-.5} 0 0","effect give @s slow_falling 2 0 true"])
    ticks28 += [
      f"execute if score #relay{i} glade matches 0 {loc28(x-1,-44,z+1,.72)} run function glade:maze28/enter_{i}",
      f"execute {loc28(x,-56,z+6,.78)} run function glade:maze28/leave_{i}"]
    # A bright doorway on the surface signals an undiscovered chamber.
    ticks28.append(f"execute if score #relay{i} glade matches 0 if score #aura70 glade matches 0 positioned {x-.5} -43.7 {z+1.5} run particle minecraft:end_rod ~ ~ ~ .12 .5 .12 .01 6 normal @a[tag=glade_runner,distance=..24]")
    # completion cannot double-count, even when two players reach at once.
    put(f"maze28/finish_{i}",[
        f"execute unless score #relay{i} glade matches 0 run return 0",
        call(f"relay/{i}"),
        "give @s golden_apple 1",
        "title @s title "+msg28("RELAY RESTORED","green"),
        f"tp @s {x-.5} -44 {z-.5} 0 0"])
# Drowned Vault: three dry valve plates and a recessed flooded basin.
x,z=centers28[0]
valves28=[(x-5,z-4),(x+5,z-4),(x-5,z+3)]
drowned28=[fill(x-2,z-2,x+2,z+2,-57,-57,"water"),
           fill(x-2,z-2,x+2,z+2,-58,-58,"water"),
           fill(x-2,z-2,x+2,z+2,-59,-59,"prismarine_bricks"),
           piece28(x,-59,z,"emerald_block")]
for j,(u,v) in enumerate(valves28):
    drowned28 += [piece28(u,-57,v,"copper_block"),piece28(u,-56,v,"air")]
    reset28 += [f"scoreboard players set #valve28_{j} glade 0",piece28(u,-57,v,"copper_block")]
    put(f"maze28/valve_{j}",[
        f"execute unless score #valve28_{j} glade matches 0 run return 0",
        f"scoreboard players set #valve28_{j} glade 1",
        "scoreboard players add #r28_0_step glade 1",
        piece28(u,-57,v,"oxidized_copper"),
        "playsound minecraft:block.copper.place master @s ~ ~ ~ 1 .8",
        "tellraw @s "+msg28("Valve activated.","aqua")])
    ticks28.append(spot28(0,u,-56,v,f"maze28/valve_{j}"))
put("maze28/drain",[
    "scoreboard players set #r28_0_lock glade 1",
    fill(x-2,z-2,x+2,z+2,-58,-57,"air"),
    "tellraw @a[tag=glade_runner] "+msg28("The Drowned Vault has drained. Descend to the emerald seal.","aqua")])
ticks28 += [
    "execute if score #relay0 glade matches 0 if score #r28_0_step glade matches 3.. if score #r28_0_lock glade matches 0 run function glade:maze28/drain",
    f"execute if score #r28_0_step glade matches 3.. {loc28(x,-58,z)} if score #relay0 glade matches 0 run function glade:maze28/finish_0"]
put("maze28/build_0",get("maze28/build_0").strip()+"\n"+"\n".join(drowned28))
reset28 += drowned28
# Bone Crypt: randomized 3-rune clue, 4 marked plates, shared debounce.
x,z=centers28[1]
colors28=("red","blue","yellow","purple")
pads28=[(x-4,z-2),(x+4,z-2),(x-4,z+2),(x+4,z+2)]
seq28=((1,0,2),(3,2,1),(0,3,2),(2,1,3))
crypt28=[]
for j,(u,v) in enumerate(pads28):
    crypt28 += [piece28(u,-57,v,colors28[j]+"_concrete"),piece28(u,-56,v,"air")]
    # Tomb plinth against the wall, not in the walking lane.
    crypt28 += [piece28(u,-56,z-6,"bone_block"),piece28(u,-55,z-6,"skeleton_skull")]
for j,order in enumerate(seq28):
    put(f"maze28/crypt_clue_{j}",[piece28(x-2+2*k,-53,z-6,colors28[c]+"_concrete") for k,c in enumerate(order)])
    for k,c in enumerate(order):
        pass
put("maze28/crypt_reset",[
    "execute store result score #crypt28_order glade run random value 0..3",
    *[f"execute if score #crypt28_order glade matches {j} run function glade:maze28/crypt_clue_{j}" for j in range(4)]])
reset28.append(call("maze28/crypt_reset"))
put("maze28/build_1",get("maze28/build_1").strip()+"\n"+"\n".join(crypt28)+"\n"+call("maze28/crypt_reset"))
for j,(u,v) in enumerate(pads28):
    lines=["execute unless score #r28_1_lock glade matches 0 run return 0",
           "scoreboard players set #r28_1_lock glade 1",
           "scoreboard players set #crypt28_ok glade 0"]
    for k,order in enumerate(seq28):
        for n,c in enumerate(order):
            if c==j:lines.append(f"execute if score #crypt28_order glade matches {k} if score #r28_1_step glade matches {n} run scoreboard players set #crypt28_ok glade 1")
    lines += ["execute if score #crypt28_ok glade matches 0 run scoreboard players set #r28_1_step glade 0",
        "execute if score #crypt28_ok glade matches 0 run tellraw @s "+msg28("Wrong rune. The sequence has reset.","red"),
        "execute if score #crypt28_ok glade matches 1 run scoreboard players add #r28_1_step glade 1",
        "execute if score #crypt28_ok glade matches 1 run playsound minecraft:block.amethyst_block.chime master @s ~ ~ ~ 1 1.2",
        "execute if score #r28_1_step glade matches 3.. run function glade:maze28/finish_1"]
    put(f"maze28/rune_{j}",lines)
    ticks28.append(spot28(1,u,-56,v,f"maze28/rune_{j}"))
# Release shared debounce when no participant occupies any rune.
checks28=" ".join(f"unless entity @a[tag=glade_runner,x={u},y=-56,z={v},dx=0,dy=1,dz=0]" for u,v in pads28)
ticks28.append(f"execute {checks28} run scoreboard players set #r28_1_lock glade 0")
# Infernal Engine: timed hot floor strips, warning lamps and three switches.
x,z=centers28[2]
switches28=[(x-5,z-4),(x+5,z-4),(x+4,z+3)]
forge28=[piece28(x,-57,z,"emerald_block")]
for j,(u,v) in enumerate(switches28):
    forge28.append(piece28(u,-57,v,"copper_block"))
    reset28 += [f"scoreboard players set #forge28_{j} glade 0",piece28(u,-57,v,"copper_block")]
    put(f"maze28/forge_switch_{j}",[
        f"execute unless score #forge28_{j} glade matches 0 run return 0",
        f"scoreboard players set #forge28_{j} glade 1",
        "scoreboard players add #r28_2_step glade 1",
        piece28(u,-57,v,"oxidized_copper"),
        "playsound minecraft:block.piston.extend master @s ~ ~ ~ 1 .8",
        "tellraw @s "+msg28("Engine switch powered.","gold")])
    ticks28.append(spot28(2,u,-56,v,f"maze28/forge_switch_{j}"))
for hot in (0,1):
    lines=[]
    for dz in (-2,2):
        lines += [fill(x-3,z+dz,x+3,z+dz,-57,-57,"magma_block" if hot else "polished_blackstone_bricks"),
                  piece28(x-5,-54,z+dz,"redstone_block" if hot else "coal_block"),
                  piece28(x+5,-54,z+dz,"redstone_block" if hot else "coal_block")]
    put(f"maze28/forge_heat_{hot}",lines)
forge28 += get("maze28/forge_heat_0").splitlines()
put("maze28/build_2",get("maze28/build_2").strip()+"\n"+"\n".join(forge28))
reset28 += ["scoreboard players set #forge28_clock glade 0",call("maze28/forge_heat_0")]
ticks28 += [
    f"execute if score #relay2 glade matches 0 if entity {roomsel28(x,z)} run scoreboard players add #forge28_clock glade 1",
    "execute if score #forge28_clock glade matches 40 run function glade:maze28/forge_heat_1",
    "execute if score #forge28_clock glade matches 100 run function glade:maze28/forge_heat_0",
    "execute if score #forge28_clock glade matches 140.. run scoreboard players set #forge28_clock glade 0",
    f"execute if score #r28_2_step glade matches 3.. {loc28(x,-56,z)} if score #relay2 glade matches 0 run function glade:maze28/finish_2"]
# Frozen Heart: three raised crystal platforms with forgiving step routes.
x,z=centers28[3]
ice28=[piece28(x,-57,z,"emerald_block")]
crystals28=[(x-4,-53,z-4),(x+4,-52,z-4),(x+4,-53,z+3)]
for j,(u,y,v) in enumerate(crystals28):
    # Four simple staggered ice steps ascending to each tower; falling
    # returns to the floor rather than requiring a death or restart.
    dx=1 if u<x else -1
    for k in range(y+57):
        px=u+dx*(y+56-k)
        ice28 += [fill(px,v,px,v,-56,-56+k,"packed_ice")]
    ice28 += [fill(u,v,u,v,-56,y,"blue_ice"),piece28(u,y,v,"amethyst_block")]
    reset28 += [f"scoreboard players set #ice28_{j} glade 0",piece28(u,y,v,"amethyst_block")]
    put(f"maze28/ice_collect_{j}",[
        f"execute unless score #ice28_{j} glade matches 0 run return 0",
        f"scoreboard players set #ice28_{j} glade 1",
        "scoreboard players add #r28_3_step glade 1",
        piece28(u,y,v,"emerald_block"),
        "playsound minecraft:block.amethyst_block.chime master @s ~ ~ ~ 1 1.4",
        "tellraw @s "+msg28("Frozen fragment recovered.","aqua")])
    ticks28.append(spot28(3,u,y+1,v,f"maze28/ice_collect_{j}"))
put("maze28/build_3",get("maze28/build_3").strip()+"\n"+"\n".join(ice28))
ticks28.append(f"execute if score #r28_3_step glade matches 3.. {loc28(x,-56,z)} if score #relay3 glade matches 0 run function glade:maze28/finish_3")
# Install on new setup; also provide an explicit upgrade path for a built world.
# All original forceloads are left intact; four small room chunks remain loaded.
put("maze28/install",install28+["scoreboard players set #maze28_installed glade 1",
    "tellraw @a "+msg28("Four Cursed Labyrinth vaults installed.","green")])
put("build/ring_finish",get("build/ring_finish").replace("scoreboard players set #ready glade 1",call("maze28/install")+"\nscoreboard players set #ready glade 1").strip())
# Native round init can repair the four rooms and restore puzzle state,
# with no entire-maze rebuild for every new event.
put("maze28/reset",reset28)
put("round/init",get("round/init").strip()+"\nexecute unless score #maze28_installed glade matches 1 run function glade:maze28/install\n"+call("maze28/reset"))
# Replace legacy proximity-only completion. Beacon discovery and final relay
# functions still own the keys/HUD, preventing a second completion.
put("relay/challenges",ticks28)
hud28=get("round/objectives_hunt68")
for a,b in zip(("Endurance","Sequence","Guardian","Ascension"),names28):hud28=hud28.replace(a,b)
put("round/objectives_hunt68",hud28)
# Optional relic shrines: spaced corridor centers away from traps and relay
# rooms. Spawn visible POI only when the local floor and headroom qualify.
candidates28=[]
eligible28=sorted(eligible)
random.Random(280).shuffle(eligible28)
for c in eligible28:
    u,v=center(c)
    if any(math.hypot(u-a,v-b)<22 for a,b in centers28+[(105,105)]):continue
    if c in trap_cells or c in obstacle_cells:continue
    if not all(math.hypot(u-a,v-b)>=26 for a,b in candidates28):continue
    candidates28.append((u,v))
assert len(candidates28)>=12
shrines28=candidates28[:18]
poi28=[]
for i,(u,v) in enumerate(shrines28):
    score=f"#relic28_{i}"
    reset28 += [f"scoreboard players set {score} glade 0"]
    poi28.extend([
      f"execute if score {score} glade matches 0 positioned {u+.5} -44 {v+.5} if loaded ~ ~ ~ if entity @a[tag=glade_runner,distance=..24] if block ~ ~ ~ air if block ~ ~1 ~ air unless block ~ ~-1 ~ air if score #aura70 glade matches 0 run particle minecraft:enchant ~ ~.6 ~ .45 .6 .45 .4 30 normal @a[tag=glade_runner,distance=..24]",
      f"execute if score {score} glade matches 0 {loc28(u,-44,v,.85)} if block {u} -44 {v} air run function glade:maze28/relic_{i}"])
    put(f"maze28/relic_{i}",[
       f"execute unless score {score} glade matches 0 run return 0",
       f"scoreboard players set {score} glade 1",
       "scoreboard players add @s g28_relics 1",
       "give @s "+("golden_apple 1" if i%3==0 else "cooked_beef 4" if i%3==1 else "iron_ingot 3"),
       "playsound minecraft:block.amethyst_block.chime master @s ~ ~ ~ 1 1.15",
       "title @s actionbar "+msg28("Lost relic recovered — supplies awarded.","light_purple")])
reset28 += ["scoreboard objectives add g28_relics dummy","scoreboard players set @a g28_relics 0"]
put("maze28/reset",reset28)
put("maze28/relics",poi28)
# Extend the original ambient event pool with three non-combat exploration
# events; retain existing sound events and choose a single nearby runner.
rand28=get("horror/random_event").replace("random value 0..5","random value 0..8").splitlines()
for k in range(6,9):
    rand28.append(f"execute if score #horror_choice glade matches {k} as @a[tag=glade_runner,gamemode=!creative,gamemode=!spectator,sort=random,limit=1] at @s unless entity @s[x=79,y=-45,z=79,dx=52,dy=30,dz=52] run function glade:maze28/event_{k}")
put("horror/random_event",rand28)
put("maze28/event_6",["playsound minecraft:block.chain.break ambient @s ~ ~ ~ .8 .55","effect give @s darkness 3 0 true","title @s actionbar "+msg28("Something swallowed the light.","dark_gray")])
put("maze28/event_7",["playsound minecraft:block.bell.resonate ambient @s ~ ~ ~ .8 .6","particle minecraft:soul_fire_flame ~4 ~1 ~-3 1 .7 1 .02 24 normal @s","title @s actionbar "+msg28("A false signal flickers nearby.","dark_aqua")])
put("maze28/event_8",["playsound minecraft:entity.item.pickup master @s ~ ~ ~ .8 .9","give @s bread 3","title @s actionbar "+msg28("You find abandoned rations.","gold")])
put("round/tick",get("round/tick").strip()+"\nexecute if score #escape glade matches 0 run function glade:maze28/relics")
# Cleanup user-visible status and effects on abort. Native world geometry,
# bestiary and the ending assets are intentionally unchanged.
put("stop",get("stop").strip()+"\neffect clear @a[tag=glade_runner] darkness")
for p in [Path("build.gradle"),Path("src/main/resources/META-INF/neoforge.mods.toml")]:
    p.write_text(p.read_text().replace("2.7.12-alpha","2.8.0-alpha"))
print("Cursed Labyrinth: four vaults,",len(shrines28),"optional relics, three new ambient events")
# Harden asynchronous room installation and round lifecycle.
put("maze28/install",["execute if score #state glade matches 1 run return 0",
    "scoreboard players set #maze28_installed glade 0"]+
    [l for l in install28 if l.startswith("forceload")]+
    ["schedule function glade:maze28/install_finish 40t replace"])
put("maze28/install_finish",[l for l in install28 if l.startswith("function")]+[
    "function glade:maze28/reset",
    "scoreboard players set #maze28_installed glade 1",
    "tellraw @a "+msg28("Four Cursed Labyrinth vaults installed.","green")])
start28=get("start").splitlines()
put("start",["execute if score #ready glade matches 1 unless score #maze28_installed glade matches 1 run function glade:maze28/install",
    "execute if score #ready glade matches 1 unless score #maze28_installed glade matches 1 run tellraw @s "+msg28("Vaults are preparing. Wait for confirmation before starting.","yellow"),
    "execute if score #ready glade matches 1 unless score #maze28_installed glade matches 1 run return 0"]+start28)
arm28=get("winter/arm").splitlines()
idx28=next(i for i,l in enumerate(arm28) if l.startswith("scoreboard players set #winter"))
arm28[idx28:idx28]=[
    "execute unless score #maze28_installed glade matches 1 run tellraw @s "+msg28("Preparing the new challenge vaults. Wait for confirmation, then arm again.","yellow"),
    "execute unless score #maze28_installed glade matches 1 run function glade:maze28/install",
    "execute unless score #maze28_installed glade matches 1 run return 0"]
put("winter/arm",arm28)
put("round/init",get("round/init").replace("execute unless score #maze28_installed glade matches 1 run function glade:maze28/install\n","").replace("function glade:maze28/reset","execute if score #maze28_installed glade matches 1 run function glade:maze28/reset"))
t28=get("relay/challenges").splitlines()
for j,l in enumerate(t28):
    if "run function glade:maze28/forge_heat_" in l:
        t28[j]=l.replace(" run function",f" if entity {roomsel28(*centers28[2])} run function")
for j,(x,z) in enumerate(centers28):
    t28.append(f"execute if score #relay{j} glade matches 0 positioned {x-.5} -44 {z+1.5} run title @a[tag=glade_runner,distance=..3] actionbar "+msg28("Step on the lodestone: "+names28[j],"aqua"))
put("relay/challenges",["execute unless score #maze28_installed glade matches 1 run return 0"]+t28)
st28=get("stop").replace("effect clear @a[tag=glade_runner] darkness","").strip()
put("stop",["effect clear @a[tag=glade_runner] darkness"]+[
    f"execute in minecraft:overworld as {roomsel28(x,z)} at @s run tp @s {x-.5} -44 {z-.5}" for x,z in centers28]+st28.splitlines())
# Static checks.
for f in root.rglob("*.mcfunction"):
    for ref in re.findall(r"(?:function|schedule function) glade:([a-z0-9_/]+)",f.read_text()):
        assert (root/(ref+".mcfunction")).exists(),(f,ref)
assert len(trap_cells)==54 and len(shifts)==48 and len(shelters)==4
print(f"Generated {M+1} x {M+1} maze, {len(outer)} connected exterior cells, {len(build)} construction commands, 54 traps, 48 shutters, 4 temporary shelters.")
