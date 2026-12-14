"""Look and feel: CSS and small HTML builders. Everything flush-left (Markdown would treat indented HTML as code)."""
import html

import streamlit as st

from rules import LEVEL_NAMES

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;0,6..72,600;1,6..72,400&family=Schibsted+Grotesk:wght@400;500;600&display=swap');
:root{
  --fog:#E9EEF1; --paper:#F6F8F9; --ink:#12202C; --slate:#566774; --line:#C9D4DB;
  --ridge:#1D5C8F; --ridge-soft:#D6E4EF;
  --lv0:#D3E4D9; --lv1:#EFD88C; --lv2:#E48A3A; --lv3:#B5312A;
  --serif:'Newsreader',Georgia,'Times New Roman',serif;
  --sans:'Schibsted Grotesk','Segoe UI',system-ui,sans-serif;
}
html,body,.stApp,.stApp p,.stApp li,.stApp button{font-family:var(--sans);}
.stApp{background:var(--fog);}
header[data-testid="stHeader"]{background:transparent;}
#MainMenu,footer,[data-testid="stToolbar"],[data-testid="stDecoration"]{visibility:hidden;height:0;}
.block-container{max-width:1160px;padding:1.6rem 1.4rem 4rem;}
h1,h2,h3{font-family:var(--serif)!important;color:var(--ink);letter-spacing:-0.01em;}
p,li{color:var(--ink);line-height:1.55;}

.masthead{display:flex;align-items:baseline;gap:.9rem;flex-wrap:wrap;margin-bottom:1.2rem;}
.masthead .mark{font-family:var(--serif)!important;font-size:1.35rem;font-weight:600;color:var(--ink);}
.masthead .place{color:var(--slate);font-size:1rem;}
.masthead .fresh{margin-left:auto;color:var(--slate);font-size:.88rem;}

.verdict{font-family:var(--serif)!important;font-weight:500;font-size:clamp(1.9rem,4.2vw,3.1rem);line-height:1.1;
  letter-spacing:-0.02em;color:var(--ink);margin:.2rem 0 .7rem;max-width:20ch;}
.verdict-sub{font-size:1.12rem;color:var(--ink);max-width:46ch;margin:0;}
.verdict-sub b{font-weight:600;border-bottom:3px solid var(--ridge-soft);}

.now{border-left:1px solid var(--line);padding-left:1.4rem;}
.now .row{display:flex;justify-content:space-between;gap:1rem;padding:.42rem 0;border-bottom:1px solid var(--line);font-size:.98rem;}
.now .row:last-child{border-bottom:0;}
.now .k{color:var(--slate);}
.now .v{font-weight:600;font-variant-numeric:tabular-nums;}
.now .stamp{color:var(--slate);font-size:.86rem;margin:0 0 .3rem;}

.sect,.stMarkdown h2.sect{font-family:var(--serif)!important;font-size:1.55rem!important;font-weight:600!important;margin:3.2rem 0 .3rem!important;padding:0!important;line-height:1.2!important;}
.sect-note{color:var(--slate);margin:0 0 .9rem;font-size:.98rem;max-width:70ch;}

