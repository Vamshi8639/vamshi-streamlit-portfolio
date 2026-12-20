"""Vamshi Krishna — free Streamlit portfolio + private story publishing studio.

Run locally: streamlit run app.py
Deploy: Streamlit Community Cloud. Add secrets for admin + GitHub persistence.
"""

from __future__ import annotations

from datetime import datetime, timezone
from html import escape
import hmac
import base64
import json
import os
import re
import uuid
from urllib.parse import quote

import streamlit as st

from profile import (
    NAME, SHORT_NAME, LOCATION, EMAIL, LINKEDIN, GITHUB, PROJECTS,
    EXPERIENCE, CERTIFICATIONS, CONCEPTS, IDEAS, STORY_CATEGORIES,
)
from storage import StorageError, make_store
from project_store import ProjectStore
from project_admin import manage_projects
from uploads import extract_story, make_cover_data, cover_bytes, UploadError, MAX_TEXT_CHARS

st.set_page_config(
    page_title="Vamshi Krishna | Ideas. Insights. Stories.",
    page_icon="🪶", layout="wide", initial_sidebar_state="collapsed",
)

CSS = r"""
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@400;500;600;700;800&family=Playfair+Display:wght@500;600;700&display=swap');
:root{ --paper:#F8F7F3;--ink:#242D33;--muted:#627078;--coral:#B4664D;--sage:#D9E3DB;--cream:#F0EBE3;--line:#DDDCD6;}
html, body, [class*="css"], [data-testid="stAppViewContainer"] {font-family:'DM Sans',sans-serif !important}
[data-testid="stAppViewContainer"] {background:var(--paper);}
[data-testid="stHeader"] {background:rgba(248,247,243,.94);}
.block-container{padding-top:1.8rem;padding-bottom:5rem;max-width:1180px;}
[data-testid="stHorizontalBlock"] {gap:1.3rem;}
h1,h2,h3{font-family:'Manrope',sans-serif;letter-spacing:-.035em;color:var(--ink);}
h1{font-weight:800;}p,li{color:#424c50;line-height:1.73}
hr{border-color:var(--line);margin:2rem 0;}
a{color:var(--coral);}
a:hover{color:#8A4332;}
[data-testid="stToolbar"]{visibility:visible;}
[data-testid="stPageLink"] a:hover{color:var(--coral);}
[data-testid="stNavigation"]{background:transparent;}
[data-testid="stButton"] button{border-radius:12px!important;font-weight:700!important;border:1px solid #c9cdc6;padding:.55rem 1.1rem;letter-spacing:.005em;transition:all .18s ease;}
[data-testid="stButton"] button:hover{border-color:var(--coral);color:var(--coral);transform:translateY(-1px)}
[data-testid="stBaseButton-primary"]{background:var(--ink)!important;color:white!important;border-color:var(--ink)!important;}
[data-testid="stBaseButton-primary"]:hover{background:#364750!important;color:white!important;}
[data-testid="stForm"],[data-testid="stVerticalBlockBorderWrapper"]{border-radius:18px!important;}
[data-testid="stTextInput"] input,[data-testid="stTextArea"] textarea{border-radius:11px;}
.hero{padding:66px 0 36px;}
.eyebrow{font-size:.73rem;letter-spacing:.19em;text-transform:uppercase;color:var(--coral);font-weight:800;margin:0 0 16px;}
.hero h1{font-family:'Playfair Display',serif;font-size:clamp(3.5rem,6.5vw,6.4rem);letter-spacing:-.055em;line-height:1.08;margin:0 0 22px;font-weight:600;}
.hero h1 em{font-style:normal;color:var(--coral)}
.hero p{font-size:1.13rem;max-width:650px;color:#54616A;line-height:1.85;margin:0 0 18px}
.hero-art{min-height:415px;position:relative;border-radius:27px;background:linear-gradient(143deg,#20313B,#354b53 60%,#56716c);padding:28px;display:flex;flex-direction:column;justify-content:space-between;overflow:hidden;box-shadow:0 24px 55px rgba(29,44,45,.12)}
.hero-art::before{content:'';position:absolute;width:290px;height:290px;border:1px solid rgba(255,255,255,.15);border-radius:50%;left:25%;top:11%}
.hero-art::after{content:'';position:absolute;width:225px;height:225px;border:1px solid rgba(255,255,255,.15);border-radius:50%;left:40%;top:23%}
.art-top{color:#d2dfdb;letter-spacing:.16em;font-size:.7rem;font-weight:800;position:relative;z-index:1}
.art-type{font-family:'Playfair Display',serif;font-size:clamp(4.5rem,7vw,7rem);color:#f1e8db;letter-spacing:-.1em;line-height:.94;position:relative;z-index:1}
.art-type span{color:#d79a79}
.art-bottom{color:#d6ded7;font-size:.85rem;position:relative;z-index:1}
.kicker{font-size:.76rem;letter-spacing:.13em;color:var(--coral);font-weight:800;margin-top:2rem;text-transform:uppercase;}
.section-title{font-family:'Playfair Display',serif;font-size:clamp(2.2rem,4vw,3.3rem);line-height:1.17;color:var(--ink);letter-spacing:-.036em;margin:.5rem 0 1rem;font-weight:600;}
.section-sub{font-size:1rem;max-width:790px;color:#647076;line-height:1.8;margin-bottom:2rem;}
.chips{display:flex;gap:.55rem;flex-wrap:wrap;margin:20px 0 22px;}
.chip{background:#ecebe5;color:#536167;border:1px solid #deded7;display:inline-flex;padding:7px 12px;border-radius:999px;font-size:.77rem;font-weight:700;}
.cardx{background:#fff;border:1px solid #e1e2dc;border-radius:20px;padding:24px;min-height:204px;margin-bottom:7px;box-shadow:0 4px 20px rgba(30,35,31,.024)}
.cardx h3{margin:12px 0 8px;font-size:1.32rem;font-weight:800;line-height:1.28;}
.cardx p{margin:0;color:#637078;font-size:.95rem;line-height:1.67;}
.cardx .micro{font-size:.7rem;text-transform:uppercase;letter-spacing:.14em;color:var(--coral);font-weight:800}
.cardx.large{min-height:238px}
.dark-card{background:#263640;color:#fff;border-radius:20px;padding:27px;margin-bottom:10px;}
.dark-card h3,.dark-card p{color:#fff}.dark-card p{color:#CAD4D5}.dark-card .micro{color:#D99E80}
.quote{font-family:'Playfair Display',serif;font-size:clamp(1.5rem,3vw,2.4rem);line-height:1.4;color:var(--ink);max-width:950px;padding:30px 0;}
.timeline{border-left:2px solid #dadbd4;padding:1px 0 3px 28px;margin-left:8px}
.timeline-item{position:relative;margin:0 0 30px;}
.timeline-item:before{content:'';width:12px;height:12px;display:block;border-radius:50%;background:var(--coral);border:3px solid var(--paper);position:absolute;left:-36px;top:9px;}
.timeline-item .date{font-size:.73rem;letter-spacing:.11em;color:#ab664f;text-transform:uppercase;font-weight:800;}
.timeline-item h3{margin:6px 0 4px;font-size:1.12rem;}.timeline-item p{margin:3px 0;color:#657177;}
.banner{background:#e6e9e1;border:1px solid #d7dbd1;border-radius:18px;padding:22px 26px;color:#334641;}
.banner strong{font-weight:800;}.banner p{margin:5px 0 0;color:#4b6159;}
.reader-heading{font-family:'Playfair Display',serif;font-size:clamp(2.8rem,5.5vw,4.7rem);line-height:1.08;letter-spacing:-.05em;margin:15px 0;}
.reader-summary{font-size:1.14rem;color:#667178;line-height:1.85;max-width:740px;}
.reader-body{max-width:800px;}
.story-manuscript{white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.9;color:#27343A;font-family:'DM Sans',sans-serif;font-size:1.04rem;tab-size:4;}
.story-tile-link{display:block;text-decoration:none!important;color:inherit!important;background:#fff;border:1px solid #e1e2dc;border-radius:20px;overflow:hidden;margin:0 0 17px;box-shadow:0 7px 25px rgba(30,35,31,.035);transition:transform .18s ease,box-shadow .18s ease;}
.story-tile-link:hover{transform:translateY(-4px);box-shadow:0 15px 35px rgba(30,35,31,.11);border-color:#C69C86;}
.story-cover{height:320px;width:100%;object-fit:contain;display:block;background:#293a41;}
.story-cover-fallback{height:320px;background:radial-gradient(circle at 84% 17%,#dca587 0%,transparent 32%),linear-gradient(130deg,#213640,#52615e);color:#fff;display:flex;flex-direction:column;justify-content:space-between;padding:22px;}
.story-cover-fallback .cover-symbol{font-family:'Playfair Display',serif;font-size:6rem;line-height:1;opacity:.75;align-self:center;padding-top:10px;}
.story-cover-fallback .cover-title{font-family:'Playfair Display',serif;font-size:1.7rem;line-height:1.24;max-width:95%;}
.story-info{padding:22px 23px 24px;}
.story-info .micro{font-size:.72rem;text-transform:uppercase;color:var(--coral);font-weight:800;letter-spacing:.12em;}
.story-info h3{font-family:'Manrope',sans-serif;color:var(--ink);font-size:1.23rem;line-height:1.4;margin:10px 0 8px;font-weight:800;}
.story-info p{font-size:.92rem;color:#5b6b71;line-height:1.6;margin:0 0 14px;}
.story-read-cta{font-weight:800;font-size:.9rem;color:var(--coral);}
.reader-cover-empty{border-radius:18px;min-height:230px;display:flex;align-items:center;justify-content:center;background:linear-gradient(120deg,#283944,#587068);margin:22px 0;color:#f0e9e1;font-family:'Playfair Display',serif;font-size:clamp(2.5rem,5vw,4.6rem);}
.story-tile-link:focus-visible{outline:3px solid var(--coral);outline-offset:3px;}
.foot{border-top:1px solid #dddcd5;padding:32px 0 5px;margin-top:72px;font-size:.82rem;color:#798085;display:flex;justify-content:space-between;gap:20px;flex-wrap:wrap;}
.spacer{height:25px}
@media(max-width:760px){.hero{padding-top:26px}.hero-art{min-height:265px}.block-container{padding-left:1.1rem;padding-right:1.1rem}.cardx{padding:21px;min-height:auto}.hero h1{font-size:3.5rem}}
"""
st.markdown(f"<style>{CSS}</style>", unsafe_allow_html=True)


