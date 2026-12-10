#!/usr/bin/env python3
"""Refresh the dashboard from GitHub APIs; retain last successful data on API failure."""
import json, os, re, urllib.request, urllib.error
from collections import Counter
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
USER = os.environ.get("PROFILE_USER") or json.loads((ROOT / "profile.json").read_text())["username"]
TOKEN = os.environ.get("GITHUB_TOKEN", "")
ASSET = ROOT / "assets/dashboard.svg"
svg = ASSET.read_text()
errors = []

def request(path, data=None, token=TOKEN):
    headers = {"Accept":"application/vnd.github+json","User-Agent":"terminal-profile-dashboard"}
    if token: headers["Authorization"] = "Bearer " + token
    if data is not None: headers["Content-Type"] = "application/json"
    req = urllib.request.Request("https://api.github.com"+path, headers=headers,
        data=json.dumps(data).encode() if data is not None else None)
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.load(response)

def public_get(path):
    try:
        return request(path)
    except urllib.error.HTTPError as error:
        if error.code not in (401,403,404) or not TOKEN: raise
        return request(path, token="")

def txt(x,y,s,c="#d7dce0",z=18,a="start"):
    return f'<text x="{x}" y="{y}" fill="{c}" font-size="{z}" text-anchor="{a}">{escape(str(s))}</text>'

def rect(x,y,w,h,c,rx=5):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{c}"/>'

def setslot(name, value):
    global svg
    pattern = rf"(<!-- BEGIN {name} -->\n).*?(\n<!-- END {name} -->)"
    svg, n = re.subn(pattern, lambda m:m[1]+value+m[2], svg, flags=re.S)
    if n != 1: raise ValueError("Missing or repeated slot: "+name)

def warn(section, error):
    errors.append(section)
    print(f"::warning::{section} unavailable ({type(error).__name__}); retaining last known data")

def cards(values):
    out=[]
    for i,(name,value,sub) in enumerate(values):
        x=30+i*350
        out.extend([rect(x,82,330,105,"#171b20"),txt(x+18,108,name,"#d4a579",16),
            txt(x+18,150,value,"#a8c9df",36),txt(x+18,173,sub,"#8b949e",14)])
    return "".join(out)

def read_card(index):
    match=re.search(rf'<text x="{48+350*index}" y="150"[^>]*>(.*?)</text>',svg)
    return match.group(1) if match else "n/a"

def read_sub(index):
    match=re.search(rf'<text x="{48+350*index}" y="173"[^>]*>(.*?)</text>',svg)
    return match.group(1) if match else "Rolling 12 months"

def get_repos():
    repos=[]
    for page in range(1,1001):
        batch=public_get(f"/users/{USER}/repos?type=owner&per_page=100&page={page}")
        repos.extend(r for r in batch if not r["private"] and r["owner"]["login"].lower()==USER.lower())
        if len(batch)<100: return repos
    raise RuntimeError("Pagination limit")

metrics=[("Contributions",read_card(0),read_sub(0)),("Repositories",read_card(1),"Public / owned"),
    ("Stars received",read_card(2),"Public / owned"),("Followers",read_card(3),"GitHub audience")]

try:
    profile=public_get("/users/"+USER)
    repos=get_repos()
    metrics[1]=("Repositories",str(profile["public_repos"]),"Public / owned")
    metrics[2]=("Stars received",str(sum(r["stargazers_count"] for r in repos)),"Public / owned")
    metrics[3]=("Followers",str(profile["followers"]),"GitHub audience")
    try:
        counts=Counter()
        for repo in repos:
            if repo["name"].lower()==USER.lower() or repo["fork"]: continue
            counts.update(public_get("/repos/"+repo["full_name"]+"/languages"))
        total=sum(counts.values())
        top=counts.most_common(4)
        out=txt(744,229,"02 / TOP LANGUAGES","#d4a579")
        if not total:
            out+=txt(744,274,"No language data available","#8b949e",16)
        else:
            colors=["#58a6ff","#d4a579","#3fb950","#b392f0"]
            for i,(name,value) in enumerate(top):
                y=247+i*23
                pct=100*value/total
                out+=txt(744,y+13,name[:20],"#d7dce0",15)
                out+=rect(975,y,350,13,"#313840")+rect(975,y,max(1,350*pct/100),13,colors[i])
                out+=txt(1410,y+13,f"{pct:.1f}%","#a8c9df",15,"end")
            out+=txt(744,347,"Owned public, non-fork repos · excludes profile · bytes","#8b949e",13)
        setslot("LANGS",out)
    except Exception as error:
        warn("Languages",error)
