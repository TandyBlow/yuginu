"""同版差分场面：每例明确 setup、调用和响应，原 Lua/V2 共用。"""


def add(code, location, sequence=0, player=0, position=1):
    return f"Debug.AddCard({code},{player},{player},{location},{sequence},{position})"


def scenario(name, cid, location, body, cards=(), responses=(), seed=7):
    return {"name": name, "card_id": cid, "location": location,
            "body": body, "cards": list(cards), "responses": list(responses), "seed": seed}


def cases():
    return [
        scenario("recover_both_players", 2139640, 2, """
local e=SM.find('operation',c2139640.operation)
SM.log('check.cost',c2139640.cost(e,0,nil,0,0,nil,0,0,0))
SM.log('check.target',c2139640.target(e,0,nil,0,0,nil,0,0,0))
c2139640.operation(e,0,nil,0,0,nil,0,0)
"""),
        scenario("sixth_sense", 3280747, 8, """
local e=SM.find('operation',c3280747.activate)
SM.log('check.target',c3280747.target(e,0,nil,0,0,nil,0,0,0))
c3280747.activate(e,0,nil,0,0,nil,0,0)
""", cards=[add(89631139, 1, i) for i in range(10)], responses=[0, 0]),
        scenario("dna_label_cross_handler", 74701381, 8, """
local e=SM.find('target',c74701381.target)
c74701381.target(e,0,nil,0,0,nil,0,0,1)
SM.log('check.label_value',c74701381.value(e:GetLabelObject(),SM.subject))
""", cards=[add(89631139, 4)], responses=[1]),
        scenario("thomas_target_and_return", 41546, 8, """
local e=SM.find('operation',c41546.thop)
SM.log('check.target',c41546.thtg(e,0,nil,0,0,nil,0,0,0))
c41546.thop(e,0,nil,0,0,nil,0,0)
""", cards=[add(41546, 64, 0, position=1)], responses=[[1, 0]]),
        scenario("absolute_ritual_empty_target", 11398951, 8, """
local e=SM.find('operation',c11398951.activate)
SM.log('check.target',c11398951.target(e,0,nil,0,0,nil,0,0,0))
c11398951.activate(e,0,nil,0,0,nil,0,0)
"""),
        scenario("mitsurugi_filter_and_empty_release", 49721684, 16, """
local e=SM.find('operation',c49721684.tdop)
SM.log('check.target',c49721684.tdtg(e,0,nil,0,0,nil,0,0,0))
SM.log('check.necrovalley',aux.NecroValleyFilter()(SM.subject))
SM.log('check.release_condition',c49721684.tdcon(e,0,Group.CreateGroup(),0,0,nil,0,0))
"""),
    ]