def safe(value: object) -> str:
    return escape(str(value), quote=True)


def pill_row(words: list[str]) -> None:
    st.markdown('<div class="chips">' + ''.join(f'<span class="chip">{safe(w)}</span>' for w in words) + '</div>', unsafe_allow_html=True)


def heading(kicker: str, title: str, subtitle: str = "") -> None:
    st.markdown(f'<div class="kicker">{safe(kicker)}</div><div class="section-title">{safe(title)}</div>'
                + (f'<p class="section-sub">{safe(subtitle)}</p>' if subtitle else ''), unsafe_allow_html=True)


def card(tag: str, title: str, summary: str, large: bool = False) -> None:
    cls = "cardx large" if large else "cardx"
    st.markdown(f'<div class="{cls}"><div class="micro">{safe(tag)}</div><h3>{safe(title)}</h3><p>{safe(summary)}</p></div>', unsafe_allow_html=True)


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def secret(name: str) -> str:
    try:
        return str(st.secrets.get(name, os.environ.get(name.upper(), "")) or "").strip()
    except (FileNotFoundError, KeyError):
        return str(os.environ.get(name.upper(), "")).strip()


def storage():
    return make_store(st.secrets)


@st.cache_data(ttl=90, show_spinner=False)
def all_stories() -> list[dict]:
    try:
        return storage().list_stories()
    except StorageError as exc:
        st.error(f"Story library couldn't load: {exc}")
        return []


