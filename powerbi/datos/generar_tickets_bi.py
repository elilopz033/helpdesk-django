"""Genera un CSV de tickets FICTICIOS con la misma estructura que exporta el helpdesk.

Sirve para practicar con Power BI con más datos que los de demostración de la aplicación
(unos 420 tickets repartidos en seis meses). No usa Django: solo la biblioteca estándar.

Uso:
    python generar_tickets_bi.py

Crea el archivo tickets_bi_demo.csv en la misma carpeta (separador ';', UTF-8 con BOM).
"""
import csv
import math
import random
from datetime import datetime, timedelta

SEMILLA = 2026               # misma semilla = mismos datos cada vez
INICIO = datetime(2026, 6, 1)
CORTE = datetime(2026, 11, 30, 12, 0)   # "hoy" para el informe
N_TICKETS = 420
SALIDA = "tickets_bi_demo.csv"

CATEGORIAS = {
    "Hardware": (0.28, [
        "Impresora no imprime", "Monitor sin señal", "Teclado o ratón sin respuesta",
        "Portátil no arranca", "Ordenador muy lento", "Sin sonido en el equipo",
        "La batería del portátil se agota", "Escáner no funciona",
    ]),
    "Software": (0.34, [
        "Excel se cierra al abrir hojas grandes", "No se puede instalar un programa",
        "Error al abrir el ERP", "El correo no sincroniza", "Solicitud de licencia de software",
        "Actualización de Windows fallida", "Navegador muy lento", "La aplicación de gestión se bloquea",
    ]),
    "Red": (0.18, [
        "Wi-Fi inestable", "Sin acceso a la red interna", "La VPN se desconecta",
        "Fallo de comunicación con el servidor", "Carpeta de red no disponible",
        "Internet muy lento", "No se puede conectar a la impresora de red",
    ]),
    "Cuentas y accesos": (0.20, [
        "Contraseña olvidada", "Usuario bloqueado", "Alta de nuevo empleado",
        "Acceso a carpeta compartida", "Cambio de permisos en el ERP", "Baja de usuario",
        "El doble factor no funciona",
    ]),
}
LUGARES = ["planta 1", "planta 2", "planta 3", "recepción", "almacén", "sala de reuniones", "teletrabajo"]

# prioridad: (probabilidad, mediana de horas hasta resolver)
PRIORIDADES = {"Baja": (0.25, 38), "Media": (0.45, 14), "Alta": (0.22, 5), "Urgente": (0.08, 2.2)}
FACTOR_CATEGORIA = {"Hardware": 1.25, "Software": 1.0, "Red": 1.15, "Cuentas y accesos": 0.7}
TECNICOS = {"demo_tecnico": (0.40, 1.0), "demo_tecnico2": (0.34, 1.15), "demo_tecnico3": (0.26, 0.85)}
SOLICITANTES = [f"demo_usuario{n:02d}" for n in range(1, 15)]
PESOS_DIA = [1.0, 1.0, 1.0, 1.0, 0.95, 0.15, 0.08]  # lunes a domingo
HORAS = list(range(8, 19))
PESOS_HORA = [3, 5, 5, 4, 3, 2, 3, 4, 3, 2, 1]


def elegir(rng, diccionario, indice=0):
    claves = list(diccionario)
    pesos = [diccionario[c][indice] if isinstance(diccionario[c], tuple) else diccionario[c] for c in claves]
    return rng.choices(claves, weights=pesos)[0]


def fecha_de_creacion(rng, dias, pesos_dias):
    dia = rng.choices(dias, weights=pesos_dias)[0]
    hora = rng.choices(HORAS, weights=PESOS_HORA)[0]
    return dia + timedelta(hours=hora, minutes=rng.randint(0, 59), seconds=rng.randint(0, 59))


def main():
    rng = random.Random(SEMILLA)

    dias = []
    dia = INICIO
    while dia.date() <= CORTE.date():
        dias.append(dia)
        dia += timedelta(days=1)
    total_dias = len(dias)
    # La actividad crece un poco a lo largo del periodo y baja en fines de semana
    pesos_dias = [
        PESOS_DIA[d.weekday()] * (1 + 0.5 * i / total_dias) for i, d in enumerate(dias)
    ]

    creaciones = sorted(
        c for c in (fecha_de_creacion(rng, dias, pesos_dias) for _ in range(N_TICKETS)) if c <= CORTE
    )

    filas = []
    for creado in creaciones:
        categoria = elegir(rng, CATEGORIAS)
        titulo = rng.choice(CATEGORIAS[categoria][1])
        if rng.random() < 0.35:
            titulo += f" ({rng.choice(LUGARES)})"
        prioridad = elegir(rng, PRIORIDADES)
        solicitante = rng.choices(SOLICITANTES, weights=[1 / (i + 1) ** 0.6 for i in range(len(SOLICITANTES))])[0]
        tecnico = elegir(rng, TECNICOS)

        mediana = PRIORIDADES[prioridad][1] * FACTOR_CATEGORIA[categoria] * TECNICOS[tecnico][1]
        horas = mediana * math.exp(rng.gauss(0, 0.55))
        if creado.hour >= 17:
            horas += 6  # se atiende al día siguiente
        horas = min(horas, 14 * 24)
        cerrado = creado + timedelta(hours=horas)

        antiguo = (CORTE - creado).days > 10
        if (CORTE - creado) < timedelta(hours=72) and rng.random() < 0.5:
            estado = "Abierto" if rng.random() < 0.5 else "En curso"   # tickets de los últimos tres días
            cerrado = None
        elif antiguo and rng.random() < 0.02:
            estado, cerrado = "En curso", None          # algún ticket atascado
        elif cerrado > CORTE:
            estado = "En curso" if rng.random() < 0.55 else "Abierto"
            cerrado = None
        elif (CORTE - cerrado).days < 5:
            estado = "Resuelto"
        else:
            estado = "Cerrado" if rng.random() < 0.6 else "Resuelto"

        if estado == "Abierto":
            tecnico = ""

        filas.append([
            titulo, categoria, prioridad, estado, solicitante, tecnico,
            creado.strftime("%Y-%m-%d %H:%M:%S"),
            cerrado.strftime("%Y-%m-%d %H:%M:%S") if cerrado else "",
        ])

    with open(SALIDA, "w", newline="", encoding="utf-8-sig") as archivo:
        escritor = csv.writer(archivo, delimiter=";")
        escritor.writerow(["id", "titulo", "categoria", "prioridad", "estado",
                           "solicitante", "tecnico", "creado", "cerrado_el"])
        for numero, fila in enumerate(filas, start=1):
            escritor.writerow([numero] + fila)

    print(f"{len(filas)} tickets guardados en {SALIDA}")


if __name__ == "__main__":
    main()
