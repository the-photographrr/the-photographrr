"""Generate an isometric 3D developer studio SVG with a tech-stack library shelf and GLB 3D props."""

import math
import xml.etree.ElementTree as ET
from pathlib import Path

from glb_renderer import render_glb_isometric_svg_image

WIDTH, HEIGHT = 900, 520
ORIGIN_X, ORIGIN_Y = 450, 448
ANGLE = math.radians(30)
COS_A = math.cos(ANGLE)
SIN_A = math.sin(ANGLE)
ROOT_DIR = Path(__file__).resolve().parent
MODELS_DIR = ROOT_DIR / "3d files"


def project(x: float, y: float, z: float) -> tuple[float, float]:
    """Project 3D room coordinates (x: back-right, y: back-left, z: up) to 2D SVG."""
    sx = ORIGIN_X + (x - y) * COS_A
    sy = ORIGIN_Y - (x + y) * SIN_A - z
    return round(sx, 2), round(sy, 2)


def shade_hex(hex_color: str, factor: float) -> str:
    """Scale a #RRGGBB color by factor for isometric face shading."""
    h = hex_color.lstrip("#")
    r = min(255, max(0, int(int(h[0:2], 16) * factor)))
    g = min(255, max(0, int(int(h[2:4], 16) * factor)))
    b = min(255, max(0, int(int(h[4:6], 16) * factor)))
    return f"#{r:02x}{g:02x}{b:02x}"


def poly(points: list[tuple[float, float]], fill: str, stroke: str = "none", stroke_width: float = 0.6, extra: str = "") -> str:
    pts_str = " ".join(f"{px},{py}" for px, py in points)
    extra_attr = f" {extra}" if extra else ""
    return f'<polygon points="{pts_str}" fill="{fill}" stroke="{stroke}" stroke-width="{stroke_width}"{extra_attr}/>'


def iso_box(
    x: float,
    y: float,
    z: float,
    dx: float,
    dy: float,
    dz: float,
    c_top: str,
    c_left: str,
    c_right: str,
    stroke: str = "rgba(255,255,255,0.06)",
) -> str:
    """Draw a 3D isometric cuboid from origin (x, y, z) with dimensions (dx, dy, dz)."""
    p000 = project(x, y, z)
    p100 = project(x + dx, y, z)
    p010 = project(x, y + dy, z)

    p001 = project(x, y, z + dz)
    p101 = project(x + dx, y, z + dz)
    p011 = project(x, y + dy, z + dz)
    p111 = project(x + dx, y + dy, z + dz)

    top_face = poly([p001, p101, p111, p011], c_top, stroke)
    left_face = poly([p000, p010, p011, p001], c_left, stroke)
    right_face = poly([p000, p100, p101, p001], c_right, stroke)
    return f"<g>{left_face}{right_face}{top_face}</g>"


