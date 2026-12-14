"""Genera PDF de demostración con datos inventados y el mismo formato que los reales.

Uso (una sola vez; necesita reportlab: pip install reportlab):
    python tools/make_demo_pdfs.py

Crea en data_demo/raw/ dos competiciones de campo (hojas de puntuación), una de sala (resultados)
y una de aire libre con el diseño de Archery Reg ("Apellidos, Nombre", club en dos líneas).
Todos los nombres, clubes y competiciones son ficticios: no hay datos personales reales,
así que esta carpeta puede subirse al repositorio y usarse para la demostración con
    python main.py --demo
"""

import random
from pathlib import Path

try:
    from reportlab.lib.pagesizes import A4
except ImportError:
    raise SystemExit("Falta reportlab. Instálalo con: pip install -r requirements-dev.txt "
                     "(los PDF ficticios ya están en data_demo/raw/; solo hace falta para regenerarlos)")
from reportlab.pdfgen import canvas

OUT_DIR = Path(__file__).resolve().parent.parent / "data_demo" / "raw"
random.seed(2026)

# Apellidos inventados + nombres de pila comunes -> nombres que no corresponden a nadie real
SURNAMES = ["Alvarin", "Brisolet", "Calderuz", "Dornelas", "Esparvel", "Falcoria", "Gorbeya",
            "Hilarete", "Ibarrol", "Jurelia", "Kordal", "Lamberte", "Morquel", "Nabarrete",
            "Ordalia", "Pindorra", "Quintela", "Ruvalda", "Sorbeyo", "Tarvena", "Urbialde",
            "Vilarcos", "Zumarrel", "Arbolea", "Belmonde", "Cardelia", "Dunamar", "Elorrio"]
GIVEN = ["Lucía", "Pablo", "Irene", "Mario", "Elena", "Hugo", "Carla", "Diego", "Nuria", "Iván",
         "Sara", "Rubén", "Paula", "Álvaro", "Marina", "Daniel", "Clara", "Jorge", "Ainhoa",
         "Samuel", "Julia", "Adrián", "Noelia", "Óscar", "Alba", "Víctor", "Carmen", "Raúl"]


def make_names(count):
    """Nombres únicos 'Apellido1 Apellido2 Nombre'."""
    names = set()
    while len(names) < count:
        s1, s2 = random.sample(SURNAMES, 2)
        names.add(f"{s1} {s2} {random.choice(GIVEN)}")
    return sorted(names)


def write_pdf(path, pages):
    """pages: lista de listas de líneas; cada página se dibuja de arriba abajo."""
    pdf = canvas.Canvas(str(path), pagesize=A4)
    for lines in pages:
        y = 800
        pdf.setFont("Helvetica", 9)
        for line in lines:
            pdf.drawString(40, y, line)
            y -= 13
        pdf.showPage()
    pdf.save()


def field_scorecards(names, competition="Campeonato Ficticio de Campo 2026",
                     place="Villa Ejemplo, Provincia Ficticia, Del 06-06-2026 al 07-06-2026",
                     code_base=9000, fixed_regions=None, n_targets=24):
    """Hojas de campo: n dianas x 3 flechas (24 por defecto), con el formato de las hojas reales.

    fixed_regions {nombre: región} repite la región de cada arquero en otra competición.
    """
    groups = [("R", "M", 9), ("R", "W", 5), ("C", "M", 5), ("B", "M", 4)]
    regions = ["RAL -Region Alfa", "RBE -Region Beta", "RGA -Region Gamma"]
    pages, index = [], 0
    regions_used = {}
    for division, sex, size in groups:
        for _ in range(size):
            name, index = names[index], index + 1
            start = random.randint(1, n_targets)
            letter = random.choice("ABCD")
            skill = {"R": 0.62, "C": 0.75, "B": 0.5}[division] + random.uniform(-0.12, 0.12)
            code = f"{code_base + index}-{division}-{sex}-{start}"
            region = fixed_regions[name] if fixed_regions else random.choice(regions)
            regions_used[name] = region
            lines = [f"*{code}*", code, competition, place,
                     f"Arquero: {name}", f"P/A/C: {region}",
                     f"{start}{letter}", f"{division} {sex}"]
            header = "Circuito 11 2 3 Suma Tot. 6 5"
            lines.append(header)
            cumulative = total_6 = total_5 = 0
            for row in range(n_targets):
                target = (start - 1 + row) % n_targets + 1
                arrows = []
                for _ in range(3):
                    r = random.random()
                    arrows.append("M" if r < 0.04 else str(min(6, max(1, round(skill * 6 + random.gauss(0, 1.6))))))
                points = [0 if a == "M" else int(a) for a in arrows]
                n6, n5 = arrows.count("6"), arrows.count("5")
                cumulative += sum(points)
                total_6, total_5 = total_6 + n6, total_5 + n5
                lines.append(f"{target} {' '.join(arrows)} {sum(points)} {cumulative} {n6} {n5}")
                if row == n_targets // 2 - 1:
                    lines.append(header)
            lines += [f"Total {cumulative} {total_6} {total_5}", "Arquero Tanteador"]
            pages.append(lines)
    return pages, regions_used


