"""Genera las tarjetas SVG y el README.md del perfil.
Uso:  python generate.py          (datos reales; necesita GITHUB_TOKEN y GH_USER)
      python generate.py --demo   (datos inventados, para previsualizar)
"""
import datetime as dt, io, json, os, random, sys, urllib.parse, urllib.request
from html import escape
from pathlib import Path

W, CW = 900, 7.8          # ancho de tarjeta y de carácter (13px mono)
BG, BAR, FG, DIM, BLUE, GREEN = "#0d1117", "#161b22", "#c9d1d9", "#8b949e", "#58a6ff", "#3fb950"
FONT = "ui-monospace,SFMono-Regular,Menlo,Consolas,'DejaVu Sans Mono',monospace"

QUERY = """query($u:String!){user(login:$u){login createdAt avatarUrl(size:200)
 followers{totalCount} following{totalCount}
 repositories(first:100,ownerAffiliations:OWNER,privacy:PUBLIC,isFork:false,orderBy:{field:PUSHED_AT,direction:DESC}){
  totalCount nodes{name description stargazerCount primaryLanguage{name color}
   languages(first:10){edges{size node{name color}}}}}}}"""

def fetch(user):
    req = urllib.request.Request("https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"u": user}}).encode(),
        headers={"Authorization": "bearer " + os.environ["GITHUB_TOKEN"]})
    res = json.load(urllib.request.urlopen(req, timeout=30))
    if res.get("errors"):
        sys.exit(f"Error de la API: {res['errors']}")
    return res["data"]["user"]

def demo():
    random.seed(4)
    colors = {"Java": "#b07219", "JavaScript": "#f1e05a", "CSS": "#663399", "HTML": "#e34c26"}
    def repo(n, d, l):
        return {"name": n, "description": d, "stargazerCount": 0,
                "primaryLanguage": {"name": l, "color": colors[l]},
                "languages": {"edges": [{"size": random.randint(2000, 9000), "node": {"name": k, "color": v}}
                                        for k, v in colors.items() if k == l or random.random() < .4]}}
    today = dt.date.today()
    days = [{"date": str(today - dt.timedelta(i)), "contributionCount": random.choice([0,0,0,1,2,4,7])}
            for i in range(364, -1, -1)]
    return {"login": "tu-usuario", "createdAt": "2023-09-01T00:00:00Z", "avatarUrl": None,
            "followers": {"totalCount": 4}, "following": {"totalCount": 9},
            "repositories": {"totalCount": 4, "nodes": [
                repo("portfolio", "Mi web personal", "JavaScript"),
                repo("java-tests-lab", "Ejemplos de tests unitarios con JUnit y Mockito", "Java"),
                repo("landing", "Maquetación responsive de práctica", "CSS"),
                repo("proyecto-fin-ciclo", "Proyecto final de DAW", "HTML")]},
            "contributionsCollection": {"contributionCalendar": {
                "totalContributions": sum(d["contributionCount"] for d in days),
                "weeks": [{"contributionDays": days[i:i+7]} for i in range(0, 365, 7)]}}}

def text(x, y, s, fill=FG, size=13, extra=""):
    return f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" xml:space="preserve" {extra}>{escape(str(s))}</text>'

def spans(x, y, parts, size=13, cw=CW):
    """Una línea con varios colores y ancho fijo, para que todo quede alineado."""
    n = sum(len(t) for t, _ in parts)
    inner = "".join(f'<tspan fill="{c}">{escape(t)}</tspan>' for t, c in parts)
    return (f'<text x="{x}" y="{y}" font-size="{size}" xml:space="preserve" '
            f'textLength="{n*cw:.1f}" lengthAdjust="spacingAndGlyphs">{inner}</text>')

