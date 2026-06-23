import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np

BG      = "#0f172a"
ZONE_FE = "#1e293b"
ZONE_BE = "#172033"
ZONE_DB = "#0d1a2d"

C_FE    = "#2563eb"   # frontend blue
C_AUTH  = "#0891b2"   # auth cyan
C_ROUTE = "#7c3aed"   # routing purple
C_CTX   = "#6d28d9"   # context violet
C_LLM   = "#0f172a"   # llm dark
C_MODEL = "#7c3aed"   # model purple
C_STORE = "#1e293b"   # storage dark
C_DOC   = "#0369a1"   # document blue
C_IMG   = "#b45309"   # image amber
C_DECI  = "#0284c7"   # decision blue
ARROW   = "#475569"
ARROW_H = "#94a3b8"
WHITE   = "#f1f5f9"
MUTED   = "#94a3b8"
GREEN   = "#16a34a"
RED     = "#dc2626"

fig, ax = plt.subplots(figsize=(24, 17))
fig.patch.set_facecolor(BG)
ax.set_facecolor(BG)
ax.set_xlim(0, 24)
ax.set_ylim(0, 17)
ax.axis("off")


# ── Helpers ────────────────────────────────────────────────────────────

def box(x, y, w, h, label, fc, tc=WHITE, fs=7.5, radius=0.18, lw=0, ec="none", bold=True):
    r = mpatches.FancyBboxPatch(
        (x - w / 2, y - h / 2), w, h,
        boxstyle=f"round,pad={radius}",
        facecolor=fc, edgecolor=ec, linewidth=lw, zorder=3,
    )
    ax.add_patch(r)
    weight = "bold" if bold else "normal"
    ax.text(x, y, label, ha="center", va="center", fontsize=fs,
            color=tc, fontweight=weight, zorder=4, multialignment="center",
            linespacing=1.4)
    return (x, y)


def diamond(x, y, w, h, label, fc, tc=WHITE, fs=7):
    pts = np.array([(x, y + h/2), (x + w/2, y), (x, y - h/2), (x - w/2, y)])
    poly = plt.Polygon(pts, closed=True, facecolor=fc, edgecolor="none", zorder=3)
    ax.add_patch(poly)
    ax.text(x, y, label, ha="center", va="center", fontsize=fs,
            color=tc, fontweight="bold", zorder=4, multialignment="center",
            linespacing=1.3)


def cylinder(x, y, w, h, label, fc, tc=WHITE, fs=7.5):
    rect = mpatches.FancyBboxPatch(
        (x - w/2, y - h/2), w, h,
        boxstyle="round,pad=0.05",
        facecolor=fc, edgecolor="#334155", linewidth=1, zorder=3,
    )
    ax.add_patch(rect)
    ell_h = 0.22
    top = mpatches.Ellipse((x, y + h/2), w, ell_h, facecolor=fc,
                            edgecolor="#334155", linewidth=1, zorder=4)
    ax.add_patch(top)
    ax.text(x, y, label, ha="center", va="center", fontsize=fs,
            color=tc, fontweight="bold", zorder=5, multialignment="center",
            linespacing=1.35)


def arr(x1, y1, x2, y2, label="", color=ARROW, rad=0.0, lw=1.4):
    ax.annotate(
        "", xy=(x2, y2), xytext=(x1, y1),
        arrowprops=dict(
            arrowstyle="-|>", color=color, lw=lw,
            connectionstyle=f"arc3,rad={rad}",
            mutation_scale=12,
        ),
        zorder=2,
    )
    if label:
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        ax.text(mx + 0.06, my + 0.06, label, fontsize=6.5, color=MUTED,
                ha="center", va="center", zorder=5)


def zone(x, y, w, h, label, fc, alpha=0.25):
    r = mpatches.FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.12",
        facecolor=fc, edgecolor="#334155", linewidth=0.8,
        alpha=alpha, zorder=1,
    )
    ax.add_patch(r)
    ax.text(x + 0.22, y + h - 0.28, label, fontsize=7, color=MUTED,
            fontweight="bold", alpha=0.9, zorder=2)


# ── Zone backgrounds ───────────────────────────────────────────────────
zone(0.3,  11.2, 5.5,  5.4,  "FRONTEND",           C_FE)
zone(0.3,   0.3, 5.5, 10.6,  "FRONTEND (sidebar)",  C_FE)
zone(6.1,   0.3, 10.4, 16.4, "FASTAPI BACKEND",     C_ROUTE)
zone(16.8,  0.3, 6.9,  16.4, "EXTERNE SERVICES",    C_STORE)

