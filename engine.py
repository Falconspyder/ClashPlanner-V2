"""ForgeLab: original, abstract, offline strategy simulation.

The simulation has no connection with any game or remote service.
All locations, costs, resource amounts and outcomes are fictional.
"""
from __future__ import annotations
import math
import random
from copy import deepcopy

STRATEGIES=("Perimeter retrieval","Relay expedition","Shielded sweep")
DEFAULTS={"ore_weight":1.0,"energy_weight":1.0,"ore_reserve":350_000,
          "energy_reserve":350_000,"crew_target":5,"barrier_cost":250_000,
          "learning":True,"exploration":0.18,"storage_cap":6_000_000,
          "max_barriers":120,"barriers_per_cycle":12}
INITIAL={"ore":2_400_000,"energy":1_800_000,"barriers":0}


def validate_settings(settings):
    result=deepcopy(DEFAULTS)
    allowed=set(DEFAULTS)
    if not isinstance(settings,dict) or set(settings)-allowed:
        raise ValueError("Unknown configuration field.")
    result.update(settings)
    for k,lo,hi in (("ore_weight",0,10),("energy_weight",0,10),
                     ("ore_reserve",0,6_000_000),("energy_reserve",0,6_000_000),
                     ("crew_target",0,5),("barrier_cost",1,2_000_000),
                     ("exploration",0,1),("storage_cap",1_000_000,20_000_000),
                     ("max_barriers",0,500),("barriers_per_cycle",0,100)):
        v=result[k]
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not lo<=v<=hi:
            raise ValueError(f"{k} must be within {lo}–{hi}.")
        if k not in ("ore_weight","energy_weight","exploration") and int(v)!=v:
            raise ValueError(f"{k} must be a whole number.")
    if not isinstance(result["learning"], bool): raise ValueError("learning must be Boolean.")
    if result["ore_weight"]+result["energy_weight"]<=0: raise ValueError("Set at least one positive resource weight.")
    if max(result["ore_reserve"],result["energy_reserve"])>result["storage_cap"]:
        raise ValueError("Reserve cannot exceed storage capacity.")
    return result


def fresh(seed=42,settings=None):
    if isinstance(seed,bool) or not isinstance(seed,int) or not 0<=seed<=2**31-1: raise ValueError("Seed must be an integer from 0 to 2147483647.")
    settings=validate_settings(settings or {})
    return {"seed":seed,"settings":settings,"episode":0,"clock":0.0,
            "ore":min(INITIAL["ore"],settings["storage_cap"]),"energy":min(INITIAL["energy"],settings["storage_cap"]),
            "barriers":0,"crews":[None]*6,"crew_completions":0,"crew_starts":0,"total_ore":0,"total_energy":0,
            "models":{},"history":[],"last_candidates":[],"last_outcome":None}


def generate_sector(rng,index):
    # Rectangular tactical schematic: randomly placed caches and hazards.
    positions=rng.sample([(x,y) for x in range(12) for y in range(8)],rng.randint(10,17))
    n_hazards=rng.randint(3,min(7,len(positions)-4))
    hazards=[{"x":x,"y":y,"threat":rng.randint(1,5)} for x,y in positions[:n_hazards]]
    caches=[]
    for x,y in positions[n_hazards:]:
        caches.append({"x":x,"y":y,"ore":rng.randrange(40_000,230_001,10_000),
                       "energy":rng.randrange(40_000,230_001,10_000)})
    ore=sum(c["ore"] for c in caches);energy=sum(c["energy"] for c in caches)
    outer=lambda c: min(c["x"],11-c["x"],c["y"],7-c["y"])<=1
    edge=sum(c["ore"]+c["energy"] for c in caches if outer(c))/(ore+energy)
    threat=sum(h["threat"] for h in hazards)
    risk=min(1.0,threat/35)
    return {"id":f"Sector {index}","hazards":hazards,"caches":caches,"ore":ore,
            "energy":energy,"edge_share":round(edge,3),"risk":round(risk,3),
            "context":("H" if risk>=0.5 else "L")+("E" if edge>=0.5 else "I")}