def iso_book(
    book_id: int,
    x: float,
    y: float,
    z: float,
    dx: float,
    dy: float,
    dz: float,
    color: str,
    name: str,
) -> tuple[str, str, str]:
    """Return (book_svg, popup_svg, css_rule) with cream pages, spine bands, and top-layer popup."""
    c_cover_top = shade_hex(color, 1.08)
    c_cover_left = shade_hex(color, 0.72)
    c_spine = shade_hex(color, 0.92)
    c_pages = "#e2e8f0"

    p000 = project(x, y, z)
    p100 = project(x + dx, y, z)
    p010 = project(x, y + dy, z)
    p001 = project(x, y, z + dz)
    p101 = project(x + dx, y, z + dz)
    p011 = project(x, y + dy, z + dz)
    p111 = project(x + dx, y + dy, z + dz)

    left_face = poly([p000, p010, p011, p001], c_cover_left, "rgba(255,255,255,0.08)", 0.5)
    spine_face = poly([p000, p100, p101, p001], c_spine, "rgba(255,255,255,0.12)", 0.5)
    top_cover = poly([p001, p101, p111, p011], c_cover_top, "rgba(255,255,255,0.08)", 0.5)

    pg_pad_x = 0.9
    pg_pad_y = 1.2
    pg1 = project(x + pg_pad_x, y + pg_pad_y, z + dz + 0.1)
    pg2 = project(x + dx - pg_pad_x, y + pg_pad_y, z + dz + 0.1)
    pg3 = project(x + dx - pg_pad_x, y + dy - pg_pad_y, z + dz + 0.1)
    pg4 = project(x + pg_pad_x, y + dy - pg_pad_y, z + dz + 0.1)
    page_top = poly([pg1, pg2, pg3, pg4], c_pages, "rgba(15,23,42,0.15)", 0.3)

    b1a, b1b = project(x + 1.0, y - 0.1, z + dz - 4.5), project(x + dx - 1.0, y - 0.1, z + dz - 4.5)
    b2a, b2b = project(x + 1.0, y - 0.1, z + 4.0), project(x + dx - 1.0, y - 0.1, z + 4.0)
    band1 = f'<line x1="{b1a[0]}" y1="{b1a[1]}" x2="{b1b[0]}" y2="{b1b[1]}" stroke="rgba(255,255,255,0.6)" stroke-width="1.2"/>'
    band2 = f'<line x1="{b2a[0]}" y1="{b2a[1]}" x2="{b2b[0]}" y2="{b2b[1]}" stroke="rgba(255,255,255,0.35)" stroke-width="0.9"/>'

    px, py = project(x + dx / 2, y + 2, z + dz + 6)
    pill_w = max(52, len(name) * 6.5 + 16)
    pill_h = 20
    rx = round(px - pill_w / 2, 2)
    ry = round(py - pill_h, 2)
    accent = shade_hex(color, 1.25)

    book_svg = f'<g id="b{book_id}" class="book">{left_face}{spine_face}{top_cover}{page_top}{band1}{band2}</g>'
    popup_svg = (
        f'<g id="p{book_id}" class="book-popup">'
        f'<rect x="{rx}" y="{ry}" width="{pill_w}" height="{pill_h}" rx="6" fill="#0f172a" fill-opacity="0.96" stroke="{accent}" stroke-width="1.3"/>'
        f'<polygon points="{px - 4},{ry + pill_h} {px + 4},{ry + pill_h} {px},{ry + pill_h + 4.5}" fill="{accent}"/>'
        f'<text x="{px}" y="{ry + 13.5}" class="popup-text" text-anchor="middle">{name}</text>'
        f"</g>"
    )
    css_rule = f"  svg:has(#b{book_id}:hover) #p{book_id} {{ opacity: 1; transform: translateY(-2px); }}"
    return book_svg, popup_svg, css_rule