def public_stories() -> list[dict]:
    return [s for s in all_stories() if str(s.get("status", "")).strip().lower() == "published"]

@st.cache_data(ttl=60, show_spinner=False)
def all_projects() -> list[dict]:
    try:
        return ProjectStore(st.secrets).list_projects()
    except StorageError as exc:
        st.error(f"Project storage couldn't load: {exc}")
        return []


def public_projects() -> list[dict]:
    return [p for p in all_projects() if str(p.get("status", "")).strip().lower() == "published"]


def project_link(value: str) -> str:
    v = str(value or "").strip()
    return v if v.startswith(("https://", "http://")) and not any(c.isspace() for c in v) and len(v) <= 2048 else ""



def is_reflection(story: dict) -> bool:
    return story.get("category") in ("Thoughts & Ideas", "Personal Essay", "Article")


def render_story_body(body: str) -> str:
    """Show the author's original text, including literal spaces and line breaks."""
    return f'<div class="story-manuscript" dir="auto">{safe(body)}</div>'


def view_story(story: dict) -> None:
    st.markdown('<div class="kicker">THE WRITING ROOM / FULL STORY</div>', unsafe_allow_html=True)
    if st.button("← Back to all stories", key="back_to_library"):
        st.session_state.pop("reader_id", None)
        if "read" in st.query_params:
            del st.query_params["read"]
        st.rerun()
    st.markdown(f'<div class="kicker">{safe(story.get("category", "Story"))} · {safe(story.get("published_at", "")[:10])}</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="reader-heading">{safe(story.get("title", "Untitled"))}</div>', unsafe_allow_html=True)
    if story.get("summary"):
        st.markdown(f'<div class="reader-summary">{safe(story["summary"])}</div>', unsafe_allow_html=True)
    st.write("Written by **Vamshi Krishna**")
    photo = cover_bytes(story)
    if photo:
        col_left, col_poster, col_right = st.columns([1.05, 1, 1.05])
        with col_poster:
            st.image(photo, use_container_width=True)
    else:
        st.markdown('<div class="reader-cover-empty">✦ &nbsp; Original Writing &nbsp; ✦</div>', unsafe_allow_html=True)
    st.divider()
    left, center, right = st.columns([1, 6, 1])
    with center:
        body = story.get("body", "")
        if body and body.strip():
            st.markdown(render_story_body(body), unsafe_allow_html=True)
        else:
            st.info("This story doesn't have any text yet.")
        st.divider()
        st.caption("Original writing by Vamshi Krishna. All rights reserved.")
        st.download_button("Download story as text", body,
                           file_name=f"{re.sub(r'[^a-z0-9]+', '-', story.get('title', 'story').lower()).strip('-') or 'story'}.txt",
                           mime="text/plain")
    st.caption("To share this story, copy the full address from your browser, including ?read=.")


def story_card(story: dict, idx: int, prefix: str = "stories") -> None:
    """Accessible poster + native Streamlit button for reliable story navigation."""
    story_id = str(story.get("id", ""))
    if not re.fullmatch(r"[A-Za-z0-9_-]{3,90}", story_id):
        return
    photo = cover_bytes(story)
    if photo:
        st.image(photo, use_container_width=True)
    else:
        card("ORIGINAL WRITING", story.get("title", "Untitled"), "Poster coming soon", large=False)
    st.markdown(
        f'<div class="story-info"><div class="micro">{safe(story.get("category", "Story"))}'
        f' · {safe(str(story.get("published_at", ""))[:10])}</div>'
        f'<h3>{safe(story.get("title", "Untitled"))}</h3>'
        f'<p>{safe(str(story.get("summary", ""))[:210])}</p></div>',
        unsafe_allow_html=True,
    )
    if st.button("📖 Read full story →", key=f"{prefix}_read_{story_id}", use_container_width=True):
        st.session_state["reader_id"] = story_id
        st.query_params["read"] = story_id
        st.switch_page(STORIES_PAGE)