def prior(sector,strategy):
    r=sector["risk"]; e=sector["edge_share"]
    # Distinct fictional strategy tradeoffs, not a model of a commercial game.
    if strategy==STRATEGIES[0]: return .26+.46*e-.15*r, 2.4+1.1*r, 24_000
    if strategy==STRATEGIES[1]: return .52+.20*(1-e)-.24*r, 3.8+1.3*r, 40_000
    return .69-.19*r+.04*e, 5.0+1.3*r, 64_000


def model_key(sector,strategy): return sector["context"]+"|"+strategy


def estimate(state,sector,strategy):
    s=state["settings"]; frac,minutes,cost=prior(sector,strategy)
    weighted=sector["ore"]*s["ore_weight"]+sector["energy"]*s["energy_weight"]
    prior_reward=(frac*weighted-cost*s["ore_weight"])/minutes
    row=state["models"].get(model_key(sector,strategy),{"n":0,"mean":0})
    n=row["n"]; mix=n/(n+8)
    # Learn correction to the heuristic, in normalized reward units.
    corrected=prior_reward*(1+mix*row["mean"])
    return max(0.0,corrected),prior_reward,minutes,cost,n


def choose(state,sectors,rng):
    s=state["settings"];options=[]
    for sector in sectors:
        estimates=[]
        for strategy in STRATEGIES:
            score,prior_score,minutes,cost,n=estimate(state,sector,strategy)
            uncertainty=1/math.sqrt(n+1)
            # Bounded exploration bonus in the simulator only.
            bonus=score*s["exploration"]*uncertainty if s["learning"] else 0
            estimates.append({"strategy":strategy,"score":round(score,1),"decision_score":round(score+bonus,1),
                              "prior":prior_score,"minutes":minutes,"cost":cost,"samples":n})
        best=max(estimates,key=lambda x:x["decision_score"])
        options.append({**sector,"estimates":estimates,"best":best})
    chosen=max(options,key=lambda o:o["best"]["decision_score"])
    # Occasional deliberately exploratory choice allows less-used strategies to learn.
    explored=s["learning"] and rng.random()<s["exploration"]
    if explored:
        choices=[(c,e) for c in options for e in c["estimates"]]
        chosen,best=rng.choice(choices)
    else: best=chosen["best"]
    return options,chosen,best,explored


def get_actual_fraction(sector,strategy,rng):
    base,_,_=prior(sector,strategy);r=sector["risk"];e=sector["edge_share"]
    # Hidden simulator effects give learning something to discover.
    if strategy==STRATEGIES[0]: bias=.12 if e>=.5 else -.10
    elif strategy==STRATEGIES[1]: bias=.16 if e<.5 else -.05
    else: bias=.12 if r>=.5 else -.12
    return max(.08,min(.93,base+bias+rng.gauss(0,.085)))


def crew_busy(state): return sum(job is not None for job in state["crews"])


