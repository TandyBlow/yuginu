"""Card ids and script paths for the nine-card experiment."""

CIRC = 36521307
SIGMA = 27182739
DIA = 17946349
FACT = 87804365
DAL = 85692042
SPLASH = 59859086
HEAT = 61245672
RIBO = 24842059
LAP = 88021907
NINE = [CIRC, SIGMA, DIA, FACT, DAL, SPLASH, HEAT, RIBO, LAP]
NINE_NAMES = {
    CIRC: "斩机 圆武", SIGMA: "斩机 西格马", DIA: "斩机 径武",
    FACT: "斩机 超阶乘", DAL: "块斩机 达朗贝尔", SPLASH: "飞溅闪屏法师",
    HEAT: "解码语者·炽魂", RIBO: "连环栗仔球", LAP: "块斩机 拉普拉斯",
}
FILLERS = [2971090, 4035199, 4179849, 4392470, 7562372, 10538007,
           11714098, 12146024, 14977074, 15023985, 16972957, 17192817]
DDCROW = 24508238
MST = 5318639
NINE_PATHS = {f"script/c{c}.lua" for c in NINE}
