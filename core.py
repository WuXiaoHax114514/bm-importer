"""BuilderMaster 蓝图转换核心。

不依赖任何第三方库，把常见建筑格式统一成 BuilderMaster 的 DBBuild 蓝图。
支持的输入：.schem（Sponge v1/v2）、.schematic（旧版数字 ID）、
.mcstructure（基岩）、.litematic（Litematica）、.json（DBBuild 或 palette+blocks）。
"""

import gzip
import json
import math
import struct
from datetime import datetime


# ---------------------------------------------------------------- 字节读取


class Reader:
    def __init__(self, data: bytes, little_endian: bool = False):
        self.b = data
        self.p = 0
        self.le = little_endian

    def u8(self):
        v = self.b[self.p]
        self.p += 1
        return v

    def i8(self):
        v = self.u8()
        return v - 256 if v > 127 else v

    def i16(self):
        v = struct.unpack_from("<h" if self.le else ">h", self.b, self.p)[0]
        self.p += 2
        return v

    def i32(self):
        v = struct.unpack_from("<i" if self.le else ">i", self.b, self.p)[0]
        self.p += 4
        return v

    def i64(self):
        v = struct.unpack_from("<q" if self.le else ">q", self.b, self.p)[0]
        self.p += 8
        return v

    def f32(self):
        v = struct.unpack_from("<f" if self.le else ">f", self.b, self.p)[0]
        self.p += 4
        return v

    def f64(self):
        v = struct.unpack_from("<d" if self.le else ">d", self.b, self.p)[0]
        self.p += 8
        return v

    def string(self):
        n = self.i16()
        raw = self.b[self.p:self.p + n]
        self.p += n
        return raw.decode("utf-8", "replace")

    def take(self, n):
        if n < 0:
            n = 0
        v = self.b[self.p:self.p + n]
        self.p += n
        return v


def _nbt_payload(tag, r):
    if tag == 0:
        return None
    if tag == 1:
        return r.i8()
    if tag == 2:
        return r.i16()
    if tag == 3:
        return r.i32()
    if tag == 4:
        return r.i64()
    if tag == 5:
        return r.f32()
    if tag == 6:
        return r.f64()
    if tag == 7:
        return r.take(r.i32())
    if tag == 8:
        return r.string()
    if tag == 9:
        et = r.u8()
        n = max(0, r.i32())
        return [_nbt_payload(et, r) for _ in range(n)]
    if tag == 10:
        out = {}
        while True:
            t = r.u8()
            if t == 0:
                break
            name = r.string()
            out[name] = _nbt_payload(t, r)
        return out
    if tag == 11:
        n = max(0, r.i32())
        return [r.i32() for _ in range(n)]
    if tag == 12:
        n = max(0, r.i32())
        return [r.i64() for _ in range(n)]
    raise ValueError("未知 NBT 类型 %s" % tag)


def nbt_read(data: bytes, little_endian=False):
    r = Reader(data, little_endian)
    if r.u8() != 10:
        raise ValueError("根标签不是 Compound")
    r.string()
    return _nbt_payload(10, r)


def maybe_gunzip(data: bytes) -> bytes:
    if len(data) > 2 and data[0] == 0x1F and data[1] == 0x8B:
        return gzip.decompress(data)
    return data


# ---------------------------------------------------------------- 方块状态


def ensure_ns(block_id):
    s = str(block_id or "").strip().lower()
    if not s:
        return ""
    if ":" not in s:
        s = "minecraft:" + s
    return s


def clean_states(states):
    out = {}
    if not states:
        return out
    for k, v in states.items():
        key = str(k).replace("minecraft:", "")
        if key in ("name", "Name", "version"):
            continue
        if isinstance(v, bool):
            v = 1 if v else 0
        out[key] = v
    return out


def parse_palette_key(text):
    text = str(text or "")
    i = text.find("[")
    if i < 0:
        return ensure_ns(text), {}
    block_id = ensure_ns(text[:i])
    body = text[i + 1:text.rfind("]")]
    states = {}
    for kv in body.split(","):
        if "=" not in kv:
            continue
        k, v = kv.split("=", 1)
        k = k.strip().replace("minecraft:", "")
        v = v.strip()
        if v == "true":
            v = 1
        elif v == "false":
            v = 0
        elif v.lstrip("-").isdigit():
            v = int(v)
        if k:
            states[k] = v
    return block_id, states