def home() -> None:
    left, right = st.columns([1.28, 1], gap="large", vertical_alignment="center")
    with left:
        st.markdown('''<div class="hero"><div class="eyebrow">HELLO, I'M VAMSHI KRISHNA · WELCOME TO MY SPACE</div>
        <h1>Ideas. Insights.<br><em>Stories.</em></h1>
        <p>I'm a final-year CSE (Artificial Intelligence) student with an interest in business analysis, meaningful communication and imaginative storytelling.</p>
        <p>Here you'll find the work I'm learning from, the ideas I'm exploring and the stories I'm building — all in one place.</p></div>''', unsafe_allow_html=True)
        pill_row(["Business Analytics", "Creative Writing", "Storytelling", "Curious by nature"])
        a, b = st.columns(2)
        with a:
            if st.button("Explore my work →", type="primary", use_container_width=True):
                st.switch_page(PROJECTS_PAGE)
        with b:
            if st.button("Read my stories ↗", use_container_width=True):
                st.switch_page(STORIES_PAGE)
    with right:
        st.markdown('''<div class="hero-art"><div class="art-top">A PERSONAL PORTFOLIO / 2026—27</div>
        <div class="art-type">VK<span>.</span></div>
        <div class="art-bottom">CREATIVE THINKING · PRACTICAL INSIGHTS<br>AND AN OPEN MIND</div></div>''', unsafe_allow_html=True)
    st.markdown('<div class="spacer"></div>', unsafe_allow_html=True)
    heading("01 / THE CROSSOVER", "Between numbers and narratives", "I enjoy turning complex information into something clear — and turning everyday experiences into something worth reading.")
    cols = st.columns(3, gap="medium")
    with cols[0]:
        card("THE ANALYST", "Understand the pattern", "Exploring Excel, SQL and Power BI to ask better questions and communicate useful insights.")
    with cols[1]:
        card("THE WRITER", "Find the human story", "Building story ideas, scripts, essays and reflections about youth, choices, feelings and possibility.")
    with cols[2]:
        card("THE EXPLORER", "Stay curious", "Learning through people, conversations, new places and the unexpected questions that follow.")
    st.markdown('<div class="spacer"></div>', unsafe_allow_html=True)
    heading("02 / FEATURED WORK", "Projects worth exploring")
    featured = public_projects()[:2]
    if featured:
        cols = st.columns(2)
        for i, project in enumerate(featured):
            with cols[i]:
                photo = cover_bytes(project)
                if photo:
                    st.image(photo, use_container_width=True)
                card(project.get("tag", "PROJECT"), project.get("title", "Untitled project"), project.get("description", ""), large=True)
    else:
        st.info("My published projects will appear here.")
    if st.button("View all projects →", key="all_projects"):
        st.switch_page(PROJECTS_PAGE)
    heading("03 / THE WRITING ROOM", "A place for original words")
    latest = public_stories()[:2]
    if latest:
        cols = st.columns(2)
        for i, item in enumerate(latest):
            with cols[i % 2]:
                story_card(item, i, prefix="home")
    else:
        st.markdown('<div class="banner"><strong>The writing room is open.</strong><p>Finished stories will appear here as soon as they are published from my Writer’s Studio. In the meantime, visit the concept notebook.</p></div>', unsafe_allow_html=True)
        if st.button("Browse story concepts →"):
            st.switch_page(STORIES_PAGE)


def about() -> None:
    heading("ABOUT / THE PERSON BEHIND THE WORK", "A little more about me", "My story isn't only about the degree I'm studying or the role I may work in. It's also about curiosity, ideas and wanting to keep learning.")
    l, r = st.columns([1.25, 1], gap="large")
    with l:
        st.markdown("### Hello, I'm Vamshi.")
        st.write("I’m from Andhra Pradesh, India, and I'm completing my B.Tech in Computer Science and Engineering, specializing in Artificial Intelligence. My interests sit across two different but connected worlds: understanding information and understanding people.")
        st.write("I enjoy practical business analysis, developing story ideas, writing, exploring new places and having thoughtful conversations. I'm curious about how a useful insight can change a decision — and how a well-told story can change how someone feels.")
        st.write("This portfolio is a growing record of my work and thinking. It includes completed academic projects, professional learning experiences and creative concepts that I plan to develop into original work.")
        st.markdown('<div class="quote">“I’m not looking for a single label. I’m building a life with space for both clarity and creativity.”</div>', unsafe_allow_html=True)
    with r:
        card("AT A GLANCE", "Andhra Pradesh, India", "Based in India · interested in analytics, content writing, storytelling and business-focused roles.")
        card("EDUCATION", "B.Tech CSE (Artificial Intelligence)", "Annamacharya Institute of Technology and Sciences, Rajampet · Expected May 2027 · CGPA: 7.3 / 10.")
        card("LANGUAGES", "English · Telugu · Hindi · Kannada", "Comfortable communicating across languages; the professional writing on this website is in English.")
    heading("WHAT I'M BUILDING TOWARD", "Career interests")
    pill_row(["Business Analyst", "Data / BI Analyst", "Reporting Analyst", "Content Writer", "Creative Storyteller", "Script Concepts"])