# ── START ──────────────────────────────────────────────────────────────
ax.plot(2.8, 16.2, "o", ms=16, color=GREEN, zorder=5)
ax.text(2.8, 16.2, "▶", ha="center", va="center", fontsize=9, color="white", zorder=6)
ax.text(2.8, 15.85, "START", ha="center", va="center", fontsize=6.5, color=GREEN)

# ── Frontend — main chat flow ──────────────────────────────────────────
box(2.8, 15.3, 3.2, 0.55, "Gebruiker typt bericht", C_FE)
diamond(2.8, 14.3, 3.0, 0.72, "Afbeelding\nmodus?", C_DECI, fs=6.8)
box(2.8, 13.3, 3.2, 0.55, "Reply context prepend", C_FE)
diamond(2.8, 12.5, 3.0, 0.72, "Bijlage\naanwezig?", C_DECI, fs=6.8)
box(2.8, 11.65, 3.2, 0.55, "sendChat( ) → /chat", C_FE)

arr(2.8, 16.0, 2.8, 15.6)
arr(2.8, 15.05, 2.8, 14.65)
arr(2.8, 13.95, 2.8, 13.6)
arr(2.8, 13.05, 2.8, 12.87)
arr(2.8, 12.14, 2.8, 11.94)

# image branch
box(1.2, 12.5, 1.5, 0.5, "generateImage()\n→ /image", C_IMG, fs=6.8)
arr(2.8, 14.3, 1.2, 12.75, "ja", C_IMG, rad=-0.3)

# extract branch (bijlage)
box(4.7, 12.5, 1.6, 0.5, "extractDocument()\n→ /documents", C_DOC, fs=6.5)
arr(2.8, 12.5, 4.0, 12.5, "ja", C_DOC)

# ── Frontend — sidebar ─────────────────────────────────────────────────
box(2.8, 9.8,  3.2, 0.55, "Gesprekken (CRUD)", C_FE, fs=7.2)
box(2.8, 9.0,  3.2, 0.55, "Projecten + bestanden", C_FE, fs=7.2)
box(2.8, 8.2,  3.2, 0.55, "GPTs (aanmaken / gebruiken)", C_FE, fs=7.2)
box(2.8, 7.4,  3.2, 0.55, "UsageModal (📊 kosten)", C_FE, fs=7.2)
box(2.8, 6.6,  3.2, 0.55, "DocumentUpload (kennisbank)", C_FE, fs=7.2)
box(2.8, 5.8,  3.2, 0.55, "MarkdownContent + copy ⎘", C_FE, fs=7.2)
box(2.8, 5.0,  3.2, 0.55, "Reply preview ↩", C_FE, fs=7.2)
ax.text(2.8, 10.4, "Sidebar & UI-lagen", ha="center", va="center",
        fontsize=7, color=MUTED, style="italic")

# ── Auth ───────────────────────────────────────────────────────────────
box(8.5, 13.8, 2.8, 0.7, "auth.py\n→ GET /v1.0/me\n(Graph API)", C_AUTH, fs=7)
arr(4.4, 11.65, 8.5, 14.1, "Bearer token", C_AUTH, rad=-0.15)

ax.plot(7.2, 12.9, "o", ms=10, color=RED, zorder=5)
ax.text(7.2, 12.9, "✕", ha="center", va="center", fontsize=8, color="white", zorder=6)
ax.text(7.2, 12.55, "401", ha="center", va="center", fontsize=6.5, color=RED)
arr(8.5, 13.45, 7.2, 13.05, "invalid", RED, rad=0.2)

# Azure AD
box(19.8, 14.8, 3.2, 0.7, "☁ Azure AD\nMicrosoft", "#1e40af", fs=7.5)
arr(8.5, 13.45, 17.5, 14.8, "validate", C_AUTH, rad=0.0, lw=1.2)

# ── Backend — routing ──────────────────────────────────────────────────
diamond(8.5, 12.7, 2.8, 0.82, "GPT\nactief?", C_ROUTE, fs=7)
arr(8.5, 13.45, 8.5, 13.12)

box(7.0, 11.7, 2.4, 0.55, "Laad GPT instructies\n(PostgreSQL)", C_CTX, fs=6.8)
box(10.1, 11.7, 2.4, 0.55, "Standaard\nSYSTEM_PROMPT", C_CTX, fs=6.8)
arr(8.5, 12.3, 7.0, 12.0, "ja", C_CTX, rad=0.15)
arr(8.5, 12.3, 10.1, 12.0, "nee", C_CTX, rad=-0.15)