# ---------------------------------------------------------------- legacy ID

_NUMERIC_RAW = (
    "0=air,1=stone,2=grass_block,3=dirt,4=cobblestone,5=oak_planks,6=oak_sapling,7=bedrock,"
    "8=water,9=water,10=lava,11=lava,12=sand,13=gravel,14=gold_ore,15=iron_ore,16=coal_ore,"
    "17=oak_log,18=oak_leaves,19=sponge,20=glass,21=lapis_ore,22=lapis_block,23=dispenser,"
    "24=sandstone,25=noteblock,26=white_bed,27=golden_rail,28=detector_rail,29=sticky_piston,"
    "30=web,31=short_grass,32=deadbush,33=piston,34=piston_head,35=white_wool,37=dandelion,"
    "38=poppy,39=brown_mushroom,40=red_mushroom,41=gold_block,42=iron_block,43=double_stone_slab,"
    "44=stone_slab,45=bricks,46=tnt,47=bookshelf,48=mossy_cobblestone,49=obsidian,50=torch,"
    "51=fire,52=spawner,53=oak_stairs,54=chest,55=redstone_wire,56=diamond_ore,57=diamond_block,"
    "58=crafting_table,59=wheat,60=farmland,61=furnace,62=lit_furnace,63=oak_sign,64=oak_door,"
    "65=ladder,66=rail,67=stone_stairs,68=wall_sign,69=lever,70=stone_pressure_plate,71=iron_door,"
    "72=oak_pressure_plate,73=redstone_ore,74=lit_redstone_ore,75=unlit_redstone_torch,"
    "76=redstone_torch,77=stone_button,78=snow_layer,79=ice,80=snow,81=cactus,82=clay,83=reeds,"
    "84=jukebox,85=oak_fence,86=pumpkin,87=netherrack,88=soul_sand,89=glowstone,90=portal,"
    "91=jack_o_lantern,92=cake,93=repeater,94=powered_repeater,95=white_stained_glass,"
    "96=oak_trapdoor,97=monster_egg,98=stone_bricks,99=brown_mushroom_block,100=red_mushroom_block,"
    "101=iron_bars,102=glass_pane,103=melon_block,104=pumpkin_stem,105=melon_stem,106=vine,"
    "107=oak_fence_gate,108=brick_stairs,109=stone_brick_stairs,110=mycelium,111=waterlily,"
    "112=nether_bricks,113=nether_brick_fence,114=nether_brick_stairs,115=nether_wart,"
    "116=enchanting_table,117=brewing_stand,118=cauldron,119=end_portal,120=end_portal_frame,"
    "121=end_stone,122=dragon_egg,123=redstone_lamp,124=lit_redstone_lamp,126=oak_slab,127=cocoa,"
    "128=sandstone_stairs,129=emerald_ore,130=ender_chest,131=tripwire_hook,132=tripwire,"
    "133=emerald_block,134=spruce_stairs,135=birch_stairs,136=jungle_stairs,137=command_block,"
    "138=beacon,139=cobblestone_wall,140=flower_pot,141=carrots,142=potatoes,143=wooden_button,"
    "144=skull,145=anvil,146=trapped_chest,147=light_weighted_pressure_plate,"
    "148=heavy_weighted_pressure_plate,149=comparator,150=powered_comparator,151=daylight_detector,"
    "152=redstone_block,153=quartz_ore,154=hopper,155=quartz_block,156=quartz_stairs,"
    "157=activator_rail,158=dropper,159=white_terracotta,160=white_stained_glass_pane,"
    "161=acacia_leaves,162=acacia_log,163=acacia_stairs,164=dark_oak_stairs,165=slime,"
    "166=iron_trapdoor,167=prismarine,168=sea_lantern,169=hay_block,170=white_carpet,"
    "171=terracotta,172=coal_block,173=packed_ice,174=double_plant,175=standing_banner,"
    "176=wall_banner,177=inverted_daylight_detector,178=red_sandstone,179=red_sandstone_stairs"
)
NUMERIC = {}
for _kv in _NUMERIC_RAW.split(","):
    _p = _kv.split("=")
    if len(_p) == 2:
        NUMERIC[int(_p[0])] = _p[1]

