# 魔典序列理念与阶层校验：按 design-rules.md 的规则逐本检查入场门槛。
# 规则：T2=已有2本；T3=已有4本+理念3；T4=已有6本+理念6；T5=已有8本+理念8；
# 双理念魔典按两系之和；入场判定不计入正在选择的魔典；全场限1本T5；
# 宇宙魔典：六系全>=2 或 至少三系>=6。
# 宇宙帝国：六系分别达1/2/3时豁免普通T3/T4/T5的理念前置。
# 建筑师：供奉前对应系至少3点，自动寻找总加成不超过4点、最多2系的建成计划。
# 理念来源：文化/亚文化（FactionCreation图标数）、社会特性（Traits结构化字段）、
# 巨龙亚型（+1所选系）；普通领袖起源不提供理念（已用既有BD反推校验）。
#
# 用法（在 references/data 下运行，Windows 必须 -X utf8）：
#   python -X utf8 validate_tomes.py --culture 建筑师 --sub 星辰建筑师 \
#       --traits 强大祈唤师,命运幻象·物质 \
#       --tomes 祈唤,护法,道标,燃烧热情,强化,占测,毁灭,混沌引导,星汇
#   python -X utf8 validate_tomes.py --culture 原初 --sub 隧行蜘蛛 --dragon 混沌 \
#       --traits 个人崇拜,部落 --tomes ...
# 名称中英文均可；魔典名可省略"魔典"二字。
import json, os, re, sys, argparse, collections
from itertools import combinations_with_replacement
from unit_pairs import pair_units

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.dirname(os.path.abspath(__file__))

def load(lang, name):
    with open(os.path.join(BASE, lang, name), encoding='utf-8') as f:
        return json.load(f)

AFF_TOKEN = {'empirenature':'自然','empirematter':'物质','empireorder':'秩序','empirechaos':'混沌',
             'empireshadow':'暗影','empirearcana':'星辰','arcana':'星辰','empireastral':'星辰',
             'nature':'自然','matter':'物质','order':'秩序','chaos':'混沌','shadow':'暗影','astral':'星辰'}
ELEMENTS = ['自然','物质','秩序','混沌','暗影','星辰']

def icons_aff(s):
    return collections.Counter(AFF_TOKEN.get(k, k) for k in re.findall(r'<(empire\w+|arcana)></\1>', s or ''))

tomes_en = load('EN','Tomes.json'); tomes_zh = {t['resid']: t for t in load('ZH','Tomes.json')}
tr_en = load('EN','Traits.json'); tr_zh = load('ZH','Traits.json')
fc = load('GEN','FactionCreation.json')
un_en = load('EN','Units.json')
un_zh = {id(u): z for u, z in pair_units(un_en, load('ZH', 'Units.json'))}

def tome_aff(t):
    return collections.Counter(
        {AFF_TOKEN[m.group(2)]: int(m.group(1))
         for m in re.finditer(r'(\d+)\s*<(empire\w+|arcana)></\2>', t.get('affinities') or '')})

# ---- 名称索引 ----
def norm(s):
    return re.sub(r'[\s\-—_·]', '', (s or '').lower().replace('魔典', ''))

tome_idx = {}
for t in tomes_en:
    if (t.get('tier') or 0) == 0: continue
    z = tomes_zh.get(t['resid'], {})
    for n in {t.get('name'), z.get('name')}:
        if n: tome_idx[norm(n)] = t

CUL_ALIASES = {'神奥调谐':'秘术', '神奥':'秘术'}
ARCH_EL = {'星辰':'Astral','暗影':'Shadow','混沌':'Chaos','物质':'Materium','自然':'Nature','秩序':'Order'}

fc_culs = {e['name']: e for e in fc if e.get('type') == 'Culture'}
fc_subs = [e for e in fc if e.get('type') == 'SubCulture']
t0 = [t for t in tomes_en if (t.get('tier') or 0) == 0]

# 文化中文名：文化T0魔典名 > 亚文化T0魔典名前缀 > 单位文化字段
cul_zh = {}
for t in t0:
    tn, zn = t.get('name') or '', (tomes_zh.get(t['resid'], {}).get('name') or '')
    if ' - ' in tn and ' - ' in zn:
        cul_zh.setdefault(tn.split(' - ')[0], zn.split(' - ')[0])
    elif tn in fc_culs and zn:
        cul_zh.setdefault(tn, zn)
