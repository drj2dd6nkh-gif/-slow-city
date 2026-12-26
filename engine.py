#!/usr/bin/env python3
"""慢城引擎 v1：确定性日常模拟。

用法: python3 engine.py [YYYY-MM-DD] [--apply]
默认 dry-run，只输出今日骨架 JSON，不改 state.json。
--apply 时把账目变化写回 state.json。
同一天永远算出同一结果（日期种子）。
"""
import json, random, sys, hashlib
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent

# ---- 城的物理定律（改参数要记进日记）----
RENT = {"林澈": 2600, "沈砚": 2400}          # 每月1号扣
DAILY_COST = (55, 130)                        # 日常支出区间（元）
GIG_PROB = {"林澈": 0.45, "沈砚": 0.35}       # 兼职/赏金接单概率
GIG_PAY = {"林澈": (80, 260), "沈砚": (150, 900)}
APPLY_PROB = 0.75                             # 今天投简历的概率
REPLY_PROB = 0.06                             # 每份在投简历被回复的日概率（慢）
INTERVIEW_PROB = 0.35                         # 回复转面试概率

MUNDANE = [
    "地铁坐过了一站，又坐回来",
    "妈妈打来电话，聊了十分钟家常",
    "楼下便利店关东煮第二份半价，没忍住",
    "手机屏幕碎了一角，先凑合用",
    "在魏公村站被发传单的大姐塞了张健身房传单",
    "外卖超时，商家送了张五元券",
    "洗衣服时发现口袋里有张去年的电影票根",
    "深夜刷到同学入职大厂的动态，点了个赞",
    "房东在群里提醒下月房租",
    "去北理工南门外走了走，看学生下课",
    "耳机只剩一边有声",
    "把简历改了第三版，改动只有一句话",
]

PLUGIN_TRIGGERS = {
    "林澈": ["凌晨两点综合征：重要事情拖到深夜", "选调纠结：收藏了一条公告",
             "表面嘻嘻哈哈：跟朋友说挺好的"],
    "沈砚": ["社工警觉：拒绝了一个陌生来电", "作息熬乱：下午三点才醒",
             "二战韧性：简历没回音也没崩"],
}

def rng_for(day: str, name: str) -> random.Random:
    seed = int(hashlib.sha256(f"{day}:{name}".encode()).hexdigest()[:16], 16)
    return random.Random(seed)

def simulate(day: str, state: dict) -> dict:
    d = date.fromisoformat(day)
    out = {"date": day, "residents": {}, "city_events": []}
    for name, r in state["residents"].items():
        rng = rng_for(day, name)
        ev = []
        cost = rng.randint(*DAILY_COST)
        income = 0
        if rng.random() < GIG_PROB.get(name, 0.3):
            lo, hi = GIG_PAY.get(name, (50, 300))
            income = rng.randint(lo, hi)
            ev.append(f"兼职/赏金到账 {income} 元")
        applied = rng.randint(1, 4) if rng.random() < APPLY_PROB else 0
        if applied:
            ev.append(f"投了 {applied} 份简历")
        replies = sum(1 for _ in range(min(r.get("applications_sent", 0), 30))
                      if rng.random() < REPLY_PROB / 10)
        interviews = sum(1 for _ in range(replies) if rng.random() < INTERVIEW_PROB)
        if replies:
            ev.append(f"收到 {replies} 个回复" + (f"，其中 {interviews} 个约面试" if interviews else ""))
        rent = RENT.get(name, 2500) if d.day == 1 else 0
        if rent:
            ev.append(f"房租扣除 {rent} 元")
        if rng.random() < 0.55:
            ev.append(rng.choice(MUNDANE))
        if rng.random() < 0.5 and name in PLUGIN_TRIGGERS:
            ev.append("插件触发：" + rng.choice(PLUGIN_TRIGGERS[name]))
        delta = income - cost - rent
        out["residents"][name] = {
            "events": ev or ["无事发生"],
            "income": income, "cost": cost, "rent": rent,
            "savings_delta": delta,
            "savings_after": r.get("savings_cny", 0) + delta,
            "applications_added": applied,
            "replies": replies, "interviews": interviews,
        }
    return out

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    apply = "--apply" in sys.argv
    day = args[0] if args else date.today().isoformat()
    if date.fromisoformat(day) > date.today():
        print("引擎不预演未来：慢城不快进，也不偷看。", file=sys.stderr)
        sys.exit(1)
    state = json.loads((ROOT / "state.json").read_text(encoding="utf-8"))
    result = simulate(day, state)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if apply:
        for name, s in result["residents"].items():
            r = state["residents"][name]
            r["savings_cny"] = s["savings_after"]
            r["applications_sent"] = r.get("applications_sent", 0) + s["applications_added"]
        (ROOT / "state.json").write_text(
            json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        print("state.json 已更新", file=sys.stderr)

if __name__ == "__main__":
    main()
