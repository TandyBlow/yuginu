"""Yuginu 斩机圆武单卡实验，Python 3.10+，无第三方依赖。
python yuginu_circular.py
python yuginu_circular.py --no-normal --targets hms
模型边界：我方先攻主要阶段，无干扰。每个卡名一份，其他牌不参与。
连接怪兽均进入额外怪兽区，不使用连接箭头。达朗贝尔用两个素材进入主区。
抽牌留到停止展开时，抽到的卡不再使用。未实现完整连锁、禁限表和伤害步骤。
官方卡文索引 https://www.db.yugioh-card.com/yugiohdb/card_search.action?ope=2&cid=
C 17430, S 14744, D 15262, T 14755, A 14800, M 15034, H 14962, K 14904, L 14752
超量素材离场规则见日文 FAQ 11013。该模型独立于 MDPro3 与项目 Lua 转换器。
"""
from dataclasses import dataclass, replace
from itertools import combinations
from collections import deque
import argparse

N = dict(C='圆武', S='西格马', D='直径', T='超阶乘', A='达朗贝尔',
         M='飞溅闪屏法师', H='炽魂', K='连环古里波', L='拉普拉斯')
IDS = ''.join(N)
# d 主卡组 h 手牌 f 主区 e 额外怪兽区 x 额外卡组 g 墓地
# b 除外 u 超量素材 t 盖放 - 本实验移除
@dataclass(frozen=True)
class State:
    zones: str = 'hdddxxxxx'
    used: frozenset = frozenset()
    normal: bool = True
    vanish: bool = False  # 西格马自身效果产生的离场标记
    muted: frozenset = frozenset()  # 当前在场期间不能使用主动效果
    def at(self, c):
        return self.zones[IDS.index(c)]
    def group(self, region):
        return ''.join(c for c in IDS if self.at(c) in region)
    def move(self, **updates):
        zones = dict(zip(IDS,self.zones))
        muted = self.muted.difference(updates)
        vanish = self.vanish
        if 'S' in updates and vanish:
            if updates['S']=='g':
                updates['S']='b'
            vanish = False
        if 'A' in updates and self.at('A')=='f':
            for c in self.group('u'):
                zones[c]='g'
        zones.update(updates)
        return replace(self,zones=''.join(zones.values()),muted=muted,vanish=vanish)
    def mark(self, key):
        return replace(self,used=self.used|{key})
    def check(self):
        assert len(self.zones)==len(IDS) and len(self.group('e'))<=1
        assert len(self.group('f'))<=5 and self.muted<=set(self.group('f'))
        assert not self.vanish or self.at('S')=='f'
        assert not self.group('u') or (self.at('A')=='f' and len(self.group('u'))==2)
        assert all(self.at(c)!='e' for c in 'CSDTA')
        assert all(self.at(c)!='f' for c in 'MHKL')
        return self

def start(normal=True, omit=''):
    return State(normal=normal).move(**{c:'-' for c in omit}).check()

def trigger(s,label):
    # 无干扰时，把紧随召唤的圆武选发窗口并入本次状态转移。
    if s.at('C')=='f' and 'C' not in s.muted and 'c2' not in s.used and s.at('T')=='d':
        yield label+'，圆武检索超阶乘',s.move(T='h').mark('c2')
    yield label,s

def moves(s):
    at=s.at
    if at('C')=='h' and 'c1' not in s.used:
        for c in 'SD':
            if at(c)=='d':
                yield '圆武送墓'+N[c]+'，自身特召',s.move(C='f',**{c:'g'}).mark('c1')
    if at('S') in 'gh' and not s.group('e') and 's' not in s.used:
        yield from trigger(replace(s.move(S='f').mark('s'),vanish=True),'西格马自跳')
    if s.normal:
        for c in 'DCS':
            if at(c)!='h':continue
            p=replace(s.move(**{c:'f'}),normal=False)
            if c=='D':
                for t in 'CS':
                    if p.at(t)=='g':
                        r=replace(p.move(**{t:'f'}),muted=p.muted|{t}).mark('d')
                        yield from trigger(r,'通召直径，复活'+N[t])
            if c!='C':
                yield from trigger(p,'通召'+N[c])
            else:
                yield '通召圆武',p
    if at('T')=='h':
        yield '盖放超阶乘',s.move(T='t')
    field=s.group('fe')
    lv=[c for c in 'CSD' if c in field]
    if at('A')=='x':
        for a,b in combinations(lv,2):
            label=N[a]+'＋'+N[b]+'叠放达朗贝尔'
            p=s.move(A='f',**{a:'u',b:'u'})
            for t in 'DSTC':
                if p.at(t)=='d':
                    r=p.move(**{a:'g',b:'g',t:'h'}).mark('a1')
                    yield from trigger(r,label+'，取除两素材检索'+N[t])
            yield from trigger(p,label)
    if at('A')=='f' and 'a2' not in s.used and 'A' not in s.muted:
        for cost in field:
            for t in 'DSC':
                if at(t) in 'gh':
                    p=s.move(**{cost:'g'}).move(**{t:'f'}).mark('a2')
                    yield from trigger(p,'达朗贝尔解放'+N[cost]+'，特召'+N[t])
    if not s.group('e'):
        if at('K')=='x':
            for t in lv:
                yield N[t]+'连接召唤连环古里波',s.move(K='e',**{t:'g'})
        if at('M')=='x':
            for a,b in combinations(field,2):
                yield N[a]+'＋'+N[b]+'连接召唤飞溅闪屏法师',s.move(M='e',**{a:'g',b:'g'})
    if at('M')=='e':
        if 'm' not in s.used:
            for c in 'ACSD':
                if at(c)=='g':
                    p=replace(s.move(**{c:'f'}).mark('m'),muted=s.muted|{c})
                    yield from trigger(p,'法师守备复活'+N[c]+'，效果无效')
        # 法师为水，C/S/D 为光，A 为地。所有被列入的怪兽均为电子界族。
        if at('H')=='x':
            for c in s.group('f'):
                yield '法师＋'+N[c]+'连接召唤炽魂',s.move(M='g',H='e',**{c:'g'})

