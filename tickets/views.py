import csv
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F, Q
from django.db.models.functions import TruncDate
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.roles import es_tecnico, rol_de, tecnico_requerido

from .forms import ComentarioForm, GestionTicketForm, TicketForm
from .models import Categoria, Comentario, Ticket

ESTADOS_ACTIVOS = [Ticket.Estado.ABIERTO, Ticket.Estado.EN_CURSO]
ESTADOS_FINALES = [Ticket.Estado.RESUELTO, Ticket.Estado.CERRADO]


def _ticket_accesible(user, pk):
    """Devuelve el ticket si el usuario puede verlo; si no, error 403."""
    ticket = get_object_or_404(
        Ticket.objects.select_related("categoria", "solicitante", "tecnico"), pk=pk
    )
    if not es_tecnico(user) and ticket.solicitante != user:
        raise PermissionDenied
    return ticket


@login_required
def lista(request):
    tickets = Ticket.objects.select_related("categoria", "solicitante", "tecnico")

    # Un usuario normal solo ve sus propios tickets
    ve_todos = es_tecnico(request.user)
    if not ve_todos:
        tickets = tickets.filter(solicitante=request.user)

    # Filtro opcional por estado (?estado=ABIERTO)
    estado = request.GET.get("estado", "")
    if estado in Ticket.Estado.values:
        tickets = tickets.filter(estado=estado)
    else:
        estado = ""

    pagina = Paginator(tickets, 10).get_page(request.GET.get("pagina"))

    contexto = {
        "pagina": pagina,
        "estado": estado,
        "estados": Ticket.Estado.choices,
        "ve_todos": ve_todos,
        "rol": rol_de(request.user),
    }
    return render(request, "tickets/lista.html", contexto)


@login_required
def crear(request):
    if request.method == "POST":
        form = TicketForm(request.POST)
        if form.is_valid():
            ticket = form.save(commit=False)
            ticket.solicitante = request.user  # el solicitante lo pone el servidor
            ticket.save()
            messages.success(request, f"Ticket #{ticket.pk} creado correctamente.")
            return redirect("ticket_detalle", pk=ticket.pk)
    else:
        form = TicketForm()

    return render(request, "tickets/crear.html", {"form": form})


@login_required
def detalle(request, pk):
    ticket = _ticket_accesible(request.user, pk)
    ve_tecnico = es_tecnico(request.user)

    comentarios = ticket.comentarios.select_related("autor")
    if not ve_tecnico:
        comentarios = comentarios.filter(interno=False)  # ocultar los internos

    # Un ticket cerrado solo admite comentarios del equipo técnico
    puede_comentar = ve_tecnico or ticket.estado != Ticket.Estado.CERRADO

    contexto = {
        "ticket": ticket,
        "comentarios": comentarios,
        "ve_tecnico": ve_tecnico,
        "puede_comentar": puede_comentar,
        "form_comentario": ComentarioForm(puede_interno=ve_tecnico),
        "form_gestion": GestionTicketForm(instance=ticket) if ve_tecnico else None,
    }
    return render(request, "tickets/detalle.html", contexto)


@login_required
@require_POST
def comentar(request, pk):
    ticket = _ticket_accesible(request.user, pk)
    ve_tecnico = es_tecnico(request.user)

    if ticket.estado == Ticket.Estado.CERRADO and not ve_tecnico:
        messages.error(request, "Este ticket está cerrado y no admite comentarios.")
        return redirect("ticket_detalle", pk=ticket.pk)

    form = ComentarioForm(request.POST, puede_interno=ve_tecnico)
    if form.is_valid():
        comentario = form.save(commit=False)
        comentario.ticket = ticket
        comentario.autor = request.user
        if not ve_tecnico:
            comentario.interno = False  # un usuario normal nunca crea internos
        comentario.save()
        messages.success(request, "Comentario añadido.")
    else:
        messages.error(request, "El comentario no puede estar vacío.")

    return redirect("ticket_detalle", pk=ticket.pk)