LEGACY_VARIANTS = {
    1: ["stone", "granite", "polished_granite", "diorite", "polished_diorite", "andesite", "polished_andesite"],
    5: ["oak_planks", "spruce_planks", "birch_planks", "jungle_planks", "acacia_planks", "dark_oak_planks"],
    17: ["oak_log", "spruce_log", "birch_log", "jungle_log"],
    18: ["oak_leaves", "spruce_leaves", "birch_leaves", "jungle_leaves"],
    24: ["sandstone", "chiseled_sandstone", "cut_sandstone"],
    44: ["stone_slab", "sandstone_slab", "oak_slab", "cobblestone_slab", "brick_slab",
         "stone_brick_slab", "quartz_slab", "nether_brick_slab"],
    126: ["oak_slab", "spruce_slab", "birch_slab", "jungle_slab", "acacia_slab", "dark_oak_slab"],
    139: ["cobblestone_wall", "mossy_cobblestone_wall", "granite_wall", "diorite_wall", "andesite_wall",
          "sandstone_wall", "brick_wall", "stone_brick_wall", "mossy_stone_brick_wall",
          "nether_brick_wall", "end_brick_wall", "prismarine_wall", "red_sandstone_wall",
          "red_nether_brick_wall"],
    161: ["acacia_leaves", "dark_oak_leaves"],
    162: ["acacia_log", "dark_oak_log"],
    178: ["red_sandstone", "chiseled_red_sandstone", "cut_red_sandstone"],
}
COLOR_BY_ID = {35: "%s_wool", 95: "%s_stained_glass", 159: "%s_terracotta",
               160: "%s_stained_glass_pane", 170: "%s_carpet", 26: "%s_bed"}
COLOR_EN = ["white", "orange", "magenta", "light_blue", "yellow", "lime", "pink", "gray",
            "light_gray", "cyan", "purple", "blue", "brown", "green", "red", "black"]


def legacy_to_block(block_id, aux):
    block_id = int(block_id)
    aux = int(aux)
    tpl = COLOR_BY_ID.get(block_id)
    if tpl:
        return "minecraft:" + tpl.replace("%s", COLOR_EN[aux & 15] or "white"), {}
    variants = LEGACY_VARIANTS.get(block_id)
    if variants:
        return "minecraft:" + (variants[aux & 7] if aux & 7 < len(variants) else variants[0]), {}
    name = NUMERIC.get(block_id)
    if not name:
        return None
    return "minecraft:" + name, {}


def varints(data: bytes):
    out = []
    val = 0
    shift = 0
    for b in data:
        val += (b & 0x7F) * (2 ** shift)
        if b & 0x80:
            shift += 7
        else:
            out.append(val)
            val = 0
            shift = 0
    return out


# ---------------------------------------------------------------- 解析结果


class Model:
    def __init__(self):
        self.blocks = []          # (x, y, z, id, states)
        self.size = [0, 0, 0]
        self.name = ""
        self.unsupported = 0
        self.extra = {}

    def push(self, x, y, z, block_id, states=None):
        block_id = ensure_ns(block_id)
        if not block_id or block_id in ("minecraft:air", "minecraft:"):
            return
        self.blocks.append((int(x), int(y), int(z), block_id, states or {}))


