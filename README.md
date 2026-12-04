# Helpdesk · Gestión de incidencias

Aplicación web hecha con **Django** para registrar, asignar y resolver incidencias técnicas, con roles de acceso, comentarios internos, historial automático y un panel de métricas.

> Proyecto de portfolio. Todos los datos de demostración son ficticios.

![Panel de métricas](docs/panel.png)

## Funciones

- **Registro e inicio de sesión** con tres roles: usuario, técnico y administrador.
- **Tickets** con categoría, prioridad (baja, media, alta, urgente) y estado (abierto, en curso, resuelto, cerrado).
- **Comentarios públicos e internos**: las notas internas solo las ve el equipo técnico.
- **Historial automático**: cada cambio de estado o de técnico deja una nota visible para el solicitante.
- **Panel de métricas** para el equipo técnico: tickets por estado, prioridad y categoría, actividad de los últimos 14 días, tiempo medio de resolución y carga por técnico.
- **Exportación a CSV** (compatible con Excel y Power BI).
- **Diseño propio** con barra lateral, tarjetas y gráficos en SVG y CSS, sin librerías externas.

## Capturas

### Panel de métricas
![Panel de métricas](docs/panel.png)
Resumen del servicio para el equipo técnico: tickets por estado, actividad de los últimos 14 días, tiempo medio de resolución y carga por técnico.

### Lista de tickets
![Lista de tickets](docs/lista-tickets.png)
Cada persona ve sus tickets; el equipo técnico ve todos. Incluye filtro por estado y paginación.

### Ticket visto por el equipo técnico
![Ticket con comentarios y gestión](docs/ticket-tecnico.png)
Panel de gestión (estado y técnico asignado), comentarios públicos, notas internas marcadas y notas automáticas del historial.

### El mismo ticket visto por el solicitante
![Ticket visto por el usuario](docs/ticket-usuario.png)
El solicitante no ve los comentarios internos ni el panel de gestión.

### Ticket resuelto
![Ticket resuelto](docs/ticket-resuelto.png)
Al resolver o cerrar un ticket se guarda la fecha de cierre y se calcula el tiempo de resolución.

## Tecnologías

Python 3.12 · Django · SQLite · HTML · CSS · JavaScript (mínimo) · `python-decouple` · `unittest` (tests de Django) · Git y GitHub

## Roles y permisos

| Acción | Usuario | Técnico | Administrador |
|---|:---:|:---:|:---:|
| Crear tickets | ✔ | ✔ | ✔ |
| Ver sus propios tickets | ✔ | ✔ | ✔ |
| Ver los tickets de otras personas | ✘ | ✔ | ✔ |
| Comentar | ✔ (si no está cerrado) | ✔ | ✔ |
| Escribir y ver comentarios internos | ✘ | ✔ | ✔ |
| Cambiar estado y asignar técnico | ✘ | ✔ | ✔ |
| Panel de métricas y exportar CSV | ✘ | ✔ | ✔ |
| Panel de administración de Django | ✘ | ✘ | ✔ |

Los permisos se comprueban **en el servidor**, no solo ocultando botones: un usuario que intente abrir una dirección que no le corresponde recibe un error 403.

## Instalación

Requisitos: Python 3.12 o superior y Git.

```bash
git clone https://github.com/elilopz033/helpdesk-django.git
cd helpdesk-django

python -m venv .venv
# Windows (PowerShell):
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

Configura las variables de entorno:

```bash
# Windows:
copy .env.example .env
# macOS / Linux:
cp .env.example .env
```

Genera tu propia clave secreta y pégala en `.env` en `SECRET_KEY`:

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Crea la base de datos, carga los datos de demostración y arranca el servidor:

```bash
python manage.py migrate
python manage.py cargar_demo
python manage.py runserver
```

Abre <http://127.0.0.1:8000/> en el navegador.

## Usuarios de demostración

`cargar_demo` crea estos usuarios, todos con la contraseña **`Demo#2026-helpdesk`**:

| Usuario | Rol           |
|---|---------------|
| `demo_admin` | Administrador |
| `demo_tecnico`, `demo_tecnico2` | Tecnico       |
| `demo_usuario`, `demo_usuario2` | Usuario       |

También crea 4 categorías y 12 tickets con comentarios, notas internas y notas automáticas repartidos en las últimas dos semanas, para que el panel tenga datos.