def rank_min(values):
    """Posición con empates compartidos (mayor valor = puesto 1)."""
    return [1 + sum(v2 > v for v2 in values) for v in values]


def indoor_results(shared_names, other_names):
    """Clasificación final de sala con el formato del informe 'por Clase y División'."""
    clubs = [("9001", "Club Ejemplo Norte"), ("9002", "Club Muestra del Sur"),
             ("9003", "Arqueros de Prueba")]
    groups = [("Recurvo", "Hombre", 8), ("Recurvo", "Mujer", 5), ("Compuesto", "Hombre", 4),
              ("Recurvo", "Sub 18 Hombre", 3), ("Tradicional", "Plus 50 Mujer", 2)]
    pool = shared_names + other_names
    random.shuffle(pool)
    header = ["1ª Tirada de Liga Sala Ficticia 26-27",
              "Federacion Ficticia de Tiro con Arco Club Ejemplo Norte (FIC27SA1)",
              'Pabellon de Pruebas "Ejemplo"', "Ciudad Ejemplo, 11-10-2026",
              "Jueces: PRUEBA UNO, PRUEBA DOS"]
    blocks, index = [], 0
    for division, class_sex, size in groups:
        title = f"{division} - {class_sex}"
        archers = []
        for _ in range(size):
            surnames_and_given, index = pool[index], index + 1
            *surnames, given = surnames_and_given.split()
            club = random.choice(clubs)
            s1, s2 = random.randint(150, 285), random.randint(150, 285)
            archers.append({"name": f"{' '.join(surnames).upper()} {given}", "club": club,
                            "s1": s1, "s2": s2, "total": s1 + s2,
                            "n10": random.randint(0, 20), "n9": random.randint(0, 40)})
        keys = [a["total"] * 10_000 + a["n10"] * 100 + a["n9"] for a in archers]
        for a, pos, r1, r2 in zip(archers, rank_min(keys),
                                  rank_min([a["s1"] for a in archers]),
                                  rank_min([a["s2"] for a in archers])):
            a.update(pos=pos, r1=r1, r2=r2)
        archers.sort(key=lambda a: a["pos"])
        rows = [f"{a['pos']} {random.randint(1, 2)}- {random.randint(1, 9)}{random.choice('ABCD')} "
                f"{a['name']} 0 {a['club'][0]} {a['club'][1]} "
                f"{a['s1']}/{a['r1']:>2} {a['s2']}/{a['r2']:>2} {a['total']} {a['n10']} {a['n9']}"
                for a in archers]
        blocks.append([title, "Pos. Atleta Cat. P/A/C 18m-1 18m-2 Total 10 9", *rows])
    pages = []
    for number, block in enumerate(blocks, start=1):
        pages.append([*header, *block,
                      f"{number}/{len(blocks)} Clasificación por Clase y División - Individual - 20261011"])
    return pages