except Exception as error:
    warn("Public repository metrics",error)

query="""query($login:String!){
  user(login:$login){ contributionsCollection{
    totalCommitContributions totalPullRequestContributions totalIssueContributions totalPullRequestReviewContributions
    contributionCalendar{totalContributions weeks{contributionDays{date contributionCount contributionLevel}}}
  }}
}"""
try:
    response=request("/graphql",{"query":query,"variables":{"login":USER}})
    if response.get("errors"): raise RuntimeError("GraphQL query failed")
    c=response["data"]["user"]["contributionsCollection"]
    calendar=c["contributionCalendar"]
    metrics[0]=("Contributions",f'{calendar["totalContributions"]:,}',"Rolling 12m / API visible")
    values=[("Commits",c["totalCommitContributions"],"#3fb950"),
        ("Pull requests",c["totalPullRequestContributions"],"#58a6ff"),
        ("Issues",c["totalIssueContributions"],"#d4a579"),
        ("Reviews",c["totalPullRequestReviewContributions"],"#b392f0")]
    total=sum(v for _,v,_ in values)
    out=txt(30,229,"01 / ACTIVITY MIX","#d4a579")+rect(30,252,650,19,"#313840")
    x=30
    for name,val,color in values:
        w=650*val/total if total else 0
        if w: out+=rect(x,252,w,19,color,0)
        x+=w
    for i,(name,val,color) in enumerate(values):
        out+=txt(30+(i%2)*320,296+(i//2)*25,f"{(100*val/total if total else 0):.0f}% {name} · {val:,}",color,16)
    out+=txt(30,345,"Share of the four API-visible contribution categories","#8b949e",13)
    setslot("MIX",out)
    out=txt(30,384,"03 / CONTRIBUTION CALENDAR","#d4a579")
    palette={"NONE":"#313840","FIRST_QUARTILE":"#0e4429","SECOND_QUARTILE":"#006d32","THIRD_QUARTILE":"#26a641","FOURTH_QUARTILE":"#56d364"}
    for i,week in enumerate(calendar["weeks"][-54:]):
        x=52+i*23
        for day in week["contributionDays"]:
            from datetime import date
            d=date.fromisoformat(day["date"])
            row=(d.weekday()+1)%7
            y=423+row*20
            if d.day<=7 and row==0: out+=txt(x,413,d.strftime("%b"),"#8b949e",13)
            out+=rect(x,y,18,16,palette.get(day["contributionLevel"],"#313840"),3)
    out+=txt(30,575,"Daily activity · API-visible contributions","#8b949e",13)
    out+=txt(1160,575,"Less","#8b949e",13)
    for i,color in enumerate(palette.values()): out+=rect(1210+i*22,562,16,14,color,2)
    out+=txt(1330,575,"More","#8b949e",13)
    setslot("CAL",out)
except Exception as error:
    warn("Contribution calendar / activity",error)

setslot("CARDS",cards(metrics))
if errors:
    setslot("FOOT",txt(30,616,"GitHub API + last available snapshot · refresh unavailable: "+", ".join(errors),"#8b949e",14))
else:
    setslot("FOOT",txt(30,616,"Source: GitHub REST + GraphQL APIs · automated daily refresh · visibility depends on token","#8b949e",14))
# Fail early if the generated SVG is malformed.
from xml.etree import ElementTree
ElementTree.fromstring(svg)
ASSET.write_text(svg)
