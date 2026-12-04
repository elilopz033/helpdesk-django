# Informe de Power BI · Helpdesk

Informe sobre los tickets del helpdesk: volumen, estado, tiempos de resolución y cumplimiento de objetivos.

> Todos los datos son **ficticios**. El CSV tiene la misma estructura que el que exporta la aplicación (`/tickets/exportar/`), pero lo genera un script con una semilla fija.

![Resumen](capturas/resumen.png)

## Contenido de la carpeta

| Archivo | Descripción |
|---|---|
| `informe_helpdesk.pbix` | Informe de Power BI Desktop |
| `informe_helpdesk.pdf` | Exportación del informe en PDF |
| `datos/tickets_bi_demo.csv` | 418 tickets ficticios (junio a noviembre de 2026) |
| `datos/generar_tickets_bi.py` | Script que genera el CSV |
| `tema_helpdesk.json` | Tema de colores del informe |
| `capturas/` | Imágenes de cada página |

## Páginas

- **Resumen:** tickets por mes, por estado, por categoría y por prioridad, con segmentadores.
- **Rendimiento:** tiempo medio de resolución frente al objetivo y porcentaje de cumplimiento por prioridad (SLA).
- **Equipo** carga por técnico y tickets activos más antiguos.

## Modelo de datos

- **Tickets:** una fila por ticket, con columnas calculadas (horas de resolución, si está activo, si cumple el objetivo, días abierto).
- **Calendario:** tabla de fechas, relacionada con la fecha de creación del ticket.
- **SLA:** tabla con el objetivo de resolución por prioridad, relacionada con la prioridad del ticket.

El objetivo de resolución (SLA) es un **supuesto ficticio** definido en el informe, porque la aplicación no lo guarda:

| Prioridad | Objetivo |
|---|---|
| Urgente | 4 h |
| Alta | 8 h |
| Media | 24 h |
| Baja | 72 h |

## Medidas principales (DAX)

`Total tickets` · `Tickets activos` · `Tickets finalizados` · `Urgentes activos` · `Tiempo medio resolución (h)` · `Mediana resolución (h)` · `% cumplimiento SLA` · `Antigüedad media activos (días)` · `Tickets mes anterior` · `Variación mensual`

## Qué cuenta el informe

Con estos datos ficticios, el informe permite leer varias cosas sin ser técnico:

- **El servicio cumple su objetivo de tiempo en 3 de cada 4 tickets (75 %).** El margen de mejora está sobre todo en los de prioridad **Alta**, que cumplen el 66 %, menos que los urgentes (83 %).
- **El hardware es el punto débil.** Tarda más en resolverse (26 horas de media) y cumple el objetivo en el 56 % de los casos, frente al 94 % de las cuentas y accesos. Tiene sentido: arreglar un equipo físico suele requerir piezas o desplazamientos.
- **Los resultados varían entre las personas del equipo**, del 60 % al 85 %. No quiere decir que unas trabajen peor: pueden llevar más casos o más difíciles, por eso conviene mirar la carga junto al resultado.
- **Más tickets no significa peor servicio.** Septiembre fue el mes con más tickets (84) y cumplió el 80 %; octubre tuvo menos (58) y fue el peor mes (61 %).
- **La carga se concentra a primera hora y los lunes.** El 39 % de los tickets llega entre las 9 y las 12, y el lunes es el día más cargado (90 tickets).
- **Lo que llega al final del día se atiende más tarde.** Los tickets creados a partir de las 17 h tardan unas 25 horas y cumplen el 65 %.
- **Hay problemas que se repiten.** Cinco tipos (correo sin sincronizar, sin sonido, instalar programas, usuario bloqueado y errores del ERP) suman casi una cuarta parte de los tickets. Una guía de autoayuda podría evitar parte de ellos.
- **Quedan tickets olvidados.** Siete tickets activos llevan más de 10 días abiertos, uno de ellos urgente.

## Cómo abrirlo

1. Abre `informe_helpdesk.pbix` con **Power BI Desktop** (gratuito).
2. Si aparece un error de origen de datos, ve a **Transformar datos → Origen** y cambia la ruta a tu copia de `datos/tickets_bi_demo.csv`.

## Regenerar los datos

```bash
cd datos
python generar_tickets_bi.py
```

Solo usa la biblioteca estándar de Python.
