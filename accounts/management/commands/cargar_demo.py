"""Carga datos de demostración (todos ficticios) para probar el helpdesk.

Uso:
    python manage.py cargar_demo               # crea los datos si no existen
    python manage.py cargar_demo --reiniciar   # borra los tickets demo y los vuelve a crear

Solo funciona con DEBUG=True, para no cargar contraseñas de prueba en un servidor real.
"""
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.roles import GRUPO_TECNICOS
from tickets.models import Categoria, Comentario, Ticket

PREFIJO = "demo_"
CLAVE_DEMO = "Demo#2026-helpdesk"

# nombre de usuario -> (tipo de rol)
USUARIOS = {
    "demo_admin": "admin",
    "demo_tecnico": "tecnico",
    "demo_tecnico2": "tecnico",
    "demo_usuario": "usuario",
    "demo_usuario2": "usuario",
}

CATEGORIAS = ["Hardware", "Software", "Red", "Cuentas y accesos"]

# hace_horas: cuántas horas atrás se creó el ticket
# horas: duración hasta resolverlo o cerrarlo (solo en tickets finalizados)
# cierre_en: número (1, 2, 3...) del comentario que se escribe en el momento del cierre;
#            los siguientes se escriben después
TICKETS = [
    {
        "titulo": "Impresora de la planta 2 no imprime",
        "descripcion": "La impresora de la planta 2 no imprime y muestra el aviso de tóner bajo.",
        "categoria": "Hardware", "prioridad": "ALTA", "estado": "EN_CURSO",
        "solicitante": "demo_usuario", "tecnico": "demo_tecnico", "hace_horas": 6,
        "comentarios": [
            ("demo_tecnico", "Actualización automática: Ticket asignado a demo_tecnico. Estado cambiado de «Abierto» a «En curso».", False),
            ("demo_tecnico", "Revisada en el sitio: atasco en la bandeja 2 y tóner casi agotado. Pendiente de pedir recambio a compras.", True),
            ("demo_usuario", "Gracias. Mientras tanto usamos la impresora de la planta 1.", False),
        ],
    },
    {
        "titulo": "No puedo iniciar sesión en el ERP",
        "descripcion": "Desde esta mañana el ERP indica que mi usuario está bloqueado y no puedo entrar.",
        "categoria": "Cuentas y accesos", "prioridad": "URGENTE", "estado": "ABIERTO",
        "solicitante": "demo_usuario2", "tecnico": None, "hace_horas": 3,
        "comentarios": [
            ("demo_usuario2", "Es urgente: tengo que cerrar la facturación del día.", False),
        ],
    },
    {
        "titulo": "Fallo de comunicación con el servidor de base de datos",
        "descripcion": "Al guardar y sincronizar registros aparece el error 10060. Hay internet y otras herramientas funcionan; solo falla este módulo.",
        "categoria": "Red", "prioridad": "URGENTE", "estado": "EN_CURSO",
        "solicitante": "demo_usuario", "tecnico": "demo_tecnico2", "hace_horas": 20,
        "comentarios": [
            ("demo_tecnico2", "Actualización automática: Ticket asignado a demo_tecnico2. Estado cambiado de «Abierto» a «En curso».", False),
            ("demo_tecnico2", "Conectividad correcta (ICMP) entre 192.168.10.45 y 10.20.5.12. El puerto 5432 da timeout: posible filtrado silencioso en el firewall interno. Revisar logs y la última ventana de cambios.", True),
            ("demo_tecnico2", "Estamos revisando una regla de red. Te avisamos en cuanto esté resuelto.", False),
            ("demo_usuario", "Perfecto, seguimos sin poder volcar los datos diarios.", False),
        ],
    },
    {
        "titulo": "Excel se cierra al abrir hojas grandes",
        "descripcion": "Excel se cierra solo al abrir hojas con muchas fórmulas.",
        "categoria": "Software", "prioridad": "MEDIA", "estado": "RESUELTO",
        "solicitante": "demo_usuario2", "tecnico": "demo_tecnico", "hace_horas": 72, "horas": 5.5, "cierre_en": 3,
        "comentarios": [
            ("demo_tecnico", "Actualización automática: Ticket asignado a demo_tecnico. Estado cambiado de «Abierto» a «En curso».", False),
            ("demo_tecnico", "Reparación de Office sin éxito. Actualizado a la última versión y desactivado el complemento antiguo.", True),
            ("demo_tecnico", "Actualización automática: Estado cambiado de «En curso» a «Resuelto».", False),
            ("demo_usuario2", "Ya funciona correctamente, gracias.", False),
        ],
    },
    {
        "titulo": "Acceso a la carpeta compartida de Contabilidad",
        "descripcion": "Necesito acceso de lectura a la carpeta compartida de Contabilidad.",
        "categoria": "Cuentas y accesos", "prioridad": "BAJA", "estado": "CERRADO",
        "solicitante": "demo_usuario", "tecnico": "demo_tecnico2", "hace_horas": 144, "horas": 26, "cierre_en": 3,
        "comentarios": [
            ("demo_tecnico2", "Actualización automática: Ticket asignado a demo_tecnico2. Estado cambiado de «Abierto» a «En curso».", False),
            ("demo_tecnico2", "Autorizado por la persona responsable del área.", True),
            ("demo_tecnico2", "Actualización automática: Estado cambiado de «En curso» a «Cerrado».", False),
        ],
    },
    {
        "titulo": "Wi-Fi inestable en la sala de reuniones",
        "descripcion": "La conexión Wi-Fi de la sala de reuniones se corta durante las videollamadas.",
        "categoria": "Red", "prioridad": "MEDIA", "estado": "EN_CURSO",
        "solicitante": "demo_usuario2", "tecnico": "demo_tecnico2", "hace_horas": 50,
        "comentarios": [
            ("demo_tecnico2", "Actualización automática: Ticket asignado a demo_tecnico2. Estado cambiado de «Abierto» a «En curso».", False),
            ("demo_tecnico2", "Posible saturación del punto de acceso. Pendiente de cambiar el canal a 5 GHz.", True),
        ],
    },
    {
        "titulo": "Monitor sin señal en el puesto 14",
        "descripcion": "El monitor del puesto 14 no muestra señal.",
        "categoria": "Hardware", "prioridad": "BAJA", "estado": "RESUELTO",
        "solicitante": "demo_usuario", "tecnico": "demo_tecnico", "hace_horas": 120, "horas": 2, "cierre_en": 2,
        "comentarios": [
            ("demo_tecnico", "Cable HDMI defectuoso. Sustituido por uno nuevo.", True),
            ("demo_tecnico", "Actualización automática: Estado cambiado de «Abierto» a «Resuelto».", False),
        ],
    },
    {
        "titulo": "Instalación de Python en el portátil de formación",
        "descripcion": "Necesito Python y PyCharm en el portátil de formación para el próximo curso.",
        "categoria": "Software", "prioridad": "BAJA", "estado": "ABIERTO",
        "solicitante": "demo_usuario2", "tecnico": None, "hace_horas": 30,
        "comentarios": [],
    },
    {
        "titulo": "El correo no sincroniza en el móvil",
        "descripcion": "El correo corporativo no se sincroniza en el móvil desde ayer.",
        "categoria": "Software", "prioridad": "MEDIA", "estado": "RESUELTO",
        "solicitante": "demo_usuario", "tecnico": "demo_tecnico2", "hace_horas": 192, "horas": 9, "cierre_en": 2,
        "comentarios": [
            ("demo_tecnico2", "Perfil de correo recreado en el dispositivo.", True),
            ("demo_tecnico2", "Actualización automática: Estado cambiado de «Abierto» a «Resuelto».", False),
        ],
    },
    {
        "titulo": "Ordenador muy lento tras la actualización",
        "descripcion": "El ordenador va muy lento desde la última actualización de Windows.",
        "categoria": "Hardware", "prioridad": "ALTA", "estado": "CERRADO",
        "solicitante": "demo_usuario2", "tecnico": "demo_tecnico", "hace_horas": 216, "horas": 48, "cierre_en": 2,
        "comentarios": [
            ("demo_tecnico", "Disco al 98 % de uso. Liberado espacio y revisado el arranque.", True),
            ("demo_tecnico", "Cerramos el ticket tras confirmar que el equipo va con normalidad.", False),
        ],
    },
    {
        "titulo": "La VPN se desconecta cada pocos minutos",
        "descripcion": "La VPN se desconecta cada pocos minutos al trabajar desde casa.",
        "categoria": "Red", "prioridad": "ALTA", "estado": "RESUELTO",
        "solicitante": "demo_usuario", "tecnico": "demo_tecnico2", "hace_horas": 264, "horas": 30, "cierre_en": 2,
        "comentarios": [
            ("demo_tecnico2", "Fallo de MTU en el perfil de la VPN. Ajustado a 1400.", True),
            ("demo_tecnico2", "Actualización automática: Estado cambiado de «En curso» a «Resuelto».", False),
            ("demo_usuario", "Funciona estable desde ayer.", False),
        ],
    },
    {
        "titulo": "Cuenta de nuevo empleado sin crear",
        "descripcion": "Hay que crear la cuenta de correo y el acceso al ERP de un nuevo empleado.",
        "categoria": "Cuentas y accesos", "prioridad": "MEDIA", "estado": "CERRADO",
        "solicitante": "demo_usuario2", "tecnico": "demo_tecnico", "hace_horas": 312, "horas": 4, "cierre_en": 1,
        "comentarios": [
            ("demo_tecnico", "Cuenta creada y credenciales enviadas a la persona responsable.", False),
        ],
    },
]