def to_blueprint(model: Model, name=""):
    palette = []
    index = {}
    blocks = []
    bounds = [None] * 6
    for x, y, z, block_id, states in model.blocks:
        key = (block_id, json.dumps(states, sort_keys=True))
        idx = index.get(key)
        if idx is None:
            idx = len(palette)
            index[key] = idx
            palette.append({"id": block_id, "states": states})
        blocks.append([x, y, z, idx])
        if bounds[0] is None:
            bounds = [x, y, z, x, y, z]
        else:
            bounds[0] = min(bounds[0], x)
            bounds[1] = min(bounds[1], y)
            bounds[2] = min(bounds[2], z)
            bounds[3] = max(bounds[3], x)
            bounds[4] = max(bounds[4], y)
            bounds[5] = max(bounds[5], z)
    if blocks:
        size = [bounds[3] - bounds[0] + 1, bounds[4] - bounds[1] + 1, bounds[5] - bounds[2] + 1]
        if bounds[0] or bounds[1] or bounds[2]:
            for b in blocks:
                b[0] -= bounds[0]
                b[1] -= bounds[1]
                b[2] -= bounds[2]
    else:
        size = [0, 0, 0]
    return {
        "format": "DBBuild",
        "version": 1,
        "name": name or model.name or "未命名",
        "created": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "size": size,
        "origin": {"x": 0, "y": 0, "z": 0},
        "palette": palette,
        "blocks": blocks,
        "stats": {"blocks": len(blocks), "palette": len(palette), "unsupported": model.unsupported},
    }


# ---------------------------------------------------------------- 各格式


