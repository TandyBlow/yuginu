"""Bounded experiments on the hash-pinned DLL with original frozen Lua only."""
import json
import pathlib
import zipfile
from ..common import sha, write_json
from script_model.engine.run import run
from script_model.engine.scenarios import scenario, add

DLL_SHA = '8d101622f13e1e7117eb74bcba122630a37594c0741d28c8045a014adcf6ee29'


class FrozenCorpus:
    def __init__(self, base, out):
        self.dll = out / 'inputs/ocgcore.dll'
        self.cdb = base / 'inputs/cards.cdb'
        self.zip = zipfile.ZipFile(base / 'inputs/script.zip')
        assert sha(self.dll) == DLL_SHA

    def load(self, path, mode='lua'):
        assert mode == 'lua'
        return self.zip.read(path)

    def close(self):
        self.zip.close()


def cases():
    lab = scenario('labrynth_external_card_operation', 5380979, 8, '''
local e=SM.find('operation',c5380979.activate)
SM.log('marker.before',Duel.IsPlayerAffectedByEffect(0,33407125)~=nil)
c5380979.activate(e,0,nil,0,0,nil,0,0)
SM.log('marker.after',Duel.IsPlayerAffectedByEffect(0,33407125)~=nil)
''', cards=[add(33407125, 8, 5)] + [add(89631139, 4, i) for i in range(5)],
                   responses=[1, [1, 1]])
    nofield = {**lab, 'name': 'labrynth_no_marker', 'cards': lab['cards'][1:], 'responses': []}
    decline = {**lab, 'name': 'labrynth_decline', 'responses': [0]}
    probe = scenario('native_api_inventory', 1340142, 4, '''
for _,key in ipairs({'SpecialSummonRule','SynchroSummon','NegateSummon','Summon','LinkSummon'}) do
 SM.log('api',key,type(Duel[key]))
end
''')
    summon = scenario('negate_special_summon_original', 1340142, 4, '''
SM.subject:EnableCounterPermit(0x6a)
SM.subject:AddCounter(0x6a,3)
local victim=Duel.GetFieldGroup(1,LOCATION_HAND,0):GetFirst()
local e=SM.find('operation',c1340142.disop)
local ge=Effect.GlobalEffect()
ge:SetType(EFFECT_TYPE_FIELD+EFFECT_TYPE_CONTINUOUS)
ge:SetCode(EVENT_SPSUMMON)
ge:SetOperation(function(ce,tp,eg,ep,ev,re,r,rp)
 SM.log('summon.window',eg:GetCount(),ep)
 SM.log('summon.eligible',c1340142.discon(e,0,eg,ep,ev,re,r,rp),
   c1340142.distg(e,0,eg,ep,ev,re,r,rp,0),SM.subject:GetCounter(0x6a))
 c1340142.disop(e,0,eg,ep,ev,re,r,rp)
 SM.log('summon.counters_after',SM.subject:GetCounter(0x6a))
end)
Duel.RegisterEffect(ge,0)
Duel.SpecialSummonRule(1,victim,0)
SM.log('summon.result',victim:GetLocation(),victim:GetReason(),victim:IsReason(REASON_DESTROY))
''', cards=[add(70095154, 2, player=1)], responses=[[1,4,0],1,[3,0]]+[-1]*4)
    mutation = {**summon, 'name': 'negate_special_summon_explicit_destroy_control'}
    return [lab, nofield, decline, probe, summon, mutation]


def execute(base, out):
    corpus = FrozenCorpus(base, out)
    results = []
    try:
        for case in cases():
            overrides = None
            if case['name'].endswith('explicit_destroy_control'):
                path = 'script/c1340142.lua'
                raw = corpus.zip.read(path)
                assert raw.count(b'Duel.NegateSummon(eg)') == 1
                overrides = {path: raw.replace(b'Duel.NegateSummon(eg)',
                    b'Duel.NegateSummon(eg)\n Duel.Destroy(eg,REASON_EFFECT)')}
            result = run(corpus, case, 'lua', overrides=overrides)
            results.append({'case': case, 'result': result,
                            'proof_scope': 'controlled_original_operation_not_universal_rule_equivalence'})
            print(case['name'], 'errors', result['errors'], flush=True)
    finally:
        corpus.close()
    write_json(out / 'native-results.json', results)
    return results
