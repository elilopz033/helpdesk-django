from io import StringIO

from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.utils import timezone

from tickets.models import Comentario, Ticket

from .roles import rol_de


def cargar(*argumentos):
    salida = StringIO()
    call_command("cargar_demo", *argumentos, stdout=salida)
    return salida.getvalue()


class CargarDemoSinDebugTests(TestCase):
    def test_se_niega_a_ejecutarse_con_debug_desactivado(self):
        """Los tests de Django se ejecutan con DEBUG=False, así que debe fallar."""
        with self.assertRaises(CommandError):
            cargar()
        self.assertEqual(Ticket.objects.count(), 0)


@override_settings(DEBUG=True)
class CargarDemoTests(TestCase):
    def test_crea_usuarios_con_su_rol(self):
        cargar()
        self.assertEqual(User.objects.filter(username__startswith="demo_").count(), 5)
        self.assertEqual(rol_de(User.objects.get(username="demo_admin")), "Administrador")
        self.assertEqual(rol_de(User.objects.get(username="demo_tecnico")), "Técnico")
        self.assertEqual(rol_de(User.objects.get(username="demo_tecnico2")), "Técnico")
        self.assertEqual(rol_de(User.objects.get(username="demo_usuario")), "Usuario")

    def test_crea_tickets_en_todos_los_estados(self):
        cargar()
        self.assertEqual(Ticket.objects.count(), 12)
        for estado in Ticket.Estado.values:
            with self.subTest(estado=estado):
                self.assertTrue(Ticket.objects.filter(estado=estado).exists())
        self.assertTrue(Comentario.objects.filter(interno=True).exists())
        self.assertTrue(Comentario.objects.filter(interno=False).exists())

    def test_los_usuarios_demo_pueden_iniciar_sesion(self):
        cargar()
        self.assertTrue(self.client.login(username="demo_usuario", password="Demo#2026-helpdesk"))

    def test_se_puede_ejecutar_dos_veces_sin_duplicar(self):
        cargar()
        salida = cargar()
        self.assertEqual(Ticket.objects.count(), 12)
        self.assertEqual(User.objects.filter(username__startswith="demo_").count(), 5)
        self.assertIn("ya existen", salida)

    def test_reiniciar_vuelve_a_crear_los_tickets(self):
        cargar()
        comentarios = Comentario.objects.count()
        cargar("--reiniciar")
        self.assertEqual(Ticket.objects.count(), 12)
        self.assertEqual(Comentario.objects.count(), comentarios)

    def test_las_fechas_son_coherentes(self):
        cargar()
        ahora = timezone.now()
        for ticket in Ticket.objects.all():
            with self.subTest(ticket=ticket.pk):
                self.assertLessEqual(ticket.creado, ahora)
                if ticket.estado in (Ticket.Estado.RESUELTO, Ticket.Estado.CERRADO):
                    self.assertIsNotNone(ticket.cerrado_el)
                    self.assertGreater(ticket.cerrado_el, ticket.creado)
                    self.assertLessEqual(ticket.cerrado_el, ahora)
                else:
                    self.assertIsNone(ticket.cerrado_el)
                for comentario in ticket.comentarios.all():
                    self.assertGreaterEqual(comentario.creado, ticket.creado)
                    self.assertLessEqual(comentario.creado, ahora)

    def test_hay_tickets_activos_urgentes_y_sin_asignar(self):
        cargar()
        activos = Ticket.objects.filter(estado__in=[Ticket.Estado.ABIERTO, Ticket.Estado.EN_CURSO])
        self.assertEqual(activos.filter(prioridad=Ticket.Prioridad.URGENTE).count(), 2)
        self.assertEqual(activos.filter(tecnico__isnull=True).count(), 2)

    def test_la_nota_de_cierre_coincide_con_la_fecha_de_cierre(self):
        cargar()
        for ticket in Ticket.objects.filter(cerrado_el__isnull=False):
            notas_de_cierre = ticket.comentarios.filter(
                texto__startswith="Actualización automática"
            ).filter(texto__contains="a «Resuelto»") | ticket.comentarios.filter(
                texto__startswith="Actualización automática"
            ).filter(texto__contains="a «Cerrado»")
            for nota in notas_de_cierre:
                with self.subTest(ticket=ticket.pk):
                    self.assertEqual(nota.creado, ticket.cerrado_el)

    def test_ningun_comentario_de_un_ticket_cerrado_es_anterior_a_la_creacion(self):
        cargar()
        for comentario in Comentario.objects.filter(ticket__cerrado_el__isnull=False):
            with self.subTest(comentario=comentario.pk):
                self.assertGreaterEqual(comentario.creado, comentario.ticket.creado)