SHELF_BOOKS: list[list[tuple[str, str, int]]] = [
    [
        ("C", "#00599C", 22),
        ("C++", "#00599C", 24),
        ("Python", "#3670A0", 25),
        ("Dart", "#0175C2", 22),
        ("Java", "#ED8B00", 24),
        ("Kotlin", "#7F52FF", 23),
        ("TypeScript", "#007ACC", 24),
        ("HTML5", "#E34F26", 21),
        ("CSS3", "#1572B6", 21),
        ("PHP", "#777BB4", 22),
        ("LaTeX", "#008080", 23),
        ("Markdown", "#334155", 20),
        ("PowerShell", "#5391FE", 22),
        ("Windows Terminal", "#4D4D4D", 21),
        ("CUDA / NVIDIA", "#76B900", 24),
        ("PyTorch", "#EE4C2C", 25),
        ("TensorFlow", "#FF6F00", 24),
        ("Keras", "#D00000", 22),
        ("OpenCV", "#5C3EE8", 23),
        ("NumPy", "#013243", 21),
    ],
    [
        ("Pandas", "#150458", 23),
        ("SciPy", "#0C55A5", 22),
        ("scikit-learn", "#F7931E", 23),
        ("Matplotlib", "#11557C", 21),
        ("Anaconda", "#44A833", 24),
        ("Flutter", "#02569B", 25),
        ("React", "#61DAFB", 24),
        ("React Router", "#CA4245", 22),
        ("React Hook Form", "#EC5990", 22),
        ("Next.js", "#1E293B", 24),
        ("NestJS", "#E0234E", 23),
        ("Node.js", "#6DA55F", 24),
        ("Express.js", "#404D59", 22),
        ("FastAPI", "#005571", 23),
        ("Flask", "#334155", 21),
        ("Django", "#092E20", 24),
        ("TailwindCSS", "#38B2AC", 23),
        ("Bootstrap", "#8511FA", 22),
        ("Vite", "#646CFF", 21),
        ("WebGL", "#990000", 23),
    ],
    [
        ("Webpack", "#8DD6F9", 22),
        ("NPM", "#CB3837", 21),
        ("Yarn", "#2C8EBB", 22),
        ("Nodemon", "#76D04B", 20),
        ("Chart.js", "#F5788D", 21),
        ("JWT", "#D63AFF", 20),
        ("Nginx", "#009639", 23),
        ("Postgres", "#316192", 24),
        ("MySQL", "#4479A1", 23),
        ("MariaDB", "#003545", 22),
        ("MongoDB", "#4EA94B", 24),
        ("SQLite", "#07405E", 21),
        ("Supabase", "#3ECF8E", 23),
        ("AWS", "#FF9900", 25),
        ("Google Cloud", "#4285F4", 24),
        ("Firebase", "#039BE5", 23),
        ("Cloudflare", "#F38020", 23),
        ("Vercel", "#1F2937", 22),
        ("Render", "#46E3B7", 21),
        ("Docker", "#0DB7ED", 24),
    ],
    [
        ("Blender", "#F5792A", 25),
        ("Figma", "#F24E1E", 24),
        ("Canva", "#00C4CC", 22),
        ("Photoshop", "#31A8FF", 23),
        ("SketchUp", "#005F9E", 23),
        ("Unity", "#334155", 24),
        ("Epic Games", "#313131", 23),
        ("Arduino", "#00979D", 23),
        ("Raspberry Pi", "#C51A4A", 23),
        ("PlatformIO", "#F5822A", 22),
        ("CMake", "#008FBA", 22),
        ("Git", "#F05033", 23),
        ("GitHub", "#24292F", 24),
        ("GitHub Actions", "#2671E5", 23),
        ("GitLab", "#E24329", 22),
        ("Postman", "#FF6C37", 22),
        ("Jira", "#0A0FFF", 21),
        ("Trello", "#026AA7", 21),
        ("Notion", "#2F3437", 22),
        ("Prettier", "#F7B93E", 20),
        ("TOR", "#7E4798", 21),
    ],
]


def build_library_bookshelf() -> tuple[list[str], list[str], list[str]]:
    """Render a 4-tier isometric library bookshelf and return (parts, popups, css_rules)."""
    parts: list[str] = []
    popups: list[str] = []
    css_rules: list[str] = []
    shelf_x0, shelf_w = 12, 138
    shelf_y0, shelf_d = 204, 28
    tier_zs = [106, 73, 40, 7]

    parts.append(iso_box(shelf_x0, shelf_y0 + shelf_d - 3, 0, shelf_w, 3, 140, "#1e293b", "#151f32", "#0f172a"))
    parts.append(iso_box(shelf_x0 + shelf_w - 4, shelf_y0, 0, 4, shelf_d, 140, "#334155", "#1e293b", "#0f172a"))

    book_id = 0
    for shelf_idx in range(len(tier_zs) - 1, -1, -1):
        z_base = tier_zs[shelf_idx]
        parts.append(iso_box(shelf_x0, shelf_y0, z_base - 4, shelf_w, shelf_d, 4, "#475569", "#334155", "#1e293b"))

        books = SHELF_BOOKS[shelf_idx]
        book_dx = 5.5
        gap = 0.6
        start_x = shelf_x0 + 6 + (len(books) - 1) * (book_dx + gap)
        for idx in range(len(books) - 1, -1, -1):
            name, color, bh = books[idx]
            bx = start_x - (len(books) - 1 - idx) * (book_dx + gap)
            by = shelf_y0 + 3 + (idx % 2) * 1.1
            bd = shelf_d - 7
            b_svg, p_svg, css = iso_book(book_id, bx, by, z_base, book_dx, bd, bh, color, name)
            parts.append(b_svg)
            popups.append(p_svg)
            css_rules.append(css)
            book_id += 1

    parts.append(iso_box(shelf_x0, shelf_y0, 136, shelf_w, shelf_d, 5, "#475569", "#334155", "#1e293b"))
    parts.append(iso_box(shelf_x0, shelf_y0, 0, 4, shelf_d, 140, "#334155", "#1e293b", "#0f172a"))

    # Quadcopter Drone on top of the bookshelf (gentle hover animation)
    drone_el, _ = render_glb_isometric_svg_image(
        MODELS_DIR / "quadcopter-drone.glb",
        room_x=66,
        room_y=217,
        room_z=141,
        target_height=24,
        yaw_deg=15,
        title="",
    )
    parts.append(f'<g class="drone-hover">{drone_el}</g>')

    return parts, popups, css_rules