diamond(8.5, 10.9, 2.8, 0.72, "Project\nactief?", C_ROUTE, fs=7)
arr(7.0, 11.42, 8.5, 11.27, "", C_CTX)
arr(10.1, 11.42, 8.5, 11.27, "", C_CTX)

box(7.0, 10.0, 2.4, 0.65, "Laad contextprompt\n+ projectbestanden\n(PostgreSQL)", C_CTX, fs=6.5)
arr(8.5, 10.55, 7.0, 10.33, "ja", C_CTX, rad=0.15)

diamond(8.5, 9.15, 2.8, 0.72, "use_rag\n= true?", C_ROUTE, fs=7)
arr(7.0, 9.67, 8.5, 9.52, "", C_CTX)
arr(8.5, 10.55, 8.5, 9.52, "nee", C_CTX)

box(7.0, 8.25, 2.4, 0.65, "Weaviate\nnear_text zoeken\n→ chunks injecteren", "#0369a1", fs=6.5)
arr(8.5, 8.79, 7.0, 8.58, "ja", "#0369a1", rad=0.15)

diamond(8.5, 7.45, 2.8, 0.72, "Tekstbijlage\naanwezig?", C_ROUTE, fs=6.8)
arr(7.0, 7.92, 8.5, 7.82, "", C_CTX)
arr(8.5, 8.79, 8.5, 7.82, "nee", C_CTX)

box(10.8, 7.45, 2.3, 0.55, "Injecteer document\nals system msg", C_CTX, fs=6.8)
arr(8.5, 7.45, 9.65, 7.45, "ja", C_CTX)

diamond(8.5, 6.55, 2.8, 0.72, "Afbeeldings-\nbijlage?", C_ROUTE, fs=6.8)
arr(8.5, 7.09, 8.5, 6.92)
arr(10.8, 7.18, 10.8, 6.55, "", C_CTX)
arr(10.8, 6.55, 9.86, 6.55, "", C_CTX)

box(10.8, 6.55, 2.3, 0.55, "Voeg image_url toe\naan user message", C_CTX, fs=6.8)
arr(8.5, 6.55, 9.65, 6.55, "ja", C_CTX)

# ── LLM Call ──────────────────────────────────────────────────────────
box(8.5, 5.55, 3.0, 0.7, "LiteLLM\nacompletion()", "#1e1b4b", fs=7.5,
    ec="#6d28d9", lw=1.2)
arr(8.5, 6.19, 8.5, 5.9)
arr(10.8, 6.28, 10.8, 5.55, "", C_CTX)
arr(10.8, 5.55, 10.0, 5.55, "", C_CTX)

# Models
box(19.8, 10.2, 3.2, 0.65, "OpenAI\ngpt-4o / gpt-image-1", "#166534", fs=7.2)
box(19.8, 9.1,  3.2, 0.65, "Anthropic\nclaude-sonnet / opus", "#7c2d12", fs=7.2)
box(19.8, 8.0,  3.2, 0.65, "Google\ngemini-2.0-flash", "#1e3a5f", fs=7.2)

arr(10.0, 5.55, 17.5, 10.2, "route", "#6d28d9", rad=-0.1, lw=1.2)
arr(10.0, 5.55, 17.5, 9.1,  "", "#6d28d9", rad=-0.05, lw=1.2)
arr(10.0, 5.55, 17.5, 8.0,  "", "#6d28d9", rad=0.0,  lw=1.2)

# ── Usage log + save ──────────────────────────────────────────────────
box(8.5, 4.5, 3.0, 0.65, "Log usage_logs\n(tokens + cost_usd)", "#1e293b",
    ec="#334155", lw=0.8, fs=7.2)
arr(8.5, 5.2, 8.5, 4.83)
arr(19.8, 9.78, 19.8, 5.0, "", "#6d28d9", lw=1.0)
arr(19.8, 5.0, 10.0, 4.7, "response", "#6d28d9", rad=0.1)

box(8.5, 3.5, 3.0, 0.65, "saveConversation()\n(conversations + messages)", C_FE,
    fs=7.2)
arr(8.5, 4.17, 8.5, 3.83)