- Para volver a crear solo los tickets de demostración: `python manage.py cargar_demo --reiniciar`
- El comando **solo funciona con `DEBUG=True`**, para no cargar contraseñas de prueba en un servidor real.
- Para entrar al administrador de Django (`/admin/`) puedes usar `demo_admin` o crear tu propio superusuario con `python manage.py createsuperuser`.

## Rutas principales

| Ruta | Descripción |
|---|---|
| `/registro/` | Crear una cuenta |
| `/cuentas/login/` | Iniciar sesión |
| `/tickets/` | Lista de tickets (filtro por estado y paginación) |
| `/tickets/nuevo/` | Crear un ticket |
| `/tickets/<id>/` | Detalle, comentarios y gestión |
| `/tickets/panel/` | Panel de métricas (técnicos) |
| `/tickets/exportar/` | Descarga `tickets.csv` (técnicos) |
| `/admin/` | Administración de Django |

## Tests

```bash
python manage.py test
```

El proyecto incluye **77 tests** que comprueban, entre otras cosas:

- los roles y los permisos de cada vista (403 para quien no corresponde);
- que un usuario no puede ver ni crear comentarios internos, aunque manipule el formulario;
- las notas automáticas al cambiar el estado o el técnico, y que no se crean si no hay cambios;
- la fecha de cierre y el cálculo del tiempo de resolución;
- los indicadores del panel y la exportación a CSV, con protección frente a fórmulas de Excel;
- el registro, el login, el logout y el comando de datos de demostración.

## Estructura

```
helpdeskweb/
├── accounts/            # registro, roles, procesador de contexto y comandos
│   ├── management/commands/   # crear_roles, cargar_demo
│   ├── roles.py
│   └── ...
├── tickets/             # modelos, vistas, formularios, panel y exportación
├── config/              # ajustes y URLs del proyecto
├── templates/           # base.html y plantillas de cada sección
├── manage.py
├── requirements.txt
└── .env.example
```

## Decisiones técnicas

- **Roles con grupos de Django:** el rol de técnico es el grupo «Técnicos»; administrador es quien tiene `is_staff`. Todo el cálculo vive en `accounts/roles.py`.
- **Seguridad:** la `SECRET_KEY` se lee de un archivo `.env` que no se sube al repositorio; el solicitante de un ticket lo fija el servidor, no el formulario; las exportaciones neutralizan textos que Excel podría interpretar como fórmulas.
- **Consistencia:** el cambio de estado y su nota en el historial se guardan juntos con una transacción, para que no quede uno sin el otro.
- **Métricas en la base de datos:** los totales y la media se calculan con consultas agregadas (`Count`, `Avg`), no en Python.
- **Gráficos sin dependencias:** la rosca usa un degradado cónico de CSS y el gráfico de actividad es un SVG generado desde la vista.


## Qué he aprendido

Es el primer proyecto de este tamaño que construyo. Me ha servido para pasar de ejercicios sueltos a una aplicación completa:

- **Estructura de un proyecto Django:** dividirlo en apps (`accounts` y `tickets`), modelos relacionados entre sí, vistas, formularios y plantillas con herencia.
- **Permisos y seguridad:** comprobar los permisos en el servidor y no solo ocultando botones, guardar la `SECRET_KEY` en un archivo `.env` y no confiar en lo que envía el formulario.
- **Pruebas:** escribir y ejecutar 79 tests con `unittest`. Es la primera vez que los uso de forma sistemática, y me han enseñado que un test que falla ayuda a encontrar el error.
- **Depuración:** leer mensajes como `NoReverseMatch` o fallos de CSRF y rastrear la causa en las rutas, las plantillas o la configuración.
- **Documentar y publicar:** redactar un README, preparar datos de demostración y subir el proyecto con Git y GitHub.


## Posibles mejoras

- Notificaciones por correo al cambiar el estado de un ticket.
- Adjuntar archivos a los tickets.
- Control del tiempo de respuesta (SLA) con alertas.
- API REST con Django REST Framework.
- Informe en Power BI conectado al CSV exportado.


## Informe de Power BI

El helpdesk exporta sus tickets a CSV, y con ellos he construido un informe en Power BI: volumen, estado, tiempos de resolución y cumplimiento de objetivos por prioridad.

![Informe de Power BI](powerbi/capturas/resumen.png)

👉 [Ver la carpeta del informe](powerbi/)

## Autoría

Elisa López Abad · [LinkedIn](https://www.linkedin.com/in/elisa-lopez-abad/) · [GitHub](https://github.com/elilopz033/)