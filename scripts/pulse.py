"""Render a public GitHub contribution calendar and language distribution, using only stdlib."""
import collections
import datetime
import json
import os
import pathlib
import sys
import urllib.request

QUERY = """query {
  user(login:"caidaxing"){
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount weekday } }
      }
    }
    repositories(first:100, privacy:PUBLIC, isFork:false) {
      nodes {
        name
        languages(first:30,orderBy:{field:SIZE,direction:DESC}) {
          edges { size node { name } }
        }
      }
    }
  }
}"""
# Keep the profile repo, forks and private projects out of the language calculation.
PROJECTS = {"dramaflow","iprompt-2.0","meirifupan","daoyan-video-director"}
COLORS = {"TypeScript":"#69aaff","Python":"#ffd17a","Vue":"#5ce3b2","CSS":"#c7acff",
          "JavaScript":"#fff096","HTML":"#ff907f","Other":"#8398b7"}

def fetch():
    req=urllib.request.Request("https://api.github.com/graphql",
        data=json.dumps({"query":QUERY}).encode(),
        headers={"Authorization":"Bearer "+os.environ["GH_TOKEN"],"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=35) as result:
        return json.load(result)

def render(data, small=False):
    if data.get("errors"):
        raise ValueError("GitHub returned a partial response")
    public=data["data"]["user"]
    calendar=public["contributionsCollection"]["contributionCalendar"]
    weeks=calendar["weeks"]
    days=[d for w in weeks for d in w["contributionDays"]]
    if not 364<=len(days)<=375 or not 52<=len(weeks)<=54:
        raise ValueError("Unexpected calendar range")
    counts=[int(d["contributionCount"]) for d in days]
    if sum(counts)!=calendar["totalContributions"]:
        raise ValueError("Contribution totals differ")
    best=streak=0
    for c in counts:
        streak=streak+1 if c>0 else 0
        best=max(streak,best)
    langs=collections.Counter()
    found=set()
    for repo in public["repositories"]["nodes"]:
        if repo["name"] not in PROJECTS:
            continue
        found.add(repo["name"])
        for lang in repo["languages"]["edges"]:
            name=lang["node"]["name"]
            langs[name if name in COLORS else "Other"]+=int(lang["size"])
    if not langs or found!=PROJECTS:
        raise ValueError("Incomplete language coverage")
    total=sum(langs.values())
    top=langs.most_common(3)
    parts=top+[("Other",total-sum(size for _,size in top))]
    out=['''<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="452" viewBox="0 0 1080 452">
<style>
text{font-family:Arial,"PingFang SC",sans-serif;fill:#ebf6ff}
.label{font-size:20px;fill:#b2c4da}
.num{font-size:54px;font-weight:bold;letter-spacing:-1px}
.sprite{animation:run 24s linear infinite}
@keyframes run{from{stroke-dashoffset:111}to{stroke-dashoffset:-1860}}
@media(prefers-reduced-motion:reduce){.sprite{animation:none}}
</style>
<defs><linearGradient id="shade" x1="0" x2="1" y1="0" y2="1"><stop stop-color="#0d1b2f"/><stop offset="1" stop-color="#07101f"/></linearGradient></defs>
<rect x="1" y="1" width="1078" height="450" rx="23" stroke="#293b53" stroke-width="2" fill="url(#shade)"/>''']
    for i,(value,label) in enumerate([(sum(counts),"Contributions"),(sum(c>0 for c in counts),"Active days"),(best,"Longest streak")]):
        x=37+i*346
        out.append(f'<text x="{x}" y="75" class="num">{value}</text><text class="label" x="{x}" y="109">{label}</text>')
        if i>0:
            out.append(f'<path d="M{x-43} 38v70" stroke="#2b415d" stroke-width="2"/>')
    out.append('<path d="M971 66l18 17 36-42" fill="none" stroke="#6af4da" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>')
    # All squares remain static. A separate light trail visits active cells by date.
    step=1008/len(weeks)
    x0=36
    active=[]
    prev=-8
    for i,week in enumerate(weeks):
        x=round(x0+i*step,1)
        for d in week["contributionDays"]:
            count=int(d["contributionCount"])
            y=178+int(d["weekday"])*19
            month=datetime.date.fromisoformat(d["date"])
            if month.day==1 and i-prev>=3 and i<len(weeks)-1:
                prev=i
                out.append(f'<text x="{x}" y="161" class="label">{month:%b}</text>')
            if count:
                active.append((i,x+7.5,y+7.5))
            color=("#1d3049","#236965","#2ca590","#4cd4a4","#9affcb")[sum(count>=v for v in [1,3,6,10])]
            out.append(f'<rect x="{x}" y="{y}" width="15" height="15" rx="3" fill="{color}"/>')
    pts=[(44,242)]
    for i,x,y in active:
        if x>pts[-1][0]+30:
            pts.extend([(x-19,pts[-1][1]),(x-19,y)])
        pts.append((x,y))
    pts.append((1040,pts[-1][1]))
    route="M"+" ".join(f"{x:.1f},{y:.1f}" for x,y in pts)
    for width,opacity,size in [(14,.15,96),(8,.55,70),(6,1,38),(10,1,1)]:
        out.append(f'<path class="sprite" d="{route}" pathLength="1750" fill="none" stroke="#ffbe76" stroke-width="{width}" stroke-opacity="{opacity}" stroke-dasharray="{size} {3000-size}" stroke-linecap="round"/>')
    out.append('<path d="M36 334H1044" stroke="#293e58" stroke-width="1.5"/>')
    x=36
    for name,v in parts:
        width=1008*v/total
        out.append(f'<rect x="{x:.2f}" y="366" height="11" width="{max(0,width-4):.2f}" rx="5" fill="{COLORS[name]}"/>')
        x+=width
    for x,(name,size) in zip([36,346,619,850],parts):
        out.append(f'<circle cx="{x+6}" cy="412" r="6" fill="{COLORS[name]}"/><text x="{x+24}" y="420" font-size="22">{name} <tspan fill="#a3b9d3">{size/total:.1%}</tspan></text>')
    svg="".join(out)+"</svg>\n"
    if small:
        svg=svg.replace('height="452"','height="586"').replace('1080 452','1080 586').replace('height="450"','height="584"')
        svg=svg.replace('font-size:54px','font-size:68px').replace('font-size:20px','font-size:32px').replace('y="109"','y="117"')
        svg=svg.replace('class="label">Longest streak','class="label">Best streak')
        for i,x in enumerate([36,346,619,850]):
            dx=38+(i%2)*540
            dy=455+(i//2)*80
            svg=svg.replace(f'cx="{x+6}" cy="412" r="6"',f'cx="{dx+7}" cy="{dy-12}" r="10"')
            svg=svg.replace(f'x="{x+24}" y="420" font-size="22"',f'x="{dx+35}" y="{dy}" font-size="37"')
    return svg

if __name__=="__main__":
    data=json.loads(pathlib.Path(sys.argv[1]).read_text()) if len(sys.argv)>1 else fetch()
    target=pathlib.Path(__file__).resolve().parents[1]/"assets"/"pulse.svg"
    target.write_text(render(data),encoding="utf-8")
    target.with_name("pulse-small.svg").write_text(render(data,small=True),encoding="utf-8")