def career() -> None:
    heading("CAREER / EXPERIENCE & LEARNING", "The journey so far", "Real experiences, practical skills and continued learning — without inflated job titles or invented results.")
    l, r = st.columns([1.15, .85], gap="large")
    with l:
        st.markdown("### Professional experience")
        st.markdown('<div class="timeline">' + ''.join(
            f'<div class="timeline-item"><span class="date">{safe(x["date"])}</span>'
            f'<h3>{safe(x["role"])}</h3><strong>{safe(x["org"])}</strong><p>{safe(x["detail"])}</p></div>'
            for x in EXPERIENCE) + '</div>', unsafe_allow_html=True)
    with r:
        st.markdown("### Academic background")
        card("EXPECTED GRADUATION · MAY 2027", "B.Tech — CSE (AI)", "Annamacharya Institute of Technology and Sciences, Rajampet · JNTU Anantapur · CGPA: 7.3 / 10")
        st.markdown("### Certifications and simulations")
        for cert in CERTIFICATIONS:
            st.markdown(f"- {cert}")
    heading("SKILLS / MY TOOLKIT", "What I work with")
    a, b, c = st.columns(3)
    with a: card("DATA & REPORTING", "Insight tools", "Excel · SQL · Power BI · Dashboards · KPI Reporting · Data Interpretation")
    with b: card("COMMUNICATION", "Business thinking", "Requirements understanding · Reporting · Documentation · Problem framing · Presentation")
    with c: card("CREATIVE WORK", "Writing & ideation", "Creative writing · Storytelling · Story concepts · Script ideation · Content writing")
    st.info("Professional focus: business analysis, data/BI reporting and entry-level content/creative writing roles. Some other experiences are learning internships, not claims of specialized production expertise.")


def projects() -> None:
    heading("WORK / SELECTED PROJECTS", "My project portfolio", "My published academic, personal and professional projects.")
    items = public_projects()
    if not items:
        st.markdown('<div class="banner"><strong>Projects coming soon.</strong><p>New projects will appear here after I publish them.</p></div>', unsafe_allow_html=True)
        return
    for i, p in enumerate(items):
        if i:
            st.divider()
        st.markdown('<div class="spacer"></div>', unsafe_allow_html=True)
        left, right = st.columns([.85, 1.15], gap="large")
        with left:
            photo = cover_bytes(p)
            if photo:
                st.image(photo, use_container_width=True)
            st.markdown(f'<div class="eyebrow">PROJECT {i+1:02d} / {safe(p.get("tag", "PROJECT"))}</div>', unsafe_allow_html=True)
            st.markdown(f'<div class="section-title" style="font-size:2.25rem">{safe(p.get("title", "Untitled project"))}</div>', unsafe_allow_html=True)
            st.write(p.get("description", ""))
            pill_row([word for word in p.get("stack", []) if isinstance(word, str)])
            if project_link(p.get("repository_url", "")):
                st.link_button("View GitHub project ↗", project_link(p["repository_url"]))
            if project_link(p.get("demo_url", "")):
                st.link_button("Open demo ↗", project_link(p["demo_url"]))
        with right:
            with st.container(border=True):
                for label, field in (("The problem", "problem"), ("My approach", "process"), ("Results & learning", "outcome")):
                    if p.get(field):
                        st.markdown(f"**{label}**")
                        st.write(p[field])


def stories() -> None:
    stories_all = public_stories()
    chosen = st.query_params.get("read") or st.session_state.get("reader_id")
    selected = next((s for s in stories_all if s.get("id") == chosen), None)
    if selected:
        if st.query_params.get("read") != selected["id"]:
            st.query_params["read"] = selected["id"]
        view_story(selected)
        return
    heading("THE WRITING ROOM", "Stories, scripts & essays", "Explore my published stories, complete with original posters and full manuscripts.")
    library = stories_all
    if library:
        a, b = st.columns([2, 1])
        with a: search = st.text_input("Search the library", placeholder="A title, a feeling, a theme...")
        with b: category = st.selectbox("Category", ["All types"] + STORY_CATEGORIES)
        library = [s for s in library if (category == "All types" or s.get("category") == category)
                   and search.lower() in (s.get("title", "")+" "+s.get("summary", "")+" "+s.get("body", "")[:1500]).lower()]
        if library:
            for start in range(0, len(library), 2):
                cols = st.columns(2)
                for j, s in enumerate(library[start:start+2]):
                    with cols[j]: story_card(s, start+j)
        else: st.info("No published stories match this search yet.")
    else:
        st.markdown('<div class="banner"><strong>No published stories are available from this website’s current storage.</strong><p>Open Writer’s Studio to check whether your story is Published and whether cloud storage is connected.</p></div>', unsafe_allow_html=True)
        try:
            if storage().mode == "local":
                st.warning("Your website is using temporary Local storage mode. On Streamlit Cloud, stories saved here can disappear after restarts. Set up github_repo and github_token in Streamlit Secrets to enable permanent storage. If you already have a backup, restore it from Writer’s Studio after connecting.")
            else:
                st.info("Cloud storage is configured. In Writer’s Studio → Manage & delete, confirm your story exists and is set to Published. Then refresh Stories.")
        except StorageError as exc:
            st.error(f"Story storage configuration needs attention: {exc}")

def thoughts() -> None:
    heading("PERSONAL JOURNAL / NOTES TO SELF", "Thoughts & ideas", "Not every idea needs to be a finished story. This is my evolving notebook of questions, reflections and observations.")
    published = [s for s in public_stories() if is_reflection(s)]
    if published:
        for start in range(0, len(published), 2):
            cols = st.columns(2)
            for j, item in enumerate(published[start:start+2]):
                with cols[j]: story_card(item, start+j, prefix="thought")
    else:
        st.info("Longer essays and reflections will appear here once published.")
    heading("QUESTIONS WORTH EXPLORING", "From my idea notebook")
    cols = st.columns(3)
    for i, item in enumerate(IDEAS):
        with cols[i]: card(item["category"], item["title"], item["detail"])
    st.markdown("<div class=\"quote\">“Curiosity doesn't have to choose between a spreadsheet, a story and a new road.”</div>", unsafe_allow_html=True)