@login_required
@require_POST
@tecnico_requerido
def gestionar(request, pk):
    ticket = get_object_or_404(Ticket.objects.select_related("tecnico"), pk=pk)

    # Guardamos cómo estaba el ticket ANTES de aplicar el formulario
    estado_antes = ticket.get_estado_display()
    tecnico_antes = ticket.tecnico

    form = GestionTicketForm(request.POST, instance=ticket)
    if not form.is_valid():
        messages.error(request, "No se ha podido actualizar el ticket.")
        return redirect("ticket_detalle", pk=ticket.pk)

    notas = []
    estado_despues = Ticket.Estado(form.cleaned_data["estado"]).label
    tecnico_despues = form.cleaned_data["tecnico"]

    if estado_despues != estado_antes:
        notas.append(f"Estado cambiado de «{estado_antes}» a «{estado_despues}».")

    if tecnico_despues != tecnico_antes:
        if tecnico_despues and not tecnico_antes:
            notas.append(f"Ticket asignado a {tecnico_despues.username}.")
        elif tecnico_despues and tecnico_antes:
            notas.append(
                f"Ticket reasignado de {tecnico_antes.username} "
                f"a {tecnico_despues.username}."
            )
        else:
            notas.append("Se ha quitado la asignación del técnico.")

    # Guardar el ticket y la nota automática juntos (o ninguno de los dos)
    with transaction.atomic():
        form.save()
        if notas:
            Comentario.objects.create(
                ticket=ticket,
                autor=request.user,
                texto="Actualización automática: " + " ".join(notas),
                interno=False,  # el solicitante también ve el historial
            )

    if notas:
        messages.success(request, "Ticket actualizado y nota añadida al historial.")
    else:
        messages.info(request, "No había cambios que guardar.")

    return redirect("ticket_detalle", pk=ticket.pk)


def _barras(filas):
    """Añade a cada fila el porcentaje respecto al valor más alto (para dibujar la barra)."""
    maximo = max((f["total"] for f in filas), default=0)
    for f in filas:
        f["pct"] = round(f["total"] * 100 / maximo) if maximo else 0
    return filas


COLORES_ESTADO = {
    "ABIERTO": "#F79A5B",
    "EN_CURSO": "#A45251",
    "RESUELTO": "#3D0717",
    "CERRADO": "#B9A79C",
}

DIAS_GRAFICO = 14
ANCHO, ALTO, X0, Y0 = 580, 170, 36, 14


def _serie_diaria(consulta, campo, inicio, dias):
    """Número de tickets por día (según `campo`) durante los últimos `dias` días."""
    cuentas = dict(
        consulta.filter(**{f"{campo}__date__gte": inicio})
        .annotate(dia=TruncDate(campo))
        .order_by()
        .values_list("dia")
        .annotate(n=Count("id"))
    )
    return [cuentas.get(inicio + timedelta(days=i), 0) for i in range(dias)]


def _linea_svg(valores, maximo):
    """Devuelve (puntos de la línea, puntos del área) como texto para SVG."""
    paso = ANCHO / (len(valores) - 1)
    puntos = [
        (X0 + i * paso, Y0 + ALTO - (v / maximo) * ALTO) for i, v in enumerate(valores)
    ]
    linea = " ".join(f"{x:.1f},{y:.1f}" for x, y in puntos)
    area = f"{X0},{Y0 + ALTO} {linea} {X0 + ANCHO:.1f},{Y0 + ALTO}"
    return linea, area, puntos