def outdoor_results_archeryreg(names):
    """Aire libre en diseño Archery Reg, con las rarezas del original: apellidos primero con
    coma, nombre y club pegados, club partido en dos líneas y un arquero sin puntuación."""
    rng = random.Random(7)                  # generador propio: no altera los demás PDF
    clubs = ["CDE EJEMPLO NORTE", "CLUB ARQUEROS DE PRUEBA", "CD MUESTRA DEL SUR"]
    header = ["Resultados", "1ª Tirada de Liga de Aire Libre Ficticia 2026",
              'Campo de Pruebas "Ejemplo" - Ciudad Ejemplo (Provincia Ficticia) | 04 de octubre de 2026']
    groups = [("Recurvo", "Senior", "Hombre", 6), ("Compuesto", "Senior", "Mujer", 4)]
    pool, index, pages = names[:], 0, []
    rng.shuffle(pool)
    for number, (division, age_class, sex, size) in enumerate(groups, start=1):
        archers = []
        for _ in range(size):
            *surnames, given = pool[index].split()
            index += 1
            s1, s2 = rng.randint(180, 330), rng.randint(180, 330)
            archers.append({"name": f"{' '.join(surnames)}, {given}", "club": rng.choice(clubs),
                            "licence": rng.randint(20000, 129999), "s1": s1, "s2": s2,
                            "x": rng.randint(0, 9), "ten": rng.randint(0, 20)})
        archers.sort(key=lambda a: (-(a["s1"] + a["s2"]), -a["x"], -a["ten"]))
        rows = []
        for place, a in enumerate(archers, start=1):
            x = a["x"] or "-"
            tail = f"{a['s1']} {a['s2']} {a['s1'] + a['s2']} {x} {a['ten']}"
            glued = rng.random() < 0.3      # "NombreCLUB": el PDF original no deja espacio
            name_club = f"{a['name']}{a['club']}" if glued else f"{a['name']} {a['club']}"
            if len(a["club"]) > 18:         # club largo: la segunda palabra pasa a la línea siguiente
                first, second = name_club.rsplit(" ", 1)
                rows += [f"{place} {a['licence']} {first} ", second, tail]
            else:
                rows.append(f"{place} {a['licence']} {name_club} {tail}")
        if number == 1:                     # arquero inscrito que no tiró
            rows += [f"- {rng.randint(20000, 129999)} Nobel Presentado, Ana CDE EJEMPLO NORTE",
                     "- - - - -"]
        rows = [r for r in rows]
        count = size + (1 if number == 1 else 0)
        pages.append([*header, f"{division} - {age_class} - {sex}",
                      "Pos. Lic. Atleta Club S1 S2 Total X 10", *rows,
                      f"Total: {count} arqueros",
                      f"Fecha: 05 de octubre de 2026 Elaborado con Archery Reg · archeryreg.com "
                      f"Página {number} de {len(groups)}"])
    return pages


if __name__ == "__main__":
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    all_names = make_names(23 + 19)
    field_names = all_names[:23]
    shared = field_names[:3]                 # tres arqueros aparecen en las dos competiciones
    others = all_names[23:]
    pages, regions_used = field_scorecards(field_names)
    write_pdf(OUT_DIR / "demo_campo_hojas_puntuacion.pdf", pages)
    write_pdf(OUT_DIR / "demo_sala_resultados.pdf", indoor_results(shared, others))
    # Segunda competición de campo con los mismos arqueros (cada uno repite división y región):
    # se genera la última para no alterar los PDF anteriores
    pages2, _ = field_scorecards(field_names, "Copa Ficticia de Campo 2026",
                                 "Ciudad Ejemplo, Provincia Ficticia, Del 12-09-2026 al 13-09-2026",
                                 9500, regions_used, n_targets=20)     # un campo de 20 dianas
    write_pdf(OUT_DIR / "demo_campo2_hojas_puntuacion.pdf", pages2)
    # Aire libre (Archery Reg): mismos arqueros que en las demás, con el orden del nombre cambiado
    write_pdf(OUT_DIR / "demo_aire_libre_resultados.pdf",
              outdoor_results_archeryreg(field_names[:3] + others[:7]))
    print(f"PDF de demostración creados en {OUT_DIR}")