def contact() -> None:
    heading("CONTACT / LET'S CONNECT", "Open to conversations", "Interested in analytics, business-focused roles, creative writing collaborations or simply exchanging ideas? Feel free to reach out.")
    l, r = st.columns([1, 1], gap="large")
    with l:
        st.markdown("### Say hello")
        st.write("I am exploring early-career opportunities where communication, structured thinking, analytical curiosity and storytelling can add value.")
        st.link_button("Email me ↗", f"mailto:{EMAIL}", use_container_width=True)
        st.link_button("Connect on LinkedIn ↗", LINKEDIN, use_container_width=True)
        st.link_button("See my GitHub ↗", GITHUB, use_container_width=True)
    with r:
        card("LOCATION", LOCATION, "Available to discuss suitable entry-level opportunities and collaborations.")
        card("FOCUS", "Analysis × Creativity", "Business analysis, reporting and data interpretation — alongside writing, content ideas and storytelling.")
        st.caption("For privacy, my public portfolio does not display my phone number. Resumes can be shared directly when requested.")


def project_manager() -> None:
    heading("PRIVATE AREA / PROJECT MANAGER", "Manage my projects", "Add project screenshots, descriptions, tools and links. Publish only when your project is ready.")
    password = secret("admin_password")
    if not password or password == "REPLACE_WITH_A_LONG_PRIVATE_PASSWORD":
        st.error("Admin access is disabled. Set admin_password in Streamlit Cloud → App settings → Secrets.")
        return
    if not st.session_state.get("owner_authenticated", False):
        with st.form("project_manager_login"):
            entered_password = st.text_input("Private admin password", type="password")
            login = st.form_submit_button("Unlock Project Manager", type="primary")
        if login:
            if hmac.compare_digest(entered_password, password):
                st.session_state["owner_authenticated"] = True
                st.rerun()
            else:
                st.error("Incorrect password.")
        return
    if st.button("← Back to Writer's Studio", key="back_to_studio_projects"):
        st.switch_page(STUDIO_PAGE)
    manage_projects(all_projects.clear)