for u in un_en:
    if u.get('culture_name'):
        z = un_zh[id(u)]
        if z.get('culture_name'): cul_zh.setdefault(u['culture_name'], z['culture_name'])

def find_culture(name):
    n = CUL_ALIASES.get(name, name)
    for en, e in fc_culs.items():
        if n in (en, cul_zh.get(en)): return e
    return None

def find_sub(name, cul_name):
    n = CUL_ALIASES.get(name, name)
    m = re.fullmatch(r'(星辰|暗影|混沌|物质|自然|秩序)建筑师', n)
    if m: n = f'Architects of {ARCH_EL[m.group(1)]}'
    cands = [s for s in fc_subs if not cul_name or (s.get('requirement') or '') == cul_name]
    for s in cands:
        sname = s.get('name') or ''
        t = next((x for x in t0 if x.get('name') == sname or
                  (x.get('name') or '').startswith((s.get('requirement') or '') + ' - ') and
                  ((x.get('name') or '').endswith(sname.split(' - ')[-1]) or sname.endswith((x.get('name') or '').split(' - ')[-1]))), None)
        zt = tomes_zh.get(t['resid'], {}).get('name') if t else ''
        names = {sname, sname.split(' - ')[-1]}
        if zt: names |= {zt, zt.split(' - ')[-1]}
        if n in names: return s
    return None

def find_trait(name):
    # 自选系特性（如 命运幻象·物质）：基础名 + 系别后缀
    parts = re.split(r'[·:：]', name, maxsplit=1)
    base, suffix = parts[0].strip(), (parts[1].strip() if len(parts) > 1 else '')
    for e, z in zip(tr_en, tr_zh):
        if e.get('type') != 'society': continue
        if base in (e.get('name'), z.get('name')): return e, z, suffix
    near = [z.get('name') or e.get('name') for e, z in zip(tr_en, tr_zh)
            if e.get('type') == 'society' and (base in (e.get('name') or '') or base in (z.get('name') or ''))]
    raise ValueError(f'社会特性未找到：{name}' + (f'，相近：{near}' if near else ''))

def trait_aff(e):
    out = collections.Counter()
    for a in e.get('affinities') or []:
        for m in re.finditer(r'(\d+)\s*<(\w+)></\2>', a.get('name') or ''):
            if m.group(2) in AFF_TOKEN:
                out[AFF_TOKEN[m.group(2)]] += int(m.group(1))
    return out

TIER_REQ = {2: (2, 0), 3: (4, 3), 4: (6, 6), 5: (8, 8)}
DEDICATION_MIN = 3
# 这是构筑的可执行性预算，与单位“理念化身”的上限无关。
MONUMENT_POINTS, MONUMENT_TYPES = 4, 2

def as_list(value):
    if value is None: return []
    if isinstance(value, str): return [x.strip() for x in value.split(',') if x.strip()]
    return list(value)

def format_pool(pool):
    return ' '.join(f'{e}{pool[e]}' for e in ELEMENTS if pool.get(e))

def affinity_gate(tome, pool, empire):
    """Return the applicable rule, or None if affinity is insufficient."""
    tier = tome['tier']
    if tome['cosmos']:
        if min(pool[e] for e in ELEMENTS) >= 2:
            return '宇宙魔典，六系各至少2'
        if sum(pool[e] >= 6 for e in ELEMENTS) >= 3:
            return '宇宙魔典，至少三系各6'
        return None
    need = TIER_REQ.get(tier, (0, 0))[1]
    if not need or sum(pool[e] for e in tome['aff']) >= need:
        return '普通'
    if empire and min(pool[e] for e in ELEMENTS) >= tier - 2:
        return f'宇宙帝国，六系各至少{tier - 2}，免T{tier}理念'
    return None


