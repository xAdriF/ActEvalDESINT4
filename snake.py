"""
Neon Snake - Juego Snake hecho con tkinter (sin dependencias externas).

Controles:
  Flechas / WASD ..... mover
  P / Esc ............ pausa
  Enter / Espacio .... jugar / reintentar
  T .................. cambiar de tema de color
  M .................. volver al menú
  1 / 2 / 3 .......... elegir dificultad (en el menú)
"""
import json
import math
import os
import random
import sys
import time
import tkinter as tk
import tkinter.font as tkfont

# ───────────────────────── Configuración ─────────────────────────
CELDA = 28
COLUMNAS, FILAS = 20, 20
ANCHO, ALTO = COLUMNAS * CELDA, FILAS * CELDA

DIFICULTADES = {"Fácil": 150, "Normal": 110, "Difícil": 75}
VEL_MINIMA = 50  # ms, límite de velocidad

# Milisegundos entre frames según pantalla: fluido jugando, ligero en menú/pausa.
RETARDO_RENDER = {"jugando": 33, "fin": 40, "menu": 50, "pausa": 50}

FUENTE = "Consolas"  # se ajusta en main() según lo disponible en el sistema

# Fuentes mono/retro candidatas, en orden de preferencia.
FUENTES_CANDIDATAS = ("Cascadia Mono", "Cascadia Code", "Consolas",
                      "Courier New", "Lucida Console")


def elegir_fuente(root):
    """Devuelve la primera fuente mono disponible del sistema."""
    disponibles = set(tkfont.families(root))
    for f in FUENTES_CANDIDATAS:
        if f in disponibles:
            return f
    return "TkFixedFont"  # mono por defecto de Tk

# Temas: a1 = cabeza/acento principal, a2 = cola, sol1/sol2 = sol del menú
TEMAS = [
    {   # Synthwave
        "nombre": "Synthwave",
        "crust": "#07041a", "panel": "#0e0830", "bg": "#130a3a", "bg2": "#180e48",
        "borde": "#2d1b72", "texto": "#f6f1ff", "sub": "#bba9ff", "tenue": "#7466c9",
        "a1": "#00f5d4", "a2": "#8338ec", "comida": "#ff2e93", "acento": "#ffd60a",
        "sol1": "#ffd60a", "sol2": "#ff2e93",
    },
    {   # Sunset
        "nombre": "Sunset",
        "crust": "#14060f", "panel": "#210a1b", "bg": "#2b0e25", "bg2": "#34122d",
        "borde": "#63214f", "texto": "#fff1e6", "sub": "#ffb4a2", "tenue": "#b0607f",
        "a1": "#ffb703", "a2": "#e5383b", "comida": "#4cc9f0", "acento": "#ffd166",
        "sol1": "#ffd166", "sol2": "#ef476f",
    },
    {   # Toxic
        "nombre": "Toxic",
        "crust": "#030a05", "panel": "#07140b", "bg": "#0a1c10", "bg2": "#0e2616",
        "borde": "#1f6137", "texto": "#eaffef", "sub": "#9ee6b0", "tenue": "#4f9a68",
        "a1": "#b6ff3b", "a2": "#0f9d6a", "comida": "#ff7a00", "acento": "#ffe14d",
        "sol1": "#e8ff6a", "sol2": "#ff7a00",
    },
]