def build_ente_neon_logo() -> str:
    """Load 3d files/outline.svg and render it as a bright dual-layer neon sign on the back-right wall."""
    tree = ET.parse(MODELS_DIR / "outline.svg")
    root = tree.getroot()
    ns = "{http://www.w3.org/2000/svg}"
    glow_paths: list[str] = []
    core_paths: list[str] = []
    for elem in root.iter(f"{ns}path"):
        d = elem.attrib.get("d", "")
        if d:
            glow_paths.append(
                f'<path d="{d}" fill="none" stroke="#00e5ff" stroke-width="18" '
                f'stroke-linecap="round" stroke-linejoin="round" opacity="0.8"/>'
            )
            core_paths.append(
                f'<path d="{d}" fill="none" stroke="#e0f7fa" stroke-width="6.5" '
                f'stroke-linecap="round" stroke-linejoin="round"/>'
            )
    tx, ty = project(231.2, 116, 128)
    transform = f"translate({tx},{ty}) skewY(30) scale(0.088) translate(-280.5,-280)"
    return (
        f'<g transform="{transform}">\n'
        f'  <g class="neon-pulse" filter="url(#logoNeon)">\n' + "\n".join(glow_paths) + "\n  </g>\n"
        f'  <g>\n' + "\n".join(core_paths) + "\n  </g>\n"
        f"</g>"
    )


