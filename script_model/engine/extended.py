"""六卡的额外成功/失败路径，含真实活动链上下文与 goto 取消重选。"""
from .scenarios import add, cases


def cases_extra():
    base = cases()
    dice = {**base[1], "name": "sixth_sense_draw", "seed": 1}
    ritual = {**base[4], "name": "absolute_ritual_cancel_retry",
              "cards": [add(3629090, 2), add(30113682, 16)],
              "responses": [[1, 0], -1, [1, 0], [1, 0], [0, 4, 0], 1]}
    mitsurugi = {**base[5], "name": "mitsurugi_related_chain", "responses": [5, -1, -1],
                 "chain": """
local te=Effect.CreateEffect(SM.subject)
te:SetType(EFFECT_TYPE_IGNITION)
te:SetRange(LOCATION_GRAVE)
te:SetTarget(c49721684.tdtg)
te:SetOperation(function(e,tp,eg,ep,ev,re,r,rp)
  SM.log('scenario.begin','mitsurugi_related_chain')
  c49721684.tdop(e,tp,eg,ep,ev,re,r,rp)
  SM.state('after')
  SM.log('scenario.done','mitsurugi_related_chain')
  Duel.Win(0,0)
end)
SM.subject:RegisterEffect(te)
"""}
    thomas = {**base[3], "name": "thomas_destroy_grant", "location": 4,
              "cards": [add(41546, 512, 0), add(20715411, 1)],
              "responses": [5, [1, 0], -1, -1, [1, 0], [0, 4, 1]],
              "chain": """
local te=SM.find('operation',c41546.desop)
te:SetOperation(function(e,tp,eg,ep,ev,re,r,rp)
  SM.log('scenario.begin','thomas_destroy_grant')
  c41546.desop(e,tp,eg,ep,ev,re,r,rp)
  SM.state('after')
  SM.log('scenario.done','thomas_destroy_grant')
  Duel.Win(0,0)
end)
"""}
    unrelated = {**mitsurugi, "name": "mitsurugi_unrelated_chain"}
    unrelated["chain"] = mitsurugi["chain"].replace(
        "te:SetTarget(c49721684.tdtg)",
        "te:SetTarget(function(e,tp,eg,ep,ev,re,r,rp,chk) if chk==0 then return true end "
        "Duel.SendtoHand(SM.subject,nil,REASON_EFFECT) end)").replace(
        "mitsurugi_related_chain", "mitsurugi_unrelated_chain")
    return [dice, ritual, mitsurugi, unrelated, thomas]