# ───────────────────────── Utilidades ─────────────────────────
def recurso(ruta):
    """Ruta a un recurso, válida en desarrollo y dentro de PyInstaller."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, ruta)


def ruta_datos():
    """Los datos del usuario van en %APPDATA%, no en la carpeta de instalación."""
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    carpeta = os.path.join(base, "NeonSnake")
    os.makedirs(carpeta, exist_ok=True)
    return os.path.join(carpeta, "datos.json")


def cargar_datos():
    records = {d: 0 for d in DIFICULTADES}
    tema = 0
    try:
        with open(ruta_datos(), "r", encoding="utf-8") as f:
            datos = json.load(f)
        for d in DIFICULTADES:
            records[d] = int(datos.get("records", {}).get(d, 0))
        tema = int(datos.get("tema", 0)) % len(TEMAS)
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return records, tema


def guardar_datos(records, tema):
    try:
        with open(ruta_datos(), "w", encoding="utf-8") as f:
            json.dump({"records": records, "tema": tema}, f, ensure_ascii=False)
    except OSError:
        pass


def hex_a_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


_CACHE_MEZCLA = {}
_CACHE_MEZCLA_MAX = 8192


def mezclar(c1, c2, t):
    """Interpola entre dos colores hex (t de 0 a 1), con caché.

    Se llama cientos de veces por frame, así que memorizar el resultado
    (redondeando t a 3 decimales) evita reparsear hex y recalcular cada vez.
    """
    t = max(0.0, min(1.0, t))
    clave = (c1, c2, round(t, 3))
    color = _CACHE_MEZCLA.get(clave)
    if color is None:
        a, b = hex_a_rgb(c1), hex_a_rgb(c2)
        color = "#%02x%02x%02x" % tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
        if len(_CACHE_MEZCLA) >= _CACHE_MEZCLA_MAX:
            _CACHE_MEZCLA.clear()
        _CACHE_MEZCLA[clave] = color
    return color


def rect_redondo(canvas, x1, y1, x2, y2, r, **kw):
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
           x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
           x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return canvas.create_polygon(pts, smooth=True, **kw)


_CACHE_FUENTES = {}


def medir_texto(texto, fuente):
    """Ancho en píxeles de un texto con una fuente, cacheando el objeto Font."""
    f = _CACHE_FUENTES.get(fuente)
    if f is None:
        f = tkfont.Font(font=fuente)
        _CACHE_FUENTES[fuente] = f
    return f.measure(texto)


# ───────────────────────── Juego ─────────────────────────
class NeonSnake:
    def __init__(self, root):
        self.root = root
        root.title("Neon Snake")
        root.resizable(False, False)
        try:
            root.iconbitmap(recurso(os.path.join("assets", "icono.ico")))
        except tk.TclError:
            pass

        self.records, self.tema = cargar_datos()
        self.dificultad = "Normal"
        self.estado = "menu"  # menu | jugando | pausa | fin
        self.botones = []
        self.mx = self.my = -1
        self.tick_id = None
        self.nuevo_record = False
        self.particulas = []
        self.textos = []
        self._cache_colores = None  # memoiza el gradiente del cuerpo de la serpiente
        self.estrellas = [(random.randint(4, ANCHO - 6), random.randint(4, 340),
                           random.uniform(0, 6.28), random.choice((1, 2, 2, 3)))
                          for _ in range(70)]

        self._cargar_iconos()
        self._crear_interfaz()
        self.aplicar_tema()
        self._centrar()

        root.bind("<Key>", self.on_tecla)
        self.canvas.bind("<Motion>", self.on_mover)
        self.canvas.bind("<Button-1>", self.on_clic)

        self.reiniciar_partida()
        self.render()

    @property
    def T(self):
        return TEMAS[self.tema]

    # ── Interfaz ──
    def _cargar_iconos(self):
        """Carga los PNG de assets/ y guarda referencias (evita el garbage collector).

        Si un icono no existe, se deja en None y la UI usa el emoji/texto de respaldo.
        """
        self.iconos = {}
        base = os.path.join("assets")
        for nombre in ("estrella", "trofeo", "paleta", "serpiente"):
            try:
                img = tk.PhotoImage(file=recurso(os.path.join(base, nombre + ".png")))
                self.iconos[nombre] = img            # 24px
                self.iconos[nombre + "_s"] = img.zoom(2).subsample(3)  # 16px
            except tk.TclError:
                self.iconos[nombre] = None
                self.iconos[nombre + "_s"] = None
        try:
            logo = tk.PhotoImage(file=recurso(os.path.join(base, "logo-neon-snake.png")))
            self.iconos["logo_menu"] = logo.subsample(6)  # ~85px para el menú
        except tk.TclError:
            self.iconos["logo_menu"] = None

    def _label(self, parent, icono, texto, texto_fb, **kw):
        """Label con icono a la izquierda; si no hay icono, usa texto_fb."""
        if icono is not None:
            return tk.Label(parent, image=icono, text=" " + texto,
                            compound="left", **kw)
        return tk.Label(parent, text=texto_fb, **kw)

    def _texto_con_icono(self, x, y, icono, texto, fill, fuente, emoji="", gap=8):
        """Dibuja en el canvas un icono seguido de texto, centrado en x."""
        c = self.canvas
        if icono is None:
            c.create_text(x, y, text=emoji + texto, fill=fill, font=fuente, tags="dyn")
            return
        iw = icono.width()
        tw = medir_texto(texto, fuente)
        x0 = x - (iw + gap + tw) / 2
        c.create_image(x0 + iw / 2, y, image=icono, tags="dyn")
        c.create_text(x0 + iw + gap, y, text=texto, fill=fill, font=fuente,
                      anchor="w", tags="dyn")

    def _crear_interfaz(self):
        ico = self.iconos
        self.cab = tk.Frame(self.root, padx=18, pady=12)
        self.cab.pack(fill="x")

        self.lbl_titulo = self._label(self.cab, ico.get("serpiente"),
                                      "NEON SNAKE", "🐍 NEON SNAKE",
                                      font=(FUENTE, 16, "bold"))
        self.lbl_titulo.pack(side="left")

        self.der = tk.Frame(self.cab)
        self.der.pack(side="right")
        pill = dict(font=(FUENTE, 10, "bold"), padx=12, pady=4)
        self.btn_tema = self._label(self.der, ico.get("paleta_s"),
                                    "Tema", "🎨 Tema", cursor="hand2", **pill)
        self.btn_tema.pack(side="right", padx=(8, 0))
        self.btn_tema.bind("<Button-1>", lambda e: self.cambiar_tema())
        self.lbl_record = self._label(self.der, ico.get("trofeo_s"),
                                      "0", "🏆 0", **pill)
        self.lbl_record.pack(side="right", padx=(8, 0))
        self.lbl_puntos = self._label(self.der, ico.get("estrella_s"),
                                      "0", "⭐ 0", **pill)
        self.lbl_puntos.pack(side="right")

        self.marco = tk.Frame(self.root, padx=3, pady=3)
        self.marco.pack(padx=18, pady=(14, 8))
        self.canvas = tk.Canvas(self.marco, width=ANCHO, height=ALTO,
                                highlightthickness=0)
        self.canvas.pack()

        self.pie = tk.Label(
            self.root,
            text="Flechas / WASD: mover   ·   P: pausa   ·   T: tema   ·   M: menú",
            font=(FUENTE, 9))
        self.pie.pack(pady=(0, 14))

    def aplicar_tema(self):
        T = self.T
        self.root.configure(bg=T["crust"])
        for w in (self.cab, self.der):
            w.configure(bg=T["panel"])
        self.lbl_titulo.configure(bg=T["panel"], fg=T["a1"])
        for lbl, fg in ((self.lbl_puntos, T["texto"]),
                        (self.lbl_record, T["acento"]),
                        (self.btn_tema, T["sub"])):
            lbl.configure(bg=T["borde"], fg=fg)
        self.marco.configure(bg=mezclar(T["panel"], T["a1"], 0.55))
        self.canvas.configure(bg=T["bg"])
        self.pie.configure(bg=T["crust"], fg=T["tenue"])
        self._dibujar_fondo()

    def cambiar_tema(self):
        self.tema = (self.tema + 1) % len(TEMAS)
        self.aplicar_tema()
        guardar_datos(self.records, self.tema)

    def _dibujar_fondo(self):
        T, c = self.T, self.canvas
        c.delete("bg")
        for f in range(FILAS):
            for col in range(COLUMNAS):
                color = T["bg"] if (f + col) % 2 == 0 else T["bg2"]
                c.create_rectangle(col * CELDA, f * CELDA,
                                   (col + 1) * CELDA, (f + 1) * CELDA,
                                   fill=color, outline="", tags="bg")
        linea = mezclar(T["bg2"], T["a1"], 0.10)
        for i in range(COLUMNAS + 1):
            c.create_line(i * CELDA, 0, i * CELDA, ALTO, fill=linea, tags="bg")
        for i in range(FILAS + 1):
            c.create_line(0, i * CELDA, ANCHO, i * CELDA, fill=linea, tags="bg")
        c.tag_lower("bg")

    def _centrar(self):
        self.root.update_idletasks()
        w, h = self.root.winfo_width(), self.root.winfo_height()
        x = (self.root.winfo_screenwidth() - w) // 2
        y = (self.root.winfo_screenheight() - h) // 2
        self.root.geometry(f"+{x}+{y}")

    # ── Lógica ──
    def reiniciar_partida(self):
        cx, cy = COLUMNAS // 2, FILAS // 2
        self.serpiente = [(cx, cy), (cx - 1, cy), (cx - 2, cy)]
        self.direccion = (1, 0)
        self.cola = []  # cola de giros para no perder pulsaciones rápidas
        self.puntos = 0
        self.nuevo_record = False
        self.particulas = []
        self.textos = []
        self.colocar_comida()
        self.actualizar_marcador()

    def colocar_comida(self):
        ocupadas = set(self.serpiente)
        libres = [(x, y) for x in range(COLUMNAS) for y in range(FILAS)
                  if (x, y) not in ocupadas]
        self.comida = random.choice(libres) if libres else None

    def retardo(self):
        base = DIFICULTADES[self.dificultad]
        return max(VEL_MINIMA, base - 4 * (self.puntos // 4))

    def empezar(self):
        self.reiniciar_partida()
        self.estado = "jugando"
        self._programar_tick()

    def _programar_tick(self):
        if self.tick_id is not None:
            self.root.after_cancel(self.tick_id)
        self.tick_id = self.root.after(self.retardo(), self.tick)

    def tick(self):
        self.tick_id = None
        if self.estado != "jugando":
            return

        if self.cola:
            self.direccion = self.cola.pop(0)

        x, y = self.serpiente[0]
        dx, dy = self.direccion
        nueva = (x + dx, y + dy)

        comiendo = nueva == self.comida
        cuerpo = self.serpiente if comiendo else self.serpiente[:-1]
        if (not (0 <= nueva[0] < COLUMNAS and 0 <= nueva[1] < FILAS)
                or nueva in cuerpo):
            self.terminar()
            return

        self.serpiente.insert(0, nueva)
        if comiendo:
            self.puntos += 1
            self.explosion(self.comida)
            self.colocar_comida()
            self.actualizar_marcador()
            if self.comida is None:  # tablero lleno: victoria
                self.terminar()
                return
        else:
            self.serpiente.pop()

        self._programar_tick()

    def explosion(self, celda):
        cx = celda[0] * CELDA + CELDA / 2
        cy = celda[1] * CELDA + CELDA / 2
        for _ in range(18):
            ang = random.uniform(0, 2 * math.pi)
            v = random.uniform(1.5, 4.8)
            vida = random.randint(14, 28)
            self.particulas.append([cx, cy, math.cos(ang) * v, math.sin(ang) * v,
                                    vida, vida,
                                    random.choice(("comida", "acento", "a1"))])
        self.textos.append([cx, cy - 12, 26])

    def terminar(self):
        self.estado = "fin"
        if self.puntos > self.records[self.dificultad]:
            self.records[self.dificultad] = self.puntos
            self.nuevo_record = True
            guardar_datos(self.records, self.tema)
        self.actualizar_marcador()

    def actualizar_marcador(self):
        ico = self.iconos
        self.lbl_puntos.config(text=f" {self.puntos}" if ico.get("estrella_s")
                               else f"⭐ {self.puntos}")
        self.lbl_record.config(text=f" {self.records[self.dificultad]}"
                               if ico.get("trofeo_s")
                               else f"🏆 {self.records[self.dificultad]}")

    def girar(self, nueva):
        ultima = self.cola[-1] if self.cola else self.direccion
        if nueva == ultima or (nueva[0] + ultima[0], nueva[1] + ultima[1]) == (0, 0):
            return
        if len(self.cola) < 2:
            self.cola.append(nueva)

    # ── Entrada ──
    def on_tecla(self, e):
        k = e.keysym.lower()
        mapa = {"up": (0, -1), "w": (0, -1), "down": (0, 1), "s": (0, 1),
                "left": (-1, 0), "a": (-1, 0), "right": (1, 0), "d": (1, 0)}

        if k == "t":
            self.cambiar_tema()
            return

        if self.estado == "jugando":
            if k in mapa:
                self.girar(mapa[k])
            elif k in ("p", "escape"):
                self.estado = "pausa"
        elif self.estado == "pausa":
            if k in ("p", "escape", "return", "space"):
                self._reanudar()
            elif k == "m":
                self.ir_menu()
        elif self.estado == "menu":
            if k in ("return", "space"):
                self.empezar()
            elif k in ("1", "2", "3"):
                self.elegir_dificultad(list(DIFICULTADES)[int(k) - 1])
            elif k in ("left", "a", "right", "d"):
                nombres = list(DIFICULTADES)
                i = nombres.index(self.dificultad)
                i = (i + (1 if k in ("right", "d") else -1)) % len(nombres)
                self.elegir_dificultad(nombres[i])
        elif self.estado == "fin":
            if k in ("return", "space"):
                self.empezar()
            elif k in ("m", "escape"):
                self.ir_menu()

    def on_mover(self, e):
        self.mx, self.my = e.x, e.y
        encima = any(x1 <= e.x <= x2 and y1 <= e.y <= y2
                     for x1, y1, x2, y2, _ in self.botones)
        self.canvas.config(cursor="hand2" if encima else "")

    def on_clic(self, e):
        for x1, y1, x2, y2, accion in self.botones:
            if x1 <= e.x <= x2 and y1 <= e.y <= y2:
                accion()
                return

    def elegir_dificultad(self, nombre):
        self.dificultad = nombre
        self.actualizar_marcador()

    def ir_menu(self):
        self.estado = "menu"
        self.reiniciar_partida()

    def _reanudar(self):
        self.estado = "jugando"
        self._programar_tick()

    # ── Dibujo ──
    def render(self):
        c = self.canvas
        c.delete("dyn")
        self.botones = []

        if self.estado == "menu":
            self.pantalla_menu()
        else:
            self.actualizar_efectos()
            self.dibujar_comida()
            self.dibujar_serpiente()
            self.dibujar_efectos()
            self.dibujar_borde()
            if self.estado == "pausa":
                self.velo()
                self.panel("PAUSA", "Pulsa P para continuar", [
                    ("Continuar", self._reanudar, True),
                    ("Menú", self.ir_menu, False)])
            elif self.estado == "fin":
                self.velo()
                self.pantalla_fin()

        self.root.after(RETARDO_RENDER.get(self.estado, 33), self.render)

    def actualizar_efectos(self):
        if self.estado == "pausa":
            return
        for p in self.particulas:
            p[0] += p[2]
            p[1] += p[3]
            p[3] += 0.12
            p[4] -= 1
        self.particulas = [p for p in self.particulas if p[4] > 0]
        for t in self.textos:
            t[1] -= 1.2
            t[2] -= 1
        self.textos = [t for t in self.textos if t[2] > 0]

    def dibujar_efectos(self):
        T, c = self.T, self.canvas
        for x, y, _, _, vida, vmax, clave in self.particulas:
            k = vida / vmax
            r = 1 + k * 3.5
            c.create_oval(x - r, y - r, x + r, y + r,
                          fill=mezclar(T["bg"], T[clave], 0.3 + 0.7 * k),
                          outline="", tags="dyn")
        for x, y, vida in self.textos:
            k = vida / 26
            c.create_text(x, y, text="+1", tags="dyn",
                          fill=mezclar(T["bg"], T["acento"], 0.25 + 0.75 * k),
                          font=(FUENTE, 13, "bold"))

    def dibujar_borde(self):
        T, c = self.T, self.canvas
        c.create_rectangle(2, 2, ANCHO - 2, ALTO - 2, width=4,
                           outline=mezclar(T["bg"], T["a1"], 0.30), tags="dyn")
        c.create_rectangle(1, 1, ANCHO - 1, ALTO - 1, width=1,
                           outline=T["a1"], tags="dyn")

    def dibujar_comida(self):
        if not self.comida:
            return
        T, c = self.T, self.canvas
        fx, fy = self.comida
        cx, cy = fx * CELDA + CELDA / 2, fy * CELDA + CELDA / 2
        pulso = math.sin(time.time() * 6) * 1.8
        for extra, a in ((11, 0.10), (7, 0.20), (4, 0.35)):
            r = 8 + extra + pulso
            c.create_oval(cx - r, cy - r, cx + r, cy + r,
                          fill=mezclar(T["bg"], T["comida"], a),
                          outline="", tags="dyn")
        r = 8 + pulso / 2
        c.create_oval(cx - r, cy - r, cx + r, cy + r,
                      fill=T["comida"], outline="", tags="dyn")
        c.create_oval(cx - r / 2.2, cy - r / 1.7, cx - r / 8, cy - r / 4,
                      fill=mezclar(T["comida"], "#ffffff", 0.65),
                      outline="", tags="dyn")

    def _colores_cuerpo(self, n, muerta):
        """Gradiente de colores del cuerpo, memoizado por (n, muerta, tema)."""
        T = self.T
        cache = self._cache_colores
        if cache and cache[0] == n and cache[1] == muerta and cache[2] == self.tema:
            return cache[3]
        colores = []
        for i in range(n):
            col = mezclar(T["a1"], T["a2"], i / max(1, n - 1))
            if muerta:
                col = mezclar(col, T["tenue"], 0.65)
            colores.append(col)
        self._cache_colores = (n, muerta, self.tema, colores)
        return colores

    def dibujar_serpiente(self):
        T, c = self.T, self.canvas
        n = len(self.serpiente)
        muerta = self.estado == "fin"

        colores = self._colores_cuerpo(n, muerta)

        # brillo (halo) detrás de todo el cuerpo
        if not muerta:
            for i in range(n - 1, -1, -1):
                x, y = self.serpiente[i]
                rect_redondo(c, x * CELDA - 2.5, y * CELDA - 2.5,
                             (x + 1) * CELDA + 2.5, (y + 1) * CELDA + 2.5, 11,
                             fill=mezclar(T["bg"], colores[i], 0.22),
                             outline="", tags="dyn")

        # cuerpo
        for i in range(n - 1, -1, -1):
            x, y = self.serpiente[i]
            m = 1.5 if i else 0.5
            rect_redondo(c, x * CELDA + m, y * CELDA + m,
                         (x + 1) * CELDA - m, (y + 1) * CELDA - m, 8,
                         fill=colores[i], outline="", tags="dyn")
            if i and not muerta:  # reflejo sutil en cada segmento
                c.create_rectangle(x * CELDA + 6, y * CELDA + 5,
                                   x * CELDA + CELDA - 6, y * CELDA + 8,
                                   fill=mezclar(colores[i], "#ffffff", 0.18),
                                   outline="", tags="dyn")

        # ojos
        hx, hy = self.serpiente[0]
        cx, cy = hx * CELDA + CELDA / 2, hy * CELDA + CELDA / 2
        dx, dy = self.direccion
        px, py = -dy, dx
        for lado in (-1, 1):
            ex = cx + dx * 5 + px * 6 * lado
            ey = cy + dy * 5 + py * 6 * lado
            if muerta:
                for a, b in ((-3, -3), (-3, 3)):
                    c.create_line(ex + a, ey + b, ex - a, ey - b,
                                  fill=T["crust"], width=2, tags="dyn")
            else:
                c.create_oval(ex - 4, ey - 4, ex + 4, ey + 4,
                              fill="white", outline="", tags="dyn")
                c.create_oval(ex - 2 + dx * 1.5, ey - 2 + dy * 1.5,
                              ex + 2 + dx * 1.5, ey + 2 + dy * 1.5,
                              fill=T["crust"], outline="", tags="dyn")

    # ── Componentes de UI en el canvas ──
    def velo(self):
        self.canvas.create_rectangle(0, 0, ANCHO, ALTO, fill=self.T["crust"],
                                     stipple="gray50", outline="", tags="dyn")

    def boton(self, x, y, w, h, texto, accion, activo=False, tam=12):
        T, c = self.T, self.canvas
        hover = x <= self.mx <= x + w and y <= self.my <= y + h
        if activo:
            rect_redondo(c, x - 5, y - 5, x + w + 5, y + h + 5, 16,
                         fill=mezclar(T["crust"], T["a1"], 0.28),
                         outline="", tags="dyn")
            fondo = mezclar(T["a1"], "#ffffff", 0.35) if hover else T["a1"]
            rect_redondo(c, x, y, x + w, y + h, 12, fill=fondo,
                         outline="", tags="dyn")
            fg = T["crust"]
        else:
            fondo = mezclar(T["borde"], T["a1"], 0.30) if hover else T["borde"]
            rect_redondo(c, x, y, x + w, y + h, 12, fill=fondo,
                         outline=T["a1"] if hover else T["tenue"],
                         width=2, tags="dyn")
            fg = T["texto"]
        c.create_text(x + w / 2, y + h / 2, text=texto, fill=fg,
                      font=(FUENTE, tam, "bold"), tags="dyn")
        self.botones.append((x, y, x + w, y + h, accion))

    def tarjeta(self, x1, y1, x2, y2):
        T, c = self.T, self.canvas
        rect_redondo(c, x1 - 8, y1 - 8, x2 + 8, y2 + 8, 26,
                     fill=mezclar(T["crust"], T["a1"], 0.16),
                     outline="", tags="dyn")
        rect_redondo(c, x1 - 2, y1 - 2, x2 + 2, y2 + 2, 22,
                     fill=T["a1"], outline="", tags="dyn")
        rect_redondo(c, x1, y1, x2, y2, 20, fill=T["panel"],
                     outline="", tags="dyn")

    def titulo_neon(self, x, y, texto, color, tam):
        T, c = self.T, self.canvas
        c.create_text(x + 3, y + 3, text=texto, fill=T["comida"],
                      font=(FUENTE, tam, "bold"), tags="dyn")
        c.create_text(x, y, text=texto, fill=color,
                      font=(FUENTE, tam, "bold"), tags="dyn")

    # ── Pantallas ──
    def pantalla_menu(self):
        T, c = self.T, self.canvas
        mid = ANCHO / 2
        t = time.time()

        # cielo con degradado
        bandas = 14
        h = ALTO / bandas
        for i in range(bandas):
            c.create_rectangle(0, i * h, ANCHO, (i + 1) * h + 1,
                               fill=mezclar(T["crust"], T["borde"], (i / bandas) * 0.9),
                               outline="", tags="dyn")
        # estrellas
        for x, y, fase, tam in self.estrellas:
            k = (math.sin(t * 2 + fase) + 1) / 2
            c.create_rectangle(x, y, x + tam, y + tam, outline="", tags="dyn",
                               fill=mezclar(T["panel"], T["texto"], 0.25 + 0.75 * k))

        # sol retro con rayas
        cx, cy, r = mid, 135, 72
        for extra, a in ((26, 0.07), (16, 0.12), (8, 0.18)):
            c.create_oval(cx - r - extra, cy - r - extra, cx + r + extra,
                          cy + r + extra, outline="", tags="dyn",
                          fill=mezclar(T["crust"], T["sol2"], a))
        y = cy - r
        while y < cy + r:
            frac = (y - (cy - r)) / (2 * r)
            alto = 10 if frac < 0.5 else max(2, 10 * (1 - (frac - 0.5) * 1.7))
            dy = (y + alto / 2) - cy
            w = math.sqrt(max(0, r * r - dy * dy))
            c.create_rectangle(cx - w, y, cx + w, y + alto, outline="", tags="dyn",
                               fill=mezclar(T["sol1"], T["sol2"], frac))
            y += 10

        # serpiente ondulante delante del sol
        n = 16
        for i in range(n - 1, -1, -1):
            px = mid + 165 - i * 22
            py = 212 + math.sin(t * 3 - i * 0.5) * 10
            rad = 10 - i * 0.28
            col = mezclar(T["a1"], T["a2"], i / (n - 1))
            c.create_oval(px - rad - 4, py - rad - 4, px + rad + 4, py + rad + 4,
                          fill=mezclar(T["crust"], col, 0.25), outline="", tags="dyn")
            c.create_oval(px - rad, py - rad, px + rad, py + rad,
                          fill=col, outline="", tags="dyn")
        hx = mid + 165
        hy = 212 + math.sin(t * 3) * 10
        for oy in (-4, 4):
            c.create_oval(hx + 1, hy + oy - 3, hx + 7, hy + oy + 3,
                          fill="white", outline="", tags="dyn")
            c.create_oval(hx + 4, hy + oy - 1.5, hx + 7, hy + oy + 1.5,
                          fill=T["crust"], outline="", tags="dyn")

        # título (logo) y subtítulo
        logo = self.iconos.get("logo_menu")
        if logo:
            c.create_image(mid, 276, image=logo, tags="dyn")
            c.create_text(mid, 326, text="Come, crece y no te muerdas la cola",
                          fill=T["sub"], font=(FUENTE, 11), tags="dyn")
        else:
            self.titulo_neon(mid, 278, "NEON SNAKE", T["a1"], 36)
            c.create_text(mid, 318, text="Come, crece y no te muerdas la cola",
                          fill=T["sub"], font=(FUENTE, 11), tags="dyn")

        # dificultad
        c.create_text(mid, 356, text="DIFICULTAD", fill=T["tenue"],
                      font=(FUENTE, 9, "bold"), tags="dyn")
        w, gap = 108, 12
        x0 = mid - (3 * w + 2 * gap) / 2
        for i, nombre in enumerate(DIFICULTADES):
            self.boton(x0 + i * (w + gap), 370, w, 38, nombre,
                       lambda n=nombre: self.elegir_dificultad(n),
                       activo=(nombre == self.dificultad), tam=11)

        self._texto_con_icono(mid, 430, self.iconos.get("trofeo"),
                              f"Récord ({self.dificultad}): {self.records[self.dificultad]}",
                              T["acento"], (FUENTE, 12, "bold"), emoji="🏆 ")

        self.boton(mid - 105, 452, 210, 50, "▶  JUGAR", self.empezar,
                   activo=True, tam=14)
        c.create_text(mid, 530, text=f"Enter para empezar  ·  T para cambiar de tema "
                                     f"({T['nombre']})",
                      fill=T["tenue"], font=(FUENTE, 9), tags="dyn")

    def panel(self, titulo, subtitulo, botones):
        T, c = self.T, self.canvas
        self.tarjeta(120, 160, ANCHO - 120, ALTO - 160)
        mid = ANCHO / 2
        self.titulo_neon(mid, 215, titulo, T["texto"], 28)
        c.create_text(mid, 256, text=subtitulo, fill=T["sub"],
                      font=(FUENTE, 10), tags="dyn")
        y = 295
        for texto, accion, activo in botones:
            self.boton(mid - 90, y, 180, 42, texto, accion, activo)
            y += 58

    def pantalla_fin(self):
        T, c = self.T, self.canvas
        self.tarjeta(100, 120, ANCHO - 100, ALTO - 120)
        mid = ANCHO / 2
        self.titulo_neon(mid, 178, "GAME OVER", T["texto"], 30)
        self._texto_con_icono(mid, 232, self.iconos.get("estrella"),
                              f"{self.puntos} puntos", T["a1"], (FUENTE, 18, "bold"),
                              emoji="⭐ ")
        if self.nuevo_record:
            self._texto_con_icono(mid, 266, self.iconos.get("trofeo"),
                                  "¡Nuevo récord!", T["acento"], (FUENTE, 13, "bold"),
                                  emoji="🏆 ")
        else:
            c.create_text(mid, 266,
                          text=f"Récord: {self.records[self.dificultad]}",
                          fill=T["sub"], font=(FUENTE, 11), tags="dyn")
        self.boton(mid - 95, 308, 190, 44, "Jugar otra vez", self.empezar, True)
        self.boton(mid - 95, 366, 190, 44, "Menú", self.ir_menu, False)


def main():
    global FUENTE
    root = tk.Tk()
    FUENTE = elegir_fuente(root)
    NeonSnake(root)
    root.mainloop()


if __name__ == "__main__":
    main()