def studio() -> None:
    heading("PRIVATE AREA / WRITER'S STUDIO", "Your creative dashboard", "Only the site owner can sign in to create, upload and manage original work. Visitors can read only your published posts.")
    password = secret("admin_password")
    if not password or password == "REPLACE_WITH_A_LONG_PRIVATE_PASSWORD":
        st.error("Admin access is disabled until you configure a private admin_password in Streamlit secrets.")
        st.code('admin_password = "YOUR_UNIQUE_LONG_PASSWORD"', language="toml")
        st.caption("For Streamlit Cloud: Manage app → Settings → Secrets. Never put your real password in GitHub source code.")
        return
    if not st.session_state.get("owner_authenticated", False):
        left, right = st.columns([1.1, 1], gap="large")
        with left:
            with st.form("login_form"):
                st.markdown("### Owner sign in")
                attempt = st.text_input("Private password", type="password")
                submitted = st.form_submit_button("Enter Writer's Studio", type="primary", use_container_width=True)
            if submitted:
                if hmac.compare_digest(attempt, password):
                    st.session_state["owner_authenticated"] = True
                    st.rerun()
                else:
                    st.error("Incorrect password.")
        with right:
            card("YOUR PRIVATE SPACE", "Create, edit and publish", "Upload documents, write directly, add cover art, save drafts, publish only when ready and back up your entire library.", large=True)
        return

    a, b = st.columns([3, 1], vertical_alignment="center")
    with a: st.success("Signed in as portfolio owner")
    with b:
        if st.button("Sign out", use_container_width=True):
            st.session_state.pop("owner_authenticated", None)
            st.rerun()
    if st.button("🧰 Open Project Manager — Add or edit projects", key="go_to_project_manager", type="primary", use_container_width=True):
        st.switch_page(PROJECT_MANAGER_PAGE)
    st.caption("Project Manager also appears in the top website navigation. Both use your existing admin password.")
    try:
        store = storage()
        records = store.list_stories()
    except StorageError as exc:
        st.error(str(exc))
        return
    if store.mode == "local":
        st.warning("Local storage mode: your stories are saved on this computer, but they are NOT durable on Streamlit Community Cloud. Connect a PRIVATE GitHub story repo before publishing real work online.")
    else:
        st.markdown('<div class="banner"><strong>Cloud storage connected.</strong><p>Your stories are saved to your configured private GitHub repository. Only items marked Published appear on the public website.</p></div>', unsafe_allow_html=True)
    st.caption(f"{len(records)} saved entries · {sum(s.get('status') == 'Published' for s in records)} published · {sum(s.get('status') != 'Published' for s in records)} drafts")

    editor_tab, bulk_tab, manage_tab, backup_tab, projects_tab = st.tabs(["✍️ Write or upload", "📚 Bulk upload", "🗂️ Manage & delete", "💾 Backup & restore", "🧰 Manage Projects"])
    with editor_tab:
        st.markdown("### Add a new piece or edit an existing one")
        options = ["__new__"] + [s["id"] for s in records]
        label_map = {s["id"]: f"{s.get('title','Untitled')} · {s.get('status','Draft')}" for s in records}
        chosen_id = st.selectbox("Choose writing", options, format_func=lambda x: "＋ Create new writing" if x == "__new__" else label_map.get(x, x))
        existing = next((s for s in records if s["id"] == chosen_id), None)
        with st.form("writing_form", clear_on_submit=False):
            title = st.text_input("Title *", value=existing.get("title", "") if existing else "", max_chars=160,
                                  placeholder="A title that makes people want to read")
            a, b = st.columns(2)
            with a:
                old_cat = existing.get("category") if existing else None
                category = st.selectbox("Type of writing", STORY_CATEGORIES,
                                        index=STORY_CATEGORIES.index(old_cat) if old_cat in STORY_CATEGORIES else 0)
            with b:
                status = st.selectbox("Visibility", ["Draft", "Published"],
                                      index=1 if existing and existing.get("status") == "Published" else 0,
                                      help="Drafts stay private. Published entries appear to all visitors.")
            summary = st.text_area("Short introduction", value=existing.get("summary", "") if existing else "",
                                   height=100, max_chars=500, placeholder="Two sentences about this story...")
            body = st.text_area("Write or paste your complete work", value=existing.get("body", "") if existing else "",
                                height=310, placeholder="Once upon a time... or begin with a personal thought...")
            manuscript = st.file_uploader("Or upload a manuscript (TXT, MD, DOCX or text-based PDF)",
                                          type=["txt", "md", "docx", "pdf"], key=f"file_{chosen_id}",
                                          help="Text from the file will be extracted into your story. Maximum 8 MB.")
            use_file = st.checkbox("Use uploaded manuscript instead of the text editor", value=False,
                                   help="Tick this when replacing an existing story's text with an uploaded document.")
            cover = st.file_uploader("Optional cover artwork (JPG, PNG, WebP)", type=["jpg", "jpeg", "png", "webp"],
                                     key=f"cover_{chosen_id}")
            remove_cover = st.checkbox("Remove the current cover image", value=False) if existing and existing.get("cover_base64") else False
            publish = st.form_submit_button("Save writing →", type="primary", use_container_width=True)
        if publish:
            try:
                title = title.strip()
                if len(title) < 2:
                    raise UploadError("Please enter a title of at least two characters.")
                final_body = body
                if manuscript is not None and (use_file or not final_body.strip()):
                    final_body = extract_story(manuscript.name, manuscript.getvalue())
                if not final_body.strip():
                    raise UploadError("Please write your content or upload a readable manuscript.")
                if len(final_body) > MAX_TEXT_CHARS:
                    raise UploadError("Writing is too long (maximum 450,000 characters).")
                cover_b64 = "" if remove_cover else (existing.get("cover_base64", "") if existing else "")
                if cover is not None:
                    cover_b64 = make_cover_data(cover.name, cover.getvalue())
                current_time = now_utc()
                item = {
                    "id": existing["id"] if existing else uuid.uuid4().hex,
                    "title": title,
                    "category": category,
                    "status": status,
                    "summary": summary.strip() or re.sub(r"\s+", " ", final_body[:210]).strip(),
                    "body": final_body,
                    "cover_base64": cover_b64,
                    "created_at": existing.get("created_at", current_time) if existing else current_time,
                    "updated_at": current_time,
                    "published_at": (existing.get("published_at") if existing and existing.get("published_at") else current_time)
                    if status == "Published" else "",
                }
                store.save(item)
                all_stories.clear()
                st.success(f"Saved '{title}' as {status.lower()}. {'It is visible to visitors.' if status == 'Published' else 'Only you can see this draft.'}")
                st.info("Your new content is saved. If you want to edit it again, choose it from the selector above (or refresh the page).")
            except (UploadError, StorageError) as exc:
                st.error(str(exc))

    with bulk_tab:
        st.markdown("### Upload several stories at once")
        st.write("Select multiple manuscripts from your computer. Each file becomes a separate entry. You can edit titles, summaries and cover images later.")
        with st.form("bulk_form"):
            manuscript_files = st.file_uploader(
                "Choose your story files", type=["txt", "md", "docx", "pdf"],
                accept_multiple_files=True, key="bulk_manuscripts",
                help="Choose multiple TXT, Markdown, Word or text-based PDF manuscripts (up to 8 MB per file).",
            )
            bulk_category = st.selectbox("Category for all uploaded stories", STORY_CATEGORIES, key="bulk_category")
            bulk_status = st.selectbox("Visibility for all uploads", ["Draft", "Published"], key="bulk_status",
                                       help="Draft is recommended until you have checked every manuscript.")
            bulk_submit = st.form_submit_button("Upload the selected stories", type="primary", use_container_width=True)
        if bulk_submit:
            if not manuscript_files:
                st.error("Choose at least one manuscript file.")
            elif len(manuscript_files) > 20:
                st.error("Upload up to 20 stories at a time, then repeat for the next batch.")
            else:
                uploaded_count = 0
                errors = []
                for file in manuscript_files:
                    try:
                        text = extract_story(file.name, file.getvalue())
                        title = re.sub(r"[_-]+", " ", file.name.rsplit(".", 1)[0]).strip()[:160] or "Untitled story"
                        date = now_utc()
                        item = {
                            "id": uuid.uuid4().hex,
                            "title": title,
                            "category": bulk_category,
                            "status": bulk_status,
                            "summary": re.sub(r"\s+", " ", text[:210]).strip(),
                            "body": text,
                            "cover_base64": "",
                            "created_at": date, "updated_at": date,
                            "published_at": date if bulk_status == "Published" else "",
                        }
                        store.save(item)
                        uploaded_count += 1
                    except (UploadError, StorageError) as exc:
                        errors.append(f"{file.name}: {exc}")
                all_stories.clear()
                if uploaded_count:
                    st.success(f"Successfully uploaded {uploaded_count} stories as {bulk_status.lower()} entries.")
                for error in errors:
                    st.error(error)

    with manage_tab:
        st.markdown("### Your story collection")
        if not records:
            st.info("No entries yet. Start by writing or uploading your first story.")
        for record in records:
            with st.expander(f"{'🟢' if record.get('status') == 'Published' else '🟡'} {record.get('title', 'Untitled')} · {record.get('category', '')}"):
                st.caption(f"Status: {record.get('status','Draft')} · Updated {record.get('updated_at','')[:10]}")
                st.write(record.get("summary", ""))
                if st.button("Edit this writing", key=f"edit_{record['id']}"):
                    st.info("Select this title under the ‘Write or upload’ tab to edit it.")
                confirm = st.checkbox("I understand this deletion cannot be undone without a backup", key=f"confirm_{record['id']}")
                if st.button("Delete permanently", key=f"delete_{record['id']}", disabled=not confirm):
                    try:
                        store.delete(record["id"])
                        all_stories.clear()
                        st.success("Deleted. Save regular backups if this work matters to you.")
                        st.rerun()
                    except StorageError as exc:
                        st.error(str(exc))

    with backup_tab:
        st.markdown("### Keep a copy of your writing")
        st.write("Download a complete JSON backup with all entries, including private drafts and embedded covers. Keep this file somewhere secure.")
        payload = {"format": "vamshi-portfolio-backup", "version": 1, "exported_at": now_utc(), "stories": records}
        st.download_button("Download full library backup (.json)", json.dumps(payload, ensure_ascii=False, indent=2),
                           file_name="vamshi-writings-backup.json", mime="application/json", use_container_width=True)
        st.markdown("### Restore from a backup")
        backup = st.file_uploader("Choose a backup JSON file", type=["json"], key="restore_json")
        confirmed = st.checkbox("I understand that stories with the same ID will be overwritten", key="restore_confirm")
        if st.button("Import backup →", disabled=not (backup and confirmed), use_container_width=True):
            try:
                if len(backup.getvalue()) > 15 * 1024 * 1024:
                    raise UploadError("Backup is too large (15 MB maximum per import).")
                source = json.loads(backup.getvalue().decode("utf-8"))
                if not isinstance(source, dict) or source.get("format") != "vamshi-portfolio-backup" or not isinstance(source.get("stories"), list):
                    raise UploadError("Invalid portfolio backup format.")
                if len(source["stories"]) > 100:
                    raise UploadError("Import at most 100 entries in one backup.")
                saved_count = 0
                for item in source["stories"]:
                    if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not item.get("title") or not item.get("body"):
                        raise UploadError("Backup contains an incomplete story entry.")
                    if item.get("status") not in ("Draft", "Published") or item.get("category") not in STORY_CATEGORIES:
                        raise UploadError("Backup contains unsupported status or category fields.")
                    if len(item.get("body", "")) > MAX_TEXT_CHARS:
                        raise UploadError("Backup contains a manuscript that is too long.")
                    store.save(item)
                    saved_count += 1
                all_stories.clear()
                st.success(f"Restored {saved_count} entries. Refresh the page to see them.")
            except (ValueError, UnicodeError, StorageError, UploadError) as exc:
                st.error(str(exc))

    with projects_tab:
        manage_projects(all_projects.clear)