.strip-wrap{overflow-x:auto;padding-bottom:.4rem;}
.strip{display:grid;grid-template-columns:118px repeat(24,minmax(22px,1fr));gap:3px;align-items:center;min-width:760px;}
.strip .lab{font-size:.92rem;color:var(--ink);}
.strip .tick{font-size:.74rem;color:var(--slate);white-space:nowrap;font-variant-numeric:tabular-nums;height:1.1rem;}
.cell{height:28px;border-radius:3px;}
.lv0{background:var(--lv0);} .lv1{background:var(--lv1);} .lv2{background:var(--lv2);}
.lv3{background:var(--lv3) repeating-linear-gradient(135deg,rgba(255,255,255,.38) 0 3px,transparent 3px 7px);}
.cell.day{height:8px;background:#F1DE9A;} .cell.night{height:8px;background:#34495C;}
.legend{display:flex;gap:1.3rem;flex-wrap:wrap;margin-top:.8rem;color:var(--slate);font-size:.88rem;}
.legend span{display:inline-flex;align-items:center;gap:.4rem;}
.legend i{display:inline-block;width:16px;height:12px;border-radius:2px;}

.report{max-width:68ch;border-top:3px solid var(--ink);padding-top:.9rem;}
.report h3{font-size:1.8rem;line-height:1.15;margin:.1rem 0 .4rem;font-weight:600;}
.report .by{color:var(--slate);font-size:.9rem;margin-bottom:.9rem;}
.report p{font-family:var(--serif)!important;font-size:1.12rem;line-height:1.6;margin:.2rem 0 .7rem;}
.badge{display:inline-block;padding:.05rem .5rem;border-radius:999px;font-size:.78rem;font-weight:600;
  background:var(--ridge-soft);color:var(--ridge);margin-right:.4rem;}
.badge.test{background:#F4E3C2;color:#7A4B00;}
.badge.warn{background:#F6D9D5;color:#8E2219;}

.stations{display:grid;grid-template-columns:repeat(4,1fr);gap:0;margin:.6rem 0 0;}
.station{padding:0 1.1rem 0 0;position:relative;}
.station + .station{padding-left:1.1rem;border-left:1px solid var(--line);}
.station h4{font-family:var(--serif)!important;font-size:1.25rem;margin:0 0 .15rem;}
.station .job{color:var(--slate);font-size:.93rem;margin:0 0 .5rem;}
.station .meta{font-size:.9rem;margin:0;}
@media (max-width:820px){.stations{grid-template-columns:1fr 1fr;row-gap:1.2rem;}.station:nth-child(odd){border-left:0;padding-left:0;}}

.alertcols{display:grid;grid-template-columns:repeat(3,1fr);gap:1.4rem;}
.alertcol h4{font-family:var(--serif)!important;font-size:1.15rem;margin:0 0 .3rem;}
.alertcol p{margin:0;font-size:.98rem;}
@media (max-width:820px){.alertcols{grid-template-columns:1fr;}}

.tl{list-style:none;padding:0;margin:.4rem 0 0;max-width:60ch;}
.tl li{display:flex;gap:1rem;padding:.5rem 0;border-bottom:1px solid var(--line);}
.tl .when{width:8.2rem;color:var(--slate);font-variant-numeric:tabular-nums;flex:none;}
.tl .what{font-weight:600;width:6.4rem;flex:none;}

table.log{border-collapse:collapse;width:100%;font-size:.94rem;}
table.log th{text-align:left;font-weight:600;color:var(--slate);border-bottom:1px solid var(--ink);padding:.4rem .6rem .4rem 0;}
table.log td{padding:.5rem .6rem .5rem 0;border-bottom:1px solid var(--line);vertical-align:top;}

.stTabs [data-baseweb="tab-list"]{gap:1.6rem;border-bottom:1px solid var(--line);}
.stTabs [data-baseweb="tab"]{padding:.5rem 0;height:auto;}
.stTabs [data-baseweb="tab"] p{font-family:var(--sans);font-size:1rem;font-weight:500;color:var(--slate);}
.stTabs [aria-selected="true"] p{color:var(--ink);font-weight:600;}
.stTabs [data-baseweb="tab-highlight"]{background:var(--ink);height:3px;}
.stTabs [data-baseweb="tab-border"]{display:none;}
</style>
"""


def inject_css():
    st.markdown(CSS, unsafe_allow_html=True)


def h(text):
    return html.escape(str(text))


def masthead(place, fresh_text):
    return (f'<div class="masthead"><span class="mark">AgentWeather</span>'
            f'<span class="place">{h(place)}</span><span class="fresh">{h(fresh_text)}</span></div>')


def hero(verdict, sub_html):
    return f'<h1 class="verdict">{h(verdict)}</h1><p class="verdict-sub">{sub_html}</p>'


def now_panel(rows, stamp):
    body = "".join(f'<div class="row"><span class="k">{h(k)}</span><span class="v">{h(v)}</span></div>' for k, v in rows)
    return f'<div class="now"><p class="stamp">{h(stamp)}</p>{body}</div>'


def section(title, note=""):
    n = f'<p class="sect-note">{h(note)}</p>' if note else ""
    return f'<h2 class="sect">{h(title)}</h2>{n}'


def day_strip(times, rows, daylight):
    """times: list of datetimes; rows: [(label, [levels], [tooltips])]; daylight: [bool]."""
    out = ['<div class="strip-wrap"><div class="strip">', '<div></div>']
    for t in times:
        out.append(f'<div class="tick">{t.hour if t.hour % 3 == 0 else ""}</div>')
    for label, levels, tips in rows:
        out.append(f'<div class="lab">{h(label)}</div>')
        for lv, tip in zip(levels, tips):
            out.append(f'<div class="cell lv{lv}" title="{h(tip)}"></div>')
    out.append('<div class="lab">Daylight</div>')
    for d in daylight:
        out.append(f'<div class="cell {"day" if d else "night"}"></div>')
    out.append('</div></div>')
    out.append('<div class="legend">'
               '<span><i style="background:var(--lv0)"></i>Clear</span>'
               '<span><i style="background:var(--lv1)"></i>Watch: worth knowing, not an alert</span>'
               '<span><i style="background:var(--lv2)"></i>Caution: the agents send an alert</span>'
               '<span><i class="lv3" style="background:var(--lv3) repeating-linear-gradient(135deg,rgba(255,255,255,.38) 0 3px,transparent 3px 7px)"></i>Danger</span>'
               '<span>Hours are Pakistan time</span></div>')
    return "".join(out)


def report_block(r):
    src = ('<span class="badge">Written by the Report Agent (LLM)</span>' if r["source"] == "llm"
           else '<span class="badge warn">Template report: the LLM was not available</span>')
    return (f'<div class="report"><h3>{h(r["headline"])}</h3><div class="by">{src}{h(r["time"])}</div>'
            f'<p>{h(r["summary"])}</p><p>{h(r["expect"])}</p><p><b>What to do.</b> {h(r["advice"])}</p></div>')


def stations(items):
    cols = "".join(
        f'<div class="station"><h4>{h(n)}</h4><p class="job">{h(job)}</p><p class="meta">{llm}<br>{h(last)}</p></div>'
        for n, job, llm, last in items)
    return f'<div class="stations">{cols}</div>'


def alert_cols(alerts):
    names = {"general_public": "General public", "sensitive_groups": "Sensitive groups",
             "outdoor_workers": "Outdoor workers"}
    cols = "".join(f'<div class="alertcol"><h4>{names[k]}</h4><p>{h(v)}</p></div>' for k, v in alerts.items())
    return f'<div class="alertcols">{cols}</div>'


def timeline(items):
    li = "".join(f'<li><span class="when">{h(w)}</span><span class="what">{h(a)}</span><span>{h(b)}</span></li>'
                 for w, a, b in items)
    return f'<ul class="tl">{li}</ul>'


def log_table(headers, rows):
    th = "".join(f"<th>{h(x)}</th>" for x in headers)
    trs = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<table class="log"><tr>{th}</tr>{trs}</table>'


def band_legend(bands, colors):
    """Key under the air quality bar: a colour chip, the band name, its share of hours."""
    items = "".join(
        f'<span><i style="background:{c}"></i><b>{h(r["band"])}</b>&nbsp;{r["share_pct"]:.1f} % ({int(r["hours"]):,} h)</span>'
        for (_, r), c in zip(bands.iterrows(), colors))
    return f'<div class="legend">{items}</div>'