def parse_monuments(value, size, architect):
    """None means search. Explicit entries are increments before a 1-based book."""
    if value is None or value == 'auto':
        return None if architect else {}
    if value == 'off' or value == []:
        return {}
    if not architect:
        raise ValueError('仅建筑师可指定纪念碑供奉计划')
    if isinstance(value, str):
        entries = []
        for segment in value.split(','):
            parts = [s.strip() for s in segment.split(':')]
            if len(parts) != 3 or not parts[0].isdecimal() or not parts[2].isdecimal():
                raise ValueError('纪念碑格式为 选书序号:理念:新增点数，例如 7:物质:1,9:物质:1')
            entries.append(dict(before=int(parts[0]), affinity=parts[1], points=int(parts[2])))
        value = entries
    if not isinstance(value, list):
        raise ValueError('monuments 应为 auto、off 或建成计划数组')
    plan, totals = {}, collections.Counter()
    for row in value:
        if not isinstance(row, dict) or set(row) != {'before', 'affinity', 'points'}:
            raise ValueError('每项纪念碑增量需且仅需 before、affinity、points')
        i, e, n = row['before'], row['affinity'], row['points']
        if type(i) is not int or not 1 <= i <= size:
            raise ValueError(f'纪念碑 before 必须是1至{size}的选书序号')
        if type(n) is not int or n < 1:
            raise ValueError('纪念碑新增点数 points 必须是正整数')
        e = next((zh for zh, en in ARCH_EL.items() if e in (en, zh)), None)
        if not e:
            raise ValueError('纪念碑供奉系别应为六种理念之一')
        plan.setdefault(i, collections.Counter())[e] += n
        totals[e] += n
    if sum(totals.values()) > MONUMENT_POINTS or len(totals) > MONUMENT_TYPES:
        raise ValueError(f'纪念碑超过整条构筑的规划预算（共{MONUMENT_POINTS}点、{MONUMENT_TYPES}系），并非游戏硬上限')
    return plan


def plan_monuments(seq, initial, empire):
    """Keep competing allocations until later gates resolve the choice.

    All planned bonuses persist. Deferring a point until it is needed cannot
    invalidate its 3-point prerequisite because baseline affinities only grow.
    """
    def delay(schedule):
        return sum(i * sum(delta.values()) for i, delta in schedule.items())

    def retain(dest, key, schedule):
        if key not in dest or delay(schedule) > delay(dest[key]):
            dest[key] = schedule

    base = initial.copy()
    states = {(): {}}  # Sorted tuple of point colors -> just-in-time schedule.
    seen_t5 = False
    for i, tome in enumerate(seq, 1):
        tier = tome['tier']
        if i - 1 < TIER_REQ.get(tier, (0, 0))[0] or (tier == 5 and seen_t5):
            break
        seen_t5 |= tier == 5
        following = {}
        for used, plan in states.items():
            pool = base + collections.Counter(used)
            if affinity_gate(tome, pool, empire):
                retain(following, used, plan)
                continue
            if tier < 4:
                continue
            eligible = [e for e in ELEMENTS if pool[e] >= DEDICATION_MIN
                        and (tome['cosmos'] or e in tome['aff'])]
            for n in range(1, MONUMENT_POINTS - len(used) + 1):
                for extra in combinations_with_replacement(eligible, n):
                    key = tuple(sorted(used + extra))
                    if len(set(key)) > MONUMENT_TYPES:
                        continue
                    delta = collections.Counter(extra)
                    after = pool + delta
                    if not affinity_gate(tome, after, empire):
                        continue
                    # Don't ask the player to provide a bonus earlier than needed.
                    if any(affinity_gate(tome, after - collections.Counter({e: 1}), empire)
                           for e in delta):
                        continue
                    retain(following, key, {**plan, i: delta})
        if not following:
            break
        states = following
        base += tome['aff']
    # Tie-break toward fewer colors and later commitments.
    def score(key):
        return (len(key), len(set(key)), -delay(states[key]), key)
    return states[min(states, key=score)]