def reach(init):
    # 等步长的宏动作。状态去重保留一条短路径，不声称列全时序排列。
    queue=deque([init]); parents={init:None}
    while queue:
        s=queue.popleft()
        for label,r in moves(s):
            r.check()
            if r not in parents:
                parents[r]=(s,label)
                queue.append(r)
    return parents

def path(parents,s):
    result=[]
    while parents[s]:
        prev,label=parents[s]
        result.append((label,s))
        s=prev
    return result[::-1]

def ready(s):
    return s.at('T')=='t' and s.at('L')=='x' and all(s.at(c)=='g' for c in 'CSD') and len(s.group('f'))<=2

def goals(s):
    if not ready(s):return set()
    g={'trap'}
    if s.at('K')=='e' and s.normal:g.add('keep')
    if s.at('K')=='e' and s.at('A')=='f':g.add('guard')
    if s.at('H')=='e':
        g.add('draw')
        if s.at('A')=='f':g.add('extra')
    return g

def next_turn(s,targets='hms'):
    # 给定无应对、三个墓地目标全部仍在，选择所有存在的种类。
    if not ready(s):raise ValueError('未满足三素材超阶乘')
    legal=set(targets)&set('hms')
    return dict(materials='CSD', negate_available=True, sent=len(legal),
                remaining=3-len(legal), grave=''.join('CSD'[:len(legal)]))

def front(s):
    return (len(s.group('h')) + int(s.at('H')=='e'),len(s.group('fe')),
            int(s.normal),int(s.at('K')=='e'),int(ready(s)))
def frontier(parents):
    options={front(s) for s in parents if ready(s)}
    return sorted(t for t in options if not any(u!=t and all(x>=y for x,y in zip(u,t)) for u in options))

def self_test():
    p=reach(start())
    allg=lambda ps:set().union(*(goals(s) for s in ps))
    assert allg(p)=={'keep','guard','draw','extra','trap'}
    assert allg(reach(start(False)))=={'trap'}
    for c in 'CSDTAL':assert not allg(reach(start(omit=c)))
    assert 'extra' not in allg(reach(start(omit='M')))
    assert 'keep' not in allg(reach(start(omit='K')))
    s=next(r for r in p if r.vanish and r.at('C')=='f')
    assert any(r.at('S')=='b' and r.at('M')=='e' for _,r in moves(s))
    assert any(r.at('S')=='g' and r.at('A')=='f' for _,r in moves(s))
    z=next(r for r in p if 'extra' in goals(r) and 'A' in r.muted)
    assert 'A' in z.muted
    assert not any(label.startswith('达朗贝尔解放') for label,_ in moves(z))
    for i in range(4):
        x=next_turn(z,'hms'[:i])
        assert x['sent']==i and x['remaining']==3-i
    assert all(r.at('T')=='d' or r.used.intersection({'c2','a1'}) for r in p)
    assert not allg(reach(start(False,'K')))
    assert len(frontier(p))==3
    for r in p:
        if r.at('C')=='f' and 'c2' not in r.used and r.at('T')=='d':
            assert not any(x.at('T')=='h' and 'c2' in x.used and x.group('fe')==r.group('fe') for _,x in moves(r))

    return p

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--no-normal',action='store_true')
    parser.add_argument('--omit',default='',help='移除的代码，例如 M 或 K')
    parser.add_argument('--targets',default='hms',help='h 对方手牌 m 怪兽 s 魔陷')
    args=parser.parse_args()
    if set(args.omit)-set(IDS) or set(args.targets)-set('hms'):parser.error('未知代码')
    ps=self_test()
    print('回归通过 |',N)
    if args.no_normal or args.omit:ps=reach(start(not args.no_normal,args.omit))
    print('可达状态',len(ps),'| 三素材超阶乘准备完成',sum(map(ready,ps)))
    print('非支配结果（手牌含结尾抽一、怪兽数、余通召、连环古里波、超阶乘）',frontier(ps))
    for goal in ['keep','guard','draw','extra']:
        end=next((s for s in ps if goal in goals(s)),None)
        print('\n',goal)
        if end is None: print('限定模型内不可达'); continue
        for i,(label,s) in enumerate(path(ps,end),1):
            print(i,label,'| 手牌',s.group('h'),'场',s.group('fe'),'墓地',s.group('g'),'盖放',s.group('t'))
        if end.at('H')=='e':print('停止展开，炽魂支付1000 LP 抽一，剩余7000 LP')
        print('本回合净手场差',sum(front(end)[:2])+1-1)
        print('对方回合，超阶乘复活三体叠放拉普拉斯',next_turn(end,args.targets))
    print('\n单独移除组件，每行重新从标准起点搜索，未叠加命令行约束')
    for omit in ['', 'M','H','K','A','D','S','T','L']:
        p=reach(start(True,omit))
        print(N.get(omit,'不移除'),len(p),'个状态，满足目标',sum(map(ready,p)), '项',frontier(p))