class Command(BaseCommand):
    help = "Carga usuarios, categorías y tickets de demostración (solo con DEBUG=True)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reiniciar",
            action="store_true",
            help="Borra los tickets de demostración y los vuelve a crear.",
        )

    def handle(self, *args, **opciones):
        if not settings.DEBUG:
            raise CommandError(
                "Este comando solo se puede ejecutar con DEBUG=True (entorno de desarrollo)."
            )

        with transaction.atomic():
            usuarios = self._crear_usuarios()
            categorias = {
                nombre: Categoria.objects.get_or_create(nombre=nombre)[0]
                for nombre in CATEGORIAS
            }

            existentes = Ticket.objects.filter(solicitante__username__startswith=PREFIJO)
            if existentes.exists():
                if not opciones["reiniciar"]:
                    self.stdout.write(
                        "Los datos de demostración ya existen. "
                        "Usa --reiniciar para volver a crearlos."
                    )
                    return
                existentes.delete()

            for datos in TICKETS:
                self._crear_ticket(datos, usuarios, categorias)

        self.stdout.write(self.style.SUCCESS(f"Datos de demostración cargados: {len(TICKETS)} tickets."))
        self.stdout.write("Usuarios (contraseña de todos: %s):" % CLAVE_DEMO)
        for nombre, tipo in USUARIOS.items():
            self.stdout.write(f"  {nombre}  ({tipo})")

    # ------------------------------------------------------------------
    def _crear_usuarios(self):
        grupo, _ = Group.objects.get_or_create(name=GRUPO_TECNICOS)
        usuarios = {}
        for nombre, tipo in USUARIOS.items():
            usuario, creado = User.objects.get_or_create(
                username=nombre,
                defaults={
                    "email": f"{nombre}@example.com",
                    "is_staff": tipo == "admin",
                    "is_superuser": tipo == "admin",
                },
            )
            if creado:
                usuario.set_password(CLAVE_DEMO)
                usuario.save()
            if tipo == "tecnico":
                usuario.groups.add(grupo)
            usuarios[nombre] = usuario
        return usuarios

    def _crear_ticket(self, datos, usuarios, categorias):
        ahora = timezone.now()
        creado = ahora - timedelta(hours=datos["hace_horas"])
        horas = datos.get("horas")

        ticket = Ticket.objects.create(
            titulo=datos["titulo"],
            descripcion=datos["descripcion"],
            categoria=categorias[datos["categoria"]],
            prioridad=datos["prioridad"],
            estado=datos["estado"],
            solicitante=usuarios[datos["solicitante"]],
            tecnico=usuarios[datos["tecnico"]] if datos["tecnico"] else None,
        )

        # Las fechas se ajustan después, porque creado/actualizado se rellenan solos
        cerrado = creado + timedelta(hours=horas) if horas else None
        Ticket.objects.filter(pk=ticket.pk).update(
            creado=creado,
            actualizado=cerrado or creado + timedelta(minutes=30),
            cerrado_el=cerrado,
        )

        indice_cierre = datos.get("cierre_en")
        for orden, (autor, texto, interno) in enumerate(datos["comentarios"], start=1):
            if cerrado and indice_cierre and orden == indice_cierre:
                momento = cerrado  # el comentario de cierre coincide con la fecha de cierre
            elif cerrado and indice_cierre and orden > indice_cierre:
                momento = cerrado + timedelta(minutes=15 * (orden - indice_cierre))
            else:
                minutos = 25 * orden
                if horas:
                    minutos = min(minutos, int(horas * 60) - 5)
                momento = creado + timedelta(minutes=minutos)

            comentario = Comentario.objects.create(
                ticket=ticket, autor=usuarios[autor], texto=texto, interno=interno
            )
            Comentario.objects.filter(pk=comentario.pk).update(creado=momento)