def build_room_svg() -> str:
    shelf_parts, book_popups, book_css = build_library_bookshelf()

    svg = [
        f'<svg width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}" xmlns="http://www.w3.org/2000/svg">',
        "<defs>",
        '  <filter id="neon" x="-30%" y="-30%" width="160%" height="160%">',
        '    <feGaussianBlur stdDeviation="2.8" result="blur"/>',
        '    <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>',
        "  </filter>",
        '  <filter id="logoNeon" x="-60%" y="-60%" width="220%" height="220%">',
        '    <feGaussianBlur stdDeviation="14" result="blurBig"/>',
        '    <feGaussianBlur stdDeviation="5" result="blurMid"/>',
        '    <feMerge><feMergeNode in="blurBig"/><feMergeNode in="blurMid"/><feMergeNode in="SourceGraphic"/></feMerge>',
        "  </filter>",
        "</defs>",
        "<style>",
        "  .float-slow { animation: floatY 4s ease-in-out infinite; }",
        "  .float-alt { animation: floatY 4.6s ease-in-out 1.2s infinite; }",
        "  .blink { animation: pulse 1.8s infinite; }",
        "  .book { cursor: pointer; }",
        "  .book-popup, .bmc-popup { opacity: 0; pointer-events: none; transition: opacity 0.15s ease, transform 0.15s ease; transform: translateY(4px); }",
        *book_css,
        "  svg:has(#coffee-cup:hover) #coffee-popup, #coffee-popup:hover { opacity: 1; transform: translateY(-2px); }",
        "  .popup-text { font: 700 10px 'Segoe UI', system-ui, -apple-system, sans-serif; fill: #f8fafc; }",
        "  .bmc-text { font: 800 11px 'Segoe UI', system-ui, -apple-system, sans-serif; fill: #000000; }",
        "  .label { font: 700 7.6px 'Segoe UI', system-ui, -apple-system, sans-serif; fill: #f8fafc; letter-spacing: 0.3px; }",
        "  @keyframes floatY { 0%, 100% { transform: translateY(0px); } 50% { transform: translateY(-5px); } }",
        "  @keyframes droneBob { 0%, 100% { transform: translateY(0px); } 50% { transform: translateY(-4px); } }",
        "  @keyframes neonPulse { 0%, 100% { opacity: 0.9; } 50% { opacity: 0.45; } }",
        "  @keyframes steamUp { 0% { opacity: 0; transform: translateY(2px); } 50% { opacity: 0.75; } 100% { opacity: 0; transform: translateY(-8px); } }",
        "  @keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.25; } }",
        "  .drone-hover { animation: droneBob 3.6s ease-in-out infinite; }",
        "  .neon-pulse { animation: neonPulse 2.8s ease-in-out infinite; }",
        "  .steam { animation: steamUp 2.6s ease-in-out infinite; }",
        "</style>",
    ]

    # 1. ROOM SHELL (Floor + Studio Rug + Walls)
    svg.append(iso_box(0, 0, -12, 240, 240, 12, "#131c2e", "#0c1322", "#090f1c"))
    for i in range(30, 240, 30):
        a1, a2 = project(i, 0, 0.2), project(i, 240, 0.2)
        b1, b2 = project(0, i, 0.2), project(240, i, 0.2)
        svg.append(f'<line x1="{a1[0]}" y1="{a1[1]}" x2="{a2[0]}" y2="{a2[1]}" stroke="rgba(56,189,248,0.07)" stroke-width="1"/>')
        svg.append(f'<line x1="{b1[0]}" y1="{b1[1]}" x2="{b2[0]}" y2="{b2[1]}" stroke="rgba(56,189,248,0.07)" stroke-width="1"/>')

    rug_pts = [project(88, 62, 0.4), project(212, 62, 0.4), project(212, 182, 0.4), project(88, 182, 0.4)]
    svg.append(poly(rug_pts, "#17233a", "rgba(56,189,248,0.22)", 1.2))

    svg.append(iso_box(232, 0, 0, 8, 240, 162, "#1e293b", "#151f32", "#0f172a"))
    svg.append(iso_box(0, 232, 0, 232, 8, 162, "#1e293b", "#172236", "#111827"))

    p_w3, p_w4 = project(10, 231.5, 155), project(230, 231.5, 155)
    svg.append(f'<line x1="{p_w3[0]}" y1="{p_w3[1]}" x2="{p_w4[0]}" y2="{p_w4[1]}" stroke="#818cf8" stroke-width="2" filter="url(#neon)"/>')

    # 2. 4-TIER TECH LIBRARY BOOKSHELF + QUADCOPTER DRONE (Back-Left Wall)
    svg.extend(shelf_parts)

    # 3. NEON-LIGHT ENTE AI LOGO (Back-Right Wall)
    svg.append(build_ente_neon_logo())

    # 4. SLEEK STANDING DESK + GLB WORKSTATION PROPS (no GLB filename tooltips)
    for lx, ly in [(216, 186), (216, 54), (168, 186), (168, 54)]:
        p_top = project(lx, ly, 48)
        p_bot = project(lx, ly, 0)
        svg.append(f'<line x1="{p_top[0]}" y1="{p_top[1]}" x2="{p_bot[0]}" y2="{p_bot[1]}" stroke="#475569" stroke-width="4.5" stroke-linecap="round"/>')
    f1a, f1b = project(162, 186, 0), project(222, 186, 0)
    f2a, f2b = project(162, 54, 0), project(222, 54, 0)
    svg.append(f'<line x1="{f1a[0]}" y1="{f1a[1]}" x2="{f1b[0]}" y2="{f1b[1]}" stroke="#334155" stroke-width="4" stroke-linecap="round"/>')
    svg.append(f'<line x1="{f2a[0]}" y1="{f2a[1]}" x2="{f2b[0]}" y2="{f2b[1]}" stroke="#334155" stroke-width="4" stroke-linecap="round"/>')

    ug1, ug2 = project(158, 48, 47), project(158, 194, 47)
    svg.append(f'<line x1="{ug1[0]}" y1="{ug1[1]}" x2="{ug2[0]}" y2="{ug2[1]}" stroke="#38bdf8" stroke-width="2" opacity="0.7" filter="url(#neon)"/>')

    svg.append(iso_box(158, 46, 48, 72, 150, 5.5, "#334155", "#1e293b", "#0f172a"))
    svg.append(iso_box(166, 86, 53.5, 26, 70, 1.2, "#1e293b", "#0f172a", "#090d16"))

    pc_set_el, _ = render_glb_isometric_svg_image(
        MODELS_DIR / "desktop-computer-set.glb",
        room_x=194,
        room_y=124,
        room_z=53.5,
        target_height=56,
        yaw_deg=90,
        title="",
    )
    svg.append(pc_set_el)

    lamp_el, _ = render_glb_isometric_svg_image(
        MODELS_DIR / "desk-lamp.glb",
        room_x=212,
        room_y=58,
        room_z=53.5,
        target_height=34,
        yaw_deg=55,
        title="",
    )
    svg.append(lamp_el)

    cup_el, _ = render_glb_isometric_svg_image(
        MODELS_DIR / "sleeved-coffee-cup-mockup.glb",
        room_x=172,
        room_y=178,
        room_z=53.5,
        target_height=11,
        yaw_deg=0,
        title="",
    )
    svg.append(
        '<a id="coffee-cup" href="https://buymeacoffee.com/arunkarooth" target="_blank" rel="noopener noreferrer" style="cursor: pointer;">'
        f"{cup_el}</a>"
    )
    st_x, st_y = project(172, 178, 66)
    svg.append(
        f'<path d="M {st_x - 2} {st_y} q -2 -4 0 -8 t 0 -7" fill="none" stroke="#cbd5e1" stroke-width="1.2" stroke-linecap="round" class="steam"/>'
    )
    svg.append(
        f'<path d="M {st_x + 2} {st_y - 2} q 2 -4 0 -8 t 0 -7" fill="none" stroke="#94a3b8" stroke-width="1.0" stroke-linecap="round" class="steam" style="animation-delay: 1.1s;"/>'
    )

    server_el, _ = render_glb_isometric_svg_image(
        MODELS_DIR / "home-server.glb",
        room_x=198,
        room_y=20,
        room_z=0,
        target_height=42,
        yaw_deg=90,
        title="",
    )
    svg.append(server_el)

    # 5. DEVELOPER FIGURINE STANDING AT THE STANDING DESK (no hover tooltip)
    figurine_el, _ = render_glb_isometric_svg_image(
        MODELS_DIR / "figurine.glb",
        room_x=132,
        room_y=110,
        room_z=0,
        target_height=105,
        yaw_deg=-125,
        title="",
    )
    svg.append(figurine_el)

    cx, cy = project(172, 178, 70)
    bmc_w, bmc_h = 122, 26
    bmc_rx = round(cx - bmc_w / 2, 2)
    bmc_ry = round(cy - bmc_h, 2)
    coffee_popup = (
        f'<g id="coffee-popup" class="bmc-popup">'
        f'<rect x="{bmc_rx}" y="{bmc_ry}" width="{bmc_w}" height="{bmc_h}" rx="7" fill="#FFDD00" stroke="#000000" stroke-width="1.5"/>'
        f'<polygon points="{cx - 5},{bmc_ry + bmc_h} {cx + 5},{bmc_ry + bmc_h} {cx},{bmc_ry + bmc_h + 5.5}" fill="#FFDD00" stroke="#000000" stroke-width="1.2"/>'
        f'<line x1="{cx - 4.2}" y1="{bmc_ry + bmc_h}" x2="{cx + 4.2}" y2="{bmc_ry + bmc_h}" stroke="#FFDD00" stroke-width="2"/>'
        f'<text x="{cx}" y="{bmc_ry + 17}" class="bmc-text" text-anchor="middle">☕ Buy me a coffee</text>'
        f"</g>"
    )

    # 6. TOP-LAYER POPUPS
    svg.extend([
        '<g id="book-popups">',
        *book_popups,
        coffee_popup,
        "</g>",
        "</svg>",
    ])
    return "\n".join(svg)


if __name__ == "__main__":
    out_path = ROOT_DIR / "dev_room_3d.svg"
    out_path.write_text(build_room_svg(), encoding="utf-8")
    print(f"Generated {out_path}")