def card(name, height, command, body):
    dots = "".join(f'<circle cx="{18+i*16}" cy="17" r="5" fill="{c}"/>'
                   for i, c in enumerate(["#ff5f56", "#ffbd2e", "#27c93f"]))
    Path("assets").mkdir(exist_ok=True)
    Path(f"assets/{name}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" viewBox="0 0 {W} {height}" font-family="{FONT}">'
        f'<rect width="{W}" height="{height}" rx="10" fill="{BG}"/><rect width="{W}" height="34" rx="10" fill="{BAR}"/>'
        f'{dots}<rect x=".5" y=".5" width="{W-1}" height="{height-1}" rx="10" fill="none" stroke="#30363d"/>'
        f'{spans(24, 64, [("$ ", GREEN), (command, FG)])}{body}</svg>', encoding="utf-8")

def ascii_art(src, invert=False, cols=64, rows=36):
    """Convierte una imagen (URL o archivo local) en líneas de texto ASCII."""
    ramp = " .`:-=+*cs#%S@"
    if not src:  # solo en --demo sin foto
        return ["".join("+" if ((x-31.5)/24)**2 + ((y-17.5)/14)**2 < 1 else " " for x in range(cols))
                for y in range(rows)]
    from PIL import Image, ImageFilter, ImageOps
    raw = urllib.request.urlopen(src, timeout=30).read() if src.startswith("http") else Path(src).read_bytes()
    img = Image.open(io.BytesIO(raw)).convert("RGBA")
    back = Image.new("RGBA", img.size, "black" if not invert else "white")
    img = Image.alpha_composite(back, img).convert("L")
    img = ImageOps.fit(img, (cols*8, cols*8))            # recorte cuadrado centrado
    img = ImageOps.autocontrast(img, cutoff=2).filter(ImageFilter.UnsharpMask(8, 160))
    if invert:
        img = ImageOps.invert(img)
    px = img.resize((cols, rows), Image.LANCZOS).load()
    return ["".join(ramp[px[x, y] * (len(ramp)-1) // 255] for x in range(cols)) for y in range(rows)]

def main():
    cfg = json.loads(Path("config.json").read_text(encoding="utf-8"))
    u = demo() if "--demo" in sys.argv else fetch(os.environ["GH_USER"])
    login, repos = u["login"], u["repositories"]["nodes"]
    repos = [r for r in repos if r["name"].lower() != login.lower()]
    # 1. neofetch
    X, N = 370, 66
    def rule(title):
        return [(title + " ", BLUE), ("─" * (N - len(title) - 1), DIM)]
    def row(k, v):
        v = str(v); room = N - len(k) - 7
        v = v if len(v) <= room else v[:room-1] + "…"
        return [(". ", DIM), (k + ": ", BLUE), ("." * (N - len(k) - len(v) - 5) + " ", DIM), (v, FG)]

    # saludo y bio
    body, y = "", 98
    if cfg.get("title"):
        body += text(X, y + 6, cfg["title"], FG, 28, 'font-weight="bold"')
        y += 40
    for line in cfg.get("bio", []):
        body += text(X, y, line, DIM, 13)
        y += 20
    y += 18

    since = dt.date.fromisoformat(u["createdAt"][:10])
    months = (dt.date.today().year - since.year)*12 + dt.date.today().month - since.month
    lines = [rule(f"{login}@github")]
    for k, key in [("Role","role"),("Host","host"),("Location","location")]:
        if cfg.get(key): lines.append(row(k, cfg[key]))
    lines.append(row("Uptime", f"{months//12} years, {months%12} months on GitHub"))
    lines += [[], rule("- Contact"), row("GitHub", f"github.com/{login}")]
    if cfg.get("website"): lines.append(row("Website", cfg["website"].split("//")[-1]))
    if cfg.get("linkedin"): lines.append(row("LinkedIn", "in/" + cfg["linkedin"].rstrip("/").split("/")[-1]))
    for l in lines:
        if l: body += spans(X, y, l, 12, 7.9 * 12/13)
        y += 18
    height = max(420, y + 8)

    # retrato ASCII, centrado en vertical respecto al texto
    art = ascii_art(cfg.get("avatar") or u["avatarUrl"], cfg.get("invert_avatar", False))
    top = 34 + (height - 34 - len(art)*8.5) / 2 + 8
    body += "".join(text(24, f"{top + i*8.5:.1f}", line, GREEN, 8.2, 'textLength="320" lengthAdjust="spacingAndGlyphs"')
                    for i, line in enumerate(art) if line.strip())
    card("neofetch", height, "neofetch", body)

    # 2. proyectos
    chosen = [r for n in cfg["projects"] for r in repos if r["name"] == n] or repos[:4]
    body = ""
    for i, r in enumerate(chosen):
        y = 100 + i*32
        lang = r["primaryLanguage"] or {"color": DIM}
        desc = r["description"] or ""
        desc = desc if len(desc) <= 56 else desc[:55] + "…"
        name = r["name"] + "/"
        name = name if len(name) <= 26 else name[:25] + "…"
        body += (text(24, y, "drwx", GREEN, 12) + f'<circle cx="82" cy="{y-4}" r="6" fill="{lang["color"] or DIM}"/>'
                 + text(98, y, name, BLUE) + text(320, y, desc, DIM, 12)
                 + text(W-24, y, f"★ {r['stargazerCount']}", GREEN, 12, 'text-anchor="end"'))
        if i: body += f'<line x1="24" x2="{W-24}" y1="{y-21}" y2="{y-21}" stroke="#21262d"/>'
    card("projects", 84 + max(1, len(chosen))*32, "ls ~/projects", body)

    # 3. lenguajes
    total = {}
    for r in repos:
        for e in r["languages"]["edges"]:
            n = e["node"]["name"]
            total[n] = (total.get(n, (0, ""))[0] + e["size"], e["node"]["color"] or DIM)
    top = sorted(total.items(), key=lambda kv: -kv[1][0])[:6]
    s = sum(v[0] for v in total.values()) or 1
    body = ""
    for i, (n, (size, color)) in enumerate(top):
        y = 100 + i*28
        body += (f'<circle cx="31" cy="{y-4}" r="6" fill="{color}"/>' + text(48, y, n)
                 + f'<rect x="220" y="{y-10}" width="580" height="11" rx="5" fill="#30363d"/>'
                 + f'<rect x="220" y="{y-10}" width="{max(11, 580*size/s):.0f}" height="11" rx="5" fill="{color}"/>'
                 + text(W-24, y, f"{size/s:.0%}", DIM, 12, 'text-anchor="end"'))
    card("languages", 88 + max(1, len(top))*28, "cat languages.txt", body)

    # README
    md = ['<div align="center">', ""]
    for n in ["neofetch", "projects"]:
        md += [f'<img src="assets/{n}.svg" width="100%" alt="{n}">', ""]
    md += [" · ".join(f'<a href="https://github.com/{login}/{r["name"]}">{r["name"]}</a>' for r in chosen), ""]
    for n in ["languages"]:
        md += [f'<img src="assets/{n}.svg" width="100%" alt="{n}">', ""]
    links = [("GitHub", f"https://github.com/{login}"), ("Website", cfg.get("website")), ("LinkedIn", cfg.get("linkedin"))]
    md += ["<code>~/links</code> " + " · ".join(f'<a href="{h}">{t}</a>' for t, h in links if h), ""]
    badges = []
    for label, color, logo in cfg.get("badges", []):
        name = urllib.parse.quote(label.replace("-", "--").replace("_", "__"), safe="")
        url = f"https://img.shields.io/badge/{name}-{color}?style=for-the-badge" + (f"&logo={logo}&logoColor=white" if logo else "")
        badges.append(f'<img src="{escape(url)}" alt="{escape(label)}">')
    if badges: md += ["<p>", *badges, "</p>", ""]
    md += ["</div>", ""]
    Path("README.md").write_text("\n".join(md), encoding="utf-8")

if __name__ == "__main__":
    main()
