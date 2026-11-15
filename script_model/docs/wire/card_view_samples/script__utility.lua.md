# script/utility.lua

> 本件由冻结输入生成：原文＝`script.zip`（SHA `daeb8479…`）、结构＝`v2.sqlite3`、义务＝冻结总账。行尾 `-- L<n>` 是源行号。

| 维度 | 值 |
|---|---|
| 源 SHA | `923b4aab1add3b310bf680481026f9e04cc8ac68e35f4dc859b3971ca4e193c6` |
| V2 状态 | `complete`（format 2.0） |
| 函数数 | 207 |
| 效果数 | 0 |
| 义务位点 | 4448 |

## 1. 原文（冻结 zip，逐行号）

```lua
   1 Auxiliary={}
   2 aux=Auxiliary
   3 POS_FACEUP_DEFENCE=POS_FACEUP_DEFENSE
   4 POS_FACEDOWN_DEFENCE=POS_FACEDOWN_DEFENSE
   5 RACE_CYBERS=RACE_CYBERSE
   6 NULL_VALUE=-10
   7 
   8 function GetID()
   9 	local offset=self_code<100000000 and 1 or 100
  10 	return self_table,self_code,offset
  11 end
  12 
  13 --the lua version of the bit32 lib, which is deprecated in lua 5.3
  14 bit={}
  15 function bit.band(a,b)
  16 	return a&b
  17 end
  18 function bit.bor(a,b)
  19 	return a|b
  20 end
  21 function bit.bxor(a,b)
  22 	return a~b
  23 end
  24 function bit.lshift(a,b)
  25 	return a<<b
  26 end
  27 function bit.rshift(a,b)
  28 	return a>>b
  29 end
  30 function bit.bnot(a)
  31 	return ~a
  32 end
  33 local function fieldargs(f,width)
  34 	local w=width or 1
  35 	assert(f>=0,"field cannot be negative")
  36 	assert(w>0,"width must be positive")
  37 	assert(f+w<=32,"trying to access non-existent bits")
  38 	return f,~(-1<<w)
  39 end
  40 function bit.extract(r,field,width)
  41 	width=width or 1
  42 	local f,m=fieldargs(field,width)
  43 	return (r>>f)&m
  44 end
  45 function bit.replace(r,v,field,width)
  46 	width=width or 1
  47 	local f,m=fieldargs(field,width)
  48 	return (r&~(m<<f))|((v&m)<< f)
  49 end
  50 
  51 ---Subgroup check function
  52 ---@param sg Group
  53 ---@param c Card|nil
  54 ---@param g Group
  55 ---@return boolean
  56 Auxiliary.GCheckAdditional=function(sg,c,g) return true end
  57 
  58 --the table of xyz number
  59 Auxiliary.xyz_number={}
  60 function Auxiliary.GetXyzNumber(v)
  61 	local id
  62 	if Auxiliary.GetValueType(v)=="Card" then id=v:GetCode() end
  63 	if Auxiliary.GetValueType(v)=="number" then id=v end
  64 	return Auxiliary.xyz_number[id]
  65 end
  66 
  67 --iterator for getting playerid of current turn player and the other player
  68 function Auxiliary.TurnPlayers()
  69 	local i=0
  70 	return	function()
  71 				i=i+1
  72 				if i==1 then return Duel.GetTurnPlayer() end
  73 				if i==2 then return 1-Duel.GetTurnPlayer() end
  74 			end
  75 end
  76 
  77 Auxiliary.idx_table=table.pack(1,2,3,4,5,6,7,8)
  78 
  79 function Auxiliary.Stringid(code,id)
  80 	return code*16+id
  81 end
  82 function Auxiliary.Next(g)
  83 	local first=true
  84 	return	function()
  85 				if first then first=false return g:GetFirst()
  86 				else return g:GetNext() end
  87 			end
  88 end
  89 function Auxiliary.NULL()
  90 end
  91 function Auxiliary.TRUE()
  92 	return true
  93 end
  94 function Auxiliary.FALSE()
  95 	return false
  96 end
  97 function Auxiliary.AND(...)
  98 	local function_list={...}
  99 	return	function(...)
 100 				local res=false
 101 				for i,f in ipairs(function_list) do
 102 					res=f(...)
 103 					if not res then return res end
 104 				end
 105 				return res
 106 			end
 107 end
 108 function Auxiliary.OR(...)
 109 	local function_list={...}
 110 	return	function(...)
 111 				local res=false
 112 				for i,f in ipairs(function_list) do
 113 					res=f(...)
 114 					if res then return res end
 115 				end
 116 				return res
 117 			end
 118 end
 119 function Auxiliary.NOT(f)
 120 	return	function(...)
 121 				return not f(...)
 122 			end
 123 end
 124 function Auxiliary.BeginPuzzle(effect)
 125 	local e1=Effect.GlobalEffect()
 126 	e1:SetType(EFFECT_TYPE_FIELD+EFFECT_TYPE_CONTINUOUS)
 127 	e1:SetCode(EVENT_TURN_END)
 128 	e1:SetCountLimit(1)
 129 	e1:SetOperation(Auxiliary.PuzzleOp)
 130 	Duel.RegisterEffect(e1,0)
 131 	local e2=Effect.GlobalEffect()
 132 	e2:SetType(EFFECT_TYPE_FIELD)
 133 	e2:SetProperty(EFFECT_FLAG_PLAYER_TARGET)
 134 	e2:SetCode(EFFECT_SKIP_DP)
 135 	e2:SetTargetRange(1,0)
 136 	Duel.RegisterEffect(e2,0)
 137 	local e3=Effect.GlobalEffect()
 138 	e3:SetType(EFFECT_TYPE_FIELD)
 139 	e3:SetProperty(EFFECT_FLAG_PLAYER_TARGET)
 140 	e3:SetCode(EFFECT_SKIP_SP)
 141 	e3:SetTargetRange(1,0)
 142 	Duel.RegisterEffect(e3,0)
 143 end
 144 function Auxiliary.PuzzleOp(e,tp)
 145 	Duel.SetLP(0,0)
 146 end
 147 ---Duel.SelectOption with option condition
 148 ---Return value starts from 1, different from Duel.SelectOption
 149 ---@param tp integer
 150 ---@param ... table {condition, option[, value]}
 151 ---@return integer
 152 function Auxiliary.SelectFromOptions(tp,...)
 153 	local options={...}
 154 	local ops={}
 155 	local opvals={}
 156 	for i=1,#options do
 157 		if options[i][1] then
 158 			table.insert(ops,options[i][2])
 159 			table.insert(opvals,options[i][3] or i)
 160 		end
 161 	end
 162 	if #ops==0 then return nil end
 163 	local select=Duel.SelectOption(tp,table.unpack(ops))
 164 	return opvals[select+1]
 165 end
 166 --register effect of return to hand for Spirit monsters
 167 function Auxiliary.EnableSpiritReturn(c,event1,...)
 168 	local e1=Effect.CreateEffect(c)
 169 	e1:SetType(EFFECT_TYPE_SINGLE+EFFECT_TYPE_CONTINUOUS)
 170 	e1:SetCode(event1)
 171 	e1:SetProperty(EFFECT_FLAG_CANNOT_DISABLE)
 172 	e1:SetOperation(Auxiliary.SpiritReturnReg)
 173 	c:RegisterEffect(e1)
 174 	for i,event in ipairs{...} do
 175 		local e2=e1:Clone()
 176 		e2:SetCode(event)
 177 		c:RegisterEffect(e2)
 178 	end
 179 end
 180 function Auxiliary.SpiritReturnReg(e,tp,eg,ep,ev,re,r,rp)
 181 	local c=e:GetHandler()
 182 	local e1=Effect.CreateEffect(c)
 183 	e1:SetType(EFFECT_TYPE_FIELD+EFFECT_TYPE_TRIGGER_F)
 184 	e1:SetDescription(1104)
 185 	e1:SetCategory(CATEGORY_TOHAND)
 186 	e1:SetCode(EVENT_PHASE+PHASE_END)
 187 	e1:SetRange(LOCATION_MZONE)
 188 	e1:SetCountLimit(1)
 189 	e1:SetReset(RESET_EVENT+0xd7e0000+RESET_PHASE+PHASE_END)
 190 	e1:SetCondition(Auxiliary.SpiritReturnConditionForced)
 191 	e1:SetTarget(Auxiliary.SpiritReturnTargetForced)
 192 	e1:SetOperation(Auxiliary.SpiritReturnOperation)
 193 	c:RegisterEffect(e1)
 194 	local e2=e1:Clone()
 195 	e2:SetType(EFFECT_TYPE_FIELD+EFFECT_TYPE_TRIGGER_O)
 196 	e2:SetCondition(Auxiliary.SpiritReturnConditionOptional)
 197 	e2:SetTarget(Auxiliary.SpiritReturnTargetOptional)
 198 	c:RegisterEffect(e2)
 199 end
 200 function Auxiliary.SpiritReturnConditionForced(e,tp,eg,ep,ev,re,r,rp)
 201 	local c=e:GetHandler()
 202 	return not c:IsHasEffect(EFFECT_SPIRIT_DONOT_RETURN) and not c:IsHasEffect(EFFECT_SPIRIT_MAYNOT_RETURN)
 203 end
 204 function Auxiliary.SpiritReturnTargetForced(e,tp,eg,ep,ev,re,r,rp,chk)
 205 	if chk==0 then return true end
 206 	Duel.SetOperationInfo(0,CATEGORY_TOHAND,e:GetHandler(),1,0,0)
 207 end
 208 function Auxiliary.SpiritReturnConditionOptional(e,tp,eg,ep,ev,re,r,rp)
 209 	local c=e:GetHandler()
 210 	return not c:IsHasEffect(EFFECT_SPIRIT_DONOT_RETURN) and c:IsHasEffect(EFFECT_SPIRIT_MAYNOT_RETURN)
 211 end
 212 function Auxiliary.SpiritReturnTargetOptional(e,tp,eg,ep,ev,re,r,rp,chk)
 213 	if chk==0 then return e:GetHandler():IsAbleToHand() end
 214 	Duel.SetOperationInfo(0,CATEGORY_TOHAND,e:GetHandler(),1,0,0)
 215 end
 216 function Auxiliary.SpiritReturnOperation(e,tp,eg,ep,ev,re,r,rp)
 217 	local c=e:GetHandler()
 218 	if c:IsRelateToEffect(e) then
 219 		Duel.SendtoHand(c,nil,REASON_EFFECT)
 220 	end
 221 end
 222 function Auxiliary.EnableNeosReturn(c,operation,set_category)
 223 	--return
 224 	local e1=Effect.CreateEffect(c)
 225 	e1:SetDescription(1193)
 226 	e1:SetCategory(CATEGORY_TODECK)
 227 	e1:SetType(EFFECT_TYPE_FIELD+EFFECT_TYPE_TRIGGER_F)
 228 	e1:SetCode(EVENT_PHASE+PHASE_END)
 229 	e1:SetRange(LOCATION_MZONE)
 230 	e1:SetCountLimit(1)
 231 	e1:SetCondition(Auxiliary.NeosReturnConditionForced)
 232 	e1:SetTarget(Auxiliary.NeosReturnTargetForced(set_category))
 233 	e1:SetOperation(operation)
 234 	c:RegisterEffect(e1)
 235 	local e2=e1:Clone()
 236 	e2:SetType(EFFECT_TYPE_FIELD+EFFECT_TYPE_TRIGGER_O)
 237 	e2:SetCondition(Auxiliary.NeosReturnConditionOptional)
 238 	e2:SetTarget(Auxiliary.NeosReturnTargetOptional(set_category))
 239 	c:RegisterEffect(e2)
 240 	return e1,e2
 241 end
 242 function Auxiliary.NeosReturnConditionForced(e,tp,eg,ep,ev,re,r,rp)
 243 	return not e:GetHandler():IsHasEffect(42015635)
 244 end
 245 function Auxiliary.NeosReturnTargetForced(set_category)
 246 	return	function(e,tp,eg,ep,ev,re,r,rp,chk)
 247 				if chk==0 then return true end
 248 				Duel.SetOperationInfo(0,CATEGORY_TODECK,e:GetHandler(),1,0,0)
 249 				if set_category then set_category(e,tp,eg,ep,ev,re,r,rp) end
 250 			end
 251 end
 252 function Auxiliary.NeosReturnConditionOptional(e,tp,eg,ep,ev,re,r,rp)
 253 	return e:GetHandler():IsHasEffect(42015635)
 254 end
 255 function Auxiliary.NeosReturnTargetOptional(set_category)
 256 	return	function(e,tp,eg,ep,ev,re,r,rp,chk)
 257 				if chk==0 then return e:GetHandler():IsAbleToExtra() end
 258 				Duel.SetOperationInfo(0,CATEGORY_TODECK,e:GetHandler(),1,0,0)
 259 				if set_category then set_category(e,tp,eg,ep,ev,re,r,rp) end
 260 			end
 261 end
 262 ---add "Toss a coin and get the following effects" effect to Arcana Force monsters
 263 ---@param c Card
 264 ---@param event1 integer
 265 ---@param ... integer
 266 function Auxiliary.EnableArcanaCoin(c,event1,...)
 267 	local e1=Effect.CreateEffect(c)
 268 	e1:SetDescription(1623)
 269 	e1:SetCategory(CATEGORY_COIN)
 270 	e1:SetType(EFFECT_TYPE_SINGLE+EFFECT_TYPE_TRIGGER_F)
 271 	e1:SetCode(event1)
 272 	e1:SetTarget(Auxiliary.ArcanaCoinTarget)
 273 	e1:SetOperation(Auxiliary.ArcanaCoinOperation)
 274 	c:RegisterEffect(e1)
 275 	for _,event in ipairs{...} do
 276 		local e2=e1:Clone()
 277 		e2:SetCode(event)
 278 		c:RegisterEffect(e2)
 279 	end
 280 end
 281 function Auxiliary.ArcanaCoinTarget(e,tp,eg,ep,ev,re,r,rp,chk)
 282 	if chk==0 then return true end
 283 	Duel.SetOperationInfo(0,CATEGORY_COIN,nil,0,tp,1)
 284 end
 285 function Auxiliary.ArcanaCoinOperation(e,tp,eg,ep,ev,re,r,rp)
 286 	local c=e:GetHandler()
 287 	local res=0
 288 	local toss=false
 289 	if Duel.IsPlayerAffectedByEffect(tp,73206827) then
 290 		res=1-Duel.SelectOption(tp,60,61)
 291 	else
 292 		res=Duel.TossCoin(tp,1)
 293 		toss=true
 294 	end
 295 	if not c:IsRelateToEffect(e) or c:IsFacedown() then return end
 296 	if toss then
 297 		c:RegisterFlagEffect(FLAG_ID_REVERSAL_OF_FATE,RESET_EVENT+RESETS_STANDARD,0,1)
 298 	end
 299 	c:RegisterFlagEffect(FLAG_ID_ARCANA_COIN,RESET_EVENT+RESETS_STANDARD,EFFECT_FLAG_CLIENT_HINT,1,res,63-res)
 300 end
 301 ---condition of Arcana Force monster effect from coin toss
 302 ---@param e Effect
 303 ---@return boolean
 304 function Auxiliary.ArcanaCondition(e)
 305 	return e:GetHandler():GetFlagEffect(FLAG_ID_ARCANA_COIN)>0
 306 end
 307 function Auxiliary.IsUnionState(effect)
 308 	local c=effect:GetHandler()
 309 	return c:IsHasEffect(EFFECT_UNION_STATUS) and c:GetEquipTarget()
 310 end
 311 --set EFFECT_EQUIP_LIMIT after equipping
 312 function Auxiliary.SetUnionState(c)
 313 	local eset={c:IsHasEffect(EFFECT_UNION_LIMIT)}
 314 	if #eset==0 then return end
 315 	local e0=Effect.CreateEffect(c)
 316 	e0:SetType(EFFECT_TYPE_SINGLE)
 317 	e0:SetCode(EFFECT_EQUIP_LIMIT)
 318 	e0:SetProperty(EFFECT_FLAG_CANNOT_DISABLE)
 319 	e0:SetValue(eset[1]:GetValue())
 320 	e0:SetReset(RESET_EVENT+RESETS_STANDARD)
 321 	c:RegisterEffect(e0)
 322 	local e1=Effect.CreateEffect(c)
 323 	e1:SetType(EFFECT_TYPE_SINGLE)
 324 	e1:SetCode(EFFECT_UNION_STATUS)
 325 	e1:SetProperty(EFFECT_FLAG_CANNOT_DISABLE)
 326 	e1:SetReset(RESET_EVENT+RESETS_STANDARD)
 327 	c:RegisterEffect(e1)
 328 	if c.old_union then
 329 		local e2=e1:Clone()
 330 		e2:SetCode(EFFECT_OLDUNION_STATUS)
 331 		c:RegisterEffect(e2)
 332 	end
 333 end
 334 --uc: the union monster to be equipped, tc: the target monster
 335 function Auxiliary.CheckUnionEquip(uc,tc,exclude_modern_count)
 336 	local modern_count,old_count=tc:GetUnionCount()
 337 	if exclude_modern_count then modern_count=modern_count-exclude_modern_count end
 338 	if uc.old_union then return modern_count==0
 339 	else return old_count==0 end
 340 end
 341 --EFFECT_DESTROY_SUBSTITUTE filter for modern union monsters
 342 function Auxiliary.UnionReplaceFilter(e,re,r,rp)
 343 	return r&(REASON_BATTLE+REASON_EFFECT)~=0
 344 end
 345 ---add effect to modern union monsters
 346 ---@param c Card
 347 ---@param filter function
 348 function Auxiliary.EnableUnionAttribute(c,filter)
 349 	local equip_limit=Auxiliary.UnionEquipLimit(filter)
 350 	--destroy sub
 351 	local e1=Effect.CreateEffect(c)
 352 	e1:SetType(EFFECT_TYPE_EQUIP)
 353 	e1:SetProperty(EFFECT_FLAG_IGNORE_IMMUNE)
 354 	e1:SetCode(EFFECT_DESTROY_SUBSTITUTE)
 355 	e1:SetValue(Auxiliary.UnionReplaceFilter)
 356 	c:RegisterEffect(e1)
 357 	--limit
 358 	local e2=Effect.CreateEffect(c)
 359 	e2:SetType(EFFECT_TYPE_SINGLE)
 360 	e2:SetCode(EFFECT_UNION_LIMIT)
 361 	e2:SetProperty(EFFECT_FLAG_CANNOT_DISABLE)
 362 	e2:SetValue(equip_limit)
 363 	c:RegisterEffect(e2)
 364 	--equip
 365 	local equip_filter=Auxiliary.UnionEquipFilter(filter)
 366 	local e3=Effect.CreateEffect(c)
 367 	e3:SetDescription(1068)
 368 	e3:SetProperty(EFFECT_FLAG_CARD_TARGET)
 369 	e3:SetCategory(CATEGORY_EQUIP)
 370 	e3:SetType(EFFECT_TYPE_IGNITION)
 371 	e3:SetRange(LOCATION_MZONE)
 372 	e3:SetTarget(Auxiliary.UnionEquipTarget(equip_filter))
 373 	e3:SetOperation(Auxiliary.UnionEquipOperation(equip_filter))
 374 	c:RegisterEffect(e3)
 375 	--unequip
 376 	local e4=Effect.CreateEffect(c)
 377 	e4:SetDescription(1152)
 378 	e4:SetCategory(CATEGORY_SPECIAL_SUMMON)
 379 	e4:SetType(EFFECT_TYPE_IGNITION)
 380 	e4:SetRange(LOCATION_SZONE)
 381 	e4:SetTarget(Auxiliary.UnionUnequipTarget)
 382 	e4:SetOperation(Auxiliary.UnionUnequipOperation)
 383 	c:RegisterEffect(e4)
 384 end
 385 function Auxiliary.UnionEquipFilter(filter)
 386 	return	function(c,tp)
 387 				local ct1,ct2=c:GetUnionCount()
 388 				return c:IsFaceup() and ct2==0 and c:IsControler(tp) and filter(c)
 389 			end
 390 end
 391 function Auxiliary.UnionEquipLimit(filter)
 392 	return	function(e,c)
 393 				return (c:IsControler(e:GetHandlerPlayer()) and filter(c)) or e:GetHandler():GetEquipTarget()==c
 394 			end
 395 end
 396 function Auxiliary.UnionEquipTarget(equip_filter)
 397 	return	function(e,tp,eg,ep,ev,re,r,rp,chk,chkc)
 398 				local c=e:GetHandler()
 399 				if chkc then return chkc:IsLocation(LOCATION_MZONE) and equip_filter(chkc,tp) end
 400 				if chk==0 then return c:GetFlagEffect(FLAG_ID_UNION)==0 and Duel.GetLocationCount(tp,LOCATION_SZONE)>0
 401 					and Duel.IsExistingTarget(equip_filter,tp,LOCATION_MZONE,0,1,c,tp) end
 402 				Duel.Hint(HINT_SELECTMSG,tp,HINTMSG_EQUIP)
 403 				local g=Duel.SelectTarget(tp,equip_filter,tp,LOCATION_MZONE,0,1,1,c,tp)
 404 				Duel.SetOperationInfo(0,CATEGORY_EQUIP,g,1,0,0)
 405 				c:RegisterFlagEffect(FLAG_ID_UNION,RESET_EVENT+0x7e0000+RESET_PHASE+PHASE_END,0,1)
 406 			end
 407 end
 408 function Auxiliary.UnionEquipOperation(equip_filter)
 409 	return	function(e,tp,eg,ep,ev,re,r,rp)
 410 				local c=e:GetHandler()
 411 				local tc=Duel.GetFirstTarget()
 412 				if not c:IsRelateToEffect(e) or c:IsFacedown() then return end
 413 				if not tc:IsRelateToEffect(e) or not equip_filter(tc,tp) then
 414 					Duel.SendtoGrave(c,REASON_RULE)
 415 					return
 416 				end
 417 				if not Duel.Equip(tp,c,tc,false) then return end
 418 				Auxiliary.SetUnionState(c)
 419 			end
 420 end
 421 function Auxiliary.UnionUnequipTarget(e,tp,eg,ep,ev,re,r,rp,chk)
 422 	local c=e:GetHandler()
 423 	if chk==0 then return c:GetFlagEffect(FLAG_ID_UNION)==0 and Duel.GetLocationCount(tp,LOCATION_MZONE)>0
 424 		and c:GetEquipTarget() and c:IsCanBeSpecialSummoned(e,0,tp,true,false) end
 425 	Duel.SetOperationInfo(0,CATEGORY_SPECIAL_SUMMON,c,1,0,0)
 426 	c:RegisterFlagEffect(FLAG_ID_UNION,RESET_EVENT+0x7e0000+RESET_PHASE+PHASE_END,0,1)
 427 end
 428 function Auxiliary.UnionUnequipOperation(e,tp,eg,ep,ev,re,r,rp)
 429 	local c=e:GetHandler()
 430 	if not c:IsRelateToEffect(e) then return end
 431 	Duel.SpecialSummon(c,0,tp,tp,true,false,POS_FACEUP)
 432 end
 433 function Auxiliary.EnableChangeCode(c,code,location,condition)
 434 	Auxiliary.AddCodeList(c,code)
 435 	local loc=c:GetOriginalType()&TYPE_MONSTER~=0 and LOCATION_MZONE or LOCATION_SZONE
 436 	loc=location or loc
 437 	if condition==nil then condition=Auxiliary.TRUE end
 438 	local e1=Effect.CreateEffect(c)
 439 	e1:SetType(EFFECT_TYPE_SINGLE)
 440 	e1:SetProperty(EFFECT_FLAG_SINGLE_RANGE)
 441 	e1:SetCode(EFFECT_CHANGE_CODE)
 442 	e1:SetRange(loc)
 443 	e1:SetCondition(condition)
 444 	e1:SetValue(code)
 445 	c:RegisterEffect(e1)
 446 	return e1
 447 end
 448 function Auxiliary.TargetEqualFunction(f,value,...)
 449 	local ext_params={...}
 450 	return	function(effect,target)
 451 				return f(target,table.unpack(ext_params))==value
 452 			end
 453 end
 454 function Auxiliary.TargetBoolFunction(f,...)
 455 	local ext_params={...}
 456 	return	function(effect,target)
 457 				return f(target,table.unpack(ext_params))
 458 			end
 459 end
 460 function Auxiliary.FilterEqualFunction(f,value,...)
 461 	local ext_params={...}
 462 	return	function(target)
 463 				return f(target,table.unpack(ext_params))==value
 464 			end
 465 end
 466 function Auxiliary.FilterBoolFunction(f,...)
 467 	local ext_params={...}
 468 	return	function(target)
 469 				return f(target,table.unpack(ext_params))
 470 			end
 471 end
 472 function Auxiliary.GetValueType(v)
 473 	local t=type(v)
 474 	if t=="userdata" then
 475 		local mt=getmetatable(v)
 476 		if mt==Group then return "Group"
 477 		elseif mt==Effect then return "Effect"
 478 		else return "Card" end
 479 	else return t end
 480 end
 481 --Extra Deck summon count
 482 function Auxiliary.EnableExtraDeckSummonCountLimit()
 483 	if Auxiliary.ExtraDeckSummonCountLimit~=nil then return end
 484 	Auxiliary.ExtraDeckSummonCountLimit={}
 485 	Auxiliary.ExtraDeckSummonCountLimit[0]=1
 486 	Auxiliary.ExtraDeckSummonCountLimit[1]=1
 487 	local ge1=Effect.GlobalEffect()
 488 	ge1:SetType(EFFECT_TYPE_CONTINUOUS+EFFECT_TYPE_FIELD)
 489 	ge1:SetCode(EVENT_PHASE_START+PHASE_DRAW)
 490 	ge1:SetOperation(Auxiliary.ExtraDeckSummonCountLimitReset)
 491 	Duel.RegisterEffect(ge1,0)
 492 end
 493 function Auxiliary.ExtraDeckSummonCountLimitReset()
 494 	Auxiliary.ExtraDeckSummonCountLimit[0]=1
 495 	Auxiliary.ExtraDeckSummonCountLimit[1]=1
 496 end
 497 --Fusion Monster is unnecessary to use this
 498 function Auxiliary.AddMaterialCodeList(c,...)
 499 	if c:IsStatus(STATUS_COPYING_EFFECT) then return end
 500 	local mat={}
 501 	for _,code in ipairs{...} do
 502 		mat[code]=true
 503 	end
 504 	if c.material==nil then
 505 		local mt=getmetatable(c)
 506 		mt.material=mat
 507 	end
 508 	for index,_ in pairs(mat) do
 509 		Auxiliary.AddCodeList(c,index)
 510 	end
 511 end
 512 function Auxiliary.IsMaterialListCode(c,code)
 513 	return c.material and c.material[code]
 514 end
 515 function Auxiliary.IsMaterialListSetCard(c,setcode)
 516 	if not c.material_setcode then return false end
 517 	if type(c.material_setcode)=="table" then
 518 		for i,scode in ipairs(c.material_setcode) do
 519 			if setcode&0xfff==scode&0xfff and setcode&scode==setcode then return true end
 520 		end
 521 	else
 522 		return setcode&0xfff==c.material_setcode&0xfff and setcode&c.material_setcode==setcode
 523 	end
 524 	return false
 525 end
 526 function Auxiliary.IsMaterialListType(c,type)
 527 	return c.material_type and type&c.material_type==type
 528 end
 529 function Auxiliary.GetMaterialListCount(c)
 530 	if not c.material_count then return 0,0 end
 531 	return c.material_count[1],c.material_count[2]
 532 end
 533 function Auxiliary.AddCodeList(c,...)
 534 	if c:IsStatus(STATUS_COPYING_EFFECT) then return end
 535 	if c.card_code_list==nil then
 536 		local mt=getmetatable(c)
 537 		mt.card_code_list={}
 538 		for _,code in ipairs{...} do
 539 			mt.card_code_list[code]=true
 540 		end
 541 	else
 542 		for _,code in ipairs{...} do
 543 			c.card_code_list[code]=true
 544 		end
 545 	end
 546 end
 547 function Auxiliary.IsCodeListed(c,code)
 548 	return c.card_code_list and c.card_code_list[code]
 549 end
 550 function Auxiliary.IsCodeOrListed(c,code)
 551 	return c:IsCode(code) or Auxiliary.IsCodeListed(c,code)
 552 end
 553 function Auxiliary.AddSetNameMonsterList(c,...)
 554 	if c:IsStatus(STATUS_COPYING_EFFECT) then return end
 555 	if c.setcode_monster_list==nil then
 556 		local mt=getmetatable(c)
 557 		mt.setcode_monster_list={}
 558 		for i,scode in ipairs{...} do
 559 			mt.setcode_monster_list[i]=scode
 560 		end
 561 	else
 562 		for i,scode in ipairs{...} do
 563 			c.setcode_monster_list[i]=scode
 564 		end
 565 	end
 566 end
 567 function Auxiliary.IsSetNameMonsterListed(c,setcode)
 568 	if not c.setcode_monster_list then return false end
 569 	for i,scode in ipairs(c.setcode_monster_list) do
 570 		if setcode&0xfff==scode&0xfff and setcode&scode==setcode then return true end
 571 	end
 572 	return false
 573 end
 574 function Auxiliary.IsCounterAdded(c,counter)
 575 	if not c.counter_add_list then return false end
 576 	for i,ccounter in ipairs(c.counter_add_list) do
 577 		if counter==ccounter then return true end
 578 	end
 579 	return false
 580 end
 581 function Auxiliary.IsTypeInText(c,type)
 582 	return c.has_text_type and type&c.has_text_type==type
 583 end
 584 function Auxiliary.GetAttributeCount(g)
 585 	if #g==0 then return 0 end
 586 	local att=0
 587 	for tc in Auxiliary.Next(g) do
 588 		att=att|tc:GetAttribute()
 589 	end
 590 	local ct=0
 591 	while att~=0 do
 592 		if att&0x1~=0 then ct=ct+1 end
 593 		att=att>>1
 594 	end
 595 	return ct
 596 end
 597 function Auxiliary.IsInGroup(c,g)
 598 	return g:IsContains(c)
 599 end
 600 --Get the row index (from the viewpoint of controller)
 601 function Auxiliary.GetLocalRow(location,sequence)
 602 	if location==LOCATION_SZONE then
 603 		if 0<=sequence and sequence<=4 then
 604 			return 0
 605 		else
 606 			return NULL_VALUE
 607 		end
 608 	elseif location==LOCATION_MZONE then
 609 		if 0<=sequence and sequence<=4 then
 610 			return 1
 611 		elseif 5<=sequence and sequence<=6 then
 612 			return 2
 613 		else
 614 			return NULL_VALUE
 615 		end
 616 	else
 617 		return NULL_VALUE
 618 	end
 619 end
 620 --Get the global row index (from the viewpoint of 0)
 621 function Auxiliary.GetGlobalRow(p,location,sequence)
 622 	local row=Auxiliary.GetLocalRow(location,sequence)
 623 	if row<0 then
 624 		return NULL_VALUE
 625 	end
 626 	if p==0 then
 627 		return row
 628 	else
 629 		return 4-row
 630 	end
 631 end
 632 --Get the column index (from the viewpoint of controller)
 633 function Auxiliary.GetLocalColumn(location,sequence)
 634 	if location==LOCATION_SZONE then
 635 		if 0<=sequence and sequence<=4 then
 636 			return sequence
 637 		else
 638 			return NULL_VALUE
 639 		end
 640 	elseif location==LOCATION_MZONE then
 641 		if 0<=sequence and sequence<=4 then
 642 			return sequence
 643 		elseif sequence==5 then
 644 			return 1
 645 		elseif sequence==6 then
 646 			return 3
 647 		else
 648 			return NULL_VALUE
 649 		end
 650 	else
 651 		return NULL_VALUE
 652 	end
 653 end
 654 --Get the global column index (from the viewpoint of 0)
 655 function Auxiliary.GetGlobalColumn(p,location,sequence)
 656 	local column=Auxiliary.GetLocalColumn(location,sequence)
 657 	if column<0 then
 658 		return NULL_VALUE
 659 	end
 660 	if p==0 then
 661 		return column
 662 	else
 663 		return 4-column
 664 	end
 665 end
 666 ---Get the global row and column index of c
 667 ---@param c Card
 668 ---@return integer
 669 ---@return integer
 670 function Auxiliary.GetFieldIndex(c)
 671 	local cp=c:GetControler()
 672 	local loc=c:GetLocation()
 673 	local seq=c:GetSequence()
 674 	return Auxiliary.GetGlobalRow(cp,loc,seq),Auxiliary.GetGlobalColumn(cp,loc,seq)
 675 end
 676 ---Check if c is adjacent to (i,j)
 677 ---@param c Card
 678 ---@param i integer
 679 ---@param j integer
 680 ---@return boolean
 681 function Auxiliary.AdjacentFilter(c,i,j)
 682 	local row,column=Auxiliary.GetFieldIndex(c)
 683 	if row<0 or column<0 then
 684 		return false
 685 	end
 686 	return (row==i and math.abs(column-j)==1) or (math.abs(row-i)==1 and column==j)
 687 end
 688 ---Get the card group adjacent to (i,j)
 689 ---@param tp integer
 690 ---@param location1 integer
 691 ---@param location2 integer
 692 ---@param i integer
 693 ---@param j integer
 694 ---@return Group
 695 function Auxiliary.GetAdjacentGroup(tp,location1,location2,i,j)
 696 	return Duel.GetMatchingGroup(Auxiliary.AdjacentFilter,tp,location1,location2,nil,i,j)
 697 end
 698 ---Get the column index of card c (from the viewpoint of p)
 699 ---@param c Card
 700 ---@param p? integer default: 0
 701 ---@return integer
 702 function Auxiliary.GetColumn(c,p)
 703 	p=p or 0
 704 	local cp=c:GetControler()
 705 	local loc=c:GetLocation()
 706 	local seq=c:GetSequence()
 707 	local column=Auxiliary.GetGlobalColumn(cp,loc,seq)
 708 	if column<0 then
 709 		return NULL_VALUE
 710 	end
 711 	if p==0 then
 712 		return column
 713 	else
 714 		return 4-column
 715 	end
 716 end
 717 --return the column of monster zone seq (from the viewpoint of controller)
 718 function Auxiliary.MZoneSequence(seq)
 719 	return Auxiliary.GetLocalColumn(LOCATION_MZONE,seq)
 720 end
 721 --return the column of spell/trap zone seq (from the viewpoint of controller)
 722 function Auxiliary.SZoneSequence(seq)
 723 	return Auxiliary.GetLocalColumn(LOCATION_SZONE,seq)
 724 end
 725 --generate the value function of EFFECT_CHANGE_BATTLE_DAMAGE on monsters
 726 function Auxiliary.ChangeBattleDamage(player,value)
 727 	return	function(e,damp)
 728 				if player==0 then
 729 					if e:GetOwnerPlayer()==damp then
 730 						return value
 731 					else
 732 						return -1
 733 					end
 734 				elseif player==1 then
 735 					if e:GetOwnerPlayer()==1-damp then
 736 						return value
 737 					else
 738 						return -1
 739 					end
 740 				end
 741 			end
 742 end
 743 --filter for "negate the effects of a face-up monster" (無限泡影/Infinite Impermanence)
 744 function Auxiliary.NegateMonsterFilter(c)
 745 	return c:IsFaceup() and not c:IsDisabled() and (c:IsType(TYPE_EFFECT) or c:GetOriginalType()&TYPE_EFFECT~=0)
 746 end
 747 --filter for "negate the effects of an Effect Monster" (エフェクト・ヴェーラー/Effect Veiler)
 748 function Auxiliary.NegateEffectMonsterFilter(c)
 749 	return c:IsFaceup() and not c:IsDisabled() and c:IsType(TYPE_EFFECT)
 750 end
 751 --filter for "negate the effects of a face-up card"
 752 function Auxiliary.NegateAnyFilter(c)
 753 	if c:IsType(TYPE_TRAPMONSTER) then
 754 		return c:IsFaceup()
 755 	elseif c:IsType(TYPE_SPELL+TYPE_TRAP) then
 756 		return c:IsFaceup() and not c:IsDisabled()
 757 	else
 758 		return Auxiliary.NegateMonsterFilter(c)
 759 	end
 760 end
 761 --alias for compatibility
 762 Auxiliary.disfilter1=Auxiliary.NegateAnyFilter
 763 --condition of EVENT_BATTLE_DESTROYING
 764 function Auxiliary.bdcon(e,tp,eg,ep,ev,re,r,rp)
 765 	local c=e:GetHandler()
 766 	return c:IsRelateToBattle()
 767 end
 768 --condition of EVENT_BATTLE_DESTROYING + opponent monster
 769 function Auxiliary.bdocon(e,tp,eg,ep,ev,re,r,rp)
 770 	local c=e:GetHandler()
 771 	return c:IsRelateToBattle() and c:IsStatus(STATUS_OPPO_BATTLE)
 772 end
 773 --condition of EVENT_BATTLE_DESTROYING + to_grave
 774 function Auxiliary.bdgcon(e,tp,eg,ep,ev,re,r,rp)
 775 	local c=e:GetHandler()
 776 	local bc=c:GetBattleTarget()
 777 	return c:IsRelateToBattle() and bc:IsLocation(LOCATION_GRAVE) and bc:IsType(TYPE_MONSTER)
 778 end
 779 --condition of EVENT_BATTLE_DESTROYING + opponent monster + to_grave
 780 function Auxiliary.bdogcon(e,tp,eg,ep,ev,re,r,rp)
 781 	local c=e:GetHandler()
 782 	local bc=c:GetBattleTarget()
 783 	return c:IsRelateToBattle() and c:IsStatus(STATUS_OPPO_BATTLE) and bc:IsLocation(LOCATION_GRAVE) and bc:IsType(TYPE_MONSTER)
 784 end
 785 --condition of EVENT_DAMAGE_STEP_END + this monster is releate to battle
 786 function Auxiliary.dsercon(e,tp,eg,ep,ev,re,r,rp)
 787 	local c=e:GetHandler()
 788 	return c:IsRelateToBattle() or c:IsStatus(STATUS_BATTLE_DESTROYED)
 789 end
 790 --condition of EVENT_TO_GRAVE + destroyed by opponent
 791 function Auxiliary.dogcon(e,tp,eg,ep,ev,re,r,rp)
 792 	local c=e:GetHandler()
 793 	return c:IsPreviousControler(tp) and c:IsReason(REASON_DESTROY) and rp==1-tp
 794 end
 795 --condition of EVENT_TO_GRAVE + destroyed by opponent + from field
 796 function Auxiliary.dogfcon(e,tp,eg,ep,ev,re,r,rp)
 797 	local c=e:GetHandler()
 798 	return c:IsPreviousLocation(LOCATION_ONFIELD) and c:IsPreviousControler(tp)
 799 		and c:IsReason(REASON_DESTROY) and rp==1-tp
 800 end
 801 --condition of "except the turn this card was sent to the Graveyard"
 802 function Auxiliary.exccon(e)
 803 	return Duel.GetTurnCount()~=e:GetHandler():GetTurnID() or e:GetHandler():IsReason(REASON_RETURN)
 804 end
 805 --condition of checking battle phase availability
 806 function Auxiliary.bpcon(e,tp,eg,ep,ev,re,r,rp)
 807 	return Duel.IsAbleToEnterBP() or (Duel.GetCurrentPhase()>=PHASE_BATTLE_START and Duel.GetCurrentPhase()<=PHASE_BATTLE)
 808 end
 809 --condition of free chain effects changing ATK/DEF
 810 function Auxiliary.dscon(e,tp,eg,ep,ev,re,r,rp)
 811 	return Duel.GetCurrentPhase()~=PHASE_DAMAGE or not Duel.IsDamageCalculated()
 812 end
 813 --flag effect for spell counter
 814 function Auxiliary.chainreg(e,tp,eg,ep,ev,re,r,rp)
 815 	if e:GetHandler():GetFlagEffect(FLAG_ID_CHAINING)==0 then
 816 		e:GetHandler():RegisterFlagEffect(FLAG_ID_CHAINING,RESET_EVENT+RESETS_STANDARD-RESET_TURN_SET+RESET_CHAIN,0,1)
 817 	end
 818 end
 819 --default filter for EFFECT_CANNOT_BE_BATTLE_TARGET
 820 function Auxiliary.imval1(e,c)
 821 	return not c:IsImmuneToEffect(e)
 822 end
 823 --filter for EFFECT_INDESTRUCTABLE_EFFECT + self
 824 function Auxiliary.indsval(e,re,rp)
 825 	return rp==e:GetHandlerPlayer()
 826 end
 827 --filter for EFFECT_INDESTRUCTABLE_EFFECT + opponent
 828 function Auxiliary.indoval(e,re,rp)
 829 	return rp==1-e:GetHandlerPlayer()
 830 end
 831 --filter for EFFECT_CANNOT_BE_EFFECT_TARGET + self
 832 function Auxiliary.tgsval(e,re,rp)
 833 	return rp==e:GetHandlerPlayer()
 834 end
 835 --filter for EFFECT_CANNOT_BE_EFFECT_TARGET + opponent
 836 function Auxiliary.tgoval(e,re,rp)
 837 	return rp==1-e:GetHandlerPlayer()
 838 end
 839 --filter for non-zero ATK
 840 function Auxiliary.nzatk(c)
 841 	return c:IsFaceup() and c:GetAttack()>0
 842 end
 843 --filter for non-zero DEF
 844 function Auxiliary.nzdef(c)
 845 	return c:IsFaceup() and c:GetDefense()>0
 846 end
 847 --flag effect for summon/sp_summon turn
 848 function Auxiliary.sumreg(e,tp,eg,ep,ev,re,r,rp)
 849 	local tc=eg:GetFirst()
 850 	local code=e:GetLabel()
 851 	while tc do
 852 		if tc:GetOriginalCode()==code then
 853 			tc:RegisterFlagEffect(code,RESET_EVENT+RESETS_STANDARD+RESET_PHASE+PHASE_END,0,1)
 854 		end
 855 		tc=eg:GetNext()
 856 	end
 857 end
 858 --for EVENT_BE_MATERIAL effect releated to the summoned monster
 859 function Auxiliary.CreateMaterialReasonCardRelation(c,te)
 860 	local e1=Effect.CreateEffect(c)
 861 	e1:SetType(EFFECT_TYPE_SINGLE+EFFECT_TYPE_CONTINUOUS)
 862 	e1:SetCode(EVENT_BE_MATERIAL)
 863 	e1:SetProperty(EFFECT_FLAG_CANNOT_DISABLE)
 864 	e1:SetOperation(Auxiliary.MaterialReasonCardReg)
 865 	e1:SetLabelObject(te)
 866 	c:RegisterEffect(e1)
 867 end
 868 function Auxiliary.MaterialReasonCardReg(e,tp,eg,ep,ev,re,r,rp)
 869 	local c=e:GetHandler()
 870 	local te=e:GetLabelObject()
 871 	c:GetReasonCard():CreateEffectRelation(te)
 872 end
 873 --the player tp has token on the field
 874 function Auxiliary.tkfcon(e,tp)
 875 	if tp==nil and e~=nil then tp=e:GetHandlerPlayer() end
 876 	return Duel.IsExistingMatchingCard(Card.IsType,tp,LOCATION_ONFIELD,0,1,nil,TYPE_TOKEN)
 877 end
 878 --effects inflicting damage to tp
 879 function Auxiliary.damcon1(e,tp,eg,ep,ev,re,r,rp)
 880 	local e1=Duel.IsPlayerAffectedByEffect(tp,EFFECT_REVERSE_DAMAGE)
 881 	local e2=Duel.IsPlayerAffectedByEffect(tp,EFFECT_REVERSE_RECOVER)
 882 	local rd=e1 and not e2
 883 	local rr=not e1 and e2
 884 	local ex,cg,ct,cp,cv=Duel.GetOperationInfo(ev,CATEGORY_DAMAGE)
 885 	if ex and (cp==tp or cp==PLAYER_ALL) and not rd and not Duel.IsPlayerAffectedByEffect(tp,EFFECT_NO_EFFECT_DAMAGE) then
 886 		return true
 887 	end
 888 	ex,cg,ct,cp,cv=Duel.GetOperationInfo(ev,CATEGORY_RECOVER)
 889 	return ex and (cp==tp or cp==PLAYER_ALL) and rr and not Duel.IsPlayerAffectedByEffect(tp,EFFECT_NO_EFFECT_DAMAGE)
 890 end
 891 --filter for the immune effect of qli monsters
 892 function Auxiliary.qlifilter(e,te)
 893 	if te:IsActiveType(TYPE_MONSTER) and te:IsActivated() then
 894 		local lv=e:GetHandler():GetLevel()
 895 		local ec=te:GetOwner()
 896 		if ec:IsType(TYPE_LINK) then
 897 			return false
 898 		elseif ec:IsType(TYPE_XYZ) then
 899 			return ec:GetOriginalRank()<lv
 900 		else
 901 			return ec:GetOriginalLevel()<lv
 902 		end
 903 	else
 904 		return false
 905 	end
 906 end
 907 --sp_summon condition for gladiator beast monsters
 908 function Auxiliary.gbspcon(e,tp,eg,ep,ev,re,r,rp)
 909 	local c=e:GetHandler()
 910 	local typ=c:GetSpecialSummonInfo(SUMMON_INFO_TYPE)
 911 	return c:IsSummonType(SUMMON_VALUE_GLADIATOR) or (typ&TYPE_MONSTER~=0 and c:IsSpecialSummonSetCard(0x1019))
 912 end
 913 --sp_summon condition for evolsaur monsters
 914 function Auxiliary.evospcon(e,tp,eg,ep,ev,re,r,rp)
 915 	local c=e:GetHandler()
 916 	local typ=c:GetSpecialSummonInfo(SUMMON_INFO_TYPE)
 917 	return c:IsSummonType(SUMMON_VALUE_EVOLTILE) or (typ&TYPE_MONSTER~=0 and c:IsSpecialSummonSetCard(0x304e))
 918 end
 919 --filter for necro_valley test
 920 function Auxiliary.NecroValleyFilter(f)
 921 	return	function(target,...)
 922 				return (not f or f(target,...)) and not target:IsHasEffect(EFFECT_NECRO_VALLEY)
 923 			end
 924 end
 925 --Necrovalley test for effect with not certain target or not certain action
 926 function Auxiliary.NecroValleyNegateCheck(v)
 927 	if not Duel.IsChainDisablable(0) then return false end
 928 	local g=Group.CreateGroup()
 929 	if Auxiliary.GetValueType(v)=="Card" then g:AddCard(v) end
 930 	if Auxiliary.GetValueType(v)=="Group" then g:Merge(v) end
 931 	if g:IsExists(Card.IsHasEffect,1,nil,EFFECT_NECRO_VALLEY) then
 932 		Duel.NegateEffect(0)
 933 		return true
 934 	end
 935 	return false
 936 end
 937 --Ursarctic common summon from hand effect
 938 function Auxiliary.AddUrsarcticSpSummonEffect(c)
 939 	local e1=Effect.CreateEffect(c)
 940 	e1:SetCategory(CATEGORY_SPECIAL_SUMMON)
 941 	e1:SetType(EFFECT_TYPE_QUICK_O)
 942 	e1:SetCode(EVENT_FREE_CHAIN)
 943 	e1:SetRange(LOCATION_HAND)
 944 	e1:SetHintTiming(0,TIMINGS_CHECK_MONSTER+TIMING_MAIN_END)
 945 	e1:SetCondition(Auxiliary.UrsarcticSpSummonCondition)
 946 	e1:SetCost(Auxiliary.UrsarcticSpSummonCost)
 947 	e1:SetTarget(Auxiliary.UrsarcticSpSummonTarget)
 948 	e1:SetOperation(Auxiliary.UrsarcticSpSummonOperation)
 949 	c:RegisterEffect(e1)
 950 	return e1
 951 end
 952 function Auxiliary.UrsarcticSpSummonCondition(e,tp,eg,ep,ev,re,r,rp)
 953 	return Duel.GetCurrentPhase()==PHASE_MAIN1 or Duel.GetCurrentPhase()==PHASE_MAIN2
 954 end
 955 function Auxiliary.UrsarcticReleaseFilter(c)
 956 	return c:IsLevelAbove(7) and c:IsLocation(LOCATION_HAND)
 957 end
 958 function Auxiliary.UrsarcticExCostFilter(c,tp)
 959 	return c:IsAbleToRemoveAsCost() and (c:IsHasEffect(16471775,tp) or c:IsHasEffect(89264428,tp))
 960 end
 961 function Auxiliary.UrsarcticSpSummonCost(e,tp,eg,ep,ev,re,r,rp,chk)
 962 	local g1=Duel.GetReleaseGroup(tp,true):Filter(Auxiliary.UrsarcticReleaseFilter,e:GetHandler())
 963 	local g2=Duel.GetMatchingGroup(Auxiliary.UrsarcticExCostFilter,tp,LOCATION_GRAVE,0,nil,tp)
 964 	g1:Merge(g2)
 965 	if chk==0 then return g1:GetCount()>0 end
 966 	Duel.Hint(HINT_SELECTMSG,tp,HINTMSG_RELEASE)
 967 	local tc=g1:Select(tp,1,1,nil):GetFirst()
 968 	local te=tc:IsHasEffect(16471775,tp) or tc:IsHasEffect(89264428,tp)
 969 	if te then
 970 		te:UseCountLimit(tp)
 971 		Duel.Remove(tc,POS_FACEUP,REASON_EFFECT+REASON_REPLACE)
 972 	else
 973 		Duel.Release(tc,REASON_COST)
 974 	end
 975 end
 976 function Auxiliary.UrsarcticSpSummonTarget(e,tp,eg,ep,ev,re,r,rp,chk)
 977 	if chk==0 then return Duel.GetLocationCount(tp,LOCATION_MZONE)>0
 978 		and e:GetHandler():IsCanBeSpecialSummoned(e,0,tp,false,false) end
 979 	Duel.SetOperationInfo(0,CATEGORY_SPECIAL_SUMMON,e:GetHandler(),1,0,0)
 980 end
 981 function Auxiliary.UrsarcticSpSummonOperation(e,tp,eg,ep,ev,re,r,rp)
 982 	local c=e:GetHandler()
 983 	if c:IsRelateToEffect(e) then
 984 		Duel.SpecialSummon(c,0,tp,tp,false,false,POS_FACEUP)
 985 	end
 986 	local e1=Effect.CreateEffect(c)
 987 	e1:SetType(EFFECT_TYPE_FIELD)
 988 	e1:SetProperty(EFFECT_FLAG_PLAYER_TARGET)
 989 	e1:SetCode(EFFECT_CANNOT_SPECIAL_SUMMON)
 990 	e1:SetTargetRange(1,0)
 991 	e1:SetTarget(Auxiliary.UrsarcticSpSummonLimit)
 992 	e1:SetReset(RESET_PHASE+PHASE_END)
 993 	Duel.RegisterEffect(e1,tp)
 994 end
 995 function Auxiliary.UrsarcticSpSummonLimit(e,c)
 996 	return c:IsLevel(0)
 997 end
 998 --Drytron common summon effect
 999 function Auxiliary.AddDrytronSpSummonEffect(c,func)
1000 	local e1=Effect.CreateEffect(c)
1001 	e1:SetType(EFFECT_TYPE_IGNITION)
1002 	e1:SetRange(LOCATION_HAND+LOCATION_GRAVE)
1003 	e1:SetCost(Auxiliary.DrytronSpSummonCost)
1004 	e1:SetTarget(Auxiliary.DrytronSpSummonTarget)
1005 	e1:SetOperation(Auxiliary.DrytronSpSummonOperation(func))
1006 	c:RegisterEffect(e1)
1007 	Duel.AddCustomActivityCounter(97148796,ACTIVITY_SPSUMMON,Auxiliary.DrytronCounterFilter)
1008 	return e1
1009 end
1010 function Auxiliary.DrytronCounterFilter(c)
1011 	return not c:IsSummonableCard()
1012 end
1013 function Auxiliary.DrytronCostFilter(c,tp)
1014 	return (c:IsSetCard(0x154) or c:IsType(TYPE_RITUAL)) and c:IsType(TYPE_MONSTER) and Duel.GetMZoneCount(tp,c)>0
1015 		and (c:IsControler(tp) or c:IsFaceup())
1016 end
1017 function Auxiliary.DrytronExtraCostFilter(c,tp)
1018 	return c:IsAbleToRemove() and c:IsHasEffect(89771220,tp)
1019 end
1020 function Auxiliary.DrytronSpSummonCost(e,tp,eg,ep,ev,re,r,rp,chk)
1021 	e:SetLabel(100)
1022 	local g1=Duel.GetReleaseGroup(tp,true):Filter(Auxiliary.DrytronCostFilter,e:GetHandler(),tp)
1023 	local g2=Duel.GetMatchingGroup(Auxiliary.DrytronExtraCostFilter,tp,LOCATION_GRAVE,0,nil,tp)
1024 	g1:Merge(g2)
1025 	if chk==0 then return #g1>0 and Duel.GetCustomActivityCount(97148796,tp,ACTIVITY_SPSUMMON)==0 end
1026 	local e1=Effect.CreateEffect(e:GetHandler())
1027 	e1:SetType(EFFECT_TYPE_FIELD)
1028 	e1:SetCode(EFFECT_CANNOT_SPECIAL_SUMMON)
1029 	e1:SetProperty(EFFECT_FLAG_PLAYER_TARGET+EFFECT_FLAG_OATH)
1030 	e1:SetTargetRange(1,0)
1031 	e1:SetTarget(Auxiliary.DrytronSpSummonLimit)
1032 	e1:SetReset(RESET_PHASE+PHASE_END)
1033 	Duel.RegisterEffect(e1,tp)
1034 	--cant special summon summonable card check
1035 	local e2=Effect.CreateEffect(e:GetHandler())
1036 	e2:SetType(EFFECT_TYPE_FIELD)
1037 	e2:SetCode(97148796)
1038 	e2:SetProperty(EFFECT_FLAG_PLAYER_TARGET+EFFECT_FLAG_OATH)
1039 	e2:SetTargetRange(1,0)
1040 	e2:SetReset(RESET_PHASE+PHASE_END)
1041 	Duel.RegisterEffect(e2,tp)
1042 	Duel.Hint(HINT_SELECTMSG,tp,HINTMSG_RELEASE)
1043 	local rg=g1:Select(tp,1,1,nil)
1044 	local tc=rg:GetFirst()
1045 	local te=tc:IsHasEffect(89771220,tp)
1046 	if te then
1047 		te:UseCountLimit(tp)
1048 		Duel.Remove(tc,POS_FACEUP,REASON_EFFECT+REASON_REPLACE)
1049 	else
1050 		Auxiliary.UseExtraReleaseCount(rg,tp)
1051 		Duel.Release(tc,REASON_COST)
1052 	end
1053 end
1054 function Auxiliary.DrytronSpSummonLimit(e,c,sump,sumtype,sumpos,targetp,se)
1055 	return c:IsSummonableCard() and c:GetOriginalType()&(TYPE_SPELL|TYPE_TRAP|TYPE_TRAPMONSTER)==0
1056 end
1057 function Auxiliary.DrytronSpSummonTarget(e,tp,eg,ep,ev,re,r,rp,chk)
1058 	local res=e:GetLabel()==100 or Duel.GetLocationCount(tp,LOCATION_MZONE)>0
1059 	if chk==0 then
1060 		e:SetLabel(0)
1061 		return res and e:GetHandler():IsCanBeSpecialSummoned(e,0,tp,false,true,POS_FACEUP_DEFENSE)
1062 	end
1063 	e:SetLabel(0)
1064 	Duel.SetOperationInfo(0,CATEGORY_SPECIAL_SUMMON,e:GetHandler(),1,0,0)
1065 end
1066 function Auxiliary.DrytronSpSummonOperation(func)
1067 	return	function(e,tp,eg,ep,ev,re,r,rp)
1068 				local c=e:GetHandler()
1069 				if not c:IsRelateToEffect(e) then return end
1070 				if Duel.SpecialSummon(c,0,tp,tp,false,true,POS_FACEUP_DEFENSE)~=0 then
1071 					c:CompleteProcedure()
1072 					func(e,tp)
1073 				end
1074 			end
1075 end
1076 ---The `nolimit` parameter for Special Summon effects of Drytron cards
1077 ---@param c Card
1078 ---@return boolean
1079 function Auxiliary.DrytronSpSummonType(c)
1080 	return c:IsType(TYPE_SPSUMMON)
1081 end
1082 ---The `nolimit` parameter for Special Summon effects of Dragon, Xyz monsters where Soul Drain Dragon is available
1083 ---(Soul Drain Dragon, Level 8/LIGHT/Dragon/4000/0)
1084 ---@param c Card
1085 ---@return boolean
1086 function Auxiliary.DragonXyzSpSummonType(c)
1087 	return c:GetOriginalCode()==55735315
1088 end
1089 ---The `nolimit` parameter for Special Summon effects of Triamid cards
1090 ---@param c Card
1091 ---@return boolean
1092 function Auxiliary.TriamidSpSummonType(c)
1093 	return c:IsType(TYPE_SPSUMMON)
1094 end
1095 --additional destroy effect for the Labrynth field
1096 function Auxiliary.LabrynthDestroyOp(e,tp,res)
1097 	local c=e:GetHandler()
1098 	local chk=not c:IsStatus(STATUS_ACT_FROM_HAND) and c:IsSetCard(0x117e) and c:GetType()==TYPE_TRAP and e:IsHasType(EFFECT_TYPE_ACTIVATE)
1099 	local exc=nil
1100 	if c:IsStatus(STATUS_LEAVE_CONFIRMED) then exc=c end
1101 	local te=Duel.IsPlayerAffectedByEffect(tp,33407125)
1102 	if chk and te
1103 		and Duel.IsExistingMatchingCard(nil,tp,LOCATION_ONFIELD,LOCATION_ONFIELD,1,exc)
1104 		and Duel.SelectYesNo(tp,Auxiliary.Stringid(33407125,0)) then
1105 		if res>0 then Duel.BreakEffect() end
1106 		Duel.Hint(HINT_CARD,0,33407125)
1107 		Duel.Hint(HINT_SELECTMSG,tp,HINTMSG_DESTROY)
1108 		local dg=Duel.SelectMatchingCard(tp,nil,tp,LOCATION_ONFIELD,LOCATION_ONFIELD,1,1,exc)
1109 		Duel.HintSelection(dg)
1110 		Duel.Destroy(dg,REASON_EFFECT)
1111 		te:UseCountLimit(tp)
1112 	end
1113 end
1114 --shortcut for Gizmek cards
1115 function Auxiliary.AtkEqualsDef(c)
1116 	if not c:IsType(TYPE_MONSTER) or c:IsType(TYPE_LINK) then return false end
1117 	if c:GetAttack()~=c:GetDefense() then return false end
1118 	return c:IsLocation(LOCATION_MZONE) or c:GetTextAttack()>=0 and c:GetTextDefense()>=0
1119 end
1120 --shortcut for self-banish costs
1121 function Auxiliary.bfgcost(e,tp,eg,ep,ev,re,r,rp,chk)
1122 	if chk==0 then return e:GetHandler():IsAbleToRemoveAsCost() end
1123 	Duel.Remove(e:GetHandler(),POS_FACEUP,REASON_COST)
1124 end
1125 --check for cards with different names
1126 function Auxiliary.dncheck(g)
1127 	return g:GetClassCount(Card.GetCode)==#g
1128 end
1129 --check for cards with different levels
1130 function Auxiliary.dlvcheck(g)
1131 	return g:GetClassCount(Card.GetLevel)==#g
1132 end
1133 --check for cards with different ranks
1134 function Auxiliary.drkcheck(g)
1135 	return g:GetClassCount(Card.GetRank)==#g
1136 end
1137 --check for cards with different links
1138 function Auxiliary.dlkcheck(g)
1139 	return g:GetClassCount(Card.GetLink)==#g
1140 end
1141 --check for cards with different attributes
1142 function Auxiliary.dabcheck(g)
1143 	return g:GetClassCount(Card.GetAttribute)==#g
1144 end
1145 --check for cards with different races
1146 function Auxiliary.drccheck(g)
1147 	return g:GetClassCount(Card.GetRace)==#g
1148 end
1149 --check for group with 2 cards, each card match f with a1/a2 as argument
1150 function Auxiliary.gfcheck(g,f,a1,a2)
1151 	if #g~=2 then return false end
1152 	local c1=g:GetFirst()
1153 	local c2=g:GetNext()
1154 	return f(c1,a1) and f(c2,a2) or f(c2,a1) and f(c1,a2)
1155 end
1156 --check for group with 2 cards, each card match f1 with a1, f2 with a2 as argument
1157 function Auxiliary.gffcheck(g,f1,a1,f2,a2)
1158 	if #g~=2 then return false end
1159 	local c1=g:GetFirst()
1160 	local c2=g:GetNext()
1161 	return f1(c1,a1) and f2(c2,a2) or f1(c2,a1) and f2(c1,a2)
1162 end
1163 function Auxiliary.mzctcheck(g,tp)
1164 	return Duel.GetMZoneCount(tp,g)>0
1165 end
1166 ---Check if there is space in mzone after tp releases g by reason
1167 ---@param g Group
1168 ---@param tp integer
1169 ---@param reason? integer
1170 ---@return boolean
1171 function Auxiliary.mzctcheckrel(g,tp,reason)
1172 	reason=reason or REASON_COST
1173 	return Duel.GetMZoneCount(tp,g)>0 and Duel.CheckReleaseGroupEx(tp,Auxiliary.IsInGroup,#g,reason,false,nil,g)
1174 end
1175 --used for "except this card"
1176 function Auxiliary.ExceptThisCard(e)
1177 	local c=e:GetHandler()
1178 	if c:IsRelateToChain() then return c else return nil end
1179 end
1180 --used for multi-linked zone(zone linked by two or more link monsters)
1181 function Auxiliary.GetMultiLinkedZone(tp)
1182 	local f=function(c)
1183 		return c:IsFaceup() and c:IsType(TYPE_LINK)
1184 	end
1185 	local lg=Duel.GetMatchingGroup(f,tp,LOCATION_MZONE,LOCATION_MZONE,nil)
1186 	local multi_linked_zone=0
1187 	local single_linked_zone=0
1188 	for tc in Auxiliary.Next(lg) do
1189 		local zone=tc:GetLinkedZone(tp)&0x7f
1190 		multi_linked_zone=single_linked_zone&zone|multi_linked_zone
1191 		single_linked_zone=single_linked_zone~zone
1192 	end
1193 	return multi_linked_zone
1194 end
1195 Auxiliary.SubGroupCaptured=nil
1196 function Auxiliary.CheckGroupRecursive(c,sg,g,f,min,max,ext_params)
1197 	sg:AddCard(c)
1198 	if Auxiliary.GCheckAdditional and not Auxiliary.GCheckAdditional(sg,c,g) then
1199 		sg:RemoveCard(c)
1200 		return false
1201 	end
1202 	local res=(#sg>=min and #sg<=max and f(sg,table.unpack(ext_params)))
1203 		or (#sg<max and g:IsExists(Auxiliary.CheckGroupRecursive,1,sg,sg,g,f,min,max,ext_params))
1204 	sg:RemoveCard(c)
1205 	return res
1206 end
1207 function Auxiliary.CheckGroupRecursiveCapture(c,sg,g,f,min,max,ext_params)
1208 	sg:AddCard(c)
1209 	if Auxiliary.GCheckAdditional and not Auxiliary.GCheckAdditional(sg,c,g) then
1210 		sg:RemoveCard(c)
1211 		return false
1212 	end
1213 	local res=#sg>=min and #sg<=max and f(sg,table.unpack(ext_params))
1214 	if res then
1215 		Auxiliary.SubGroupCaptured:Clear()
1216 		Auxiliary.SubGroupCaptured:Merge(sg)
1217 	else
1218 		res=#sg<max and g:IsExists(Auxiliary.CheckGroupRecursiveCapture,1,sg,sg,g,f,min,max,ext_params)
1219 	end
1220 	sg:RemoveCard(c)
1221 	return res
1222 end
1223 ---
1224 ---@param g Group
1225 ---@param f function
1226 ---@param min? integer
1227 ---@param max? integer
1228 ---@param ... any
1229 ---@return boolean
1230 function Group.CheckSubGroup(g,f,min,max,...)
1231 	min=min or 1
1232 	max=max or #g
1233 	if min>max then return false end
1234 	local ext_params={...}
1235 	local sg=Duel.GrabSelectedCard()
1236 	if #sg>max or #(g+sg)<min then return false end
1237 	if #sg==max and (not f(sg,...) or Auxiliary.GCheckAdditional and not Auxiliary.GCheckAdditional(sg,nil,g)) then return false end
1238 	if #sg>=min and #sg<=max and f(sg,...) and (not Auxiliary.GCheckAdditional or Auxiliary.GCheckAdditional(sg,nil,g)) then return true end
1239 	local eg=g:Clone()
1240 	for c in Auxiliary.Next(g-sg) do
1241 		if Auxiliary.CheckGroupRecursive(c,sg,eg,f,min,max,ext_params) then return true end
1242 		eg:RemoveCard(c)
1243 	end
1244 	return false
1245 end
1246 ---
1247 ---@param g Group
1248 ---@param tp integer
1249 ---@param f function
1250 ---@param cancelable boolean
1251 ---@param min? integer
1252 ---@param max? integer
1253 ---@param ... any
1254 ---@return Group
1255 function Group.SelectSubGroup(g,tp,f,cancelable,min,max,...)
1256 	Auxiliary.SubGroupCaptured=Group.CreateGroup()
1257 	min=min or 1
1258 	max=max or #g
1259 	local ext_params={...}
1260 	local sg=Group.CreateGroup()
1261 	local fg=Duel.GrabSelectedCard()
1262 	if #fg>max or min>max or #(g+fg)<min then return nil end
1263 	for tc in Auxiliary.Next(fg) do
1264 		fg:SelectUnselect(sg,tp,false,false,min,max)
1265 	end
1266 	sg:Merge(fg)
1267 	local finish=(#sg>=min and #sg<=max and f(sg,...))
1268 	while #sg<max do
1269 		local cg=Group.CreateGroup()
1270 		local eg=g:Clone()
1271 		for c in Auxiliary.Next(g-sg) do
1272 			if not cg:IsContains(c) then
1273 				if Auxiliary.CheckGroupRecursiveCapture(c,sg,eg,f,min,max,ext_params) then
1274 					cg:Merge(Auxiliary.SubGroupCaptured)
1275 				else
1276 					eg:RemoveCard(c)
1277 				end
1278 			end
1279 		end
1280 		cg:Sub(sg)
1281 		finish=(#sg>=min and #sg<=max and f(sg,...))
1282 		if #cg==0 then break end
1283 		local cancel=not finish and cancelable
1284 		local tc=cg:SelectUnselect(sg,tp,finish,cancel,min,max)
1285 		if not tc then break end
1286 		if not fg:IsContains(tc) then
1287 			if not sg:IsContains(tc) then
1288 				sg:AddCard(tc)
1289 				if #sg==max then finish=true end
1290 			else
1291 				sg:RemoveCard(tc)
1292 			end
1293 		elseif cancelable then
1294 			return nil
1295 		end
1296 	end
1297 	if finish then
1298 		return sg
1299 	else
1300 		return nil
1301 	end
1302 end
1303 ---Create a table of filter functions
1304 ---@param f function
1305 ---@param list table
1306 ---@return table
1307 function Auxiliary.CreateChecks(f,list)
1308 	local checks={}
1309 	for i=1,#list do
1310 		checks[i]=function(c) return f(c,list[i]) end
1311 	end
1312 	return checks
1313 end
1314 function Auxiliary.CheckGroupRecursiveEach(c,sg,g,f,checks,ext_params)
1315 	if not checks[1+#sg](c) then
1316 		return false
1317 	end
1318 	sg:AddCard(c)
1319 	if Auxiliary.GCheckAdditional and not Auxiliary.GCheckAdditional(sg,c,g) then
1320 		sg:RemoveCard(c)
1321 		return false
1322 	end
1323 	local res
1324 	if #sg==#checks then
1325 		res=f(sg,table.unpack(ext_params))
1326 	else
1327 		res=g:IsExists(Auxiliary.CheckGroupRecursiveEach,1,sg,sg,g,f,checks,ext_params)
1328 	end
1329 	sg:RemoveCard(c)
1330 	return res
1331 end
1332 ---
1333 ---@param g Group
1334 ---@param checks table
1335 ---@param f? function
1336 ---@param ... any
1337 ---@return boolean
1338 function Group.CheckSubGroupEach(g,checks,f,...)
1339 	if f==nil then f=Auxiliary.TRUE end
1340 	if #g<#checks then return false end
1341 	local ext_params={...}
1342 	local sg=Group.CreateGroup()
1343 	return g:IsExists(Auxiliary.CheckGroupRecursiveEach,1,sg,sg,g,f,checks,ext_params)
1344 end
1345 ---
1346 ---@param g Group
1347 ---@param tp integer
1348 ---@param checks table
1349 ---@param cancelable? boolean
1350 ---@param f? function
1351 ---@param ... any
1352 ---@return Group
1353 function Group.SelectSubGroupEach(g,tp,checks,cancelable,f,...)
1354 	if cancelable==nil then cancelable=false end
1355 	if f==nil then f=Auxiliary.TRUE end
1356 	local ct=#checks
1357 	local ext_params={...}
1358 	local sg=Group.CreateGroup()
1359 	local finish=false
1360 	while #sg<ct do
1361 		local cg=g:Filter(Auxiliary.CheckGroupRecursiveEach,sg,sg,g,f,checks,ext_params)
1362 		if #cg==0 then break end
1363 		local tc=cg:SelectUnselect(sg,tp,false,cancelable,ct,ct)
1364 		if not tc then break end
1365 		if not sg:IsContains(tc) then
1366 			sg:AddCard(tc)
1367 			if #sg==ct then finish=true end
1368 		else
1369 			sg:Clear()
1370 		end
1371 	end
1372 	if finish then
1373 		return sg
1374 	else
1375 		return nil
1376 	end
1377 end
1378 --for effects that player usually select card from field, avoid showing panel
1379 function Auxiliary.SelectCardFromFieldFirst(tp,f,player,s,o,min,max,ex,...)
1380 	local ext_params={...}
1381 	local g=Duel.GetMatchingGroup(f,player,s,o,ex,table.unpack(ext_params))
1382 	local fg=g:Filter(Card.IsOnField,nil)
1383 	g:Sub(fg)
1384 	if #fg>=min and #g>0 then
1385 		local last_hint=Duel.GetLastSelectHint(tp)
1386 		Duel.Hint(HINT_SELECTMSG,tp,HINTMSG_FIELD_FIRST)
1387 		local sg=fg:CancelableSelect(tp,min,max,nil)
1388 		if sg then
1389 			return sg
1390 		else
1391 			Duel.Hint(HINT_SELECTMSG,tp,last_hint)
1392 		end
1393 	end
1394 	return Duel.SelectMatchingCard(tp,f,player,s,o,min,max,ex,table.unpack(ext_params))
1395 end
1396 function Auxiliary.SelectTargetFromFieldFirst(tp,f,player,s,o,min,max,ex,...)
1397 	local ext_params={...}
1398 	local g=Duel.GetMatchingGroup(f,player,s,o,ex,table.unpack(ext_params)):Filter(Card.IsCanBeEffectTarget,nil)
1399 	local fg=g:Filter(Card.IsOnField,nil)
1400 	g:Sub(fg)
1401 	if #fg>=min and #g>0 then
1402 		local last_hint=Duel.GetLastSelectHint(tp)
1403 		Duel.Hint(HINT_SELECTMSG,tp,HINTMSG_FIELD_FIRST)
1404 		local sg=fg:CancelableSelect(tp,min,max,nil)
1405 		if sg then
1406 			Duel.SetTargetCard(sg)
1407 			return sg
1408 		else
1409 			Duel.Hint(HINT_SELECTMSG,tp,last_hint)
1410 		end
1411 	end
1412 	return Duel.SelectTarget(tp,f,player,s,o,min,max,ex,table.unpack(ext_params))
1413 end
1414 --condition of "negate activation and banish"
1415 function Auxiliary.nbcon(tp,re)
1416 	local rc=re:GetHandler()
1417 	return Duel.IsPlayerCanRemove(tp)
1418 		and (not rc:IsRelateToEffect(re) or rc:IsAbleToRemove())
1419 end
1420 function Auxiliary.nbtg(e,tp,eg,ep,ev,re,r,rp,chk)
1421 	if chk==0 then return Auxiliary.nbcon(tp,re) end
1422 	Duel.SetOperationInfo(0,CATEGORY_NEGATE,eg,1,0,0)
1423 	if re:GetHandler():IsRelateToEffect(re) then
1424 		Duel.SetOperationInfo(0,CATEGORY_REMOVE,eg,1,0,0)
1425 	end
1426 	if re:GetActivateLocation()==LOCATION_GRAVE then
1427 		e:SetCategory(e:GetCategory()|CATEGORY_GRAVE_ACTION)
1428 	else
1429 		e:SetCategory(e:GetCategory()&~CATEGORY_GRAVE_ACTION)
1430 	end
1431 end
1432 --condition of "negate activation and return to deck"
1433 function Auxiliary.ndcon(tp,re)
1434 	local rc=re:GetHandler()
1435 	return re:IsHasType(EFFECT_TYPE_ACTIVATE) or not rc:IsRelateToEffect(re) or rc:IsAbleToDeck()
1436 end
1437 --return the global index of the zone in (p,loc,seq)
1438 function Auxiliary.SequenceToGlobal(p,loc,seq)
1439 	if p~=0 and p~=1 then
1440 		return 0
1441 	end
1442 	if loc==LOCATION_MZONE then
1443 		if seq<=6 then
1444 			return 0x0001<<(16*p+seq)
1445 		else
1446 			return 0
1447 		end
1448 	elseif loc == LOCATION_SZONE then
1449 		if seq<=4 then
1450 			return 0x0100<<(16*p+seq)
1451 		else
1452 			return 0
1453 		end
1454 	else
1455 		return 0
1456 	end
1457 end
1458 --use the count limit of Lair of Darkness if the tributes are not selected by Duel.SelectReleaseGroup
1459 function Auxiliary.UseExtraReleaseCount(g,tp)
1460 	local eg=g:Filter(Auxiliary.ExtraReleaseFilter,nil,tp)
1461 	for ec in Auxiliary.Next(eg) do
1462 		local te=ec:IsHasEffect(EFFECT_EXTRA_RELEASE_NONSUM,tp)
1463 		if te then te:UseCountLimit(tp) end
1464 	end
1465 end
1466 function Auxiliary.ExtraReleaseFilter(c,tp)
1467 	return c:IsControler(1-tp) and c:IsHasEffect(EFFECT_EXTRA_RELEASE_NONSUM,tp)
1468 end
1469 --
1470 function Auxiliary.GetCappedLevel(c)
1471 	local lv=c:GetLevel()
1472 	if lv>MAX_PARAMETER then
1473 		return MAX_PARAMETER
1474 	else
1475 		return lv
1476 	end
1477 end
1478 --
1479 function Auxiliary.GetCappedXyzLevel(c)
1480 	local lv=c:GetLevel()
1481 	if lv>MAX_XYZ_LEVEL then
1482 		return MAX_XYZ_LEVEL
1483 	else
1484 		return lv
1485 	end
1486 end
1487 --
1488 function Auxiliary.GetCappedAttack(c)
1489 	local x=c:GetAttack()
1490 	if x>MAX_PARAMETER then
1491 		return MAX_PARAMETER
1492 	else
1493 		return x
1494 	end
1495 end
1496 --when this card is sent to grave, record the reason effect
1497 --to check whether the reason effect do something simultaneously
1498 --so the "while this card is in your GY" condition isn't met
1499 function Auxiliary.AddThisCardInGraveAlreadyCheck(c)
1500 	local e1=Effect.CreateEffect(c)
1501 	e1:SetType(EFFECT_TYPE_SINGLE+EFFECT_TYPE_CONTINUOUS)
1502 	e1:SetCode(EVENT_TO_GRAVE)
1503 	e1:SetCondition(Auxiliary.ThisCardInGraveAlreadyCheckReg)
1504 	c:RegisterEffect(e1)
1505 	return e1
1506 end
1507 function Auxiliary.ThisCardInGraveAlreadyCheckReg(e,tp,eg,ep,ev,re,r,rp)
1508 	--condition of continous effect will be checked before other effects
1509 	if re==nil then return false end
1510 	if e:GetLabelObject()~=nil then return false end
1511 	if (r&REASON_EFFECT)>0 then
1512 		e:SetLabelObject(re)
1513 		local e1=Effect.CreateEffect(e:GetHandler())
1514 		e1:SetType(EFFECT_TYPE_FIELD+EFFECT_TYPE_CONTINUOUS)
1515 		e1:SetCode(EVENT_CHAIN_END)
1516 		e1:SetProperty(EFFECT_FLAG_CANNOT_DISABLE)
1517 		e1:SetOperation(Auxiliary.ThisCardInGraveAlreadyReset1)
1518 		e1:SetLabelObject(e)
1519 		Duel.RegisterEffect(e1,tp)
1520 		local e2=e1:Clone()
1521 		e2:SetCode(EVENT_BREAK_EFFECT)
1522 		e2:SetOperation(Auxiliary.ThisCardInGraveAlreadyReset2)
1523 		e2:SetReset(RESET_CHAIN)
1524 		e2:SetLabelObject(e1)
1525 		Duel.RegisterEffect(e2,tp)
1526 	elseif (r&REASON_MATERIAL)>0 or not re:IsActivated() and (r&REASON_COST)>0 then
1527 		e:SetLabelObject(re)
1528 		local reset_event=EVENT_SPSUMMON
1529 		if re:GetCode()~=EFFECT_SPSUMMON_PROC then reset_event=EVENT_SUMMON end
1530 		local e1=Effect.CreateEffect(e:GetHandler())
1531 		e1:SetType(EFFECT_TYPE_FIELD+EFFECT_TYPE_CONTINUOUS)
1532 		e1:SetCode(reset_event)
1533 		e1:SetProperty(EFFECT_FLAG_CANNOT_DISABLE)
1534 		e1:SetOperation(Auxiliary.ThisCardInGraveAlreadyReset1)
1535 		e1:SetLabelObject(e)
1536 		Duel.RegisterEffect(e1,tp)
1537 	end
1538 	return false
1539 end
1540 function Auxiliary.ThisCardInGraveAlreadyReset1(e)
1541 	--this will run after EVENT_SPSUMMON_SUCCESS
1542 	e:GetLabelObject():SetLabelObject(nil)
1543 	e:Reset()
1544 end
1545 function Auxiliary.ThisCardInGraveAlreadyReset2(e)
1546 	local e1=e:GetLabelObject()
1547 	e1:GetLabelObject():SetLabelObject(nil)
1548 	e1:Reset()
1549 	e:Reset()
1550 end
1551 --Player p place g on the top of Deck in any order
1552 function Auxiliary.PlaceCardsOnDeckTop(p,g,reason)
1553 	if reason==nil then reason=REASON_EFFECT end
1554 	Duel.SendtoDeck(g,nil,SEQ_DECKTOP,reason)
1555 	local rg=Duel.GetOperatedGroup()
1556 	local og=rg:Filter(Card.IsLocation,nil,LOCATION_DECK)
1557 	local ct1=og:FilterCount(Card.IsControler,nil,p)
1558 	local ct2=og:FilterCount(Card.IsControler,nil,1-p)
1559 	if ct1>1 then
1560 		Duel.SortDecktop(p,p,ct1)
1561 	end
1562 	if ct2>1 then
1563 		Duel.SortDecktop(p,1-p,ct2)
1564 	end
1565 	return #rg
1566 end
1567 --Player p place g on the bottom of Deck in any order
1568 function Auxiliary.PlaceCardsOnDeckBottom(p,g,reason)
1569 	if reason==nil then reason=REASON_EFFECT end
1570 	Duel.SendtoDeck(g,nil,SEQ_DECKTOP,reason)
1571 	local rg=Duel.GetOperatedGroup()
1572 	local og=rg:Filter(Card.IsLocation,nil,LOCATION_DECK)
1573 	local ct1=og:FilterCount(Card.IsControler,nil,p)
1574 	local ct2=og:FilterCount(Card.IsControler,nil,1-p)
1575 	if ct1>0 then
1576 		if ct1>1 then
1577 			Duel.SortDecktop(p,p,ct1)
1578 		end
1579 		for i=1,ct1 do
1580 			local tc=Duel.GetDecktopGroup(p,1):GetFirst()
1581 			Duel.MoveSequence(tc,SEQ_DECKBOTTOM)
1582 		end
1583 	end
1584 	if ct2>0 then
1585 		if ct2>1 then
1586 			Duel.SortDecktop(p,1-p,ct2)
1587 		end
1588 		for i=1,ct2 do
1589 			local tc=Duel.GetDecktopGroup(1-p,1):GetFirst()
1590 			Duel.MoveSequence(tc,SEQ_DECKBOTTOM)
1591 		end
1592 	end
1593 	return #rg
1594 end
1595 --The event is triggered multiple times in a chain
1596 --but only 1 event with EVENT_CUSTOM+code will be triggered at EVENT_CHAIN_END, or immediately if not in chain
1597 --NOTE: re,r,rp,ep,ev of that custom event ARE NOT releated to the real event that trigger this custom event
1598 function Auxiliary.RegisterMergedDelayedEvent(c,code,event,g)
1599 	local mt=getmetatable(c)
1600 	if mt[event]==true then return end
1601 	mt[event]=true
1602 	if not g then g=Group.CreateGroup() end
1603 	g:KeepAlive()
1604 	local ge1=Effect.CreateEffect(c)
1605 	ge1:SetType(EFFECT_TYPE_FIELD+EFFECT_TYPE_CONTINUOUS)
1606 	ge1:SetCode(event)
1607 	ge1:SetLabel(code)
1608 	ge1:SetLabelObject(g)
1609 	ge1:SetOperation(Auxiliary.MergedDelayEventCheck1)
1610 	Duel.RegisterEffect(ge1,0)
1611 	local ge2=ge1:Clone()
1612 	ge2:SetCode(EVENT_CHAIN_END)
1613 	ge2:SetOperation(Auxiliary.MergedDelayEventCheck2)
1614 	Duel.RegisterEffect(ge2,0)
1615 end
1616 function Auxiliary.MergedDelayEventCheck1(e,tp,eg,ep,ev,re,r,rp)
1617 	local g=e:GetLabelObject()
1618 	g:Merge(eg)
1619 	if Duel.GetCurrentChain()==0 and not Duel.CheckEvent(EVENT_CHAIN_END) then
1620 		local _eg=g:Clone()
1621 		Duel.RaiseEvent(_eg,EVENT_CUSTOM+e:GetLabel(),re,r,rp,ep,ev)
1622 		g:Clear()
1623 	end
1624 end
1625 function Auxiliary.MergedDelayEventCheck2(e,tp,eg,ep,ev,re,r,rp)
1626 	local g=e:GetLabelObject()
1627 	if #g>0 then
1628 		local _eg=g:Clone()
1629 		Duel.RaiseEvent(_eg,EVENT_CUSTOM+e:GetLabel(),re,r,rp,ep,ev)
1630 		g:Clear()
1631 	end
1632 end
1633 --Once the card has been moved to the public area, it should be listened to again
1634 Auxiliary.merge_single_effect_codes={}
1635 function Auxiliary.RegisterMergedDelayedEvent_ToSingleCard(c,code,events)
1636 	local g=Group.CreateGroup()
1637 	g:KeepAlive()
1638 	local mt=getmetatable(c)
1639 	local seed=0
1640 	if type(events) == "table" then
1641 		for _, event in ipairs(events) do
1642 			seed = seed + event
1643 		end
1644 	else
1645 		seed = events
1646 	end
1647 	while(mt[seed]==true) do
1648 		seed = seed + 1
1649 	end
1650 	mt[seed]=true
1651 	local event_code_single = (code ~ (seed << 16)) | EVENT_CUSTOM
1652 	if type(events) == "table" then
1653 		for _, event in ipairs(events) do
1654 			Auxiliary.RegisterMergedDelayedEvent_ToSingleCard_AddOperation(c,g,event,event_code_single)
1655 		end
1656 	else
1657 		Auxiliary.RegisterMergedDelayedEvent_ToSingleCard_AddOperation(c,g,events,event_code_single)
1658 	end
1659 	--listened to again
1660 	local e3=Effect.CreateEffect(c)
1661 	e3:SetType(EFFECT_TYPE_SINGLE+EFFECT_TYPE_CONTINUOUS)
1662 	e3:SetProperty(EFFECT_FLAG_CANNOT_DISABLE+EFFECT_FLAG_SET_AVAILABLE)
1663 	e3:SetCode(EVENT_MOVE)
1664 	e3:SetLabel(event_code_single)
1665 	e3:SetLabelObject(g)
1666 	e3:SetOperation(Auxiliary.ThisCardMovedToPublicResetCheck_ToSingleCard)
1667 	c:RegisterEffect(e3)
1668 	Auxiliary.merge_single_effect_codes[event_code_single]=g
1669 	--use global effect to raise event for face-down cards
1670 	if not Auxiliary.merge_single_global_check then
1671 		Auxiliary.merge_single_global_check=true
1672 		local ge1=Effect.CreateEffect(c)
1673 		ge1:SetType(EFFECT_TYPE_FIELD+EFFECT_TYPE_CONTINUOUS)
1674 		ge1:SetCode(EVENT_CHAIN_END)
1675 		ge1:SetOperation(Auxiliary.RegisterMergedDelayedEvent_ToSingleCard_RaiseEvent)
1676 		Duel.RegisterEffect(ge1,0)
1677 	end
1678 	return event_code_single
1679 end
1680 function Auxiliary.RegisterMergedDelayedEvent_ToSingleCard_AddOperation(c,g,event,event_code_single)
1681 	local e1=Effect.CreateEffect(c)
1682 	e1:SetType(EFFECT_TYPE_FIELD+EFFECT_TYPE_CONTINUOUS)
1683 	e1:SetCode(event)
1684 	e1:SetProperty(EFFECT_FLAG_CANNOT_DISABLE+EFFECT_FLAG_SET_AVAILABLE)
1685 	e1:SetRange(0xff)
1686 	e1:SetLabel(event_code_single,event)
1687 	e1:SetLabelObject(g)
1688 	e1:SetOperation(Auxiliary.MergedDelayEventCheck1_ToSingleCard)
1689 	c:RegisterEffect(e1)
1690 	local e2=e1:Clone()
1691 	e2:SetCode(EVENT_CHAIN_END)
1692 	e2:SetOperation(Auxiliary.MergedDelayEventCheck2_ToSingleCard)
1693 	c:RegisterEffect(e2)
1694 end
1695 function Auxiliary.ThisCardMovedToPublicResetCheck_ToSingleCard(e,tp,eg,ep,ev,re,r,rp)
1696 	local c=e:GetOwner()
1697 	local g=e:GetLabelObject()
1698 	if c:IsFaceup() or c:IsPublic() then
1699 		g:Clear()
1700 	end
1701 end
1702 function Auxiliary.MergedDelayEventCheck1_ToSingleCard(e,tp,eg,ep,ev,re,r,rp)
1703 	local g=e:GetLabelObject()
1704 	g:Merge(eg)
1705 	local code,event=e:GetLabel()
1706 	local c=e:GetOwner()
1707 	-- clear if the owner card is in the event group
1708 	if eg:IsContains(c) then
1709 		g:Clear()
1710 	end
1711 	if Duel.GetCurrentChain()==0 and #g>0 and not Duel.CheckEvent(EVENT_CHAIN_END) then
1712 		local _eg=g:Clone()
1713 		Duel.RaiseEvent(_eg,code,re,r,rp,ep,ev)
1714 		g:Clear()
1715 	end
1716 end
1717 function Auxiliary.MergedDelayEventCheck2_ToSingleCard(e,tp,eg,ep,ev,re,r,rp)
1718 	local g=e:GetLabelObject()
1719 	if Duel.CheckEvent(EVENT_MOVE) then
1720 		local _,meg=Duel.CheckEvent(EVENT_MOVE,true)
1721 		local c=e:GetOwner()
1722 		if meg:IsContains(c) and (c:IsFaceup() or c:IsPublic()) then
1723 			g:Clear()
1724 		end
1725 	end
1726 	if #g>0 then
1727 		local _eg=g:Clone()
1728 		Duel.RaiseEvent(_eg,e:GetLabel(),re,r,rp,ep,ev)
1729 		g:Clear()
1730 	end
1731 end
1732 function Auxiliary.RegisterMergedDelayedEvent_ToSingleCard_RaiseEvent(e,tp,eg,ep,ev,re,r,rp)
1733 	for code,g in pairs(Auxiliary.merge_single_effect_codes) do
1734 		if #g>0 then
1735 			local _eg=g:Clone()
1736 			Duel.RaiseEvent(_eg,code,re,r,rp,ep,ev)
1737 			g:Clear()
1738 		end
1739 	end
1740 end
1741 --B.E.S. remove counter
1742 function Auxiliary.EnableBESRemove(c)
1743 	local e1=Effect.CreateEffect(c)
1744 	e1:SetDescription(10)
1745 	e1:SetCategory(CATEGORY_DESTROY)
1746 	e1:SetType(EFFECT_TYPE_SINGLE+EFFECT_TYPE_TRIGGER_F)
1747 	e1:SetCode(EVENT_DAMAGE_STEP_END)
1748 	e1:SetRange(LOCATION_MZONE)
1749 	e1:SetCondition(Auxiliary.RemoveCondtion)
1750 	e1:SetTarget(Auxiliary.RemoveTarget)
1751 	e1:SetOperation(Auxiliary.RemoveOperation)
1752 	c:RegisterEffect(e1)
1753 end
1754 function Auxiliary.RemoveCondtion(e,tp,eg,ep,ev,re,r,rp)
1755 	local c=e:GetHandler()
1756 	return c:IsRelateToBattle()
1757 end
1758 function Auxiliary.RemoveTarget(e,tp,eg,ep,ev,re,r,rp,chk)
1759 	if chk==0 then return true end
1760 	if not e:GetHandler():IsCanRemoveCounter(tp,0x1f,1,REASON_EFFECT) then
1761 		Duel.SetOperationInfo(0,CATEGORY_DESTROY,e:GetHandler(),1,0,0)
1762 	end
1763 end
1764 function Auxiliary.RemoveOperation(e,tp,eg,ep,ev,re,r,rp)
1765 	local c=e:GetHandler()
1766 	if c:IsRelateToEffect(e) then
1767 		if c:IsCanRemoveCounter(tp,0x1f,1,REASON_EFFECT) then
1768 			c:RemoveCounter(tp,0x1f,1,REASON_EFFECT)
1769 		else
1770 			Duel.Destroy(c,REASON_EFFECT)
1771 		end
1772 	end
1773 end
1774 --The operation function of "destroy during End Phase"
1775 function Auxiliary.EPDestroyOperation(e,tp,eg,ep,ev,re,r,rp)
1776 	local tc=e:GetLabelObject()
1777 	if Auxiliary.GetValueType(tc)=="Card" or Auxiliary.GetValueType(tc)=="Group" then
1778 		Duel.Destroy(tc,REASON_EFFECT,LOCATION_GRAVE)
1779 	end
1780 end
1781 --
1782 function Auxiliary.NegateSummonCondition()
1783 	return Duel.GetReadyChain()==0
1784 end
1785 ---Check if all cards in g have the same Attribute/Race
1786 ---@param g Group
1787 ---@param f function Like Card.GetAttribute, must return binary value
1788 ---@return boolean
1789 function Auxiliary.SameValueCheck(g,f)
1790 	if #g<=1 then return true end
1791 	if #g==2 then return f(g:GetFirst())&f(g:GetNext())~=0 end
1792 	local tc=g:GetFirst()
1793 	local v=f(tc)
1794 	tc=g:GetNext()
1795 	while tc do
1796 		v=v&f(tc)
1797 		if v==0 then return false end
1798 		tc=g:GetNext()
1799 	end
1800 	return v~=0
1801 end
1802 ---
1803 ---@param tp integer
1804 ---@return boolean
1805 function Auxiliary.IsPlayerCanNormalDraw(tp)
1806 	return Duel.GetDrawCount(tp)>0 and Duel.GetFieldGroupCount(tp,LOCATION_DECK,0)>0
1807 		and Duel.GetFlagEffect(tp,FLAG_ID_NO_NORMAL_DRAW)==0
1808 end
1809 ---
1810 ---@param e Effect
1811 ---@param tp integer
1812 ---@param property? integer
1813 function Auxiliary.GiveUpNormalDraw(e,tp,property)
1814 	property=property or 0
1815 	local c=e:GetHandler()
1816 	local e1=Effect.CreateEffect(c)
1817 	e1:SetType(EFFECT_TYPE_FIELD)
1818 	e1:SetProperty(EFFECT_FLAG_PLAYER_TARGET|property)
1819 	e1:SetCode(EFFECT_DRAW_COUNT)
1820 	e1:SetTargetRange(1,0)
1821 	e1:SetReset(RESET_PHASE+PHASE_DRAW)
1822 	e1:SetValue(0)
1823 	Duel.RegisterEffect(e1,tp)
1824 	Duel.RegisterFlagEffect(tp,FLAG_ID_NO_NORMAL_DRAW,RESET_PHASE+PHASE_DRAW,property,1)
1825 end
1826 ---Add EFFECT_TYPE_ACTIVATE effect to Equip Spell Cards
1827 ---@param c Card
1828 ---@param is_self boolean
1829 ---@param is_opponent boolean
1830 ---@param filter function
1831 ---@param eqlimit function|nil
1832 ---@param pause? boolean
1833 ---@param skip_target? boolean
1834 function Auxiliary.AddEquipSpellEffect(c,is_self,is_opponent,filter,eqlimit,pause,skip_target)
1835 	local value=(type(eqlimit)=="function") and eqlimit or 1
1836 	if pause==nil then pause=false end
1837 	if skip_target==nil then skip_target=false end
1838 	--Activate
1839 	local e1=Effect.CreateEffect(c)
1840 	e1:SetCategory(CATEGORY_EQUIP)
1841 	e1:SetType(EFFECT_TYPE_ACTIVATE)
1842 	e1:SetCode(EVENT_FREE_CHAIN)
1843 	e1:SetProperty(EFFECT_FLAG_CARD_TARGET+EFFECT_FLAG_CONTINUOUS_TARGET)
1844 	if not skip_target then
1845 		e1:SetTarget(Auxiliary.EquipSpellTarget(is_self,is_opponent,filter,eqlimit))
1846 	end
1847 	e1:SetOperation(Auxiliary.EquipSpellOperation(eqlimit))
1848 	if not pause then
1849 		c:RegisterEffect(e1)
1850 	end
1851 	--Equip limit
1852 	local e2=Effect.CreateEffect(c)
1853 	e2:SetType(EFFECT_TYPE_SINGLE)
1854 	e2:SetCode(EFFECT_EQUIP_LIMIT)
1855 	e2:SetProperty(EFFECT_FLAG_CANNOT_DISABLE)
1856 	e2:SetValue(value)
1857 	c:RegisterEffect(e2)
1858 	return e1
1859 end
1860 function Auxiliary.EquipSpellTarget(is_self,is_opponent,filter,eqlimit)
1861 	local loc1=is_self and LOCATION_MZONE or 0
1862 	local loc2=is_opponent and LOCATION_MZONE or 0
1863 	return function(e,tp,eg,ep,ev,re,r,rp,chk,chkc)
1864 		if chkc then return chkc:IsLocation(LOCATION_MZONE) and chkc:IsFaceup() and (not eqlimit or eqlimit(e,chkc)) end
1865 		if chk==0 then return Duel.IsExistingTarget(filter,tp,loc1,loc2,1,nil) end
1866 		Duel.Hint(HINT_SELECTMSG,tp,HINTMSG_EQUIP)
1867 		Duel.SelectTarget(tp,filter,tp,loc1,loc2,1,1,nil)
1868 		Duel.SetOperationInfo(0,CATEGORY_EQUIP,e:GetHandler(),1,0,0)
1869 	end
1870 end
1871 function Auxiliary.EquipSpellOperation(eqlimit)
1872 	return function (e,tp,eg,ep,ev,re,r,rp)
1873 		local c=e:GetHandler()
1874 		local tc=Duel.GetFirstTarget()
1875 		if c:IsRelateToEffect(e) and tc:IsRelateToEffect(e) and tc:IsFaceup() and (not eqlimit or eqlimit(e,tc)) then
1876 			Duel.Equip(tp,c,tc)
1877 		end
1878 	end
1879 end
1880 ---If this face-up card would leave the field, banish it instead.
1881 ---@param c Card
1882 ---@param condition? function
1883 function Auxiliary.AddBanishRedirect(c,condition)
1884 	if type(condition)~="function" then
1885 		condition=Auxiliary.BanishRedirectCondition
1886 	end
1887 	local e1=Effect.CreateEffect(c)
1888 	e1:SetType(EFFECT_TYPE_SINGLE)
1889 	e1:SetCode(EFFECT_LEAVE_FIELD_REDIRECT)
1890 	e1:SetProperty(EFFECT_FLAG_CANNOT_DISABLE+EFFECT_FLAG_CAN_FORBIDDEN)
1891 	e1:SetCondition(condition)
1892 	e1:SetValue(LOCATION_REMOVED)
1893 	c:RegisterEffect(e1)
1894 end
1895 ---
1896 ---@param e Effect
1897 function Auxiliary.BanishRedirectCondition(e)
1898 	return e:GetHandler():IsFaceup()
1899 end
1900 ---Check if c has a equip card equipped by the effect of itself.
1901 ---@param c Card
1902 ---@param id integer
1903 ---@return boolean
1904 function Auxiliary.IsSelfEquip(c,id)
1905 	return c:GetEquipGroup():IsExists(Auxiliary.SelfEquipFilter,1,nil,id)
1906 end
1907 function Auxiliary.SelfEquipFilter(c,id)
1908 	return c:GetFlagEffect(id)>0
1909 end
1910 ---Orcustrated Babel
1911 ---@param c Card
1912 ---@return boolean
1913 function Auxiliary.OrcustratedBabelFilter(c)
1914 	return c:IsOriginalSetCard(0x11b) and
1915 		(c:IsLocation(LOCATION_MZONE) and c:IsAllTypes(TYPE_LINK+TYPE_MONSTER) or c:IsLocation(LOCATION_GRAVE) and c:IsType(TYPE_MONSTER))
1916 end
1917 ---Golden Allure Queen
1918 ---@param c Card
1919 ---@return boolean
1920 function Auxiliary.GoldenAllureQueenFilter(c)
1921 	return c:IsOriginalSetCard(0x3)
1922 end
1923 --The table of all "become quick effects"
1924 Auxiliary.quick_effect_filter={}
1925 Auxiliary.quick_effect_filter[90351981]=Auxiliary.OrcustratedBabelFilter
1926 Auxiliary.quick_effect_filter[95937545]=Auxiliary.GoldenAllureQueenFilter
1927 ---Check if the effect of c becomes a Quick Effect.
1928 ---@param c Card
1929 ---@param tp integer
1930 ---@param code integer
1931 ---@return boolean
1932 function Auxiliary.IsCanBeQuickEffect(c,tp,code)
1933 	local filter=Auxiliary.quick_effect_filter[code]
1934 	return Duel.IsPlayerAffectedByEffect(tp,code)~=nil and filter~=nil and filter(c)
1935 end
1936 --
1937 function Auxiliary.DimensionalFissureTarget(e,c)
1938 	return c:GetOriginalType()&TYPE_MONSTER>0 and not c:IsLocation(LOCATION_OVERLAY) and not c:IsType(TYPE_SPELL+TYPE_TRAP)
1939 end
1940 --
1941 function Auxiliary.MimighoulFlipCondition(e,tp,eg,ep,ev,re,r,rp)
1942 	return Duel.IsMainPhase()
1943 end
1944 ---The name of `c` becomes the original name of `tc`
1945 ---@param c Card
1946 ---@param tc Card
1947 ---@param reset? integer defult: RESET_EVENT+RESETS_STANDARD+RESET_PHASE+PHASE_END
1948 ---@return Effect
1949 function Auxiliary.BecomeOriginalCode(c,tc,reset)
1950 	reset=reset or (RESET_EVENT+RESETS_STANDARD+RESET_PHASE+PHASE_END)
1951 	local code=tc:GetOriginalCodeRule()
1952 	local e1=Effect.CreateEffect(c)
1953 	e1:SetType(EFFECT_TYPE_SINGLE)
1954 	e1:SetCode(EFFECT_CHANGE_CODE)
1955 	e1:SetProperty(EFFECT_FLAG_CANNOT_DISABLE)
1956 	e1:SetValue(code)
1957 	e1:SetReset(reset)
1958 	c:RegisterEffect(e1)
1959 	return e1
1960 end
1961 ---@param category integer
1962 ---@return function
1963 function Auxiliary.EffectCategoryFilter(category)
1964 	---@param e Effect
1965 	return function (e)
1966 		return e:IsHasCategory(category)
1967 	end
1968 end
1969 ---@param flag integer
1970 ---@return function
1971 function Auxiliary.EffectPropertyFilter(flag)
1972 	---@param e Effect
1973 	return function (e)
1974 		return e:IsHasProperty(flag)
1975 	end
1976 end
1977 ---@param flag integer
1978 ---@return function
1979 function Auxiliary.MonsterEffectPropertyFilter(flag)
1980 	---@param e Effect
1981 	return function (e)
1982 		return e:IsHasProperty(flag) and not e:IsHasRange(LOCATION_PZONE)
1983 	end
1984 end
```

## 2. 结构翻译（V2 → 可读 Lua 形）

```lua
function Auxiliary.AND(...)
  local function_list = {...}  -- L98
  return function(...)
  local res = false  -- L100
  for i, f in ipairs(function_list) do  -- L101
    res = f(...)  -- L102
    if not res then  -- L103
      return res  -- L103
    end
  end
  return res  -- L105
end  -- L99
end
```

```lua
function Auxiliary.AddBanishRedirect(c, condition)
  if type(condition) ~= "function" then  -- L1884
    condition = Auxiliary.BanishRedirectCondition  -- L1885
  end
  local e1 = Effect.CreateEffect(c)  -- L1887
  e1:SetType(EFFECT_TYPE_SINGLE)  -- L1888
  e1:SetCode(EFFECT_LEAVE_FIELD_REDIRECT)  -- L1889
  e1:SetProperty(EFFECT_FLAG_CANNOT_DISABLE + EFFECT_FLAG_CAN_FORBIDDEN)  -- L1890
  e1:SetCondition(condition)  -- L1891
  e1:SetValue(LOCATION_REMOVED)  -- L1892
  c:RegisterEffect(e1)  -- L1893
end
```

```lua
function Auxiliary.AddCodeList(c, ...)
  if c:IsStatus(STATUS_COPYING_EFFECT) then  -- L534
    return  -- L534
  end
  if c.card_code_list == nil then  -- L535
    local mt = getmetatable(c)  -- L536
    mt.card_code_list = {}  -- L537
    for _, code in ipairs({...}) do  -- L538
      mt.card_code_list[code] = true  -- L539
    end
  else
    for _, code in ipairs({...}) do  -- L542
      c.card_code_list[code] = true  -- L543
    end
  end
end
```

```lua
function Auxiliary.AddDrytronSpSummonEffect(c, func)
  local e1 = Effect.CreateEffect(c)  -- L1000
  e1:SetType(EFFECT_TYPE_IGNITION)  -- L1001
  e1:SetRange(LOCATION_HAND + LOCATION_GRAVE)  -- L1002
  e1:SetCost(Auxiliary.DrytronSpSummonCost)  -- L1003
  e1:SetTarget(Auxiliary.DrytronSpSummonTarget)  -- L1004
  e1:SetOperation(Auxiliary.DrytronSpSummonOperation(func))  -- L1005
  c:RegisterEffect(e1)  -- L1006
  Duel.AddCustomActivityCounter(97148796, ACTIVITY_SPSUMMON, Auxiliary.DrytronCounterFilter)  -- L1007
  return e1  -- L1008
end
```

```lua
function Auxiliary.AddEquipSpellEffect(c, is_self, is_opponent, filter, eqlimit, pause, skip_target)
  local value = (type(eqlimit) == "function") and eqlimit or 1  -- L1835
  if pause == nil then  -- L1836
    pause = false  -- L1836
  end
  if skip_target == nil then  -- L1837
    skip_target = false  -- L1837
  end
  local e1 = Effect.CreateEffect(c)  -- L1839
  e1:SetCategory(CATEGORY_EQUIP)  -- L1840
  e1:SetType(EFFECT_TYPE_ACTIVATE)  -- L1841
  e1:SetCode(EVENT_FREE_CHAIN)  -- L1842
  e1:SetProperty(EFFECT_FLAG_CARD_TARGET + EFFECT_FLAG_CONTINUOUS_TARGET)  -- L1843
  if not skip_target then  -- L1844
    e1:SetTarget(Auxiliary.EquipSpellTarget(is_self, is_opponent, filter, eqlimit))  -- L1845
  end
  e1:SetOperation(Auxiliary.EquipSpellOperation(eqlimit))  -- L1847
  if not pause then  -- L1848
    c:RegisterEffect(e1)  -- L1849
  end
  local e2 = Effect.CreateEffect(c)  -- L1852
  e2:SetType(EFFECT_TYPE_SINGLE)  -- L1853
  e2:SetCode(EFFECT_EQUIP_LIMIT)  -- L1854
  e2:SetProperty(EFFECT_FLAG_CANNOT_DISABLE)  -- L1855
  e2:SetValue(value)  -- L1856
  c:RegisterEffect(e2)  -- L1857
  return e1  -- L1858
end
```

```lua
function Auxiliary.AddMaterialCodeList(c, ...)
  if c:IsStatus(STATUS_COPYING_EFFECT) then  -- L499
    return  -- L499
  end
  local mat = {}  -- L500
  for _, code in ipairs({...}) do  -- L501
    mat[code] = true  -- L502
  end
  if c.material == nil then  -- L504
    local mt = getmetatable(c)  -- L505
    mt.material = mat  -- L506
  end
  for index, _ in pairs(mat) do  -- L508
    Auxiliary.AddCodeList(c, index)  -- L509
  end
end
```

```lua
function Auxiliary.AddSetNameMonsterList(c, ...)
  if c:IsStatus(STATUS_COPYING_EFFECT) then  -- L554
    return  -- L554
  end
  if c.setcode_monster_list == nil then  -- L555
    local mt = getmetatable(c)  -- L556
    mt.setcode_monster_list = {}  -- L557
    for i, scode in ipairs({...}) do  -- L558
      mt.setcode_monster_list[i] = scode  -- L559
    end
  else
    for i, scode in ipairs({...}) do  -- L562
      c.setcode_monster_list[i] = scode  -- L563
    end
  end
end
```

```lua
function Auxiliary.AddThisCardInGraveAlreadyCheck(c)
  local e1 = Effect.CreateEffect(c)  -- L1500
  e1:SetType(EFFECT_TYPE_SINGLE + EFFECT_TYPE_CONTINUOUS)  -- L1501
  e1:SetCode(EVENT_TO_GRAVE)  -- L1502
  e1:SetCondition(Auxiliary.ThisCardInGraveAlreadyCheckReg)  -- L1503
  c:RegisterEffect(e1)  -- L1504
  return e1  -- L1505
end
```

```lua
function Auxiliary.AddUrsarcticSpSummonEffect(c)
  local e1 = Effect.CreateEffect(c)  -- L939
  e1:SetCategory(CATEGORY_SPECIAL_SUMMON)  -- L940
  e1:SetType(EFFECT_TYPE_QUICK_O)  -- L941
  e1:SetCode(EVENT_FREE_CHAIN)  -- L942
  e1:SetRange(LOCATION_HAND)  -- L943
  e1:SetHintTiming(0, TIMINGS_CHECK_MONSTER + TIMING_MAIN_END)  -- L944
  e1:SetCondition(Auxiliary.UrsarcticSpSummonCondition)  -- L945
  e1:SetCost(Auxiliary.UrsarcticSpSummonCost)  -- L946
  e1:SetTarget(Auxiliary.UrsarcticSpSummonTarget)  -- L947
  e1:SetOperation(Auxiliary.UrsarcticSpSummonOperation)  -- L948
  c:RegisterEffect(e1)  -- L949
  return e1  -- L950
end
```

```lua
function Auxiliary.AdjacentFilter(c, i, j)
  local row, column = Auxiliary.GetFieldIndex(c)  -- L682
  if row < 0 or column < 0 then  -- L683
    return false  -- L684
  end
  return (row == i and math.abs(column - j) == 1) or (math.abs(row - i) == 1 and column == j)  -- L686
end
```

```lua
function Auxiliary.ArcanaCoinOperation(e, tp, eg, ep, ev, re, r, rp)
  local c = e:GetHandler()  -- L286
  local res = 0  -- L287
  local toss = false  -- L288
  if Duel.IsPlayerAffectedByEffect(tp, 73206827) then  -- L289
    res = 1 - Duel.SelectOption(tp, 60, 61)  -- L290
  else
    res = Duel.TossCoin(tp, 1)  -- L292
    toss = true  -- L293
  end
  if not c:IsRelateToEffect(e) or c:IsFacedown() then  -- L295
    return  -- L295
  end
  if toss then  -- L296
    c:RegisterFlagEffect(FLAG_ID_REVERSAL_OF_FATE, RESET_EVENT + RESETS_STANDARD, 0, 1)  -- L297
  end
  c:RegisterFlagEffect(FLAG_ID_ARCANA_COIN, RESET_EVENT + RESETS_STANDARD, EFFECT_FLAG_CLIENT_HINT, 1, res, 63 - res)  -- L299
end
```

```lua
function Auxiliary.ArcanaCoinTarget(e, tp, eg, ep, ev, re, r, rp, chk)
  if chk == 0 then  -- L282
    return true  -- L282
  end
  Duel.SetOperationInfo(0, CATEGORY_COIN, nil, 0, tp, 1)  -- L283
end
```

```lua
function Auxiliary.ArcanaCondition(e)
  return e:GetHandler():GetFlagEffect(FLAG_ID_ARCANA_COIN) > 0  -- L305
end
```

```lua
function Auxiliary.AtkEqualsDef(c)
  if not c:IsType(TYPE_MONSTER) or c:IsType(TYPE_LINK) then  -- L1116
    return false  -- L1116
  end
  if c:GetAttack() ~= c:GetDefense() then  -- L1117
    return false  -- L1117
  end
  return c:IsLocation(LOCATION_MZONE) or c:GetTextAttack() >= 0 and c:GetTextDefense() >= 0  -- L1118
end
```

```lua
function Auxiliary.BanishRedirectCondition(e)
  return e:GetHandler():IsFaceup()  -- L1898
end
```

```lua
function Auxiliary.BecomeOriginalCode(c, tc, reset)
  reset = reset or (RESET_EVENT + RESETS_STANDARD + RESET_PHASE + PHASE_END)  -- L1950
  local code = tc:GetOriginalCodeRule()  -- L1951
  local e1 = Effect.CreateEffect(c)  -- L1952
  e1:SetType(EFFECT_TYPE_SINGLE)  -- L1953
  e1:SetCode(EFFECT_CHANGE_CODE)  -- L1954
  e1:SetProperty(EFFECT_FLAG_CANNOT_DISABLE)  -- L1955
  e1:SetValue(code)  -- L1956
  e1:SetReset(reset)  -- L1957
  c:RegisterEffect(e1)  -- L1958
  return e1  -- L1959
end
```

```lua
function Auxiliary.BeginPuzzle(effect)
  local e1 = Effect.GlobalEffect()  -- L125
  e1:SetType(EFFECT_TYPE_FIELD + EFFECT_TYPE_CONTINUOUS)  -- L126
  e1:SetCode(EVENT_TURN_END)  -- L127
  e1:SetCountLimit(1)  -- L128
  e1:SetOperation(Auxiliary.PuzzleOp)  -- L129
  Duel.RegisterEffect(e1, 0)  -- L130
  local e2 = Effect.GlobalEffect()  -- L131
  e2:SetType(EFFECT_TYPE_FIELD)  -- L132
  e2:SetProperty(EFFECT_FLAG_PLAYER_TARGET)  -- L133
  e2:SetCode(EFFECT_SKIP_DP)  -- L134
  e2:SetTargetRange(1, 0)  -- L135
  Duel.RegisterEffect(e2, 0)  -- L136
  local e3 = Effect.GlobalEffect()  -- L137
  e3:SetType(EFFECT_TYPE_FIELD)  -- L138
  e3:SetProperty(EFFECT_FLAG_PLAYER_TARGET)  -- L139
  e3:SetCode(EFFECT_SKIP_SP)  -- L140
  e3:SetTargetRange(1, 0)  -- L141
  Duel.RegisterEffect(e3, 0)  -- L142
end
```

```lua
function Auxiliary.ChangeBattleDamage(player, value)
  return function(e, damp)
  if player == 0 then  -- L728
    if e:GetOwnerPlayer() == damp then  -- L729
      return value  -- L730
    else
      return -1  -- L732
    end
  elseif player == 1 then  -- L728
    if e:GetOwnerPlayer() == 1 - damp then  -- L735
      return value  -- L736
    else
      return -1  -- L738
    end
  end
end  -- L727
end
```

```lua
function Auxiliary.CheckGroupRecursive(c, sg, g, f, min, max, ext_params)
  sg:AddCard(c)  -- L1197
  if Auxiliary.GCheckAdditional and not Auxiliary.GCheckAdditional(sg, c, g) then  -- L1198
    sg:RemoveCard(c)  -- L1199
    return false  -- L1200
  end
  local res = (#sg >= min and #sg <= max and f(sg, table.unpack(ext_params))) or (#sg < max and g:IsExists(Auxiliary.CheckGroupRecursive, 1, sg, sg, g, f, min, max, ext_params))  -- L1202
  sg:RemoveCard(c)  -- L1204
  return res  -- L1205
end
```

```lua
function Auxiliary.CheckGroupRecursiveCapture(c, sg, g, f, min, max, ext_params)
  sg:AddCard(c)  -- L1208
  if Auxiliary.GCheckAdditional and not Auxiliary.GCheckAdditional(sg, c, g) then  -- L1209
    sg:RemoveCard(c)  -- L1210
    return false  -- L1211
  end
  local res = #sg >= min and #sg <= max and f(sg, table.unpack(ext_params))  -- L1213
  if res then  -- L1214
    Auxiliary.SubGroupCaptured:Clear()  -- L1215
    Auxiliary.SubGroupCaptured:Merge(sg)  -- L1216
  else
    res = #sg < max and g:IsExists(Auxiliary.CheckGroupRecursiveCapture, 1, sg, sg, g, f, min, max, ext_params)  -- L1218
  end
  sg:RemoveCard(c)  -- L1220
  return res  -- L1221
end
```

```lua
function Auxiliary.CheckGroupRecursiveEach(c, sg, g, f, checks, ext_params)
  if not checks[1 + #sg](c) then  -- L1315
    return false  -- L1316
  end
  sg:AddCard(c)  -- L1318
  if Auxiliary.GCheckAdditional and not Auxiliary.GCheckAdditional(sg, c, g) then  -- L1319
    sg:RemoveCard(c)  -- L1320
    return false  -- L1321
  end
  local res  -- L1323
  if #sg == #checks then  -- L1324
    res = f(sg, table.unpack(ext_params))  -- L1325
  else
    res = g:IsExists(Auxiliary.CheckGroupRecursiveEach, 1, sg, sg, g, f, checks, ext_params)  -- L1327
  end
  sg:RemoveCard(c)  -- L1329
  return res  -- L1330
end
```

```lua
function Auxiliary.CheckUnionEquip(uc, tc, exclude_modern_count)
  local modern_count, old_count = tc:GetUnionCount()  -- L336
  if exclude_modern_count then  -- L337
    modern_count = modern_count - exclude_modern_count  -- L337
  end
  if uc.old_union then  -- L338
    return modern_count == 0  -- L338
  else
    return old_count == 0  -- L339
  end
end
```

```lua
function Auxiliary.CreateChecks(f, list)
  local checks = {}  -- L1308
  for i = 1, #list do  -- L1309
    checks[i] = function(c)
  return f(c, list[i])  -- L1310
end  -- L1310
  end
  return checks  -- L1312
end
```

```lua
function Auxiliary.CreateMaterialReasonCardRelation(c, te)
  local e1 = Effect.CreateEffect(c)  -- L860
  e1:SetType(EFFECT_TYPE_SINGLE + EFFECT_TYPE_CONTINUOUS)  -- L861
  e1:SetCode(EVENT_BE_MATERIAL)  -- L862
  e1:SetProperty(EFFECT_FLAG_CANNOT_DISABLE)  -- L863
  e1:SetOperation(Auxiliary.MaterialReasonCardReg)  -- L864
  e1:SetLabelObject(te)  -- L865
  c:RegisterEffect(e1)  -- L866
end
```

```lua
function Auxiliary.DimensionalFissureTarget(e, c)
  return c:GetOriginalType() & TYPE_MONSTER > 0 and not c:IsLocation(LOCATION_OVERLAY) and not c:IsType(TYPE_SPELL + TYPE_TRAP)  -- L1938
end
```

```lua
function Auxiliary.DragonXyzSpSummonType(c)
  return c:GetOriginalCode() == 55735315  -- L1087
end
```

```lua
function Auxiliary.DrytronCostFilter(c, tp)
  return (c:IsSetCard(340) or c:IsType(TYPE_RITUAL)) and c:IsType(TYPE_MONSTER) and Duel.GetMZoneCount(tp, c) > 0 and (c:IsControler(tp) or c:IsFaceup())  -- L1014
end
```

```lua
function Auxiliary.DrytronCounterFilter(c)
  return not c:IsSummonableCard()  -- L1011
end
```

```lua
function Auxiliary.DrytronExtraCostFilter(c, tp)
  return c:IsAbleToRemove() and c:IsHasEffect(89771220, tp)  -- L1018
end
```

```lua
function Auxiliary.DrytronSpSummonCost(e, tp, eg, ep, ev, re, r, rp, chk)
  e:SetLabel(100)  -- L1021
  local g1 = Duel.GetReleaseGroup(tp, true):Filter(Auxiliary.DrytronCostFilter, e:GetHandler(), tp)  -- L1022
  local g2 = Duel.GetMatchingGroup(Auxiliary.DrytronExtraCostFilter, tp, LOCATION_GRAVE, 0, nil, tp)  -- L1023
  g1:Merge(g2)  -- L1024
  if chk == 0 then  -- L1025
    return #g1 > 0 and Duel.GetCustomActivityCount(97148796, tp, ACTIVITY_SPSUMMON) == 0  -- L1025
  end
  local e1 = Effect.CreateEffect(e:GetHandler())  -- L1026
  e1:SetType(EFFECT_TYPE_FIELD)  -- L1027
  e1:SetCode(EFFECT_CANNOT_SPECIAL_SUMMON)  -- L1028
  e1:SetProperty(EFFECT_FLAG_PLAYER_TARGET + EFFECT_FLAG_OATH)  -- L1029
  e1:SetTargetRange(1, 0)  -- L1030
  e1:SetTarget(Auxiliary.DrytronSpSummonLimit)  -- L1031
  e1:SetReset(RESET_PHASE + PHASE_END)  -- L1032
  Duel.RegisterEffect(e1, tp)  -- L1033
  local e2 = Effect.CreateEffect(e:GetHandler())  -- L1035
  e2:SetType(EFFECT_TYPE_FIELD)  -- L1036
  e2:SetCode(97148796)  -- L1037
  e2:SetProperty(EFFECT_FLAG_PLAYER_TARGET + EFFECT_FLAG_OATH)  -- L1038
  e2:SetTargetRange(1, 0)  -- L1039
  e2:SetReset(RESET_PHASE + PHASE_END)  -- L1040
  Duel.RegisterEffect(e2, tp)  -- L1041
  Duel.Hint(HINT_SELECTMSG, tp, HINTMSG_RELEASE)  -- L1042
  local rg = g1:Select(tp, 1, 1, nil)  -- L1043
  local tc = rg:GetFirst()  -- L1044
  local te = tc:IsHasEffect(89771220, tp)  -- L1045
  if te then  -- L1046
    te:UseCountLimit(tp)  -- L1047
    Duel.Remove(tc, POS_FACEUP, REASON_EFFECT + REASON_REPLACE)  -- L1048
  else
    Auxiliary.UseExtraReleaseCount(rg, tp)  -- L1050
    Duel.Release(tc, REASON_COST)  -- L1051
  end
end
```

```lua
function Auxiliary.DrytronSpSummonLimit(e, c, sump, sumtype, sumpos, targetp, se)
  return c:IsSummonableCard() and c:GetOriginalType() & (TYPE_SPELL | TYPE_TRAP | TYPE_TRAPMONSTER) == 0  -- L1055
end
```

```lua
function Auxiliary.DrytronSpSummonOperation(func)
  return function(e, tp, eg, ep, ev, re, r, rp)
  local c = e:GetHandler()  -- L1068
  if not c:IsRelateToEffect(e) then  -- L1069
    return  -- L1069
  end
  if Duel.SpecialSummon(c, 0, tp, tp, false, true, POS_FACEUP_DEFENSE) ~= 0 then  -- L1070
    c:CompleteProcedure()  -- L1071
    func(e, tp)  -- L1072
  end
end  -- L1067
end
```

```lua
function Auxiliary.DrytronSpSummonTarget(e, tp, eg, ep, ev, re, r, rp, chk)
  local res = e:GetLabel() == 100 or Duel.GetLocationCount(tp, LOCATION_MZONE) > 0  -- L1058
  if chk == 0 then  -- L1059
    e:SetLabel(0)  -- L1060
    return res and e:GetHandler():IsCanBeSpecialSummoned(e, 0, tp, false, true, POS_FACEUP_DEFENSE)  -- L1061
  end
  e:SetLabel(0)  -- L1063
  Duel.SetOperationInfo(0, CATEGORY_SPECIAL_SUMMON, e:GetHandler(), 1, 0, 0)  -- L1064
end
```

```lua
function Auxiliary.DrytronSpSummonType(c)
  return c:IsType(TYPE_SPSUMMON)  -- L1080
end
```

```lua
function Auxiliary.EPDestroyOperation(e, tp, eg, ep, ev, re, r, rp)
  local tc = e:GetLabelObject()  -- L1776
  if Auxiliary.GetValueType(tc) == "Card" or Auxiliary.GetValueType(tc) == "Group" then  -- L1777
    Duel.Destroy(tc, REASON_EFFECT, LOCATION_GRAVE)  -- L1778
  end
end
```

```lua
function Auxiliary.EffectCategoryFilter(category)
  return function(e)
  return e:IsHasCategory(category)  -- L1966
end  -- L1965
end
```

```lua
function Auxiliary.EffectPropertyFilter(flag)
  return function(e)
  return e:IsHasProperty(flag)  -- L1974
end  -- L1973
end
```

```lua
function Auxiliary.EnableArcanaCoin(c, event1, ...)
  local e1 = Effect.CreateEffect(c)  -- L267
  e1:SetDescription(1623)  -- L268
  e1:SetCategory(CATEGORY_COIN)  -- L269
  e1:SetType(EFFECT_TYPE_SINGLE + EFFECT_TYPE_TRIGGER_F)  -- L270
  e1:SetCode(event1)  -- L271
  e1:SetTarget(Auxiliary.ArcanaCoinTarget)  -- L272
  e1:SetOperation(Auxiliary.ArcanaCoinOperation)  -- L273
  c:RegisterEffect(e1)  -- L274
  for _, event in ipairs({...}) do  -- L275
    local e2 = e1:Clone()  -- L276
    e2:SetCode(event)  -- L277
    c:RegisterEffect(e2)  -- L278
  end
end
```

```lua
function Auxiliary.EnableBESRemove(c)
  local e1 = Effect.CreateEffect(c)  -- L1743
  e1:SetDescription(10)  -- L1744
  e1:SetCategory(CATEGORY_DESTROY)  -- L1745
  e1:SetType(EFFECT_TYPE_SINGLE + EFFECT_TYPE_TRIGGER_F)  -- L1746
  e1:SetCode(EVENT_DAMAGE_STEP_END)  -- L1747
  e1:SetRange(LOCATION_MZONE)  -- L1748
  e1:SetCondition(Auxiliary.RemoveCondtion)  -- L1749
  e1:SetTarget(Auxiliary.RemoveTarget)  -- L1750
  e1:SetOperation(Auxiliary.RemoveOperation)  -- L1751
  c:RegisterEffect(e1)  -- L1752
end
```

```lua
function Auxiliary.EnableChangeCode(c, code, location, condition)
  Auxiliary.AddCodeList(c, code)  -- L434
  local loc = c:GetOriginalType() & TYPE_MONSTER ~= 0 and LOCATION_MZONE or LOCATION_SZONE  -- L435
  loc = location or loc  -- L436
  if condition == nil then  -- L437
    condition = Auxiliary.TRUE  -- L437
  end
  local e1 = Effect.CreateEffect(c)  -- L438
  e1:SetType(EFFECT_TYPE_SINGLE)  -- L439
  e1:SetProperty(EFFECT_FLAG_SINGLE_RANGE)  -- L440
  e1:SetCode(EFFECT_CHANGE_CODE)  -- L441
  e1:SetRange(loc)  -- L442
  e1:SetCondition(condition)  -- L443
  e1:SetValue(code)  -- L444
  c:RegisterEffect(e1)  -- L445
  return e1  -- L446
end
```

```lua
function Auxiliary.EnableExtraDeckSummonCountLimit()
  if Auxiliary.ExtraDeckSummonCountLimit ~= nil then  -- L483
    return  -- L483
  end
  Auxiliary.ExtraDeckSummonCountLimit = {}  -- L484
  Auxiliary.ExtraDeckSummonCountLimit[0] = 1  -- L485
  Auxiliary.ExtraDeckSummonCountLimit[1] = 1  -- L486
  local ge1 = Effect.GlobalEffect()  -- L487
  ge1:SetType(EFFECT_TYPE_CONTINUOUS + EFFECT_TYPE_FIELD)  -- L488
  ge1:SetCode(EVENT_PHASE_START + PHASE_DRAW)  -- L489
  ge1:SetOperation(Auxiliary.ExtraDeckSummonCountLimitReset)  -- L490
  Duel.RegisterEffect(ge1, 0)  -- L491
end
```

```lua
function Auxiliary.EnableNeosReturn(c, operation, set_category)
  local e1 = Effect.CreateEffect(c)  -- L224
  e1:SetDescription(1193)  -- L225
  e1:SetCategory(CATEGORY_TODECK)  -- L226
  e1:SetType(EFFECT_TYPE_FIELD + EFFECT_TYPE_TRIGGER_F)  -- L227
  e1:SetCode(EVENT_PHASE + PHASE_END)  -- L228
  e1:SetRange(LOCATION_MZONE)  -- L229
  e1:SetCountLimit(1)  -- L230
  e1:SetCondition(Auxiliary.NeosReturnConditionForced)  -- L231
  e1:SetTarget(Auxiliary.NeosReturnTargetForced(set_category))  -- L232
  e1:SetOperation(operation)  -- L233
  c:RegisterEffect(e1)  -- L234
  local e2 = e1:Clone()  -- L235
  e2:SetType(EFFECT_TYPE_FIELD + EFFECT_TYPE_TRIGGER_O)  -- L236
  e2:SetCondition(Auxiliary.NeosReturnConditionOptional)  -- L237
  e2:SetTarget(Auxiliary.NeosReturnTargetOptional(set_category))  -- L238
  c:RegisterEffect(e2)  -- L239
  return e1, e2  -- L240
end
```

```lua
function Auxiliary.EnableSpiritReturn(c, event1, ...)
  local e1 = Effect.CreateEffect(c)  -- L168
  e1:SetType(EFFECT_TYPE_SINGLE + EFFECT_TYPE_CONTINUOUS)  -- L169
  e1:SetCode(event1)  -- L170
  e1:SetProperty(EFFECT_FLAG_CANNOT_DISABLE)  -- L171
  e1:SetOperation(Auxiliary.SpiritReturnReg)  -- L172
  c:RegisterEffect(e1)  -- L173
  for i, event in ipairs({...}) do  -- L174
    local e2 = e1:Clone()  -- L175
    e2:SetCode(event)  -- L176
    c:RegisterEffect(e2)  -- L177
  end
end
```

```lua
function Auxiliary.EnableUnionAttribute(c, filter)
  local equip_limit = Auxiliary.UnionEquipLimit(filter)  -- L349
  local e1 = Effect.CreateEffect(c)  -- L351
  e1:SetType(EFFECT_TYPE_EQUIP)  -- L352
  e1:SetProperty(EFFECT_FLAG_IGNORE_IMMUNE)  -- L353
  e1:SetCode(EFFECT_DESTROY_SUBSTITUTE)  -- L354
  e1:SetValue(Auxiliary.UnionReplaceFilter)  -- L355
  c:RegisterEffect(e1)  -- L356
  local e2 = Effect.CreateEffect(c)  -- L358
  e2:SetType(EFFECT_TYPE_SINGLE)  -- L359
  e2:SetCode(EFFECT_UNION_LIMIT)  -- L360
  e2:SetProperty(EFFECT_FLAG_CANNOT_DISABLE)  -- L361
  e2:SetValue(equip_limit)  -- L362
  c:RegisterEffect(e2)  -- L363
  local equip_filter = Auxiliary.UnionEquipFilter(filter)  -- L365
  local e3 = Effect.CreateEffect(c)  -- L366
  e3:SetDescription(1068)  -- L367
  e3:SetProperty(EFFECT_FLAG_CARD_TARGET)  -- L368
  e3:SetCategory(CATEGORY_EQUIP)  -- L369
  e3:SetType(EFFECT_TYPE_IGNITION)  -- L370
  e3:SetRange(LOCATION_MZONE)  -- L371
  e3:SetTarget(Auxiliary.UnionEquipTarget(equip_filter))  -- L372
  e3:SetOperation(Auxiliary.UnionEquipOperation(equip_filter))  -- L373
  c:RegisterEffect(e3)  -- L374
  local e4 = Effect.CreateEffect(c)  -- L376
  e4:SetDescription(1152)  -- L377
  e4:SetCategory(CATEGORY_SPECIAL_SUMMON)  -- L378
  e4:SetType(EFFECT_TYPE_IGNITION)  -- L379
  e4:SetRange(LOCATION_SZONE)  -- L380
  e4:SetTarget(Auxiliary.UnionUnequipTarget)  -- L381
  e4:SetOperation(Auxiliary.UnionUnequipOperation)  -- L382
  c:RegisterEffect(e4)  -- L383
end
```

```lua
function Auxiliary.EquipSpellOperation(eqlimit)
  return function(e, tp, eg, ep, ev, re, r, rp)
  local c = e:GetHandler()  -- L1873
  local tc = Duel.GetFirstTarget()  -- L1874
  if c:IsRelateToEffect(e) and tc:IsRelateToEffect(e) and tc:IsFaceup() and (not eqlimit or eqlimit(e, tc)) then  -- L1875
    Duel.Equip(tp, c, tc)  -- L1876
  end
end  -- L1872
end
```

```lua
function Auxiliary.EquipSpellTarget(is_self, is_opponent, filter, eqlimit)
  local loc1 = is_self and LOCATION_MZONE or 0  -- L1861
  local loc2 = is_opponent and LOCATION_MZONE or 0  -- L1862
  return function(e, tp, eg, ep, ev, re, r, rp, chk, chkc)
  if chkc then  -- L1864
    return chkc:IsLocation(LOCATION_MZONE) and chkc:IsFaceup() and (not eqlimit or eqlimit(e, chkc))  -- L1864
  end
  if chk == 0 then  -- L1865
    return Duel.IsExistingTarget(filter, tp, loc1, loc2, 1, nil)  -- L1865
  end
  Duel.Hint(HINT_SELECTMSG, tp, HINTMSG_EQUIP)  -- L1866
  Duel.SelectTarget(tp, filter, tp, loc1, loc2, 1, 1, nil)  -- L1867
  Duel.SetOperationInfo(0, CATEGORY_EQUIP, e:GetHandler(), 1, 0, 0)  -- L1868
end  -- L1863
end
```

```lua
function Auxiliary.ExceptThisCard(e)
  local c = e:GetHandler()  -- L1177
  if c:IsRelateToChain() then  -- L1178
    return c  -- L1178
  else
    return nil  -- L1178
  end
end
```

```lua
function Auxiliary.ExtraDeckSummonCountLimitReset()
  Auxiliary.ExtraDeckSummonCountLimit[0] = 1  -- L494
  Auxiliary.ExtraDeckSummonCountLimit[1] = 1  -- L495
end
```

```lua
function Auxiliary.ExtraReleaseFilter(c, tp)
  return c:IsControler(1 - tp) and c:IsHasEffect(EFFECT_EXTRA_RELEASE_NONSUM, tp)  -- L1467
end
```

```lua
function Auxiliary.FALSE()
  return false  -- L95
end
```

```lua
function Auxiliary.FilterBoolFunction(f, ...)
  local ext_params = {...}  -- L467
  return function(target)
  return f(target, table.unpack(ext_params))  -- L469
end  -- L468
end
```

```lua
function Auxiliary.FilterEqualFunction(f, value, ...)
  local ext_params = {...}  -- L461
  return function(target)
  return f(target, table.unpack(ext_params)) == value  -- L463
end  -- L462
end
```

```lua
function Auxiliary.GetAdjacentGroup(tp, location1, location2, i, j)
  return Duel.GetMatchingGroup(Auxiliary.AdjacentFilter, tp, location1, location2, nil, i, j)  -- L696
end
```

```lua
function Auxiliary.GetAttributeCount(g)
  if #g == 0 then  -- L585
    return 0  -- L585
  end
  local att = 0  -- L586
  for tc in Auxiliary.Next(g) do  -- L587
    att = att | tc:GetAttribute()  -- L588
  end
  local ct = 0  -- L590
  while att ~= 0 do  -- L591
    if att & 1 ~= 0 then  -- L592
      ct = ct + 1  -- L592
    end
    att = att >> 1  -- L593
  end
  return ct  -- L595
end
```

```lua
function Auxiliary.GetCappedAttack(c)
  local x = c:GetAttack()  -- L1489
  if x > MAX_PARAMETER then  -- L1490
    return MAX_PARAMETER  -- L1491
  else
    return x  -- L1493
  end
end
```

```lua
function Auxiliary.GetCappedLevel(c)
  local lv = c:GetLevel()  -- L1471
  if lv > MAX_PARAMETER then  -- L1472
    return MAX_PARAMETER  -- L1473
  else
    return lv  -- L1475
  end
end
```

```lua
function Auxiliary.GetCappedXyzLevel(c)
  local lv = c:GetLevel()  -- L1480
  if lv > MAX_XYZ_LEVEL then  -- L1481
    return MAX_XYZ_LEVEL  -- L1482
  else
    return lv  -- L1484
  end
end
```

```lua
function Auxiliary.GetColumn(c, p)
  p = p or 0  -- L703
  local cp = c:GetControler()  -- L704
  local loc = c:GetLocation()  -- L705
  local seq = c:GetSequence()  -- L706
  local column = Auxiliary.GetGlobalColumn(cp, loc, seq)  -- L707
  if column < 0 then  -- L708
    return NULL_VALUE  -- L709
  end
  if p == 0 then  -- L711
    return column  -- L712
  else
    return 4 - column  -- L714
  end
end
```

```lua
function Auxiliary.GetFieldIndex(c)
  local cp = c:GetControler()  -- L671
  local loc = c:GetLocation()  -- L672
  local seq = c:GetSequence()  -- L673
  return Auxiliary.GetGlobalRow(cp, loc, seq), Auxiliary.GetGlobalColumn(cp, loc, seq)  -- L674
end
```

```lua
function Auxiliary.GetGlobalColumn(p, location, sequence)
  local column = Auxiliary.GetLocalColumn(location, sequence)  -- L656
  if column < 0 then  -- L657
    return NULL_VALUE  -- L658
  end
  if p == 0 then  -- L660
    return column  -- L661
  else
    return 4 - column  -- L663
  end
end
```

```lua
function Auxiliary.GetGlobalRow(p, location, sequence)
  local row = Auxiliary.GetLocalRow(location, sequence)  -- L622
  if row < 0 then  -- L623
    return NULL_VALUE  -- L624
  end
  if p == 0 then  -- L626
    return row  -- L627
  else
    return 4 - row  -- L629
  end
end
```

```lua
function Auxiliary.GetLocalColumn(location, sequence)
  if location == LOCATION_SZONE then  -- L634
    if 0 <= sequence and sequence <= 4 then  -- L635
      return sequence  -- L636
    else
      return NULL_VALUE  -- L638
    end
  elseif location == LOCATION_MZONE then  -- L634
    if 0 <= sequence and sequence <= 4 then  -- L641
      return sequence  -- L642
    elseif sequence == 5 then  -- L641
      return 1  -- L644
    elseif sequence == 6 then  -- L641
      return 3  -- L646
    else
      return NULL_VALUE  -- L648
    end
  else
    return NULL_VALUE  -- L651
  end
end
```

```lua
function Auxiliary.GetLocalRow(location, sequence)
  if location == LOCATION_SZONE then  -- L602
    if 0 <= sequence and sequence <= 4 then  -- L603
      return 0  -- L604
    else
      return NULL_VALUE  -- L606
    end
  elseif location == LOCATION_MZONE then  -- L602
    if 0 <= sequence and sequence <= 4 then  -- L609
      return 1  -- L610
    elseif 5 <= sequence and sequence <= 6 then  -- L609
      return 2  -- L612
    else
      return NULL_VALUE  -- L614
    end
  else
    return NULL_VALUE  -- L617
  end
end
```

```lua
function Auxiliary.GetMaterialListCount(c)
  if not c.material_count then  -- L530
    return 0, 0  -- L530
  end
  return c.material_count[1], c.material_count[2]  -- L531
end
```

```lua
function Auxiliary.GetMultiLinkedZone(tp)
  local f = function(c)
  return c:IsFaceup() and c:IsType(TYPE_LINK)  -- L1183
end  -- L1182
  local lg = Duel.GetMatchingGroup(f, tp, LOCATION_MZONE, LOCATION_MZONE, nil)  -- L1185
  local multi_linked_zone = 0  -- L1186
  local single_linked_zone = 0  -- L1187
  for tc in Auxiliary.Next(lg) do  -- L1188
    local zone = tc:GetLinkedZone(tp) & 127  -- L1189
    multi_linked_zone = single_linked_zone & zone | multi_linked_zone  -- L1190
    single_linked_zone = single_linked_zone ~ zone  -- L1191
  end
  return multi_linked_zone  -- L1193
end
```

```lua
function Auxiliary.GetValueType(v)
  local t = type(v)  -- L473
  if t == "userdata" then  -- L474
    local mt = getmetatable(v)  -- L475
    if mt == Group then  -- L476
      return "Group"  -- L476
    elseif mt == Effect then  -- L476
      return "Effect"  -- L477
    else
      return "Card"  -- L478
    end
  else
    return t  -- L479
  end
end
```

```lua
function Auxiliary.GetXyzNumber(v)
  local id  -- L61
  if Auxiliary.GetValueType(v) == "Card" then  -- L62
    id = v:GetCode()  -- L62
  end
  if Auxiliary.GetValueType(v) == "number" then  -- L63
    id = v  -- L63
  end
  return Auxiliary.xyz_number[id]  -- L64
end
```

```lua
function Auxiliary.GiveUpNormalDraw(e, tp, property)
  property = property or 0  -- L1814
  local c = e:GetHandler()  -- L1815
  local e1 = Effect.CreateEffect(c)  -- L1816
  e1:SetType(EFFECT_TYPE_FIELD)  -- L1817
  e1:SetProperty(EFFECT_FLAG_PLAYER_TARGET | property)  -- L1818
  e1:SetCode(EFFECT_DRAW_COUNT)  -- L1819
  e1:SetTargetRange(1, 0)  -- L1820
  e1:SetReset(RESET_PHASE + PHASE_DRAW)  -- L1821
  e1:SetValue(0)  -- L1822
  Duel.RegisterEffect(e1, tp)  -- L1823
  Duel.RegisterFlagEffect(tp, FLAG_ID_NO_NORMAL_DRAW, RESET_PHASE + PHASE_DRAW, property, 1)  -- L1824
end
```

```lua
function Auxiliary.GoldenAllureQueenFilter(c)
  return c:IsOriginalSetCard(3)  -- L1921
end
```

```lua
function Auxiliary.IsCanBeQuickEffect(c, tp, code)
  local filter = Auxiliary.quick_effect_filter[code]  -- L1933
  return Duel.IsPlayerAffectedByEffect(tp, code) ~= nil and filter ~= nil and filter(c)  -- L1934
end
```

```lua
function Auxiliary.IsCodeListed(c, code)
  return c.card_code_list and c.card_code_list[code]  -- L548
end
```

```lua
function Auxiliary.IsCodeOrListed(c, code)
  return c:IsCode(code) or Auxiliary.IsCodeListed(c, code)  -- L551
end
```

```lua
function Auxiliary.IsCounterAdded(c, counter)
  if not c.counter_add_list then  -- L575
    return false  -- L575
  end
  for i, ccounter in ipairs(c.counter_add_list) do  -- L576
    if counter == ccounter then  -- L577
      return true  -- L577
    end
  end
  return false  -- L579
end
```

```lua
function Auxiliary.IsInGroup(c, g)
  return g:IsContains(c)  -- L598
end
```

```lua
function Auxiliary.IsMaterialListCode(c, code)
  return c.material and c.material[code]  -- L513
end
```

```lua
function Auxiliary.IsMaterialListSetCard(c, setcode)
  if not c.material_setcode then  -- L516
    return false  -- L516
  end
  if type(c.material_setcode) == "table" then  -- L517
    for i, scode in ipairs(c.material_setcode) do  -- L518
      if setcode & 4095 == scode & 4095 and setcode & scode == setcode then  -- L519
        return true  -- L519
      end
    end
  else
    return setcode & 4095 == c.material_setcode & 4095 and setcode & c.material_setcode == setcode  -- L522
  end
  return false  -- L524
end
```

```lua
function Auxiliary.IsMaterialListType(c, type)
  return c.material_type and type & c.material_type == type  -- L527
end
```

```lua
function Auxiliary.IsPlayerCanNormalDraw(tp)
  return Duel.GetDrawCount(tp) > 0 and Duel.GetFieldGroupCount(tp, LOCATION_DECK, 0) > 0 and Duel.GetFlagEffect(tp, FLAG_ID_NO_NORMAL_DRAW) == 0  -- L1806
end
```

```lua
function Auxiliary.IsSelfEquip(c, id)
  return c:GetEquipGroup():IsExists(Auxiliary.SelfEquipFilter, 1, nil, id)  -- L1905
end
```

```lua
function Auxiliary.IsSetNameMonsterListed(c, setcode)
  if not c.setcode_monster_list then  -- L568
    return false  -- L568
  end
  for i, scode in ipairs(c.setcode_monster_list) do  -- L569
    if setcode & 4095 == scode & 4095 and setcode & scode == setcode then  -- L570
      return true  -- L570
    end
  end
  return false  -- L572
end
```

```lua
function Auxiliary.IsTypeInText(c, type)
  return c.has_text_type and type & c.has_text_type == type  -- L582
end
```

```lua
function Auxiliary.IsUnionState(effect)
  local c = effect:GetHandler()  -- L308
  return c:IsHasEffect(EFFECT_UNION_STATUS) and c:GetEquipTarget()  -- L309
end
```

```lua
function Auxiliary.LabrynthDestroyOp(e, tp, res)
  local c = e:GetHandler()  -- L1097
  local chk = not c:IsStatus(STATUS_ACT_FROM_HAND) and c:IsSetCard(4478) and c:GetType() == TYPE_TRAP and e:IsHasType(EFFECT_TYPE_ACTIVATE)  -- L1098
  local exc = nil  -- L1099
  if c:IsStatus(STATUS_LEAVE_CONFIRMED) then  -- L1100
    exc = c  -- L1100
  end
  local te = Duel.IsPlayerAffectedByEffect(tp, 33407125)  -- L1101
  if chk and te and Duel.IsExistingMatchingCard(nil, tp, LOCATION_ONFIELD, LOCATION_ONFIELD, 1, exc) and Duel.SelectYesNo(tp, Auxiliary.Stringid(33407125, 0)) then  -- L1102
    if res > 0 then  -- L1105
      Duel.BreakEffect()  -- L1105
    end
    Duel.Hint(HINT_CARD, 0, 33407125)  -- L1106
    Duel.Hint(HINT_SELECTMSG, tp, HINTMSG_DESTROY)  -- L1107
    local dg = Duel.SelectMatchingCard(tp, nil, tp, LOCATION_ONFIELD, LOCATION_ONFIELD, 1, 1, exc)  -- L1108
    Duel.HintSelection(dg)  -- L1109
    Duel.Destroy(dg, REASON_EFFECT)  -- L1110
    te:UseCountLimit(tp)  -- L1111
  end
end
```

```lua
function Auxiliary.MZoneSequence(seq)
  return Auxiliary.GetLocalColumn(LOCATION_MZONE, seq)  -- L719
end
```

```lua
function Auxiliary.MaterialReasonCardReg(e, tp, eg, ep, ev, re, r, rp)
  local c = e:GetHandler()  -- L869
  local te = e:GetLabelObject()  -- L870
  c:GetReasonCard():CreateEffectRelation(te)  -- L871
end
```

```lua
function Auxiliary.MergedDelayEventCheck1(e, tp, eg, ep, ev, re, r, rp)
  local g = e:GetLabelObject()  -- L1617
  g:Merge(eg)  -- L1618
  if Duel.GetCurrentChain() == 0 and not Duel.CheckEvent(EVENT_CHAIN_END) then  -- L1619
    local _eg = g:Clone()  -- L1620
    Duel.RaiseEvent(_eg, EVENT_CUSTOM + e:GetLabel(), re, r, rp, ep, ev)  -- L1621
    g:Clear()  -- L1622
  end
end
```

```lua
function Auxiliary.MergedDelayEventCheck1_ToSingleCard(e, tp, eg, ep, ev, re, r, rp)
  local g = e:GetLabelObject()  -- L1703
  g:Merge(eg)  -- L1704
  local code, event = e:GetLabel()  -- L1705
  local c = e:GetOwner()  -- L1706
  if eg:IsContains(c) then  -- L1708
    g:Clear()  -- L1709
  end
  if Duel.GetCurrentChain() == 0 and #g > 0 and not Duel.CheckEvent(EVENT_CHAIN_END) then  -- L1711
    local _eg = g:Clone()  -- L1712
    Duel.RaiseEvent(_eg, code, re, r, rp, ep, ev)  -- L1713
    g:Clear()  -- L1714
  end
end
```

```lua
function Auxiliary.MergedDelayEventCheck2(e, tp, eg, ep, ev, re, r, rp)
  local g = e:GetLabelObject()  -- L1626
  if #g > 0 then  -- L1627
    local _eg = g:Clone()  -- L1628
    Duel.RaiseEvent(_eg, EVENT_CUSTOM + e:GetLabel(), re, r, rp, ep, ev)  -- L1629
    g:Clear()  -- L1630
  end
end
```

```lua
function Auxiliary.MergedDelayEventCheck2_ToSingleCard(e, tp, eg, ep, ev, re, r, rp)
  local g = e:GetLabelObject()  -- L1718
  if Duel.CheckEvent(EVENT_MOVE) then  -- L1719
    local _, meg = Duel.CheckEvent(EVENT_MOVE, true)  -- L1720
    local c = e:GetOwner()  -- L1721
    if meg:IsContains(c) and (c:IsFaceup() or c:IsPublic()) then  -- L1722
      g:Clear()  -- L1723
    end
  end
  if #g > 0 then  -- L1726
    local _eg = g:Clone()  -- L1727
    Duel.RaiseEvent(_eg, e:GetLabel(), re, r, rp, ep, ev)  -- L1728
    g:Clear()  -- L1729
  end
end
```

```lua
function Auxiliary.MimighoulFlipCondition(e, tp, eg, ep, ev, re, r, rp)
  return Duel.IsMainPhase()  -- L1942
end
```

```lua
function Auxiliary.MonsterEffectPropertyFilter(flag)
  return function(e)
  return e:IsHasProperty(flag) and not e:IsHasRange(LOCATION_PZONE)  -- L1982
end  -- L1981
end
```

```lua
function Auxiliary.NOT(f)
  return function(...)
  return not f(...)  -- L121
end  -- L120
end
```

```lua
function Auxiliary.NULL()
end
```

```lua
function Auxiliary.NecroValleyFilter(f)
  return function(target, ...)
  return (not f or f(target, ...)) and not target:IsHasEffect(EFFECT_NECRO_VALLEY)  -- L922
end  -- L921
end
```

```lua
function Auxiliary.NecroValleyNegateCheck(v)
  if not Duel.IsChainDisablable(0) then  -- L927
    return false  -- L927
  end
  local g = Group.CreateGroup()  -- L928
  if Auxiliary.GetValueType(v) == "Card" then  -- L929
    g:AddCard(v)  -- L929
  end
  if Auxiliary.GetValueType(v) == "Group" then  -- L930
    g:Merge(v)  -- L930
  end
  if g:IsExists(Card.IsHasEffect, 1, nil, EFFECT_NECRO_VALLEY) then  -- L931
    Duel.NegateEffect(0)  -- L932
    return true  -- L933
  end
  return false  -- L935
end
```

```lua
function Auxiliary.NegateAnyFilter(c)
  if c:IsType(TYPE_TRAPMONSTER) then  -- L753
    return c:IsFaceup()  -- L754
  elseif c:IsType(TYPE_SPELL + TYPE_TRAP) then  -- L753
    return c:IsFaceup() and not c:IsDisabled()  -- L756
  else
    return Auxiliary.NegateMonsterFilter(c)  -- L758
  end
end
```

```lua
function Auxiliary.NegateEffectMonsterFilter(c)
  return c:IsFaceup() and not c:IsDisabled() and c:IsType(TYPE_EFFECT)  -- L749
end
```

```lua
function Auxiliary.NegateMonsterFilter(c)
  return c:IsFaceup() and not c:IsDisabled() and (c:IsType(TYPE_EFFECT) or c:GetOriginalType() & TYPE_EFFECT ~= 0)  -- L745
end
```

```lua
function Auxiliary.NegateSummonCondition()
  return Duel.GetReadyChain() == 0  -- L1783
end
```

```lua
function Auxiliary.NeosReturnConditionForced(e, tp, eg, ep, ev, re, r, rp)
  return not e:GetHandler():IsHasEffect(42015635)  -- L243
end
```

```lua
function Auxiliary.NeosReturnConditionOptional(e, tp, eg, ep, ev, re, r, rp)
  return e:GetHandler():IsHasEffect(42015635)  -- L253
end
```

```lua
function Auxiliary.NeosReturnTargetForced(set_category)
  return function(e, tp, eg, ep, ev, re, r, rp, chk)
  if chk == 0 then  -- L247
    return true  -- L247
  end
  Duel.SetOperationInfo(0, CATEGORY_TODECK, e:GetHandler(), 1, 0, 0)  -- L248
  if set_category then  -- L249
    set_category(e, tp, eg, ep, ev, re, r, rp)  -- L249
  end
end  -- L246
end
```

```lua
function Auxiliary.NeosReturnTargetOptional(set_category)
  return function(e, tp, eg, ep, ev, re, r, rp, chk)
  if chk == 0 then  -- L257
    return e:GetHandler():IsAbleToExtra()  -- L257
  end
  Duel.SetOperationInfo(0, CATEGORY_TODECK, e:GetHandler(), 1, 0, 0)  -- L258
  if set_category then  -- L259
    set_category(e, tp, eg, ep, ev, re, r, rp)  -- L259
  end
end  -- L256
end
```

```lua
function Auxiliary.Next(g)
  local first = true  -- L83
  return function()
  if first then  -- L85
    first = false  -- L85
    return g:GetFirst()  -- L85
  else
    return g:GetNext()  -- L86
  end
end  -- L84
end
```

```lua
function Auxiliary.OR(...)
  local function_list = {...}  -- L109
  return function(...)
  local res = false  -- L111
  for i, f in ipairs(function_list) do  -- L112
    res = f(...)  -- L113
    if res then  -- L114
      return res  -- L114
    end
  end
  return res  -- L116
end  -- L110
end
```

```lua
function Auxiliary.OrcustratedBabelFilter(c)
  return c:IsOriginalSetCard(283) and (c:IsLocation(LOCATION_MZONE) and c:IsAllTypes(TYPE_LINK + TYPE_MONSTER) or c:IsLocation(LOCATION_GRAVE) and c:IsType(TYPE_MONSTER))  -- L1914
end
```

```lua
function Auxiliary.PlaceCardsOnDeckBottom(p, g, reason)
  if reason == nil then  -- L1569
    reason = REASON_EFFECT  -- L1569
  end
  Duel.SendtoDeck(g, nil, SEQ_DECKTOP, reason)  -- L1570
  local rg = Duel.GetOperatedGroup()  -- L1571
  local og = rg:Filter(Card.IsLocation, nil, LOCATION_DECK)  -- L1572
  local ct1 = og:FilterCount(Card.IsControler, nil, p)  -- L1573
  local ct2 = og:FilterCount(Card.IsControler, nil, 1 - p)  -- L1574
  if ct1 > 0 then  -- L1575
    if ct1 > 1 then  -- L1576
      Duel.SortDecktop(p, p, ct1)  -- L1577
    end
    for i = 1, ct1 do  -- L1579
      local tc = Duel.GetDecktopGroup(p, 1):GetFirst()  -- L1580
      Duel.MoveSequence(tc, SEQ_DECKBOTTOM)  -- L1581
    end
  end
  if ct2 > 0 then  -- L1584
    if ct2 > 1 then  -- L1585
      Duel.SortDecktop(p, 1 - p, ct2)  -- L1586
    end
    for i = 1, ct2 do  -- L1588
      local tc = Duel.GetDecktopGroup(1 - p, 1):GetFirst()  -- L1589
      Duel.MoveSequence(tc, SEQ_DECKBOTTOM)  -- L1590
    end
  end
  return #rg  -- L1593
end
```

```lua
function Auxiliary.PlaceCardsOnDeckTop(p, g, reason)
  if reason == nil then  -- L1553
    reason = REASON_EFFECT  -- L1553
  end
  Duel.SendtoDeck(g, nil, SEQ_DECKTOP, reason)  -- L1554
  local rg = Duel.GetOperatedGroup()  -- L1555
  local og = rg:Filter(Card.IsLocation, nil, LOCATION_DECK)  -- L1556
  local ct1 = og:FilterCount(Card.IsControler, nil, p)  -- L1557
  local ct2 = og:FilterCount(Card.IsControler, nil, 1 - p)  -- L1558
  if ct1 > 1 then  -- L1559
    Duel.SortDecktop(p, p, ct1)  -- L1560
  end
  if ct2 > 1 then  -- L1562
    Duel.SortDecktop(p, 1 - p, ct2)  -- L1563
  end
  return #rg  -- L1565
end
```

```lua
function Auxiliary.PuzzleOp(e, tp)
  Duel.SetLP(0, 0)  -- L145
end
```

```lua
function Auxiliary.RegisterMergedDelayedEvent(c, code, event, g)
  local mt = getmetatable(c)  -- L1599
  if mt[event] == true then  -- L1600
    return  -- L1600
  end
  mt[event] = true  -- L1601
  if not g then  -- L1602
    g = Group.CreateGroup()  -- L1602
  end
  g:KeepAlive()  -- L1603
  local ge1 = Effect.CreateEffect(c)  -- L1604
  ge1:SetType(EFFECT_TYPE_FIELD + EFFECT_TYPE_CONTINUOUS)  -- L1605
  ge1:SetCode(event)  -- L1606
  ge1:SetLabel(code)  -- L1607
  ge1:SetLabelObject(g)  -- L1608
  ge1:SetOperation(Auxiliary.MergedDelayEventCheck1)  -- L1609
  Duel.RegisterEffect(ge1, 0)  -- L1610
  local ge2 = ge1:Clone()  -- L1611
  ge2:SetCode(EVENT_CHAIN_END)  -- L1612
  ge2:SetOperation(Auxiliary.MergedDelayEventCheck2)  -- L1613
  Duel.RegisterEffect(ge2, 0)  -- L1614
end
```

```lua
function Auxiliary.RegisterMergedDelayedEvent_ToSingleCard(c, code, events)
  local g = Group.CreateGroup()  -- L1636
  g:KeepAlive()  -- L1637
  local mt = getmetatable(c)  -- L1638
  local seed = 0  -- L1639
  if type(events) == "table" then  -- L1640
    for _, event in ipairs(events) do  -- L1641
      seed = seed + event  -- L1642
    end
  else
    seed = events  -- L1645
  end
  while (mt[seed] == true) do  -- L1647
    seed = seed + 1  -- L1648
  end
  mt[seed] = true  -- L1650
  local event_code_single = (code ~ (seed << 16)) | EVENT_CUSTOM  -- L1651
  if type(events) == "table" then  -- L1652
    for _, event in ipairs(events) do  -- L1653
      Auxiliary.RegisterMergedDelayedEvent_ToSingleCard_AddOperation(c, g, event, event_code_single)  -- L1654
    end
  else
    Auxiliary.RegisterMergedDelayedEvent_ToSingleCard_AddOperation(c, g, events, event_code_single)  -- L1657
  end
  local e3 = Effect.CreateEffect(c)  -- L1660
  e3:SetType(EFFECT_TYPE_SINGLE + EFFECT_TYPE_CONTINUOUS)  -- L1661
  e3:SetProperty(EFFECT_FLAG_CANNOT_DISABLE + EFFECT_FLAG_SET_AVAILABLE)  -- L1662
  e3:SetCode(EVENT_MOVE)  -- L1663
  e3:SetLabel(event_code_single)  -- L1664
  e3:SetLabelObject(g)  -- L1665
  e3:SetOperation(Auxiliary.ThisCardMovedToPublicResetCheck_ToSingleCard)  -- L1666
  c:RegisterEffect(e3)  -- L1667
  Auxiliary.merge_single_effect_codes[event_code_single] = g  -- L1668
  if not Auxiliary.merge_single_global_check then  -- L1670
    Auxiliary.merge_single_global_check = true  -- L1671
    local ge1 = Effect.CreateEffect(c)  -- L1672
    ge1:SetType(EFFECT_TYPE_FIELD + EFFECT_TYPE_CONTINUOUS)  -- L1673
    ge1:SetCode(EVENT_CHAIN_END)  -- L1674
    ge1:SetOperation(Auxiliary.RegisterMergedDelayedEvent_ToSingleCard_RaiseEvent)  -- L1675
    Duel.RegisterEffect(ge1, 0)  -- L1676
  end
  return event_code_single  -- L1678
end
```

```lua
function Auxiliary.RegisterMergedDelayedEvent_ToSingleCard_AddOperation(c, g, event, event_code_single)
  local e1 = Effect.CreateEffect(c)  -- L1681
  e1:SetType(EFFECT_TYPE_FIELD + EFFECT_TYPE_CONTINUOUS)  -- L1682
  e1:SetCode(event)  -- L1683
  e1:SetProperty(EFFECT_FLAG_CANNOT_DISABLE + EFFECT_FLAG_SET_AVAILABLE)  -- L1684
  e1:SetRange(255)  -- L1685
  e1:SetLabel(event_code_single, event)  -- L1686
  e1:SetLabelObject(g)  -- L1687
  e1:SetOperation(Auxiliary.MergedDelayEventCheck1_ToSingleCard)  -- L1688
  c:RegisterEffect(e1)  -- L1689
  local e2 = e1:Clone()  -- L1690
  e2:SetCode(EVENT_CHAIN_END)  -- L1691
  e2:SetOperation(Auxiliary.MergedDelayEventCheck2_ToSingleCard)  -- L1692
  c:RegisterEffect(e2)  -- L1693
end
```

```lua
function Auxiliary.RegisterMergedDelayedEvent_ToSingleCard_RaiseEvent(e, tp, eg, ep, ev, re, r, rp)
  for code, g in pairs(Auxiliary.merge_single_effect_codes) do  -- L1733
    if #g > 0 then  -- L1734
      local _eg = g:Clone()  -- L1735
      Duel.RaiseEvent(_eg, code, re, r, rp, ep, ev)  -- L1736
      g:Clear()  -- L1737
    end
  end
end
```

```lua
function Auxiliary.RemoveCondtion(e, tp, eg, ep, ev, re, r, rp)
  local c = e:GetHandler()  -- L1755
  return c:IsRelateToBattle()  -- L1756
end
```

```lua
function Auxiliary.RemoveOperation(e, tp, eg, ep, ev, re, r, rp)
  local c = e:GetHandler()  -- L1765
  if c:IsRelateToEffect(e) then  -- L1766
    if c:IsCanRemoveCounter(tp, 31, 1, REASON_EFFECT) then  -- L1767
      c:RemoveCounter(tp, 31, 1, REASON_EFFECT)  -- L1768
    else
      Duel.Destroy(c, REASON_EFFECT)  -- L1770
    end
  end
end
```

```lua
function Auxiliary.RemoveTarget(e, tp, eg, ep, ev, re, r, rp, chk)
  if chk == 0 then  -- L1759
    return true  -- L1759
  end
  if not e:GetHandler():IsCanRemoveCounter(tp, 31, 1, REASON_EFFECT) then  -- L1760
    Duel.SetOperationInfo(0, CATEGORY_DESTROY, e:GetHandler(), 1, 0, 0)  -- L1761
  end
end
```

```lua
function Auxiliary.SZoneSequence(seq)
  return Auxiliary.GetLocalColumn(LOCATION_SZONE, seq)  -- L723
end
```

```lua
function Auxiliary.SameValueCheck(g, f)
  if #g <= 1 then  -- L1790
    return true  -- L1790
  end
  if #g == 2 then  -- L1791
    return f(g:GetFirst()) & f(g:GetNext()) ~= 0  -- L1791
  end
  local tc = g:GetFirst()  -- L1792
  local v = f(tc)  -- L1793
  tc = g:GetNext()  -- L1794
  while tc do  -- L1795
    v = v & f(tc)  -- L1796
    if v == 0 then  -- L1797
      return false  -- L1797
    end
    tc = g:GetNext()  -- L1798
  end
  return v ~= 0  -- L1800
end
```

```lua
function Auxiliary.SelectCardFromFieldFirst(tp, f, player, s, o, min, max, ex, ...)
  local ext_params = {...}  -- L1380
  local g = Duel.GetMatchingGroup(f, player, s, o, ex, table.unpack(ext_params))  -- L1381
  local fg = g:Filter(Card.IsOnField, nil)  -- L1382
  g:Sub(fg)  -- L1383
  if #fg >= min and #g > 0 then  -- L1384
    local last_hint = Duel.GetLastSelectHint(tp)  -- L1385
    Duel.Hint(HINT_SELECTMSG, tp, HINTMSG_FIELD_FIRST)  -- L1386
    local sg = fg:CancelableSelect(tp, min, max, nil)  -- L1387
    if sg then  -- L1388
      return sg  -- L1389
    else
      Duel.Hint(HINT_SELECTMSG, tp, last_hint)  -- L1391
    end
  end
  return Duel.SelectMatchingCard(tp, f, player, s, o, min, max, ex, table.unpack(ext_params))  -- L1394
end
```

```lua
function Auxiliary.SelectFromOptions(tp, ...)
  local options = {...}  -- L153
  local ops = {}  -- L154
  local opvals = {}  -- L155
  for i = 1, #options do  -- L156
    if options[i][1] then  -- L157
      table.insert(ops, options[i][2])  -- L158
      table.insert(opvals, options[i][3] or i)  -- L159
    end
  end
  if #ops == 0 then  -- L162
    return nil  -- L162
  end
  local select = Duel.SelectOption(tp, table.unpack(ops))  -- L163
  return opvals[select + 1]  -- L164
end
```

```lua
function Auxiliary.SelectTargetFromFieldFirst(tp, f, player, s, o, min, max, ex, ...)
  local ext_params = {...}  -- L1397
  local g = Duel.GetMatchingGroup(f, player, s, o, ex, table.unpack(ext_params)):Filter(Card.IsCanBeEffectTarget, nil)  -- L1398
  local fg = g:Filter(Card.IsOnField, nil)  -- L1399
  g:Sub(fg)  -- L1400
  if #fg >= min and #g > 0 then  -- L1401
    local last_hint = Duel.GetLastSelectHint(tp)  -- L1402
    Duel.Hint(HINT_SELECTMSG, tp, HINTMSG_FIELD_FIRST)  -- L1403
    local sg = fg:CancelableSelect(tp, min, max, nil)  -- L1404
    if sg then  -- L1405
      Duel.SetTargetCard(sg)  -- L1406
      return sg  -- L1407
    else
      Duel.Hint(HINT_SELECTMSG, tp, last_hint)  -- L1409
    end
  end
  return Duel.SelectTarget(tp, f, player, s, o, min, max, ex, table.unpack(ext_params))  -- L1412
end
```

```lua
function Auxiliary.SelfEquipFilter(c, id)
  return c:GetFlagEffect(id) > 0  -- L1908
end
```

```lua
function Auxiliary.SequenceToGlobal(p, loc, seq)
  if p ~= 0 and p ~= 1 then  -- L1439
    return 0  -- L1440
  end
  if loc == LOCATION_MZONE then  -- L1442
    if seq <= 6 then  -- L1443
      return 1 << (16 * p + seq)  -- L1444
    else
      return 0  -- L1446
    end
  elseif loc == LOCATION_SZONE then  -- L1442
    if seq <= 4 then  -- L1449
      return 256 << (16 * p + seq)  -- L1450
    else
      return 0  -- L1452
    end
  else
    return 0  -- L1455
  end
end
```

```lua
function Auxiliary.SetUnionState(c)
  local eset = {c:IsHasEffect(EFFECT_UNION_LIMIT)}  -- L313
  if #eset == 0 then  -- L314
    return  -- L314
  end
  local e0 = Effect.CreateEffect(c)  -- L315
  e0:SetType(EFFECT_TYPE_SINGLE)  -- L316
  e0:SetCode(EFFECT_EQUIP_LIMIT)  -- L317
  e0:SetProperty(EFFECT_FLAG_CANNOT_DISABLE)  -- L318
  e0:SetValue(eset[1]:GetValue())  -- L319
  e0:SetReset(RESET_EVENT + RESETS_STANDARD)  -- L320
  c:RegisterEffect(e0)  -- L321
  local e1 = Effect.CreateEffect(c)  -- L322
  e1:SetType(EFFECT_TYPE_SINGLE)  -- L323
  e1:SetCode(EFFECT_UNION_STATUS)  -- L324
  e1:SetProperty(EFFECT_FLAG_CANNOT_DISABLE)  -- L325
  e1:SetReset(RESET_EVENT + RESETS_STANDARD)  -- L326
  c:RegisterEffect(e1)  -- L327
  if c.old_union then  -- L328
    local e2 = e1:Clone()  -- L329
    e2:SetCode(EFFECT_OLDUNION_STATUS)  -- L330
    c:RegisterEffect(e2)  -- L331
  end
end
```

```lua
function Auxiliary.SpiritReturnConditionForced(e, tp, eg, ep, ev, re, r, rp)
  local c = e:GetHandler()  -- L201
  return not c:IsHasEffect(EFFECT_SPIRIT_DONOT_RETURN) and not c:IsHasEffect(EFFECT_SPIRIT_MAYNOT_RETURN)  -- L202
end
```

```lua
function Auxiliary.SpiritReturnConditionOptional(e, tp, eg, ep, ev, re, r, rp)
  local c = e:GetHandler()  -- L209
  return not c:IsHasEffect(EFFECT_SPIRIT_DONOT_RETURN) and c:IsHasEffect(EFFECT_SPIRIT_MAYNOT_RETURN)  -- L210
end
```

```lua
function Auxiliary.SpiritReturnOperation(e, tp, eg, ep, ev, re, r, rp)
  local c = e:GetHandler()  -- L217
  if c:IsRelateToEffect(e) then  -- L218
    Duel.SendtoHand(c, nil, REASON_EFFECT)  -- L219
  end
end
```

```lua
function Auxiliary.SpiritReturnReg(e, tp, eg, ep, ev, re, r, rp)
  local c = e:GetHandler()  -- L181
  local e1 = Effect.CreateEffect(c)  -- L182
  e1:SetType(EFFECT_TYPE_FIELD + EFFECT_TYPE_TRIGGER_F)  -- L183
  e1:SetDescription(1104)  -- L184
  e1:SetCategory(CATEGORY_TOHAND)  -- L185
  e1:SetCode(EVENT_PHASE + PHASE_END)  -- L186
  e1:SetRange(LOCATION_MZONE)  -- L187
  e1:SetCountLimit(1)  -- L188
  e1:SetReset(RESET_EVENT + 226361344 + RESET_PHASE + PHASE_END)  -- L189
  e1:SetCondition(Auxiliary.SpiritReturnConditionForced)  -- L190
  e1:SetTarget(Auxiliary.SpiritReturnTargetForced)  -- L191
  e1:SetOperation(Auxiliary.SpiritReturnOperation)  -- L192
  c:RegisterEffect(e1)  -- L193
  local e2 = e1:Clone()  -- L194
  e2:SetType(EFFECT_TYPE_FIELD + EFFECT_TYPE_TRIGGER_O)  -- L195
  e2:SetCondition(Auxiliary.SpiritReturnConditionOptional)  -- L196
  e2:SetTarget(Auxiliary.SpiritReturnTargetOptional)  -- L197
  c:RegisterEffect(e2)  -- L198
end
```

```lua
function Auxiliary.SpiritReturnTargetForced(e, tp, eg, ep, ev, re, r, rp, chk)
  if chk == 0 then  -- L205
    return true  -- L205
  end
  Duel.SetOperationInfo(0, CATEGORY_TOHAND, e:GetHandler(), 1, 0, 0)  -- L206
end
```

```lua
function Auxiliary.SpiritReturnTargetOptional(e, tp, eg, ep, ev, re, r, rp, chk)
  if chk == 0 then  -- L213
    return e:GetHandler():IsAbleToHand()  -- L213
  end
  Duel.SetOperationInfo(0, CATEGORY_TOHAND, e:GetHandler(), 1, 0, 0)  -- L214
end
```

```lua
function Auxiliary.Stringid(code, id)
  return code * 16 + id  -- L80
end
```

```lua
function Auxiliary.TRUE()
  return true  -- L92
end
```

```lua
function Auxiliary.TargetBoolFunction(f, ...)
  local ext_params = {...}  -- L455
  return function(effect, target)
  return f(target, table.unpack(ext_params))  -- L457
end  -- L456
end
```

```lua
function Auxiliary.TargetEqualFunction(f, value, ...)
  local ext_params = {...}  -- L449
  return function(effect, target)
  return f(target, table.unpack(ext_params)) == value  -- L451
end  -- L450
end
```

```lua
function Auxiliary.ThisCardInGraveAlreadyCheckReg(e, tp, eg, ep, ev, re, r, rp)
  if re == nil then  -- L1509
    return false  -- L1509
  end
  if e:GetLabelObject() ~= nil then  -- L1510
    return false  -- L1510
  end
  if (r & REASON_EFFECT) > 0 then  -- L1511
    e:SetLabelObject(re)  -- L1512
    local e1 = Effect.CreateEffect(e:GetHandler())  -- L1513
    e1:SetType(EFFECT_TYPE_FIELD + EFFECT_TYPE_CONTINUOUS)  -- L1514
    e1:SetCode(EVENT_CHAIN_END)  -- L1515
    e1:SetProperty(EFFECT_FLAG_CANNOT_DISABLE)  -- L1516
    e1:SetOperation(Auxiliary.ThisCardInGraveAlreadyReset1)  -- L1517
    e1:SetLabelObject(e)  -- L1518
    Duel.RegisterEffect(e1, tp)  -- L1519
    local e2 = e1:Clone()  -- L1520
    e2:SetCode(EVENT_BREAK_EFFECT)  -- L1521
    e2:SetOperation(Auxiliary.ThisCardInGraveAlreadyReset2)  -- L1522
    e2:SetReset(RESET_CHAIN)  -- L1523
    e2:SetLabelObject(e1)  -- L1524
    Duel.RegisterEffect(e2, tp)  -- L1525
  elseif (r & REASON_MATERIAL) > 0 or not re:IsActivated() and (r & REASON_COST) > 0 then  -- L1511
    e:SetLabelObject(re)  -- L1527
    local reset_event = EVENT_SPSUMMON  -- L1528
    if re:GetCode() ~= EFFECT_SPSUMMON_PROC then  -- L1529
      reset_event = EVENT_SUMMON  -- L1529
    end
    local e1 = Effect.CreateEffect(e:GetHandler())  -- L1530
    e1:SetType(EFFECT_TYPE_FIELD + EFFECT_TYPE_CONTINUOUS)  -- L1531
    e1:SetCode(reset_event)  -- L1532
    e1:SetProperty(EFFECT_FLAG_CANNOT_DISABLE)  -- L1533
    e1:SetOperation(Auxiliary.ThisCardInGraveAlreadyReset1)  -- L1534
    e1:SetLabelObject(e)  -- L1535
    Duel.RegisterEffect(e1, tp)  -- L1536
  end
  return false  -- L1538
end
```

```lua
function Auxiliary.ThisCardInGraveAlreadyReset1(e)
  e:GetLabelObject():SetLabelObject(nil)  -- L1542
  e:Reset()  -- L1543
end
```

```lua
function Auxiliary.ThisCardInGraveAlreadyReset2(e)
  local e1 = e:GetLabelObject()  -- L1546
  e1:GetLabelObject():SetLabelObject(nil)  -- L1547
  e1:Reset()  -- L1548
  e:Reset()  -- L1549
end
```

```lua
function Auxiliary.ThisCardMovedToPublicResetCheck_ToSingleCard(e, tp, eg, ep, ev, re, r, rp)
  local c = e:GetOwner()  -- L1696
  local g = e:GetLabelObject()  -- L1697
  if c:IsFaceup() or c:IsPublic() then  -- L1698
    g:Clear()  -- L1699
  end
end
```

```lua
function Auxiliary.TriamidSpSummonType(c)
  return c:IsType(TYPE_SPSUMMON)  -- L1093
end
```

```lua
function Auxiliary.TurnPlayers()
  local i = 0  -- L69
  return function()
  i = i + 1  -- L71
  if i == 1 then  -- L72
    return Duel.GetTurnPlayer()  -- L72
  end
  if i == 2 then  -- L73
    return 1 - Duel.GetTurnPlayer()  -- L73
  end
end  -- L70
end
```

```lua
function Auxiliary.UnionEquipFilter(filter)
  return function(c, tp)
  local ct1, ct2 = c:GetUnionCount()  -- L387
  return c:IsFaceup() and ct2 == 0 and c:IsControler(tp) and filter(c)  -- L388
end  -- L386
end
```

```lua
function Auxiliary.UnionEquipLimit(filter)
  return function(e, c)
  return (c:IsControler(e:GetHandlerPlayer()) and filter(c)) or e:GetHandler():GetEquipTarget() == c  -- L393
end  -- L392
end
```

```lua
function Auxiliary.UnionEquipOperation(equip_filter)
  return function(e, tp, eg, ep, ev, re, r, rp)
  local c = e:GetHandler()  -- L410
  local tc = Duel.GetFirstTarget()  -- L411
  if not c:IsRelateToEffect(e) or c:IsFacedown() then  -- L412
    return  -- L412
  end
  if not tc:IsRelateToEffect(e) or not equip_filter(tc, tp) then  -- L413
    Duel.SendtoGrave(c, REASON_RULE)  -- L414
    return  -- L415
  end
  if not Duel.Equip(tp, c, tc, false) then  -- L417
    return  -- L417
  end
  Auxiliary.SetUnionState(c)  -- L418
end  -- L409
end
```

```lua
function Auxiliary.UnionEquipTarget(equip_filter)
  return function(e, tp, eg, ep, ev, re, r, rp, chk, chkc)
  local c = e:GetHandler()  -- L398
  if chkc then  -- L399
    return chkc:IsLocation(LOCATION_MZONE) and equip_filter(chkc, tp)  -- L399
  end
  if chk == 0 then  -- L400
    return c:GetFlagEffect(FLAG_ID_UNION) == 0 and Duel.GetLocationCount(tp, LOCATION_SZONE) > 0 and Duel.IsExistingTarget(equip_filter, tp, LOCATION_MZONE, 0, 1, c, tp)  -- L400
  end
  Duel.Hint(HINT_SELECTMSG, tp, HINTMSG_EQUIP)  -- L402
  local g = Duel.SelectTarget(tp, equip_filter, tp, LOCATION_MZONE, 0, 1, 1, c, tp)  -- L403
  Duel.SetOperationInfo(0, CATEGORY_EQUIP, g, 1, 0, 0)  -- L404
  c:RegisterFlagEffect(FLAG_ID_UNION, RESET_EVENT + 8257536 + RESET_PHASE + PHASE_END, 0, 1)  -- L405
end  -- L397
end
```

```lua
function Auxiliary.UnionReplaceFilter(e, re, r, rp)
  return r & (REASON_BATTLE + REASON_EFFECT) ~= 0  -- L343
end
```

```lua
function Auxiliary.UnionUnequipOperation(e, tp, eg, ep, ev, re, r, rp)
  local c = e:GetHandler()  -- L429
  if not c:IsRelateToEffect(e) then  -- L430
    return  -- L430
  end
  Duel.SpecialSummon(c, 0, tp, tp, true, false, POS_FACEUP)  -- L431
end
```

```lua
function Auxiliary.UnionUnequipTarget(e, tp, eg, ep, ev, re, r, rp, chk)
  local c = e:GetHandler()  -- L422
  if chk == 0 then  -- L423
    return c:GetFlagEffect(FLAG_ID_UNION) == 0 and Duel.GetLocationCount(tp, LOCATION_MZONE) > 0 and c:GetEquipTarget() and c:IsCanBeSpecialSummoned(e, 0, tp, true, false)  -- L423
  end
  Duel.SetOperationInfo(0, CATEGORY_SPECIAL_SUMMON, c, 1, 0, 0)  -- L425
  c:RegisterFlagEffect(FLAG_ID_UNION, RESET_EVENT + 8257536 + RESET_PHASE + PHASE_END, 0, 1)  -- L426
end
```

```lua
function Auxiliary.UrsarcticExCostFilter(c, tp)
  return c:IsAbleToRemoveAsCost() and (c:IsHasEffect(16471775, tp) or c:IsHasEffect(89264428, tp))  -- L959
end
```

```lua
function Auxiliary.UrsarcticReleaseFilter(c)
  return c:IsLevelAbove(7) and c:IsLocation(LOCATION_HAND)  -- L956
end
```

```lua
function Auxiliary.UrsarcticSpSummonCondition(e, tp, eg, ep, ev, re, r, rp)
  return Duel.GetCurrentPhase() == PHASE_MAIN1 or Duel.GetCurrentPhase() == PHASE_MAIN2  -- L953
end
```

```lua
function Auxiliary.UrsarcticSpSummonCost(e, tp, eg, ep, ev, re, r, rp, chk)
  local g1 = Duel.GetReleaseGroup(tp, true):Filter(Auxiliary.UrsarcticReleaseFilter, e:GetHandler())  -- L962
  local g2 = Duel.GetMatchingGroup(Auxiliary.UrsarcticExCostFilter, tp, LOCATION_GRAVE, 0, nil, tp)  -- L963
  g1:Merge(g2)  -- L964
  if chk == 0 then  -- L965
    return g1:GetCount() > 0  -- L965
  end
  Duel.Hint(HINT_SELECTMSG, tp, HINTMSG_RELEASE)  -- L966
  local tc = g1:Select(tp, 1, 1, nil):GetFirst()  -- L967
  local te = tc:IsHasEffect(16471775, tp) or tc:IsHasEffect(89264428, tp)  -- L968
  if te then  -- L969
    te:UseCountLimit(tp)  -- L970
    Duel.Remove(tc, POS_FACEUP, REASON_EFFECT + REASON_REPLACE)  -- L971
  else
    Duel.Release(tc, REASON_COST)  -- L973
  end
end
```

```lua
function Auxiliary.UrsarcticSpSummonLimit(e, c)
  return c:IsLevel(0)  -- L996
end
```

```lua
function Auxiliary.UrsarcticSpSummonOperation(e, tp, eg, ep, ev, re, r, rp)
  local c = e:GetHandler()  -- L982
  if c:IsRelateToEffect(e) then  -- L983
    Duel.SpecialSummon(c, 0, tp, tp, false, false, POS_FACEUP)  -- L984
  end
  local e1 = Effect.CreateEffect(c)  -- L986
  e1:SetType(EFFECT_TYPE_FIELD)  -- L987
  e1:SetProperty(EFFECT_FLAG_PLAYER_TARGET)  -- L988
  e1:SetCode(EFFECT_CANNOT_SPECIAL_SUMMON)  -- L989
  e1:SetTargetRange(1, 0)  -- L990
  e1:SetTarget(Auxiliary.UrsarcticSpSummonLimit)  -- L991
  e1:SetReset(RESET_PHASE + PHASE_END)  -- L992
  Duel.RegisterEffect(e1, tp)  -- L993
end
```

```lua
function Auxiliary.UrsarcticSpSummonTarget(e, tp, eg, ep, ev, re, r, rp, chk)
  if chk == 0 then  -- L977
    return Duel.GetLocationCount(tp, LOCATION_MZONE) > 0 and e:GetHandler():IsCanBeSpecialSummoned(e, 0, tp, false, false)  -- L977
  end
  Duel.SetOperationInfo(0, CATEGORY_SPECIAL_SUMMON, e:GetHandler(), 1, 0, 0)  -- L979
end
```

```lua
function Auxiliary.UseExtraReleaseCount(g, tp)
  local eg = g:Filter(Auxiliary.ExtraReleaseFilter, nil, tp)  -- L1460
  for ec in Auxiliary.Next(eg) do  -- L1461
    local te = ec:IsHasEffect(EFFECT_EXTRA_RELEASE_NONSUM, tp)  -- L1462
    if te then  -- L1463
      te:UseCountLimit(tp)  -- L1463
    end
  end
end
```

```lua
function Auxiliary.bdcon(e, tp, eg, ep, ev, re, r, rp)
  local c = e:GetHandler()  -- L765
  return c:IsRelateToBattle()  -- L766
end
```

```lua
function Auxiliary.bdgcon(e, tp, eg, ep, ev, re, r, rp)
  local c = e:GetHandler()  -- L775
  local bc = c:GetBattleTarget()  -- L776
  return c:IsRelateToBattle() and bc:IsLocation(LOCATION_GRAVE) and bc:IsType(TYPE_MONSTER)  -- L777
end
```

```lua
function Auxiliary.bdocon(e, tp, eg, ep, ev, re, r, rp)
  local c = e:GetHandler()  -- L770
  return c:IsRelateToBattle() and c:IsStatus(STATUS_OPPO_BATTLE)  -- L771
end
```

```lua
function Auxiliary.bdogcon(e, tp, eg, ep, ev, re, r, rp)
  local c = e:GetHandler()  -- L781
  local bc = c:GetBattleTarget()  -- L782
  return c:IsRelateToBattle() and c:IsStatus(STATUS_OPPO_BATTLE) and bc:IsLocation(LOCATION_GRAVE) and bc:IsType(TYPE_MONSTER)  -- L783
end
```

```lua
function Auxiliary.bfgcost(e, tp, eg, ep, ev, re, r, rp, chk)
  if chk == 0 then  -- L1122
    return e:GetHandler():IsAbleToRemoveAsCost()  -- L1122
  end
  Duel.Remove(e:GetHandler(), POS_FACEUP, REASON_COST)  -- L1123
end
```

```lua
function Auxiliary.bpcon(e, tp, eg, ep, ev, re, r, rp)
  return Duel.IsAbleToEnterBP() or (Duel.GetCurrentPhase() >= PHASE_BATTLE_START and Duel.GetCurrentPhase() <= PHASE_BATTLE)  -- L807
end
```

```lua
function Auxiliary.chainreg(e, tp, eg, ep, ev, re, r, rp)
  if e:GetHandler():GetFlagEffect(FLAG_ID_CHAINING) == 0 then  -- L815
    e:GetHandler():RegisterFlagEffect(FLAG_ID_CHAINING, RESET_EVENT + RESETS_STANDARD - RESET_TURN_SET + RESET_CHAIN, 0, 1)  -- L816
  end
end
```

```lua
function Auxiliary.dabcheck(g)
  return g:GetClassCount(Card.GetAttribute) == #g  -- L1143
end
```

```lua
function Auxiliary.damcon1(e, tp, eg, ep, ev, re, r, rp)
  local e1 = Duel.IsPlayerAffectedByEffect(tp, EFFECT_REVERSE_DAMAGE)  -- L880
  local e2 = Duel.IsPlayerAffectedByEffect(tp, EFFECT_REVERSE_RECOVER)  -- L881
  local rd = e1 and not e2  -- L882
  local rr = not e1 and e2  -- L883
  local ex, cg, ct, cp, cv = Duel.GetOperationInfo(ev, CATEGORY_DAMAGE)  -- L884
  if ex and (cp == tp or cp == PLAYER_ALL) and not rd and not Duel.IsPlayerAffectedByEffect(tp, EFFECT_NO_EFFECT_DAMAGE) then  -- L885
    return true  -- L886
  end
  ex, cg, ct, cp, cv = Duel.GetOperationInfo(ev, CATEGORY_RECOVER)  -- L888
  return ex and (cp == tp or cp == PLAYER_ALL) and rr and not Duel.IsPlayerAffectedByEffect(tp, EFFECT_NO_EFFECT_DAMAGE)  -- L889
end
```

```lua
function Auxiliary.dlkcheck(g)
  return g:GetClassCount(Card.GetLink) == #g  -- L1139
end
```

```lua
function Auxiliary.dlvcheck(g)
  return g:GetClassCount(Card.GetLevel) == #g  -- L1131
end
```

```lua
function Auxiliary.dncheck(g)
  return g:GetClassCount(Card.GetCode) == #g  -- L1127
end
```

```lua
function Auxiliary.dogcon(e, tp, eg, ep, ev, re, r, rp)
  local c = e:GetHandler()  -- L792
  return c:IsPreviousControler(tp) and c:IsReason(REASON_DESTROY) and rp == 1 - tp  -- L793
end
```

```lua
function Auxiliary.dogfcon(e, tp, eg, ep, ev, re, r, rp)
  local c = e:GetHandler()  -- L797
  return c:IsPreviousLocation(LOCATION_ONFIELD) and c:IsPreviousControler(tp) and c:IsReason(REASON_DESTROY) and rp == 1 - tp  -- L798
end
```

```lua
function Auxiliary.drccheck(g)
  return g:GetClassCount(Card.GetRace) == #g  -- L1147
end
```

```lua
function Auxiliary.drkcheck(g)
  return g:GetClassCount(Card.GetRank) == #g  -- L1135
end
```

```lua
function Auxiliary.dscon(e, tp, eg, ep, ev, re, r, rp)
  return Duel.GetCurrentPhase() ~= PHASE_DAMAGE or not Duel.IsDamageCalculated()  -- L811
end
```

```lua
function Auxiliary.dsercon(e, tp, eg, ep, ev, re, r, rp)
  local c = e:GetHandler()  -- L787
  return c:IsRelateToBattle() or c:IsStatus(STATUS_BATTLE_DESTROYED)  -- L788
end
```

```lua
function Auxiliary.evospcon(e, tp, eg, ep, ev, re, r, rp)
  local c = e:GetHandler()  -- L915
  local typ = c:GetSpecialSummonInfo(SUMMON_INFO_TYPE)  -- L916
  return c:IsSummonType(SUMMON_VALUE_EVOLTILE) or (typ & TYPE_MONSTER ~= 0 and c:IsSpecialSummonSetCard(12366))  -- L917
end
```

```lua
function Auxiliary.exccon(e)
  return Duel.GetTurnCount() ~= e:GetHandler():GetTurnID() or e:GetHandler():IsReason(REASON_RETURN)  -- L803
end
```

```lua
function Auxiliary.gbspcon(e, tp, eg, ep, ev, re, r, rp)
  local c = e:GetHandler()  -- L909
  local typ = c:GetSpecialSummonInfo(SUMMON_INFO_TYPE)  -- L910
  return c:IsSummonType(SUMMON_VALUE_GLADIATOR) or (typ & TYPE_MONSTER ~= 0 and c:IsSpecialSummonSetCard(4121))  -- L911
end
```

```lua
function Auxiliary.gfcheck(g, f, a1, a2)
  if #g ~= 2 then  -- L1151
    return false  -- L1151
  end
  local c1 = g:GetFirst()  -- L1152
  local c2 = g:GetNext()  -- L1153
  return f(c1, a1) and f(c2, a2) or f(c2, a1) and f(c1, a2)  -- L1154
end
```

```lua
function Auxiliary.gffcheck(g, f1, a1, f2, a2)
  if #g ~= 2 then  -- L1158
    return false  -- L1158
  end
  local c1 = g:GetFirst()  -- L1159
  local c2 = g:GetNext()  -- L1160
  return f1(c1, a1) and f2(c2, a2) or f1(c2, a1) and f2(c1, a2)  -- L1161
end
```

```lua
function Auxiliary.imval1(e, c)
  return not c:IsImmuneToEffect(e)  -- L821
end
```

```lua
function Auxiliary.indoval(e, re, rp)
  return rp == 1 - e:GetHandlerPlayer()  -- L829
end
```

```lua
function Auxiliary.indsval(e, re, rp)
  return rp == e:GetHandlerPlayer()  -- L825
end
```

```lua
function Auxiliary.mzctcheck(g, tp)
  return Duel.GetMZoneCount(tp, g) > 0  -- L1164
end
```

```lua
function Auxiliary.mzctcheckrel(g, tp, reason)
  reason = reason or REASON_COST  -- L1172
  return Duel.GetMZoneCount(tp, g) > 0 and Duel.CheckReleaseGroupEx(tp, Auxiliary.IsInGroup, #g, reason, false, nil, g)  -- L1173
end
```

```lua
function Auxiliary.nbcon(tp, re)
  local rc = re:GetHandler()  -- L1416
  return Duel.IsPlayerCanRemove(tp) and (not rc:IsRelateToEffect(re) or rc:IsAbleToRemove())  -- L1417
end
```

```lua
function Auxiliary.nbtg(e, tp, eg, ep, ev, re, r, rp, chk)
  if chk == 0 then  -- L1421
    return Auxiliary.nbcon(tp, re)  -- L1421
  end
  Duel.SetOperationInfo(0, CATEGORY_NEGATE, eg, 1, 0, 0)  -- L1422
  if re:GetHandler():IsRelateToEffect(re) then  -- L1423
    Duel.SetOperationInfo(0, CATEGORY_REMOVE, eg, 1, 0, 0)  -- L1424
  end
  if re:GetActivateLocation() == LOCATION_GRAVE then  -- L1426
    e:SetCategory(e:GetCategory() | CATEGORY_GRAVE_ACTION)  -- L1427
  else
    e:SetCategory(e:GetCategory() & ~CATEGORY_GRAVE_ACTION)  -- L1429
  end
end
```

```lua
function Auxiliary.ndcon(tp, re)
  local rc = re:GetHandler()  -- L1434
  return re:IsHasType(EFFECT_TYPE_ACTIVATE) or not rc:IsRelateToEffect(re) or rc:IsAbleToDeck()  -- L1435
end
```

```lua
function Auxiliary.nzatk(c)
  return c:IsFaceup() and c:GetAttack() > 0  -- L841
end
```

```lua
function Auxiliary.nzdef(c)
  return c:IsFaceup() and c:GetDefense() > 0  -- L845
end
```

```lua
function Auxiliary.qlifilter(e, te)
  if te:IsActiveType(TYPE_MONSTER) and te:IsActivated() then  -- L893
    local lv = e:GetHandler():GetLevel()  -- L894
    local ec = te:GetOwner()  -- L895
    if ec:IsType(TYPE_LINK) then  -- L896
      return false  -- L897
    elseif ec:IsType(TYPE_XYZ) then  -- L896
      return ec:GetOriginalRank() < lv  -- L899
    else
      return ec:GetOriginalLevel() < lv  -- L901
    end
  else
    return false  -- L904
  end
end
```

```lua
function Auxiliary.sumreg(e, tp, eg, ep, ev, re, r, rp)
  local tc = eg:GetFirst()  -- L849
  local code = e:GetLabel()  -- L850
  while tc do  -- L851
    if tc:GetOriginalCode() == code then  -- L852
      tc:RegisterFlagEffect(code, RESET_EVENT + RESETS_STANDARD + RESET_PHASE + PHASE_END, 0, 1)  -- L853
    end
    tc = eg:GetNext()  -- L855
  end
end
```

```lua
function Auxiliary.tgoval(e, re, rp)
  return rp == 1 - e:GetHandlerPlayer()  -- L837
end
```

```lua
function Auxiliary.tgsval(e, re, rp)
  return rp == e:GetHandlerPlayer()  -- L833
end
```

```lua
function Auxiliary.tkfcon(e, tp)
  if tp == nil and e ~= nil then  -- L875
    tp = e:GetHandlerPlayer()  -- L875
  end
  return Duel.IsExistingMatchingCard(Card.IsType, tp, LOCATION_ONFIELD, 0, 1, nil, TYPE_TOKEN)  -- L876
end
```

```lua
function GetID()
  local offset = self_code < 100000000 and 1 or 100  -- L9
  return self_table, self_code, offset  -- L10
end
```

```lua
function Group.CheckSubGroup(g, f, min, max, ...)
  min = min or 1  -- L1231
  max = max or #g  -- L1232
  if min > max then  -- L1233
    return false  -- L1233
  end
  local ext_params = {...}  -- L1234
  local sg = Duel.GrabSelectedCard()  -- L1235
  if #sg > max or #(g + sg) < min then  -- L1236
    return false  -- L1236
  end
  if #sg == max and (not f(sg, ...) or Auxiliary.GCheckAdditional and not Auxiliary.GCheckAdditional(sg, nil, g)) then  -- L1237
    return false  -- L1237
  end
  if #sg >= min and #sg <= max and f(sg, ...) and (not Auxiliary.GCheckAdditional or Auxiliary.GCheckAdditional(sg, nil, g)) then  -- L1238
    return true  -- L1238
  end
  local eg = g:Clone()  -- L1239
  for c in Auxiliary.Next(g - sg) do  -- L1240
    if Auxiliary.CheckGroupRecursive(c, sg, eg, f, min, max, ext_params) then  -- L1241
      return true  -- L1241
    end
    eg:RemoveCard(c)  -- L1242
  end
  return false  -- L1244
end
```

```lua
function Group.CheckSubGroupEach(g, checks, f, ...)
  if f == nil then  -- L1339
    f = Auxiliary.TRUE  -- L1339
  end
  if #g < #checks then  -- L1340
    return false  -- L1340
  end
  local ext_params = {...}  -- L1341
  local sg = Group.CreateGroup()  -- L1342
  return g:IsExists(Auxiliary.CheckGroupRecursiveEach, 1, sg, sg, g, f, checks, ext_params)  -- L1343
end
```

```lua
function Group.SelectSubGroup(g, tp, f, cancelable, min, max, ...)
  Auxiliary.SubGroupCaptured = Group.CreateGroup()  -- L1256
  min = min or 1  -- L1257
  max = max or #g  -- L1258
  local ext_params = {...}  -- L1259
  local sg = Group.CreateGroup()  -- L1260
  local fg = Duel.GrabSelectedCard()  -- L1261
  if #fg > max or min > max or #(g + fg) < min then  -- L1262
    return nil  -- L1262
  end
  for tc in Auxiliary.Next(fg) do  -- L1263
    fg:SelectUnselect(sg, tp, false, false, min, max)  -- L1264
  end
  sg:Merge(fg)  -- L1266
  local finish = (#sg >= min and #sg <= max and f(sg, ...))  -- L1267
  while #sg < max do  -- L1268
    local cg = Group.CreateGroup()  -- L1269
    local eg = g:Clone()  -- L1270
    for c in Auxiliary.Next(g - sg) do  -- L1271
      if not cg:IsContains(c) then  -- L1272
        if Auxiliary.CheckGroupRecursiveCapture(c, sg, eg, f, min, max, ext_params) then  -- L1273
          cg:Merge(Auxiliary.SubGroupCaptured)  -- L1274
        else
          eg:RemoveCard(c)  -- L1276
        end
      end
    end
    cg:Sub(sg)  -- L1280
    finish = (#sg >= min and #sg <= max and f(sg, ...))  -- L1281
    if #cg == 0 then  -- L1282
      break  -- L1282
    end
    local cancel = not finish and cancelable  -- L1283
    local tc = cg:SelectUnselect(sg, tp, finish, cancel, min, max)  -- L1284
    if not tc then  -- L1285
      break  -- L1285
    end
    if not fg:IsContains(tc) then  -- L1286
      if not sg:IsContains(tc) then  -- L1287
        sg:AddCard(tc)  -- L1288
        if #sg == max then  -- L1289
          finish = true  -- L1289
        end
      else
        sg:RemoveCard(tc)  -- L1291
      end
    elseif cancelable then  -- L1286
      return nil  -- L1294
    end
  end
  if finish then  -- L1297
    return sg  -- L1298
  else
    return nil  -- L1300
  end
end
```

```lua
function Group.SelectSubGroupEach(g, tp, checks, cancelable, f, ...)
  if cancelable == nil then  -- L1354
    cancelable = false  -- L1354
  end
  if f == nil then  -- L1355
    f = Auxiliary.TRUE  -- L1355
  end
  local ct = #checks  -- L1356
  local ext_params = {...}  -- L1357
  local sg = Group.CreateGroup()  -- L1358
  local finish = false  -- L1359
  while #sg < ct do  -- L1360
    local cg = g:Filter(Auxiliary.CheckGroupRecursiveEach, sg, sg, g, f, checks, ext_params)  -- L1361
    if #cg == 0 then  -- L1362
      break  -- L1362
    end
    local tc = cg:SelectUnselect(sg, tp, false, cancelable, ct, ct)  -- L1363
    if not tc then  -- L1364
      break  -- L1364
    end
    if not sg:IsContains(tc) then  -- L1365
      sg:AddCard(tc)  -- L1366
      if #sg == ct then  -- L1367
        finish = true  -- L1367
      end
    else
      sg:Clear()  -- L1369
    end
  end
  if finish then  -- L1372
    return sg  -- L1373
  else
    return nil  -- L1375
  end
end
```

```lua
function bit.band(a, b)
  return a & b  -- L16
end
```

```lua
function bit.bnot(a)
  return ~a  -- L31
end
```

```lua
function bit.bor(a, b)
  return a | b  -- L19
end
```

```lua
function bit.bxor(a, b)
  return a ~ b  -- L22
end
```

```lua
function bit.extract(r, field, width)
  width = width or 1  -- L41
  local f, m = fieldargs(field, width)  -- L42
  return (r >> f) & m  -- L43
end
```

```lua
function bit.lshift(a, b)
  return a << b  -- L25
end
```

```lua
function bit.replace(r, v, field, width)
  width = width or 1  -- L46
  local f, m = fieldargs(field, width)  -- L47
  return (r & ~(m << f)) | ((v & m) << f)  -- L48
end
```

```lua
function bit.rshift(a, b)
  return a >> b  -- L28
end
```

```lua
function fieldargs(f, width)
  local w = width or 1  -- L34
  assert(f >= 0, "field cannot be negative")  -- L35
  assert(w > 0, "width must be positive")  -- L36
  assert(f + w <= 32, "trying to access non-existent bits")  -- L37
  return f, ~(-1 << w)  -- L38
end
```

顶层语句（文件级）

```lua
Auxiliary = {}  -- L1
aux = Auxiliary  -- L2
POS_FACEUP_DEFENCE = POS_FACEUP_DEFENSE  -- L3
POS_FACEDOWN_DEFENCE = POS_FACEDOWN_DEFENSE  -- L4
RACE_CYBERS = RACE_CYBERSE  -- L5
NULL_VALUE = -10  -- L6
bit = {}  -- L14
Auxiliary.GCheckAdditional = function(sg, c, g)
  return true  -- L56
end  -- L56
Auxiliary.xyz_number = {}  -- L59
Auxiliary.idx_table = table.pack(1, 2, 3, 4, 5, 6, 7, 8)  -- L77
Auxiliary.disfilter1 = Auxiliary.NegateAnyFilter  -- L762
Auxiliary.SubGroupCaptured = nil  -- L1195
Auxiliary.merge_single_effect_codes = {}  -- L1634
Auxiliary.quick_effect_filter = {}  -- L1924
Auxiliary.quick_effect_filter[90351981] = Auxiliary.OrcustratedBabelFilter  -- L1925
Auxiliary.quick_effect_filter[95937545] = Auxiliary.GoldenAllureQueenFilter  -- L1926

```

## 3. 效果与属性装配（被动效果也在其中）

- （本脚本无效果记录）

## 4. 义务账（冻结总账逐实例）

- 试点闭合认领（该脚本）：75 条（试点只覆盖 8 张卡 + 4 个库函数域，范围外的 0 不代表未翻译）

| 义务 | 状态 | 缺口族 | 位点 | 试点认领 | 示例键 |
|---|---|---|---|---|---|
| O-ACTION | gap | G-action | 19 | 0 | `script/utility.lua#/functions/Auxiliary.ArcanaCoinOperation/body/body/3/orelse/body/0/values/0#O-ACTION` |
| O-ACTION | translated | — | 13 | 0 | `script/utility.lua#/functions/Auxiliary.DrytronSpSummonCost/body/body/24/branches/0/body/body/1/expr#O-ACTION` |
| O-REPR-STRUCT | gap | G-structure | 2393 | 39 | `script/utility.lua#/functions/Auxiliary.AND/body/body/0#O-REPR-STRUCT` |
| O-DECL-ATTR | gap | G-decl | 210 | 6 | `script/utility.lua#/functions/Auxiliary.AddBanishRedirect/body/body/2/expr#O-DECL-ATTR` |
| O-TRIGGER | gap | G-trigger | 37 | 1 | `script/utility.lua#/functions/Auxiliary.AddBanishRedirect/body/body/3/expr#O-TRIGGER#effect_code_contextual` |
| O-CONDITION | gap | G-condition | 9 | 1 | `script/utility.lua#/functions/Auxiliary.AddBanishRedirect/body/body/5/expr#O-CONDITION#handler_condition` |
| O-COST | gap | G-cost | 2 | 0 | `script/utility.lua#/functions/Auxiliary.AddDrytronSpSummonEffect/body/body/3/expr#O-COST#handler_cost` |
| O-TARGET | gap | G-target | 13 | 0 | `script/utility.lua#/functions/Auxiliary.AddDrytronSpSummonEffect/body/body/4/expr#O-TARGET#handler_target` |
| O-OPERATION | gap | G-oper | 30 | 1 | `script/utility.lua#/functions/Auxiliary.AddBanishRedirect/body/body/6/expr#O-OPERATION#handler_value` |
| O-LIMIT | gap | G-limit | 3 | 0 | `script/utility.lua#/functions/Auxiliary.BeginPuzzle/body/body/3/expr#O-LIMIT#effect_count_limit` |
| O-DURATION | gap | G-duration | 9 | 0 | `script/utility.lua#/functions/Auxiliary.BecomeOriginalCode/body/body/7/expr#O-DURATION#effect_duration` |
| O-REG | gap | G-reg | 49 | 1 | `script/utility.lua#/functions/Auxiliary.AddBanishRedirect/body/body/1/values/0#O-REG` |
| O-DEP | gap | G-dep | 801 | 13 | `script/utility.lua#/functions/Auxiliary.AddBanishRedirect/body/body/2/expr#O-DEP` |
| O-DEP | gap | G-helper | 71 | 13 | `script/utility.lua#/functions/Auxiliary.AND/body/body/1/values/0/body/body/1/body/body/0/values/0#O-DEP` |
| O-DEP | gap | G-dynamic | 1 | 13 | `script/utility.lua#/functions/Auxiliary.CheckGroupRecursiveEach/body/body/0/branches/0/cond/operand#O-DEP` |
| O-IDENT | gap | G-identity | 787 | 13 | `script/utility.lua#/functions/Auxiliary.AND/body/body/1/values/0/body/body/1/body/body/0/values/0#O-IDENT` |
| O-FIDELITY | gap | G-fidelity | 1 | 0 | `script/utility.lua#/source#O-FIDELITY` |

## 5. 依赖义务位点（O-DEP）

- `/functions/Auxiliary.AND/body/body/1/values/0/body/body/1/body/body/0/values/0` callee=name/f L102 status=gap gap=G-helper
- `/functions/Auxiliary.AND/body/body/1/values/0/body/body/1/iter_exprs/0` callee=name/ipairs L101 status=gap gap=G-helper
- `/functions/Auxiliary.AddBanishRedirect/body/body/0/branches/0/cond/lhs` callee=name/type L1884 status=gap gap=G-helper
- `/functions/Auxiliary.AddBanishRedirect/body/body/2/expr` callee=field/SetType L1888 status=gap gap=G-dep
- `/functions/Auxiliary.AddBanishRedirect/body/body/3/expr` callee=field/SetCode L1889 status=gap gap=G-dep
- `/functions/Auxiliary.AddBanishRedirect/body/body/4/expr` callee=field/SetProperty L1890 status=gap gap=G-dep
- `/functions/Auxiliary.AddBanishRedirect/body/body/5/expr` callee=field/SetCondition L1891 status=gap gap=G-dep
- `/functions/Auxiliary.AddBanishRedirect/body/body/6/expr` callee=field/SetValue L1892 status=gap gap=G-dep
- `/functions/Auxiliary.AddBanishRedirect/body/body/7/expr` callee=field/RegisterEffect L1893 status=gap gap=G-dep
- `/functions/Auxiliary.AddCodeList/body/body/0/branches/0/cond` callee=field/IsStatus L534 status=gap gap=G-dep
- `/functions/Auxiliary.AddCodeList/body/body/1/branches/0/body/body/0/values/0` callee=name/getmetatable L536 status=gap gap=G-helper
- `/functions/Auxiliary.AddCodeList/body/body/1/branches/0/body/body/2/iter_exprs/0` callee=name/ipairs L538 status=gap gap=G-helper
- `/functions/Auxiliary.AddCodeList/body/body/1/orelse/body/0/iter_exprs/0` callee=name/ipairs L542 status=gap gap=G-helper
- `/functions/Auxiliary.AddDrytronSpSummonEffect/body/body/1/expr` callee=field/SetType L1001 status=gap gap=G-dep
- `/functions/Auxiliary.AddDrytronSpSummonEffect/body/body/2/expr` callee=field/SetRange L1002 status=gap gap=G-dep
- `/functions/Auxiliary.AddDrytronSpSummonEffect/body/body/3/expr` callee=field/SetCost L1003 status=gap gap=G-dep
- `/functions/Auxiliary.AddDrytronSpSummonEffect/body/body/4/expr` callee=field/SetTarget L1004 status=gap gap=G-dep
- `/functions/Auxiliary.AddDrytronSpSummonEffect/body/body/5/expr` callee=field/SetOperation L1005 status=gap gap=G-dep
- `/functions/Auxiliary.AddDrytronSpSummonEffect/body/body/5/expr/args/0` callee=field/DrytronSpSummonOperation L1005 status=gap gap=G-dep
- `/functions/Auxiliary.AddDrytronSpSummonEffect/body/body/6/expr` callee=field/RegisterEffect L1006 status=gap gap=G-dep
- `/functions/Auxiliary.AddDrytronSpSummonEffect/body/body/7/expr` callee=field/AddCustomActivityCounter L1007 status=gap gap=G-dep
- `/functions/Auxiliary.AddEquipSpellEffect/body/body/0/values/0/lhs/lhs/expr/lhs` callee=name/type L1835 status=gap gap=G-helper
- `/functions/Auxiliary.AddEquipSpellEffect/body/body/10/branches/0/body/body/0/expr` callee=field/RegisterEffect L1849 status=gap gap=G-dep
- `/functions/Auxiliary.AddEquipSpellEffect/body/body/12/expr` callee=field/SetType L1853 status=gap gap=G-dep
- `/functions/Auxiliary.AddEquipSpellEffect/body/body/13/expr` callee=field/SetCode L1854 status=gap gap=G-dep
- `/functions/Auxiliary.AddEquipSpellEffect/body/body/14/expr` callee=field/SetProperty L1855 status=gap gap=G-dep
- `/functions/Auxiliary.AddEquipSpellEffect/body/body/15/expr` callee=field/SetValue L1856 status=gap gap=G-dep
- `/functions/Auxiliary.AddEquipSpellEffect/body/body/16/expr` callee=field/RegisterEffect L1857 status=gap gap=G-dep
- `/functions/Auxiliary.AddEquipSpellEffect/body/body/4/expr` callee=field/SetCategory L1840 status=gap gap=G-dep
- `/functions/Auxiliary.AddEquipSpellEffect/body/body/5/expr` callee=field/SetType L1841 status=gap gap=G-dep
- `/functions/Auxiliary.AddEquipSpellEffect/body/body/6/expr` callee=field/SetCode L1842 status=gap gap=G-dep
- `/functions/Auxiliary.AddEquipSpellEffect/body/body/7/expr` callee=field/SetProperty L1843 status=gap gap=G-dep
- `/functions/Auxiliary.AddEquipSpellEffect/body/body/8/branches/0/body/body/0/expr` callee=field/SetTarget L1845 status=gap gap=G-dep
- `/functions/Auxiliary.AddEquipSpellEffect/body/body/8/branches/0/body/body/0/expr/args/0` callee=field/EquipSpellTarget L1845 status=gap gap=G-dep
- `/functions/Auxiliary.AddEquipSpellEffect/body/body/9/expr` callee=field/SetOperation L1847 status=gap gap=G-dep
- `/functions/Auxiliary.AddEquipSpellEffect/body/body/9/expr/args/0` callee=field/EquipSpellOperation L1847 status=gap gap=G-dep
- `/functions/Auxiliary.AddMaterialCodeList/body/body/0/branches/0/cond` callee=field/IsStatus L499 status=gap gap=G-dep
- `/functions/Auxiliary.AddMaterialCodeList/body/body/2/iter_exprs/0` callee=name/ipairs L501 status=gap gap=G-helper
- `/functions/Auxiliary.AddMaterialCodeList/body/body/3/branches/0/body/body/0/values/0` callee=name/getmetatable L505 status=gap gap=G-helper
- `/functions/Auxiliary.AddMaterialCodeList/body/body/4/body/body/0/expr` callee=field/AddCodeList L509 status=gap gap=G-dep
- `/functions/Auxiliary.AddMaterialCodeList/body/body/4/iter_exprs/0` callee=name/pairs L508 status=gap gap=G-helper
- `/functions/Auxiliary.AddSetNameMonsterList/body/body/0/branches/0/cond` callee=field/IsStatus L554 status=gap gap=G-dep
- `/functions/Auxiliary.AddSetNameMonsterList/body/body/1/branches/0/body/body/0/values/0` callee=name/getmetatable L556 status=gap gap=G-helper
- `/functions/Auxiliary.AddSetNameMonsterList/body/body/1/branches/0/body/body/2/iter_exprs/0` callee=name/ipairs L558 status=gap gap=G-helper
- `/functions/Auxiliary.AddSetNameMonsterList/body/body/1/orelse/body/0/iter_exprs/0` callee=name/ipairs L562 status=gap gap=G-helper
- `/functions/Auxiliary.AddThisCardInGraveAlreadyCheck/body/body/1/expr` callee=field/SetType L1501 status=gap gap=G-dep
- `/functions/Auxiliary.AddThisCardInGraveAlreadyCheck/body/body/2/expr` callee=field/SetCode L1502 status=gap gap=G-dep
- `/functions/Auxiliary.AddThisCardInGraveAlreadyCheck/body/body/3/expr` callee=field/SetCondition L1503 status=gap gap=G-dep
- `/functions/Auxiliary.AddThisCardInGraveAlreadyCheck/body/body/4/expr` callee=field/RegisterEffect L1504 status=gap gap=G-dep
- `/functions/Auxiliary.AddUrsarcticSpSummonEffect/body/body/1/expr` callee=field/SetCategory L940 status=gap gap=G-dep
- `/functions/Auxiliary.AddUrsarcticSpSummonEffect/body/body/10/expr` callee=field/RegisterEffect L949 status=gap gap=G-dep
- `/functions/Auxiliary.AddUrsarcticSpSummonEffect/body/body/2/expr` callee=field/SetType L941 status=gap gap=G-dep
- `/functions/Auxiliary.AddUrsarcticSpSummonEffect/body/body/3/expr` callee=field/SetCode L942 status=gap gap=G-dep
- `/functions/Auxiliary.AddUrsarcticSpSummonEffect/body/body/4/expr` callee=field/SetRange L943 status=gap gap=G-dep
- `/functions/Auxiliary.AddUrsarcticSpSummonEffect/body/body/5/expr` callee=field/SetHintTiming L944 status=gap gap=G-dep
- `/functions/Auxiliary.AddUrsarcticSpSummonEffect/body/body/6/expr` callee=field/SetCondition L945 status=gap gap=G-dep
- `/functions/Auxiliary.AddUrsarcticSpSummonEffect/body/body/7/expr` callee=field/SetCost L946 status=gap gap=G-dep
- `/functions/Auxiliary.AddUrsarcticSpSummonEffect/body/body/8/expr` callee=field/SetTarget L947 status=gap gap=G-dep
- `/functions/Auxiliary.AddUrsarcticSpSummonEffect/body/body/9/expr` callee=field/SetOperation L948 status=gap gap=G-dep
- `/functions/Auxiliary.AdjacentFilter/body/body/0/values/0` callee=field/GetFieldIndex L682 status=gap gap=G-dep
- `/functions/Auxiliary.AdjacentFilter/body/body/2/values/0/lhs/expr/rhs/lhs` callee=field/abs L686 status=gap gap=G-dep
- `/functions/Auxiliary.AdjacentFilter/body/body/2/values/0/rhs/expr/lhs/lhs` callee=field/abs L686 status=gap gap=G-dep
- `/functions/Auxiliary.ArcanaCoinOperation/body/body/0/values/0` callee=field/GetHandler L286 status=gap gap=G-dep
- `/functions/Auxiliary.ArcanaCoinOperation/body/body/3/branches/0/body/body/0/values/0/rhs` callee=field/SelectOption L290 status=gap gap=G-dep
- `/functions/Auxiliary.ArcanaCoinOperation/body/body/3/branches/0/cond` callee=field/IsPlayerAffectedByEffect L289 status=gap gap=G-dep
- `/functions/Auxiliary.ArcanaCoinOperation/body/body/4/branches/0/cond/lhs/operand` callee=field/IsRelateToEffect L295 status=gap gap=G-dep
- `/functions/Auxiliary.ArcanaCoinOperation/body/body/4/branches/0/cond/rhs` callee=field/IsFacedown L295 status=gap gap=G-dep
- `/functions/Auxiliary.ArcanaCoinOperation/body/body/5/branches/0/body/body/0/expr` callee=field/RegisterFlagEffect L297 status=gap gap=G-dep
- `/functions/Auxiliary.ArcanaCoinOperation/body/body/6/expr` callee=field/RegisterFlagEffect L299 status=gap gap=G-dep
- `/functions/Auxiliary.ArcanaCoinTarget/body/body/1/expr` callee=field/SetOperationInfo L283 status=gap gap=G-dep
- `/functions/Auxiliary.ArcanaCondition/body/body/0/values/0/lhs` callee=chained_call/GetFlagEffect L305 status=gap gap=G-dep
- `/functions/Auxiliary.ArcanaCondition/body/body/0/values/0/lhs/obj` callee=field/GetHandler L305 status=gap gap=G-dep
- `/functions/Auxiliary.AtkEqualsDef/body/body/0/branches/0/cond/lhs/operand` callee=field/IsType L1116 status=gap gap=G-dep
- `/functions/Auxiliary.AtkEqualsDef/body/body/0/branches/0/cond/rhs` callee=field/IsType L1116 status=gap gap=G-dep
- `/functions/Auxiliary.AtkEqualsDef/body/body/1/branches/0/cond/lhs` callee=field/GetAttack L1117 status=gap gap=G-dep
- `/functions/Auxiliary.AtkEqualsDef/body/body/1/branches/0/cond/rhs` callee=field/GetDefense L1117 status=gap gap=G-dep
- `/functions/Auxiliary.AtkEqualsDef/body/body/2/values/0/lhs` callee=field/IsLocation L1118 status=gap gap=G-dep
- `/functions/Auxiliary.AtkEqualsDef/body/body/2/values/0/rhs/lhs/lhs` callee=field/GetTextAttack L1118 status=gap gap=G-dep
- `/functions/Auxiliary.AtkEqualsDef/body/body/2/values/0/rhs/rhs/lhs` callee=field/GetTextDefense L1118 status=gap gap=G-dep
- `/functions/Auxiliary.BanishRedirectCondition/body/body/0/values/0` callee=chained_call/IsFaceup L1898 status=gap gap=G-dep
- `/functions/Auxiliary.BanishRedirectCondition/body/body/0/values/0/obj` callee=field/GetHandler L1898 status=gap gap=G-dep
- `/functions/Auxiliary.BecomeOriginalCode/body/body/1/values/0` callee=field/GetOriginalCodeRule L1951 status=gap gap=G-dep
- `/functions/Auxiliary.BecomeOriginalCode/body/body/3/expr` callee=field/SetType L1953 status=gap gap=G-dep
- `/functions/Auxiliary.BecomeOriginalCode/body/body/4/expr` callee=field/SetCode L1954 status=gap gap=G-dep
- `/functions/Auxiliary.BecomeOriginalCode/body/body/5/expr` callee=field/SetProperty L1955 status=gap gap=G-dep
- `/functions/Auxiliary.BecomeOriginalCode/body/body/6/expr` callee=field/SetValue L1956 status=gap gap=G-dep
- `/functions/Auxiliary.BecomeOriginalCode/body/body/7/expr` callee=field/SetReset L1957 status=gap gap=G-dep
- `/functions/Auxiliary.BecomeOriginalCode/body/body/8/expr` callee=field/RegisterEffect L1958 status=gap gap=G-dep
- `/functions/Auxiliary.BeginPuzzle/body/body/1/expr` callee=field/SetType L126 status=gap gap=G-dep
- `/functions/Auxiliary.BeginPuzzle/body/body/10/expr` callee=field/SetTargetRange L135 status=gap gap=G-dep
- `/functions/Auxiliary.BeginPuzzle/body/body/13/expr` callee=field/SetType L138 status=gap gap=G-dep
- `/functions/Auxiliary.BeginPuzzle/body/body/14/expr` callee=field/SetProperty L139 status=gap gap=G-dep
- `/functions/Auxiliary.BeginPuzzle/body/body/15/expr` callee=field/SetCode L140 status=gap gap=G-dep
- `/functions/Auxiliary.BeginPuzzle/body/body/16/expr` callee=field/SetTargetRange L141 status=gap gap=G-dep
- `/functions/Auxiliary.BeginPuzzle/body/body/2/expr` callee=field/SetCode L127 status=gap gap=G-dep
- `/functions/Auxiliary.BeginPuzzle/body/body/3/expr` callee=field/SetCountLimit L128 status=gap gap=G-dep
- `/functions/Auxiliary.BeginPuzzle/body/body/4/expr` callee=field/SetOperation L129 status=gap gap=G-dep
- `/functions/Auxiliary.BeginPuzzle/body/body/7/expr` callee=field/SetType L132 status=gap gap=G-dep
- `/functions/Auxiliary.BeginPuzzle/body/body/8/expr` callee=field/SetProperty L133 status=gap gap=G-dep
- `/functions/Auxiliary.BeginPuzzle/body/body/9/expr` callee=field/SetCode L134 status=gap gap=G-dep
- `/functions/Auxiliary.ChangeBattleDamage/body/body/0/values/0/body/body/0/branches/0/body/body/0/branches/0/cond/lhs` callee=field/GetOwnerPlayer L729 status=gap gap=G-dep
- `/functions/Auxiliary.ChangeBattleDamage/body/body/0/values/0/body/body/0/branches/1/body/body/0/branches/0/cond/lhs` callee=field/GetOwnerPlayer L735 status=gap gap=G-dep
- `/functions/Auxiliary.CheckGroupRecursive/body/body/0/expr` callee=field/AddCard L1197 status=gap gap=G-dep
- `/functions/Auxiliary.CheckGroupRecursive/body/body/1/branches/0/body/body/0/expr` callee=field/RemoveCard L1199 status=gap gap=G-dep
- `/functions/Auxiliary.CheckGroupRecursive/body/body/1/branches/0/cond/rhs/operand` callee=field/GCheckAdditional L1198 status=gap gap=G-dep
- `/functions/Auxiliary.CheckGroupRecursive/body/body/2/values/0/lhs/expr/rhs` callee=name/f L1202 status=gap gap=G-helper
- `/functions/Auxiliary.CheckGroupRecursive/body/body/2/values/0/lhs/expr/rhs/args/1` callee=field/unpack L1202 status=gap gap=G-dep
- `/functions/Auxiliary.CheckGroupRecursive/body/body/2/values/0/rhs/expr/rhs` callee=field/IsExists L1202 status=gap gap=G-dep
- `/functions/Auxiliary.CheckGroupRecursive/body/body/3/expr` callee=field/RemoveCard L1204 status=gap gap=G-dep
- `/functions/Auxiliary.CheckGroupRecursiveCapture/body/body/0/expr` callee=field/AddCard L1208 status=gap gap=G-dep
- `/functions/Auxiliary.CheckGroupRecursiveCapture/body/body/1/branches/0/body/body/0/expr` callee=field/RemoveCard L1210 status=gap gap=G-dep
- `/functions/Auxiliary.CheckGroupRecursiveCapture/body/body/1/branches/0/cond/rhs/operand` callee=field/GCheckAdditional L1209 status=gap gap=G-dep
- `/functions/Auxiliary.CheckGroupRecursiveCapture/body/body/2/values/0/rhs` callee=name/f L1213 status=gap gap=G-helper
- `/functions/Auxiliary.CheckGroupRecursiveCapture/body/body/2/values/0/rhs/args/1` callee=field/unpack L1213 status=gap gap=G-dep
- `/functions/Auxiliary.CheckGroupRecursiveCapture/body/body/3/branches/0/body/body/0/expr` callee=field/Clear L1215 status=gap gap=G-dep
- `/functions/Auxiliary.CheckGroupRecursiveCapture/body/body/3/branches/0/body/body/1/expr` callee=field/Merge L1216 status=gap gap=G-dep
- `/functions/Auxiliary.CheckGroupRecursiveCapture/body/body/3/orelse/body/0/values/0/rhs` callee=field/IsExists L1218 status=gap gap=G-dep
- `/functions/Auxiliary.CheckGroupRecursiveCapture/body/body/4/expr` callee=field/RemoveCard L1220 status=gap gap=G-dep
- `/functions/Auxiliary.CheckGroupRecursiveEach/body/body/0/branches/0/cond/operand` callee=dynindex/None L1315 status=gap gap=G-dynamic
- `/functions/Auxiliary.CheckGroupRecursiveEach/body/body/1/expr` callee=field/AddCard L1318 status=gap gap=G-dep
- `/functions/Auxiliary.CheckGroupRecursiveEach/body/body/2/branches/0/body/body/0/expr` callee=field/RemoveCard L1320 status=gap gap=G-dep
- `/functions/Auxiliary.CheckGroupRecursiveEach/body/body/2/branches/0/cond/rhs/operand` callee=field/GCheckAdditional L1319 status=gap gap=G-dep
- `/functions/Auxiliary.CheckGroupRecursiveEach/body/body/4/branches/0/body/body/0/values/0` callee=name/f L1325 status=gap gap=G-helper
- `/functions/Auxiliary.CheckGroupRecursiveEach/body/body/4/branches/0/body/body/0/values/0/args/1` callee=field/unpack L1325 status=gap gap=G-dep
- `/functions/Auxiliary.CheckGroupRecursiveEach/body/body/4/orelse/body/0/values/0` callee=field/IsExists L1327 status=gap gap=G-dep
- `/functions/Auxiliary.CheckGroupRecursiveEach/body/body/5/expr` callee=field/RemoveCard L1329 status=gap gap=G-dep
- `/functions/Auxiliary.CheckUnionEquip/body/body/0/values/0` callee=field/GetUnionCount L336 status=gap gap=G-dep
- `/functions/Auxiliary.CreateChecks/body/body/1/body/body/0/values/0/body/body/0/values/0` callee=name/f L1310 status=gap gap=G-helper
- `/functions/Auxiliary.CreateMaterialReasonCardRelation/body/body/1/expr` callee=field/SetType L861 status=gap gap=G-dep
- `/functions/Auxiliary.CreateMaterialReasonCardRelation/body/body/2/expr` callee=field/SetCode L862 status=gap gap=G-dep
- `/functions/Auxiliary.CreateMaterialReasonCardRelation/body/body/3/expr` callee=field/SetProperty L863 status=gap gap=G-dep
- `/functions/Auxiliary.CreateMaterialReasonCardRelation/body/body/4/expr` callee=field/SetOperation L864 status=gap gap=G-dep
- `/functions/Auxiliary.CreateMaterialReasonCardRelation/body/body/5/expr` callee=field/SetLabelObject L865 status=gap gap=G-dep
- `/functions/Auxiliary.CreateMaterialReasonCardRelation/body/body/6/expr` callee=field/RegisterEffect L866 status=gap gap=G-dep
- `/functions/Auxiliary.DimensionalFissureTarget/body/body/0/values/0/lhs/lhs/lhs/lhs` callee=field/GetOriginalType L1938 status=gap gap=G-dep
- `/functions/Auxiliary.DimensionalFissureTarget/body/body/0/values/0/lhs/rhs/operand` callee=field/IsLocation L1938 status=gap gap=G-dep
- `/functions/Auxiliary.DimensionalFissureTarget/body/body/0/values/0/rhs/operand` callee=field/IsType L1938 status=gap gap=G-dep
- `/functions/Auxiliary.DragonXyzSpSummonType/body/body/0/values/0/lhs` callee=field/GetOriginalCode L1087 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronCostFilter/body/body/0/values/0/lhs/lhs/lhs/expr/lhs` callee=field/IsSetCard L1014 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronCostFilter/body/body/0/values/0/lhs/lhs/lhs/expr/rhs` callee=field/IsType L1014 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronCostFilter/body/body/0/values/0/lhs/lhs/rhs` callee=field/IsType L1014 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronCostFilter/body/body/0/values/0/lhs/rhs/lhs` callee=field/GetMZoneCount L1014 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronCostFilter/body/body/0/values/0/rhs/expr/lhs` callee=field/IsControler L1014 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronCostFilter/body/body/0/values/0/rhs/expr/rhs` callee=field/IsFaceup L1014 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronCounterFilter/body/body/0/values/0/operand` callee=field/IsSummonableCard L1011 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronExtraCostFilter/body/body/0/values/0/lhs` callee=field/IsAbleToRemove L1018 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronExtraCostFilter/body/body/0/values/0/rhs` callee=field/IsHasEffect L1018 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonCost/body/body/0/expr` callee=field/SetLabel L1021 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonCost/body/body/1/values/0` callee=chained_call/Filter L1022 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonCost/body/body/1/values/0/args/1` callee=field/GetHandler L1022 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonCost/body/body/1/values/0/obj` callee=field/GetReleaseGroup L1022 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonCost/body/body/10/expr` callee=field/SetTarget L1031 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonCost/body/body/11/expr` callee=field/SetReset L1032 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonCost/body/body/13/values/0/args/0` callee=field/GetHandler L1035 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonCost/body/body/14/expr` callee=field/SetType L1036 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonCost/body/body/15/expr` callee=field/SetCode L1037 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonCost/body/body/16/expr` callee=field/SetProperty L1038 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonCost/body/body/17/expr` callee=field/SetTargetRange L1039 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonCost/body/body/18/expr` callee=field/SetReset L1040 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonCost/body/body/2/values/0` callee=field/GetMatchingGroup L1023 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonCost/body/body/21/values/0` callee=field/Select L1043 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonCost/body/body/22/values/0` callee=field/GetFirst L1044 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonCost/body/body/23/values/0` callee=field/IsHasEffect L1045 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonCost/body/body/24/branches/0/body/body/0/expr` callee=field/UseCountLimit L1047 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonCost/body/body/24/orelse/body/0/expr` callee=field/UseExtraReleaseCount L1050 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonCost/body/body/3/expr` callee=field/Merge L1024 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonCost/body/body/4/branches/0/body/body/0/values/0/rhs/lhs` callee=field/GetCustomActivityCount L1025 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonCost/body/body/5/values/0/args/0` callee=field/GetHandler L1026 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonCost/body/body/6/expr` callee=field/SetType L1027 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonCost/body/body/7/expr` callee=field/SetCode L1028 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonCost/body/body/8/expr` callee=field/SetProperty L1029 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonCost/body/body/9/expr` callee=field/SetTargetRange L1030 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonLimit/body/body/0/values/0/lhs` callee=field/IsSummonableCard L1055 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonLimit/body/body/0/values/0/rhs/lhs/lhs` callee=field/GetOriginalType L1055 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonOperation/body/body/0/values/0/body/body/0/values/0` callee=field/GetHandler L1068 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonOperation/body/body/0/values/0/body/body/1/branches/0/cond/operand` callee=field/IsRelateToEffect L1069 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonOperation/body/body/0/values/0/body/body/2/branches/0/body/body/0/expr` callee=field/CompleteProcedure L1071 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonOperation/body/body/0/values/0/body/body/2/branches/0/body/body/1/expr` callee=name/func L1072 status=gap gap=G-helper
- `/functions/Auxiliary.DrytronSpSummonTarget/body/body/0/values/0/lhs/lhs` callee=field/GetLabel L1058 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonTarget/body/body/0/values/0/rhs/lhs` callee=field/GetLocationCount L1058 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonTarget/body/body/1/branches/0/body/body/0/expr` callee=field/SetLabel L1060 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonTarget/body/body/1/branches/0/body/body/1/values/0/rhs` callee=chained_call/IsCanBeSpecialSummoned L1061 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonTarget/body/body/1/branches/0/body/body/1/values/0/rhs/obj` callee=field/GetHandler L1061 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonTarget/body/body/2/expr` callee=field/SetLabel L1063 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonTarget/body/body/3/expr` callee=field/SetOperationInfo L1064 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonTarget/body/body/3/expr/args/2` callee=field/GetHandler L1064 status=gap gap=G-dep
- `/functions/Auxiliary.DrytronSpSummonType/body/body/0/values/0` callee=field/IsType L1080 status=gap gap=G-dep
- `/functions/Auxiliary.EPDestroyOperation/body/body/0/values/0` callee=field/GetLabelObject L1776 status=gap gap=G-dep
- `/functions/Auxiliary.EPDestroyOperation/body/body/1/branches/0/cond/lhs/lhs` callee=field/GetValueType L1777 status=gap gap=G-dep
- `/functions/Auxiliary.EPDestroyOperation/body/body/1/branches/0/cond/rhs/lhs` callee=field/GetValueType L1777 status=gap gap=G-dep
- `/functions/Auxiliary.EffectCategoryFilter/body/body/0/values/0/body/body/0/values/0` callee=field/IsHasCategory L1966 status=gap gap=G-dep
- `/functions/Auxiliary.EffectPropertyFilter/body/body/0/values/0/body/body/0/values/0` callee=field/IsHasProperty L1974 status=gap gap=G-dep
- `/functions/Auxiliary.EnableArcanaCoin/body/body/1/expr` callee=field/SetDescription L268 status=gap gap=G-dep
- `/functions/Auxiliary.EnableArcanaCoin/body/body/2/expr` callee=field/SetCategory L269 status=gap gap=G-dep
- `/functions/Auxiliary.EnableArcanaCoin/body/body/3/expr` callee=field/SetType L270 status=gap gap=G-dep
- `/functions/Auxiliary.EnableArcanaCoin/body/body/4/expr` callee=field/SetCode L271 status=gap gap=G-dep
- `/functions/Auxiliary.EnableArcanaCoin/body/body/5/expr` callee=field/SetTarget L272 status=gap gap=G-dep
- `/functions/Auxiliary.EnableArcanaCoin/body/body/6/expr` callee=field/SetOperation L273 status=gap gap=G-dep
- `/functions/Auxiliary.EnableArcanaCoin/body/body/7/expr` callee=field/RegisterEffect L274 status=gap gap=G-dep
- `/functions/Auxiliary.EnableArcanaCoin/body/body/8/body/body/0/values/0` callee=field/Clone L276 status=gap gap=G-dep
- `/functions/Auxiliary.EnableArcanaCoin/body/body/8/body/body/1/expr` callee=field/SetCode L277 status=gap gap=G-dep
- `/functions/Auxiliary.EnableArcanaCoin/body/body/8/body/body/2/expr` callee=field/RegisterEffect L278 status=gap gap=G-dep
- `/functions/Auxiliary.EnableArcanaCoin/body/body/8/iter_exprs/0` callee=name/ipairs L275 status=gap gap=G-helper
- `/functions/Auxiliary.EnableBESRemove/body/body/1/expr` callee=field/SetDescription L1744 status=gap gap=G-dep
- `/functions/Auxiliary.EnableBESRemove/body/body/2/expr` callee=field/SetCategory L1745 status=gap gap=G-dep
- `/functions/Auxiliary.EnableBESRemove/body/body/3/expr` callee=field/SetType L1746 status=gap gap=G-dep
- `/functions/Auxiliary.EnableBESRemove/body/body/4/expr` callee=field/SetCode L1747 status=gap gap=G-dep
- `/functions/Auxiliary.EnableBESRemove/body/body/5/expr` callee=field/SetRange L1748 status=gap gap=G-dep
- `/functions/Auxiliary.EnableBESRemove/body/body/6/expr` callee=field/SetCondition L1749 status=gap gap=G-dep
- `/functions/Auxiliary.EnableBESRemove/body/body/7/expr` callee=field/SetTarget L1750 status=gap gap=G-dep
- `/functions/Auxiliary.EnableBESRemove/body/body/8/expr` callee=field/SetOperation L1751 status=gap gap=G-dep
- `/functions/Auxiliary.EnableBESRemove/body/body/9/expr` callee=field/RegisterEffect L1752 status=gap gap=G-dep
- `/functions/Auxiliary.EnableChangeCode/body/body/0/expr` callee=field/AddCodeList L434 status=gap gap=G-dep
- `/functions/Auxiliary.EnableChangeCode/body/body/1/values/0/lhs/lhs/lhs/lhs` callee=field/GetOriginalType L435 status=gap gap=G-dep
- `/functions/Auxiliary.EnableChangeCode/body/body/10/expr` callee=field/SetValue L444 status=gap gap=G-dep
- `/functions/Auxiliary.EnableChangeCode/body/body/11/expr` callee=field/RegisterEffect L445 status=gap gap=G-dep
- `/functions/Auxiliary.EnableChangeCode/body/body/5/expr` callee=field/SetType L439 status=gap gap=G-dep
- `/functions/Auxiliary.EnableChangeCode/body/body/6/expr` callee=field/SetProperty L440 status=gap gap=G-dep
- `/functions/Auxiliary.EnableChangeCode/body/body/7/expr` callee=field/SetCode L441 status=gap gap=G-dep
- `/functions/Auxiliary.EnableChangeCode/body/body/8/expr` callee=field/SetRange L442 status=gap gap=G-dep
- `/functions/Auxiliary.EnableChangeCode/body/body/9/expr` callee=field/SetCondition L443 status=gap gap=G-dep
- `/functions/Auxiliary.EnableExtraDeckSummonCountLimit/body/body/5/expr` callee=field/SetType L488 status=gap gap=G-dep
- `/functions/Auxiliary.EnableExtraDeckSummonCountLimit/body/body/6/expr` callee=field/SetCode L489 status=gap gap=G-dep
- `/functions/Auxiliary.EnableExtraDeckSummonCountLimit/body/body/7/expr` callee=field/SetOperation L490 status=gap gap=G-dep
- `/functions/Auxiliary.EnableNeosReturn/body/body/1/expr` callee=field/SetDescription L225 status=gap gap=G-dep
- `/functions/Auxiliary.EnableNeosReturn/body/body/10/expr` callee=field/RegisterEffect L234 status=gap gap=G-dep
- `/functions/Auxiliary.EnableNeosReturn/body/body/11/values/0` callee=field/Clone L235 status=gap gap=G-dep
- `/functions/Auxiliary.EnableNeosReturn/body/body/12/expr` callee=field/SetType L236 status=gap gap=G-dep
- `/functions/Auxiliary.EnableNeosReturn/body/body/13/expr` callee=field/SetCondition L237 status=gap gap=G-dep
- `/functions/Auxiliary.EnableNeosReturn/body/body/14/expr` callee=field/SetTarget L238 status=gap gap=G-dep
- `/functions/Auxiliary.EnableNeosReturn/body/body/14/expr/args/0` callee=field/NeosReturnTargetOptional L238 status=gap gap=G-dep
- `/functions/Auxiliary.EnableNeosReturn/body/body/15/expr` callee=field/RegisterEffect L239 status=gap gap=G-dep
- `/functions/Auxiliary.EnableNeosReturn/body/body/2/expr` callee=field/SetCategory L226 status=gap gap=G-dep
- `/functions/Auxiliary.EnableNeosReturn/body/body/3/expr` callee=field/SetType L227 status=gap gap=G-dep
- `/functions/Auxiliary.EnableNeosReturn/body/body/4/expr` callee=field/SetCode L228 status=gap gap=G-dep
- `/functions/Auxiliary.EnableNeosReturn/body/body/5/expr` callee=field/SetRange L229 status=gap gap=G-dep
- `/functions/Auxiliary.EnableNeosReturn/body/body/6/expr` callee=field/SetCountLimit L230 status=gap gap=G-dep
- `/functions/Auxiliary.EnableNeosReturn/body/body/7/expr` callee=field/SetCondition L231 status=gap gap=G-dep
- `/functions/Auxiliary.EnableNeosReturn/body/body/8/expr` callee=field/SetTarget L232 status=gap gap=G-dep
- `/functions/Auxiliary.EnableNeosReturn/body/body/8/expr/args/0` callee=field/NeosReturnTargetForced L232 status=gap gap=G-dep
- `/functions/Auxiliary.EnableNeosReturn/body/body/9/expr` callee=field/SetOperation L233 status=gap gap=G-dep
- `/functions/Auxiliary.EnableSpiritReturn/body/body/1/expr` callee=field/SetType L169 status=gap gap=G-dep
- `/functions/Auxiliary.EnableSpiritReturn/body/body/2/expr` callee=field/SetCode L170 status=gap gap=G-dep
- `/functions/Auxiliary.EnableSpiritReturn/body/body/3/expr` callee=field/SetProperty L171 status=gap gap=G-dep
- `/functions/Auxiliary.EnableSpiritReturn/body/body/4/expr` callee=field/SetOperation L172 status=gap gap=G-dep
- `/functions/Auxiliary.EnableSpiritReturn/body/body/5/expr` callee=field/RegisterEffect L173 status=gap gap=G-dep
- `/functions/Auxiliary.EnableSpiritReturn/body/body/6/body/body/0/values/0` callee=field/Clone L175 status=gap gap=G-dep
- `/functions/Auxiliary.EnableSpiritReturn/body/body/6/body/body/1/expr` callee=field/SetCode L176 status=gap gap=G-dep
- `/functions/Auxiliary.EnableSpiritReturn/body/body/6/body/body/2/expr` callee=field/RegisterEffect L177 status=gap gap=G-dep
- `/functions/Auxiliary.EnableSpiritReturn/body/body/6/iter_exprs/0` callee=name/ipairs L174 status=gap gap=G-helper
- `/functions/Auxiliary.EnableUnionAttribute/body/body/0/values/0` callee=field/UnionEquipLimit L349 status=gap gap=G-dep
- `/functions/Auxiliary.EnableUnionAttribute/body/body/10/expr` callee=field/SetProperty L361 status=gap gap=G-dep
- `/functions/Auxiliary.EnableUnionAttribute/body/body/11/expr` callee=field/SetValue L362 status=gap gap=G-dep
- `/functions/Auxiliary.EnableUnionAttribute/body/body/12/expr` callee=field/RegisterEffect L363 status=gap gap=G-dep
- `/functions/Auxiliary.EnableUnionAttribute/body/body/13/values/0` callee=field/UnionEquipFilter L365 status=gap gap=G-dep
- `/functions/Auxiliary.EnableUnionAttribute/body/body/15/expr` callee=field/SetDescription L367 status=gap gap=G-dep
- `/functions/Auxiliary.EnableUnionAttribute/body/body/16/expr` callee=field/SetProperty L368 status=gap gap=G-dep
- `/functions/Auxiliary.EnableUnionAttribute/body/body/17/expr` callee=field/SetCategory L369 status=gap gap=G-dep
- `/functions/Auxiliary.EnableUnionAttribute/body/body/18/expr` callee=field/SetType L370 status=gap gap=G-dep
- `/functions/Auxiliary.EnableUnionAttribute/body/body/19/expr` callee=field/SetRange L371 status=gap gap=G-dep
- `/functions/Auxiliary.EnableUnionAttribute/body/body/2/expr` callee=field/SetType L352 status=gap gap=G-dep
- `/functions/Auxiliary.EnableUnionAttribute/body/body/20/expr` callee=field/SetTarget L372 status=gap gap=G-dep
- `/functions/Auxiliary.EnableUnionAttribute/body/body/20/expr/args/0` callee=field/UnionEquipTarget L372 status=gap gap=G-dep
- `/functions/Auxiliary.EnableUnionAttribute/body/body/21/expr` callee=field/SetOperation L373 status=gap gap=G-dep
- `/functions/Auxiliary.EnableUnionAttribute/body/body/21/expr/args/0` callee=field/UnionEquipOperation L373 status=gap gap=G-dep
- `/functions/Auxiliary.EnableUnionAttribute/body/body/22/expr` callee=field/RegisterEffect L374 status=gap gap=G-dep
- `/functions/Auxiliary.EnableUnionAttribute/body/body/24/expr` callee=field/SetDescription L377 status=gap gap=G-dep
- `/functions/Auxiliary.EnableUnionAttribute/body/body/25/expr` callee=field/SetCategory L378 status=gap gap=G-dep
- `/functions/Auxiliary.EnableUnionAttribute/body/body/26/expr` callee=field/SetType L379 status=gap gap=G-dep
- `/functions/Auxiliary.EnableUnionAttribute/body/body/27/expr` callee=field/SetRange L380 status=gap gap=G-dep
- `/functions/Auxiliary.EnableUnionAttribute/body/body/28/expr` callee=field/SetTarget L381 status=gap gap=G-dep
- `/functions/Auxiliary.EnableUnionAttribute/body/body/29/expr` callee=field/SetOperation L382 status=gap gap=G-dep
- `/functions/Auxiliary.EnableUnionAttribute/body/body/3/expr` callee=field/SetProperty L353 status=gap gap=G-dep
- `/functions/Auxiliary.EnableUnionAttribute/body/body/30/expr` callee=field/RegisterEffect L383 status=gap gap=G-dep
- `/functions/Auxiliary.EnableUnionAttribute/body/body/4/expr` callee=field/SetCode L354 status=gap gap=G-dep
- `/functions/Auxiliary.EnableUnionAttribute/body/body/5/expr` callee=field/SetValue L355 status=gap gap=G-dep
- `/functions/Auxiliary.EnableUnionAttribute/body/body/6/expr` callee=field/RegisterEffect L356 status=gap gap=G-dep
- `/functions/Auxiliary.EnableUnionAttribute/body/body/8/expr` callee=field/SetType L359 status=gap gap=G-dep
- `/functions/Auxiliary.EnableUnionAttribute/body/body/9/expr` callee=field/SetCode L360 status=gap gap=G-dep
- `/functions/Auxiliary.EquipSpellOperation/body/body/0/values/0/body/body/0/values/0` callee=field/GetHandler L1873 status=gap gap=G-dep
- `/functions/Auxiliary.EquipSpellOperation/body/body/0/values/0/body/body/1/values/0` callee=field/GetFirstTarget L1874 status=gap gap=G-dep
- `/functions/Auxiliary.EquipSpellOperation/body/body/0/values/0/body/body/2/branches/0/cond/lhs/lhs/lhs` callee=field/IsRelateToEffect L1875 status=gap gap=G-dep
- `/functions/Auxiliary.EquipSpellOperation/body/body/0/values/0/body/body/2/branches/0/cond/lhs/lhs/rhs` callee=field/IsRelateToEffect L1875 status=gap gap=G-dep
- `/functions/Auxiliary.EquipSpellOperation/body/body/0/values/0/body/body/2/branches/0/cond/lhs/rhs` callee=field/IsFaceup L1875 status=gap gap=G-dep
- `/functions/Auxiliary.EquipSpellOperation/body/body/0/values/0/body/body/2/branches/0/cond/rhs/expr/rhs` callee=name/eqlimit L1875 status=gap gap=G-helper
- `/functions/Auxiliary.EquipSpellTarget/body/body/2/values/0/body/body/0/branches/0/body/body/0/values/0/lhs/lhs` callee=field/IsLocation L1864 status=gap gap=G-dep
- `/functions/Auxiliary.EquipSpellTarget/body/body/2/values/0/body/body/0/branches/0/body/body/0/values/0/lhs/rhs` callee=field/IsFaceup L1864 status=gap gap=G-dep
- `/functions/Auxiliary.EquipSpellTarget/body/body/2/values/0/body/body/0/branches/0/body/body/0/values/0/rhs/expr/rhs` callee=name/eqlimit L1864 status=gap gap=G-helper
- `/functions/Auxiliary.EquipSpellTarget/body/body/2/values/0/body/body/1/branches/0/body/body/0/values/0` callee=field/IsExistingTarget L1865 status=gap gap=G-dep
- `/functions/Auxiliary.EquipSpellTarget/body/body/2/values/0/body/body/3/expr` callee=field/SelectTarget L1867 status=gap gap=G-dep
- `/functions/Auxiliary.EquipSpellTarget/body/body/2/values/0/body/body/4/expr` callee=field/SetOperationInfo L1868 status=gap gap=G-dep
- `/functions/Auxiliary.EquipSpellTarget/body/body/2/values/0/body/body/4/expr/args/2` callee=field/GetHandler L1868 status=gap gap=G-dep
- `/functions/Auxiliary.ExceptThisCard/body/body/0/values/0` callee=field/GetHandler L1177 status=gap gap=G-dep
- `/functions/Auxiliary.ExceptThisCard/body/body/1/branches/0/cond` callee=field/IsRelateToChain L1178 status=gap gap=G-dep
- `/functions/Auxiliary.ExtraReleaseFilter/body/body/0/values/0/lhs` callee=field/IsControler L1467 status=gap gap=G-dep
- `/functions/Auxiliary.ExtraReleaseFilter/body/body/0/values/0/rhs` callee=field/IsHasEffect L1467 status=gap gap=G-dep
- `/functions/Auxiliary.FilterBoolFunction/body/body/1/values/0/body/body/0/values/0` callee=name/f L469 status=gap gap=G-helper
- `/functions/Auxiliary.FilterBoolFunction/body/body/1/values/0/body/body/0/values/0/args/1` callee=field/unpack L469 status=gap gap=G-dep
- `/functions/Auxiliary.FilterEqualFunction/body/body/1/values/0/body/body/0/values/0/lhs` callee=name/f L463 status=gap gap=G-helper
- `/functions/Auxiliary.FilterEqualFunction/body/body/1/values/0/body/body/0/values/0/lhs/args/1` callee=field/unpack L463 status=gap gap=G-dep
- `/functions/Auxiliary.GetAdjacentGroup/body/body/0/values/0` callee=field/GetMatchingGroup L696 status=gap gap=G-dep
- `/functions/Auxiliary.GetAttributeCount/body/body/2/body/body/0/values/0/rhs` callee=field/GetAttribute L588 status=gap gap=G-dep
- `/functions/Auxiliary.GetAttributeCount/body/body/2/iter_exprs/0` callee=field/Next L587 status=gap gap=G-dep
- `/functions/Auxiliary.GetCappedAttack/body/body/0/values/0` callee=field/GetAttack L1489 status=gap gap=G-dep
- `/functions/Auxiliary.GetCappedLevel/body/body/0/values/0` callee=field/GetLevel L1471 status=gap gap=G-dep
- `/functions/Auxiliary.GetCappedXyzLevel/body/body/0/values/0` callee=field/GetLevel L1480 status=gap gap=G-dep
- `/functions/Auxiliary.GetColumn/body/body/1/values/0` callee=field/GetControler L704 status=gap gap=G-dep
- `/functions/Auxiliary.GetColumn/body/body/2/values/0` callee=field/GetLocation L705 status=gap gap=G-dep
- `/functions/Auxiliary.GetColumn/body/body/3/values/0` callee=field/GetSequence L706 status=gap gap=G-dep
- `/functions/Auxiliary.GetColumn/body/body/4/values/0` callee=field/GetGlobalColumn L707 status=gap gap=G-dep
- `/functions/Auxiliary.GetFieldIndex/body/body/0/values/0` callee=field/GetControler L671 status=gap gap=G-dep
- `/functions/Auxiliary.GetFieldIndex/body/body/1/values/0` callee=field/GetLocation L672 status=gap gap=G-dep
- `/functions/Auxiliary.GetFieldIndex/body/body/2/values/0` callee=field/GetSequence L673 status=gap gap=G-dep
- `/functions/Auxiliary.GetFieldIndex/body/body/3/values/0` callee=field/GetGlobalRow L674 status=gap gap=G-dep
- `/functions/Auxiliary.GetFieldIndex/body/body/3/values/1` callee=field/GetGlobalColumn L674 status=gap gap=G-dep
- `/functions/Auxiliary.GetGlobalColumn/body/body/0/values/0` callee=field/GetLocalColumn L656 status=gap gap=G-dep
- `/functions/Auxiliary.GetGlobalRow/body/body/0/values/0` callee=field/GetLocalRow L622 status=gap gap=G-dep
- `/functions/Auxiliary.GetMultiLinkedZone/body/body/0/values/0/body/body/0/values/0/lhs` callee=field/IsFaceup L1183 status=gap gap=G-dep
- `/functions/Auxiliary.GetMultiLinkedZone/body/body/0/values/0/body/body/0/values/0/rhs` callee=field/IsType L1183 status=gap gap=G-dep
- `/functions/Auxiliary.GetMultiLinkedZone/body/body/1/values/0` callee=field/GetMatchingGroup L1185 status=gap gap=G-dep
- `/functions/Auxiliary.GetMultiLinkedZone/body/body/4/body/body/0/values/0/lhs` callee=field/GetLinkedZone L1189 status=gap gap=G-dep
- `/functions/Auxiliary.GetMultiLinkedZone/body/body/4/iter_exprs/0` callee=field/Next L1188 status=gap gap=G-dep
- `/functions/Auxiliary.GetValueType/body/body/0/values/0` callee=name/type L473 status=gap gap=G-helper
- `/functions/Auxiliary.GetValueType/body/body/1/branches/0/body/body/0/values/0` callee=name/getmetatable L475 status=gap gap=G-helper
- `/functions/Auxiliary.GetXyzNumber/body/body/1/branches/0/body/body/0/values/0` callee=field/GetCode L62 status=gap gap=G-dep
- `/functions/Auxiliary.GetXyzNumber/body/body/1/branches/0/cond/lhs` callee=field/GetValueType L62 status=gap gap=G-dep
- `/functions/Auxiliary.GetXyzNumber/body/body/2/branches/0/cond/lhs` callee=field/GetValueType L63 status=gap gap=G-dep
- `/functions/Auxiliary.GiveUpNormalDraw/body/body/1/values/0` callee=field/GetHandler L1815 status=gap gap=G-dep
- `/functions/Auxiliary.GiveUpNormalDraw/body/body/3/expr` callee=field/SetType L1817 status=gap gap=G-dep
- `/functions/Auxiliary.GiveUpNormalDraw/body/body/4/expr` callee=field/SetProperty L1818 status=gap gap=G-dep
- `/functions/Auxiliary.GiveUpNormalDraw/body/body/5/expr` callee=field/SetCode L1819 status=gap gap=G-dep
- `/functions/Auxiliary.GiveUpNormalDraw/body/body/6/expr` callee=field/SetTargetRange L1820 status=gap gap=G-dep
- `/functions/Auxiliary.GiveUpNormalDraw/body/body/7/expr` callee=field/SetReset L1821 status=gap gap=G-dep
- `/functions/Auxiliary.GiveUpNormalDraw/body/body/8/expr` callee=field/SetValue L1822 status=gap gap=G-dep
- `/functions/Auxiliary.GoldenAllureQueenFilter/body/body/0/values/0` callee=field/IsOriginalSetCard L1921 status=gap gap=G-dep
- `/functions/Auxiliary.IsCanBeQuickEffect/body/body/1/values/0/lhs/lhs/lhs` callee=field/IsPlayerAffectedByEffect L1934 status=gap gap=G-dep
- `/functions/Auxiliary.IsCanBeQuickEffect/body/body/1/values/0/rhs` callee=name/filter L1934 status=gap gap=G-helper
- `/functions/Auxiliary.IsCodeOrListed/body/body/0/values/0/lhs` callee=field/IsCode L551 status=gap gap=G-dep
- `/functions/Auxiliary.IsCodeOrListed/body/body/0/values/0/rhs` callee=field/IsCodeListed L551 status=gap gap=G-dep
- `/functions/Auxiliary.IsCounterAdded/body/body/1/iter_exprs/0` callee=name/ipairs L576 status=gap gap=G-helper
- `/functions/Auxiliary.IsInGroup/body/body/0/values/0` callee=field/IsContains L598 status=gap gap=G-dep
- `/functions/Auxiliary.IsMaterialListSetCard/body/body/1/branches/0/body/body/0/iter_exprs/0` callee=name/ipairs L518 status=gap gap=G-helper
- `/functions/Auxiliary.IsMaterialListSetCard/body/body/1/branches/0/cond/lhs` callee=name/type L517 status=gap gap=G-helper
- `/functions/Auxiliary.IsPlayerCanNormalDraw/body/body/0/values/0/lhs/lhs/lhs` callee=field/GetDrawCount L1806 status=gap gap=G-dep
- `/functions/Auxiliary.IsPlayerCanNormalDraw/body/body/0/values/0/lhs/rhs/lhs` callee=field/GetFieldGroupCount L1806 status=gap gap=G-dep
- `/functions/Auxiliary.IsPlayerCanNormalDraw/body/body/0/values/0/rhs/lhs` callee=field/GetFlagEffect L1806 status=gap gap=G-dep
- `/functions/Auxiliary.IsSelfEquip/body/body/0/values/0` callee=chained_call/IsExists L1905 status=gap gap=G-dep
- `/functions/Auxiliary.IsSelfEquip/body/body/0/values/0/obj` callee=field/GetEquipGroup L1905 status=gap gap=G-dep
- `/functions/Auxiliary.IsSetNameMonsterListed/body/body/1/iter_exprs/0` callee=name/ipairs L569 status=gap gap=G-helper
- `/functions/Auxiliary.IsUnionState/body/body/0/values/0` callee=field/GetHandler L308 status=gap gap=G-dep
- `/functions/Auxiliary.IsUnionState/body/body/1/values/0/lhs` callee=field/IsHasEffect L309 status=gap gap=G-dep
- `/functions/Auxiliary.IsUnionState/body/body/1/values/0/rhs` callee=field/GetEquipTarget L309 status=gap gap=G-dep
- `/functions/Auxiliary.LabrynthDestroyOp/body/body/0/values/0` callee=field/GetHandler L1097 status=gap gap=G-dep
- `/functions/Auxiliary.LabrynthDestroyOp/body/body/1/values/0/lhs/lhs/lhs/operand` callee=field/IsStatus L1098 status=gap gap=G-dep
- `/functions/Auxiliary.LabrynthDestroyOp/body/body/1/values/0/lhs/lhs/rhs` callee=field/IsSetCard L1098 status=gap gap=G-dep
- `/functions/Auxiliary.LabrynthDestroyOp/body/body/1/values/0/lhs/rhs/lhs` callee=field/GetType L1098 status=gap gap=G-dep
- `/functions/Auxiliary.LabrynthDestroyOp/body/body/1/values/0/rhs` callee=field/IsHasType L1098 status=gap gap=G-dep
- `/functions/Auxiliary.LabrynthDestroyOp/body/body/3/branches/0/cond` callee=field/IsStatus L1100 status=gap gap=G-dep
- `/functions/Auxiliary.LabrynthDestroyOp/body/body/4/values/0` callee=field/IsPlayerAffectedByEffect L1101 status=gap gap=G-dep
- `/functions/Auxiliary.LabrynthDestroyOp/body/body/5/branches/0/body/body/3/values/0` callee=field/SelectMatchingCard L1108 status=gap gap=G-dep
- `/functions/Auxiliary.LabrynthDestroyOp/body/body/5/branches/0/body/body/6/expr` callee=field/UseCountLimit L1111 status=gap gap=G-dep
- `/functions/Auxiliary.LabrynthDestroyOp/body/body/5/branches/0/cond/lhs/rhs` callee=field/IsExistingMatchingCard L1102 status=gap gap=G-dep
- `/functions/Auxiliary.LabrynthDestroyOp/body/body/5/branches/0/cond/rhs` callee=field/SelectYesNo L1102 status=gap gap=G-dep
- `/functions/Auxiliary.LabrynthDestroyOp/body/body/5/branches/0/cond/rhs/args/1` callee=field/Stringid L1102 status=gap gap=G-dep
- `/functions/Auxiliary.MZoneSequence/body/body/0/values/0` callee=field/GetLocalColumn L719 status=gap gap=G-dep
- `/functions/Auxiliary.MaterialReasonCardReg/body/body/0/values/0` callee=field/GetHandler L869 status=gap gap=G-dep
- `/functions/Auxiliary.MaterialReasonCardReg/body/body/1/values/0` callee=field/GetLabelObject L870 status=gap gap=G-dep
- `/functions/Auxiliary.MaterialReasonCardReg/body/body/2/expr` callee=chained_call/CreateEffectRelation L871 status=gap gap=G-dep
- `/functions/Auxiliary.MaterialReasonCardReg/body/body/2/expr/obj` callee=field/GetReasonCard L871 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck1/body/body/0/values/0` callee=field/GetLabelObject L1617 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck1/body/body/1/expr` callee=field/Merge L1618 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck1/body/body/2/branches/0/body/body/0/values/0` callee=field/Clone L1620 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck1/body/body/2/branches/0/body/body/1/expr/args/1/rhs` callee=field/GetLabel L1621 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck1/body/body/2/branches/0/body/body/2/expr` callee=field/Clear L1622 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck1/body/body/2/branches/0/cond/lhs/lhs` callee=field/GetCurrentChain L1619 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck1/body/body/2/branches/0/cond/rhs/operand` callee=field/CheckEvent L1619 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck1_ToSingleCard/body/body/0/values/0` callee=field/GetLabelObject L1703 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck1_ToSingleCard/body/body/1/expr` callee=field/Merge L1704 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck1_ToSingleCard/body/body/2/values/0` callee=field/GetLabel L1705 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck1_ToSingleCard/body/body/3/values/0` callee=field/GetOwner L1706 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck1_ToSingleCard/body/body/4/branches/0/body/body/0/expr` callee=field/Clear L1709 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck1_ToSingleCard/body/body/4/branches/0/cond` callee=field/IsContains L1708 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck1_ToSingleCard/body/body/5/branches/0/body/body/0/values/0` callee=field/Clone L1712 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck1_ToSingleCard/body/body/5/branches/0/body/body/2/expr` callee=field/Clear L1714 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck1_ToSingleCard/body/body/5/branches/0/cond/lhs/lhs/lhs` callee=field/GetCurrentChain L1711 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck1_ToSingleCard/body/body/5/branches/0/cond/rhs/operand` callee=field/CheckEvent L1711 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck2/body/body/0/values/0` callee=field/GetLabelObject L1626 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck2/body/body/1/branches/0/body/body/0/values/0` callee=field/Clone L1628 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck2/body/body/1/branches/0/body/body/1/expr/args/1/rhs` callee=field/GetLabel L1629 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck2/body/body/1/branches/0/body/body/2/expr` callee=field/Clear L1630 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck2_ToSingleCard/body/body/0/values/0` callee=field/GetLabelObject L1718 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck2_ToSingleCard/body/body/1/branches/0/body/body/0/values/0` callee=field/CheckEvent L1720 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck2_ToSingleCard/body/body/1/branches/0/body/body/1/values/0` callee=field/GetOwner L1721 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck2_ToSingleCard/body/body/1/branches/0/body/body/2/branches/0/body/body/0/expr` callee=field/Clear L1723 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck2_ToSingleCard/body/body/1/branches/0/body/body/2/branches/0/cond/lhs` callee=field/IsContains L1722 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck2_ToSingleCard/body/body/1/branches/0/body/body/2/branches/0/cond/rhs/expr/lhs` callee=field/IsFaceup L1722 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck2_ToSingleCard/body/body/1/branches/0/body/body/2/branches/0/cond/rhs/expr/rhs` callee=field/IsPublic L1722 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck2_ToSingleCard/body/body/1/branches/0/cond` callee=field/CheckEvent L1719 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck2_ToSingleCard/body/body/2/branches/0/body/body/0/values/0` callee=field/Clone L1727 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck2_ToSingleCard/body/body/2/branches/0/body/body/1/expr/args/1` callee=field/GetLabel L1728 status=gap gap=G-dep
- `/functions/Auxiliary.MergedDelayEventCheck2_ToSingleCard/body/body/2/branches/0/body/body/2/expr` callee=field/Clear L1729 status=gap gap=G-dep
- `/functions/Auxiliary.MimighoulFlipCondition/body/body/0/values/0` callee=field/IsMainPhase L1942 status=gap gap=G-dep
- `/functions/Auxiliary.MonsterEffectPropertyFilter/body/body/0/values/0/body/body/0/values/0/lhs` callee=field/IsHasProperty L1982 status=gap gap=G-dep
- `/functions/Auxiliary.MonsterEffectPropertyFilter/body/body/0/values/0/body/body/0/values/0/rhs/operand` callee=field/IsHasRange L1982 status=gap gap=G-dep
- `/functions/Auxiliary.NOT/body/body/0/values/0/body/body/0/values/0/operand` callee=name/f L121 status=gap gap=G-helper
- `/functions/Auxiliary.NecroValleyFilter/body/body/0/values/0/body/body/0/values/0/lhs/expr/rhs` callee=name/f L922 status=gap gap=G-helper
- `/functions/Auxiliary.NecroValleyFilter/body/body/0/values/0/body/body/0/values/0/rhs/operand` callee=field/IsHasEffect L922 status=gap gap=G-dep
- `/functions/Auxiliary.NecroValleyNegateCheck/body/body/0/branches/0/cond/operand` callee=field/IsChainDisablable L927 status=gap gap=G-dep
- `/functions/Auxiliary.NecroValleyNegateCheck/body/body/1/values/0` callee=field/CreateGroup L928 status=gap gap=G-dep
- `/functions/Auxiliary.NecroValleyNegateCheck/body/body/2/branches/0/body/body/0/expr` callee=field/AddCard L929 status=gap gap=G-dep
- `/functions/Auxiliary.NecroValleyNegateCheck/body/body/2/branches/0/cond/lhs` callee=field/GetValueType L929 status=gap gap=G-dep
- `/functions/Auxiliary.NecroValleyNegateCheck/body/body/3/branches/0/body/body/0/expr` callee=field/Merge L930 status=gap gap=G-dep
- `/functions/Auxiliary.NecroValleyNegateCheck/body/body/3/branches/0/cond/lhs` callee=field/GetValueType L930 status=gap gap=G-dep
- `/functions/Auxiliary.NecroValleyNegateCheck/body/body/4/branches/0/cond` callee=field/IsExists L931 status=gap gap=G-dep
- `/functions/Auxiliary.NegateAnyFilter/body/body/0/branches/0/body/body/0/values/0` callee=field/IsFaceup L754 status=gap gap=G-dep
- `/functions/Auxiliary.NegateAnyFilter/body/body/0/branches/0/cond` callee=field/IsType L753 status=gap gap=G-dep
- `/functions/Auxiliary.NegateAnyFilter/body/body/0/branches/1/body/body/0/values/0/lhs` callee=field/IsFaceup L756 status=gap gap=G-dep
- `/functions/Auxiliary.NegateAnyFilter/body/body/0/branches/1/body/body/0/values/0/rhs/operand` callee=field/IsDisabled L756 status=gap gap=G-dep
- `/functions/Auxiliary.NegateAnyFilter/body/body/0/branches/1/cond` callee=field/IsType L753 status=gap gap=G-dep
- `/functions/Auxiliary.NegateAnyFilter/body/body/0/orelse/body/0/values/0` callee=field/NegateMonsterFilter L758 status=gap gap=G-dep
- `/functions/Auxiliary.NegateEffectMonsterFilter/body/body/0/values/0/lhs/lhs` callee=field/IsFaceup L749 status=gap gap=G-dep
- `/functions/Auxiliary.NegateEffectMonsterFilter/body/body/0/values/0/lhs/rhs/operand` callee=field/IsDisabled L749 status=gap gap=G-dep
- `/functions/Auxiliary.NegateEffectMonsterFilter/body/body/0/values/0/rhs` callee=field/IsType L749 status=gap gap=G-dep
- `/functions/Auxiliary.NegateMonsterFilter/body/body/0/values/0/lhs/lhs` callee=field/IsFaceup L745 status=gap gap=G-dep
- `/functions/Auxiliary.NegateMonsterFilter/body/body/0/values/0/lhs/rhs/operand` callee=field/IsDisabled L745 status=gap gap=G-dep
- `/functions/Auxiliary.NegateMonsterFilter/body/body/0/values/0/rhs/expr/lhs` callee=field/IsType L745 status=gap gap=G-dep
- `/functions/Auxiliary.NegateMonsterFilter/body/body/0/values/0/rhs/expr/rhs/lhs/lhs` callee=field/GetOriginalType L745 status=gap gap=G-dep
- `/functions/Auxiliary.NegateSummonCondition/body/body/0/values/0/lhs` callee=field/GetReadyChain L1783 status=gap gap=G-dep
- `/functions/Auxiliary.NeosReturnConditionForced/body/body/0/values/0/operand` callee=chained_call/IsHasEffect L243 status=gap gap=G-dep
- `/functions/Auxiliary.NeosReturnConditionForced/body/body/0/values/0/operand/obj` callee=field/GetHandler L243 status=gap gap=G-dep
- `/functions/Auxiliary.NeosReturnConditionOptional/body/body/0/values/0` callee=chained_call/IsHasEffect L253 status=gap gap=G-dep
- `/functions/Auxiliary.NeosReturnConditionOptional/body/body/0/values/0/obj` callee=field/GetHandler L253 status=gap gap=G-dep
- `/functions/Auxiliary.NeosReturnTargetForced/body/body/0/values/0/body/body/1/expr` callee=field/SetOperationInfo L248 status=gap gap=G-dep
- `/functions/Auxiliary.NeosReturnTargetForced/body/body/0/values/0/body/body/1/expr/args/2` callee=field/GetHandler L248 status=gap gap=G-dep
- `/functions/Auxiliary.NeosReturnTargetForced/body/body/0/values/0/body/body/2/branches/0/body/body/0/expr` callee=name/set_category L249 status=gap gap=G-helper
- `/functions/Auxiliary.NeosReturnTargetOptional/body/body/0/values/0/body/body/0/branches/0/body/body/0/values/0` callee=chained_call/IsAbleToExtra L257 status=gap gap=G-dep
- `/functions/Auxiliary.NeosReturnTargetOptional/body/body/0/values/0/body/body/0/branches/0/body/body/0/values/0/obj` callee=field/GetHandler L257 status=gap gap=G-dep
- `/functions/Auxiliary.NeosReturnTargetOptional/body/body/0/values/0/body/body/1/expr` callee=field/SetOperationInfo L258 status=gap gap=G-dep
- `/functions/Auxiliary.NeosReturnTargetOptional/body/body/0/values/0/body/body/1/expr/args/2` callee=field/GetHandler L258 status=gap gap=G-dep
- `/functions/Auxiliary.NeosReturnTargetOptional/body/body/0/values/0/body/body/2/branches/0/body/body/0/expr` callee=name/set_category L259 status=gap gap=G-helper
- `/functions/Auxiliary.Next/body/body/1/values/0/body/body/0/branches/0/body/body/1/values/0` callee=field/GetFirst L85 status=gap gap=G-dep
- `/functions/Auxiliary.Next/body/body/1/values/0/body/body/0/orelse/body/0/values/0` callee=field/GetNext L86 status=gap gap=G-dep
- `/functions/Auxiliary.OR/body/body/1/values/0/body/body/1/body/body/0/values/0` callee=name/f L113 status=gap gap=G-helper
- `/functions/Auxiliary.OR/body/body/1/values/0/body/body/1/iter_exprs/0` callee=name/ipairs L112 status=gap gap=G-helper
- `/functions/Auxiliary.OrcustratedBabelFilter/body/body/0/values/0/lhs` callee=field/IsOriginalSetCard L1914 status=gap gap=G-dep
- `/functions/Auxiliary.OrcustratedBabelFilter/body/body/0/values/0/rhs/expr/lhs/lhs` callee=field/IsLocation L1914 status=gap gap=G-dep
- `/functions/Auxiliary.OrcustratedBabelFilter/body/body/0/values/0/rhs/expr/lhs/rhs` callee=field/IsAllTypes L1914 status=gap gap=G-dep
- `/functions/Auxiliary.OrcustratedBabelFilter/body/body/0/values/0/rhs/expr/rhs/lhs` callee=field/IsLocation L1914 status=gap gap=G-dep
- `/functions/Auxiliary.OrcustratedBabelFilter/body/body/0/values/0/rhs/expr/rhs/rhs` callee=field/IsType L1914 status=gap gap=G-dep
- `/functions/Auxiliary.PlaceCardsOnDeckBottom/body/body/2/values/0` callee=field/GetOperatedGroup L1571 status=gap gap=G-dep
- `/functions/Auxiliary.PlaceCardsOnDeckBottom/body/body/3/values/0` callee=field/Filter L1572 status=gap gap=G-dep
- `/functions/Auxiliary.PlaceCardsOnDeckBottom/body/body/4/values/0` callee=field/FilterCount L1573 status=gap gap=G-dep
- `/functions/Auxiliary.PlaceCardsOnDeckBottom/body/body/5/values/0` callee=field/FilterCount L1574 status=gap gap=G-dep
- `/functions/Auxiliary.PlaceCardsOnDeckBottom/body/body/6/branches/0/body/body/1/body/body/0/values/0` callee=chained_call/GetFirst L1580 status=gap gap=G-dep
- `/functions/Auxiliary.PlaceCardsOnDeckBottom/body/body/6/branches/0/body/body/1/body/body/0/values/0/obj` callee=field/GetDecktopGroup L1580 status=gap gap=G-dep
- `/functions/Auxiliary.PlaceCardsOnDeckBottom/body/body/7/branches/0/body/body/1/body/body/0/values/0` callee=chained_call/GetFirst L1589 status=gap gap=G-dep
- `/functions/Auxiliary.PlaceCardsOnDeckBottom/body/body/7/branches/0/body/body/1/body/body/0/values/0/obj` callee=field/GetDecktopGroup L1589 status=gap gap=G-dep
- `/functions/Auxiliary.PlaceCardsOnDeckTop/body/body/2/values/0` callee=field/GetOperatedGroup L1555 status=gap gap=G-dep
- `/functions/Auxiliary.PlaceCardsOnDeckTop/body/body/3/values/0` callee=field/Filter L1556 status=gap gap=G-dep
- `/functions/Auxiliary.PlaceCardsOnDeckTop/body/body/4/values/0` callee=field/FilterCount L1557 status=gap gap=G-dep
- `/functions/Auxiliary.PlaceCardsOnDeckTop/body/body/5/values/0` callee=field/FilterCount L1558 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent/body/body/0/values/0` callee=name/getmetatable L1599 status=gap gap=G-helper
- `/functions/Auxiliary.RegisterMergedDelayedEvent/body/body/10/expr` callee=field/SetOperation L1609 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent/body/body/12/values/0` callee=field/Clone L1611 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent/body/body/13/expr` callee=field/SetCode L1612 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent/body/body/14/expr` callee=field/SetOperation L1613 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent/body/body/3/branches/0/body/body/0/values/0` callee=field/CreateGroup L1602 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent/body/body/4/expr` callee=field/KeepAlive L1603 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent/body/body/6/expr` callee=field/SetType L1605 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent/body/body/7/expr` callee=field/SetCode L1606 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent/body/body/8/expr` callee=field/SetLabel L1607 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent/body/body/9/expr` callee=field/SetLabelObject L1608 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard/body/body/0/values/0` callee=field/CreateGroup L1636 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard/body/body/1/expr` callee=field/KeepAlive L1637 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard/body/body/10/expr` callee=field/SetType L1661 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard/body/body/11/expr` callee=field/SetProperty L1662 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard/body/body/12/expr` callee=field/SetCode L1663 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard/body/body/13/expr` callee=field/SetLabel L1664 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard/body/body/14/expr` callee=field/SetLabelObject L1665 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard/body/body/15/expr` callee=field/SetOperation L1666 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard/body/body/16/expr` callee=field/RegisterEffect L1667 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard/body/body/18/branches/0/body/body/2/expr` callee=field/SetType L1673 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard/body/body/18/branches/0/body/body/3/expr` callee=field/SetCode L1674 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard/body/body/18/branches/0/body/body/4/expr` callee=field/SetOperation L1675 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard/body/body/2/values/0` callee=name/getmetatable L1638 status=gap gap=G-helper
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard/body/body/4/branches/0/body/body/0/iter_exprs/0` callee=name/ipairs L1641 status=gap gap=G-helper
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard/body/body/4/branches/0/cond/lhs` callee=name/type L1640 status=gap gap=G-helper
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard/body/body/8/branches/0/body/body/0/body/body/0/expr` callee=field/RegisterMergedDelayedEvent_ToSingleCard_AddOperation L1654 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard/body/body/8/branches/0/body/body/0/iter_exprs/0` callee=name/ipairs L1653 status=gap gap=G-helper
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard/body/body/8/branches/0/cond/lhs` callee=name/type L1652 status=gap gap=G-helper
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard/body/body/8/orelse/body/0/expr` callee=field/RegisterMergedDelayedEvent_ToSingleCard_AddOperation L1657 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard_AddOperation/body/body/1/expr` callee=field/SetType L1682 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard_AddOperation/body/body/10/expr` callee=field/SetCode L1691 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard_AddOperation/body/body/11/expr` callee=field/SetOperation L1692 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard_AddOperation/body/body/12/expr` callee=field/RegisterEffect L1693 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard_AddOperation/body/body/2/expr` callee=field/SetCode L1683 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard_AddOperation/body/body/3/expr` callee=field/SetProperty L1684 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard_AddOperation/body/body/4/expr` callee=field/SetRange L1685 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard_AddOperation/body/body/5/expr` callee=field/SetLabel L1686 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard_AddOperation/body/body/6/expr` callee=field/SetLabelObject L1687 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard_AddOperation/body/body/7/expr` callee=field/SetOperation L1688 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard_AddOperation/body/body/8/expr` callee=field/RegisterEffect L1689 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard_AddOperation/body/body/9/values/0` callee=field/Clone L1690 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard_RaiseEvent/body/body/0/body/body/0/branches/0/body/body/0/values/0` callee=field/Clone L1735 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard_RaiseEvent/body/body/0/body/body/0/branches/0/body/body/2/expr` callee=field/Clear L1737 status=gap gap=G-dep
- `/functions/Auxiliary.RegisterMergedDelayedEvent_ToSingleCard_RaiseEvent/body/body/0/iter_exprs/0` callee=name/pairs L1733 status=gap gap=G-helper
- `/functions/Auxiliary.RemoveCondtion/body/body/0/values/0` callee=field/GetHandler L1755 status=gap gap=G-dep
- `/functions/Auxiliary.RemoveCondtion/body/body/1/values/0` callee=field/IsRelateToBattle L1756 status=gap gap=G-dep
- `/functions/Auxiliary.RemoveOperation/body/body/0/values/0` callee=field/GetHandler L1765 status=gap gap=G-dep
- `/functions/Auxiliary.RemoveOperation/body/body/1/branches/0/body/body/0/branches/0/body/body/0/expr` callee=field/RemoveCounter L1768 status=gap gap=G-dep
- `/functions/Auxiliary.RemoveOperation/body/body/1/branches/0/body/body/0/branches/0/cond` callee=field/IsCanRemoveCounter L1767 status=gap gap=G-dep
- `/functions/Auxiliary.RemoveOperation/body/body/1/branches/0/cond` callee=field/IsRelateToEffect L1766 status=gap gap=G-dep
- `/functions/Auxiliary.RemoveTarget/body/body/1/branches/0/body/body/0/expr` callee=field/SetOperationInfo L1761 status=gap gap=G-dep
- `/functions/Auxiliary.RemoveTarget/body/body/1/branches/0/body/body/0/expr/args/2` callee=field/GetHandler L1761 status=gap gap=G-dep
- `/functions/Auxiliary.RemoveTarget/body/body/1/branches/0/cond/operand` callee=chained_call/IsCanRemoveCounter L1760 status=gap gap=G-dep
- `/functions/Auxiliary.RemoveTarget/body/body/1/branches/0/cond/operand/obj` callee=field/GetHandler L1760 status=gap gap=G-dep
- `/functions/Auxiliary.SZoneSequence/body/body/0/values/0` callee=field/GetLocalColumn L723 status=gap gap=G-dep
- `/functions/Auxiliary.SameValueCheck/body/body/1/branches/0/body/body/0/values/0/lhs/lhs` callee=name/f L1791 status=gap gap=G-helper
- `/functions/Auxiliary.SameValueCheck/body/body/1/branches/0/body/body/0/values/0/lhs/lhs/args/0` callee=field/GetFirst L1791 status=gap gap=G-dep
- `/functions/Auxiliary.SameValueCheck/body/body/1/branches/0/body/body/0/values/0/lhs/rhs` callee=name/f L1791 status=gap gap=G-helper
- `/functions/Auxiliary.SameValueCheck/body/body/1/branches/0/body/body/0/values/0/lhs/rhs/args/0` callee=field/GetNext L1791 status=gap gap=G-dep
- `/functions/Auxiliary.SameValueCheck/body/body/2/values/0` callee=field/GetFirst L1792 status=gap gap=G-dep
- `/functions/Auxiliary.SameValueCheck/body/body/3/values/0` callee=name/f L1793 status=gap gap=G-helper
- `/functions/Auxiliary.SameValueCheck/body/body/4/values/0` callee=field/GetNext L1794 status=gap gap=G-dep
- `/functions/Auxiliary.SameValueCheck/body/body/5/body/body/0/values/0/rhs` callee=name/f L1796 status=gap gap=G-helper
- `/functions/Auxiliary.SameValueCheck/body/body/5/body/body/2/values/0` callee=field/GetNext L1798 status=gap gap=G-dep
- `/functions/Auxiliary.SelectCardFromFieldFirst/body/body/1/values/0` callee=field/GetMatchingGroup L1381 status=gap gap=G-dep
- `/functions/Auxiliary.SelectCardFromFieldFirst/body/body/1/values/0/args/5` callee=field/unpack L1381 status=gap gap=G-dep
- `/functions/Auxiliary.SelectCardFromFieldFirst/body/body/2/values/0` callee=field/Filter L1382 status=gap gap=G-dep
- `/functions/Auxiliary.SelectCardFromFieldFirst/body/body/3/expr` callee=field/Sub L1383 status=gap gap=G-dep
- `/functions/Auxiliary.SelectCardFromFieldFirst/body/body/4/branches/0/body/body/0/values/0` callee=field/GetLastSelectHint L1385 status=gap gap=G-dep
- `/functions/Auxiliary.SelectCardFromFieldFirst/body/body/4/branches/0/body/body/2/values/0` callee=field/CancelableSelect L1387 status=gap gap=G-dep
- `/functions/Auxiliary.SelectCardFromFieldFirst/body/body/5/values/0` callee=field/SelectMatchingCard L1394 status=gap gap=G-dep
- `/functions/Auxiliary.SelectCardFromFieldFirst/body/body/5/values/0/args/8` callee=field/unpack L1394 status=gap gap=G-dep
- `/functions/Auxiliary.SelectFromOptions/body/body/3/body/body/0/branches/0/body/body/0/expr` callee=field/insert L158 status=gap gap=G-dep
- `/functions/Auxiliary.SelectFromOptions/body/body/3/body/body/0/branches/0/body/body/1/expr` callee=field/insert L159 status=gap gap=G-dep
- `/functions/Auxiliary.SelectFromOptions/body/body/5/values/0` callee=field/SelectOption L163 status=gap gap=G-dep
- `/functions/Auxiliary.SelectFromOptions/body/body/5/values/0/args/1` callee=field/unpack L163 status=gap gap=G-dep
- `/functions/Auxiliary.SelectTargetFromFieldFirst/body/body/1/values/0` callee=chained_call/Filter L1398 status=gap gap=G-dep
- `/functions/Auxiliary.SelectTargetFromFieldFirst/body/body/1/values/0/obj` callee=field/GetMatchingGroup L1398 status=gap gap=G-dep
- `/functions/Auxiliary.SelectTargetFromFieldFirst/body/body/1/values/0/obj/args/5` callee=field/unpack L1398 status=gap gap=G-dep
- `/functions/Auxiliary.SelectTargetFromFieldFirst/body/body/2/values/0` callee=field/Filter L1399 status=gap gap=G-dep
- `/functions/Auxiliary.SelectTargetFromFieldFirst/body/body/3/expr` callee=field/Sub L1400 status=gap gap=G-dep
- `/functions/Auxiliary.SelectTargetFromFieldFirst/body/body/4/branches/0/body/body/0/values/0` callee=field/GetLastSelectHint L1402 status=gap gap=G-dep
- `/functions/Auxiliary.SelectTargetFromFieldFirst/body/body/4/branches/0/body/body/2/values/0` callee=field/CancelableSelect L1404 status=gap gap=G-dep
- `/functions/Auxiliary.SelectTargetFromFieldFirst/body/body/4/branches/0/body/body/3/branches/0/body/body/0/expr` callee=field/SetTargetCard L1406 status=gap gap=G-dep
- `/functions/Auxiliary.SelectTargetFromFieldFirst/body/body/5/values/0` callee=field/SelectTarget L1412 status=gap gap=G-dep
- `/functions/Auxiliary.SelectTargetFromFieldFirst/body/body/5/values/0/args/8` callee=field/unpack L1412 status=gap gap=G-dep
- `/functions/Auxiliary.SelfEquipFilter/body/body/0/values/0/lhs` callee=field/GetFlagEffect L1908 status=gap gap=G-dep
- `/functions/Auxiliary.SetUnionState/body/body/0/values/0/entries/0/value` callee=field/IsHasEffect L313 status=gap gap=G-dep
- `/functions/Auxiliary.SetUnionState/body/body/10/expr` callee=field/SetType L323 status=gap gap=G-dep
- `/functions/Auxiliary.SetUnionState/body/body/11/expr` callee=field/SetCode L324 status=gap gap=G-dep
- `/functions/Auxiliary.SetUnionState/body/body/12/expr` callee=field/SetProperty L325 status=gap gap=G-dep
- `/functions/Auxiliary.SetUnionState/body/body/13/expr` callee=field/SetReset L326 status=gap gap=G-dep
- `/functions/Auxiliary.SetUnionState/body/body/14/expr` callee=field/RegisterEffect L327 status=gap gap=G-dep
- `/functions/Auxiliary.SetUnionState/body/body/15/branches/0/body/body/0/values/0` callee=field/Clone L329 status=gap gap=G-dep
- `/functions/Auxiliary.SetUnionState/body/body/15/branches/0/body/body/1/expr` callee=field/SetCode L330 status=gap gap=G-dep
- `/functions/Auxiliary.SetUnionState/body/body/15/branches/0/body/body/2/expr` callee=field/RegisterEffect L331 status=gap gap=G-dep
- `/functions/Auxiliary.SetUnionState/body/body/3/expr` callee=field/SetType L316 status=gap gap=G-dep
- `/functions/Auxiliary.SetUnionState/body/body/4/expr` callee=field/SetCode L317 status=gap gap=G-dep
- `/functions/Auxiliary.SetUnionState/body/body/5/expr` callee=field/SetProperty L318 status=gap gap=G-dep
- `/functions/Auxiliary.SetUnionState/body/body/6/expr` callee=field/SetValue L319 status=gap gap=G-dep
- `/functions/Auxiliary.SetUnionState/body/body/6/expr/args/0` callee=other/GetValue L319 status=gap gap=G-dep
- `/functions/Auxiliary.SetUnionState/body/body/7/expr` callee=field/SetReset L320 status=gap gap=G-dep
- `/functions/Auxiliary.SetUnionState/body/body/8/expr` callee=field/RegisterEffect L321 status=gap gap=G-dep
- `/functions/Auxiliary.SpiritReturnConditionForced/body/body/0/values/0` callee=field/GetHandler L201 status=gap gap=G-dep
- `/functions/Auxiliary.SpiritReturnConditionForced/body/body/1/values/0/lhs/operand` callee=field/IsHasEffect L202 status=gap gap=G-dep
- `/functions/Auxiliary.SpiritReturnConditionForced/body/body/1/values/0/rhs/operand` callee=field/IsHasEffect L202 status=gap gap=G-dep
- `/functions/Auxiliary.SpiritReturnConditionOptional/body/body/0/values/0` callee=field/GetHandler L209 status=gap gap=G-dep
- `/functions/Auxiliary.SpiritReturnConditionOptional/body/body/1/values/0/lhs/operand` callee=field/IsHasEffect L210 status=gap gap=G-dep
- `/functions/Auxiliary.SpiritReturnConditionOptional/body/body/1/values/0/rhs` callee=field/IsHasEffect L210 status=gap gap=G-dep
- `/functions/Auxiliary.SpiritReturnOperation/body/body/0/values/0` callee=field/GetHandler L217 status=gap gap=G-dep
- `/functions/Auxiliary.SpiritReturnOperation/body/body/1/branches/0/cond` callee=field/IsRelateToEffect L218 status=gap gap=G-dep
- `/functions/Auxiliary.SpiritReturnReg/body/body/0/values/0` callee=field/GetHandler L181 status=gap gap=G-dep
- `/functions/Auxiliary.SpiritReturnReg/body/body/10/expr` callee=field/SetTarget L191 status=gap gap=G-dep
- `/functions/Auxiliary.SpiritReturnReg/body/body/11/expr` callee=field/SetOperation L192 status=gap gap=G-dep
- `/functions/Auxiliary.SpiritReturnReg/body/body/12/expr` callee=field/RegisterEffect L193 status=gap gap=G-dep
- `/functions/Auxiliary.SpiritReturnReg/body/body/13/values/0` callee=field/Clone L194 status=gap gap=G-dep
- `/functions/Auxiliary.SpiritReturnReg/body/body/14/expr` callee=field/SetType L195 status=gap gap=G-dep
- `/functions/Auxiliary.SpiritReturnReg/body/body/15/expr` callee=field/SetCondition L196 status=gap gap=G-dep
- `/functions/Auxiliary.SpiritReturnReg/body/body/16/expr` callee=field/SetTarget L197 status=gap gap=G-dep
- `/functions/Auxiliary.SpiritReturnReg/body/body/17/expr` callee=field/RegisterEffect L198 status=gap gap=G-dep
- `/functions/Auxiliary.SpiritReturnReg/body/body/2/expr` callee=field/SetType L183 status=gap gap=G-dep
- `/functions/Auxiliary.SpiritReturnReg/body/body/3/expr` callee=field/SetDescription L184 status=gap gap=G-dep
- `/functions/Auxiliary.SpiritReturnReg/body/body/4/expr` callee=field/SetCategory L185 status=gap gap=G-dep
- `/functions/Auxiliary.SpiritReturnReg/body/body/5/expr` callee=field/SetCode L186 status=gap gap=G-dep
- `/functions/Auxiliary.SpiritReturnReg/body/body/6/expr` callee=field/SetRange L187 status=gap gap=G-dep
- `/functions/Auxiliary.SpiritReturnReg/body/body/7/expr` callee=field/SetCountLimit L188 status=gap gap=G-dep
- `/functions/Auxiliary.SpiritReturnReg/body/body/8/expr` callee=field/SetReset L189 status=gap gap=G-dep
- `/functions/Auxiliary.SpiritReturnReg/body/body/9/expr` callee=field/SetCondition L190 status=gap gap=G-dep
- `/functions/Auxiliary.SpiritReturnTargetForced/body/body/1/expr` callee=field/SetOperationInfo L206 status=gap gap=G-dep
- `/functions/Auxiliary.SpiritReturnTargetForced/body/body/1/expr/args/2` callee=field/GetHandler L206 status=gap gap=G-dep
- `/functions/Auxiliary.SpiritReturnTargetOptional/body/body/0/branches/0/body/body/0/values/0` callee=chained_call/IsAbleToHand L213 status=gap gap=G-dep
- `/functions/Auxiliary.SpiritReturnTargetOptional/body/body/0/branches/0/body/body/0/values/0/obj` callee=field/GetHandler L213 status=gap gap=G-dep
- `/functions/Auxiliary.SpiritReturnTargetOptional/body/body/1/expr` callee=field/SetOperationInfo L214 status=gap gap=G-dep
- `/functions/Auxiliary.SpiritReturnTargetOptional/body/body/1/expr/args/2` callee=field/GetHandler L214 status=gap gap=G-dep
- `/functions/Auxiliary.TargetBoolFunction/body/body/1/values/0/body/body/0/values/0` callee=name/f L457 status=gap gap=G-helper
- `/functions/Auxiliary.TargetBoolFunction/body/body/1/values/0/body/body/0/values/0/args/1` callee=field/unpack L457 status=gap gap=G-dep
- `/functions/Auxiliary.TargetEqualFunction/body/body/1/values/0/body/body/0/values/0/lhs` callee=name/f L451 status=gap gap=G-helper
- `/functions/Auxiliary.TargetEqualFunction/body/body/1/values/0/body/body/0/values/0/lhs/args/1` callee=field/unpack L451 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardInGraveAlreadyCheckReg/body/body/1/branches/0/cond/lhs` callee=field/GetLabelObject L1510 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardInGraveAlreadyCheckReg/body/body/2/branches/0/body/body/0/expr` callee=field/SetLabelObject L1512 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardInGraveAlreadyCheckReg/body/body/2/branches/0/body/body/1/values/0/args/0` callee=field/GetHandler L1513 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardInGraveAlreadyCheckReg/body/body/2/branches/0/body/body/10/expr` callee=field/SetOperation L1522 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardInGraveAlreadyCheckReg/body/body/2/branches/0/body/body/11/expr` callee=field/SetReset L1523 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardInGraveAlreadyCheckReg/body/body/2/branches/0/body/body/12/expr` callee=field/SetLabelObject L1524 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardInGraveAlreadyCheckReg/body/body/2/branches/0/body/body/2/expr` callee=field/SetType L1514 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardInGraveAlreadyCheckReg/body/body/2/branches/0/body/body/3/expr` callee=field/SetCode L1515 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardInGraveAlreadyCheckReg/body/body/2/branches/0/body/body/4/expr` callee=field/SetProperty L1516 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardInGraveAlreadyCheckReg/body/body/2/branches/0/body/body/5/expr` callee=field/SetOperation L1517 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardInGraveAlreadyCheckReg/body/body/2/branches/0/body/body/6/expr` callee=field/SetLabelObject L1518 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardInGraveAlreadyCheckReg/body/body/2/branches/0/body/body/8/values/0` callee=field/Clone L1520 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardInGraveAlreadyCheckReg/body/body/2/branches/0/body/body/9/expr` callee=field/SetCode L1521 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardInGraveAlreadyCheckReg/body/body/2/branches/1/body/body/0/expr` callee=field/SetLabelObject L1527 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardInGraveAlreadyCheckReg/body/body/2/branches/1/body/body/2/branches/0/cond/lhs` callee=field/GetCode L1529 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardInGraveAlreadyCheckReg/body/body/2/branches/1/body/body/3/values/0/args/0` callee=field/GetHandler L1530 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardInGraveAlreadyCheckReg/body/body/2/branches/1/body/body/4/expr` callee=field/SetType L1531 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardInGraveAlreadyCheckReg/body/body/2/branches/1/body/body/5/expr` callee=field/SetCode L1532 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardInGraveAlreadyCheckReg/body/body/2/branches/1/body/body/6/expr` callee=field/SetProperty L1533 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardInGraveAlreadyCheckReg/body/body/2/branches/1/body/body/7/expr` callee=field/SetOperation L1534 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardInGraveAlreadyCheckReg/body/body/2/branches/1/body/body/8/expr` callee=field/SetLabelObject L1535 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardInGraveAlreadyCheckReg/body/body/2/branches/1/cond/rhs/lhs/operand` callee=field/IsActivated L1511 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardInGraveAlreadyReset1/body/body/0/expr` callee=chained_call/SetLabelObject L1542 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardInGraveAlreadyReset1/body/body/0/expr/obj` callee=field/GetLabelObject L1542 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardInGraveAlreadyReset1/body/body/1/expr` callee=field/Reset L1543 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardInGraveAlreadyReset2/body/body/0/values/0` callee=field/GetLabelObject L1546 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardInGraveAlreadyReset2/body/body/1/expr` callee=chained_call/SetLabelObject L1547 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardInGraveAlreadyReset2/body/body/1/expr/obj` callee=field/GetLabelObject L1547 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardInGraveAlreadyReset2/body/body/2/expr` callee=field/Reset L1548 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardInGraveAlreadyReset2/body/body/3/expr` callee=field/Reset L1549 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardMovedToPublicResetCheck_ToSingleCard/body/body/0/values/0` callee=field/GetOwner L1696 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardMovedToPublicResetCheck_ToSingleCard/body/body/1/values/0` callee=field/GetLabelObject L1697 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardMovedToPublicResetCheck_ToSingleCard/body/body/2/branches/0/body/body/0/expr` callee=field/Clear L1699 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardMovedToPublicResetCheck_ToSingleCard/body/body/2/branches/0/cond/lhs` callee=field/IsFaceup L1698 status=gap gap=G-dep
- `/functions/Auxiliary.ThisCardMovedToPublicResetCheck_ToSingleCard/body/body/2/branches/0/cond/rhs` callee=field/IsPublic L1698 status=gap gap=G-dep
- `/functions/Auxiliary.TriamidSpSummonType/body/body/0/values/0` callee=field/IsType L1093 status=gap gap=G-dep
- `/functions/Auxiliary.TurnPlayers/body/body/1/values/0/body/body/1/branches/0/body/body/0/values/0` callee=field/GetTurnPlayer L72 status=gap gap=G-dep
- `/functions/Auxiliary.TurnPlayers/body/body/1/values/0/body/body/2/branches/0/body/body/0/values/0/rhs` callee=field/GetTurnPlayer L73 status=gap gap=G-dep
- `/functions/Auxiliary.UnionEquipFilter/body/body/0/values/0/body/body/0/values/0` callee=field/GetUnionCount L387 status=gap gap=G-dep
- `/functions/Auxiliary.UnionEquipFilter/body/body/0/values/0/body/body/1/values/0/lhs/lhs/lhs` callee=field/IsFaceup L388 status=gap gap=G-dep
- `/functions/Auxiliary.UnionEquipFilter/body/body/0/values/0/body/body/1/values/0/lhs/rhs` callee=field/IsControler L388 status=gap gap=G-dep
- `/functions/Auxiliary.UnionEquipFilter/body/body/0/values/0/body/body/1/values/0/rhs` callee=name/filter L388 status=gap gap=G-helper
- `/functions/Auxiliary.UnionEquipLimit/body/body/0/values/0/body/body/0/values/0/lhs/expr/lhs` callee=field/IsControler L393 status=gap gap=G-dep
- `/functions/Auxiliary.UnionEquipLimit/body/body/0/values/0/body/body/0/values/0/lhs/expr/lhs/args/0` callee=field/GetHandlerPlayer L393 status=gap gap=G-dep
- `/functions/Auxiliary.UnionEquipLimit/body/body/0/values/0/body/body/0/values/0/lhs/expr/rhs` callee=name/filter L393 status=gap gap=G-helper
- `/functions/Auxiliary.UnionEquipLimit/body/body/0/values/0/body/body/0/values/0/rhs/lhs` callee=chained_call/GetEquipTarget L393 status=gap gap=G-dep
- `/functions/Auxiliary.UnionEquipLimit/body/body/0/values/0/body/body/0/values/0/rhs/lhs/obj` callee=field/GetHandler L393 status=gap gap=G-dep
- `/functions/Auxiliary.UnionEquipOperation/body/body/0/values/0/body/body/0/values/0` callee=field/GetHandler L410 status=gap gap=G-dep
- `/functions/Auxiliary.UnionEquipOperation/body/body/0/values/0/body/body/1/values/0` callee=field/GetFirstTarget L411 status=gap gap=G-dep
- `/functions/Auxiliary.UnionEquipOperation/body/body/0/values/0/body/body/2/branches/0/cond/lhs/operand` callee=field/IsRelateToEffect L412 status=gap gap=G-dep
- `/functions/Auxiliary.UnionEquipOperation/body/body/0/values/0/body/body/2/branches/0/cond/rhs` callee=field/IsFacedown L412 status=gap gap=G-dep
- `/functions/Auxiliary.UnionEquipOperation/body/body/0/values/0/body/body/3/branches/0/cond/lhs/operand` callee=field/IsRelateToEffect L413 status=gap gap=G-dep
- `/functions/Auxiliary.UnionEquipOperation/body/body/0/values/0/body/body/3/branches/0/cond/rhs/operand` callee=name/equip_filter L413 status=gap gap=G-helper
- `/functions/Auxiliary.UnionEquipOperation/body/body/0/values/0/body/body/5/expr` callee=field/SetUnionState L418 status=gap gap=G-dep
- `/functions/Auxiliary.UnionEquipTarget/body/body/0/values/0/body/body/0/values/0` callee=field/GetHandler L398 status=gap gap=G-dep
- `/functions/Auxiliary.UnionEquipTarget/body/body/0/values/0/body/body/1/branches/0/body/body/0/values/0/lhs` callee=field/IsLocation L399 status=gap gap=G-dep
- `/functions/Auxiliary.UnionEquipTarget/body/body/0/values/0/body/body/1/branches/0/body/body/0/values/0/rhs` callee=name/equip_filter L399 status=gap gap=G-helper
- `/functions/Auxiliary.UnionEquipTarget/body/body/0/values/0/body/body/2/branches/0/body/body/0/values/0/lhs/lhs/lhs` callee=field/GetFlagEffect L400 status=gap gap=G-dep
- `/functions/Auxiliary.UnionEquipTarget/body/body/0/values/0/body/body/2/branches/0/body/body/0/values/0/lhs/rhs/lhs` callee=field/GetLocationCount L400 status=gap gap=G-dep
- `/functions/Auxiliary.UnionEquipTarget/body/body/0/values/0/body/body/2/branches/0/body/body/0/values/0/rhs` callee=field/IsExistingTarget L400 status=gap gap=G-dep
- `/functions/Auxiliary.UnionEquipTarget/body/body/0/values/0/body/body/4/values/0` callee=field/SelectTarget L403 status=gap gap=G-dep
- `/functions/Auxiliary.UnionEquipTarget/body/body/0/values/0/body/body/5/expr` callee=field/SetOperationInfo L404 status=gap gap=G-dep
- `/functions/Auxiliary.UnionEquipTarget/body/body/0/values/0/body/body/6/expr` callee=field/RegisterFlagEffect L405 status=gap gap=G-dep
- `/functions/Auxiliary.UnionUnequipOperation/body/body/0/values/0` callee=field/GetHandler L429 status=gap gap=G-dep
- `/functions/Auxiliary.UnionUnequipOperation/body/body/1/branches/0/cond/operand` callee=field/IsRelateToEffect L430 status=gap gap=G-dep
- `/functions/Auxiliary.UnionUnequipTarget/body/body/0/values/0` callee=field/GetHandler L422 status=gap gap=G-dep
- `/functions/Auxiliary.UnionUnequipTarget/body/body/1/branches/0/body/body/0/values/0/lhs/lhs/lhs/lhs` callee=field/GetFlagEffect L423 status=gap gap=G-dep
- `/functions/Auxiliary.UnionUnequipTarget/body/body/1/branches/0/body/body/0/values/0/lhs/lhs/rhs/lhs` callee=field/GetLocationCount L423 status=gap gap=G-dep
- `/functions/Auxiliary.UnionUnequipTarget/body/body/1/branches/0/body/body/0/values/0/lhs/rhs` callee=field/GetEquipTarget L423 status=gap gap=G-dep
- `/functions/Auxiliary.UnionUnequipTarget/body/body/1/branches/0/body/body/0/values/0/rhs` callee=field/IsCanBeSpecialSummoned L423 status=gap gap=G-dep
- `/functions/Auxiliary.UnionUnequipTarget/body/body/2/expr` callee=field/SetOperationInfo L425 status=gap gap=G-dep
- `/functions/Auxiliary.UnionUnequipTarget/body/body/3/expr` callee=field/RegisterFlagEffect L426 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticExCostFilter/body/body/0/values/0/lhs` callee=field/IsAbleToRemoveAsCost L959 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticExCostFilter/body/body/0/values/0/rhs/expr/lhs` callee=field/IsHasEffect L959 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticExCostFilter/body/body/0/values/0/rhs/expr/rhs` callee=field/IsHasEffect L959 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticReleaseFilter/body/body/0/values/0/lhs` callee=field/IsLevelAbove L956 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticReleaseFilter/body/body/0/values/0/rhs` callee=field/IsLocation L956 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticSpSummonCondition/body/body/0/values/0/lhs/lhs` callee=field/GetCurrentPhase L953 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticSpSummonCondition/body/body/0/values/0/rhs/lhs` callee=field/GetCurrentPhase L953 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticSpSummonCost/body/body/0/values/0` callee=chained_call/Filter L962 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticSpSummonCost/body/body/0/values/0/args/1` callee=field/GetHandler L962 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticSpSummonCost/body/body/0/values/0/obj` callee=field/GetReleaseGroup L962 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticSpSummonCost/body/body/1/values/0` callee=field/GetMatchingGroup L963 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticSpSummonCost/body/body/2/expr` callee=field/Merge L964 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticSpSummonCost/body/body/3/branches/0/body/body/0/values/0/lhs` callee=field/GetCount L965 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticSpSummonCost/body/body/5/values/0` callee=chained_call/GetFirst L967 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticSpSummonCost/body/body/5/values/0/obj` callee=field/Select L967 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticSpSummonCost/body/body/6/values/0/lhs` callee=field/IsHasEffect L968 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticSpSummonCost/body/body/6/values/0/rhs` callee=field/IsHasEffect L968 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticSpSummonCost/body/body/7/branches/0/body/body/0/expr` callee=field/UseCountLimit L970 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticSpSummonLimit/body/body/0/values/0` callee=field/IsLevel L996 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticSpSummonOperation/body/body/0/values/0` callee=field/GetHandler L982 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticSpSummonOperation/body/body/1/branches/0/cond` callee=field/IsRelateToEffect L983 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticSpSummonOperation/body/body/3/expr` callee=field/SetType L987 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticSpSummonOperation/body/body/4/expr` callee=field/SetProperty L988 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticSpSummonOperation/body/body/5/expr` callee=field/SetCode L989 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticSpSummonOperation/body/body/6/expr` callee=field/SetTargetRange L990 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticSpSummonOperation/body/body/7/expr` callee=field/SetTarget L991 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticSpSummonOperation/body/body/8/expr` callee=field/SetReset L992 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticSpSummonTarget/body/body/0/branches/0/body/body/0/values/0/lhs/lhs` callee=field/GetLocationCount L977 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticSpSummonTarget/body/body/0/branches/0/body/body/0/values/0/rhs` callee=chained_call/IsCanBeSpecialSummoned L977 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticSpSummonTarget/body/body/0/branches/0/body/body/0/values/0/rhs/obj` callee=field/GetHandler L977 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticSpSummonTarget/body/body/1/expr` callee=field/SetOperationInfo L979 status=gap gap=G-dep
- `/functions/Auxiliary.UrsarcticSpSummonTarget/body/body/1/expr/args/2` callee=field/GetHandler L979 status=gap gap=G-dep
- `/functions/Auxiliary.UseExtraReleaseCount/body/body/0/values/0` callee=field/Filter L1460 status=gap gap=G-dep
- `/functions/Auxiliary.UseExtraReleaseCount/body/body/1/body/body/0/values/0` callee=field/IsHasEffect L1462 status=gap gap=G-dep
- `/functions/Auxiliary.UseExtraReleaseCount/body/body/1/body/body/1/branches/0/body/body/0/expr` callee=field/UseCountLimit L1463 status=gap gap=G-dep
- `/functions/Auxiliary.UseExtraReleaseCount/body/body/1/iter_exprs/0` callee=field/Next L1461 status=gap gap=G-dep
- `/functions/Auxiliary.bdcon/body/body/0/values/0` callee=field/GetHandler L765 status=gap gap=G-dep
- `/functions/Auxiliary.bdcon/body/body/1/values/0` callee=field/IsRelateToBattle L766 status=gap gap=G-dep
- `/functions/Auxiliary.bdgcon/body/body/0/values/0` callee=field/GetHandler L775 status=gap gap=G-dep
- `/functions/Auxiliary.bdgcon/body/body/1/values/0` callee=field/GetBattleTarget L776 status=gap gap=G-dep
- `/functions/Auxiliary.bdgcon/body/body/2/values/0/lhs/lhs` callee=field/IsRelateToBattle L777 status=gap gap=G-dep
- `/functions/Auxiliary.bdgcon/body/body/2/values/0/lhs/rhs` callee=field/IsLocation L777 status=gap gap=G-dep
- `/functions/Auxiliary.bdgcon/body/body/2/values/0/rhs` callee=field/IsType L777 status=gap gap=G-dep
- `/functions/Auxiliary.bdocon/body/body/0/values/0` callee=field/GetHandler L770 status=gap gap=G-dep
- `/functions/Auxiliary.bdocon/body/body/1/values/0/lhs` callee=field/IsRelateToBattle L771 status=gap gap=G-dep
- `/functions/Auxiliary.bdocon/body/body/1/values/0/rhs` callee=field/IsStatus L771 status=gap gap=G-dep
- `/functions/Auxiliary.bdogcon/body/body/0/values/0` callee=field/GetHandler L781 status=gap gap=G-dep
- `/functions/Auxiliary.bdogcon/body/body/1/values/0` callee=field/GetBattleTarget L782 status=gap gap=G-dep
- `/functions/Auxiliary.bdogcon/body/body/2/values/0/lhs/lhs/lhs` callee=field/IsRelateToBattle L783 status=gap gap=G-dep
- `/functions/Auxiliary.bdogcon/body/body/2/values/0/lhs/lhs/rhs` callee=field/IsStatus L783 status=gap gap=G-dep
- `/functions/Auxiliary.bdogcon/body/body/2/values/0/lhs/rhs` callee=field/IsLocation L783 status=gap gap=G-dep
- `/functions/Auxiliary.bdogcon/body/body/2/values/0/rhs` callee=field/IsType L783 status=gap gap=G-dep
- `/functions/Auxiliary.bfgcost/body/body/0/branches/0/body/body/0/values/0` callee=chained_call/IsAbleToRemoveAsCost L1122 status=gap gap=G-dep
- `/functions/Auxiliary.bfgcost/body/body/0/branches/0/body/body/0/values/0/obj` callee=field/GetHandler L1122 status=gap gap=G-dep
- `/functions/Auxiliary.bfgcost/body/body/1/expr/args/0` callee=field/GetHandler L1123 status=gap gap=G-dep
- `/functions/Auxiliary.bpcon/body/body/0/values/0/lhs` callee=field/IsAbleToEnterBP L807 status=gap gap=G-dep
- `/functions/Auxiliary.bpcon/body/body/0/values/0/rhs/expr/lhs/lhs` callee=field/GetCurrentPhase L807 status=gap gap=G-dep
- `/functions/Auxiliary.bpcon/body/body/0/values/0/rhs/expr/rhs/lhs` callee=field/GetCurrentPhase L807 status=gap gap=G-dep
- `/functions/Auxiliary.chainreg/body/body/0/branches/0/body/body/0/expr` callee=chained_call/RegisterFlagEffect L816 status=gap gap=G-dep
- `/functions/Auxiliary.chainreg/body/body/0/branches/0/body/body/0/expr/obj` callee=field/GetHandler L816 status=gap gap=G-dep
- `/functions/Auxiliary.chainreg/body/body/0/branches/0/cond/lhs` callee=chained_call/GetFlagEffect L815 status=gap gap=G-dep
- `/functions/Auxiliary.chainreg/body/body/0/branches/0/cond/lhs/obj` callee=field/GetHandler L815 status=gap gap=G-dep
- `/functions/Auxiliary.dabcheck/body/body/0/values/0/lhs` callee=field/GetClassCount L1143 status=gap gap=G-dep
- `/functions/Auxiliary.damcon1/body/body/0/values/0` callee=field/IsPlayerAffectedByEffect L880 status=gap gap=G-dep
- `/functions/Auxiliary.damcon1/body/body/1/values/0` callee=field/IsPlayerAffectedByEffect L881 status=gap gap=G-dep
- `/functions/Auxiliary.damcon1/body/body/4/values/0` callee=field/GetOperationInfo L884 status=gap gap=G-dep
- `/functions/Auxiliary.damcon1/body/body/5/branches/0/cond/rhs/operand` callee=field/IsPlayerAffectedByEffect L885 status=gap gap=G-dep
- `/functions/Auxiliary.damcon1/body/body/6/values/0` callee=field/GetOperationInfo L888 status=gap gap=G-dep
- `/functions/Auxiliary.damcon1/body/body/7/values/0/rhs/operand` callee=field/IsPlayerAffectedByEffect L889 status=gap gap=G-dep
- `/functions/Auxiliary.dlkcheck/body/body/0/values/0/lhs` callee=field/GetClassCount L1139 status=gap gap=G-dep
- `/functions/Auxiliary.dlvcheck/body/body/0/values/0/lhs` callee=field/GetClassCount L1131 status=gap gap=G-dep
- `/functions/Auxiliary.dncheck/body/body/0/values/0/lhs` callee=field/GetClassCount L1127 status=gap gap=G-dep
- `/functions/Auxiliary.dogcon/body/body/0/values/0` callee=field/GetHandler L792 status=gap gap=G-dep
- `/functions/Auxiliary.dogcon/body/body/1/values/0/lhs/lhs` callee=field/IsPreviousControler L793 status=gap gap=G-dep
- `/functions/Auxiliary.dogcon/body/body/1/values/0/lhs/rhs` callee=field/IsReason L793 status=gap gap=G-dep
- `/functions/Auxiliary.dogfcon/body/body/0/values/0` callee=field/GetHandler L797 status=gap gap=G-dep
- `/functions/Auxiliary.dogfcon/body/body/1/values/0/lhs/lhs/lhs` callee=field/IsPreviousLocation L798 status=gap gap=G-dep
- `/functions/Auxiliary.dogfcon/body/body/1/values/0/lhs/lhs/rhs` callee=field/IsPreviousControler L798 status=gap gap=G-dep
- `/functions/Auxiliary.dogfcon/body/body/1/values/0/lhs/rhs` callee=field/IsReason L798 status=gap gap=G-dep
- `/functions/Auxiliary.drccheck/body/body/0/values/0/lhs` callee=field/GetClassCount L1147 status=gap gap=G-dep
- `/functions/Auxiliary.drkcheck/body/body/0/values/0/lhs` callee=field/GetClassCount L1135 status=gap gap=G-dep
- `/functions/Auxiliary.dscon/body/body/0/values/0/lhs/lhs` callee=field/GetCurrentPhase L811 status=gap gap=G-dep
- `/functions/Auxiliary.dscon/body/body/0/values/0/rhs/operand` callee=field/IsDamageCalculated L811 status=gap gap=G-dep
- `/functions/Auxiliary.dsercon/body/body/0/values/0` callee=field/GetHandler L787 status=gap gap=G-dep
- `/functions/Auxiliary.dsercon/body/body/1/values/0/lhs` callee=field/IsRelateToBattle L788 status=gap gap=G-dep
- `/functions/Auxiliary.dsercon/body/body/1/values/0/rhs` callee=field/IsStatus L788 status=gap gap=G-dep
- `/functions/Auxiliary.evospcon/body/body/0/values/0` callee=field/GetHandler L915 status=gap gap=G-dep
- `/functions/Auxiliary.evospcon/body/body/1/values/0` callee=field/GetSpecialSummonInfo L916 status=gap gap=G-dep
- `/functions/Auxiliary.evospcon/body/body/2/values/0/lhs` callee=field/IsSummonType L917 status=gap gap=G-dep
- `/functions/Auxiliary.evospcon/body/body/2/values/0/rhs/expr/rhs` callee=field/IsSpecialSummonSetCard L917 status=gap gap=G-dep
- `/functions/Auxiliary.exccon/body/body/0/values/0/lhs/lhs` callee=field/GetTurnCount L803 status=gap gap=G-dep
- `/functions/Auxiliary.exccon/body/body/0/values/0/lhs/rhs` callee=chained_call/GetTurnID L803 status=gap gap=G-dep
- `/functions/Auxiliary.exccon/body/body/0/values/0/lhs/rhs/obj` callee=field/GetHandler L803 status=gap gap=G-dep
- `/functions/Auxiliary.exccon/body/body/0/values/0/rhs` callee=chained_call/IsReason L803 status=gap gap=G-dep
- `/functions/Auxiliary.exccon/body/body/0/values/0/rhs/obj` callee=field/GetHandler L803 status=gap gap=G-dep
- `/functions/Auxiliary.gbspcon/body/body/0/values/0` callee=field/GetHandler L909 status=gap gap=G-dep
- `/functions/Auxiliary.gbspcon/body/body/1/values/0` callee=field/GetSpecialSummonInfo L910 status=gap gap=G-dep
- `/functions/Auxiliary.gbspcon/body/body/2/values/0/lhs` callee=field/IsSummonType L911 status=gap gap=G-dep
- `/functions/Auxiliary.gbspcon/body/body/2/values/0/rhs/expr/rhs` callee=field/IsSpecialSummonSetCard L911 status=gap gap=G-dep
- `/functions/Auxiliary.gfcheck/body/body/1/values/0` callee=field/GetFirst L1152 status=gap gap=G-dep
- `/functions/Auxiliary.gfcheck/body/body/2/values/0` callee=field/GetNext L1153 status=gap gap=G-dep
- `/functions/Auxiliary.gfcheck/body/body/3/values/0/lhs/lhs` callee=name/f L1154 status=gap gap=G-helper
- `/functions/Auxiliary.gfcheck/body/body/3/values/0/lhs/rhs` callee=name/f L1154 status=gap gap=G-helper
- `/functions/Auxiliary.gfcheck/body/body/3/values/0/rhs/lhs` callee=name/f L1154 status=gap gap=G-helper
- `/functions/Auxiliary.gfcheck/body/body/3/values/0/rhs/rhs` callee=name/f L1154 status=gap gap=G-helper
- `/functions/Auxiliary.gffcheck/body/body/1/values/0` callee=field/GetFirst L1159 status=gap gap=G-dep
- `/functions/Auxiliary.gffcheck/body/body/2/values/0` callee=field/GetNext L1160 status=gap gap=G-dep
- `/functions/Auxiliary.gffcheck/body/body/3/values/0/lhs/lhs` callee=name/f1 L1161 status=gap gap=G-helper
- `/functions/Auxiliary.gffcheck/body/body/3/values/0/lhs/rhs` callee=name/f2 L1161 status=gap gap=G-helper
- `/functions/Auxiliary.gffcheck/body/body/3/values/0/rhs/lhs` callee=name/f1 L1161 status=gap gap=G-helper
- `/functions/Auxiliary.gffcheck/body/body/3/values/0/rhs/rhs` callee=name/f2 L1161 status=gap gap=G-helper
- `/functions/Auxiliary.imval1/body/body/0/values/0/operand` callee=field/IsImmuneToEffect L821 status=gap gap=G-dep
- `/functions/Auxiliary.indoval/body/body/0/values/0/rhs/rhs` callee=field/GetHandlerPlayer L829 status=gap gap=G-dep
- `/functions/Auxiliary.indsval/body/body/0/values/0/rhs` callee=field/GetHandlerPlayer L825 status=gap gap=G-dep
- `/functions/Auxiliary.mzctcheck/body/body/0/values/0/lhs` callee=field/GetMZoneCount L1164 status=gap gap=G-dep
- `/functions/Auxiliary.mzctcheckrel/body/body/1/values/0/lhs/lhs` callee=field/GetMZoneCount L1173 status=gap gap=G-dep
- `/functions/Auxiliary.mzctcheckrel/body/body/1/values/0/rhs` callee=field/CheckReleaseGroupEx L1173 status=gap gap=G-dep
- `/functions/Auxiliary.nbcon/body/body/0/values/0` callee=field/GetHandler L1416 status=gap gap=G-dep
- `/functions/Auxiliary.nbcon/body/body/1/values/0/lhs` callee=field/IsPlayerCanRemove L1417 status=gap gap=G-dep
- `/functions/Auxiliary.nbcon/body/body/1/values/0/rhs/expr/lhs/operand` callee=field/IsRelateToEffect L1417 status=gap gap=G-dep
- `/functions/Auxiliary.nbcon/body/body/1/values/0/rhs/expr/rhs` callee=field/IsAbleToRemove L1417 status=gap gap=G-dep
- `/functions/Auxiliary.nbtg/body/body/0/branches/0/body/body/0/values/0` callee=field/nbcon L1421 status=gap gap=G-dep
- `/functions/Auxiliary.nbtg/body/body/1/expr` callee=field/SetOperationInfo L1422 status=gap gap=G-dep
- `/functions/Auxiliary.nbtg/body/body/2/branches/0/body/body/0/expr` callee=field/SetOperationInfo L1424 status=gap gap=G-dep
- `/functions/Auxiliary.nbtg/body/body/2/branches/0/cond` callee=chained_call/IsRelateToEffect L1423 status=gap gap=G-dep
- `/functions/Auxiliary.nbtg/body/body/2/branches/0/cond/obj` callee=field/GetHandler L1423 status=gap gap=G-dep
- `/functions/Auxiliary.nbtg/body/body/3/branches/0/body/body/0/expr` callee=field/SetCategory L1427 status=gap gap=G-dep
- `/functions/Auxiliary.nbtg/body/body/3/branches/0/body/body/0/expr/args/0/lhs` callee=field/GetCategory L1427 status=gap gap=G-dep
- `/functions/Auxiliary.nbtg/body/body/3/branches/0/cond/lhs` callee=field/GetActivateLocation L1426 status=gap gap=G-dep
- `/functions/Auxiliary.nbtg/body/body/3/orelse/body/0/expr` callee=field/SetCategory L1429 status=gap gap=G-dep
- `/functions/Auxiliary.nbtg/body/body/3/orelse/body/0/expr/args/0/lhs` callee=field/GetCategory L1429 status=gap gap=G-dep
- `/functions/Auxiliary.ndcon/body/body/0/values/0` callee=field/GetHandler L1434 status=gap gap=G-dep
- `/functions/Auxiliary.ndcon/body/body/1/values/0/lhs/lhs` callee=field/IsHasType L1435 status=gap gap=G-dep
- `/functions/Auxiliary.ndcon/body/body/1/values/0/lhs/rhs/operand` callee=field/IsRelateToEffect L1435 status=gap gap=G-dep
- `/functions/Auxiliary.ndcon/body/body/1/values/0/rhs` callee=field/IsAbleToDeck L1435 status=gap gap=G-dep
- `/functions/Auxiliary.nzatk/body/body/0/values/0/lhs` callee=field/IsFaceup L841 status=gap gap=G-dep
- `/functions/Auxiliary.nzatk/body/body/0/values/0/rhs/lhs` callee=field/GetAttack L841 status=gap gap=G-dep
- `/functions/Auxiliary.nzdef/body/body/0/values/0/lhs` callee=field/IsFaceup L845 status=gap gap=G-dep
- `/functions/Auxiliary.nzdef/body/body/0/values/0/rhs/lhs` callee=field/GetDefense L845 status=gap gap=G-dep
- `/functions/Auxiliary.qlifilter/body/body/0/branches/0/body/body/0/values/0` callee=chained_call/GetLevel L894 status=gap gap=G-dep
- `/functions/Auxiliary.qlifilter/body/body/0/branches/0/body/body/0/values/0/obj` callee=field/GetHandler L894 status=gap gap=G-dep
- `/functions/Auxiliary.qlifilter/body/body/0/branches/0/body/body/1/values/0` callee=field/GetOwner L895 status=gap gap=G-dep
- `/functions/Auxiliary.qlifilter/body/body/0/branches/0/body/body/2/branches/0/cond` callee=field/IsType L896 status=gap gap=G-dep
- `/functions/Auxiliary.qlifilter/body/body/0/branches/0/body/body/2/branches/1/body/body/0/values/0/lhs` callee=field/GetOriginalRank L899 status=gap gap=G-dep
- `/functions/Auxiliary.qlifilter/body/body/0/branches/0/body/body/2/branches/1/cond` callee=field/IsType L896 status=gap gap=G-dep
- `/functions/Auxiliary.qlifilter/body/body/0/branches/0/body/body/2/orelse/body/0/values/0/lhs` callee=field/GetOriginalLevel L901 status=gap gap=G-dep
- `/functions/Auxiliary.qlifilter/body/body/0/branches/0/cond/lhs` callee=field/IsActiveType L893 status=gap gap=G-dep
- `/functions/Auxiliary.qlifilter/body/body/0/branches/0/cond/rhs` callee=field/IsActivated L893 status=gap gap=G-dep
- `/functions/Auxiliary.sumreg/body/body/0/values/0` callee=field/GetFirst L849 status=gap gap=G-dep
- `/functions/Auxiliary.sumreg/body/body/1/values/0` callee=field/GetLabel L850 status=gap gap=G-dep
- `/functions/Auxiliary.sumreg/body/body/2/body/body/0/branches/0/body/body/0/expr` callee=field/RegisterFlagEffect L853 status=gap gap=G-dep
- `/functions/Auxiliary.sumreg/body/body/2/body/body/0/branches/0/cond/lhs` callee=field/GetOriginalCode L852 status=gap gap=G-dep
- `/functions/Auxiliary.sumreg/body/body/2/body/body/1/values/0` callee=field/GetNext L855 status=gap gap=G-dep
- `/functions/Auxiliary.tgoval/body/body/0/values/0/rhs/rhs` callee=field/GetHandlerPlayer L837 status=gap gap=G-dep
- `/functions/Auxiliary.tgsval/body/body/0/values/0/rhs` callee=field/GetHandlerPlayer L833 status=gap gap=G-dep
- `/functions/Auxiliary.tkfcon/body/body/0/branches/0/body/body/0/values/0` callee=field/GetHandlerPlayer L875 status=gap gap=G-dep
- `/functions/Auxiliary.tkfcon/body/body/1/values/0` callee=field/IsExistingMatchingCard L876 status=gap gap=G-dep
- `/functions/Group.CheckSubGroup/body/body/4/values/0` callee=field/GrabSelectedCard L1235 status=gap gap=G-dep
- `/functions/Group.CheckSubGroup/body/body/6/branches/0/cond/rhs/expr/lhs/operand` callee=name/f L1237 status=gap gap=G-helper
- `/functions/Group.CheckSubGroup/body/body/6/branches/0/cond/rhs/expr/rhs/rhs/operand` callee=field/GCheckAdditional L1237 status=gap gap=G-dep
- `/functions/Group.CheckSubGroup/body/body/7/branches/0/cond/lhs/rhs` callee=name/f L1238 status=gap gap=G-helper
- `/functions/Group.CheckSubGroup/body/body/7/branches/0/cond/rhs/expr/rhs` callee=field/GCheckAdditional L1238 status=gap gap=G-dep
- `/functions/Group.CheckSubGroup/body/body/8/values/0` callee=field/Clone L1239 status=gap gap=G-dep
- `/functions/Group.CheckSubGroup/body/body/9/body/body/0/branches/0/cond` callee=field/CheckGroupRecursive L1241 status=gap gap=G-dep
- `/functions/Group.CheckSubGroup/body/body/9/body/body/1/expr` callee=field/RemoveCard L1242 status=gap gap=G-dep
- `/functions/Group.CheckSubGroup/body/body/9/iter_exprs/0` callee=field/Next L1240 status=gap gap=G-dep
- `/functions/Group.CheckSubGroupEach/body/body/3/values/0` callee=field/CreateGroup L1342 status=gap gap=G-dep
- `/functions/Group.CheckSubGroupEach/body/body/4/values/0` callee=field/IsExists L1343 status=gap gap=G-dep
- `/functions/Group.SelectSubGroup/body/body/0/values/0` callee=field/CreateGroup L1256 status=gap gap=G-dep
- `/functions/Group.SelectSubGroup/body/body/10/body/body/0/values/0` callee=field/CreateGroup L1269 status=gap gap=G-dep
- `/functions/Group.SelectSubGroup/body/body/10/body/body/1/values/0` callee=field/Clone L1270 status=gap gap=G-dep
- `/functions/Group.SelectSubGroup/body/body/10/body/body/2/body/body/0/branches/0/body/body/0/branches/0/body/body/0/expr` callee=field/Merge L1274 status=gap gap=G-dep
- `/functions/Group.SelectSubGroup/body/body/10/body/body/2/body/body/0/branches/0/body/body/0/branches/0/cond` callee=field/CheckGroupRecursiveCapture L1273 status=gap gap=G-dep
- `/functions/Group.SelectSubGroup/body/body/10/body/body/2/body/body/0/branches/0/body/body/0/orelse/body/0/expr` callee=field/RemoveCard L1276 status=gap gap=G-dep
- `/functions/Group.SelectSubGroup/body/body/10/body/body/2/body/body/0/branches/0/cond/operand` callee=field/IsContains L1272 status=gap gap=G-dep
- `/functions/Group.SelectSubGroup/body/body/10/body/body/2/iter_exprs/0` callee=field/Next L1271 status=gap gap=G-dep
- `/functions/Group.SelectSubGroup/body/body/10/body/body/3/expr` callee=field/Sub L1280 status=gap gap=G-dep
- `/functions/Group.SelectSubGroup/body/body/10/body/body/4/values/0/expr/rhs` callee=name/f L1281 status=gap gap=G-helper
- `/functions/Group.SelectSubGroup/body/body/10/body/body/7/values/0` callee=field/SelectUnselect L1284 status=gap gap=G-dep
- `/functions/Group.SelectSubGroup/body/body/10/body/body/9/branches/0/body/body/0/branches/0/body/body/0/expr` callee=field/AddCard L1288 status=gap gap=G-dep
- `/functions/Group.SelectSubGroup/body/body/10/body/body/9/branches/0/body/body/0/branches/0/cond/operand` callee=field/IsContains L1287 status=gap gap=G-dep
- `/functions/Group.SelectSubGroup/body/body/10/body/body/9/branches/0/body/body/0/orelse/body/0/expr` callee=field/RemoveCard L1291 status=gap gap=G-dep
- `/functions/Group.SelectSubGroup/body/body/10/body/body/9/branches/0/cond/operand` callee=field/IsContains L1286 status=gap gap=G-dep
- `/functions/Group.SelectSubGroup/body/body/4/values/0` callee=field/CreateGroup L1260 status=gap gap=G-dep
- `/functions/Group.SelectSubGroup/body/body/5/values/0` callee=field/GrabSelectedCard L1261 status=gap gap=G-dep
- `/functions/Group.SelectSubGroup/body/body/7/body/body/0/expr` callee=field/SelectUnselect L1264 status=gap gap=G-dep
- `/functions/Group.SelectSubGroup/body/body/7/iter_exprs/0` callee=field/Next L1263 status=gap gap=G-dep
- `/functions/Group.SelectSubGroup/body/body/8/expr` callee=field/Merge L1266 status=gap gap=G-dep
- `/functions/Group.SelectSubGroup/body/body/9/values/0/expr/rhs` callee=name/f L1267 status=gap gap=G-helper
- `/functions/Group.SelectSubGroupEach/body/body/4/values/0` callee=field/CreateGroup L1358 status=gap gap=G-dep
- `/functions/Group.SelectSubGroupEach/body/body/6/body/body/0/values/0` callee=field/Filter L1361 status=gap gap=G-dep
- `/functions/Group.SelectSubGroupEach/body/body/6/body/body/2/values/0` callee=field/SelectUnselect L1363 status=gap gap=G-dep
- `/functions/Group.SelectSubGroupEach/body/body/6/body/body/4/branches/0/body/body/0/expr` callee=field/AddCard L1366 status=gap gap=G-dep
- `/functions/Group.SelectSubGroupEach/body/body/6/body/body/4/branches/0/cond/operand` callee=field/IsContains L1365 status=gap gap=G-dep
- `/functions/Group.SelectSubGroupEach/body/body/6/body/body/4/orelse/body/0/expr` callee=field/Clear L1369 status=gap gap=G-dep
- `/functions/bit.extract/body/body/1/values/0` callee=name/fieldargs L42 status=gap gap=G-helper
- `/functions/bit.replace/body/body/1/values/0` callee=name/fieldargs L47 status=gap gap=G-helper
- `/functions/fieldargs/body/body/1/expr` callee=name/assert L35 status=gap gap=G-helper
- `/functions/fieldargs/body/body/2/expr` callee=name/assert L36 status=gap gap=G-helper
- `/functions/fieldargs/body/body/3/expr` callee=name/assert L37 status=gap gap=G-helper
- `/top_body/body/9/values/0` callee=field/pack L77 status=gap gap=G-dep

## 6. 结构保真（冻结检查器结论）

- 结论：未通过（冻结检查器拒收）
- 说明：保真按「整脚本逐语句逐表达式对应」判定；未通过不等于内容错，需按差异类别归因（数值写法/顶层语句/子集外构造）。

## 7. 剩余缺口（总账仍记为开放的实例）

- 计数：4435
- `script/utility.lua#/functions/Auxiliary.AND/body/body/0#O-REPR-STRUCT`
- `script/utility.lua#/functions/Auxiliary.AND/body/body/1#O-REPR-STRUCT`
- `script/utility.lua#/functions/Auxiliary.AND/body/body/1/values/0#O-REPR-STRUCT`
- `script/utility.lua#/functions/Auxiliary.AND/body/body/1/values/0/body/body/0#O-REPR-STRUCT`
- `script/utility.lua#/functions/Auxiliary.AND/body/body/1/values/0/body/body/1#O-REPR-STRUCT`
- `script/utility.lua#/functions/Auxiliary.AND/body/body/1/values/0/body/body/1/body/body/0#O-REPR-STRUCT`
- `script/utility.lua#/functions/Auxiliary.AND/body/body/1/values/0/body/body/1/body/body/0/values/0#O-DEP`
- `script/utility.lua#/functions/Auxiliary.AND/body/body/1/values/0/body/body/1/body/body/0/values/0#O-IDENT`
- `script/utility.lua#/functions/Auxiliary.AND/body/body/1/values/0/body/body/1/body/body/0/values/0#O-REPR-STRUCT`
- `script/utility.lua#/functions/Auxiliary.AND/body/body/1/values/0/body/body/1/body/body/1#O-REPR-STRUCT`
- …另有 4425 条，见义务账与总账。