def parse_sponge(root):
    d = root.get("Schematic") or root
    w, h, l = int(d.get("Width") or 0), int(d.get("Height") or 0), int(d.get("Length") or 0)
    palette_raw = d.get("Palette")
    data = None
    blocks_node = d.get("Blocks")
    if isinstance(blocks_node, dict) and "BlockData" in blocks_node:
        data = blocks_node["BlockData"]
        palette_raw = blocks_node.get("Palette") or palette_raw
    if data is None:
        data = d.get("BlockData")
    if not isinstance(palette_raw, dict) or data is None:
        raise ValueError("不是 Sponge 结构文件（缺 Palette / BlockData）")

    palette = {}
    for key, idx in palette_raw.items():
        palette[int(idx)] = parse_palette_key(key)

    ids = varints(bytes(data))
    model = Model()
    model.size = [w, h, l]
    for i, pi in enumerate(ids):
        entry = palette.get(pi)
        if entry is None:
            model.unsupported += 1
            continue
        x, z, y = i % w, (i // w) % l, i // (w * l)
        model.push(x, y, z, entry[0], entry[1])
    return model


def parse_schematic(root):
    w, h, l = int(root.get("Width") or 0), int(root.get("Height") or 0), int(root.get("Length") or 0)
    raw_blocks = root.get("Blocks")
    if not raw_blocks:
        raise ValueError("不是 .schematic（缺 Blocks）")
    data = bytes(root.get("Data") or b"")
    add = root.get("AddBlocks")
    model = Model()
    model.size = [w, h, l]
    for i, bid in enumerate(bytes(raw_blocks)):
        aux = data[i] if i < len(data) else 0
        if add and i // 2 < len(add):
            nib = bytes(add)[i // 2] if not isinstance(add, list) else add[i // 2]
            aux |= ((nib & 0x0F) if i % 2 == 0 else ((nib >> 4) & 0x0F)) << 8
        blk = legacy_to_block(bid, aux)
        if blk is None:
            model.unsupported += 1
            continue
        x, z, y = i % w, (i // w) % l, i // (w * l)
        model.push(x, y, z, blk[0], blk[1])
    return model


def parse_mcstructure(root):
    size = root.get("size") or []
    st = root.get("structure") or {}
    layers = st.get("block_indices") or []
    layer0 = layers[0] if layers else []
    pal_raw = ((st.get("palette") or {}).get("default") or {}).get("block_palette") or []
    palette = [{"id": ensure_ns(p.get("name")), "states": clean_states(p.get("states"))} for p in pal_raw]
    sx = int(size[0]) if len(size) > 0 else 0
    sy = int(size[1]) if len(size) > 1 else 0
    sz = int(size[2]) if len(size) > 2 else 0
    model = Model()
    model.size = [sx, sy, sz]
    for i, pi in enumerate(layer0):
        if pi is None or pi < 0:
            continue
        if pi >= len(palette):
            model.unsupported += 1
            continue
        p = palette[pi]
        x = i // (sy * sz) if sy * sz else 0
        y = (i // sz) % sy if sz else 0
        z = i % sz if sz else 0
        model.push(x, y, z, p["id"], p["states"])
    return model


def parse_litematic(root):
    regions = root.get("Regions") or {}
    if not regions:
        raise ValueError("litematic 里没有区域")
    model = Model()
    for rname, region in regions.items():
        pos = region.get("Position") or {}
        size = region.get("Size") or {}
        px, py, pz = int(pos.get("x") or 0), int(pos.get("y") or 0), int(pos.get("z") or 0)
        sx, sy, sz = int(size.get("x") or 0), int(size.get("y") or 0), int(size.get("z") or 0)
        if sx < 0:
            px, sx = px + sx + 1, -sx
        if sy < 0:
            py, sy = py + sy + 1, -sy
        if sz < 0:
            pz, sz = pz + sz + 1, -sz
        palette = [{"id": ensure_ns(p.get("Name")), "states": clean_states(p.get("Properties"))}
                   for p in (region.get("BlockStatePalette") or [])]
        longs = region.get("BlockStates") or []
        bits = max(2, int(math.ceil(math.log2(max(2, len(palette))))))
        per_long = 64 // bits
        mask = (1 << bits) - 1
        total = sx * sy * sz
        for i in range(total):
            li = i // per_long
            if li >= len(longs):
                break
            v = (int(longs[li]) >> ((i % per_long) * bits)) & mask
            if v >= len(palette):
                model.unsupported += 1
                continue
            p = palette[v]
            x, z, y = i % sx, (i // sx) % sz, i // (sx * sz)
            model.push(px + x, py + y, pz + z, p["id"], p["states"])
    meta = root.get("Metadata") or {}
    model.name = str(meta.get("Name") or "")
    return model


def parse_json_blueprint(obj):
    if isinstance(obj, dict) and isinstance(obj.get("blocks"), list):
        blocks = obj["blocks"]
        palette = obj.get("palette") or []
        model = Model()
        model.name = str(obj.get("name") or "")
        for b in blocks:
            if isinstance(b, list):
                if len(b) < 4:
                    continue
                if isinstance(b[3], str):
                    model.push(b[0], b[1], b[2], b[3])
                    continue
                if b[3] < len(palette):
                    p = palette[b[3]]
                    if isinstance(p, dict):
                        model.push(b[0], b[1], b[2], p.get("id") or p.get("name"), p.get("states"))
                    else:
                        model.push(b[0], b[1], b[2], p)
                else:
                    model.unsupported += 1
            elif isinstance(b, dict) and b.get("id"):
                model.push(b.get("x", 0), b.get("y", 0), b.get("z", 0), b["id"], b.get("states"))
        size = obj.get("size")
        if isinstance(size, list) and len(size) == 3:
            model.size = [int(v) for v in size]
        return model
    raise ValueError("看不出这是哪种建筑 JSON")


# ---------------------------------------------------------------- 总入口

SUPPORTED = ("schem", "schematic", "mcstructure", "litematic", "json", "nbt")


def parse_bytes(filename, data: bytes):
    """返回 (格式名, Model)。失败抛异常。"""
    ext = ""
    if "." in filename:
        ext = filename.rsplit(".", 1)[-1].lower()
    if data[:2] == b"PK":
        raise ValueError("这是压缩包，先把里面的建筑文件解出来再传")
    head = data[:1]
    if ext in ("json",) or head in (b"{", b"["):
        try:
            obj = json.loads(data.decode("utf-8", "replace"))
        except Exception as exc:
            raise ValueError("JSON 解析失败：%s" % exc)
        model = parse_json_blueprint(obj)
        return "JSON 蓝图", model

    raw = maybe_gunzip(data)
    root = nbt_read(raw, little_endian=(ext == "mcstructure"))
    if "Schematic" in root or ("Width" in root and "Palette" in root):
        return "Sponge .schem", parse_sponge(root)
    if "Blocks" in root and "Width" in root and "Data" in root:
        return ".schematic（旧版）", parse_schematic(root)
    if "structure" in root and "size" in root:
        return "Bedrock .mcstructure", parse_mcstructure(root)
    if "Regions" in root:
        return "Litematica .litematic", parse_litematic(root)
    raise ValueError("认不出这个 NBT 结构")