HOME_PAGE = st.Page(home, title="Home", icon="🏠", url_path="home", default=True)
ABOUT_PAGE = st.Page(about, title="About", icon="👋", url_path="about")
CAREER_PAGE = st.Page(career, title="Career", icon="💼", url_path="career")
PROJECTS_PAGE = st.Page(projects, title="Projects", icon="📊", url_path="projects")
STORIES_PAGE = st.Page(stories, title="Stories", icon="📖", url_path="stories")
THOUGHTS_PAGE = st.Page(thoughts, title="Ideas & Journal", icon="💡", url_path="ideas")
CONTACT_PAGE = st.Page(contact, title="Contact", icon="✉️", url_path="contact")
STUDIO_PAGE = st.Page(studio, title="Writer's Studio", icon="🔐", url_path="studio")
PROJECT_MANAGER_PAGE = st.Page(project_manager, title="Project Manager", icon="🧰", url_path="project-manager")

st.markdown(f'<p class="eyebrow" style="margin:0 0 -5px">VK<span style="color:#29373f">.</span> / PERSONAL PORTFOLIO</p>', unsafe_allow_html=True)
page = st.navigation([HOME_PAGE, ABOUT_PAGE, CAREER_PAGE, PROJECTS_PAGE, STORIES_PAGE,
                      THOUGHTS_PAGE, CONTACT_PAGE, STUDIO_PAGE, PROJECT_MANAGER_PAGE], position="top")
page.run()
st.markdown('<div class="foot"><span>© 2026 Vamshi Krishna. Ideas, insights and original writing.</span>'
            '<span>Made with curiosity · Built in Streamlit · All rights reserved.</span></div>', unsafe_allow_html=True)