def validate_route(culture, tomes, sub='', traits=None, dragon='', ruler_aff=None, monuments=None):
    """校验一条路线并返回结构化结果，供 CLI 与批量分析脚本共用。"""
    pool = collections.Counter()
    src_lines = []
    cul = find_culture(culture)
    if not cul: raise ValueError(f'文化未找到：{culture}（可用：' + '、'.join(sorted(set(cul_zh.values()))) + '）')
    ca = icons_aff(cul.get('affinity')); pool += ca
    src_lines.append(f"文化 {cul_zh.get(cul['name'], cul['name'])}：{dict(ca) or '无'}")
    if sub:
        sub_entry = find_sub(sub, cul['name'])
        if not sub_entry: raise ValueError(f'亚文化未找到：{sub}')
        sa = icons_aff(sub_entry.get('affinity')); pool += sa
        src_lines.append(f"亚文化 {sub_entry.get('name')}：{dict(sa) or '无'}")
    empire = False
    for tn in as_list(traits):
        e, z, suffix = find_trait(tn)
        empire |= e.get('id') == 'empire_of_the_cosmos'
        ta = trait_aff(e)
        tname = z.get('name') or e.get('name')
        if not ta:
            if suffix and suffix in ELEMENTS:
                ta[suffix] += 2
                tname += f'·{suffix}'
            else:
                raise ValueError(f'社会特性 {tname} 无固定理念，请以"特性名·系别"指定（如 命运幻象·物质）')
        pool += ta
        src_lines.append(f"社会特性 {tname}：{dict(ta)}")
    if dragon:
        pool[dragon] += 1
        src_lines.append(f'巨龙亚型：{dragon}1')
    ruler_parts = [f'{el}:{n}' for el, n in ruler_aff.items()] if isinstance(ruler_aff, dict) else as_list(ruler_aff)
    for part in ruler_parts:
        el, n = str(part).split(':')
        pool[el.strip()] += int(n)
        src_lines.append(f'领袖额外：{part}')

    seq = []
    for name in as_list(tomes):
        t = tome_idx.get(norm(name))
        if not t: raise ValueError(f'魔典未找到：{name}')
        zname = tomes_zh.get(t['resid'], {}).get('name') or t.get('name')
        seq.append(dict(name=zname, tier=t.get('tier') or 0, aff=tome_aff(t),
                        cosmos=t.get('name') == 'Tome of the Cosmos'))
    if not seq: raise ValueError('魔典序列不能为空')

    initial_pool = format_pool(pool)
    architect = cul['name'] == 'Architect'
    plan = parse_monuments(monuments, len(seq), architect)
    auto = plan is None
    if auto:
        plan = plan_monuments(seq, pool, empire)
    applied, built = [], collections.Counter()
    needs_monuments = False
    ok_all, n_t5 = True, 0
    steps = []
    for i, t in enumerate(seq):
        zname, tier, aff = t['name'], t['tier'], t['aff']
        errs = []
        step = {'index': i + 1, 'name': zname, 'tier': tier, 'errors': errs}
        added = {}
        for e, n in plan.get(i + 1, {}).items():
            if pool[e] < DEDICATION_MIN:
                errs.append(f'供奉{e}前仅{pool[e]}点，未达{DEDICATION_MIN}，不能用碑补自身前置')
                continue
            added[e] = n
            applied.append(dict(before=i + 1, affinity=e, points=n))
        if added:
            step['monuments_added'] = added
            pool.update(added)
            built.update(added)
        if built:
            step['pool_without_monuments'] = format_pool(pool - built)
            if not affinity_gate(t, pool - built, empire) and affinity_gate(t, pool, empire):
                step['requires_monuments'] = True
                needs_monuments = True
        if not ok_all:
            step['hypothetical'] = True
        need_books, need_aff = TIER_REQ.get(tier, (0, 0))
        if i < need_books:
            errs.append(f'已有{i}本<T{tier}要求{need_books}本（提示：移至第{need_books+1}位或之后即可满足阶层要求）')
        gate = affinity_gate(t, pool, empire)
        if gate is None:
            if t['cosmos']:
                ge2 = sum(pool[e] >= 2 for e in ELEMENTS)
                ge6 = sum(pool[e] >= 6 for e in ELEMENTS)
                errs.append(f'宇宙入场需六系全>=2或三系>=6（当前>=2的有{ge2}系，>=6的有{ge6}系）')
            else:
                have = sum(pool[e] for e in aff)
                errs.append(f'理念不足：{"/".join(aff)}合计{have}<T{tier}要求{need_aff}，还差{need_aff-have}点')
                if empire:
                    missing = '、'.join(f'{e}差{tier-2-pool[e]}' for e in ELEMENTS if pool[e] < tier-2)
                    errs.append(f'宇宙帝国未满足六系各{tier-2}（{missing}）')
            if auto and ok_all:
                if not any(pool[e] >= DEDICATION_MIN for e in aff):
                    errs.append(f'目标系均不足{DEDICATION_MIN}点，不能先造对应碑')
                else:
                    errs.append(f'截至本步，纪念碑{MONUMENT_POINTS}点/{MONUMENT_TYPES}系预算内无可行方案')
        elif gate != '普通':
            step['affinity_rule'] = gate
        if tier == 5:
            n_t5 += 1
            if n_t5 > 1: errs.append('全场只能选1本T5')
        if errs: ok_all = False
        step['pool_before'] = format_pool(pool)
        steps.append(step)
        pool += aff
    result = {'sources': src_lines, 'initial_pool': initial_pool, 'steps': steps,
              'final_pool': format_pool(pool), 'ok': ok_all}
    if architect:
        result.update(monuments=applied, monument_points=dict(built), conditional=needs_monuments and ok_all,
                      monument_mode='auto' if auto else 'fixed' if plan else 'off')
    return result