@login_required
@tecnico_requerido
def panel(request):
    tickets = Ticket.objects.all()
    activos = tickets.filter(estado__in=ESTADOS_ACTIVOS)
    total = tickets.count()

    # Tiempo medio de resolución, en horas (solo tickets con fecha de cierre)
    duracion = ExpressionWrapper(
        F("cerrado_el") - F("creado"), output_field=DurationField()
    )
    media = tickets.filter(cerrado_el__isnull=False).aggregate(media=Avg(duracion))["media"]
    horas_media = round(media.total_seconds() / 3600, 1) if media else None

    por_estado_bd = dict(tickets.order_by().values_list("estado").annotate(n=Count("id")))
    por_prioridad_bd = dict(tickets.order_by().values_list("prioridad").annotate(n=Count("id")))

    por_estado = [
        {
            "codigo": codigo,
            "nombre": nombre,
            "total": por_estado_bd.get(codigo, 0),
            "color": COLORES_ESTADO.get(codigo, "#B9A79C"),
        }
        for codigo, nombre in Ticket.Estado.choices
    ]
    por_prioridad = _barras([
        {"codigo": codigo, "nombre": nombre, "total": por_prioridad_bd.get(codigo, 0)}
        for codigo, nombre in Ticket.Prioridad.choices
    ])
    por_categoria = _barras([
        {"nombre": c.nombre, "total": c.n}
        for c in Categoria.objects.annotate(n=Count("tickets")).filter(n__gt=0).order_by("-n")
    ])

    # Gráfico de rosca: se construye como un degradado cónico de CSS
    trozos, acumulado = [], 0.0
    for fila in por_estado:
        if fila["total"]:
            inicio_trozo = acumulado
            acumulado += fila["total"] * 100 / total
            trozos.append(f"{fila['color']} {inicio_trozo:.2f}% {acumulado:.2f}%")
    gradiente = (
        "conic-gradient(" + ", ".join(trozos) + ")"
        if trozos
        else "conic-gradient(#EADBD1 0% 100%)"
    )

    # Gráfico de área: tickets creados y finalizados en los últimos 14 días
    hoy = timezone.localdate()
    inicio = hoy - timedelta(days=DIAS_GRAFICO - 1)
    creados = _serie_diaria(tickets, "creado", inicio, DIAS_GRAFICO)
    finalizados = _serie_diaria(tickets, "cerrado_el", inicio, DIAS_GRAFICO)

    mayor = max(creados + finalizados, default=0)
    maximo = max(4, -(-mayor // 4) * 4)  # múltiplo de 4, para guías con números enteros

    linea_c, area_c, puntos_c = _linea_svg(creados, maximo)
    linea_f, _, _ = _linea_svg(finalizados, maximo)
    paso = ANCHO / (DIAS_GRAFICO - 1)

    # Importante: las coordenadas van como texto para que la configuración regional
    # (coma decimal) no rompa el SVG.
    grafico = {
        "linea_creados": linea_c,
        "area_creados": area_c,
        "linea_finalizados": linea_f,
        "puntos": [{"x": f"{x:.1f}", "y": f"{y:.1f}"} for x, y in puntos_c],
        "guias": [
            {"y": f"{Y0 + ALTO - ALTO * i / 4:.1f}", "valor": maximo * i // 4}
            for i in range(5)
        ],
        "etiquetas": [
            {
                "x": f"{X0 + i * paso:.1f}",
                "texto": (inicio + timedelta(days=i)).strftime("%d/%m"),
            }
            for i in range(1, DIAS_GRAFICO, 2)
        ],
        "x_fin": str(X0 + ANCHO),
        "total_creados": sum(creados),
        "total_finalizados": sum(finalizados),
    }

    tecnicos = (
        User.objects.filter(tickets_asignados__isnull=False)
        .annotate(
            activos=Count("tickets_asignados", filter=Q(tickets_asignados__estado__in=ESTADOS_ACTIVOS)),
            finalizados=Count("tickets_asignados", filter=Q(tickets_asignados__estado__in=ESTADOS_FINALES)),
        )
        .order_by("-activos", "username")
    )
    carga = _barras([
        {"nombre": u.username, "total": u.activos, "finalizados": u.finalizados}
        for u in tecnicos
    ])

    contexto = {
        "total": total,
        "n_activos": activos.count(),
        "urgentes": activos.filter(prioridad=Ticket.Prioridad.URGENTE).count(),
        "sin_asignar": activos.filter(tecnico__isnull=True).count(),
        "finalizados": tickets.filter(estado__in=ESTADOS_FINALES).count(),
        "horas_media": horas_media,
        "ultimos_7": tickets.filter(creado__gte=timezone.now() - timedelta(days=7)).count(),
        "por_estado": por_estado,
        "gradiente": gradiente,
        "por_prioridad": por_prioridad,
        "por_categoria": por_categoria,
        "carga": carga,
        "grafico": grafico,
        "recientes": tickets.select_related("categoria", "tecnico").order_by("-creado")[:6],
    }
    return render(request, "tickets/panel.html", contexto)


def _seguro(texto):
    """Evita que Excel interprete un texto como fórmula (inyección CSV)."""
    texto = str(texto or "")
    return "'" + texto if texto[:1] in ("=", "+", "-", "@", "\t", "\r") else texto


def _fecha(valor):
    return timezone.localtime(valor).strftime("%Y-%m-%d %H:%M:%S") if valor else ""


@login_required
@tecnico_requerido
def exportar_csv(request):
    """Descarga todos los tickets en CSV (para Excel o Power BI)."""
    respuesta = HttpResponse(content_type="text/csv; charset=utf-8")
    respuesta["Content-Disposition"] = 'attachment; filename="tickets.csv"'
    respuesta.write("\ufeff")  # BOM para que Excel respete las tildes

    escritor = csv.writer(respuesta, delimiter=";")
    escritor.writerow([
        "id", "titulo", "categoria", "prioridad", "estado",
        "solicitante", "tecnico", "creado", "cerrado_el",
    ])
    consulta = Ticket.objects.select_related("categoria", "solicitante", "tecnico").order_by("id")
    for t in consulta:
        escritor.writerow([
            t.pk,
            _seguro(t.titulo),
            _seguro(t.categoria.nombre),
            t.get_prioridad_display(),
            t.get_estado_display(),
            t.solicitante.username,
            t.tecnico.username if t.tecnico else "",
            _fecha(t.creado),
            _fecha(t.cerrado_el),
        ])
    return respuesta