def apply_work(state,rng):
    s=state["settings"];completed=0;started=0;walls=0
    for i,job in enumerate(state["crews"]):
        if job is not None and job["finish"]<=state["clock"]:
            state["crews"][i]=None;completed+=1
    state["crew_completions"]+=completed
    # Allocate at most the configured number of active crews, preserving a free crew.
    for i,job in enumerate(state["crews"]):
        if crew_busy(state)>=s["crew_target"]: break
        if job is not None: continue
        cost=rng.randrange(140_000,330_001,10_000)
        resource="ore" if state["ore"]-s["ore_reserve"]>=cost else "energy"
        if state[resource]-s[resource+"_reserve"]<cost: continue
        state[resource]-=cost
        duration=rng.randrange(20,91,5)
        state["crews"][i]={"task":rng.choice(["Fabrication","Survey hub","Depot reinforcement","Workshop retrofit"]),
                           "finish":round(state["clock"]+duration,2),"cost":cost,"resource":resource,"duration":duration}
        started+=1
    state["crew_starts"]+=started
    remaining=max(0,s["max_barriers"]-state["barriers"])
    if crew_busy(state)<len(state["crews"]) and remaining:
        count=min(remaining,s["barriers_per_cycle"])
        ore_n=min(count,max(0,int((state["ore"]-s["ore_reserve"])//s["barrier_cost"])))
        state["ore"]-=ore_n*s["barrier_cost"]
        energy_n=min(count-ore_n,max(0,int((state["energy"]-s["energy_reserve"])//s["barrier_cost"])))
        state["energy"]-=energy_n*s["barrier_cost"]
        walls=ore_n+energy_n
        state["barriers"]+=walls
    return completed,started,walls


def step(state):
    # Never mutates callers' state. Seed+episode makes restarts reproducible.
    st=deepcopy(state);s=st["settings"];episode=st["episode"]+1
    rng=random.Random(st["seed"]*1_000_003+episode*7919)
    sectors=[generate_sector(rng,i) for i in range(1,4)]
    candidates,selected,choice,explored=choose(st,sectors,rng)
    fraction=get_actual_fraction(selected,choice["strategy"],rng)
    actual_minutes=round(choice["minutes"]+rng.uniform(.15,.85),2)
    gross_ore=round(selected["ore"]*fraction)
    gross_energy=round(selected["energy"]*fraction)
    paid=min(st["ore"],choice["cost"])
    gained_ore=gross_ore-paid
    gain_score=(gained_ore*s["ore_weight"]+gross_energy*s["energy_weight"])/actual_minutes
    if s["learning"]:
        key=model_key(selected,choice["strategy"])
        row=st["models"].setdefault(key,{"n":0,"mean":0.0})
        correction=max(-.9,min(2.0,gain_score/max(1.0,choice["prior"])-1.0))
        row["n"]+=1
        row["mean"]+=(correction-row["mean"])/row["n"]
    st["ore"]=min(s["storage_cap"],max(0,st["ore"]+gained_ore))
    st["energy"]=min(s["storage_cap"],st["energy"]+gross_energy)
    st["total_ore"]+=gained_ore;st["total_energy"]+=gross_energy
    st["clock"]=round(st["clock"]+actual_minutes,2);st["episode"]=episode
    completed,started,walls=apply_work(st,rng)
    outcome={"episode":episode,"sector":selected["id"],"strategy":choice["strategy"],
             "explored":explored,"context":selected["context"],"fraction":round(fraction,3),
             "minutes":actual_minutes,"ore_gain":gained_ore,"energy_gain":gross_energy,
             "score":round(gain_score,1),"prediction":choice["score"],"barriers_added":walls,
             "crews_started":started,"crews_completed":completed,"ore":st["ore"],"energy":st["energy"]}
    st["last_candidates"]=candidates;st["last_outcome"]=outcome
    st["history"]=(st["history"]+[outcome])[-250:]
    return st


def manual_budget(gold,elixir,gold_reserve,elixir_reserve,wall_cost,total,busy,target,walls,elixir_allowed):
    numerical=(gold,elixir,gold_reserve,elixir_reserve,wall_cost,total,busy,target,walls)
    if any(isinstance(x,bool) or not isinstance(x,int) or x<0 or x>10**12 for x in numerical):
        raise ValueError("All amounts and builder counts must be non-negative whole numbers.")
    if wall_cost<1 or total<1 or busy>total or target>=total:
        raise ValueError("Invalid cost or builder target; leave at least one builder free.")
    if not isinstance(elixir_allowed,bool): raise ValueError("Invalid eligibility setting.")
    gold_n=min(walls,max(0,gold-gold_reserve)//wall_cost)
    elixir_n=min(walls-gold_n,max(0,elixir-elixir_reserve)//wall_cost) if elixir_allowed else 0
    if busy==total: gold_n=elixir_n=0
    return {"gold_walls":gold_n,"elixir_walls":elixir_n,"walls":gold_n+elixir_n,
            "gold_after":gold-gold_n*wall_cost,"elixir_after":elixir-elixir_n*wall_cost,
            "assign":min(max(0,target-busy),max(0,total-busy-1)),"free":total-busy}