def format_report(result):
    lines = ['理念来源：' + '；'.join(result['sources']), f'开局理念池：{result["initial_pool"]}', '']
    for step in result['steps']:
        mark = 'FAIL' if step['errors'] else '假设' if step.get('hypothetical') else 'OK '
        line = f'{mark} 第{step["index"]}本 {step["name"]}(T{step["tier"]}) | 入场前理念池：{step["pool_before"]}'
        if step.get('monuments_added'):
            line += ' | 选前计划建成纪念碑 ' + '、'.join(f'{e}+{n}' for e,n in step['monuments_added'].items())
        if step.get('requires_monuments'):
            line += ' | 本书依赖纪念碑'
        if step.get('affinity_rule'):
            line += ' | ' + step['affinity_rule']
        if step['errors']: line += ' | ' + '；'.join(step['errors'])
        lines.append(line)
    if result.get('monument_points'):
        lines.append('纪念碑累计 ' + format_pool(result['monument_points']) +
                     '。仅核理念，需按时建成并保有，请另核城市、奇迹之石与产能。')
    status = '全部通过' if result['ok'] else '存在不通过的魔典，首个失败之后仅作假设推演'
    if result.get('conditional'):
        status = '有条件通过（依赖纪念碑）'
    elif result['ok'] and result.get('monument_points'):
        status = '全部通过（选书本身不依赖计划中的纪念碑）'
    lines += ['', f'最终理念池：{result["final_pool"]}', '校验结果：' + status]
    return '\n'.join(lines)

def main(argv=None):
    ap = argparse.ArgumentParser(description='魔典序列理念/阶层校验')
    ap.add_argument('--culture', required=True)
    ap.add_argument('--sub', default='')
    ap.add_argument('--traits', default='', help='两个社会特性，逗号分隔')
    ap.add_argument('--dragon', default='', help='巨龙领袖亚型理念（如 混沌），普通领袖留空')
    ap.add_argument('--ruler-aff', default='', help='额外的领袖理念，形如 星辰:1（一般不用）')
    ap.add_argument('--monuments', default='auto', help='建筑师默认 auto。off 禁用，或按选前增量填 7:物质:1,9:物质:1')
    ap.add_argument('--json', action='store_true', help='输出逐本判定与纪念碑计划')
    ap.add_argument('--tomes', required=True, help='魔典序列，逗号分隔，可省略"魔典"')
    a = ap.parse_args(argv)
    try:
        result = validate_route(a.culture, a.tomes, a.sub, a.traits, a.dragon, a.ruler_aff, a.monuments)
    except ValueError as e:
        sys.exit(str(e))
    print(json.dumps(result, ensure_ascii=False, indent=2) if a.json else format_report(result))
    return 0 if result['ok'] else 1

if __name__ == '__main__':
    sys.exit(main())