# ── Image generation ──────────────────────────────────────────────────
box(8.5, 11.7, 2.8, 0.65, "/image\ngpt-image-1 → b64_json", C_IMG, fs=7.2)
arr(6.3, 12.25, 8.5, 12.03, "", C_IMG)
arr(8.5, 11.37, 8.5, 4.83, "", C_IMG, rad=-0.4)

# ── Document flow ─────────────────────────────────────────────────────
box(8.5,  1.7, 2.8, 0.65, "/documents/extract\npdf · xlsx · csv · txt", C_DOC, fs=7)
arr(5.5, 12.25, 8.5, 2.03, "", C_DOC, rad=0.4)
diamond(11.0, 1.7, 2.4, 0.72, "Doel?", C_DECI, fs=7)
arr(8.5+1.4, 1.7, 9.8, 1.7, "", C_DOC)
box(13.6, 2.5, 2.5, 0.55, "Weaviate ingest\nBindKennisbank", "#0369a1", fs=7)
box(13.6, 1.0, 2.5, 0.55, "INSERT project_files\n(PostgreSQL)", "#0f4c75", fs=7)
arr(11.0, 2.06, 12.4, 2.5, "kennisbank", "#0369a1", rad=-0.15)
arr(11.0, 1.34, 12.4, 1.0, "projectbestand", "#0f4c75", rad=0.15)

# ── PostgreSQL ────────────────────────────────────────────────────────
cylinder(19.8, 5.8, 3.2, 2.0,
         "PostgreSQL\n─────────────\nconversations\nmessages\nprojects / project_files\ngpts\nusage_logs",
         "#1e293b", fs=7)
arr(10.0, 3.5, 17.5, 5.8, "", ARROW_H, lw=1.0)
arr(10.0, 4.5, 17.5, 5.6, "", ARROW_H, lw=1.0)
arr(13.6, 2.5, 17.5, 5.2, "", ARROW_H, lw=0.9)
arr(13.6, 1.0, 17.5, 5.0, "", ARROW_H, lw=0.9)

# ── Weaviate ──────────────────────────────────────────────────────────
cylinder(19.8, 3.1, 3.2, 1.4,
         "Weaviate Cloud\n─────────────\nBindKennisbank\n(vector store)",
         "#1e293b", fs=7)
arr(7.0, 7.92, 17.5, 3.8, "", "#0369a1", rad=0.15, lw=1.0)
arr(13.6, 2.5, 17.5, 3.5, "", "#0369a1", lw=0.9)

# ── GPTs / Projects in sidebar → DB ──────────────────────────────────
arr(2.8, 9.53, 8.5, 9.15, "", ARROW_H, lw=0.7, rad=-0.3)
arr(2.8, 8.73, 8.5, 8.0, "", ARROW_H, lw=0.7, rad=-0.3)

# ── Title ─────────────────────────────────────────────────────────────
ax.text(12.0, 16.65, "bind AI — Applicatiestructuur",
        ha="center", va="center", fontsize=13, color=WHITE,
        fontweight="bold", fontfamily="monospace")
ax.text(12.0, 16.2, "LangGraph-stijl dataflow diagram",
        ha="center", va="center", fontsize=8.5, color=MUTED)

# ── Legend ─────────────────────────────────────────────────────────────
legend_items = [
    (C_FE,    "Frontend (Next.js)"),
    (C_AUTH,  "Authenticatie"),
    (C_ROUTE, "Routing / orkestratie"),
    (C_CTX,   "Context injectie"),
    ("#1e1b4b","LiteLLM"),
    (C_IMG,   "Afbeelding generatie"),
    (C_DOC,   "Document verwerking"),
    ("#1e293b","Opslag (DB / Vector)"),
]
for i, (color, label) in enumerate(legend_items):
    lx = 0.45 + (i % 4) * 3.0
    ly = 0.55 if i < 4 else 0.0
    sq = mpatches.FancyBboxPatch((lx, ly + 0.08), 0.28, 0.28,
                                  boxstyle="round,pad=0.03",
                                  facecolor=color, linewidth=0, zorder=3)
    ax.add_patch(sq)
    ax.text(lx + 0.38, ly + 0.22, label, fontsize=6.5, color=MUTED, va="center")

plt.tight_layout(pad=0.3)
out = r"c:\Users\LuukTijhaar(bind)\Bind b.v\Harald Zegeren (bind) - Talent-Kantoor\3. Persoonlijke map\Luuk\aibind\diagram.png"
plt.savefig(out, dpi=160, bbox_inches="tight", facecolor=BG)
print(f"Saved: {out}")
